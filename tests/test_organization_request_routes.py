from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.controllers.organization_request_controller import get_db as get_request_db
from app.controllers.user_controller import get_current_user
from app.database import Base, get_db as get_user_db
from app.main import app
from app.services.email_service import EmailService
from app.services.mail_dispatch_service import poll_mail_dispatches
from app.models import Organization, OrganizationMember, OrganizationRequest, User


@pytest.fixture
def request_routes_client(monkeypatch):
    monkeypatch.setattr("app.controllers.auth_controller.enforce_limit", lambda *_: None)
    monkeypatch.setattr(EmailService, 'send_email', lambda *args: None)
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    override_keys = (get_request_db, get_user_db, get_current_user)
    missing_override = object()
    previous_overrides = {
        key: app.dependency_overrides.get(key, missing_override)
        for key in override_keys
    }
    testing_session = None
    db = None
    metadata_created = False

    try:
        Base.metadata.create_all(bind=engine)
        metadata_created = True
        testing_session = sessionmaker(bind=engine, expire_on_commit=False)
        db = testing_session()

        requester = User(
            full_name="Requester",
            email="requester@example.com",
            password_hash="test-hash",
            is_active=True,
            is_platform_admin=False,
        )
        other_user = User(
            full_name="Other User",
            email="other@example.com",
            password_hash="test-hash",
            is_active=True,
            is_platform_admin=False,
        )
        platform_admin = User(
            full_name="Platform Admin",
            email="platform-admin@example.com",
            password_hash="test-hash",
            is_active=True,
            is_platform_admin=True,
        )
        db.add_all([requester, other_user, platform_admin])
        db.commit()

        actor = {"user": SimpleNamespace(id=requester.id, is_platform_admin=False)}

        def override_db():
            session = testing_session()
            try:
                yield session
            finally:
                session.close()

        def override_current_user():
            return actor["user"]

        app.dependency_overrides[get_request_db] = override_db
        app.dependency_overrides[get_user_db] = override_db
        app.dependency_overrides[get_current_user] = override_current_user

        ids = {
            "requester": requester.id,
            "other_user": other_user.id,
            "platform_admin": platform_admin.id,
        }
        db.close()
        db = None

        with TestClient(app) as client:
            yield client, actor, ids, testing_session
    finally:
        try:
            for key, previous_override in previous_overrides.items():
                if previous_override is missing_override:
                    app.dependency_overrides.pop(key, None)
                else:
                    app.dependency_overrides[key] = previous_override
        finally:
            try:
                if db is not None:
                    db.close()
            finally:
                try:
                    if metadata_created:
                        Base.metadata.drop_all(bind=engine)
                finally:
                    engine.dispose()


def request_payload(name="Entreprise Route Test", email="company@example.com"):
    return {
        "name": name,
        "email": email,
        "organization_type": "Entreprise",
        "description": "Description suffisamment longue pour la demande.",
    }


def create_request(client, name="Entreprise Route Test", email="company@example.com"):
    return client.post(
        "/organization-requests/",
        json=request_payload(name, email),
    )


def test_creation_demande_sans_authentification_retourne_401(request_routes_client):
    client, _, _, _ = request_routes_client
    app.dependency_overrides.pop(get_current_user)

    response = create_request(client)

    assert response.status_code == 401


def test_creation_demande_utilise_identite_connectee_et_ignore_usurpation(
    request_routes_client,
):
    client, _, ids, _ = request_routes_client

    response = client.post(
        f"/organization-requests/?requested_by={ids['other_user']}",
        json=request_payload(),
    )

    assert response.status_code == 201
    assert response.json()["requested_by"] == ids["requester"]


def test_consulter_ses_demandes_ignore_identifiant_autre_utilisateur(
    request_routes_client,
):
    client, actor, ids, _ = request_routes_client
    first = create_request(client, "Entreprise Requester", "requester-company@example.com")
    assert first.status_code == 201

    actor["user"] = SimpleNamespace(id=ids["other_user"], is_platform_admin=False)
    second = create_request(client, "Entreprise Other", "other-company@example.com")
    assert second.status_code == 201

    actor["user"] = SimpleNamespace(id=ids["requester"], is_platform_admin=False)
    response = client.get(f"/organization-requests/mine?user_id={ids['other_user']}")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [first.json()["id"]]


def test_demandes_en_attente_reservees_au_platform_admin(request_routes_client):
    client, actor, ids, _ = request_routes_client
    created = create_request(client)
    assert created.status_code == 201

    response = client.get("/organization-requests/pending")
    assert response.status_code == 403

    actor["user"] = SimpleNamespace(id=ids["platform_admin"], is_platform_admin=True)
    response = client.get("/organization-requests/pending")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [created.json()["id"]]


def test_approbation_reservee_au_platform_admin_et_identite_non_usurpable(
    request_routes_client,
):
    client, actor, ids, testing_session = request_routes_client
    created = create_request(client)
    request_id = created.json()["id"]

    response = client.post(
        f"/organization-requests/{request_id}/approve?platform_admin_id={ids['other_user']}"
    )
    assert response.status_code == 403

    actor["user"] = SimpleNamespace(id=ids["platform_admin"], is_platform_admin=True)
    response = client.post(
        f"/organization-requests/{request_id}/approve?platform_admin_id={ids['other_user']}"
    )

    assert response.status_code == 200
    assert response.json()["reviewed_by"] == ids["platform_admin"]
    assert response.json()["status"] == "approved"

    with testing_session() as db:
        organization = db.get(Organization, response.json()["organization_id"])
        membership = db.query(OrganizationMember).filter_by(
            user_id=ids["requester"], organization_id=organization.id
        ).one()
        assert organization is not None
        assert membership.role == "owner"
        assert membership.is_active is True


def test_refus_reserve_au_platform_admin(request_routes_client):
    client, actor, ids, _ = request_routes_client
    created = create_request(client)
    request_id = created.json()["id"]
    payload = {"rejection_reason": "Informations insuffisantes"}

    response = client.post(
        f"/organization-requests/{request_id}/reject",
        json=payload,
    )
    assert response.status_code == 403

    actor["user"] = SimpleNamespace(id=ids["platform_admin"], is_platform_admin=True)
    response = client.post(
        f"/organization-requests/{request_id}/reject?platform_admin_id={ids['other_user']}",
        json=payload,
    )

    assert response.status_code == 200
    assert response.json()["reviewed_by"] == ids["platform_admin"]
    assert response.json()["status"] == "rejected"


def test_visitor_approval_creates_owner_and_enables_login(request_routes_client, monkeypatch):
    from sqlalchemy import select

    client, actor, ids, sessions = request_routes_client
    sent = []
    monkeypatch.setattr(EmailService, "send_email", lambda *args: sent.append(args))
    password = "  Initial-password-123  "
    personal_email = "visitor@example.com"
    payload = request_payload() | {
        "full_name": "Visitor Name",
        "personal_email": personal_email.upper(),
        "password": password,
        "slug": "Café Support",
    }

    response = client.post("/organization-requests/visitor", json=payload)
    assert response.status_code == 202, response.text
    assert password not in response.text
    assert client.post("/organization-requests/visitor", json=payload).json() == response.json()

    with sessions() as db:
        assert db.scalar(select(User).where(User.email == personal_email)) is None
        request = db.scalars(select(OrganizationRequest)).one()
        request_id = request.id
        assert request.status == "pending"
        assert request.applicant_password_hash is not None

    assert sent == []
    poll_mail_dispatches(sessions)
    assert client.post(f"/organization-requests/{request_id}/approve").status_code == 403
    actor["user"] = SimpleNamespace(id=ids["platform_admin"], is_platform_admin=True)
    result = client.post(f"/organization-requests/{request_id}/approve")
    assert result.status_code == 200, result.text
    assert result.json()["slug"] == "cafe-support"
    assert "applicant_password_hash" not in result.json()
    assert client.post(f"/organization-requests/{request_id}/approve").status_code == 400
    assert client.post("/auth/login", data={"username": personal_email, "password": password}).status_code == 200
    with sessions() as db:
        request = db.get(OrganizationRequest, request_id)
        assert request.applicant_password_hash is None
        membership = db.scalars(select(OrganizationMember)).one()
        assert membership.role == "owner"
        assert membership.user_id == request.requested_by
    poll_mail_dispatches(sessions)
    assert [email[0] for email in sent] == [personal_email, personal_email]


def test_invalid_visitor_request_does_not_echo_credentials(request_routes_client):
    client, *_ = request_routes_client
    response = client.post("/organization-requests/visitor", json={"password": "secret"})
    assert response.status_code == 422
    assert "secret" not in response.text
    assert client.post("/auth/register", json={}).status_code == 404


def test_rejection_erases_temporary_hash(request_routes_client):
    from sqlalchemy import select

    client, actor, ids, sessions = request_routes_client
    payload = request_payload() | {
        "full_name": "Visitor Name",
        "personal_email": "visitor@example.com",
        "password": "Initial-password-123",
    }
    assert client.post("/organization-requests/visitor", json=payload).status_code == 202
    actor["user"] = SimpleNamespace(id=ids["platform_admin"], is_platform_admin=True)
    request_id = client.get("/organization-requests/pending").json()[0]["id"]
    result = client.post(
        f"/organization-requests/{request_id}/reject",
        json={"rejection_reason": "Dossier incomplet"},
    )
    assert result.status_code == 200
    with sessions() as db:
        request = db.get(OrganizationRequest, request_id)
        assert request.applicant_password_hash is None
        assert request.requested_by is None
        assert db.scalars(select(Organization)).all() == []


def test_invitation_registration_and_reactivation(request_routes_client):
    from app.services.organization_invitation_service import OrganizationInvitationService
    from app.services.user_service import UserService

    client, _, ids, sessions = request_routes_client
    service = OrganizationInvitationService
    password = "Initial-password-123"
    email = "new-agent@example.com"

    with sessions() as db:
        organization = Organization(
            **request_payload(), slug="example", is_active=True
        )
        db.add(organization)
        db.flush()
        org_id = organization.id
        db.add(OrganizationMember(
            user_id=ids["requester"], organization_id=org_id, role="owner"
        ))
        db.commit()
        _, token = service.create_invitation(db, ids["requester"], org_id, email)

    payload = {"token": token, "full_name": "New Agent", "password": password}
    assert client.post("/invitations/register", json=payload | {"role": "owner"}).status_code == 422
    result = client.post("/invitations/register", json=payload)
    assert result.status_code == 201, result.text
    assert result.json()["role"] == "member"
    assert client.post("/invitations/register", json=payload).status_code == 400
    user_id = result.json()["user_id"]

    with sessions() as db:
        actor = db.get(User, user_id)
        UserService(db).deactivate_user(user_id, actor)
        _, token = service.create_invitation(db, ids["requester"], org_id, email)

    assert client.post("/invitations/reactivate", json={"token": token, "password": "wrong"}).status_code == 403
    result = client.post("/invitations/reactivate", json={"token": token, "password": password})
    assert result.status_code == 200, result.text
    assert result.json()["user_id"] == user_id

    with sessions() as db:
        actor = db.get(User, user_id)
        UserService(db).deactivate_user(user_id, actor)
        _, token = service.create_invitation(db, ids["requester"], org_id, email)
        platform_admin = db.get(User, ids["platform_admin"])
        UserService(db).deactivate_user(user_id, platform_admin)

    response = client.post("/invitations/reactivate", json={"token": token, "password": password})
    assert response.status_code == 403

