from uuid import uuid4

from app.services.audit_service import record_audit
from app.services.notification_service import notify_roles
from app.services.subscription_service import SubscriptionService
from sqlalchemy.orm import Session
from sqlalchemy import func, select

from app.models.user import User
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember

from app.repositories.organization_member_repository import (
    OrganizationMemberRepository,
)


class OrganizationMemberService:

    ALLOWED_ROLES = ("owner", "admin", "member")

    
    # ---------------------------------------------------------
    # Ajouter un membre existant ou réactiver son adhésion
    # ---------------------------------------------------------
    @staticmethod
    def add_member(
        db: Session,
        current_user_id: int,
        organization_id: int,
        user_id: int | None,
        role: str = "member",
        *,
        email: str | None = None
    ) -> OrganizationMember:

        try:
            # 1. Vérifier le rôle demandé
            if role not in ("admin", "member"):
                raise ValueError(
                    "Le rôle doit être 'admin' ou 'member'."
                )

            # 2. Verrouiller l'organisation pour éviter
            # les opérations concurrentes sur ses adhésions
            organization = db.execute(
                select(Organization)
                .where(Organization.id == organization_id)
                .with_for_update()
            ).scalar_one_or_none()

            if not organization or not organization.is_active:
                raise ValueError(
                    "Organisation introuvable ou inactive."
                )

            if email is not None:
                membership = OrganizationMemberRepository.get_by_user_and_organization(
                    db, current_user_id, organization_id
                )
                if not membership or not membership.is_active or membership.role not in ("owner", "admin"):
                    raise PermissionError("Permission insuffisante pour ajouter un membre.")
                if membership.role == "admin" and role != "member":
                    raise PermissionError("Un Admin peut uniquement ajouter des membres.")
                subscription = SubscriptionService(db, organization_id)
                subscription.require_projected_operational(membership)
                matches = db.scalars(
                    select(User.id).where(
                        func.lower(User.email) == email.strip().lower(),
                        User.is_active.is_(True), User.is_platform_admin.is_(False),
                    ).limit(2)
                ).all()
                if len(matches) != 1:
                    raise ValueError("Impossible d’ajouter ce compte.")
                user_id = matches[0]

            if user_id is None:
                raise ValueError("Utilisateur à ajouter introuvable ou inactif.")

            # 3. Verrouiller les comptes dans l'ordre croissant des IDs
            user_ids = sorted({current_user_id, user_id})

            locked_users = db.execute(
                select(User)
                .where(User.id.in_(user_ids))
                .order_by(User.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalars().all()

            users_by_id = {user.id: user for user in locked_users}

            current_user = users_by_id.get(current_user_id)
            new_user = users_by_id.get(user_id)

            if not current_user or not current_user.is_active:
                raise ValueError("Utilisateur demandeur invalide.")

            if email is not None and (
                not new_user or not new_user.is_active or new_user.is_platform_admin
                or new_user.email.strip().lower() != email.strip().lower()
            ):
                raise ValueError("Impossible d’ajouter ce compte.")

            if not new_user or not new_user.is_active:
                raise ValueError(
                    "Utilisateur à ajouter introuvable ou inactif."
                )

            # 4. Vérifier l'adhésion et les permissions du demandeur
            current_membership = (
                OrganizationMemberRepository
                .get_by_user_and_organization(
                    db, current_user_id, organization_id
                )
            )

            if (
                not current_membership
                or not current_membership.is_active
            ):
                raise PermissionError(
                    "Vous n'êtes pas membre actif de cette organisation."
                )

            if current_membership.role not in ("owner", "admin"):
                raise PermissionError(
                    "Permission insuffisante pour ajouter un membre."
                )

            SubscriptionService(db, organization_id).require_operational(current_membership)

            # 5. Un Admin peut uniquement ajouter un membre
            if (
                current_membership.role == "admin"
                and role != "member"
            ):
                raise PermissionError(
                    "Un Admin peut uniquement ajouter des membres."
                )

            # 6. Empêcher un utilisateur de s'ajouter lui-même
            if current_user_id == user_id:
                raise ValueError(
                    "Vous êtes déjà membre de cette organisation."
                )

            # 7. Vérifier si une ancienne adhésion existe
            existing_membership = (
                OrganizationMemberRepository
                .get_by_user_and_organization(
                    db, user_id, organization_id
                )
            )

            # 8. Empêcher les adhésions en double
            if (
                existing_membership
                and existing_membership.is_active
            ):
                raise ValueError(
                    "Cet utilisateur est déjà membre."
                )

            SubscriptionService(db, organization_id).check_member(role)

            # 9. Réactiver une ancienne adhésion
            if existing_membership:
                existing_membership.role = role
                existing_membership.is_active = True
                existing_membership.quota_suspended = False

                db.flush()
                membership = existing_membership

            # 10. Créer une nouvelle adhésion
            else:
                membership = OrganizationMemberRepository.create(
                    db,
                    user_id,
                    organization_id,
                    role
                )

            # 11. Valider la transaction
            notify_roles(db, f"membership:{membership.id}:{uuid4().hex}", "membership_added", organization_id,
                         ("owner",), data={"membership_id": membership.id})
            SubscriptionService(db, organization_id).alert_resource_quota(role)
            record_audit(db, "membership_added", membership.id, actor_id=current_user_id,
                         organization_id=organization_id, details={"role": role})
            db.commit()
            db.refresh(membership)

            return membership

        except Exception:
            db.rollback()
            raise


    # ---------------------------------------------------------
    # Consulter les membres d'une organisation
    # ---------------------------------------------------------
    @staticmethod
    def get_members(
        db: Session,
        current_user_id: int,
        organization_id: int
    ) -> list[OrganizationMember]:

        organization = db.get(Organization, organization_id)

        if not organization or not organization.is_active:
            raise ValueError("Organisation introuvable ou inactive.")

        membership = (
            OrganizationMemberRepository
            .get_by_user_and_organization(
                db, current_user_id, organization_id
            )
        )

        if not membership or not membership.is_active:
            raise PermissionError("Accès refusé.")

        SubscriptionService(db, organization_id).require_operational(membership)
        return [
            member
            for member in OrganizationMemberRepository.get_by_organization(
                db, organization_id
            )
            if member.is_active
        ]

    @staticmethod
    def get_member_profiles(db: Session, current_user_id: int, organization_id: int):
        actor_membership = OrganizationMemberRepository.get_by_user_and_organization(
            db, current_user_id, organization_id
        )
        if not actor_membership or not actor_membership.is_active or actor_membership.role not in ("owner", "admin"):
            raise PermissionError("Accès refusé.")

        subscription = SubscriptionService(db, organization_id)
        projection, plan, _ = subscription.project()
        subscription.require_projected_operational(actor_membership, projection)
        rows = db.execute(
            select(OrganizationMember, User.full_name, User.email, User.is_active)
            .join(User, User.id == OrganizationMember.user_id)
            .where(OrganizationMember.organization_id == organization_id)
            .order_by(OrganizationMember.id)
        ).all()
        available = {
            role: sum(
                member.role == role and member.is_active and account_active
                and not subscription.projected_suspended(member, projection)
                for member, _, _, account_active in rows
            ) < limit and not getattr(projection, flag)
            for role, limit, flag in (
                ("admin", plan.admins, "admin_selection_required"),
                ("member", plan.agents, "agent_selection_required"),
            )
        }
        return [
            {
                "id": member.id, "user_id": member.user_id, "organization_id": member.organization_id,
                "role": member.role, "joined_at": member.joined_at, "is_active": member.is_active,
                "quota_suspended": member.is_active and subscription.projected_suspended(member, projection),
                "full_name": full_name, "email": email, "account_active": account_active,
                "can_reactivate": (
                    not member.is_active and account_active and available.get(member.role, False)
                    and (actor_membership.role == "owner" or member.role == "member")
                ),
            }
            for member, full_name, email, account_active in rows
        ]

    # ---------------------------------------------------------
    # Consulter une adhésion précise
    # ---------------------------------------------------------
    @staticmethod
    def get_membership(
        db: Session,
        current_user_id: int,
        organization_id: int,
        target_user_id: int
    ) -> OrganizationMember:

        organization = db.get(Organization, organization_id)

        if not organization or not organization.is_active:
            raise ValueError("Organisation introuvable ou inactive.")

        membership = (
            OrganizationMemberRepository
            .get_by_user_and_organization(
                db, current_user_id, organization_id
            )
        )

        if not membership or not membership.is_active:
            raise PermissionError("Accès refusé.")

        SubscriptionService(db, organization_id).require_operational(membership)
        target = (
            OrganizationMemberRepository
            .get_by_user_and_organization(
                db, target_user_id, organization_id
            )
        )

        if not target or not target.is_active:
            raise ValueError("Adhésion introuvable.")

        return target

    # ---------------------------------------------------------
    # Désactiver un membre sans supprimer son historique
    # ---------------------------------------------------------
    
    @staticmethod
    def deactivate_member(
        db: Session,
        current_user_id: int,
        organization_id: int,
        user_id: int
    ) -> OrganizationMember:

        try:
            # 1. Verrouiller l'organisation pendant l'opération
            organization = db.execute(
                select(Organization)
                .where(Organization.id == organization_id)
                .with_for_update()
            ).scalar_one_or_none()

            if not organization or not organization.is_active:
                raise ValueError("Organisation introuvable ou inactive.")

            # 2. Vérifier les droits du demandeur
            current_membership = (
                OrganizationMemberRepository
                .get_by_user_and_organization(
                    db, current_user_id, organization_id
                )
            )

            if (
                not current_membership
                or not current_membership.is_active
                or current_membership.role not in ("owner", "admin")
            ):
                raise PermissionError("Permission insuffisante.")

            SubscriptionService(db, organization_id).require_operational(current_membership)

            # 3. Récupérer le membre à désactiver
            target = (
                OrganizationMemberRepository
                .get_by_user_and_organization(
                    db, user_id, organization_id
                )
            )

            if not target or not target.is_active:
                raise ValueError("Adhésion introuvable ou déjà inactive.")

            # 4. Protéger le propriétaire
            if target.role == "owner":
                raise ValueError(
                    "Transférez d'abord la propriété à un autre membre."
                )

            if (
                current_membership.role == "admin"
                and target.role == "admin"
            ):
                raise PermissionError(
                    "Un Admin ne peut pas désactiver l'adhésion d'un autre Admin."
                )

            # 5. Désactivation logique
            OrganizationMemberRepository.deactivate(db, target)

            # 6. Valider la transaction
            from app.services.ticket_workflow_service import redistribute
            redistribute(db, organization_id)
            notify_roles(db, f"membership:{target.id}:{uuid4().hex}", "membership_deactivated", organization_id,
                         ("owner",), data={"membership_id": target.id})
            record_audit(db, "membership_deactivated", target.id, actor_id=current_user_id,
                         organization_id=organization_id)
            db.commit()
            db.refresh(target)

            return target

        except Exception:
            db.rollback()
            raise

    # ---------------------------------------------------------
    # Transférer la propriété de manière atomique
    # ---------------------------------------------------------
    @staticmethod
    def transfer_ownership(
        db: Session,
        current_owner_id: int,
        organization_id: int,
        new_owner_id: int
    ) -> tuple[OrganizationMember, OrganizationMember]:

        try:
            if current_owner_id == new_owner_id:
                raise ValueError(
                    "Le nouvel Owner doit être un autre utilisateur."
                )

            # Verrouiller l'organisation pour sérialiser les transferts.
            organization = db.execute(
                select(Organization)
                .where(Organization.id == organization_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one_or_none()

            if not organization or not organization.is_active:
                raise ValueError("Organisation introuvable ou inactive.")

            # Lock both accounts in ID order, after the organization lock.
            users = db.execute(
                select(User)
                .where(User.id.in_(sorted((current_owner_id, new_owner_id))))
                .order_by(User.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalars().all()
            users_by_id = {user.id: user for user in users}

            if (
                current_owner_id not in users_by_id
                or not users_by_id[current_owner_id].is_active
            ):
                raise ValueError("L'Owner actuel doit exister et être actif.")

            if (
                new_owner_id not in users_by_id
                or not users_by_id[new_owner_id].is_active
            ):
                raise ValueError("Le nouvel Owner doit être actif.")

            # Lock the relevant memberships only after both account locks.
            memberships = db.execute(
                select(OrganizationMember)
                .where(
                    OrganizationMember.organization_id == organization_id,
                    OrganizationMember.user_id.in_(
                        sorted((current_owner_id, new_owner_id))
                    ),
                )
                .order_by(OrganizationMember.user_id, OrganizationMember.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalars().all()
            memberships_by_user_id = {
                membership.user_id: membership for membership in memberships
            }
            old_owner = memberships_by_user_id.get(current_owner_id)
            new_owner = memberships_by_user_id.get(new_owner_id)

            if (
                not old_owner
                or not old_owner.is_active
                or old_owner.role != "owner"
            ):
                raise PermissionError(
                    "Seul l'Owner actuel peut transférer la propriété."
                )

            if not new_owner or not new_owner.is_active:
                raise ValueError(
                    "Le nouvel Owner doit être un membre actif."
                )

            subscriptions = SubscriptionService(db, organization_id)
            subscriptions.require_operational(new_owner)
            subscriptions.check_member("admin", new_owner.id)

            # L'ancien Owner devient Admin avant la promotion du nouveau.
            if new_owner.role == "admin":
                new_owner.quota_suspended = True
                db.flush()
            old_owner.role = "admin"
            db.flush()

            new_owner.role = "owner"
            new_owner.quota_suspended = False
            db.flush()

            from app.services.ticket_workflow_service import redistribute
            redistribute(db, organization_id)
            notify_roles(db, f"membership:{new_owner.id}:{uuid4().hex}", "ownership_transferred", organization_id,
                         ("owner",), data={"membership_id": new_owner.id})
            subscriptions.alert_resource_quota("admin")
            record_audit(db, "ownership_transferred", new_owner.id, actor_id=current_owner_id,
                         organization_id=organization_id)
            db.commit()

            db.refresh(old_owner)
            db.refresh(new_owner)

            return old_owner, new_owner

        except Exception:
            db.rollback()
            raise

    #=============================================
    # Elle empêche un Admin de devenir Owner ou de modifier les rôles des autres membres. Le transfert de propriété reste une opération distincte, réservée à l'Owner.
    #=============================================
    @staticmethod
    def update_member_role(
        db: Session,
        current_user_id: int,
        organization_id: int,
        target_user_id: int,
        new_role: str
    ) -> OrganizationMember:

        try:
            # 1. Vérifier le rôle demandé
            if new_role not in ("admin", "member"):
                raise ValueError("Rôle demandé invalide.")

            # 2. Verrouiller l'organisation
            organization = db.execute(
                select(Organization)
                .where(Organization.id == organization_id)
                .with_for_update()
            ).scalar_one_or_none()

            if not organization or not organization.is_active:
                raise ValueError("Organisation introuvable ou inactive.")

            # 3. Vérifier que le demandeur est l'Owner
            current_membership = (
                OrganizationMemberRepository
                .get_by_user_and_organization(
                    db, current_user_id, organization_id
                )
            )

            if (
                not current_membership
                or not current_membership.is_active
                or current_membership.role != "owner"
            ):
                raise PermissionError(
                    "Seul l'Owner peut modifier les rôles."
                )

            # 4. Récupérer le membre concerné
            target = (
                OrganizationMemberRepository
                .get_by_user_and_organization(
                    db, target_user_id, organization_id
                )
            )

            if not target or not target.is_active:
                raise ValueError("Membre introuvable ou inactif.")

            # 5. Empêcher la modification de son propre rôle
            if target.user_id == current_user_id:
                raise ValueError(
                    "L'Owner ne peut pas modifier son propre rôle ici."
                )

            role_changed = new_role != target.role
            if role_changed:
                SubscriptionService(db, organization_id).check_member(new_role, target.id)
                target.quota_suspended = False

            # 6. Modifier le rôle
            target.role = new_role
            db.flush()

            from app.services.ticket_workflow_service import redistribute
            redistribute(db, organization_id)
            if role_changed:
                notify_roles(db, f"membership:{target.id}:{uuid4().hex}", "membership_role_changed", organization_id,
                             ("owner",), data={"membership_id": target.id})
                SubscriptionService(db, organization_id).alert_resource_quota(new_role)
            if role_changed:
                record_audit(db, "membership_role_changed", target.id, actor_id=current_user_id,
                             organization_id=organization_id, details={"role": new_role})
            db.commit()
            db.refresh(target)

            return target

        except Exception:
            db.rollback()
            raise
