
import pytest

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Organization, Ticket
from app.schemas.ticket import TicketCreate
from app.services.ticket_service import TicketService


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
