from app.services.subscription_service import SubscriptionService, problem
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.user import User
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.controllers.user_controller import get_current_user
from app.schemas.organization import OrganizationResponse, OrganizationUpdate
from app.services.organization_service import OrganizationService


# Création du groupe de routes des organisations
router = APIRouter(prefix="/organizations", tags=["Organizations"])


# Fournir une session de base de données à chaque requête
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Créer le Service en lui transmettant la session DB
def get_organization_service(db: Session = Depends(get_db)):
    return OrganizationService(db)


# Vérifier si un utilisateur possède une adhésion active
# dans une organisation donnée
def get_active_membership(db: Session, user_id: int, organization_id: int, *, read_only=False):
    membership = db.query(OrganizationMember).filter(
        OrganizationMember.user_id == user_id,
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.is_active.is_(True)
    ).first()
    if membership is not None:
        service = SubscriptionService(db, organization_id)
        if read_only:
            service.require_projected_operational(membership)
        else:
            service.require_operational(membership)
    return membership


# GET /organizations/
# Récupérer les organisations accessibles par l'utilisateur connecté
@router.get("/", response_model=list[OrganizationResponse])
def list_organizations(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    # Le Platform Admin peut consulter toutes les organisations actives
    if actor.is_platform_admin:
        return (
            db.query(Organization)
            .filter(Organization.is_active.is_(True))
            .order_by(Organization.id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    memberships = db.query(OrganizationMember).join(Organization).filter(
        OrganizationMember.user_id == actor.id,
        OrganizationMember.is_active.is_(True), Organization.is_active.is_(True),
    ).order_by(OrganizationMember.organization_id).all()
    visible = []
    for membership in memberships:
        service = SubscriptionService(db, membership.organization_id)
        projection, _, _ = service.project()
        if not service.projected_suspended(membership, projection):
            visible.append(membership.organization)
    return visible[skip:skip + limit]


# GET /organizations/{organization_id}
# Consulter une organisation si l'utilisateur y appartient
@router.get("/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    organization_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
    service: OrganizationService = Depends(get_organization_service),
):
    try:
        organization = service.get_organization(organization_id)

        if not organization.is_active:
            raise HTTPException(status_code=404, detail="Organisation introuvable.")

        # Vérifier l'adhésion sauf pour le Platform Admin
        if not actor.is_platform_admin:
            membership = get_active_membership(db, actor.id, organization_id, read_only=True)

            if not membership:
                raise HTTPException(status_code=404, detail="Organisation introuvable.")

        return organization

    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


# PATCH /organizations/{organization_id}
# Modifier une organisation : Owner uniquement
@router.patch("/{organization_id}", response_model=OrganizationResponse)
def update_organization(
    organization_id: int,
    data: OrganizationUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
    service: OrganizationService = Depends(get_organization_service),
):
    # Vérifier que l'utilisateur est Owner de cette organisation
    membership = get_active_membership(db, actor.id, organization_id)

    if not membership or membership.role != "owner":
        raise HTTPException(
            status_code=403,
            detail="Seul l'Owner peut modifier cette organisation."
        )

    try:
        organization = service.get_organization(organization_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))

    if not organization.is_active:
        raise HTTPException(
            status_code=403,
            detail="Une organisation inactive ne peut pas être modifiée."
        )

    try:
        values = data.model_dump(exclude_unset=True, exclude={"logo_url"})
        return service.update_organization(organization_id, values, actor_id=actor.id)

    except ValueError as error:
        if str(error) == "Organisation introuvable.":
            raise HTTPException(status_code=404, detail=str(error))

        raise HTTPException(status_code=400, detail=str(error))


# PATCH /organizations/{organization_id}/deactivate
# Désactiver une organisation : Owner ou Platform Admin
@router.patch("/{organization_id}/deactivate", response_model=OrganizationResponse)
def deactivate_organization(
    organization_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
    service: OrganizationService = Depends(get_organization_service),
):
    # Vérifier les droits sauf pour le Platform Admin
    if not actor.is_platform_admin:
        membership = get_active_membership(db, actor.id, organization_id)

        if not membership or membership.role != "owner":
            raise HTTPException(
                status_code=403,
                detail="Seul l'Owner ou le Platform Admin peut désactiver cette organisation."
            )

    try:
        return service.deactivate_organization(organization_id, actor_id=actor.id)

    except ValueError as error:
        if str(error) == "Organisation introuvable.":
            raise HTTPException(status_code=404, detail=str(error))

        raise HTTPException(status_code=400, detail=str(error))
