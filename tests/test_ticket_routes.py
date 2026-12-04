from types import SimpleNamespace
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.controllers.ticket_controller import get_db as get_ticket_db
from app.controllers.user_controller import get_current_user
from app.database import Base, get_db as get_user_db
from app.core.security import JWT_ALGORITHM, JWT_SECRET_KEY, create_access_token
from app.main import app
from app.models import Organization, OrganizationMember, Ticket, User
from app.models.subscription import Subscription
from app.models.ticket_workflow import TicketEvent


@pytest.fixture
def ticket_routes_client():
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
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)
    db = testing_session()

    organizations = {
        key: Organization(
            name=f"Organisation {key}",
            email=f"{key}@example.com",
            slug=f"organisation-{key}",
            organization_type="Entreprise",
            description="Organisation isolée pour les tests.",
            is_active=key != "inactive",
        )
        for key in ("alpha", "beta", "inactive")
    }
    users = {
        role: User(
            full_name=f"Utilisateur {role}",
            email=f"{role}@example.com",
            password_hash="test-hash",
            is_active=True,
        )
        for role in (
            "owner", "admin", "member", "other_member", "colleague",
            "inactive_account", "inactive_membership",
        )
    }
    users["inactive_account"].is_active = False
    db.add_all([*organizations.values(), *users.values()])
    db.commit()

    memberships = [
        OrganizationMember(user_id=users[role].id, organization_id=organizations["alpha"].id,
                           role=role if role in {"owner", "admin", "member"} else "member",
                           is_active=role not in {"inactive_membership", "inactive_account"})
        for role in users
        if role != "other_member"
    ]
    memberships.append(
        OrganizationMember(
            user_id=users["other_member"].id,
            organization_id=organizations["beta"].id,
            role="member",
            is_active=True,
        )
    )
    memberships.extend(
        OrganizationMember(
            user_id=users[role].id,
            organization_id=organizations["inactive"].id,
            role=role,
            is_active=True,
        )
        for role in ("owner", "admin", "member")
    )
    now = datetime.now(timezone.utc)
    db.add(Subscription(organization_id=organizations["alpha"].id, plan_code="pro",
                        starts_at=now, ends_at=now + timedelta(days=30)))
    db.add_all(memberships)

    tickets = {
        key: Ticket(
            organization_id=organizations[organization].id,
            requester_name="Client Test",
            requester_email="client@example.com",
            subject=f"Ticket {key}",
            description="Description du ticket de test.",
            channel="form",
            assigned_to=users["other_member" if organization == "beta" else "member"].id,
            status=status,
            is_deleted=deleted,
        )
        for key, organization, status, deleted in (
            ("open", "alpha", "pending", False),
            ("closed", "alpha", "closed", False),
            ("archived", "alpha", "closed", True),
            ("other_org", "beta", "pending", False),
        )
    }
    db.add_all(tickets.values())
    db.commit()
    for ticket in tickets.values():
        db.refresh(ticket)

    actor = {"user": SimpleNamespace(id=users["member"].id, is_active=True)}

    def override_db():
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    def override_current_user():
        return actor["user"]

    override_keys = (get_ticket_db, get_user_db, get_current_user)
    missing_override = object()
    previous_overrides = {
        key: app.dependency_overrides.get(key, missing_override)
        for key in override_keys
    }
    app.dependency_overrides[get_ticket_db] = override_db
    app.dependency_overrides[get_user_db] = override_db
    app.dependency_overrides[get_current_user] = override_current_user

    ids = {
        "organizations": {key: org.id for key, org in organizations.items()},
        "users": {key: user.id for key, user in users.items()},
        "tickets": {key: ticket.id for key, ticket in tickets.items()},
    }
    db.close()

    try:
        with TestClient(app) as client:
            yield client, actor, ids, testing_session
    finally:
        for key, previous_override in previous_overrides.items():
            if previous_override is missing_override:
                app.dependency_overrides.pop(key, None)
            else:
                app.dependency_overrides[key] = previous_override
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def select_actor(actor, ids, role):
    actor["user"] = SimpleNamespace(id=ids["users"][role], is_active=True)


def ticket_query(ids, organization="alpha", *, version=None):
    query = f"organization_id={ids['organizations'][organization]}"
    return query if version is None else f"{query}&expected_version={version}"


@pytest.mark.parametrize("organization", ["alpha", "inactive"])
def test_creation_historique_refuse_les_visiteurs(ticket_routes_client, organization):
    client, _, ids, _ = ticket_routes_client
    app.dependency_overrides.pop(get_current_user)

    response = client.post(
        f"/tickets/?{ticket_query(ids, organization)}",
        json={
            "requester_name": "Client public",
            "requester_email": "public@example.com",
            "subject": "Demande publique",
            "description": "Description du ticket public.",
            "channel": "form",
        },
    )

    assert response.status_code == 401


def test_creation_historique_refuse_organisation_inexistante(ticket_routes_client, monkeypatch):
    monkeypatch.setattr("app.controllers.ticket_controller.enforce_limit", lambda *_: None)
    client, _, _, _ = ticket_routes_client
    response = client.post(
        "/tickets/?organization_id=99999",
        json={
            "requester_name": "Client public",
            "requester_email": "public@example.com",
            "subject": "Demande publique",
            "description": "Description du ticket public.",
            "channel": "form",
        },
    )
    assert response.status_code == 404


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/tickets/?{query}", None),
        ("GET", "/tickets/deleted?{query}", None),
        ("GET", "/tickets/{ticket}?{query}", None),
        ("PUT", "/tickets/{ticket}?{query}", {"subject": "Sujet"}),
        ("PATCH", "/tickets/{ticket}/status?{query}", {"status": "pending"}),
        ("PATCH", "/tickets/{ticket}/assign?{query}", {"assigned_to": 1}),
        ("PATCH", "/tickets/{ticket}/response?{query}", {"final_response": "Réponse"}),
        ("DELETE", "/tickets/{ticket}?{query}", None),
        ("PATCH", "/tickets/{ticket}/restore?{query}", None),
    ],
)
def test_routes_internes_sans_authentification_retournent_401(
    ticket_routes_client, method, path, body
):
    client, _, ids, _ = ticket_routes_client
    app.dependency_overrides.pop(get_current_user)
    path = path.format(
        query=ticket_query(ids, version=1), ticket=ids["tickets"]["closed"]
    )

    response = client.request(method, path, json=body)

    assert response.status_code == 401


@pytest.mark.parametrize("role", ["owner", "admin", "member"])
def test_roles_de_lorganisation_peuvent_consulter_tickets_actifs_et_archives(
    ticket_routes_client, role
):
    client, actor, ids, _ = ticket_routes_client
    select_actor(actor, ids, role)

    active = client.get(f"/tickets/?{ticket_query(ids)}")
    archived = client.get(f"/tickets/deleted?{ticket_query(ids)}")

    assert active.status_code == 200
    assert ids["tickets"]["open"] in [ticket["id"] for ticket in active.json()]
    if role == "member":
        assert archived.status_code == 403
    else:
        assert archived.status_code == 200
        assert [ticket["id"] for ticket in archived.json()] == [ids["tickets"]["archived"]]


def test_isolation_entre_organisations_et_adhesion_active(ticket_routes_client):
    client, actor, ids, _ = ticket_routes_client
    select_actor(actor, ids, "other_member")

    cross_org = client.get(
        f"/tickets/{ids['tickets']['open']}?{ticket_query(ids, 'beta')}"
    )
    own_org = client.get(f"/tickets/?{ticket_query(ids, 'beta')}")
    assert cross_org.status_code == 404
    assert [ticket["id"] for ticket in own_org.json()] == [ids["tickets"]["other_org"]]

    select_actor(actor, ids, "inactive_membership")
    inactive_membership = client.get(f"/tickets/?{ticket_query(ids)}")
    assert inactive_membership.status_code == 403

    actor["user"] = SimpleNamespace(id=999999, is_active=True)
    no_membership = client.get(f"/tickets/?{ticket_query(ids)}")
    assert no_membership.status_code == 403


def test_member_ne_peut_pas_modifier_ticket_d_une_autre_organisation(
    ticket_routes_client,
):
    client, actor, ids, _ = ticket_routes_client
    select_actor(actor, ids, "member")

    response = client.put(
        f"/tickets/{ids['tickets']['other_org']}?{ticket_query(ids, version=1)}",
        json={"category": "support"},
    )

    assert response.status_code == 404


def test_owner_ne_peut_pas_affecter_ticket_d_une_autre_organisation(
    ticket_routes_client,
):
    client, actor, ids, _ = ticket_routes_client
    select_actor(actor, ids, "owner")

    response = client.patch(
        f"/tickets/{ids['tickets']['other_org']}/assign?{ticket_query(ids, version=1)}",
        json={"assigned_to": ids["users"]["member"]},
    )

    assert response.status_code == 404


def test_owner_ne_peut_pas_restaurer_ticket_d_une_autre_organisation(
    ticket_routes_client,
):
    client, actor, ids, testing_session = ticket_routes_client
    select_actor(actor, ids, "owner")
    with testing_session() as db:
        foreign_ticket = db.get(Ticket, ids["tickets"]["other_org"])
        foreign_ticket.is_deleted = True
        db.commit()

    response = client.patch(
        f"/tickets/{ids['tickets']['other_org']}/restore?{ticket_query(ids, version=1)}"
    )

    assert response.status_code == 404
    with testing_session() as db:
        foreign_ticket = db.get(Ticket, ids["tickets"]["other_org"])
        assert foreign_ticket.is_deleted is True


def test_jwt_invalide_retourne_401(ticket_routes_client):
    client, _, ids, _ = ticket_routes_client
    app.dependency_overrides.pop(get_current_user)

    response = client.get(
        f"/tickets/?{ticket_query(ids)}",
        headers={"Authorization": "Bearer token-invalide"},
    )

    assert response.status_code == 401


def test_jwt_expire_retourne_401(ticket_routes_client):
    client, _, ids, _ = ticket_routes_client
    app.dependency_overrides.pop(get_current_user)
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(ids["users"]["member"]),
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
        },
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )

    response = client.get(
        f"/tickets/?{ticket_query(ids)}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_compte_utilisateur_inactif_retourne_401(ticket_routes_client):
    client, _, ids, _ = ticket_routes_client
    app.dependency_overrides.pop(get_current_user)
    token = create_access_token(ids["users"]["inactive_account"])

    response = client.get(
        f"/tickets/?{ticket_query(ids)}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize("role", ["owner", "admin"])
@pytest.mark.parametrize("path,body,method", [
    ("/tickets/{ticket}", {"category": "support"}, "PUT"),
    ("/tickets/{ticket}/status", {"status": "in_progress"}, "PATCH"),
    ("/tickets/{ticket}/response", {"final_response": "Réponse validée"}, "PATCH"),
])
def test_traitement_reserve_au_member(ticket_routes_client, role, path, body, method):
    client, actor, ids, _ = ticket_routes_client
    select_actor(actor, ids, role)
    response = client.request(
        method,
        f"{path.format(ticket=ids['tickets']['open'])}?{ticket_query(ids, version=1)}",
        json=body,
    )
    assert response.status_code == 403


@pytest.mark.parametrize("path,body,method", [
    ("/tickets/{ticket}", {"category": "support"}, "PUT"),
    ("/tickets/{ticket}/status", {"status": "in_progress"}, "PATCH"),
    ("/tickets/{ticket}/response", {"final_response": "Réponse validée"}, "PATCH"),
])
def test_member_peut_traiter_ticket(ticket_routes_client, path, body, method):
    client, actor, ids, _ = ticket_routes_client
    select_actor(actor, ids, "member")
    response = client.request(
        method,
        f"{path.format(ticket=ids['tickets']['open'])}?{ticket_query(ids, version=1)}",
        json=body,
    )
    assert response.status_code == 200


@pytest.mark.parametrize("role", ["owner", "admin"])
def test_owner_et_admin_peuvent_affecter_a_un_member_actif(ticket_routes_client, role):
    client, actor, ids, sessions = ticket_routes_client
    tid = ids["tickets"]["open"]
    member, colleague = (ids["users"][key] for key in ("member", "colleague"))
    select_actor(actor, ids, role)
    path = f"/tickets/{tid}/assign"
    response = client.patch(f"{path}?{ticket_query(ids, version=1)}", json={"assigned_to": colleague})
    assert response.status_code == 200, response.text
    assert response.json()["assigned_to"] == colleague
    assert response.json()["business_version"] == 2
    stale = client.patch(f"{path}?{ticket_query(ids, version=1)}", json={"assigned_to": member})
    assert stale.status_code == 409 and stale.json()["detail"]["code"] == "stale_ticket_version"
    with sessions() as db:
        assert db.get(Ticket, tid).assigned_to == colleague
        event = db.scalars(select(TicketEvent).where(TicketEvent.ticket_id == tid)).one()
        assert event.kind == "reassigned"
        assert event.details == {"from": member, "to": colleague}

    select_actor(actor, ids, "member")
    assert client.get(f"/tickets/{tid}?{ticket_query(ids)}").status_code == 404
    assert client.get(f"/tickets/{tid}/answers?{ticket_query(ids)}").status_code == 404
    select_actor(actor, ids, "colleague")
    assert client.get(f"/tickets/{tid}?{ticket_query(ids)}").status_code == 200
    assert client.get(f"/tickets/{tid}/answers?{ticket_query(ids)}").status_code == 200


def test_member_ne_peut_pas_affecter(ticket_routes_client):
    client, actor, ids, _ = ticket_routes_client
    select_actor(actor, ids, "member")
    response = client.patch(
        f"/tickets/{ids['tickets']['open']}/assign?{ticket_query(ids, version=1)}",
        json={"assigned_to": ids["users"]["other_member"]},
    )
    assert response.status_code == 403


@pytest.mark.parametrize(
    "assignee", ["other_member", "inactive_account", "inactive_membership"]
)
def test_refuser_destinataire_hors_organisation_ou_inactif(ticket_routes_client, assignee):
    client, actor, ids, _ = ticket_routes_client
    select_actor(actor, ids, "owner")
    response = client.patch(
        f"/tickets/{ids['tickets']['open']}/assign?{ticket_query(ids, version=1)}",
        json={"assigned_to": ids["users"][assignee]},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("role", ["owner", "admin"])
def test_owner_et_admin_archivent_uniquement_ticket_closed(ticket_routes_client, role):
    client, actor, ids, testing_session = ticket_routes_client
    select_actor(actor, ids, role)
    with testing_session() as db:
        ticket = db.get(Ticket, ids["tickets"]["closed"])
        ticket.subject = "Sujet conservé"
        ticket.description = "Description conservée après archivage."
        ticket.category = "support"
        ticket.final_response = "Réponse finale conservée."
        db.commit()

    not_closed = client.delete(
        f"/tickets/{ids['tickets']['open']}?{ticket_query(ids, version=1)}&reason=Conservation"
    )
    assert not_closed.status_code == 409

    archived = client.delete(
        f"/tickets/{ids['tickets']['closed']}?{ticket_query(ids, version=1)}&reason=Conservation"
    )
    assert archived.status_code == 200

    with testing_session() as db:
        saved_ticket = db.get(Ticket, ids["tickets"]["closed"])
        assert saved_ticket is not None
        assert saved_ticket.is_deleted is True
        assert saved_ticket.subject == "Sujet conservé"
        assert saved_ticket.description == "Description conservée après archivage."
        assert saved_ticket.category == "support"
        assert saved_ticket.status == "closed"
        assert saved_ticket.final_response == "Réponse finale conservée."


def test_member_ne_peut_pas_archiver_ou_restaurer(ticket_routes_client):
    client, actor, ids, _ = ticket_routes_client
    select_actor(actor, ids, "member")
    archived = client.delete(
        f"/tickets/{ids['tickets']['closed']}?{ticket_query(ids, version=1)}&reason=Conservation"
    )
    restored = client.patch(
        f"/tickets/{ids['tickets']['archived']}/restore?{ticket_query(ids, version=1)}"
    )
    assert archived.status_code == 403
    assert restored.status_code == 403


@pytest.mark.parametrize("role", ["owner", "admin"])
def test_owner_et_admin_peuvent_restaurer_ticket_archive(ticket_routes_client, role):
    client, actor, ids, testing_session = ticket_routes_client
    select_actor(actor, ids, role)
    response = client.patch(
        f"/tickets/{ids['tickets']['archived']}/restore?{ticket_query(ids, version=1)}"
    )
    assert response.status_code == 200
    with testing_session() as db:
        restored = db.get(Ticket, ids["tickets"]["archived"])
        assert restored.is_deleted is False
        assert restored.deleted_at is None


@pytest.mark.parametrize("role", ["owner", "admin", "member"])
def test_operations_internes_refuse_organisation_inactive(ticket_routes_client, role):
    client, actor, ids, _ = ticket_routes_client
    # An active membership in an inactive organization must still be denied.
    actor["user"] = SimpleNamespace(id=ids["users"][role], is_active=True)
    response = client.get(f"/tickets/?{ticket_query(ids, 'inactive')}")
    assert response.status_code == 403


def test_member_alpha_ne_peut_pas_lister_tickets_archives_beta(ticket_routes_client):
    client, actor, ids, testing_session = ticket_routes_client
    select_actor(actor, ids, "member")

    with testing_session() as db:
        beta_ticket = db.get(Ticket, ids["tickets"]["other_org"])
        beta_ticket.is_deleted = True
        db.commit()

    response = client.get(f"/tickets/deleted?{ticket_query(ids, 'beta')}")

    assert response.status_code == 403
