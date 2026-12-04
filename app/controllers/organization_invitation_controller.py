
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.onboarding_limit import invitation_attempt_limit
from app.database import get_db
from app.models.user import User
from app.schemas.organization_invitation import (
    OrganizationInvitationCreate,
    OrganizationInvitationAccept,
    InvitationRegistration,
    InvitationReactivation,
    OrganizationInvitationResponse,
)
from app.services.organization_invitation_service import (
    OrganizationInvitationService,
)
from app.controllers.user_controller import get_current_user

from app.schemas.organization_member import (
    OrganizationMemberResponse,
)



#Regroupe les endpoints des invitations
router = APIRouter(
    tags=["Organization Invitations"]
)

# ---------------------------------------------------------
# 1. Créer une invitation (Owner uniquement)
# ---------------------------------------------------------

@router.post(
    "/organizations/{organization_id}/invitations",
    response_model=OrganizationInvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_invitation(
    organization_id: int,
    invitation_data: OrganizationInvitationCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        # 1. Créer l'invitation et récupérer le token
        invitation, _token = (
            OrganizationInvitationService.create_invitation(
                db=db,
                current_user_id=actor.id,
                organization_id=organization_id,
                email=str(invitation_data.email),
                role=invitation_data.role,
            )
        )

        return invitation

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )


# ---------------------------------------------------------
# 2. Consulter les invitations (Owner et Admin)
# ---------------------------------------------------------
@router.get(
    "/organizations/{organization_id}/invitations",
    response_model=list[OrganizationInvitationResponse],
)
def get_invitations(
    organization_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        return OrganizationInvitationService.get_invitations(
            db=db,
            current_user_id=actor.id,
            organization_id=organization_id,
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


# ---------------------------------------------------------
# 3. Accepter une invitation
# ---------------------------------------------------------
@router.post(
    "/invitations/accept",
    response_model=OrganizationMemberResponse,
)
def accept_invitation(
    invitation_data: OrganizationInvitationAccept,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        membership = OrganizationInvitationService.accept_invitation(
            db=db,
            current_user_id=actor.id,
            token=invitation_data.token,
        )

        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="Cette invitation a expiré.",
            )

        return membership

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )


@router.post("/invitations/register", response_model=OrganizationMemberResponse, status_code=201, dependencies=[Depends(invitation_attempt_limit.check)])
def register_from_invitation(
    data: InvitationRegistration,
    db: Session = Depends(get_db),
):
    try:
        membership = OrganizationInvitationService.accept_invitation(db, None, data.token, data)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    if membership is None:
        raise HTTPException(status_code=410, detail="Cette invitation a expiré.")
    return membership


@router.post("/invitations/reactivate", response_model=OrganizationMemberResponse, dependencies=[Depends(invitation_attempt_limit.check)])
def reactivate_from_invitation(
    data: InvitationReactivation,
    db: Session = Depends(get_db),
):
    try:
        membership = OrganizationInvitationService.accept_invitation(
            db, None, data.token, reactivation=data
        )
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    if membership is None:
        raise HTTPException(status_code=410, detail="Cette invitation a expiré.")
    return membership


# ---------------------------------------------------------
# 4. Révoquer une invitation (Owner uniquement)
# ---------------------------------------------------------
@router.patch(
    "/organizations/{organization_id}/invitations/{invitation_id}/revoke",
    response_model=OrganizationInvitationResponse,
)
def revoke_invitation(
    organization_id: int,
    invitation_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        return OrganizationInvitationService.revoke_invitation(
            db=db,
            current_user_id=actor.id,
            organization_id=organization_id,
            invitation_id=invitation_id,
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )

@router.post(
    "/organizations/{organization_id}/invitations/{invitation_id}/resend",
    response_model=OrganizationInvitationResponse,
    status_code=status.HTTP_200_OK,
)
def resend_invitation(
    organization_id: int,
    invitation_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        # 1. Générer un nouveau token
        invitation, _token = (
            OrganizationInvitationService.resend_invitation(
                db=db,
                current_user_id=actor.id,
                organization_id=organization_id,
                invitation_id=invitation_id,
            )
        )

        return invitation

    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )
