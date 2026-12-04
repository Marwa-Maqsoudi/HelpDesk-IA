from collections import Counter
from uuid import uuid4

from sqlalchemy import select, update

from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.organization_member import OrganizationMember
from app.models.ticket import Ticket
from app.models.ticket_answer import TicketAnswer
from app.models.ticket_workflow import TicketEvent, TicketNotice, TicketProcessing, TicketPublication
from app.models.user import User
from app.repositories.organization_member_repository import get_active_members
from app.repositories.ticket_repository import get_ticket_by_id
from app.services.notification_service import ticket_notification
from app.services.subscription_service import SubscriptionService, now_utc, problem


ACTIVE = ("pending", "in_progress")


def event(db, ticket, kind, *, actor=None, actor_type="system", details=None, public=False, audience=None):
    row = TicketEvent(ticket_id=ticket.id, organization_id=ticket.organization_id,
                      kind=kind, actor_id=actor, actor_type="user" if actor else actor_type,
                      details=details or {}, public=public)
    db.add(row)
    if audience == "client" or kind in {
        "confirmed", "assigned", "reassigned", "reopened", "processing_completed", "processing_failed",
    }:
        db.flush()
        ticket_notification(db, ticket, row)
    if audience == "client":
        db.add(TicketNotice(event_id=row.id, audience="client", due_at=now_utc()))
    return row


def authorized_ticket(db, organization_id, ticket_id, actor_id, *, archived=False, lock=False):
    subscription = SubscriptionService(db, organization_id)
    org = subscription.lock()
    actor = db.get(User, actor_id, populate_existing=True)
    member = db.scalar(select(OrganizationMember).where(
        OrganizationMember.organization_id == organization_id, OrganizationMember.user_id == actor_id,
        OrganizationMember.is_active.is_(True),
    ).execution_options(populate_existing=True))
    if not org.is_active or actor is None or not actor.is_active or member is None:
        raise problem("ticket_forbidden", "Accès refusé.", 403)
    subscription.require_operational(member)
    ticket = get_ticket_by_id(db, ticket_id, organization_id, include_deleted=archived, lock=lock)
    if ticket is None or (member.role == "member" and ticket.assigned_to != actor_id):
        raise problem("ticket_not_found", "Ticket introuvable.", 404)
    return ticket, member.role


def require_ticket_version(ticket, expected_version):
    if ticket.business_version != expected_version:
        raise problem("stale_ticket_version", "Le ticket a changé. Actualisez-le avant de réessayer.")


def invalidate_ai_proposals(db, ticket):
    # Preserve the original cycle, review and validation timestamps for audit.
    db.execute(update(TicketAnswer).where(
        TicketAnswer.ticket_id == ticket.id, TicketAnswer.workflow_cycle == ticket.workflow_cycle,
        TicketAnswer.origin == "ai", TicketAnswer.review_status != "corrected",
        TicketAnswer.obsolete_at.is_(None),
        ~select(TicketPublication.id).where(TicketPublication.answer_id == TicketAnswer.id).exists(),
    ).values(obsolete_at=now_utc()))


def sources_are_current(db, organization_id, sources, *, check_content=False):
    if not sources:
        return False
    chunks = {chunk.id: chunk for chunk in db.scalars(select(KnowledgeChunk).join(KnowledgeDocument).where(
        KnowledgeChunk.id.in_({source.chunk_id for source in sources}),
        KnowledgeDocument.organization_id == organization_id,
        KnowledgeDocument.is_active.is_(True), KnowledgeDocument.quota_suspended.is_(False),
        KnowledgeDocument.status == "ready",
    ))}
    return all(
        source.chunk_id in chunks and chunks[source.chunk_id].document_id == source.document_id
        and (chunks[source.chunk_id].content == source.content if check_content
             else chunks[source.chunk_id].content.strip().startswith(source.source_excerpt.strip()))
        for source in sources
    )


def queue_processing(db, ticket, *, stage=None, force=False):
    if ticket.assigned_to is None or ticket.status not in ACTIVE or ticket.is_deleted:
        if force:
            raise problem("processing_ineligible", "Ticket non éligible.")
        return None
    job = db.get(TicketProcessing, ticket.id)
    if job and not force:
        return job
    if job is None:
        job = TicketProcessing(ticket_id=ticket.id)
        db.add(job)
    stage = stage or ("retrieving" if ticket.classification_status == "classified" else "classifying")
    if stage != "generating" or job.passages is None:
        stage = "retrieving" if stage == "generating" else stage
        job.passages = None
    ticket.classification_run = None
    job.stage = stage
    job.state = "queued"
    job.revision = uuid4().hex
    job.attempts = 0
    job.due_at = now_utc()
    job.lease_until = None
    job.error_code = None
    job.result = None
    return job


def assign(db, ticket, target, actor_id=None):
    old = ticket.assigned_to
    if old == target:
        return
    ticket.assigned_to = target
    ticket.business_version += 1
    event(db, ticket, "assigned" if old is None else "reassigned", actor=actor_id,
          details={"from": old, "to": target}, audience="agent" if target else None)
    job = db.get(TicketProcessing, ticket.id)
    if job and job.state not in {"completed", "failed"}:
        queue_processing(db, ticket, stage=job.stage, force=target is not None)
        if target is None:
            job.state = "skipped"
            job.result = "unassigned"
            job.revision = uuid4().hex
    elif job is None:
        queue_processing(db, ticket)


def redistribute(db, organization_id):
    # Callers serialize mutations with the organization lock.
    db.flush()
    agents = get_active_members(db, organization_id)
    ids = {m.user_id for m in agents}
    tickets = list(db.scalars(select(Ticket).where(
        Ticket.organization_id == organization_id, Ticket.is_deleted.is_(False), Ticket.status.in_(ACTIVE)
    ).order_by(Ticket.id).with_for_update()))
    load = Counter(t.assigned_to for t in tickets if t.assigned_to in ids)
    for ticket in tickets:
        if ticket.assigned_to is None or ticket.assigned_to in ids:
            continue
        target = min(agents, key=lambda m: (load[m.user_id], m.id)).user_id if agents else None
        assign(db, ticket, target)
        if target is not None:
            load[target] += 1
    db.flush()


def transition(db, ticket, role, actor_id, target, reason=None):
    source = ticket.status
    if source == "pending" and target == "in_progress":
        if role != "member":
            raise problem("start_forbidden", "Démarrage réservé à l’Agent affecté.", 403)
        kind = "started"
    elif source == "resolved" and target == "closed":
        kind = "closed"
    elif source in {"closed", "resolved"} and target == "in_progress" and role in {"admin", "owner"}:
        if not reason or not reason.strip():
            raise problem("reason_required", "Un motif est obligatoire.", 422)
        kind = "reopened"
        ticket.workflow_cycle += 1
    else:
        raise problem("invalid_transition", "Transition de ticket interdite.")
    ticket.status = target
    ticket.business_version += 1
    event(db, ticket, kind, actor=actor_id, details={"from": source, "to": target, "reason": reason},
          public=True, audience="client" if kind == "reopened" else None)
    if kind == "reopened":
        redistribute(db, ticket.organization_id)
        if ticket.assigned_to is not None:
            queue_processing(db, ticket, force=True)
