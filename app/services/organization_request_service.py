from app.services.audit_service import record_audit
from app.services.subscription_service import SubscriptionService
import re
import unicodedata
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.schemas.organization_request import VisitorOrganizationRequestCreate
from app.services.mail_dispatch_service import queue_mail
from app.services.notification_service import notify_personal, notify_platform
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

    def _requested_slug(self, slug: str | None) -> str | None:
        if slug is None:
            return None
        normalized = make_slug(slug)
        if organization_repository.get_by_slug(self.db, normalized):
            raise ValueError("Ce slug est indisponible.")
        return normalized

    def submit_visitor(self, data: VisitorOrganizationRequestCreate) -> OrganizationRequest | None:
        email = str(data.personal_email).strip().lower()
        fields = data.model_dump(exclude={"personal_email", "full_name", "password"})
        fields["email"] = str(data.email).strip().lower()
        fields["slug"] = self._requested_slug(data.slug)

        hashed_password = hash_password(data.password.get_secret_value())

        # Return the same acknowledgement for existing accounts and duplicates.
        existing = self.db.scalar(select(User.id).where(func.lower(User.email) == email))
        pending = self.db.scalar(select(OrganizationRequest.id).where(
            OrganizationRequest.applicant_email == email,
            OrganizationRequest.status == "pending",
        ))
        if existing is not None or pending is not None:
            return None

        request = OrganizationRequest(
            **fields,
            applicant_email=email,
            applicant_name=data.full_name,
            applicant_password_hash=hashed_password,
            status="pending",
        )
        try:
            organization_request_repository.create(self.db, request)
            queue_mail(self.db, "request_received", request.id, email)
            notify_platform(self.db, f"organization-request:{request.id}:received", "organization_request_received",
                            data={"request_id": request.id})
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if constraint != "uq_organization_requests_pending_applicant":
                raise
        except Exception:
            self.db.rollback()
            raise
        else:
            return request
        return None

    def _get_pending_for_update(self, request_id: int) -> OrganizationRequest:
        request = self.db.scalar(
            select(OrganizationRequest)
            .where(OrganizationRequest.id == request_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if request is None:
            raise ValueError("Demande introuvable.")
        if request.status != "pending":
            raise ValueError("Cette demande a déjà été traitée.")
        return request

    # Créer une demande d'organisation.
    def create_request(self, data: dict, requested_by: int):

        # Nettoyer les espaces et normaliser les informations.
        data = {
            key: value.strip() if isinstance(value, str) else value
            for key, value in data.items()
        }

        data["email"] = data["email"].lower()
        data["slug"] = self._requested_slug(data.get("slug"))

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
            queue_mail(self.db, "request_received", request.id, user.email)
            notify_platform(self.db, f"organization-request:{request.id}:received", "organization_request_received",
                            data={"request_id": request.id})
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

        try:
            request = self._get_pending_for_update(request_id)
            slug = self._requested_slug(request.slug)
            if slug is None:
                base_slug = make_slug(request.name)[:90].rstrip("-")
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
            organization_repository.create(self.db, organization)

            if request.requested_by is None:
                owner = self._create_visitor_owner(request)
            else:
                owner = self.db.scalar(
                    select(User)
                    .where(User.id == request.requested_by)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                )
                if owner is None or not owner.is_active:
                    raise ValueError("Le compte du demandeur est introuvable ou inactif.")

            self.db.add(OrganizationMember(
                user_id=owner.id,
                organization_id=organization.id,
                role="owner",
                is_active=True,
            ))
            email = owner.email
            request.requested_by = owner.id
            request.status = "approved"
            request.reviewed_by = platform_admin_id
            request.reviewed_at = datetime.now(timezone.utc)
            SubscriptionService(self.db, organization.id).initialize(datetime.now(timezone.utc))
            request.organization_id = organization.id
            request.applicant_password_hash = None
            queue_mail(self.db, "request_approved", request.id, email)
            notify_platform(self.db, f"organization-request:{request.id}:approved", "organization_request_approved",
                            data={"request_id": request.id})
            notify_personal(self.db, request.requested_by, f"personal-request:{request.id}:approved",
                            "organization_request_approved", data={"request_id": request.id})
            record_audit(self.db, "organization_request_approved", request.id, actor_id=platform_admin_id,
                         organization_id=request.organization_id)
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if constraint in {"ix_users_email", "ix_organizations_slug"}:
                raise ValueError("Le compte ou le slug est devenu indisponible.") from error
            raise
        except Exception:
            self.db.rollback()
            raise

        self.db.refresh(request)
        return request

    def _create_visitor_owner(self, request: OrganizationRequest) -> User:
        if not all((request.applicant_name, request.applicant_email, request.applicant_password_hash)):
            raise ValueError("Identifiants du demandeur incomplets.")
        if self.db.scalar(select(User.id).where(func.lower(User.email) == request.applicant_email)):
            raise ValueError("Cette adresse est devenue indisponible.")
        owner = User(
            full_name=request.applicant_name,
            email=request.applicant_email,
            password_hash=request.applicant_password_hash,
            is_platform_admin=False,
        )
        self.db.add(owner)
        self.db.flush()
        return owner

    def reject_request(self, request_id: int, platform_admin_id: int, reason: str):
        self._require_platform_admin(platform_admin_id)
        reason = reason.strip()
        if not reason:
            raise ValueError("La raison du rejet est obligatoire.")
        try:
            request = self._get_pending_for_update(request_id)
            requester = self.db.get(User, request.requested_by) if request.requested_by else None
            email = requester.email if requester else request.applicant_email
            request.status = "rejected"
            request.reviewed_by = platform_admin_id
            request.reviewed_at = datetime.now(timezone.utc)
            request.rejection_reason = reason
            request.applicant_password_hash = None
            queue_mail(self.db, "request_rejected", request.id, email)
            notify_platform(self.db, f"organization-request:{request.id}:rejected", "organization_request_rejected",
                            data={"request_id": request.id})
            notify_personal(self.db, request.requested_by, f"personal-request:{request.id}:rejected",
                            "organization_request_rejected", data={"request_id": request.id})
            record_audit(self.db, "organization_request_rejected", request.id, actor_id=platform_admin_id,
                         organization_id=request.organization_id)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        self.db.refresh(request)
        return request

    # Récupérer toutes les demandes
    def get_all_requests(self):
        return organization_request_repository.get_all(self.db)
