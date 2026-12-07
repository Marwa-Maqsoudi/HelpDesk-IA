
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.controllers.user_controller import get_current_user

from app.schemas.organization_member import (
    OrganizationMemberCreate,
    OrganizationMemberByEmail,
    OrganizationMemberProfile,
    OrganizationMemberUpdate,
    OrganizationMemberResponse,
    OrganizationOwnershipTransfer,
    OrganizationOwnershipTransferResponse,
)

from app.services.organization_member_service import (
    OrganizationMemberService,
)


router = APIRouter(
    prefix="/organizations/{organization_id}/members",
    tags=["Organization Members"],
)


# ---------------------------------------------------------
# 1. Ajouter un membre déjà inscrit
# ---------------------------------------------------------
@router.post(
    "/",
    response_model=OrganizationMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_member(
    organization_id: int,
    member_data: OrganizationMemberCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        return OrganizationMemberService.add_member(
            db=db,
            current_user_id=actor.id,
            organization_id=organization_id,
            user_id=member_data.user_id,
            role=member_data.role,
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


# ---------------------------------------------------------
# 2. Consulter les membres actifs d'une organisation
# ---------------------------------------------------------
@router.get(
    "/",
    response_model=list[OrganizationMemberResponse],
)
def get_members(
    organization_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        return OrganizationMemberService.get_members(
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


@router.get("/profiles", response_model=list[OrganizationMemberProfile])
def get_member_profiles(
    organization_id: int,
    response: Response,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        response.headers["Cache-Control"] = "private, no-store"
        return OrganizationMemberService.get_member_profiles(db, actor.id, organization_id)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error


@router.post("/by-email", response_model=OrganizationMemberResponse, status_code=201)
def add_member_by_email(
    organization_id: int,
    member_data: OrganizationMemberByEmail,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        return OrganizationMemberService.add_member(
            db, actor.id, organization_id, None, member_data.role, email=member_data.email,
        )
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Impossible d’ajouter ce compte.") from error
    except HTTPException as error:
        if error.status_code == 409:
            raise HTTPException(status_code=400, detail="Impossible d’ajouter ce compte.") from error
        raise


# ---------------------------------------------------------
# 3. Consulter une adhésion précise
# ---------------------------------------------------------
@router.get(
    "/{user_id}",
    response_model=OrganizationMemberResponse,
)
def get_membership(
    organization_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        return OrganizationMemberService.get_membership(
            db=db,
            current_user_id=actor.id,
            organization_id=organization_id,
            target_user_id=user_id,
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
# 4. Modifier le rôle d'un membre
# ---------------------------------------------------------
@router.patch(
    "/{user_id}/role",
    response_model=OrganizationMemberResponse,
)
def update_member_role(
    organization_id: int,
    user_id: int,
    member_data: OrganizationMemberUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        return OrganizationMemberService.update_member_role(
            db=db,
            current_user_id=actor.id,
            organization_id=organization_id,
            target_user_id=user_id,
            new_role=member_data.role,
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


# ---------------------------------------------------------
# 5. Désactiver un membre
# ---------------------------------------------------------
@router.patch(
    "/{user_id}/deactivate",
    response_model=OrganizationMemberResponse,
)
def deactivate_member(
    organization_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        return OrganizationMemberService.deactivate_member(
            db=db,
            current_user_id=actor.id,
            organization_id=organization_id,
            user_id=user_id,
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


# ---------------------------------------------------------
# 6. Transférer la propriété
# ---------------------------------------------------------
@router.post(
    "/transfer-ownership",
    response_model=OrganizationOwnershipTransferResponse,
)
def transfer_ownership(
    organization_id: int,
    transfer_data: OrganizationOwnershipTransfer,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    try:
        old_owner, new_owner = (
            OrganizationMemberService.transfer_ownership(
                db=db,
                current_owner_id=actor.id,
                organization_id=organization_id,
                new_owner_id=transfer_data.new_owner_id,
            )
        )

        return {
            "old_owner": old_owner,
            "new_owner": new_owner,
        }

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
