
import pytest

from sqlalchemy import create_engine, select, func, text, event
from sqlalchemy.dialects import postgresql, sqlite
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
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "DROP INDEX IF EXISTS uq_one_owner_per_organization"
        )
        connection.exec_driver_sql(
            "CREATE UNIQUE INDEX uq_one_owner_per_organization "
            "ON organization_members (organization_id) WHERE role = 'owner'"
        )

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


@pytest.mark.parametrize("channel", ["form", "api", "email"])
def test_creer_ticket_organisation_active(
    db,
    organizations,
    ticket_data,
    channel,
):
    service = TicketService(db)
    active_organization = organizations[0]
    member = creer_utilisateur(db, "ticket-member@example.com")
    creer_membership(db, member, active_organization)

    ticket = service.create_ticket(
        organization_id=active_organization.id,
        data=ticket_data.model_copy(update={"channel": channel}),
    )

    assert ticket.id is not None
    assert ticket.organization_id == active_organization.id
    assert ticket.requester_name == "Client Test"
    assert ticket.requester_email == "client@example.com"
    assert ticket.status == "open"
    assert ticket.channel == channel
    assert ticket.assigned_to == member.id
    assert ticket.is_deleted is False

    ticket_count = db.scalar(
        select(func.count()).select_from(Ticket)
    )

    assert ticket_count == 1


def test_refuser_ticket_sans_member_actif(db, organizations, ticket_data):
    service = TicketService(db)
    with pytest.raises(ValueError, match="aucun Member actif"):
        service.create_ticket(organizations[0].id, ticket_data)

    assert db.scalar(select(func.count()).select_from(Ticket)) == 0


def test_pro_assigne_agent_le_moins_charge(db, organizations, ticket_data):
    from app.models.subscription import Subscription
    from app.services.subscription_service import next_month, now_utc

    organization = organizations[0]
    now = now_utc()
    db.add(Subscription(organization_id=organization.id, plan_code="pro",
                        starts_at=now, ends_at=next_month(now), cancel_at_end=False))
    agents = []
    for email in ("member-one@example.com", "member-two@example.com"):
        member = creer_utilisateur(db, email)
        creer_membership(db, member, organization)
        agents.append(member.id)
    db.commit()

    service = TicketService(db)
    first = service.create_ticket(organization.id, ticket_data)
    second = service.create_ticket(organization.id, ticket_data)
    third = service.create_ticket(organization.id, ticket_data)
    assert [first.assigned_to, second.assigned_to, third.assigned_to] == [agents[0], agents[1], agents[0]]


def test_refuser_ticket_si_compte_global_du_member_inactif(
    db, organizations, ticket_data
):
    organization = organizations[0]
    member = creer_utilisateur(db, "inactive-global-member@example.com", is_active=False)
    membership = creer_membership(db, member, organization, is_active=True)

    with pytest.raises(ValueError, match="compte global du Member est inactif"):
        TicketService(db).create_ticket(organization.id, ticket_data)

    assert membership.is_active is True
    assert db.scalar(select(func.count()).select_from(Ticket)) == 0


def test_creation_verrouille_et_verifie_le_compte_actif_du_member(
    db, organizations, ticket_data
):
    organization = organizations[0]
    member = creer_utilisateur(db, "locked-member@example.com")
    creer_membership(db, member, organization)
    user_selects = []

    def capture_user_select(connection, clauseelement, multiparams, params, options):
        descriptions = getattr(clauseelement, "column_descriptions", ())
        if descriptions and descriptions[0].get("entity") is User:
            user_selects.append(clauseelement)

    event.listen(db.get_bind(), "before_execute", capture_user_select)
    try:
        ticket = TicketService(db).create_ticket(organization.id, ticket_data)
    finally:
        event.remove(db.get_bind(), "before_execute", capture_user_select)

    assert ticket.assigned_to == member.id
    assert len(user_selects) == 1
    locked_select = user_selects[0]
    postgres_sql = str(locked_select.compile(dialect=postgresql.dialect()))
    sqlite_sql = str(locked_select.compile(dialect=sqlite.dialect()))

    assert "FOR UPDATE" in postgres_sql
    assert "users.is_active IS true" in postgres_sql
    assert "FOR UPDATE" not in sqlite_sql


def test_creation_ignore_assigned_to_fourni_par_le_client(db, organizations, ticket_data):
    organization = organizations[0]
    member = creer_utilisateur(db, "assigned-member@example.com")
    creer_membership(db, member, organization)
    client_data = TicketCreate.model_validate({
        **ticket_data.model_dump(),
        "assigned_to": member.id + 1,
    })

    ticket = TicketService(db).create_ticket(organization.id, client_data)

    assert ticket.assigned_to == member.id


@pytest.fixture
def ticket_a_affecter(db, organizations, ticket_data):
    organization = organizations[0]
    service = TicketService(db)
    member = creer_utilisateur(db, "automatic-member@example.com")
    creer_membership(db, member, organization)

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
    user = db.query(User).join(OrganizationMember).filter(
        OrganizationMember.organization_id == organization.id,
        OrganizationMember.role == "member",
        OrganizationMember.is_active.is_(True),
    ).one()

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
    user = db.query(User).join(OrganizationMember).filter_by(
        organization_id=organization.id,
        role="member",
        is_active=True,
    ).one()
    user.is_active = False
    db.commit()

    with pytest.raises(ValueError, match="compte de cet utilisateur est inactif"):
        service.assign_ticket(
            ticket.id,
            organization.id,
            TicketAssign(assigned_to=user.id),
        )

    assert ticket.assigned_to == user.id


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

    assert ticket.assigned_to is not None


def test_refuser_affectation_membership_inactif(
    db,
    ticket_a_affecter,
):
    service, ticket, organization = ticket_a_affecter
    membership = db.query(OrganizationMember).filter_by(
        organization_id=organization.id,
        role="member",
        is_active=True,
    ).one()
    membership.is_active = False
    db.commit()
    user = db.get(User, membership.user_id)

    with pytest.raises(ValueError, match="membership est inactif"):
        service.assign_ticket(
            ticket.id,
            organization.id,
            TicketAssign(assigned_to=user.id),
        )

    assert ticket.assigned_to == user.id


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
