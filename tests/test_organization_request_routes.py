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
from app.models import Organization, OrganizationMember, OrganizationRequest, User


@pytest.fixture
def request_routes_client():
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
