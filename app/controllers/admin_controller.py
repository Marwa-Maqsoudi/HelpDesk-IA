"""Restricted administrative reads and organization lifecycle endpoint."""
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import and_, or_, select

from app.controllers.subscription_controller import Actor, Database
from app.models.administration import AuditEvent, MonitoringSnapshot
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.user import User
from app.schemas.administration import ActivationRequest, ActivationResponse, AuditPage, MembershipPage, MonitoringResponse, OrganizationIdentity
from app.services.admin_queries import audit_cursor, decode_audit_cursor, serialize_audit
from app.services.audit_service import ACTIONS
from app.services.monitoring_state import snapshot_view
from app.services.organization_activation import activate_organization
from app.services.subscription_service import now_utc, problem, utc

from app.models.administration import MonitoringIncident
from app.models.organization_request import OrganizationRequest
from app.models.subscription import SimulatedPayment, Subscription
from app.schemas.organization import OrganizationResponse
from app.schemas.organization_request import OrganizationRequestResponse
from app.schemas.subscription import PaymentResponse
from app.schemas.user import UserResponse
from sqlalchemy import case, exists, func
from pydantic import BaseModel, ConfigDict


router = APIRouter(prefix="/admin", tags=["Administration"])
Positive = Annotated[int | None, Query(gt=0)]
Limit = Annotated[int, Query(ge=1, le=100)]


def require_platform(actor: Actor):
    if not actor.is_platform_admin or not actor.is_active:
        raise problem("forbidden", "Accès refusé.", 403)
    return actor


PlatformActor = Annotated[User, Depends(require_platform)]


@router.get("/audit-events", response_model=AuditPage)
def audit_events(db: Database, actor: PlatformActor, organization_id: Positive = None, actor_id: Positive = None,
                 action: str | None = None, resource_type: str | None = None, resource_id: Positive = None,
                 start: datetime | None = None, end: datetime | None = None, limit: Limit = 30,
                 cursor: Annotated[str | None, Query(max_length=160)] = None):
    end = end if end is not None else now_utc()
    if end.tzinfo is None or (start is not None and start.tzinfo is None):
        raise problem("invalid_audit_window", "Les dates doivent préciser un fuseau.", 422)
    end = utc(end)
    if start is None:
        start = end - timedelta(days=min(30, (end.date() - datetime.min.date()).days))
    start = utc(start)
    if not timedelta(0) < end - start <= timedelta(days=366):
        raise problem("invalid_audit_window", "La période doit couvrir au plus 366 jours.", 422)
    if (action is not None and action not in ACTIONS
        or resource_type is not None and resource_type not in {resource for resource, _ in ACTIONS.values()}):
        raise problem("invalid_audit_filter", "Filtre d’audit invalide.", 422)
    query = select(AuditEvent).where(AuditEvent.occurred_at >= start, AuditEvent.occurred_at < end)
    for column, value in ((AuditEvent.organization_id, organization_id), (AuditEvent.actor_id, actor_id),
                          (AuditEvent.action, action), (AuditEvent.resource_type, resource_type),
                          (AuditEvent.resource_id, resource_id)):
        if value is not None:
            query = query.where(column == value)
    if cursor is not None:
        at, key = decode_audit_cursor(cursor)
        query = query.where(or_(AuditEvent.occurred_at < at,
                                and_(AuditEvent.occurred_at == at, AuditEvent.id < key)))
    rows = db.scalars(query.order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc()).limit(limit + 1)).all()
    page = rows[:limit]
    organizations = organization_identities(db, {row.organization_id for row in page if row.organization_id})
    actor_ids = {row.actor_id for row in page if row.actor_id}
    actors = {row.id: row._asdict() for row in db.execute(
        select(User.id, User.full_name).where(User.id.in_(actor_ids))
    )} if actor_ids else {}
    return {"items": [dict(serialize_audit(row), actor=actors.get(row.actor_id),
                           organization=organizations.get(row.organization_id)) for row in page],
            "next_cursor": audit_cursor(rows[limit - 1]) if len(rows) > limit else None}


@router.get("/memberships", response_model=MembershipPage)
def memberships(db: Database, actor: PlatformActor, organization_id: Positive = None, user_id: Positive = None,
                role: Literal["owner", "admin", "member"] | None = None, membership_active: bool | None = None,
                quota_suspended: bool | None = None, cursor: Positive = None, limit: Limit = 30):
    member = OrganizationMember
    query = select(member.id, member.organization_id, member.user_id, member.role, member.joined_at,
                   member.is_active.label("membership_active"), member.quota_suspended,
                   User.is_active.label("user_active"), Organization.is_active.label("organization_active"),
                   User.full_name, Organization.name, Organization.logo_url).join(
        User, User.id == member.user_id
    ).join(Organization, Organization.id == member.organization_id)
    for column, value in ((member.organization_id, organization_id), (member.user_id, user_id),
                          (member.role, role), (member.is_active, membership_active),
                          (member.quota_suspended, quota_suspended)):
        if value is not None:
            query = query.where(column == value)
    if cursor is not None:
        query = query.where(member.id < cursor)
    rows = db.execute(query.order_by(member.id.desc()).limit(limit + 1)).mappings().all()
    return {"items": [dict(row, joined_at=utc(row["joined_at"]),
                           user={"id": row["user_id"], "full_name": row["full_name"]},
                           organization={"id": row["organization_id"], "name": row["name"], "logo_url": row["logo_url"]}) for row in rows[:limit]],
            "next_cursor": rows[limit - 1]["id"] if len(rows) > limit else None}


@router.post("/organizations/{organization_id}/activate", response_model=ActivationResponse)
def activate(organization_id: Annotated[int, Path(gt=0)], payload: ActivationRequest,
             db: Database, actor: PlatformActor):
    return activate_organization(db, organization_id, actor.id, payload.reason_code)


@router.get("/monitoring", response_model=MonitoringResponse)
def monitoring(response: Response, db: Database, actor: PlatformActor):
    response.headers["Cache-Control"] = "private, no-store"
    snapshot = db.get(MonitoringSnapshot, 1)
    if snapshot is None:
        raise HTTPException(503, {"code": "monitoring_unavailable", "message": "Monitoring indisponible."},
                            headers={"Cache-Control": "private, no-store"})
    return snapshot_view(snapshot, now_utc())

class PlatformUser(UserResponse):
    is_platform_admin: bool


class PlatformUserListItem(PlatformUser):
    organization_roles: list[Literal["owner", "admin", "member"]]


class PlatformOrganization(OrganizationResponse):
    plan: Literal["free", "pro"] | None
    members_count: int


class PlatformApplicant(BaseModel):
    full_name: str | None
    email: str | None


class PlatformRequest(OrganizationRequestResponse):
    applicant: PlatformApplicant | None = None
    organization: OrganizationIdentity | None = None


class PlatformPayment(PaymentResponse):
    organization: OrganizationIdentity | None = None


def organization_identities(db, ids):
    if not ids:
        return {}
    return {row.id: row._asdict() for row in db.execute(
        select(Organization.id, Organization.name, Organization.logo_url).where(Organization.id.in_(ids))
    )}


def with_organizations(db, rows, schema):
    identities = organization_identities(db, {row.organization_id for row in rows if row.organization_id})
    return [dict(schema.model_validate(row).model_dump(), organization=identities.get(row.organization_id))
            for row in rows]


class IncidentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    component: str
    code: str
    opened_at: datetime
    resolved_at: datetime | None


Offset = Annotated[int, Query(ge=0)]
Search = Annotated[str | None, Query(max_length=150)]


@router.get("/requests", response_model=list[PlatformRequest])
def list_requests(db: Database, actor: PlatformActor, skip: Offset = 0, limit: Limit = 10,
                  search: Search = None, status: Literal["pending", "approved", "rejected"] | None = None,
                  start: datetime | None = None, end: datetime | None = None):
    row = OrganizationRequest
    query = select(row, User.full_name, User.email).outerjoin(User, User.id == row.requested_by)
    if search:
        query = query.where(or_(row.name.icontains(search, autoescape=True),
                                func.coalesce(row.applicant_name, User.full_name).icontains(search, autoescape=True),
                                func.coalesce(row.applicant_email, User.email).icontains(search, autoescape=True)))
    if status is not None:
        query = query.where(row.status == status)
    if start is not None:
        query = query.where(row.created_at >= utc(start))
    if end is not None:
        query = query.where(row.created_at < utc(end))
    rows = db.execute(query.order_by(row.id.desc()).offset(skip).limit(limit)).all()
    organizations = organization_identities(db, {request.organization_id for request, _, _ in rows if request.organization_id})
    return [PlatformRequest(
        **OrganizationRequestResponse.model_validate(request).model_dump(),
        organization=organizations.get(request.organization_id),
        applicant=PlatformApplicant(full_name=request.applicant_name or full_name,
                                    email=request.applicant_email or email)
        if request.applicant_name or full_name or request.applicant_email or email else None,
    ) for request, full_name, email in rows]


def organizations_query():
    members = select(func.count()).select_from(OrganizationMember).where(
        OrganizationMember.organization_id == Organization.id, OrganizationMember.is_active.is_(True)
    ).correlate(Organization).scalar_subquery()
    plan = case((Subscription.ends_at <= now_utc(), "free"), else_=Subscription.plan_code)
    return select(Organization, plan, members).outerjoin(Subscription, Subscription.organization_id == Organization.id), plan


def organization_view(row):
    organization, plan, count = row
    return PlatformOrganization(**OrganizationResponse.model_validate(organization).model_dump(),
                                plan=plan, members_count=count)


@router.get("/organizations", response_model=list[PlatformOrganization])
def list_organizations(db: Database, actor: PlatformActor, skip: Offset = 0, limit: Limit = 10,
                       search: Search = None, active: bool | None = None,
                       plan: Literal["free", "pro"] | None = None, organization_type: Search = None):
    query, effective_plan = organizations_query()
    if search:
        query = query.where(Organization.name.icontains(search, autoescape=True))
    if active is not None:
        query = query.where(Organization.is_active == active)
    if plan is not None:
        query = query.where(effective_plan == plan)
    if organization_type:
        query = query.where(Organization.organization_type.icontains(organization_type, autoescape=True))
    return [organization_view(row) for row in db.execute(query.order_by(Organization.id.desc()).offset(skip).limit(limit))]


@router.get("/organizations/{organization_id}", response_model=PlatformOrganization)
def organization_detail(organization_id: int, db: Database, actor: PlatformActor):
    query, _ = organizations_query()
    row = db.execute(query.where(Organization.id == organization_id)).first()
    if row is None:
        raise problem("organization_not_found", "Organisation introuvable.", 404)
    return organization_view(row)


@router.get("/users", response_model=list[PlatformUserListItem])
def list_users(db: Database, actor: PlatformActor, skip: Offset = 0, limit: Limit = 10,
               search: Search = None, email: Search = None, active: bool | None = None,
               organization_id: Positive = None, role: Literal["owner", "admin", "member"] | None = None):
    query = select(User)
    if search:
        query = query.where(or_(User.full_name.icontains(search, autoescape=True),
                                User.email.icontains(search, autoescape=True)))
    if email:
        query = query.where(User.email.icontains(email, autoescape=True))
    if active is not None:
        query = query.where(User.is_active == active)
    if organization_id is not None or role is not None:
        member = OrganizationMember
        conditions = [member.user_id == User.id]
        if organization_id is not None:
            conditions.append(member.organization_id == organization_id)
        if role is not None:
            conditions.append(member.role == role)
        query = query.where(exists().where(*conditions))
    rows = db.scalars(query.order_by(User.id.desc()).offset(skip).limit(limit)).all()
    if not rows:
        return []
    roles = {}
    for user_id, member_role in db.execute(
        select(OrganizationMember.user_id, OrganizationMember.role).where(
            OrganizationMember.user_id.in_([row.id for row in rows]), OrganizationMember.is_active.is_(True),
        ).distinct().order_by(OrganizationMember.user_id, OrganizationMember.role)
    ):
        roles.setdefault(user_id, []).append(member_role)
    return [PlatformUserListItem(**PlatformUser.model_validate(row).model_dump(),
                                 organization_roles=roles.get(row.id, [])) for row in rows]


@router.get("/transactions", response_model=list[PlatformPayment])
def transactions(db: Database, actor: PlatformActor, skip: Offset = 0, limit: Limit = 10,
                 reference: Search = None, organization_id: Positive = None,
                 status: Literal["success", "failed"] | None = None,
                 start: datetime | None = None, end: datetime | None = None):
    row = SimulatedPayment
    query = select(row)
    if reference:
        query = query.where(row.reference.icontains(reference, autoescape=True))
    if organization_id is not None:
        query = query.where(row.organization_id == organization_id)
    if status is not None:
        query = query.where(row.status == status)
    if start is not None:
        query = query.where(row.created_at >= utc(start))
    if end is not None:
        query = query.where(row.created_at < utc(end))
    rows = db.scalars(query.order_by(row.id.desc()).offset(skip).limit(limit)).all()
    return with_organizations(db, rows, PaymentResponse)


@router.get("/monitoring/incidents", response_model=list[IncidentItem])
def incidents(db: Database, actor: PlatformActor, skip: Offset = 0, limit: Limit = 10,
              component: Search = None, open_only: bool | None = None):
    row = MonitoringIncident
    query = select(row).where(row.opened_at.is_not(None))
    if component:
        query = query.where(row.component == component)
    if open_only is not None:
        query = query.where(row.resolved_at.is_(None) if open_only else row.resolved_at.is_not(None))
    return db.scalars(query.order_by(row.id.desc()).offset(skip).limit(limit)).all()


@router.get("/users/{user_id}", response_model=PlatformUser)
def user_detail(user_id: int, db: Database, actor: PlatformActor):
    user = db.get(User, user_id)
    if user is None:
        raise problem("user_not_found", "Utilisateur introuvable.", 404)
    return user
