from app.services.audit_service import record_audit
from app.services.mail_dispatch_service import new_invitation_secret, queue_mail
from app.services.notification_service import notify_roles
from app.services.subscription_service import SubscriptionService
import hashlib

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.services.user_service import UserService
from app.schemas.organization_invitation import InvitationReactivation, InvitationRegistration
from app.models.organization import Organization
from app.models.organization_invitation import OrganizationInvitation
from app.models.organization_member import OrganizationMember
from app.models.user import User

from app.repositories.organization_invitation_repository import (
    OrganizationInvitationRepository
)
from app.repositories.organization_member_repository import (
    OrganizationMemberRepository,
)


def require_invitation_operation(db, organization_id, membership, *, read_only=False):
    service = SubscriptionService(db, organization_id)
    if read_only:
        service.require_projected_operational(membership)
    else:
        service.require_operational(membership)


class OrganizationInvitationService:
    
    INVITATION_EXPIRATION_DAYS = 7
    RESEND_COOLDOWN_SECONDS = 60
    
    # ---------------------------------------------------------
    # Créer une invitation (Owner uniquement)
    # ---------------------------------------------------------
    """Cycle de création d'une invitation:
    1. Un Owner demande l'invitation d'une adresse e-mail.
    2. Le Service vérifie ses permissions et l'absence de compte existant.
    3. Le système vérifie qu'aucune invitation valide n'est déjà en attente.
    4. Il génère un token aléatoire sécurisé et stocke uniquement son hash SHA-256.
    5. Il enregistre l'invitation avec une expiration de 7 jours.
    6. Il retourne l'invitation et le token brut, qui servira à construire le lien d'invitation."""
    
    @staticmethod
    #crée l'invitation et génère un token sécurisé
    def create_invitation(
        db: Session,
        current_user_id: int,
        organization_id: int,
        email: str,
        role: str = "member"
    ) -> tuple[OrganizationInvitation, str]:

        try:
            # 1. Vérifier le rôle demandé
            if role not in ("admin", "member"):
                raise ValueError(
                    "Le rôle doit être 'admin' ou 'member'."
                )

            # 2. Normaliser l'adresse email
            email = email.strip().lower()

            if not email:
                raise ValueError("L'adresse email est obligatoire.")

            # 3. Verrouiller l'organisation
            organization = db.execute(
                select(Organization)
                .where(Organization.id == organization_id)
                .with_for_update()
            ).scalar_one_or_none()

            if not organization or not organization.is_active:
                raise ValueError(
                    "Organisation introuvable ou inactive."
                )

            # 4. Vérifier que le demandeur est actif
            current_user = db.get(User, current_user_id)

            if not current_user or not current_user.is_active:
                raise ValueError("Utilisateur demandeur invalide.")

            # 5. Vérifier que le demandeur est Owner
            current_membership = (
                OrganizationMemberRepository
                .get_by_user_and_organization(
                    db,
                    current_user_id,
                    organization_id
                )
            )

            if (
                not current_membership
                or not current_membership.is_active
                or current_membership.role != "owner"
            ):
                raise PermissionError(
                    "Seul l'Owner peut envoyer des invitations."
                )

            require_invitation_operation(db, organization_id, current_membership)

            # 6. Vérifier si l'adresse appartient déjà
            # à un utilisateur inscrit
            existing_user = db.scalar(
                select(User).where(
                    func.lower(User.email) == email
                )
            )

            if existing_user and db.scalar(select(OrganizationMember.id).where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.user_id == existing_user.id,
                OrganizationMember.is_active.is_(True),
            )):
                raise ValueError("Cet utilisateur est déjà membre de cette organisation.")

            # 7. Vérifier les invitations en attente
            existing_invitation = (
                OrganizationInvitationRepository
                .get_pending_by_email_and_organization(
                    db,
                    email,
                    organization_id
                )
            )

            now = datetime.now(timezone.utc)

            if existing_invitation:
                expires_at = existing_invitation.expires_at
                if expires_at.tzinfo is None:
                    expires_at = expires_at.replace(tzinfo=timezone.utc)
                if expires_at > now:
                    raise ValueError(
                        "Une invitation est déjà en attente "
                        "pour cette adresse email."
                    )

                # Libérer l'index unique des invitations pending
                OrganizationInvitationRepository.update(
                    db,
                    existing_invitation,
                    status="expired"
                )

            # 8. Générer un token sécurisé
            SubscriptionService(db, organization_id).check_member(role, invitation=True)

            nonce, token = new_invitation_secret()

            # 9. Stocker uniquement son hash
            token_hash = hashlib.sha256(
                token.encode("utf-8")
            ).hexdigest()

            # 10. Créer l'invitation
            invitation = OrganizationInvitation(
                organization_id=organization_id,
                email=email,
                token_hash=token_hash,
                role=role,
                status="pending",
                invited_by=current_user_id,
                expires_at=now + timedelta(
                    days=OrganizationInvitationService
                    .INVITATION_EXPIRATION_DAYS
                )
            )

            invitation = (
                OrganizationInvitationRepository.create(
                    db,
                    invitation
                )
            )

            queue_mail(db, "invitation", invitation.id, invitation.email, nonce=nonce)
            notify_roles(db, f"invitation:{invitation.id}:created", "invitation_created", organization_id,
                         ("owner",), data={"invitation_id": invitation.id, "role": invitation.role})

            # 11. Valider la transaction
            record_audit(db, "invitation_created", invitation.id, actor_id=current_user_id,
                         organization_id=organization_id, details={"role": invitation.role})
            db.commit()
            db.refresh(invitation)

            # Le token brut est retourné une seule fois
            return invitation, token

        except Exception:
            db.rollback()
            raise

    
    # ---------------------------------------------------------
    # Accepter une invitation
    # ---------------------------------------------------------
    """ 1-La personne reçoit un lien contenant un token sécurisé.
        2-Elle crée un compte si elle n'en possède pas encore, puis se connecte.
        3-Le Service vérifie le token, son statut et sa date d'expiration.
        4-Il vérifie que l'e-mail du compte connecté correspond à l'invitation.
        5-Il crée ou réactive l'adhésion avec le rôle prévu.
        6-Il marque l'invitation comme accepted et valide les deux modifications dans une seule transaction."""
    @staticmethod
    def accept_invitation(
        db: Session,
        current_user_id: int | None,
        token: str,
        registration: InvitationRegistration | None = None,
        reactivation: InvitationReactivation | None = None
    ) -> OrganizationMember | None:

        try:
            if not token or not token.strip():
                raise ValueError("Token d'invitation obligatoire.")

            token_hash = hashlib.sha256(
                token.encode("utf-8")
            ).hexdigest()

            # 1. Identifier l'invitation sans la verrouiller
            invitation = (
                OrganizationInvitationRepository.get_by_token_hash(
                    db, token_hash
                )
            )

            if not invitation:
                raise ValueError("Invitation introuvable ou invalide.")

            invitation_id = invitation.id
            organization_id = invitation.organization_id

            # 2. Verrouiller d'abord l'organisation
            organization = db.execute(
                select(Organization)
                .where(Organization.id == organization_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one_or_none()

            if not organization or not organization.is_active:
                raise ValueError(
                    "Organisation introuvable ou inactive."
                )

            # 3. Verrouiller ensuite l'invitation
            invitation = db.execute(
                select(OrganizationInvitation)
                .where(
                    OrganizationInvitation.id == invitation_id,
                    OrganizationInvitation.organization_id == organization_id,
                    OrganizationInvitation.token_hash == token_hash
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one_or_none()

            if not invitation:
                raise ValueError("Invitation introuvable ou invalide.")

            # 4. Revérifier le statut après verrouillage
            if invitation.status != "pending":
                raise ValueError(
                    "Cette invitation n'est plus valide."
                )

            now = datetime.now(timezone.utc)

            # 5. Vérifier l'expiration
            expires_at = invitation.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at <= now:
                OrganizationInvitationRepository.update(
                    db, invitation, status="expired"
                )
                db.commit()
                return None

            account_query = select(User)
            if registration is None and reactivation is None:
                account_query = account_query.where(User.id == current_user_id)
            else:
                account_query = account_query.where(func.lower(User.email) == invitation.email)
            current_user = db.scalar(
                account_query.with_for_update().execution_options(populate_existing=True)
            )
            if registration is not None:
                if current_user is not None:
                    raise PermissionError("Cette invitation requiert une authentification.")
                current_user = User(
                    full_name=registration.full_name,
                    email=invitation.email,
                    password_hash=hash_password(registration.password.get_secret_value()),
                    is_platform_admin=False,
                )
                db.add(current_user)
                db.flush()

            if reactivation is not None:
                if (
                    current_user is None
                    or current_user.is_active
                    or current_user.is_platform_admin
                    or not current_user.invitation_reactivation_allowed
                    or not UserService.verify_password(
                        reactivation.password.get_secret_value(), current_user.password_hash
                    )
                ):
                    raise PermissionError("Réactivation impossible avec cette invitation.")
                current_user.is_active = True
                current_user.invitation_reactivation_allowed = False

            if not current_user or not current_user.is_active:
                raise ValueError("Utilisateur connecté introuvable ou inactif.")

            if current_user.email.strip().lower() != invitation.email:
                raise PermissionError("Cette invitation est destinée à une autre adresse email.")
            current_user_id = current_user.id

            # 7. Vérifier l'adhésion existante
            existing_membership = db.execute(
                select(OrganizationMember)
                .where(
                    OrganizationMember.user_id == current_user_id,
                    OrganizationMember.organization_id == organization_id,
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one_or_none()

            if existing_membership and existing_membership.is_active:
                raise ValueError(
                    "Vous êtes déjà membre de cette organisation."
                )

            SubscriptionService(db, organization_id).check_member(invitation.role)

            # 8. Créer ou réactiver l'adhésion
            if existing_membership:
                existing_membership.role = invitation.role
                existing_membership.is_active = True
                existing_membership.quota_suspended = False
                db.flush()
                membership = existing_membership
            else:
                membership = OrganizationMemberRepository.create(
                    db,
                    current_user_id,
                    organization_id,
                    invitation.role
                )

            # 9. Marquer l'invitation comme acceptée
            OrganizationInvitationRepository.update(
                db,
                invitation,
                status="accepted",
                accepted_at=now
            )

            notify_roles(db, f"invitation:{invitation.id}:accepted", "invitation_accepted", organization_id,
                         ("owner",), data={"invitation_id": invitation.id, "membership_id": membership.id})
            SubscriptionService(db, organization_id).alert_resource_quota(invitation.role)

            # 10. Valider les deux opérations ensemble
            db.commit()
            db.refresh(membership)

            return membership

        except IntegrityError as error:
            db.rollback()
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if constraint == "ix_users_email" and registration is not None:
                raise PermissionError("Cette invitation requiert une authentification.") from error
            raise
        except Exception:
            db.rollback()
            raise

    
    # ---------------------------------------------------------
    # Révoquer une invitation (Owner uniquement)
    # ---------------------------------------------------------
    @staticmethod
    def revoke_invitation(
        db: Session,
        current_user_id: int,
        organization_id: int,
        invitation_id: int
    ) -> OrganizationInvitation:

        try:
            # 1. Verrouiller l'organisation
            organization = db.execute(
                select(Organization)
                .where(Organization.id == organization_id)
                .with_for_update()
            ).scalar_one_or_none()

            if not organization or not organization.is_active:
                raise ValueError(
                    "Organisation introuvable ou inactive."
                )

            # 2. Vérifier que le demandeur est actif
            current_user = db.get(User, current_user_id)

            if not current_user or not current_user.is_active:
                raise ValueError(
                    "Utilisateur demandeur invalide."
                )

            # 3. Vérifier que le demandeur est Owner
            membership = (
                OrganizationMemberRepository
                .get_by_user_and_organization(
                    db,
                    current_user_id,
                    organization_id
                )
            )

            if (
                not membership
                or not membership.is_active
                or membership.role != "owner"
            ):
                raise PermissionError(
                    "Seul l'Owner peut révoquer une invitation."
                )

            require_invitation_operation(db, organization_id, membership)

            # 4. Rechercher et verrouiller l'invitation
            invitation = db.execute(
                select(OrganizationInvitation)
                .where(
                    OrganizationInvitation.id == invitation_id,
                    OrganizationInvitation.organization_id == organization_id
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one_or_none()

            if not invitation:
                raise ValueError(
                    "Invitation introuvable dans cette organisation."
                )

            # 5. Vérifier le statut
            if invitation.status != "pending":
                raise ValueError(
                    "Seule une invitation en attente peut être révoquée."
                )

            # 6. Modifier le statut
            OrganizationInvitationRepository.update(
                db,
                invitation,
                status="revoked"
            )

            # 7. Valider la transaction
            notify_roles(db, f"invitation:{invitation.id}:revoked", "invitation_revoked", organization_id,
                         ("owner",), data={"invitation_id": invitation.id})
            record_audit(db, "invitation_revoked", invitation.id, actor_id=current_user_id,
                         organization_id=organization_id)
            db.commit()
            db.refresh(invitation)

            return invitation

        except Exception:
            db.rollback()
            raise

    
    # ---------------------------------------------------------
    # Consulter les invitations (Owner et Admin)
    # ---------------------------------------------------------
    @staticmethod
    def get_invitations(
        db: Session,
        current_user_id: int,
        organization_id: int
    ) -> list[OrganizationInvitation]:

        # 1. Vérifier l'organisation
        organization = db.get(Organization, organization_id)

        if not organization or not organization.is_active:
            raise ValueError(
                "Organisation introuvable ou inactive."
            )

        # 2. Vérifier l'utilisateur connecté
        current_user = db.get(User, current_user_id)

        if not current_user or not current_user.is_active:
            raise ValueError(
                "Utilisateur demandeur invalide."
            )

        # 3. Vérifier l'adhésion du demandeur
        membership = (
            OrganizationMemberRepository
            .get_by_user_and_organization(
                db,
                current_user_id,
                organization_id
            )
        )

        if (
            not membership
            or not membership.is_active
            or membership.role not in ("owner", "admin")
        ):
            raise PermissionError(
                "Seuls l'Owner et les Admins peuvent consulter les invitations."
            )

        require_invitation_operation(db, organization_id, membership, read_only=True)

        # 4. Récupérer les invitations de l'organisation
        return OrganizationInvitationRepository.get_by_organization(
            db,
            organization_id
        )


    # ---------------------------------------------------------
    # Renvoyer une invitation (Owner uniquement)
    # ---------------------------------------------------------
    @staticmethod
    def resend_invitation(
        db: Session,
        current_user_id: int,
        organization_id: int,
        invitation_id: int,
    ) -> tuple[OrganizationInvitation, str]:

        try:
            # 1. Verrouiller l'organisation
            organization = db.execute(
                select(Organization)
                .where(Organization.id == organization_id)
                .with_for_update()
            ).scalar_one_or_none()

            if not organization or not organization.is_active:
                raise ValueError(
                    "Organisation introuvable ou inactive."
                )

            # 2. Vérifier l'utilisateur demandeur
            current_user = db.get(User, current_user_id)

            if not current_user or not current_user.is_active:
                raise ValueError(
                    "Utilisateur demandeur invalide."
                )

            # 3. Vérifier les permissions Owner
            membership = (
                OrganizationMemberRepository
                .get_by_user_and_organization(
                    db,
                    current_user_id,
                    organization_id,
                )
            )

            if (
                not membership
                or not membership.is_active
                or membership.role != "owner"
            ):
                raise PermissionError(
                    "Seul l'Owner peut renvoyer une invitation."
                )

            require_invitation_operation(db, organization_id, membership)

            # 4. Verrouiller l'invitation
            invitation = db.execute(
                select(OrganizationInvitation)
                .where(
                    OrganizationInvitation.id == invitation_id,
                    OrganizationInvitation.organization_id
                    == organization_id,
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one_or_none()

            if not invitation:
                raise ValueError(
                    "Invitation introuvable dans cette organisation."
                )

            # 5. Vérifier son statut
            if invitation.status not in ("pending", "expired"):
                raise ValueError(
                    "Cette invitation ne peut pas être renvoyée."
                )

            
            # 6. Vérifier les invitations en double
            existing_pending = (
                OrganizationInvitationRepository
                .get_pending_by_email_and_organization(
                    db,
                    invitation.email,
                    organization_id,
                )
            )

            if (
                existing_pending is not None
                and existing_pending.id != invitation.id
            ):
                raise ValueError(
                    "Une autre invitation est déjà en attente "
                    "pour cette adresse email."
                )

            # 7. Vérifier le délai entre deux renvois
            now = datetime.now(timezone.utc)

            if invitation.last_sent_at is not None:
                last_sent_at = invitation.last_sent_at

                if last_sent_at.tzinfo is None:
                    raise ValueError(
                        "Date du dernier renvoi sans fuseau horaire."
                    )

                elapsed = (now - last_sent_at).total_seconds()

                if elapsed < OrganizationInvitationService.RESEND_COOLDOWN_SECONDS:
                    raise ValueError(
                        "Veuillez attendre 60 secondes "
                        "avant de renvoyer cette invitation."
                    )

            SubscriptionService(db, organization_id).check_member(
                invitation.role, invitation=True, invitation_id=invitation.id
            )

            # 8. Générer un nouveau token sécurisé
            nonce, token = new_invitation_secret()

            token_hash = hashlib.sha256(
                token.encode("utf-8")
            ).hexdigest()

            # 9. Invalider l'ancien token
            invitation.token_hash = token_hash
            invitation.status = "pending"

            invitation.expires_at = (
                now + timedelta(
                    days=OrganizationInvitationService
                    .INVITATION_EXPIRATION_DAYS
                )
            )

            # 10. Enregistrer la date du renvoi
            invitation.last_sent_at = now

            queue_mail(db, "invitation", invitation.id, invitation.email, nonce=nonce)
            notify_roles(db, f"invitation:{invitation.id}:resent:{now.isoformat()}", "invitation_resent",
                         organization_id, ("owner",), data={"invitation_id": invitation.id})

            # 11. Valider la transaction
            record_audit(db, "invitation_resent", invitation.id, actor_id=current_user_id,
                         organization_id=organization_id)
            db.commit()
            db.refresh(invitation)

            # 12. Retourner le nouveau token
            return invitation, token

        except Exception:
            db.rollback()
            raise
