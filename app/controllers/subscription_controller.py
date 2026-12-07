from datetime import date, datetime, time, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.controllers.user_controller import get_current_user
from app.database import get_db
from app.models.organization import Organization
from app.schemas.administration import OrganizationIdentity
from app.models.subscription import Plan, SimulatedPayment, Subscription, SubscriptionHistory
from app.models.user import User
from app.schemas.subscription import (
    ComplianceResponse, DocumentSelection, HistoryResponse, MemberSelection, PaymentRequest,
    PaymentResponse, PaymentSummary, PlanResponse, SubscriptionResponse, UsageResponse,
)
from app.services.subscription_service import SubscriptionService, now_utc, problem


router = APIRouter(tags=["Subscriptions"])
prefix = "/organizations/{organization_id}/subscription"
Database = Annotated[Session, Depends(get_db)]
Actor = Annotated[User, Depends(get_current_user)]
Offset = Annotated[int, Query(ge=0)]
Limit = Annotated[int, Query(ge=1, le=100)]
PaymentKey = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128)]


@router.get("/plans", response_model=list[PlanResponse])
def plans(db: Database):
    return db.scalars(select(Plan).order_by(Plan.price)).all()


@router.get("/plans/{code}", response_model=PlanResponse)
def plan_detail(code: str, db: Database):
    plan = db.get(Plan, code)
    if plan is None:
        raise problem("plan_not_found", "Offre introuvable.", 404)
    return plan


def snapshot(service: SubscriptionService, actor_id: int) -> SubscriptionResponse:
    member = service.access(actor_id, read_only=True)
    subscription, plan, _ = service.project()
    return SubscriptionResponse(
        organization_id=subscription.organization_id, plan=PlanResponse.model_validate(plan),
        starts_at=subscription.starts_at, ends_at=subscription.ends_at,
        cancel_at_end=subscription.cancel_at_end,
        membership_suspended=bool(member and service.projected_suspended(member, subscription)),
        can_renew=bool(member and member.role == "owner" and not member.quota_suspended
                       and service.can_renew(plan.code)),
    )


@router.get(prefix, response_model=SubscriptionResponse)
def subscription_detail(organization_id: int, db: Database, actor: Actor):
    result = snapshot(SubscriptionService(db, organization_id), actor.id)
    return result


@router.get(prefix + "/usage", response_model=UsageResponse)
def subscription_usage(organization_id: int, db: Database, actor: Actor):
    service = SubscriptionService(db, organization_id)
    service.access(actor.id, read_only=True)
    projected, plan, now = service.project()
    result = service.usage(plan, now, projection=projected)
    return result


@router.get(prefix + "/history", response_model=list[HistoryResponse])
def subscription_history(organization_id: int, db: Database, actor: Actor,
                         skip: Offset = 0, limit: Limit = 30, event: str | None = None):
    service = SubscriptionService(db, organization_id)
    service.access(actor.id, detailed=True, read_only=True)
    query = select(SubscriptionHistory).where(SubscriptionHistory.organization_id == organization_id)
    if event is not None:
        query = query.where(SubscriptionHistory.event == event)
    results = [
        HistoryResponse.model_validate(row)
        for row in db.scalars(query.order_by(SubscriptionHistory.id.desc()).offset(skip).limit(limit))
    ]
    return results


def payment_window(start: date | None, end: date | None):
    if start is not None and end is not None and not 1 <= (end - start).days <= 366:
        raise problem("invalid_payment_window", "Choisissez une période de 1 à 366 jours.", 422)
    conditions = []
    if start is not None:
        conditions.append(SimulatedPayment.created_at >= datetime.combine(start, time.min, timezone.utc))
    if end is not None:
        conditions.append(SimulatedPayment.created_at < datetime.combine(end, time.min, timezone.utc))
    return conditions


@router.get(prefix + "/payments", response_model=list[PaymentResponse])
def subscription_payments(organization_id: int, db: Database, actor: Actor, skip: Offset = 0, limit: Limit = 30,
                          status: Literal["success", "failed"] | None = None,
                          operation: Literal["upgrade", "renew"] | None = None,
                          search: Annotated[str | None, Query(max_length=36)] = None,
                          start: date | None = None, end: date | None = None):
    SubscriptionService(db, organization_id).access(actor.id, detailed=True, read_only=True)
    query = select(SimulatedPayment).where(SimulatedPayment.organization_id == organization_id, *payment_window(start, end))
    if status is not None:
        query = query.where(SimulatedPayment.status == status)
    if operation is not None:
        query = query.where(SimulatedPayment.operation == operation)
    if search:
        query = query.where(SimulatedPayment.reference.icontains(search, autoescape=True))
    return db.scalars(query.order_by(SimulatedPayment.created_at.desc(), SimulatedPayment.id.desc()).offset(skip).limit(limit)).all()


@router.get(prefix + "/payments/summary", response_model=PaymentSummary)
def payment_summary(organization_id: int, db: Database, actor: Actor, start: date, end: date):
    service = SubscriptionService(db, organization_id)
    member = service.access(actor.id, owner=True, read_only=True)
    service.require_projected_operational(member)
    successful = SimulatedPayment.status == "success"
    row = db.execute(select(
        func.count().filter(successful),
        func.count().filter(SimulatedPayment.status == "failed"),
        func.coalesce(func.sum(SimulatedPayment.amount).filter(successful & (SimulatedPayment.currency == "MAD")), 0),
    ).where(SimulatedPayment.organization_id == organization_id, *payment_window(start, end))).one()
    return PaymentSummary(successful=row[0], failed=row[1], successful_amount_mad=row[2])


def pay(organization_id: int, db: Session, actor_id: int,
        operation: str, payload: PaymentRequest, key: str) -> PaymentResponse:
    payment = SubscriptionService(db, organization_id).pay(actor_id, operation, payload.result, key)
    db.flush()
    result = PaymentResponse.model_validate(payment)
    db.commit()
    return result


@router.post(prefix + "/upgrade", response_model=PaymentResponse)
def upgrade(organization_id: int, payload: PaymentRequest, db: Database, actor: Actor, key: PaymentKey):
    return pay(organization_id, db, actor.id, "upgrade", payload, key)


@router.post(prefix + "/renew", response_model=PaymentResponse)
def renew(organization_id: int, payload: PaymentRequest, db: Database, actor: Actor, key: PaymentKey):
    return pay(organization_id, db, actor.id, "renew", payload, key)


def cancel_or_resume(organization_id: int, db: Session, actor_id: int, cancel: bool):
    service = SubscriptionService(db, organization_id)
    service.cancellation(actor_id, cancel)
    db.flush()
    result = snapshot(service, actor_id)
    db.commit()
    return result


@router.post(prefix + "/cancel", response_model=SubscriptionResponse)
def cancel(organization_id: int, db: Database, actor: Actor):
    return cancel_or_resume(organization_id, db, actor.id, True)


@router.post(prefix + "/resume", response_model=SubscriptionResponse)
def resume(organization_id: int, db: Database, actor: Actor):
    return cancel_or_resume(organization_id, db, actor.id, False)


@router.get(prefix + "/compliance", response_model=ComplianceResponse)
def compliance(organization_id: int, db: Database, actor: Actor):
    service = SubscriptionService(db, organization_id)
    member = service.access(actor.id, read_only=True)
    projected, plan, now = service.project()
    owner = member is not None and member.role == "owner" and not actor.is_platform_admin
    result = {
        "usage": service.usage(plan, now, projection=projected),
        "membership_suspended": bool(member and service.projected_suspended(member, projected)),
        "admins": [], "agents": [], "documents": [],
    }
    if owner:
        for name, role in (("admins", "admin"), ("agents", "member")):
            result[name] = [dict(id=row.id, user_id=row.user_id, suspended=service.projected_suspended(row, projected))
                            for row in db.scalars(service.members(role))]
        result["documents"] = [dict(id=row.id, filename=row.filename, suspended=row.quota_suspended or projected.document_selection_required)
                               for row in db.scalars(service.documents())]
    return result


@router.put(prefix + "/member-selection", response_model=UsageResponse)
def member_selection(organization_id: int, payload: MemberSelection, db: Database, actor: Actor):
    service = SubscriptionService(db, organization_id)
    if payload.admin_ids is not None:
        service.select_resources(actor.id, "admin", payload.admin_ids)
    if payload.agent_ids is not None:
        service.select_resources(actor.id, "member", payload.agent_ids)
    _, plan, now = service.effective()
    result = service.usage(plan, now)
    db.commit()
    return result


@router.put(prefix + "/document-selection", response_model=UsageResponse)
def document_selection(organization_id: int, payload: DocumentSelection, db: Database, actor: Actor):
    service = SubscriptionService(db, organization_id)
    service.select_resources(actor.id, "documents", payload.document_ids)
    _, plan, now = service.effective()
    result = service.usage(plan, now)
    db.commit()
    return result


class PlatformSubscription(SubscriptionResponse):
    organization: OrganizationIdentity
    billing_status: Literal["active", "expired", "cancel_at_end"]


@router.get("/admin/subscriptions", response_model=list[PlatformSubscription])
def admin_list(db: Database, actor: Actor, skip: Offset = 0, limit: Limit = 30,
               plan: Literal["free", "pro"] | None = None, search: Annotated[str | None, Query(max_length=150)] = None,
               status: Literal["active", "expired", "cancel_at_end"] | None = None):
    if not actor.is_platform_admin:
        raise problem("forbidden", "Accès refusé.", 403)
    now = now_utc()
    expired = (Subscription.plan_code == "pro") & (Subscription.ends_at <= now)
    scheduled = (Subscription.plan_code == "pro") & (Subscription.ends_at > now) & Subscription.cancel_at_end.is_(True)
    state = case((expired, "expired"), (scheduled, "cancel_at_end"), else_="active")
    query = select(Organization.id, Organization.name, Organization.logo_url, state.label("status")).join(
        Subscription, Subscription.organization_id == Organization.id
    )
    if plan is not None:
        query = query.where(case((expired, "free"), else_=Subscription.plan_code) == plan)
    if search:
        query = query.where(Organization.name.icontains(search, autoescape=True))
    if status:
        query = query.where(state == status)
    rows = db.execute(query.order_by(Organization.id).offset(skip).limit(limit)).all()
    return [PlatformSubscription(
        **snapshot(SubscriptionService(db, row.id), actor.id).model_dump(),
        organization=OrganizationIdentity(id=row.id, name=row.name, logo_url=row.logo_url), billing_status=row.status,
    ) for row in rows]


@router.get("/admin/subscriptions/{organization_id}", response_model=SubscriptionResponse)
def admin_detail(organization_id: int, db: Database, actor: Actor):
    if not actor.is_platform_admin:
        raise problem("forbidden", "Accès refusé.", 403)
    return subscription_detail(organization_id, db, actor)
