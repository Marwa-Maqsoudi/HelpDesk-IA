from app.services.ticket_workflow_service import (
    ACTIVE, assign, authorized_ticket, event, invalidate_ai_proposals, queue_processing,
    require_ticket_version, transition,
)
from app.models.ticket_workflow import TicketEvent, TicketProcessing
from app.repositories.organization_member_repository import get_active_members
from app.services.subscription_service import now_utc
from sqlalchemy import select
from app.controllers.public_portal_controller import ACK
from app.core.portal_security import enforce_limit
from app.schemas.public_portal import Acknowledgement, DepositRequest
from app.services.public_portal_service import submit
from app.services.subscription_service import SubscriptionService, problem

from fastapi import APIRouter, Request, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.controllers.user_controller import get_current_user
from app.models.ticket import Ticket
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.user import User
from app.repositories.ticket_repository import get_ticket_by_id
from app.services.ticket_answer_service import TicketAnswerService
from app.services.ticket_service import TicketService
from app.services.knowledge_service import KnowledgeService
from app.schemas.knowledge import KnowledgeSearchPassage
from app.services.ticket_classification_service import (
    enqueue_classification, prepare_classification,
)

from app.schemas.ticket import (
    TicketCreate,
    TicketUpdate,
    TicketStatusUpdate,
    TicketAssign,
    TicketFinalResponseUpdate,
    TicketResponse,
)


router = APIRouter(
    prefix="/tickets",
    tags=["Tickets"]
)


# ==========================================
# DEPENDANCE : CONNEXION A LA BASE DE DONNEES
# ==========================================

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# ==========================================
# DEPENDANCE : SERVICE TICKET
# ==========================================

def get_ticket_service(
    db: Session = Depends(get_db)
) -> TicketService:

    return TicketService(db)


def require_active_membership(
    db: Session,
    current_user: User,
    organization_id: int,
    allowed_roles: set[str] | None = None,
    *,
    read_only: bool = False,
) -> OrganizationMember:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organisation introuvable.",
        )
    if not organization.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cette organisation est inactive.",
        )

    membership = db.query(OrganizationMember).filter(
        OrganizationMember.user_id == current_user.id,
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.is_active.is_(True),
    ).first()
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Une adhésion active à cette organisation est requise.",
        )
    subscription = SubscriptionService(db, organization_id)
    if read_only:
        subscription.require_projected_operational(membership)
    else:
        subscription.require_operational(membership)
    if allowed_roles is not None and membership.role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Votre rôle ne permet pas cette opération.",
        )
    return membership


# ==========================================
# CREATE : CREER UN TICKET
# ==========================================

@router.post("/", response_model=Acknowledgement, status_code=202)
def create_ticket(
    data: TicketCreate, request: Request, organization_id: int = Query(gt=0),
    db: Session = Depends(get_db), actor: User = Depends(get_current_user),
):
    enforce_limit(request, "deposit", 8)
    require_active_membership(db, actor, organization_id)
    org = db.get(Organization, organization_id)
    submit(db, org.slug, DepositRequest(email=data.requester_email, subject=data.subject,
                                      description=data.description, name=data.requester_name))
    return ACK


# ==========================================
# READ : RECUPERER LES TICKETS SUPPRIMES
# ==========================================

@router.get(
    "/deleted",
    response_model=list[TicketResponse]
)
def get_deleted_tickets(
    organization_id: int = Query(gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    require_active_membership(db, current_user, organization_id, {"owner", "admin"})

    return service.get_deleted_tickets(
        organization_id,
        skip,
        limit
    )


# ==========================================
# READ : RECUPERER TOUS LES TICKETS
# ==========================================

@router.get(
    "/",
    response_model=list[TicketResponse]
)
def get_tickets(
    organization_id: int = Query(gt=0),
    status_filter: str | None = Query(
        default=None,
        alias="status"
    ),
    urgency: str | None = None,
    category: str | None = None,
    language: str | None = None,
    channel: str | None = None,
    assigned_to: int | None = Query(
        default=None,
        gt=0
    ),
    search: str | None = None,
    unassigned: bool = False,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    membership = require_active_membership(db, current_user, organization_id, {"owner", "admin"} if unassigned else None)
    if membership.role == "member":
        assigned_to = current_user.id

    return service.get_tickets(
        organization_id=organization_id,
        status=status_filter,
        urgency=urgency,
        category=category,
        language=language,
        channel=channel,
        assigned_to=assigned_to,
        unassigned=unassigned,
        search=search,
        skip=skip,
        limit=limit
    )


@router.get("/filter-categories", response_model=list[str])
def get_ticket_filter_categories(
    organization_id: int = Query(gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_active_membership(db, current_user, organization_id, {"owner", "admin"}, read_only=True)
    return list(db.scalars(
        select(Ticket.category).where(
            Ticket.organization_id == organization_id, Ticket.is_deleted.is_(False),
            Ticket.category.is_not(None), Ticket.category != "",
        ).distinct().order_by(Ticket.category)
    ))


# ==========================================
# READ : RECUPERER UN TICKET PAR ID
# ==========================================

@router.get(
    "/{ticket_id}",
    response_model=TicketResponse
)
def get_ticket(
    ticket_id: int,
    organization_id: int = Query(gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    ticket, _ = authorized_ticket(db, organization_id, ticket_id, current_user.id, archived=True)
    return ticket


# ==========================================
# UPDATE : MODIFIER LES INFORMATIONS
# ==========================================

@router.put(
    "/{ticket_id}",
    response_model=TicketResponse
)
def update_ticket(
    ticket_id: int,
    data: TicketUpdate,
    organization_id: int = Query(gt=0),
    expected_version: int = Query(ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    ticket, role = authorized_ticket(db, organization_id, ticket_id, current_user.id, lock=True)
    require_ticket_version(ticket, expected_version)
    if role != "member" or ticket.status not in ACTIVE:
        raise problem("ticket_update_forbidden", "Modification réservée à l’Agent affecté.", 403)
    values = data.model_dump(exclude_unset=True)
    if not values:
        raise problem("invalid_ticket_edit", "Seuls les champs de classification sont modifiables.", 422)
    details = dict(ticket.classification_details or {})
    details["manual_fields"] = sorted(set(details.get("manual_fields", [])) | values.keys())
    for field, value in values.items():
        setattr(ticket, field, value)
    ticket.classification_details = details
    ticket.classification_run = None
    ticket.classification_status = "classified"
    ticket.classification_error = None
    ticket.classified_at = now_utc()
    invalidate_ai_proposals(db, ticket)
    ticket.business_version += 1
    event(db, ticket, "classification_corrected", actor=current_user.id, details={"fields": sorted(values)})
    db.flush()
    queue_processing(db, ticket, stage="retrieving", force=True)
    db.commit()
    return ticket


# ==========================================
# UPDATE : MODIFIER LE STATUT
# ==========================================

@router.patch(
    "/{ticket_id}/status",
    response_model=TicketResponse
)
def update_ticket_status(
    ticket_id: int,
    data: TicketStatusUpdate,
    organization_id: int = Query(gt=0),
    expected_version: int = Query(ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    ticket, role = authorized_ticket(db, organization_id, ticket_id, current_user.id, lock=True)
    require_ticket_version(ticket, expected_version)
    transition(db, ticket, role, current_user.id, data.status, data.reason)
    db.commit()
    return ticket


# ==========================================
# ASSIGN : AFFECTER UN AGENT
# ==========================================

@router.patch(
    "/{ticket_id}/assign",
    response_model=TicketResponse
)
def assign_ticket(
    ticket_id: int,
    data: TicketAssign,
    organization_id: int = Query(gt=0),
    expected_version: int = Query(ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    ticket, role = authorized_ticket(db, organization_id, ticket_id, current_user.id, lock=True)
    require_ticket_version(ticket, expected_version)
    if role not in {"admin", "owner"}:
        raise problem("assign_forbidden", "Attribution réservée aux superviseurs.", 403)
    if ticket.status not in ACTIVE:
        raise problem("assignment_conflict", "Le ticket n’est pas actif.")
    if data.assigned_to not in {m.user_id for m in get_active_members(db, organization_id)}:
        raise problem("invalid_assignee", "L’Agent sélectionné est indisponible.", 422)
    assign(db, ticket, data.assigned_to, current_user.id)
    db.commit()
    return ticket


# ==========================================
# UPDATE : REPONSE FINALE
# ==========================================

@router.patch(
    "/{ticket_id}/response",
    response_model=TicketResponse
)
def update_final_response(
    ticket_id: int,
    data: TicketFinalResponseUpdate,
    organization_id: int = Query(gt=0),
    expected_version: int = Query(ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _, ticket = TicketAnswerService(db, organization_id, ticket_id, current_user.id).manual(
        data.final_response, expected_version=expected_version
    )
    return ticket


# ==========================================
# DELETE : SUPPRESSION LOGIQUE
# ==========================================

@router.delete(
    "/{ticket_id}",
    response_model=TicketResponse
)
def delete_ticket(
    ticket_id: int,
    organization_id: int = Query(gt=0),
    reason: str = Query(min_length=1, max_length=1000),
    expected_version: int = Query(ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    ticket, role = authorized_ticket(db, organization_id, ticket_id, current_user.id, lock=True)
    require_ticket_version(ticket, expected_version)
    if role not in {"admin", "owner"}:
        raise problem("archive_forbidden", "Archivage réservé aux superviseurs.", 403)
    if ticket.status != "closed":
        raise problem("archive_conflict", "Seul un ticket clôturé peut être archivé.")
    if not reason.strip():
        raise problem("reason_required", "Un motif est obligatoire.", 422)
    ticket.is_deleted, ticket.deleted_at, ticket.archived_by = True, now_utc(), current_user.id
    ticket.business_version += 1
    event(db, ticket, "archived", actor=current_user.id, details={"reason": reason})
    db.commit()
    return ticket


# ==========================================
# RESTORE : RESTAURER UN TICKET
# ==========================================

@router.patch(
    "/{ticket_id}/restore",
    response_model=TicketResponse
)
def restore_ticket(
    ticket_id: int,
    organization_id: int = Query(gt=0),
    expected_version: int = Query(ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service)
):
    ticket, role = authorized_ticket(db, organization_id, ticket_id, current_user.id, archived=True, lock=True)
    require_ticket_version(ticket, expected_version)
    if role not in {"admin", "owner"}:
        raise problem("archive_forbidden", "Action réservée aux superviseurs.", 403)
    if not ticket.is_deleted or ticket.status != "closed":
        raise problem("archive_conflict", "Le ticket n’est pas une archive clôturée.")
    ticket.is_deleted, ticket.deleted_at, ticket.archived_by = False, None, None
    ticket.business_version += 1
    event(db, ticket, "unarchived", actor=current_user.id)
    db.commit()
    return ticket


@router.post("/{ticket_id}/classify", response_model=TicketResponse, status_code=202)
def classify_again(
    ticket_id: int, background: BackgroundTasks, organization_id: int = Query(gt=0),
    expected_version: int = Query(ge=1),
    db: Session = Depends(get_db), actor: User = Depends(get_current_user),
):
    ticket, _ = authorized_ticket(db, organization_id, ticket_id, actor.id, lock=True)
    require_ticket_version(ticket, expected_version)
    prepare_retry(db, ticket, "classifying", actor.id)
    return ticket


@router.get("/{ticket_id}/classification")
def get_classification(
    ticket_id: int, organization_id: int = Query(gt=0),
    db: Session = Depends(get_db), actor: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service),
):
    ticket = get_ticket(ticket_id, organization_id, db, actor, service)
    return {
        "status": ticket.classification_status, "details": ticket.classification_details,
        "error": ticket.classification_error, "classified_at": ticket.classified_at,
    }


@router.get("/{ticket_id}/retrieval", response_model=list[KnowledgeSearchPassage])
def retrieve_for_ticket(
    ticket_id: int, organization_id: int = Query(gt=0),
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db), actor: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service),
):
    ticket, _ = authorized_ticket(db, organization_id, ticket_id, actor.id)
    results = KnowledgeService(db, actor.id, organization_id).search(
        f"{ticket.subject}\n{ticket.description}"[:2400], limit, truncate=True
    )
    authorized_ticket(db, organization_id, ticket_id, actor.id, lock=True)
    return results


def prepare_retry(db, ticket, stage, actor_id):
    current = db.get(TicketProcessing, ticket.id)
    if current and current.state in {"queued", "classifying", "retrieving", "generating"}:
        raise problem("processing_conflict", "Un traitement est déjà en cours.")
    job = queue_processing(db, ticket, stage=stage, force=True)
    if job.stage == "classifying":
        invalidate_ai_proposals(db, ticket)
    ticket.business_version += 1
    event(db, ticket, "processing_retried", actor=actor_id, details={"stage": job.stage})
    db.commit()
    return job


def processing_view(job):
    if not job:
        return {"state": "skipped", "result": "not_scheduled"}
    return {"state": job.state, "stage": job.stage, "attempts": job.attempts,
            "result": job.result, "error_code": job.error_code, "due_at": job.due_at}


@router.get("/{ticket_id}/processing")
def processing(ticket_id: int, organization_id: int = Query(gt=0),
               db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    ticket, _ = authorized_ticket(db, organization_id, ticket_id, actor.id, archived=True)
    return processing_view(db.get(TicketProcessing, ticket.id))


@router.post("/{ticket_id}/processing/retry", status_code=202)
def retry(ticket_id: int, organization_id: int = Query(gt=0),
          expected_version: int = Query(ge=1),
          db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    ticket, _ = authorized_ticket(db, organization_id, ticket_id, actor.id, lock=True)
    require_ticket_version(ticket, expected_version)
    current = db.get(TicketProcessing, ticket.id)
    return processing_view(prepare_retry(db, ticket, current.stage if current else None, actor.id))


@router.get("/{ticket_id}/events")
def ticket_events(ticket_id: int, organization_id: int = Query(gt=0),
                  cursor: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
                  db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    authorized_ticket(db, organization_id, ticket_id, actor.id, archived=True)
    records = list(db.scalars(select(TicketEvent).where(
        TicketEvent.organization_id == organization_id, TicketEvent.ticket_id == ticket_id,
        TicketEvent.id > cursor,
    ).order_by(TicketEvent.id).limit(limit + 1)))
    return {"items": records[:limit], "next_cursor": records[limit-1].id if len(records) > limit else None}
