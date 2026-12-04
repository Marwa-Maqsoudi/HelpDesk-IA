from app.services.subscription_service import SubscriptionService, problem
from app.models.organization import Organization

from collections.abc import Callable
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.organization_member import OrganizationMember
from app.repositories import ticket_repository as repo

from app.schemas.ticket import (
    TicketCreate,
    TicketUpdate,
    TicketStatusUpdate,
    TicketAssign,
    TicketFinalResponseUpdate,
)

from app.models.user import User
from app.repositories.organization_member_repository import get_active_members

class TicketService:

    def __init__(self, db: Session):
        self.db = db

    # ==========================================
    # METHODES INTERNES
    # ==========================================

    def _save_ticket(
        self,
        operation: Callable[[], Ticket]
    ) -> Ticket:
        """
        Execute une operation sur un ticket,
        valide la transaction et retourne
        le ticket actualise.
        """

        try:
            ticket = operation()

            self.db.commit()
            self.db.refresh(ticket)

            return ticket

        except Exception:
            self.db.rollback()
            raise

    @staticmethod
    def _validate_pagination(
        skip: int,
        limit: int
    ) -> None:
        """
        Verifie les parametres de pagination.
        """

        if skip < 0:
            raise ValueError(
                "skip doit etre superieur ou egal a 0."
            )

        if not 1 <= limit <= 100:
            raise ValueError(
                "limit doit etre compris entre 1 et 100."
            )

    # ==========================================
    # CREATE : CREER UN TICKET
    # ==========================================

    def create_ticket(
        self,
        organization_id: int,
        data: TicketCreate
    ) -> Ticket:

        return self._save_ticket(lambda: self.admit_ticket(organization_id, data))

    def admit_ticket(self, organization_id: int, data: TicketCreate, *, verified_portal: bool = False) -> Ticket:
        """Insert and debit under the tenant lock; the caller owns the transaction."""
        # Verifier que l'organisation existe
        organization = self.db.execute(
            select(Organization)
            .where(Organization.id == organization_id)
            .with_for_update()
        ).scalar_one_or_none()

        if organization is None:
            raise ValueError(
                "Organisation introuvable."
            )

        # Verifier que l'organisation est active
        if not organization.is_active:
            raise ValueError(
                "Impossible de creer un ticket : "
                "cette organisation est inactive."
            )

        subscriptions = SubscriptionService(self.db, organization_id)
        subscription, _, _ = subscriptions.effective()
        active_members = get_active_members(self.db, organization_id)
        if not active_members and not verified_portal:
            if subscription.agent_selection_required:
                raise problem("compliance_required", "L’Owner doit sélectionner les agents opérationnels.")
            if self.db.scalar(select(OrganizationMember.id).join(User).where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.role == "member", OrganizationMember.is_active.is_(True),
                User.is_active.is_(False),
            ).limit(1)) is not None:
                raise ValueError(
                    "Impossible de créer le ticket : le compte global du Member est inactif."
                )
            raise ValueError(
                "Impossible de créer le ticket : aucun Member actif n'est affecté à cette organisation."
            )
        assigned_member = None
        if active_members:
            loads = dict(self.db.execute(
                select(Ticket.assigned_to, func.count(Ticket.id))
                .where(
                    Ticket.organization_id == organization_id, Ticket.is_deleted.is_(False),
                    Ticket.status.in_(("pending", "in_progress")),
                ).group_by(Ticket.assigned_to)
            ).all())
            selected = min(active_members, key=lambda member: (loads.get(member.user_id, 0), member.id))
            assigned_member = self.db.execute(
                select(User)
                .where(
                    User.id == selected.user_id,
                    User.is_active.is_(True),
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one_or_none()
            if assigned_member is None and not verified_portal:
                raise ValueError(
                    "Impossible de créer le ticket : le compte global du Member est inactif."
                )

        created_at = subscriptions.consume_ticket()
        ticket_data = data.model_dump()

        # Valeurs controlees par le backend
        ticket_data.update({
            "organization_id": organization_id,
            "created_at": created_at,
            "channel": data.channel,
            "status": "pending",
            "assigned_to": assigned_member.id if assigned_member else None,
            "portal_origin": "external" if verified_portal else None,
            "is_deleted": False,
            "deleted_at": None,
            "classification_status": "pending",
            "classification_run": uuid4().hex if assigned_member else None,
        })

        from app.services.ticket_workflow_service import event, queue_processing
        ticket = repo.create_ticket(self.db, ticket_data)
        event(self.db, ticket, "created", actor_type="client" if verified_portal else "system", public=True)
        if verified_portal:
            event(self.db, ticket, "confirmed", actor_type="client")
            if assigned_member:
                event(self.db, ticket, "assigned", details={"to": assigned_member.id}, audience="agent")
                queue_processing(self.db, ticket)
        return ticket

    # ==========================================
    # READ : RECUPERER UN TICKET
    # ==========================================

    def get_ticket(
        self,
        ticket_id: int,
        organization_id: int
    ) -> Ticket:

        ticket = repo.get_ticket_by_id(
            db=self.db,
            ticket_id=ticket_id,
            organization_id=organization_id
        )

        if ticket is None:
            raise ValueError("Ticket introuvable.")

        return ticket

    # ==========================================
    # READ : RECUPERER TOUS LES TICKETS
    # ==========================================

    def get_tickets(
        self,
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

        self._validate_pagination(skip, limit)

        return repo.get_all_tickets(
            db=self.db,
            organization_id=organization_id,
            status=status,
            urgency=urgency,
            category=category,
            language=language,
            channel=channel,
            assigned_to=assigned_to,
            search=search,
            unassigned=unassigned,
            skip=skip,
            limit=limit
        )

    # ==========================================
    # UPDATE : MODIFIER LES INFORMATIONS
    # ==========================================

    def update_ticket(
        self,
        ticket_id: int,
        organization_id: int,
        data: TicketUpdate
    ) -> Ticket:

        ticket = repo.get_ticket_by_id(self.db, ticket_id, organization_id, lock=True)
        if ticket is None:
            raise ValueError("Ticket introuvable.")

        # Recuperer uniquement les champs envoyes
        update_data = data.model_dump(
            exclude_unset=True
        )

        if not update_data:
            raise ValueError(
                "Aucune modification fournie."
            )

        # Ces champs ne peuvent pas etre NULL
        required_fields = {
            "requester_name",
            "requester_email",
            "subject",
            "description",
        }

        for field in required_fields:
            if field in update_data and update_data[field] is None:
                raise ValueError(
                    f"Le champ {field} ne peut pas etre vide."
                )

        manual_fields = {"category", "intent", "urgency", "language"} & update_data.keys()
        if manual_fields:
            details = dict(ticket.classification_details or {})
            manual_fields.update(details.get("manual_fields", []))
            details["manual_fields"] = sorted(manual_fields)
            ticket.classification_details = details

        return self._save_ticket(
            lambda: repo.update_ticket(
                self.db,
                ticket,
                update_data
            )
        )

    # ==========================================
    # UPDATE : MODIFIER LE STATUT
    # ==========================================

    def update_ticket_status(
        self,
        ticket_id: int,
        organization_id: int,
        data: TicketStatusUpdate
    ) -> Ticket:

        ticket = self.get_ticket(
            ticket_id,
            organization_id
        )

        return self._save_ticket(
            lambda: repo.update_ticket_status(
                self.db,
                ticket,
                data.status
            )
        )

    # ==========================================
    # ASSIGN : AFFECTER UN AGENT
    # ==========================================

    def assign_ticket(
        self,
        ticket_id: int,
        organization_id: int,
        data: TicketAssign
    ) -> Ticket:

        SubscriptionService(self.db, organization_id).effective()
        ticket = self.get_ticket(
            ticket_id,
            organization_id
        )

        # Verifier que l'utilisateur existe
        user = self.db.get(
            User,
            data.assigned_to
        )

        if user is None:
            raise ValueError(
                "Utilisateur introuvable."
            )

        # Verifier que le compte global est actif
        if not user.is_active:
            raise ValueError(
                "Impossible d'affecter ce ticket : "
                "le compte de cet utilisateur est inactif."
            )

        # Verifier que l'agent appartient
        # a la meme organisation et que son membership est actif
        is_member = repo.is_user_member_of_organization(
            self.db,
            data.assigned_to,
            organization_id
        )

        if not is_member:
            raise ValueError(
                "Cet utilisateur n'appartient pas "
                "a cette organisation ou son membership est inactif."
            )

        return self._save_ticket(
            lambda: repo.assign_ticket(
                self.db,
                ticket,
                data.assigned_to
            )
        )


    # ==========================================
    # UPDATE : ENREGISTRER LA REPONSE FINALE
    # ==========================================

    def update_final_response(
        self,
        ticket_id: int,
        organization_id: int,
        data: TicketFinalResponseUpdate
    ) -> Ticket:

        ticket = self.get_ticket(
            ticket_id,
            organization_id
        )

        return self._save_ticket(
            lambda: repo.update_final_response(
                self.db,
                ticket,
                data.final_response
            )
        )

    # ==========================================
    # DELETE : SUPPRESSION LOGIQUE
    # ==========================================

    def delete_ticket(
        self,
        ticket_id: int,
        organization_id: int
    ) -> Ticket:

        ticket = self.get_ticket(
            ticket_id,
            organization_id
        )

        return self._save_ticket(
            lambda: repo.delete_ticket(
                self.db,
                ticket
            )
        )

    # ==========================================
    # READ : RECUPERER LES TICKETS SUPPRIMES
    # ==========================================

    def get_deleted_tickets(
        self,
        organization_id: int,
        skip: int = 0,
        limit: int = 20
    ) -> list[Ticket]:

        self._validate_pagination(skip, limit)

        return repo.get_deleted_tickets(
            db=self.db,
            organization_id=organization_id,
            skip=skip,
            limit=limit
        )

    # ==========================================
    # RESTORE : RESTAURER UN TICKET
    # ==========================================

    def restore_ticket(
        self,
        ticket_id: int,
        organization_id: int
    ) -> Ticket:

        # Rechercher meme si le ticket est supprime
        ticket = repo.get_ticket_by_id(
            db=self.db,
            ticket_id=ticket_id,
            organization_id=organization_id,
            include_deleted=True
        )

        if ticket is None:
            raise ValueError("Ticket introuvable.")

        if not ticket.is_deleted:
            raise ValueError(
                "Ce ticket n'est pas supprime."
            )

        return self._save_ticket(
            lambda: repo.restore_ticket(
                self.db,
                ticket
            )
        )
