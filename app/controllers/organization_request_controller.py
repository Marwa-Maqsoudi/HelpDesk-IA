from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.schemas.organization_request import (
    OrganizationRequestCreate,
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


# TEMPORAIRE : requested_by viendra du compte connecté après l'authentification
# Route de création d'une demande
@router.post("/", response_model=OrganizationRequestResponse, status_code=201)
def create_organization_request(
    data: OrganizationRequestCreate,
    requested_by: int,
    service: OrganizationRequestService = Depends(get_request_service),
):
    try:
        return service.create_request(data.model_dump(), requested_by)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

# Récupérer les demandes d'un utilisateur
@router.get("/mine", response_model=list[OrganizationRequestResponse])
def list_my_requests(
    user_id: int,
    service: OrganizationRequestService = Depends(get_request_service),
):
    # TEMPORAIRE : user_id viendra du compte connecté après l'authentification.
    return service.list_user_requests(user_id)

# Récupérer les demandes en attente 
@router.get("/pending", response_model=list[OrganizationRequestResponse])
def list_pending_requests(
    service: OrganizationRequestService = Depends(get_request_service),
):
    # À protéger par le rôle Platform Admin lorsque l'authentification sera prête.
    return service.list_pending_requests()

# Approuver une demande
@router.post("/{request_id}/approve", response_model=OrganizationRequestResponse)
def approve_request(
    request_id: int,
    platform_admin_id: int,
    service: OrganizationRequestService = Depends(get_request_service),
):
    # TEMPORAIRE : vérifier le rôle Platform Admin après le travail sur User.
    try:
        return service.approve_request(request_id, platform_admin_id)
    except ValueError as error:
        if str(error) == "Demande introuvable.":
            raise HTTPException(status_code=404, detail=str(error))

        raise HTTPException(status_code=400, detail=str(error))

# Refuser une demande
@router.post("/{request_id}/reject", response_model=OrganizationRequestResponse)
def reject_request(
    request_id: int,
    platform_admin_id: int,
    data: OrganizationRequestReject,
    service: OrganizationRequestService = Depends(get_request_service),
):
    # TEMPORAIRE : vérifier le rôle Platform Admin après le travail sur User.
    try:
        return service.reject_request(
            request_id, platform_admin_id, data.rejection_reason
        )
    except ValueError as error:
        if str(error) == "Demande introuvable.":
            raise HTTPException(status_code=404, detail=str(error))

        raise HTTPException(status_code=400, detail=str(error))