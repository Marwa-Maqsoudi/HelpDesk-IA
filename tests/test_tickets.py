
import pytest

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Organization, Ticket
from app.schemas.ticket import TicketCreate, TicketAssign
from app.services.ticket_service import TicketService

from app.models.user import User
from app.models.organization_member import OrganizationMember

from app.schemas.ticket import (
    TicketCreate,
    TicketAssign,
    TicketUpdate,
    TicketStatusUpdate,
)

@pytest.fixture
def db():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    session = TestingSessionLocal()

    yield session

    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def organizations(db):
    active_organization = Organization(
        name="Entreprise Active",
        email="active@example.com",
        slug="entreprise-active",
        organization_type="Entreprise",
        description="Organisation active de test",
        is_active=True,
    )

    inactive_organization = Organization(
        name="Entreprise Inactive",
        email="inactive@example.com",
        slug="entreprise-inactive",
        organization_type="Entreprise",
        description="Organisation inactive de test",
        is_active=False,
    )

    db.add_all([
        active_organization,
        inactive_organization,
    ])
    db.commit()

    db.refresh(active_organization)
    db.refresh(inactive_organization)

    return active_organization, inactive_organization


@pytest.fixture
def ticket_data():
    return TicketCreate(
        requester_name="Client Test",
        requester_email="client@example.com",
        subject="Problème de connexion",
        description="Je n'arrive pas à me connecter.",
        channel="form",
    )


def test_refuser_ticket_organisation_introuvable(db, ticket_data):
    service = TicketService(db)

    with pytest.raises(ValueError, match="Organisation introuvable"):
        service.create_ticket(
            organization_id=999,
            data=ticket_data,
        )

    ticket_count = db.scalar(
        select(func.count()).select_from(Ticket)
    )

    assert ticket_count == 0


def test_refuser_ticket_organisation_inactive(
    db,
    organizations,
    ticket_data,
):
    service = TicketService(db)
    inactive_organization = organizations[1]

    with pytest.raises(ValueError, match="organisation est inactive"):
        service.create_ticket(
            organization_id=inactive_organization.id,
            data=ticket_data,
        )

    ticket_count = db.scalar(
        select(func.count()).select_from(Ticket)
    )

    assert ticket_count == 0


def test_creer_ticket_organisation_active(
    db,
    organizations,
    ticket_data,
):
    service = TicketService(db)
    active_organization = organizations[0]

    ticket = service.create_ticket(
        organization_id=active_organization.id,
        data=ticket_data,
    )

    assert ticket.id is not None
    assert ticket.organization_id == active_organization.id
    assert ticket.requester_name == "Client Test"
    assert ticket.requester_email == "client@example.com"
    assert ticket.status == "open"
    assert ticket.channel == "form"
    assert ticket.is_deleted is False

    ticket_count = db.scalar(
        select(func.count()).select_from(Ticket)
    )

    assert ticket_count == 1


@pytest.fixture
def ticket_a_affecter(db, organizations, ticket_data):
    organization = organizations[0]
    service = TicketService(db)

    ticket = service.create_ticket(
        organization_id=organization.id,
        data=ticket_data,
    )

    return service, ticket, organization


def creer_utilisateur(db, email, is_active=True):
    user = User(
        full_name="Agent Test",
        email=email,
        password_hash="hash_test",
        is_active=is_active,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


def creer_membership(db, user, organization, is_active=True):
    membership = OrganizationMember(
        user_id=user.id,
        organization_id=organization.id,
        role="member",
        is_active=is_active,
    )

    db.add(membership)
    db.commit()
    db.refresh(membership)

    return membership

def test_affecter_ticket_utilisateur_actif_et_membre_actif(
    db,
    ticket_a_affecter,
):
    service, ticket, organization = ticket_a_affecter

    user = creer_utilisateur(
        db,
        "agent@example.com",
        is_active=True,
    )

    creer_membership(
        db,
        user,
        organization,
        is_active=True,
    )

    updated_ticket = service.assign_ticket(
        ticket.id,
        organization.id,
        TicketAssign(assigned_to=user.id),
    )

    assert updated_ticket.assigned_to == user.id


def test_refuser_affectation_utilisateur_inactif(
    db,
    ticket_a_affecter,
):
    service, ticket, organization = ticket_a_affecter

    user = creer_utilisateur(
        db,
        "agent_inactif@example.com",
        is_active=False,
    )

    creer_membership(
        db,
        user,
        organization,
        is_active=True,
    )

    with pytest.raises(ValueError, match="compte de cet utilisateur est inactif"):
        service.assign_ticket(
            ticket.id,
            organization.id,
            TicketAssign(assigned_to=user.id),
        )

    assert ticket.assigned_to is None


def test_refuser_affectation_utilisateur_introuvable(
    db,
    ticket_a_affecter,
):
    service, ticket, organization = ticket_a_affecter

    with pytest.raises(ValueError, match="Utilisateur introuvable"):
        service.assign_ticket(
            ticket.id,
            organization.id,
            TicketAssign(assigned_to=999),
        )

    assert ticket.assigned_to is None


def test_refuser_affectation_membership_inactif(
    db,
    ticket_a_affecter,
):
    service, ticket, organization = ticket_a_affecter

    user = creer_utilisateur(
        db,
        "agent_membership_inactif@example.com",
        is_active=True,
    )

    creer_membership(
        db,
        user,
        organization,
        is_active=False,
    )

    with pytest.raises(ValueError, match="membership est inactif"):
        service.assign_ticket(
            ticket.id,
            organization.id,
            TicketAssign(assigned_to=user.id),
        )

    assert ticket.assigned_to is None


def test_isolation_entre_organisations(db, ticket_a_affecter, organizations):
    service, ticket, organization = ticket_a_affecter
    autre_organisation = organizations[1]

    # Une autre organisation ne peut pas lire ce ticket.
    with pytest.raises(ValueError):
        service.get_ticket(ticket.id, autre_organisation.id)

    # Elle ne doit pas non plus le voir dans sa liste.
    tickets = service.get_tickets(autre_organisation.id)
    assert tickets == []

    # Elle ne peut pas supprimer le ticket.
    with pytest.raises(ValueError):
        service.delete_ticket(ticket.id, autre_organisation.id)

    assert ticket.is_deleted is False


def test_modifier_ticket(db, ticket_a_affecter):
    service, ticket, organization = ticket_a_affecter

    updated = service.update_ticket(
        ticket.id,
        organization.id,
        TicketUpdate(subject="Nouveau sujet"),
    )

    assert updated.subject == "Nouveau sujet"
    assert updated.organization_id == organization.id


def test_changer_statut_ticket(db, ticket_a_affecter):
    service, ticket, organization = ticket_a_affecter

    resolved = service.update_ticket_status(
        ticket.id,
        organization.id,
        TicketStatusUpdate(status="resolved"),
    )

    assert resolved.status == "resolved"
    assert resolved.resolved_at is not None

    pending = service.update_ticket_status(
        ticket.id,
        organization.id,
        TicketStatusUpdate(status="pending"),
    )

    assert pending.status == "pending"
    assert pending.resolved_at is None
