from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.onboarding_limit import visitor_request_limit
from app.database import SessionLocal
from app.controllers.user_controller import get_current_user
from app.models.user import User
from app.schemas.organization_request import (
    OrganizationRequestCreate,
    VisitorOrganizationRequestCreate,
    OrganizationRequestReject,
    OrganizationRequestResponse,
)
from app.services.organization_request_service import OrganizationRequestService
# Création du Router
router = APIRouter(
    prefix="/organization-requests",
    tags=["Organization Requests"],
)

# Connexion à la base de données
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Création du Service
def get_request_service(db: Session = Depends(get_db)):
    return OrganizationRequestService(db)


# Route de création d'une demande
@router.post("/", response_model=OrganizationRequestResponse, status_code=201)
def create_organization_request(
    data: OrganizationRequestCreate,
    background: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    service: OrganizationRequestService = Depends(get_request_service),
):
    try:
        request = service.create_request(data.model_dump(), current_user.id)
        email = getattr(current_user, "email", None)
        if email is not None:
            background.add_task(service.notify_received, email, request.id)
        return request
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

@router.post("/visitor", status_code=202, dependencies=[Depends(visitor_request_limit.check)])
def submit_visitor_request(
    data: VisitorOrganizationRequestCreate,
    background: BackgroundTasks,
    service: OrganizationRequestService = Depends(get_request_service),
):
    try:
        request = service.submit_visitor(data)
        if request is not None:
            background.add_task(service.notify_received, str(data.personal_email).strip().lower(), request.id)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
    return {"message": "Si la demande peut être traitée, vous recevrez un email après décision."}


# Récupérer les demandes d'un utilisateur
@router.get("/mine", response_model=list[OrganizationRequestResponse])
def list_my_requests(
    current_user: User = Depends(get_current_user),
    service: OrganizationRequestService = Depends(get_request_service),
):
    return service.list_user_requests(current_user.id)


def require_platform_admin(current_user: User) -> None:
    if not current_user.is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform Admin access required.",
        )

# Récupérer les demandes en attente 
@router.get("/pending", response_model=list[OrganizationRequestResponse])
def list_pending_requests(
    current_user: User = Depends(get_current_user),
    service: OrganizationRequestService = Depends(get_request_service),
):
    require_platform_admin(current_user)
    return service.list_pending_requests()

# Approuver une demande
@router.post("/{request_id}/approve", response_model=OrganizationRequestResponse)
def approve_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    service: OrganizationRequestService = Depends(get_request_service),
):
    require_platform_admin(current_user)
    try:
        return service.approve_request(request_id, current_user.id)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except ValueError as error:
        if str(error) == "Demande introuvable.":
            raise HTTPException(status_code=404, detail=str(error))

        raise HTTPException(status_code=400, detail=str(error))

# Refuser une demande
@router.post("/{request_id}/reject", response_model=OrganizationRequestResponse)
def reject_request(
    request_id: int,
    data: OrganizationRequestReject,
    current_user: User = Depends(get_current_user),
    service: OrganizationRequestService = Depends(get_request_service),
):
    require_platform_admin(current_user)
    try:
        return service.reject_request(
            request_id, current_user.id, data.rejection_reason
        )
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except ValueError as error:
        if str(error) == "Demande introuvable.":
            raise HTTPException(status_code=404, detail=str(error))

        raise HTTPException(status_code=400, detail=str(error))
