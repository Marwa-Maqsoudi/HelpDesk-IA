"""Permission checks and atomic review decisions for ticket answers."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from fastapi import HTTPException

from app.models.ticket import Ticket
from app.models.ticket_answer import AnswerReview, TicketAnswer
from app.models.ticket_workflow import TicketPublication
from app.schemas.knowledge import KnowledgeSearchPassage
from app.services.subscription_service import now_utc, problem
from app.services.ticket_workflow_service import (
    ACTIVE, authorized_ticket, event, require_ticket_version, sources_are_current,
)


class TicketAnswerService:
    def __init__(self, db: Session, organization_id: int, ticket_id: int, actor_id: int):
        self.db = db
        self.organization_id = organization_id
        self.ticket_id = ticket_id
        self.actor_id = actor_id

    def ticket(self, *, write: bool = False, expected_version: int | None = None) -> Ticket:
        ticket, role = authorized_ticket(self.db, self.organization_id, self.ticket_id, self.actor_id,
                                         archived=not write, lock=write)
        if write and (role != "member" or ticket.status not in ACTIVE):
            raise problem("answer_forbidden", "Action réservée à l’Agent sur un ticket actif.", 403)
        if expected_version is not None:
            require_ticket_version(ticket, expected_version)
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
            ticket_id=ticket.id, requested_by=self.actor_id, origin="ai", workflow_cycle=ticket.workflow_cycle,
            generation_status="pending", review_status="pending", language=ticket.language,
        )
        self.db.add(answer)
        self.db.commit()
        self.db.refresh(answer)
        return answer

    def _require_current_answer(self, ticket, answer):
        if answer.workflow_cycle != ticket.workflow_cycle or answer.obsolete_at is not None:
            raise problem("answer_stale", "Cette proposition est obsolète ou appartient à un autre cycle.")

    def _require_current_sources(self, answer):
        if answer.rag_dependencies is not None:
            passages = [KnowledgeSearchPassage.model_validate(snapshot) for snapshot in answer.rag_dependencies]
            current = sources_are_current(self.db, self.organization_id, passages, check_content=True)
        else:
            current = sources_are_current(self.db, self.organization_id, answer.sources)
        if not current:
            raise problem("answer_sources_changed", "Les sources ont changé. Générez une nouvelle proposition.")

    def review(self, answer_id: int, decision: str, text: str | None, comment: str | None,
               *, content=None, expected_version: int | None = None):
        ticket = self.ticket(write=True, expected_version=expected_version)
        answer = self._answer(answer_id, lock=True)
        self._require_current_answer(ticket, answer)
        if answer.generation_status != "generated" or answer.review_status != "pending":
            raise HTTPException(409, "Cette proposition ne peut plus être validée.")
        if decision == "corrected" and not text:
            raise HTTPException(422, "Le texte corrigé est obligatoire.")
        if decision in {"accepted", "corrected"}:
            self._require_current_sources(answer)

        answer.review_status = decision
        if decision == "corrected":
            answer.content = content
        review = AnswerReview(
            ticket_answer_id=answer.id, reviewed_by=self.actor_id, decision=decision,
            corrected_text=text, comment=comment,
        )
        self.db.add(review)
        ticket.business_version += 1
        event(self.db, ticket, "answer_rejected" if decision == "rejected" else "answer_reviewed",
              actor=self.actor_id, details={"answer_id": answer.id, "decision": decision})

        self.db.commit()
        self.db.refresh(answer)
        return answer

    def manual(self, text: str, *, content=None, expected_version: int | None = None) -> tuple[TicketAnswer, Ticket]:
        ticket = self.ticket(write=True, expected_version=expected_version)
        answer = TicketAnswer(
            ticket_id=ticket.id, requested_by=self.actor_id, origin="manual", workflow_cycle=ticket.workflow_cycle, content=content,
            generation_status="generated", review_status="accepted", language=ticket.language,
        )
        self.db.add(answer)
        self.db.flush()
        self.db.add(AnswerReview(
            ticket_answer_id=answer.id, reviewed_by=self.actor_id,
            decision="manual", corrected_text=text,
        ))
        ticket.business_version += 1
        event(self.db, ticket, "answer_drafted", actor=self.actor_id, details={"answer_id": answer.id})
        self.db.commit()
        self.db.refresh(answer)
        self.db.refresh(ticket)
        return answer, ticket

    def validate(self, answer_id: int, *, expected_version: int | None = None):
        ticket = self.ticket(write=True, expected_version=expected_version)
        answer = self._answer(answer_id, lock=True)
        review = self.db.scalar(select(AnswerReview).where(AnswerReview.ticket_answer_id == answer.id))
        self._require_current_answer(ticket, answer)
        if (answer.generation_status != "generated"
            or review is None or review.decision not in {"manual", "accepted", "corrected"}):
            raise problem("answer_not_validatable", "Cette réponse ne peut pas être validée.")
        if review.decision == "accepted":
            self._require_current_sources(answer)
        if answer.validated_at is None:
            ticket.business_version += 1
            answer.validated_at = now_utc()
            answer.validated_by = self.actor_id
            event(self.db, ticket, "answer_validated", actor=self.actor_id, details={"answer_id": answer.id})
        self.db.commit()
        return answer

    def publish(self, answer_id: int, *, expected_version: int | None = None):
        ticket, role = authorized_ticket(self.db, self.organization_id, self.ticket_id, self.actor_id, lock=True)
        if role != "member":
            raise problem("publish_forbidden", "Publication réservée à l’Agent affecté.", 403)
        answer = self._answer(answer_id, lock=True)
        if ticket.latest_publication_id is not None:
            previous = self.db.get(TicketPublication, ticket.latest_publication_id)
            if previous.answer_id == answer.id and previous.cycle == ticket.workflow_cycle:
                return previous
        if expected_version is not None:
            require_ticket_version(ticket, expected_version)
        self._require_current_answer(ticket, answer)
        if ticket.status != "in_progress" or answer.validated_at is None:
            raise problem("publication_conflict", "La publication exige une réponse validée du cycle en cours.")
        review = self.db.scalar(select(AnswerReview).where(AnswerReview.ticket_answer_id == answer.id))
        if review and review.decision == "accepted":
            self._require_current_sources(answer)
        text = review.corrected_text if review and review.decision in {"manual", "corrected"} else (
            answer.generated_text if review and review.decision == "accepted" else None
        )
        if not text:
            raise problem("answer_not_publishable", "Aucun contenu publiable.")
        publication = TicketPublication(ticket_id=ticket.id, answer_id=answer.id,
                                        cycle=ticket.workflow_cycle, text=text, content=answer.content, actor_id=self.actor_id)
        self.db.add(publication)
        self.db.flush()
        ticket.latest_publication_id = publication.id
        ticket.final_response = text
        ticket.status = "resolved"
        ticket.business_version += 1
        ticket.resolved_at = now_utc()
        event(self.db, ticket, "published", actor=self.actor_id, details={"publication_id": publication.id},
              public=True, audience="client")
        self.db.commit()
        return publication
