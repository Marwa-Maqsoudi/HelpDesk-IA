
import hashlib
import hmac

from sqlalchemy.orm import Session
from sqlalchemy import select

from app.models.user import User
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.repositories.user_repository import UserRepository
from app.schemas.user import (
    UserCreate,
    UserUpdate,
    UserPasswordChange
)
from app.core.security import (
    hash_password as argon2_hash_password,
    verify_password as argon2_verify_password
)


class UserService:

    def __init__(self, db: Session):
        self.db = db
        self.user_repository = UserRepository(db)

    # Password Security
    @staticmethod
    def hash_password(password: str) -> str:
        return argon2_hash_password(password)

    @staticmethod
    def verify_password(password: str, stored_hash: str) -> bool:

        if not stored_hash:
            return False

        # Vérifier les anciens mots de passe PBKDF2
        if not stored_hash.startswith("$argon2"):
            try:
                salt, expected_hash = stored_hash.split("$", 1)

                password_hash = hashlib.pbkdf2_hmac(
                    "sha256",
                    password.encode("utf-8"),
                    salt.encode("utf-8"),
                    600_000
                ).hex()

                return hmac.compare_digest(
                    password_hash,
                    expected_hash
                )

            except ValueError:
                return False

        # Vérifier les nouveaux mots de passe Argon2
        try:
            return argon2_verify_password(
                password,
                stored_hash
            )
        except Exception:
            return False

    # Create User
    def create_user(self, user_data: UserCreate) -> User:
        try:
            existing_user = self.user_repository.get_by_email(
                str(user_data.email)
            )

            if existing_user:
                raise ValueError("Email already exists")

            data = user_data.model_dump(exclude={"password"})

            data["password_hash"] = self.hash_password(
                user_data.password
            )

            user = self.user_repository.create(data)

            self.db.commit()
            self.db.refresh(user)

            return user

        except Exception:
            self.db.rollback()
            raise

    # Get User by ID
    def get_user_by_id(self, user_id: int) -> User:
        user = self.user_repository.get_by_id(user_id)

        if not user:
            raise ValueError("User not found")

        return user

    # Get User by Email
    def get_user_by_email(self, email: str) -> User:
        user = self.user_repository.get_by_email(email)

        if not user:
            raise ValueError("User not found")

        return user

    # Get All Users (Platform Admin only)
    def get_all_users(self, actor: User) -> list[User]:
        if not actor.is_platform_admin:
            raise PermissionError("Platform Admin access required")

        return self.user_repository.get_all()

    # Update User Profile
    def update_user(
        self,
        user_id: int,
        user_data: UserUpdate,
        actor: User
    ) -> User:
        user = self.get_user_by_id(user_id)

        if actor.id != user.id and not actor.is_platform_admin:
            raise PermissionError("You cannot update this account")

        try:
            data = user_data.model_dump(
                exclude_unset=True,
                exclude_none=True
            )

            updated_user = self.user_repository.update(user, data)

            self.db.commit()
            self.db.refresh(updated_user)

            return updated_user

        except Exception:
            self.db.rollback()
            raise

    # Change Password
    def change_password(
        self,
        user_id: int,
        password_data: UserPasswordChange,
        actor: User
    ) -> User:
        user = self.get_user_by_id(user_id)

        if actor.id != user.id:
            raise PermissionError("You can only change your own password")

        if not self.verify_password(
            password_data.current_password,
            user.password_hash
        ):
            raise ValueError("Current password is incorrect")

        try:
            user.password_hash = self.hash_password(
                password_data.new_password
            )

            self.db.commit()
            self.db.refresh(user)

            return user

        except Exception:
            self.db.rollback()
            raise

    # Deactivate User (Self or Platform Admin)
    def deactivate_user(
        self,
        user_id: int,
        actor: User
    ) -> User:
        user = self.get_user_by_id(user_id)

        if actor.id != user.id and not actor.is_platform_admin:
            raise PermissionError("You cannot deactivate this account")

        if not user.is_active:
            raise ValueError("User account is already inactive")

        try:
            # Find organizations currently owned by the target. Lock the
            # organizations before their memberships, matching the lock order
            # used by organization membership operations.
            owner_memberships = self.db.execute(
                select(OrganizationMember)
                .where(
                    OrganizationMember.user_id == user.id,
                    OrganizationMember.role == "owner",
                    OrganizationMember.is_active.is_(True),
                )
            ).scalars().all()
            organization_ids = {
                membership.organization_id for membership in owner_memberships
            }

            if organization_ids:
                organizations = self.db.execute(
                    select(Organization)
                    .where(Organization.id.in_(organization_ids))
                    .with_for_update()
                ).scalars().all()

                for organization in organizations:
                    organization.is_active = False

                memberships = self.db.execute(
                    select(OrganizationMember)
                    .where(OrganizationMember.organization_id.in_(organization_ids))
                    .with_for_update()
                ).scalars().all()

                for membership in memberships:
                    membership.is_active = False

            deactivated_user = self.user_repository.deactivate(user)

            self.db.commit()
            self.db.refresh(deactivated_user)

            return deactivated_user

        except Exception:
            self.db.rollback()
            raise

    # Reactivate User (Platform Admin only)
    def activate_user(
        self,
        user_id: int,
        actor: User
    ) -> User:
        if not actor.is_platform_admin:
            raise PermissionError("Platform Admin access required")

        user = self.get_user_by_id(user_id)

        if user.is_active:
            raise ValueError("User account is already active")

        try:
            activated_user = self.user_repository.activate(user)

            self.db.commit()
            self.db.refresh(activated_user)

            return activated_user

        except Exception:
            self.db.rollback()
            raise
