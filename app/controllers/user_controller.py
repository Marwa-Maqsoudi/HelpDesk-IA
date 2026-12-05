from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.schemas.user import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserPasswordChange
)
from app.services.user_service import UserService

from fastapi.security import OAuth2PasswordBearer
from app.core.security import decode_access_credentials

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


# Récupérer le token JWT depuis Authorization: Bearer ...
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# Get authenticated user
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    """Retourne l'utilisateur authentifié à partir de son JWT."""

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    # 1. Vérifier le token et récupérer l'identifiant
    try:
        user_id, auth_version = decode_access_credentials(token)
    except ValueError:
        raise credentials_exception

    # 2. Chercher l'utilisateur dans PostgreSQL
    user = db.get(User, user_id)

    # 3. Vérifier qu'il existe et que son compte est actif
    if user is None or not user.is_active or getattr(user, 'auth_version', 0) != auth_version:
        raise credentials_exception

    # 4. Retourner l'utilisateur authentifié
    return user


# Create User
@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def create_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    if not actor.is_platform_admin:
        raise HTTPException(status_code=403, detail="Platform Admin access required")
    service = UserService(db)

    try:
        return service.create_user(user_data, actor_id=actor.id)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error)
        )


# Get User by ID
@router.get(
    "/{user_id}",
    response_model=UserResponse
)
def get_user_by_id(
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user)
):
    service = UserService(db)

    try:
        user = service.get_user_by_id(user_id)

        if actor.id != user.id and not actor.is_platform_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot access this account"
            )

        return user

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        )


# Get User by Email
@router.get(
    "/email/{email}",
    response_model=UserResponse
)
def get_user_by_email(
    email: str,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user)
):
    service = UserService(db)

    if not actor.is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform Admin access required"
        )

    try:
        return service.get_user_by_email(email)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        )


# Get All Users (Platform Admin only)
@router.get(
    "/",
    response_model=list[UserResponse]
)
def get_all_users(
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user)
):
    service = UserService(db)

    try:
        return service.get_all_users(actor)

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error)
        )


# Update User Profile
@router.patch(
    "/{user_id}",
    response_model=UserResponse
)
def update_user(
    user_id: int,
    user_data: UserUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user)
):
    service = UserService(db)

    try:
        return service.update_user(
            user_id,
            user_data,
            actor
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error)
        )


# Change Password
@router.patch(
    "/{user_id}/password",
    response_model=UserResponse
)
def change_password(
    user_id: int,
    password_data: UserPasswordChange,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user)
):
    service = UserService(db)

    try:
        return service.change_password(
            user_id,
            password_data,
            actor
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error)
        )


# Deactivate User
@router.delete(
    "/{user_id}",
    response_model=UserResponse
)
def deactivate_user(
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user)
):
    service = UserService(db)

    try:
        return service.deactivate_user(
            user_id,
            actor
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error)
        )


# Reactivate User (Platform Admin only)
@router.patch(
    "/{user_id}/activate",
    response_model=UserResponse
)
def activate_user(
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user)
):
    service = UserService(db)

    try:
        return service.activate_user(
            user_id,
            actor
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except PermissionError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error)
        )
