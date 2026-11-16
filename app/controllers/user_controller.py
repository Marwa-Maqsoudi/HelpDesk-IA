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

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


# Get authenticated user
# This dependency will be connected to AuthService/JWT
def get_current_user() -> User:
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required"
    )


# Create User
@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def create_user(user_data: UserCreate, db: Session = Depends(get_db)):
    service = UserService(db)

    try:
        return service.create_user(user_data)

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
