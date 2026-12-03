from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.orm import Session

from app.controllers.ticket_controller import get_db
from app.controllers.user_controller import get_current_user
from app.models.user import User
from app.schemas.ticket_answer import (
    AnswerNote, AnswerReviewResponse, CorrectAnswer, ManualAnswer, TicketAnswerResponse,
)
from app.services.ticket_answer_service import TicketAnswerService
from app.services.ticket_generation_service import enqueue_generation


router = APIRouter(prefix="/tickets/{ticket_id}/answers", tags=["Ticket Answers"])


def get_answer_service(
    ticket_id: int, organization_id: int = Query(gt=0),
    db: Session = Depends(get_db), actor: User = Depends(get_current_user),
) -> TicketAnswerService:
    return TicketAnswerService(db, organization_id, ticket_id, actor.id)


Service = Annotated[TicketAnswerService, Depends(get_answer_service)]


@router.post("/generate", response_model=TicketAnswerResponse, status_code=202)
def generate_answer(background: BackgroundTasks, service: Service):
    answer = service.prepare_generation()
    background.add_task(enqueue_generation, service.organization_id, answer.id)
    return answer


@router.post("/manual", response_model=TicketAnswerResponse, status_code=201)
def manual_answer(payload: ManualAnswer, service: Service):
    answer, _ = service.manual(payload.text)
    return answer


@router.get("", response_model=list[TicketAnswerResponse])
def list_answers(service: Service, skip: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)):
    return service.list(skip, limit)


@router.get("/{answer_id}", response_model=TicketAnswerResponse)
def get_answer(answer_id: int, service: Service):
    return service.detail(answer_id)


@router.post("/{answer_id}/accept", response_model=TicketAnswerResponse)
def accept_answer(answer_id: int, service: Service, payload: AnswerNote | None = None):
    return service.review(answer_id, "accepted", None, payload.comment if payload else None)


@router.post("/{answer_id}/correct", response_model=TicketAnswerResponse)
def correct_answer(answer_id: int, payload: CorrectAnswer, service: Service):
    return service.review(answer_id, "corrected", payload.text, payload.comment)


@router.post("/{answer_id}/reject", response_model=TicketAnswerResponse)
def reject_answer(answer_id: int, service: Service, payload: AnswerNote | None = None):
    return service.review(answer_id, "rejected", None, payload.comment if payload else None)


@router.get("/{answer_id}/reviews", response_model=list[AnswerReviewResponse])
def get_reviews(answer_id: int, service: Service):
    return service.reviews(answer_id)
