
import re
import unicodedata
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.organization_request import OrganizationRequest
from app.repositories import organization_repository
from app.repositories import organization_request_repository

from app.models.user import User

# Transformer le nom d'une organisation en slug utilisable dans une URL.
def make_slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower()).strip("-")
    return value or "organization"


class OrganizationRequestService:

    def __init__(self, db: Session):
        self.db = db

    def _require_platform_admin(self, actor_id: int) -> User:
        actor = self.db.get(User, actor_id)

        if (
            actor is None
            or not actor.is_active
            or not actor.is_platform_admin
        ):
            raise PermissionError("Platform Admin access required.")

        return actor

    # Créer une demande d'organisation.
    def create_request(self, data: dict, requested_by: int):

        # Nettoyer les espaces et normaliser les informations.
        data = {
            key: value.strip() if isinstance(value, str) else value
            for key, value in data.items()
        }

        data["email"] = data["email"].lower()

        # Vérifier que le demandeur existe et que son compte est actif.
        user = self.db.get(User, requested_by)

        if user is None:
            raise ValueError("Utilisateur introuvable.")

        if not user.is_active:
            raise ValueError("Le compte de cet utilisateur est inactif.")

        # Refuser les champs textuels vides.
        for field in ("name", "email", "organization_type", "description"):
            if not data[field]:
                raise ValueError(f"Le champ {field} ne peut pas être vide.")

        # Vérifier les demandes identiques en attente.
        duplicate = organization_request_repository.get_pending_duplicate(
            self.db,
            requested_by,
            data["name"],
            data["email"],
        )

        if duplicate:
            raise ValueError(
                "Vous avez déjà une demande identique en attente."
            )

        request = OrganizationRequest(
            **data,
            requested_by=requested_by,
            status="pending",
        )

        try:
            organization_request_repository.create(self.db, request)
            self.db.commit()
            self.db.refresh(request)
            return request

        except Exception:
            self.db.rollback()
            raise

    # Consulter les demandes d'un utilisateur.
    def list_user_requests(self, user_id: int):
        return organization_request_repository.list_by_user(
            self.db, user_id
        )

    # Récupérer les demandes en attente.
    def list_pending_requests(self):
        return organization_request_repository.list_pending(self.db)

    # Approuver une demande et créer l'organisation correspondante.
    def approve_request(self, request_id: int, platform_admin_id: int):

        self._require_platform_admin(platform_admin_id)

        request = organization_request_repository.get_by_id(
            self.db, request_id
        )

        if request is None:
            raise ValueError("Demande introuvable.")

        if request.status != "pending":
            raise ValueError("Cette demande a déjà été traitée.")

        # Générer un slug unique.
        base_slug = make_slug(request.name)
        slug = base_slug
        suffix = 2

        while organization_repository.get_by_slug(self.db, slug):
            slug = f"{base_slug}-{suffix}"
            suffix += 1

        organization = Organization(
            name=request.name,
            email=request.email,
            organization_type=request.organization_type,
            description=request.description,
            slug=slug,
            is_active=True,
        )

        try:
            # Créer l'organisation.
            organization_repository.create(self.db, organization)

            # Keep the shared lock order explicit: organization, then user,
            # then the new membership.
            self.db.execute(
                select(Organization)
                .where(Organization.id == organization.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one()

            # Lock and refresh its owner before adding membership.
            owner = self.db.execute(
                select(User)
                .where(User.id == request.requested_by)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one_or_none()

            if owner is None or not owner.is_active:
                raise ValueError(
                    "Le compte du demandeur est introuvable ou inactif."
                )

            # Ajouter le demandeur comme propriétaire.
            membership = OrganizationMember(
                user_id=request.requested_by,
                organization_id=organization.id,
                role="owner",
                is_active=True,
            )
            self.db.add(membership)

            # Enregistrer l'approbation.
            request.status = "approved"
            request.reviewed_by = platform_admin_id
            request.reviewed_at = datetime.now(timezone.utc)
            request.organization_id = organization.id

            # Tout valider dans une seule transaction.
            self.db.commit()

            self.db.refresh(request)
            self.db.refresh(organization)

            return request

        except Exception:
            self.db.rollback()
            raise

    # Rejeter une demande.
    def reject_request(
        self, request_id: int, platform_admin_id: int, reason: str
    ):

        self._require_platform_admin(platform_admin_id)

        request = organization_request_repository.get_by_id(
            self.db, request_id
        )

        if request is None:
            raise ValueError("Demande introuvable.")

        if request.status != "pending":
            raise ValueError("Cette demande a déjà été traitée.")

        # Nettoyer et vérifier la raison du rejet.
        reason = reason.strip()

        if not reason:
            raise ValueError("La raison du rejet est obligatoire.")

        try:
            request.status = "rejected"
            request.reviewed_by = platform_admin_id
            request.reviewed_at = datetime.now(timezone.utc)
            request.rejection_reason = reason

            self.db.commit()
            self.db.refresh(request)

            return request

        except Exception:
            self.db.rollback()
            raise

    # Récupérer toutes les demandes
    def get_all_requests(self):
        return organization_request_repository.get_all(self.db)
