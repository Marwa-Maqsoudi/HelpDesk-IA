from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.controllers.ticket_controller import get_db
from app.controllers.user_controller import get_current_user
from app.models.user import User
from app.schemas.ticket_answer import (
    AnswerNote, AnswerReviewResponse, CorrectAnswer, ManualAnswer, TicketAnswerResponse,
)
from app.services.ticket_answer_service import TicketAnswerService
from app.services.ticket_workflow_service import authorized_ticket, require_ticket_version


router = APIRouter(prefix="/tickets/{ticket_id}/answers", tags=["Ticket Answers"])


def get_answer_service(
    ticket_id: int, organization_id: int = Query(gt=0),
    db: Session = Depends(get_db), actor: User = Depends(get_current_user),
) -> TicketAnswerService:
    return TicketAnswerService(db, organization_id, ticket_id, actor.id)


Service = Annotated[TicketAnswerService, Depends(get_answer_service)]
ExpectedVersion = Annotated[int, Query(ge=1)]


@router.post("/generate", status_code=202)
def generate_answer(service: Service, expected_version: ExpectedVersion):
    from app.controllers.ticket_controller import prepare_retry, processing_view
    ticket, _ = authorized_ticket(service.db, service.organization_id, service.ticket_id, service.actor_id, lock=True)
    require_ticket_version(ticket, expected_version)
    return processing_view(prepare_retry(service.db, ticket, "generating", service.actor_id))


@router.post("/manual", response_model=TicketAnswerResponse, status_code=201)
def manual_answer(payload: ManualAnswer, service: Service, expected_version: ExpectedVersion):
    answer, _ = service.manual(payload.plain_text(), content=payload.structured(), expected_version=expected_version)
    return answer


@router.get("", response_model=list[TicketAnswerResponse])
def list_answers(service: Service, skip: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)):
    return service.list(skip, limit)


@router.get("/{answer_id}", response_model=TicketAnswerResponse)
def get_answer(answer_id: int, service: Service):
    return service.detail(answer_id)


@router.post("/{answer_id}/accept", response_model=TicketAnswerResponse)
def accept_answer(answer_id: int, service: Service, expected_version: ExpectedVersion, payload: AnswerNote | None = None):
    return service.review(answer_id, "accepted", None, payload.comment if payload else None,
                          expected_version=expected_version)


@router.post("/{answer_id}/correct", response_model=TicketAnswerResponse)
def correct_answer(answer_id: int, payload: CorrectAnswer, service: Service, expected_version: ExpectedVersion):
    return service.review(answer_id, "corrected", payload.plain_text(), payload.comment, content=payload.structured(), expected_version=expected_version)


@router.post("/{answer_id}/reject", response_model=TicketAnswerResponse)
def reject_answer(answer_id: int, service: Service, expected_version: ExpectedVersion, payload: AnswerNote | None = None):
    return service.review(answer_id, "rejected", None, payload.comment if payload else None,
                          expected_version=expected_version)


@router.get("/{answer_id}/reviews", response_model=list[AnswerReviewResponse])
def get_reviews(answer_id: int, service: Service):
    return service.reviews(answer_id)


@router.post("/{answer_id}/validate", response_model=TicketAnswerResponse)
def validate_answer(answer_id: int, service: Service, expected_version: ExpectedVersion):
    return service.validate(answer_id, expected_version=expected_version)


@router.post("/{answer_id}/publish")
def publish_answer(answer_id: int, service: Service, expected_version: ExpectedVersion):
    result = service.publish(answer_id, expected_version=expected_version)
    return {"publication_id": result.id, "published_at": result.at}
