
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.core.security import (
    hash_password,
    create_access_token
)
from app.schemas.auth import RegisterRequest
from app.services.user_service import UserService


class AuthService:

    def __init__(self, db: Session):
        self.db = db
        self.user_repository = UserRepository(db)

    # Register
    def register(self, user_data: RegisterRequest) -> User:
        try:
            email = str(user_data.email).strip().lower()

            existing_user = self.user_repository.get_by_email(email)

            if existing_user:
                raise ValueError("Email already exists")

            password_hashed = hash_password(user_data.password)

            user = self.user_repository.create({
                "full_name": user_data.full_name,
                "email": email,
                "password_hash": password_hashed
            })

            self.db.commit()
            self.db.refresh(user)

            return user

        except Exception:
            self.db.rollback()
            raise

    # Login
    def login(self, email: str, password: str) -> dict:
        email = email.strip().lower()

        user = self.user_repository.get_by_email(email)

        if not user or not UserService.verify_password(
            password,
            user.password_hash
        ):
            raise ValueError("Email ou mot de passe incorrect")

        if not user.is_active:
            raise ValueError("Compte inactif")

        access_token = create_access_token(user.id, user.auth_version or 0)

        return {
            "access_token": access_token,
            "token_type": "bearer"
        }
