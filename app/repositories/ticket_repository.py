
from datetime import datetime, timezone

from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.organization_member import OrganizationMember


# ==========================================
# CREATE : CREATION D'UN TICKET
# ==========================================

def create_ticket(db: Session, ticket_data: dict) -> Ticket:
    ticket = Ticket(**ticket_data)
    db.add(ticket)
    db.flush()
    return ticket


# ==========================================
# READ : RECHERCHER UN TICKET PAR ID
# ==========================================

def get_ticket_by_id(
    db: Session,
    ticket_id: int,
    organization_id: int,
    include_deleted: bool = False,
    *, lock: bool = False,
) -> Ticket | None:

    query = select(Ticket).where(
        Ticket.id == ticket_id,
        Ticket.organization_id == organization_id
    )

    if not include_deleted:
        query = query.where(Ticket.is_deleted.is_(False))

    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return db.scalar(query)


# ==========================================
# READ : RECUPERER TOUS LES TICKETS
# ==========================================

def get_all_tickets(
    db: Session,
    organization_id: int,
    status: str | None = None,
    urgency: str | None = None,
    category: str | None = None,
    language: str | None = None,
    channel: str | None = None,
    assigned_to: int | None = None,
    search: str | None = None,
    skip: int = 0,
    limit: int = 20,
    unassigned: bool = False,
) -> list[Ticket]:

    query = select(Ticket).where(
        Ticket.organization_id == organization_id,
        Ticket.is_deleted.is_(False)
    )

    if status is not None:
        query = query.where(Ticket.status == status)

    if urgency is not None:
        query = query.where(Ticket.urgency == urgency)

    if category is not None:
        query = query.where(Ticket.category == category)

    if language is not None:
        query = query.where(Ticket.language == language)

    if channel is not None:
        query = query.where(Ticket.channel == channel)

    if unassigned:
        query = query.where(Ticket.assigned_to.is_(None))
    if assigned_to is not None:
        query = query.where(Ticket.assigned_to == assigned_to)

    if search is not None and search.strip():
        search_term = f"%{search.strip()}%"

        query = query.where(
            or_(
                Ticket.subject.ilike(search_term),
                Ticket.description.ilike(search_term),
                Ticket.requester_name.ilike(search_term),
                Ticket.requester_email.ilike(search_term)
            )
        )

    query = (
        query
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(query).all())


# ==========================================
# UPDATE : MODIFIER LES INFORMATIONS
# ==========================================

def update_ticket(
    db: Session,
    ticket: Ticket,
    update_data: dict
) -> Ticket:

    allowed_fields = {
        "requester_name",
        "requester_email",
        "subject",
        "description",
        "category",
        "intent",
        "urgency",
        "language"
    }

    # Vérifier tous les champs avant toute modification
    invalid_fields = set(update_data.keys()) - allowed_fields

    if invalid_fields:
        raise ValueError(
            f"Champs non autorisés : {', '.join(invalid_fields)}"
        )

    for key, value in update_data.items():
        setattr(ticket, key, value)

    db.flush()
    return ticket


# ==========================================
# UPDATE : MODIFIER LE STATUT
# ==========================================

def update_ticket_status(
    db: Session,
    ticket: Ticket,
    status: str
) -> Ticket:

    ticket.status = status

    if status == "resolved":
        ticket.resolved_at = datetime.now(timezone.utc)
    else:
        ticket.resolved_at = None

    db.flush()
    return ticket


# ==========================================
# ASSIGN : AFFECTER OU DESAFFECTER UN AGENT
# ==========================================

def assign_ticket(
    db: Session,
    ticket: Ticket,
    assigned_to: int | None
) -> Ticket:

    ticket.assigned_to = assigned_to
    db.flush()
    return ticket


# ==========================================
# UPDATE : ENREGISTRER LA REPONSE FINALE
# ==========================================

def update_final_response(
    db: Session,
    ticket: Ticket,
    final_response: str
) -> Ticket:

    ticket.final_response = final_response
    db.flush()
    return ticket


# ==========================================
# DELETE : SUPPRESSION LOGIQUE
# ==========================================

def delete_ticket(db: Session, ticket: Ticket) -> Ticket:

    ticket.is_deleted = True
    ticket.deleted_at = datetime.now(timezone.utc)

    db.flush()
    return ticket


# ==========================================
# READ : RECUPERER LES TICKETS SUPPRIMES
# ==========================================

def get_deleted_tickets(
    db: Session,
    organization_id: int,
    skip: int = 0,
    limit: int = 20
) -> list[Ticket]:

    query = (
        select(Ticket)
        .where(
            Ticket.organization_id == organization_id,
            Ticket.is_deleted.is_(True)
        )
        .order_by(Ticket.deleted_at.desc(), Ticket.id.desc())
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(query).all())


# ==========================================
# RESTORE : RESTAURER UN TICKET
# ==========================================

def restore_ticket(db: Session, ticket: Ticket) -> Ticket:

    ticket.is_deleted = False
    ticket.deleted_at = None

    db.flush()
    return ticket


# ==========================================
# VERIFIER L'APPARTENANCE D'UN AGENT
# A UNE ORGANISATION
# ==========================================

def is_user_member_of_organization(
    db: Session,
    user_id: int,
    organization_id: int
) -> bool:

    query = select(OrganizationMember.id).where(
        OrganizationMember.user_id == user_id,
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.quota_suspended.is_(False),
        OrganizationMember.is_active.is_(True)
    )

    return db.scalar(query) is not None


def get_active_membership(
    db: Session,
    user_id: int,
    organization_id: int
) -> OrganizationMember | None:

    query = select(OrganizationMember).where(
        OrganizationMember.user_id == user_id,
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.quota_suspended.is_(False),
        OrganizationMember.is_active.is_(True)
    )

    return db.scalar(query)
