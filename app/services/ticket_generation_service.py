"""Generate a versioned proposal after a ticket and its sources are available."""

from time import perf_counter
import logging
import os

from fastapi import HTTPException
from sqlalchemy import select

from app.ai.generation.provider import OllamaProvider, PROMPT_VERSION, build_context
from app.database import SessionLocal
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.ticket import Ticket
from app.models.ticket_answer import TicketAnswer, TicketAnswerSource
from app.services.knowledge_service import KnowledgeService
from app.services.ticket_answer_service import TicketAnswerService


logger = logging.getLogger(__name__)


def _locked_answer(db, organization_id: int, answer_id: int):
    return db.scalar(
        select(TicketAnswer).join(Ticket, TicketAnswer.ticket_id == Ticket.id)
        .where(TicketAnswer.id == answer_id, Ticket.organization_id == organization_id)
        .with_for_update(of=TicketAnswer)
        .execution_options(populate_existing=True)
    )


def enqueue_generation(organization_id: int, answer_id: int) -> None:
    try:
        from redis import Redis
        from rq import Queue

        connection = Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
                                    socket_connect_timeout=2, socket_timeout=3)
        Queue("ticket-ai", connection=connection).enqueue(
            generate_job, organization_id, answer_id, job_timeout=180,
        )
    except Exception as error:
        logger.warning("Enqueue de la proposition %s impossible (%s).", answer_id, type(error).__name__)
        with SessionLocal.begin() as db:
            answer = _locked_answer(db, organization_id, answer_id)
            if answer is not None and answer.generation_status == "pending":
                answer.generation_status = "failed"
                answer.abstention_reason = "queue_unavailable"
                answer.error_message = "File indisponible. Demandez une nouvelle proposition."


def generate_job(organization_id: int, answer_id: int) -> None:
    with SessionLocal.begin() as db:
        answer = _locked_answer(db, organization_id, answer_id)
        if (answer is None or answer.generation_status != "pending"
            or answer.origin != "ai" or answer.obsolete_at is not None):
            return
        answer.generation_status = "processing"
        ticket_id, actor_id = answer.ticket_id, answer.requested_by

    start = perf_counter()
    status, reason, text = "abstained", "generation_unavailable", None
    snapshots = []
    model_name = model_version = language = None
    identity = None
    try:
        with SessionLocal() as db:
            service = TicketAnswerService(db, organization_id, ticket_id, actor_id)
            ticket = service.ticket(write=True)
            identity = (ticket.subject, ticket.description)
            question = "\n".join(identity)
            language = ticket.language
            db.rollback()
            passages = KnowledgeService(db, actor_id, organization_id).search(question[:2400], limit=8, truncate=True)
            context = build_context(passages)
        if context:
            provider = OllamaProvider()
            model_name = provider.model_name
            model_version = provider.model_version
            output = provider.generate(question, language, context)
            status, reason, text = output.status, output.abstention_reason, output.text
            language = output.language or language
            used = set(output.source_ids)
            excerpts = {entry["chunk_id"]: entry["excerpt"] for entry in context}
            snapshots = [
                TicketAnswerSource(
                    answer_id=answer_id, chunk_id=entry.chunk_id, document_id=entry.document_id,
                    document_name=entry.document_name, page_number=entry.page_number,
                    section_title=entry.section_title, retrieval_score=entry.score, rank=entry.rank,
                    source_excerpt=excerpts[entry.chunk_id],
                )
                for entry in passages if entry.chunk_id in used
            ]
        else:
            reason = "insufficient_sources"
    except Exception as error:
        logger.warning("Proposition %s indisponible (%s).", answer_id, type(error).__name__)
        if isinstance(error, HTTPException) and error.status_code in {403, 404}:
            reason = "ticket_unavailable"

    with SessionLocal.begin() as db:
        service = TicketAnswerService(db, organization_id, ticket_id, actor_id)
        try:
            ticket = service.ticket(write=True)
            if identity is not None and identity != (ticket.subject, ticket.description):
                status, reason = "abstained", "ticket_changed"
        except HTTPException:
            status, reason = "abstained", "ticket_unavailable"

        answer = _locked_answer(db, organization_id, answer_id)
        if answer is None or answer.generation_status != "processing" or answer.obsolete_at is not None:
            return
        if status == "generated":
            valid = set(db.scalars(
                select(KnowledgeChunk.id)
                .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
                .where(
                    KnowledgeDocument.organization_id == organization_id,
                    KnowledgeDocument.is_active.is_(True),
                    KnowledgeDocument.quota_suspended.is_(False),
                    KnowledgeDocument.status == "ready",
                    KnowledgeChunk.id.in_([source.chunk_id for source in snapshots]),
                )
            ))
            if valid != {source.chunk_id for source in snapshots} or not snapshots:
                status, reason = "abstained", "sources_changed"

        answer.generation_status = status
        answer.abstention_reason = reason
        answer.model_name = model_name
        answer.model_version = model_version
        answer.language = language
        answer.prompt_version = PROMPT_VERSION
        answer.generation_time_ms = round((perf_counter() - start) * 1000)
        if status == "generated":
            answer.generated_text = text
            answer.rag_dependencies = [passage.model_dump(mode="json") for passage in passages]
            db.add_all(snapshots)
