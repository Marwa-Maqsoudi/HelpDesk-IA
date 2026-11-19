from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.schemas.organization import OrganizationResponse, OrganizationUpdate
from app.services.organization_service import OrganizationService

# Création du groupe de routes des organisations
router = APIRouter(prefix="/organizations", tags=["Organizations"])

# Fournir une session de base de données à chaque requête
def get_db():
    db = SessionLocal() # crée une nouvelle session SQLAlchemy
    try:
        yield db # yield transmet la session à FastAPI
    finally:
        db.close()  # Fermer la session à la fin de la requête


# Créer le Service en lui transmettant la session DB
def get_organization_service(db: Session = Depends(get_db)):
    return OrganizationService(db)


# GET /organizations/
# Récupérer la liste des organisations actives
@router.get("/", response_model=list[OrganizationResponse])
def list_organizations(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    service: OrganizationService = Depends(get_organization_service),
):
    try:
        # Appeler le Service
        return service.list_active_organizations(skip, limit)
    except ValueError as error:
        # Transformer l'erreur en réponse HTTP 400
        raise HTTPException(status_code=400, detail=str(error))


# GET /organizations/{organization_id}
# Récupérer une organisation par son ID
@router.get("/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    organization_id: int,
    service: OrganizationService = Depends(get_organization_service),
):
    try:
        return service.get_organization(organization_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


# PATCH /organizations/{organization_id}
# Modifier une organisation
@router.patch("/{organization_id}", response_model=OrganizationResponse)
def update_organization(
    organization_id: int,
    data: OrganizationUpdate,
    service: OrganizationService = Depends(get_organization_service),
):
    try:
        # Récupérer uniquement les champs envoyés par le client
        values = data.model_dump(exclude_unset=True)
        # Demander au Service de modifier l'organisation
        return service.update_organization(organization_id, values)

    except ValueError as error:
        if str(error) == "Organisation introuvable.":
            raise HTTPException(status_code=404, detail=str(error))

        raise HTTPException(status_code=400, detail=str(error))


# PATCH /organizations/{organization_id}/deactivate
# Désactiver une organisation
@router.patch("/{organization_id}/deactivate", response_model=OrganizationResponse)
def deactivate_organization(
    organization_id: int,
    service: OrganizationService = Depends(get_organization_service),
):
    try:
        return service.deactivate_organization(organization_id)

    except ValueError as error:
        if str(error) == "Organisation introuvable.":
            raise HTTPException(status_code=404, detail=str(error))

        raise HTTPException(status_code=400, detail=str(error))
