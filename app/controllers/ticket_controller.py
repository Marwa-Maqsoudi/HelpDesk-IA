
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.services.ticket_service import TicketService

from app.schemas.ticket import (
    TicketCreate,
    TicketUpdate,
    TicketStatusUpdate,
    TicketAssign,
    TicketFinalResponseUpdate,
    TicketResponse,
)


router = APIRouter(
    prefix="/tickets",
    tags=["Tickets"]
)


# ==========================================
# DEPENDANCE : CONNEXION A LA BASE DE DONNEES
# ==========================================

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# ==========================================
# DEPENDANCE : SERVICE TICKET
# ==========================================

def get_ticket_service(
    db: Session = Depends(get_db)
) -> TicketService:

    return TicketService(db)


# ==========================================
# CREATE : CREER UN TICKET
# ==========================================

@router.post(
    "/",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED
)
def create_ticket(
    data: TicketCreate,
    organization_id: int = Query(gt=0),
    service: TicketService = Depends(get_ticket_service)
):

    try:
        return service.create_ticket(
            organization_id,
            data
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ==========================================
# READ : RECUPERER LES TICKETS SUPPRIMES
# ==========================================

@router.get(
    "/deleted",
    response_model=list[TicketResponse]
)
def get_deleted_tickets(
    organization_id: int = Query(gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    service: TicketService = Depends(get_ticket_service)
):

    return service.get_deleted_tickets(
        organization_id,
        skip,
        limit
    )


# ==========================================
# READ : RECUPERER TOUS LES TICKETS
# ==========================================

@router.get(
    "/",
    response_model=list[TicketResponse]
)
def get_tickets(
    organization_id: int = Query(gt=0),
    status_filter: str | None = Query(
        default=None,
        alias="status"
    ),
    urgency: str | None = None,
    category: str | None = None,
    language: str | None = None,
    channel: str | None = None,
    assigned_to: int | None = Query(
        default=None,
        gt=0
    ),
    search: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    service: TicketService = Depends(get_ticket_service)
):

    return service.get_tickets(
        organization_id=organization_id,
        status=status_filter,
        urgency=urgency,
        category=category,
        language=language,
        channel=channel,
        assigned_to=assigned_to,
        search=search,
        skip=skip,
        limit=limit
    )


# ==========================================
# READ : RECUPERER UN TICKET PAR ID
# ==========================================

@router.get(
    "/{ticket_id}",
    response_model=TicketResponse
)
def get_ticket(
    ticket_id: int,
    organization_id: int = Query(gt=0),
    service: TicketService = Depends(get_ticket_service)
):

    try:
        return service.get_ticket(
            ticket_id,
            organization_id
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


# ==========================================
# UPDATE : MODIFIER LES INFORMATIONS
# ==========================================

@router.put(
    "/{ticket_id}",
    response_model=TicketResponse
)
def update_ticket(
    ticket_id: int,
    data: TicketUpdate,
    organization_id: int = Query(gt=0),
    service: TicketService = Depends(get_ticket_service)
):

    try:
        return service.update_ticket(
            ticket_id,
            organization_id,
            data
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ==========================================
# UPDATE : MODIFIER LE STATUT
# ==========================================

@router.patch(
    "/{ticket_id}/status",
    response_model=TicketResponse
)
def update_ticket_status(
    ticket_id: int,
    data: TicketStatusUpdate,
    organization_id: int = Query(gt=0),
    service: TicketService = Depends(get_ticket_service)
):

    try:
        return service.update_ticket_status(
            ticket_id,
            organization_id,
            data
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


# ==========================================
# ASSIGN : AFFECTER UN AGENT
# ==========================================

@router.patch(
    "/{ticket_id}/assign",
    response_model=TicketResponse
)
def assign_ticket(
    ticket_id: int,
    data: TicketAssign,
    organization_id: int = Query(gt=0),
    service: TicketService = Depends(get_ticket_service)
):

    try:
        return service.assign_ticket(
            ticket_id,
            organization_id,
            data
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ==========================================
# UPDATE : REPONSE FINALE
# ==========================================

@router.patch(
    "/{ticket_id}/response",
    response_model=TicketResponse
)
def update_final_response(
    ticket_id: int,
    data: TicketFinalResponseUpdate,
    organization_id: int = Query(gt=0),
    service: TicketService = Depends(get_ticket_service)
):

    try:
        return service.update_final_response(
            ticket_id,
            organization_id,
            data
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


# ==========================================
# DELETE : SUPPRESSION LOGIQUE
# ==========================================

@router.delete(
    "/{ticket_id}",
    response_model=TicketResponse
)
def delete_ticket(
    ticket_id: int,
    organization_id: int = Query(gt=0),
    service: TicketService = Depends(get_ticket_service)
):

    try:
        return service.delete_ticket(
            ticket_id,
            organization_id
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


# ==========================================
# RESTORE : RESTAURER UN TICKET
# ==========================================

@router.patch(
    "/{ticket_id}/restore",
    response_model=TicketResponse
)
def restore_ticket(
    ticket_id: int,
    organization_id: int = Query(gt=0),
    service: TicketService = Depends(get_ticket_service)
):

    try:
        return service.restore_ticket(
            ticket_id,
            organization_id
        )

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
