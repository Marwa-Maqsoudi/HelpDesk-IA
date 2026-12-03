from app.services.subscription_service import SubscriptionService, problem
"""Permission checks and atomic review decisions for ticket answers."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from fastapi import HTTPException

from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.ticket import Ticket
from app.models.ticket_answer import AnswerReview, TicketAnswer, TicketAnswerSource
from app.models.user import User
from app.repositories.ticket_repository import get_ticket_by_id


class TicketAnswerService:
    def __init__(self, db: Session, organization_id: int, ticket_id: int, actor_id: int):
        self.db = db
        self.organization_id = organization_id
        self.ticket_id = ticket_id
        self.actor_id = actor_id

    def ticket(self, *, write: bool = False, assigned_only: bool = True) -> Ticket:
        organization = self.db.get(
            Organization, self.organization_id, populate_existing=True, with_for_update=write
        )
        if organization is None:
            raise HTTPException(404, "Organisation introuvable.")
        actor = self.db.get(User, self.actor_id, populate_existing=True, with_for_update=write)
        if not organization.is_active or actor is None or not actor.is_active:
            raise HTTPException(403, "Organisation ou compte inactif.")
        query = select(OrganizationMember).where(
            OrganizationMember.organization_id == self.organization_id,
            OrganizationMember.user_id == self.actor_id,
            OrganizationMember.is_active.is_(True),
        )
        if write:
            query = query.with_for_update()
        membership = self.db.scalar(query.execution_options(populate_existing=True))
        if membership is None or (write and membership.role != "member"):
            raise HTTPException(403, "Adhésion ou rôle insuffisant.")
        SubscriptionService(self.db, self.organization_id).require_operational(membership)
        ticket = get_ticket_by_id(self.db, self.ticket_id, self.organization_id, lock=write)
        if ticket is None:
            raise HTTPException(404, "Ticket introuvable.")
        if write and assigned_only and ticket.assigned_to != self.actor_id:
            raise HTTPException(403, "L'agent affecté doit effectuer cette opération.")
        return ticket

    def _answer(self, answer_id: int, *, lock: bool = False) -> TicketAnswer:
        query = select(TicketAnswer).where(
            TicketAnswer.id == answer_id, TicketAnswer.ticket_id == self.ticket_id
        ).options(selectinload(TicketAnswer.sources))
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        answer = self.db.scalar(query)
        if answer is None:
            raise HTTPException(404, "Proposition introuvable.")
        return answer

    def list(self, skip: int, limit: int):
        self.ticket()
        return self.db.scalars(
            select(TicketAnswer)
            .where(TicketAnswer.ticket_id == self.ticket_id)
            .options(selectinload(TicketAnswer.sources))
            .order_by(TicketAnswer.id.desc()).offset(skip).limit(limit)
        ).all()

    def detail(self, answer_id: int) -> TicketAnswer:
        self.ticket()
        return self._answer(answer_id)

    def reviews(self, answer_id: int):
        self.detail(answer_id)
        return self.db.scalars(
            select(AnswerReview).where(AnswerReview.ticket_answer_id == answer_id)
        ).all()

    def prepare_generation(self) -> TicketAnswer:
        ticket = self.ticket(write=True)
        answer = TicketAnswer(
            ticket_id=ticket.id, requested_by=self.actor_id, origin="ai",
            generation_status="pending", review_status="pending", language=ticket.language,
        )
        self.db.add(answer)
        self.db.commit()
        self.db.refresh(answer)
        return answer

    def review(self, answer_id: int, decision: str, text: str | None, comment: str | None):
        ticket = self.ticket(write=True)
        answer = self._answer(answer_id, lock=True)
        if answer.generation_status != "generated" or answer.review_status != "pending":
            raise HTTPException(409, "Cette proposition ne peut plus être validée.")
        if decision == "corrected" and not text:
            raise HTTPException(422, "Le texte corrigé est obligatoire.")
        if decision in {"accepted", "corrected"}:
            source_ids = {source.chunk_id for source in answer.sources}
            valid = set(self.db.scalars(
                select(KnowledgeChunk.id)
                .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
                .where(
                    KnowledgeDocument.organization_id == self.organization_id,
                    KnowledgeDocument.is_active.is_(True), KnowledgeDocument.quota_suspended.is_(False), KnowledgeDocument.status == "ready",
                    KnowledgeChunk.id.in_(source_ids),
                )
            ))
            if not source_ids or source_ids != valid:
                raise HTTPException(409, "Les sources ont changé. Générez une nouvelle proposition.")

        answer.review_status = decision
        review = AnswerReview(
            ticket_answer_id=answer.id, reviewed_by=self.actor_id, decision=decision,
            corrected_text=text, comment=comment,
        )
        self.db.add(review)
        if decision in {"accepted", "corrected"}:
            ticket.final_response = text if decision == "corrected" else answer.generated_text
            ticket.ai_suggested_response = answer.generated_text
            ticket.ai_review_status = decision
            ticket.source_references = [
                {"chunk_id": source.chunk_id, "document_id": source.document_id}
                for source in answer.sources
            ]

        self.db.commit()
        self.db.refresh(answer)
        return answer

    def manual(self, text: str, *, assigned_only: bool = True) -> tuple[TicketAnswer, Ticket]:
        ticket = self.ticket(write=True, assigned_only=assigned_only)
        answer = TicketAnswer(
            ticket_id=ticket.id, requested_by=self.actor_id, origin="manual",
            generation_status="generated", review_status="accepted", language=ticket.language,
        )
        self.db.add(answer)
        self.db.flush()
        self.db.add(AnswerReview(
            ticket_answer_id=answer.id, reviewed_by=self.actor_id,
            decision="manual", corrected_text=text,
        ))
        ticket.final_response = text
        ticket.ai_suggested_response = None
        ticket.ai_review_status = None
        ticket.source_references = None
        self.db.commit()
        self.db.refresh(answer)
        self.db.refresh(ticket)
        return answer, ticket
