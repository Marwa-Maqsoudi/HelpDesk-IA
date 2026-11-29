
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.controllers.user_controller import get_current_user
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.user import User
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


def require_active_membership(
    db: Session,
    current_user: User,
    organization_id: int,
    allowed_roles: set[str] | None = None,
) -> OrganizationMember:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organisation introuvable.",
        )
    if not organization.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cette organisation est inactive.",
        )

    membership = db.query(OrganizationMember).filter(
        OrganizationMember.user_id == current_user.id,
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.is_active.is_(True),
    ).first()
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Une adhésion active à cette organisation est requise.",
        )
    if allowed_roles is not None and membership.role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Votre rôle ne permet pas cette opération.",
        )
    return membership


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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    require_active_membership(db, current_user, organization_id)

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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    require_active_membership(db, current_user, organization_id)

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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    require_active_membership(db, current_user, organization_id)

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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    require_active_membership(db, current_user, organization_id, {"member"})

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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    require_active_membership(db, current_user, organization_id, {"member"})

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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    require_active_membership(
        db, current_user, organization_id, {"owner", "admin"}
    )
    assignee_membership = db.query(OrganizationMember).filter(
        OrganizationMember.user_id == data.assigned_to,
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.is_active.is_(True),
        OrganizationMember.role == "member",
    ).first()
    if assignee_membership is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le destinataire doit être un Member actif de cette organisation.",
        )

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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    require_active_membership(db, current_user, organization_id, {"member"})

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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    require_active_membership(
        db, current_user, organization_id, {"owner", "admin"}
    )

    try:
        ticket = service.get_ticket(ticket_id, organization_id)
        if ticket.status != "closed":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Seul un ticket au statut closed peut être archivé.",
            )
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
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    require_active_membership(
        db, current_user, organization_id, {"owner", "admin"}
    )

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
