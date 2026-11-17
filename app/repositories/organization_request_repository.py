
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization_request import OrganizationRequest


# Normaliser un texte : minuscules et espaces multiples supprimés.
def normalize_text(value: str) -> str:
    return " ".join(value.lower().split())


# Ajouter une nouvelle demande.
def create(db: Session, request: OrganizationRequest):
    db.add(request)
    db.flush()
    return request


# Récupérer une demande avec son identifiant.
def get_by_id(db: Session, request_id: int):
    return db.scalar(
        select(OrganizationRequest).where(
            OrganizationRequest.id == request_id
        )
    )


# Vérifier si le même utilisateur possède déjà une demande identique en attente.
def get_pending_duplicate(
    db: Session, requested_by: int, name: str, email: str
):
    normalized_name = normalize_text(name)
    normalized_email = normalize_text(email)

    statement = select(OrganizationRequest).where(
        OrganizationRequest.requested_by == requested_by,
        OrganizationRequest.status == "pending",
    )

    pending_requests = db.scalars(statement).all()

    for request in pending_requests:
        if (
            normalize_text(request.name) == normalized_name
            and normalize_text(request.email) == normalized_email
        ):
            return request

    return None


# Récupérer toutes les demandes d'un utilisateur.
def list_by_user(db: Session, user_id: int):
    statement = (
        select(OrganizationRequest)
        .where(OrganizationRequest.requested_by == user_id)
        .order_by(OrganizationRequest.created_at.desc())
    )
    return list(db.scalars(statement).all())


# Récupérer toutes les demandes en attente.
def list_pending(db: Session):
    statement = (
        select(OrganizationRequest)
        .where(OrganizationRequest.status == "pending")
        .order_by(OrganizationRequest.created_at)
    )
    return list(db.scalars(statement).all())


# Récupérer toutes les demandes d'organisation.
def get_all(db: Session):
    statement = (
        select(OrganizationRequest)
        .order_by(OrganizationRequest.created_at.desc())
    )
    return list(db.scalars(statement).all())
