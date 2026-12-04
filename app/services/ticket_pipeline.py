"""Durable task state and expiring claims for the RQ ticket pipeline."""
import logging
import os
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import select

from app.ai.classification.classifier import classify_ticket
from app.ai.generation.provider import OllamaProvider, PROMPT_VERSION, build_context
from app.database import SessionLocal
from app.models.organization import Organization
from app.models.ticket import Ticket
from app.models.ticket_answer import TicketAnswer, TicketAnswerSource
from app.models.ticket_workflow import TicketProcessing
from app.repositories.organization_member_repository import get_active_members
from app.schemas.knowledge import KnowledgeSearchPassage
from app.services.knowledge_service import KnowledgeService
from app.services.subscription_service import SubscriptionService, now_utc, utc
from app.services.ticket_workflow_service import ACTIVE, event, sources_are_current


logger = logging.getLogger(__name__)
TIMEOUT = 300
CLAIM_SECONDS = 360


def _locked(db, ticket_id):
    organization_id = db.scalar(select(Ticket.organization_id).where(Ticket.id == ticket_id))
    if organization_id is None:
        return None, None
    org = db.get(Organization, organization_id, with_for_update=True, populate_existing=True)
    SubscriptionService(db, organization_id).effective()
    ticket = db.get(Ticket, ticket_id, with_for_update=True, populate_existing=True)
    job = db.get(TicketProcessing, ticket_id, with_for_update=True, populate_existing=True)
    if job is None:
        return None, None
    eligible = (org.is_active and not ticket.is_deleted and ticket.status in ACTIVE
                and ticket.assigned_to in {m.user_id for m in get_active_members(db, organization_id)})
    if not eligible:
        if job.state not in {"completed", "failed", "skipped"}:
            job.state = "skipped"
            job.result = "ineligible"
            job.lease_until = None
        return None, None
    return ticket, job


def _retry(db, ticket, job, code):
    job.error_code = code
    job.lease_until = None
    job.revision = uuid4().hex
    job.state = "queued" if job.attempts < 3 else "failed"
    job.due_at = now_utc() + timedelta(seconds=30 if job.attempts == 1 else 120)
    event(db, ticket, "processing_failed", details={"stage": job.stage, "code": code, "attempt": job.attempts})


def _refresh_retrieval(job):
    job.stage, job.state, job.passages = "retrieving", "queued", None
    job.lease_until = None
    job.attempts = 0
    job.error_code = None
    job.revision = uuid4().hex
    job.due_at = now_utc()


def execute_stage(ticket_id, revision):
    with SessionLocal.begin() as db:
        ticket, job = _locked(db, ticket_id)
        if job is None or job.revision != revision or job.state != "queued" or utc(job.due_at) > now_utc():
            return
        stage = job.stage
        passages = [KnowledgeSearchPassage.model_validate(row) for row in job.passages or []]
        if stage == "generating" and not sources_are_current(db, ticket.organization_id, passages, check_content=True):
            _refresh_retrieval(job)
            return
        job.attempts += 1
        job.state = stage
        job.lease_until = now_utc() + timedelta(seconds=CLAIM_SECONDS)
        org_id, actor, cycle = ticket.organization_id, ticket.assigned_to, ticket.workflow_cycle
        subject, description, language = ticket.subject, ticket.description, ticket.language
    question = f"{subject}\n{description}"
    try:
        if stage == "classifying":
            result = classify_ticket(subject, description)
        elif stage == "retrieving":
            with SessionLocal() as db:
                result = KnowledgeService(db, actor, org_id).search(question[:2400], limit=8, truncate=True)
        else:
            provider = OllamaProvider()
            result = provider.generate(question, language, build_context(passages))
    except Exception as error:
        logger.warning("Traitement du ticket %s en échec (%s).", ticket_id, type(error).__name__)
        with SessionLocal.begin() as db:
            ticket, job = _locked(db, ticket_id)
            if job is not None and job.revision == revision and job.state == stage:
                _retry(db, ticket, job, f"{stage}_unavailable")
        return

    with SessionLocal.begin() as db:
        ticket, job = _locked(db, ticket_id)
        if job is None or job.revision != revision or job.state != stage:
            return
        if (ticket.assigned_to, ticket.workflow_cycle, ticket.subject, ticket.description) != (actor, cycle, subject, description):
            job.state = "skipped"
            job.result = "obsolete"
            job.lease_until = None
            return
        job.lease_until = None
        job.error_code = None
        if stage == "classifying":
            previous = ticket.classification_details or {}
            manual = previous.get("manual_fields", [])
            for field in ("category", "intent", "urgency", "language"):
                if field not in manual and (getattr(ticket, field) is None or getattr(ticket, field) == previous.get(field)):
                    setattr(ticket, field, result[field])
            ticket.classification_details = {**result, "manual_fields": manual}
            ticket.classification_status = "classified"
            ticket.classification_error = None
            ticket.classified_at = now_utc()
            event(db, ticket, "classified")
            job.stage, job.state = "retrieving", "queued"
        elif stage == "retrieving":
            job.passages = [p.model_dump(mode="json") for p in result]
            event(db, ticket, "retrieved", details={"count": len(result)})
            if result:
                job.stage, job.state = "generating", "queued"
            else:
                job.state, job.result = "completed", "abstained"
                event(db, ticket, "processing_completed", details={"result": "abstained"}, audience="agent")
        elif not sources_are_current(db, org_id, passages, check_content=True):
            _refresh_retrieval(job)
            return
        else:
            answer = TicketAnswer(ticket_id=ticket.id, requested_by=actor, origin="ai", workflow_cycle=cycle,
                                  generation_status=result.status, review_status="pending",
                                  generated_text=result.text if result.status == "generated" else None,
                                  language=result.language, abstention_reason=result.abstention_reason,
                                  rag_dependencies=job.passages,
                                  model_name=provider.model_name, model_version=provider.model_version,
                                  prompt_version=PROMPT_VERSION)
            db.add(answer)
            db.flush()
            for p in passages:
                if p.chunk_id in result.source_ids:
                    db.add(TicketAnswerSource(answer_id=answer.id, chunk_id=p.chunk_id, document_id=p.document_id,
                                             document_name=p.document_name, page_number=p.page_number,
                                             section_title=p.section_title, retrieval_score=p.score, rank=p.rank,
                                             source_excerpt=p.content))
            job.state = "completed"
            job.result = result.status
            event(db, ticket, "processing_completed", details={"answer_id": answer.id, "result": job.result},
                  audience="agent")
        job.attempts = 0
        job.revision = uuid4().hex
        job.due_at = now_utc()


def poll_ticket_processing(sessions=SessionLocal):
    now = now_utc()
    with sessions() as db:
        ids = list(db.scalars(select(TicketProcessing.ticket_id).where(
            ((TicketProcessing.state == "queued") & (TicketProcessing.due_at <= now)) |
            (TicketProcessing.lease_until <= now),
        ).order_by(TicketProcessing.due_at, TicketProcessing.ticket_id).limit(50)))
    for ticket_id in ids:
        with sessions.begin() as db:
            ticket, job = _locked(db, ticket_id)
            if job is None:
                continue
            if job.lease_until and utc(job.lease_until) <= now:
                _retry(db, ticket, job, "worker_interrupted")
            if job.state != "queued" or utc(job.due_at) > now:
                continue
            revision = job.revision
        try:
            from redis import Redis
            from rq import Queue
            with Redis.from_url(os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0"),
                                socket_timeout=2, socket_connect_timeout=2) as redis:
                queue = Queue("ticket-ai", connection=redis)
                job_id = f"ticket-{ticket_id}-{revision}"
                if queue.fetch_job(job_id) is None:
                    queue.enqueue(execute_stage, ticket_id, revision, job_id=job_id, job_timeout=TIMEOUT,
                                  result_ttl=60, failure_ttl=60)
        except Exception as error:
            logger.warning("File IA indisponible pour le ticket %s (%s).", ticket_id, type(error).__name__)
            return
