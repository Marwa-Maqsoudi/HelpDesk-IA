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
from app.schemas.administration import ActivationRequest, ActivationResponse, AuditPage, MembershipPage, MonitoringResponse
from app.services.admin_queries import audit_cursor, decode_audit_cursor, serialize_audit
from app.services.audit_service import ACTIONS
from app.services.monitoring_state import snapshot_view
from app.services.organization_activation import activate_organization
from app.services.subscription_service import now_utc, problem, utc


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
    return {"items": [serialize_audit(row) for row in rows[:limit]],
            "next_cursor": audit_cursor(rows[limit - 1]) if len(rows) > limit else None}


@router.get("/memberships", response_model=MembershipPage)
def memberships(db: Database, actor: PlatformActor, organization_id: Positive = None, user_id: Positive = None,
                role: Literal["owner", "admin", "member"] | None = None, membership_active: bool | None = None,
                quota_suspended: bool | None = None, cursor: Positive = None, limit: Limit = 30):
    member = OrganizationMember
    query = select(member.id, member.organization_id, member.user_id, member.role, member.joined_at,
                   member.is_active.label("membership_active"), member.quota_suspended,
                   User.is_active.label("user_active"), Organization.is_active.label("organization_active")).join(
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
    return {"items": [dict(row, joined_at=utc(row["joined_at"])) for row in rows[:limit]],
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
