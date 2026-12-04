import os
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Request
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
from app.services.ticket_classification_service import enqueue_classification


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
def confirmation(data: TokenRequest, request: Request, db: Database, background: BackgroundTasks):
    enforce_limit(request, "confirmation", 20)
    tracking, ticket = service.confirm(db, data.token)
    if ticket.assigned_to is not None and ticket.classification_run and os.environ.get("REDIS_URL"):
        background.add_task(enqueue_classification, ticket.organization_id, ticket.id, ticket.classification_run)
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
    status = {"open": "received", "pending": "received", "resolved": "in_progress", "closed": "closed"}
    return {"reference": tracking.reference, "organization": service.public_organization(org),
            "status": status[ticket.status], "created_at": utc(ticket.created_at),
            "events": [{"type": "created", "at": utc(ticket.created_at)}], "published_response": None}


@router.post("/ticket-tracking/recovery", status_code=202, response_model=Acknowledgement)
def recovery(data: RecoveryRequest, request: Request, db: Database):
    enforce_limit(request, "recovery", 6)
    service.recover(db, str(data.email), data.reference)
    return ACK
