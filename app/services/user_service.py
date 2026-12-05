from app.services.subscription_service import SubscriptionService, problem
import hashlib
import hmac

from fastapi import HTTPException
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


from app.services.audit_service import record_audit
from app.services.notification_service import notify_platform

class UserService:

    DEACTIVATION_DISCOVERY_MAX_ATTEMPTS = 5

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
    def create_user(self, user_data: UserCreate, *, actor_id=None) -> User:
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

            if actor_id is not None:
                self.db.flush()
                record_audit(self.db, "account_created", user.id, actor_id=actor_id)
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

            if data and actor.id != user_id and actor.is_platform_admin:
                record_audit(self.db, "account_profile_updated", user_id, actor_id=actor.id)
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
            self.db.refresh(user, with_for_update=True)
            if not self.verify_password(password_data.current_password, user.password_hash):
                raise ValueError("Current password is incorrect")
            user.password_hash = self.hash_password(password_data.new_password)
            user.auth_version = (user.auth_version or 0) + 1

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
        # This initial lookup preserves the existing not-found and permission
        # behavior; it is not a row lock. The locked, refreshed lookup below
        # is authoritative for the deactivation.
        user = self.get_user_by_id(user_id)

        if actor.id != user.id and not actor.is_platform_admin:
            raise PermissionError("You cannot deactivate this account")

        try:
            for attempt in range(self.DEACTIVATION_DISCOVERY_MAX_ATTEMPTS):
                # Lock organizations first, in a stable order shared with
                # ownership transfers, membership changes, and ticket creation.
                organization_ids = self.db.scalars(
                    select(OrganizationMember.organization_id)
                    .where(
                        OrganizationMember.user_id == user_id,
                        OrganizationMember.is_active.is_(True),
                    )
                    .distinct()
                    .order_by(OrganizationMember.organization_id)
                ).all()

                organizations = []
                if organization_ids:
                    organizations = self.db.execute(
                        select(Organization)
                        .where(Organization.id.in_(organization_ids))
                        .order_by(Organization.id)
                        .with_for_update()
                        .execution_options(populate_existing=True)
                    ).scalars().all()
                locked_organization_ids = {
                    organization.id for organization in organizations
                }

                # Lock and refresh the account only after all discovered
                # organizations have been locked.
                user = self.db.execute(
                    select(User)
                    .where(User.id == user_id)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                ).scalar_one_or_none()

                if user is None:
                    raise ValueError("User not found")
                if not user.is_active:
                    if actor.is_platform_admin and actor.id != user.id and user.invitation_reactivation_allowed:
                        user.invitation_reactivation_allowed = False
                        record_audit(self.db, "account_invitation_reactivation_blocked", user.id, actor_id=actor.id)
                        self.db.commit()
                        self.db.refresh(user)
                        return user
                    raise ValueError("User account is already inactive")

                # Membership creators that follow the same lock order cannot
                # add an active membership after this user lock. A creator
                # that committed while the initial scan was running can,
                # however, have introduced an organization we did not lock.
                active_organization_ids = set(self.db.scalars(
                    select(OrganizationMember.organization_id)
                    .where(
                        OrganizationMember.user_id == user_id,
                        OrganizationMember.is_active.is_(True),
                    )
                    .distinct()
                    .order_by(OrganizationMember.organization_id)
                ).all())
                newly_discovered_ids = (
                    active_organization_ids - locked_organization_ids
                )

                if newly_discovered_ids:
                    # Never acquire an organization lock after the user lock.
                    # Roll back every lock and restart discovery in order.
                    self.db.rollback()
                    if attempt + 1 < self.DEACTIVATION_DISCOVERY_MAX_ATTEMPTS:
                        continue
                    raise ValueError(
                        "Les adhésions changent simultanément. "
                        "Veuillez réessayer la désactivation."
                    )

                # Re-read Owner memberships only after discovery is stable.
                owner_memberships = []
                if locked_organization_ids:
                    owner_memberships = self.db.execute(
                        select(OrganizationMember)
                        .where(
                            OrganizationMember.user_id == user_id,
                            OrganizationMember.organization_id.in_(
                                locked_organization_ids
                            ),
                            OrganizationMember.role == "owner",
                            OrganizationMember.is_active.is_(True),
                        )
                        .order_by(
                            OrganizationMember.organization_id,
                            OrganizationMember.id,
                        )
                        .with_for_update()
                        .execution_options(populate_existing=True)
                    ).scalars().all()

                owner_organization_ids = {
                    membership.organization_id
                    for membership in owner_memberships
                }

                if owner_organization_ids:
                    for organization in organizations:
                        if organization.id in owner_organization_ids:
                            if organization.is_active:
                                organization.is_active = False
                                audit = record_audit(self.db, "organization_deactivated", organization.id,
                                                     actor_id=actor.id, organization_id=organization.id)
                                self.db.flush()
                                notify_platform(self.db, f"audit:{audit.id}", "organization_deactivated",
                                                data={"organization_id": organization.id})

                    memberships = self.db.execute(
                        select(OrganizationMember)
                        .where(
                            OrganizationMember.organization_id.in_(
                                owner_organization_ids
                            )
                        )
                        .order_by(
                            OrganizationMember.organization_id,
                            OrganizationMember.id,
                        )
                        .with_for_update()
                        .execution_options(populate_existing=True)
                    ).scalars().all()

                    for membership in memberships:
                        membership.is_active = False

                user.invitation_reactivation_allowed = actor.id == user.id and not user.is_platform_admin
                if user.invitation_reactivation_allowed:
                    former_memberships = self.db.scalars(
                        select(OrganizationMember)
                        .where(
                            OrganizationMember.user_id == user.id,
                            OrganizationMember.is_active.is_(True),
                        )
                        .order_by(OrganizationMember.organization_id, OrganizationMember.id)
                        .with_for_update()
                    )
                    for membership in former_memberships:
                        membership.is_active = False

                user.auth_version = (user.auth_version or 0) + 1
                deactivated_user = self.user_repository.deactivate(user)
                from app.services.ticket_workflow_service import redistribute
                for organization_id in sorted(locked_organization_ids):
                    redistribute(self.db, organization_id)

                record_audit(self.db, "account_deactivated", user.id, actor_id=actor.id,
                             details={"mode": "voluntary" if actor.id == user.id else "administrative"})
                self.db.commit()
                self.db.refresh(deactivated_user)
                return deactivated_user

            raise ValueError(
                "Les adhésions changent simultanément. "
                "Veuillez réessayer la désactivation."
            )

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
            memberships = list(self.db.scalars(
                select(OrganizationMember).where(
                    OrganizationMember.user_id == user_id,
                    OrganizationMember.is_active.is_(True),
                ).order_by(OrganizationMember.organization_id)
            ))
            for membership in memberships:
                SubscriptionService(self.db, membership.organization_id).lock()
            self.db.refresh(user, with_for_update=True)
            if user.is_active:
                raise ValueError("User account is already active")
            for membership in memberships:
                if membership.role == "owner":
                    continue
                subscriptions = SubscriptionService(self.db, membership.organization_id)
                try:
                    subscriptions.check_member(membership.role, membership.id)
                except HTTPException as error:
                    if error.status_code != 409:
                        raise
                    membership.quota_suspended = True
            user.invitation_reactivation_allowed = False
            activated_user = self.user_repository.activate(user)

            record_audit(self.db, "account_activated", user.id, actor_id=actor.id)
            self.db.commit()
            self.db.refresh(activated_user)

            return activated_user

        except Exception:
            self.db.rollback()
            raise
