from app.models.ticket_workflow import TicketEvent, TicketPublication
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.portal_security import enforce_limit
from app.database import get_db
from app.models.organization import Organization
from app.schemas.public_portal import (
    Acknowledgement, Confirmed, DepositRequest, OrganizationPage, PublicOrganization, PublicTicket,
    RecoveryRequest, TokenRequest, TrackingSessionResponse,
)
from app.services import public_portal_service as service
from app.services.subscription_service import problem, utc


router = APIRouter(prefix="/public", tags=["Public support"])
Database = Annotated[Session, Depends(get_db)]
ACK = {"message": "Si la demande est éligible, vous recevrez un email."}


@router.get("/organizations", response_model=OrganizationPage)
def organizations(db: Database, cursor: str | None = Query(None, max_length=100), limit: int = Query(20, ge=1, le=100),
                  q: str | None = Query(None, min_length=1, max_length=150)):
    query = select(Organization).where(Organization.is_active.is_(True))
    if cursor is not None:
        query = query.where(Organization.slug > cursor)
    if q:
        query = query.where(Organization.name.icontains(q, autoescape=True))
    rows = list(db.scalars(query.order_by(Organization.slug).limit(limit + 1)))
    return {"items": [service.public_organization(org) for org in rows[:limit]],
            "next_cursor": rows[limit - 1].slug if len(rows) > limit else None}


@router.get("/organizations/{slug}", response_model=PublicOrganization)
def organization(slug: str, db: Database):
    return service.public_organization(service.active_organization(db, slug))


@router.post("/organizations/{slug}/tickets", status_code=202, response_model=Acknowledgement)
def deposit(slug: str, data: DepositRequest, request: Request, db: Database):
    enforce_limit(request, "deposit", 8)
    service.submit(db, slug, data)
    return ACK


@router.post("/ticket-confirmations", status_code=201, response_model=Confirmed)
def confirmation(data: TokenRequest, request: Request, db: Database):
    enforce_limit(request, "confirmation", 20)
    tracking, ticket = service.confirm(db, data.token)
    return {"reference": tracking.reference}


@router.post("/ticket-tracking/exchange", response_model=TrackingSessionResponse)
def exchange(data: TokenRequest, request: Request, db: Database):
    enforce_limit(request, "exchange", 30)
    token, ttl = service.exchange(db, data.token)
    return {"access_token": token, "expires_in": ttl}


@router.get("/ticket-tracking/current", response_model=PublicTicket)
def current(db: Database, tracking_session: Annotated[str | None, Header(max_length=128)] = None):
    if tracking_session is None:
        raise problem("tracking_invalid", "Accès invalide ou expiré.", 401)
    tracking, ticket, org = service.current(db, tracking_session)
    status = {"pending": "received", "in_progress": "in_progress", "resolved": "closed", "closed": "closed"}
    allowed = ("created", "started", "published", "reopened", "closed")
    records = db.scalars(select(TicketEvent).where(
        TicketEvent.ticket_id == ticket.id, TicketEvent.organization_id == org.id,
        TicketEvent.public.is_(True), TicketEvent.kind.in_(allowed),
    ).order_by(TicketEvent.id)).all()
    events = [{"type": row.kind, "at": utc(row.at)} for row in records]
    if not any(row["type"] == "created" for row in events):
        events.insert(0, {"type": "created", "at": utc(ticket.created_at)})
    publication = db.get(TicketPublication, ticket.latest_publication_id) if ticket.latest_publication_id else None
    if publication and publication.ticket_id != ticket.id:
        publication = None
    return {"reference": tracking.reference, "organization": service.public_organization(org),
            "status": status[ticket.status], "created_at": utc(ticket.created_at),
            "events": events, "published_response": publication.text if publication else None,
            "published_content": publication.content if publication else None}


@router.post("/ticket-tracking/recovery", status_code=202, response_model=Acknowledgement)
def recovery(data: RecoveryRequest, request: Request, db: Database):
    enforce_limit(request, "recovery", 6)
    service.recover(db, str(data.email), data.reference)
    return ACK
