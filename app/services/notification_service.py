"""Transactional fan-out and current-permission filters for the inbox."""
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models.notification import Notification
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.ticket import Ticket
from app.models.user import User


def insert_once(db, model, values, columns):
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    db.execute(insert(model).values(values).on_conflict_do_nothing(index_elements=columns))


def notify_roles(db, event_key, kind, organization_id, roles, *, data=None, recipient_id=None, ticket_id=None):
    filters = [
        OrganizationMember.organization_id == organization_id, OrganizationMember.role.in_(roles),
        OrganizationMember.is_active.is_(True), OrganizationMember.quota_suspended.is_(False),
        User.is_active.is_(True), Organization.is_active.is_(True),
    ]
    if recipient_id is not None:
        filters.append(OrganizationMember.user_id == recipient_id)
    recipients = db.execute(select(OrganizationMember.user_id, OrganizationMember.role).join(
        User, User.id == OrganizationMember.user_id
    ).join(Organization, Organization.id == OrganizationMember.organization_id).where(*filters).order_by(
        OrganizationMember.user_id
    )).all()
    if recipients:
        insert_once(db, Notification, [
            dict(event_key=event_key, recipient_id=user_id, required_role=role, kind=kind,
                 organization_id=organization_id, ticket_id=ticket_id, scope="organization", data=data or {})
            for user_id, role in recipients
        ], ["event_key", "recipient_id"])


def notify_personal(db, user_id, event_key, kind, *, data=None):
    if user_id and db.scalar(select(User.id).where(User.id == user_id, User.is_active.is_(True))):
        insert_once(db, Notification, dict(event_key=event_key, recipient_id=user_id, kind=kind,
                                          scope="personal", data=data or {}), ["event_key", "recipient_id"])


def notify_platform(db, event_key, kind, *, data=None):
    ids = db.scalars(select(User.id).where(User.is_active.is_(True), User.is_platform_admin.is_(True))
                     .order_by(User.id)).all()
    if ids:
        insert_once(db, Notification, [
            dict(event_key=event_key, recipient_id=user_id, kind=kind, scope="platform", data=data or {})
            for user_id in ids
        ], ["event_key", "recipient_id"])


def ticket_notification(db, ticket, row):
    kind = {
        "assigned": "ticket_assigned", "reassigned": "ticket_reassigned", "reopened": "ticket_reopened",
        "confirmed": "ticket_confirmed", "assignment_missing": "ticket_unassigned",
    }.get(row.kind)
    if row.kind == "processing_completed" and row.details.get("result") == "generated":
        kind = "ai_proposal_available"
    if row.kind == "processing_failed" and row.details.get("attempt") == 3:
        kind = "ai_processing_failed"
    if not kind:
        return
    key = f"ticket-event:{row.id}"
    if row.kind == "confirmed":
        kind = "ticket_unassigned" if ticket.assigned_to is None else kind
        notify_roles(db, key, kind, ticket.organization_id, ("admin", "owner"),
                     data={"confirmed": True, "unassigned": ticket.assigned_to is None}, ticket_id=ticket.id)
    elif row.kind == "assignment_missing" or (row.kind == "reassigned" and ticket.assigned_to is None):
        notify_roles(db, key, "ticket_unassigned", ticket.organization_id, ("admin", "owner"), ticket_id=ticket.id)
    elif ticket.assigned_to is not None:
        notify_roles(db, key, kind, ticket.organization_id, ("member",),
                     recipient_id=ticket.assigned_to, ticket_id=ticket.id)


def visible_notifications(actor_id, organization_id=None, scope=None):
    member = select(OrganizationMember.id).join(Organization).where(
        OrganizationMember.organization_id == Notification.organization_id,
        OrganizationMember.user_id == Notification.recipient_id,
        OrganizationMember.role == Notification.required_role,
        OrganizationMember.is_active.is_(True), OrganizationMember.quota_suspended.is_(False),
        Organization.is_active.is_(True),
    ).exists()
    assignment = select(Ticket.id).where(Ticket.id == Notification.ticket_id,
                                         Ticket.organization_id == Notification.organization_id,
                                         Ticket.assigned_to == Notification.recipient_id).exists()
    platform = select(User.id).where(User.id == Notification.recipient_id, User.is_platform_admin.is_(True)).exists()
    access = (
        ((Notification.scope == "organization") & member &
         ((Notification.required_role != "member") | Notification.ticket_id.is_(None) | assignment))
        | ((Notification.scope == "platform") & platform)
        | ((Notification.scope == "personal") & Notification.organization_id.is_(None))
    )
    predicates = [Notification.recipient_id == actor_id, access]
    if organization_id is not None:
        predicates.append(Notification.organization_id == organization_id)
    if scope is not None:
        predicates.append(Notification.scope == scope)
    return predicates
