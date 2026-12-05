"""Organization activation under the same tenant lock as admission and quotas."""
from sqlalchemy import select, update

from app.models.knowledge import KnowledgeDocument
from app.models.notification import MailDispatch
from app.models.organization_invitation import OrganizationInvitation
from app.models.organization_member import OrganizationMember
from app.models.public_portal import PortalMail, PublicDeposit, PublicTracking, PublicTrackingSession
from app.models.ticket import Ticket
from app.models.ticket_workflow import TicketEvent, TicketNotice
from app.models.user import User
from app.services.audit_service import record_audit
from app.services.notification_service import notify_platform
from app.services.subscription_service import SubscriptionService, now_utc, problem


def invalidate_access(db, organization_id, now):
    tickets = select(Ticket.id).where(Ticket.organization_id == organization_id)
    deposits = select(PublicDeposit.id).where(PublicDeposit.organization_id == organization_id)
    invitations = select(OrganizationInvitation.id).where(OrganizationInvitation.organization_id == organization_id)
    events = select(TicketEvent.id).where(TicketEvent.organization_id == organization_id)
    # Match delivery lock order: mail row, then tracking or invitation.
    db.execute(update(PortalMail).where(PortalMail.nonce.is_not(None), PortalMail.sent_at.is_(None),
        (PortalMail.deposit_id.in_(deposits) | PortalMail.ticket_id.in_(tickets))).values(nonce=None, expires_at=now))
    db.execute(update(MailDispatch).where(MailDispatch.kind == "invitation", MailDispatch.resource_id.in_(invitations),
        MailDispatch.sent_at.is_(None), MailDispatch.discarded_at.is_(None)).values(nonce=None, discarded_at=now))
    db.execute(update(TicketNotice).where(TicketNotice.event_id.in_(events), TicketNotice.audience == "client",
                                          TicketNotice.sent_at.is_(None)).values(attempts=5))
    db.execute(update(OrganizationInvitation).where(OrganizationInvitation.id.in_(invitations),
                                                   OrganizationInvitation.status == "pending").values(status="revoked"))
    db.execute(update(PublicDeposit).where(PublicDeposit.id.in_(deposits), PublicDeposit.confirmed_at.is_(None),
                                           PublicDeposit.expires_at > now).values(expires_at=now))
    db.execute(update(PublicTracking).where(PublicTracking.ticket_id.in_(tickets))
               .values(link_expires_at=now, last_recovery_at=None))
    db.execute(update(PublicTrackingSession).where(PublicTrackingSession.ticket_id.in_(tickets),
                                                    PublicTrackingSession.expires_at > now).values(expires_at=now))


def activate_organization(db, organization_id, actor_id, reason_code):
    service = SubscriptionService(db, organization_id)
    org = service.lock()
    actor = db.get(User, actor_id, populate_existing=True)
    if actor is None or not actor.is_active or not actor.is_platform_admin:
        raise problem("forbidden", "Accès refusé.", 403)
    if org.is_active:
        raise problem("organization_already_active", "L’organisation est déjà active.")
    owners = list(db.scalars(select(OrganizationMember).where(
        OrganizationMember.organization_id == org.id, OrganizationMember.role == "owner",
        OrganizationMember.is_active.is_(True),
    )))
    owner = db.get(User, owners[0].user_id, with_for_update=True) if len(owners) == 1 else None
    if owner is None or not owner.is_active or owners[0].quota_suspended:
        raise problem("owner_recovery_required", "Le rétablissement de l’Owner est nécessaire.")

    subscription, plan, _ = service.effective(preserve_suspensions=True, redistribute_tickets=False)
    for role, limit, flag in (("admin", plan.admins, "admin_selection_required"),
                              ("member", plan.agents, "agent_selection_required")):
        operational = [member for member in db.scalars(service.members(role)) if not member.quota_suspended]
        if len(operational) > limit:
            setattr(subscription, flag, True)
            for member in operational:
                member.quota_suspended = True
    operational_documents = list(db.scalars(service.documents().where(KnowledgeDocument.quota_suspended.is_(False))))
    if len(operational_documents) > plan.documents:
        subscription.document_selection_required = True
        for document in operational_documents:
            service.suspend_document(document, True)

    activated_at = now_utc()
    invalidate_access(db, org.id, activated_at)
    org.is_active = True
    audit = record_audit(db, "organization_activated", org.id, actor_id=actor_id, organization_id=org.id,
                         details={"reason_code": reason_code})
    db.flush()
    notify_platform(db, f"audit:{audit.id}", "organization_activated", data={"organization_id": org.id})
    result = {"organization_id": org.id, "is_active": True, "activated_at": activated_at, "audit_event_id": audit.id}
    db.commit()
    return result
