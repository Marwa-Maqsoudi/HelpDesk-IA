"""Dispatch and persist ticket classification without overwriting human fields."""

from datetime import datetime, timedelta, timezone
import logging
import os
from uuid import uuid4

from app.ai.classification.classifier import classify_ticket
from app.database import SessionLocal
from app.models.organization import Organization
from app.models.ticket import Ticket
from app.repositories.ticket_repository import get_ticket_by_id


logger = logging.getLogger(__name__)


def prepare_classification(ticket: Ticket) -> str:
    modified = ticket.updated_at
    if modified is not None and modified.tzinfo is None:
        modified = modified.replace(tzinfo=timezone.utc)
    if (
        ticket.classification_status == "processing" and modified is not None
        and modified > datetime.now(timezone.utc) - timedelta(minutes=10)
    ):
        raise ValueError("Une classification est déjà en cours.")
    ticket.classification_status = "pending"
    ticket.classification_run = uuid4().hex
    ticket.classification_error = None
    return ticket.classification_run


def enqueue_classification(organization_id: int, ticket_id: int, run_id: str) -> None:
    try:
        from redis import Redis
        from rq import Queue, Retry

        connection = Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
                                    socket_connect_timeout=2, socket_timeout=3)
        Queue("ticket-ai", connection=connection).enqueue(
            classify_job, organization_id, ticket_id, run_id, retry=Retry(max=2), job_timeout=180,
        )
    except Exception as error:
        logger.warning("Classification du ticket %s non planifiée (%s).", ticket_id, type(error).__name__)
        with SessionLocal.begin() as db:
            ticket = get_ticket_by_id(db, ticket_id, organization_id, lock=True)
            if ticket is not None and ticket.classification_run == run_id and ticket.classification_status == "pending":
                ticket.classification_status = "failed"
                ticket.classification_error = "File indisponible. Relancez la classification."


def classify_job(organization_id: int, ticket_id: int, run_id: str) -> None:
    with SessionLocal.begin() as db:
        ticket = get_ticket_by_id(db, ticket_id, organization_id, lock=True)
        org = db.get(Organization, organization_id)
        if (
            ticket is None or ticket.status not in {"pending", "in_progress"} or ticket.classification_run != run_id
            or ticket.classification_status not in {"pending", "failed"}
        ):
            return
        if org is None or not org.is_active:
            ticket.classification_status = "failed"
            ticket.classification_error = "Organisation inactive."
            return
        ticket.classification_status = "processing"
        subject, description = ticket.subject, ticket.description

    try:
        result = classify_ticket(subject, description)
    except Exception as error:
        with SessionLocal.begin() as db:
            ticket = get_ticket_by_id(db, ticket_id, organization_id, lock=True)
            if ticket is not None and ticket.classification_run == run_id:
                ticket.classification_status = "failed"
                ticket.classification_error = "La classification a échoué. Vérifiez les modèles locaux."
        logger.warning("Classification du ticket %s en échec (%s).", ticket_id, type(error).__name__)
        raise

    with SessionLocal.begin() as db:
        ticket = get_ticket_by_id(db, ticket_id, organization_id, lock=True)
        if ticket is None or ticket.status not in {"pending", "in_progress"} or ticket.classification_run != run_id:
            return
        org = db.get(Organization, organization_id)
        if org is None or not org.is_active or (ticket.subject, ticket.description) != (subject, description):
            ticket.classification_status = "failed"
            ticket.classification_error = "Le ticket a changé pendant la classification."
            return

        previous = ticket.classification_details or {}
        manual_fields = previous.get("manual_fields", [])
        result["manual_fields"] = manual_fields
        for field in ("category", "intent", "urgency", "language"):
            current = getattr(ticket, field)
            if field not in manual_fields and (current is None or current == previous.get(field)):
                setattr(ticket, field, result[field])
        ticket.classification_details = result
        ticket.classification_status = "classified"
        ticket.classification_error = None
        ticket.classified_at = datetime.now(timezone.utc)
        agent_id = ticket.assigned_to

    if agent_id is not None and os.environ.get("OLLAMA_URL"):
        from fastapi import HTTPException

        from app.services.ticket_answer_service import TicketAnswerService
        from app.services.ticket_generation_service import enqueue_generation

        try:
            with SessionLocal() as db:
                answer = TicketAnswerService(db, organization_id, ticket_id, agent_id).prepare_generation()
                answer_id = answer.id
            enqueue_generation(organization_id, answer_id)
        except HTTPException as error:
            logger.info("Pas de génération automatique pour le ticket %s (%s).", ticket_id, error.status_code)
