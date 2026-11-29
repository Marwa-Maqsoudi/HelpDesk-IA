
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.main import app
from app.controllers.organization_controller import get_db
from app.controllers.user_controller import get_current_user
from app.models import Organization
from app.models.user import User
from app.models.organization_member import OrganizationMember


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    override_keys = (get_db, get_current_user)
    missing_override = object()
    previous_overrides = {
        key: app.dependency_overrides.get(key, missing_override)
        for key in override_keys
    }
    db = None
    metadata_created = False

    try:
        metadata_created = True
        Base.metadata.create_all(bind=engine)

        TestingSessionLocal = sessionmaker(
            bind=engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

        # Créer deux organisations et un Owner de test.
        db = TestingSessionLocal()

        organization1 = Organization(
            name="Entreprise Alpha",
            email="alpha@example.com",
            slug="entreprise-alpha",
            organization_type="Entreprise",
            description="Organisation de test Alpha",
            is_active=True,
        )

        organization2 = Organization(
            name="Entreprise Beta",
            email="beta@example.com",
            slug="entreprise-beta",
            organization_type="Entreprise",
            description="Organisation de test Beta",
            is_active=False,
        )

        test_user = User(
            full_name="Owner Test",
            email="owner@test.com",
            password_hash="test_hash",
            is_active=True,
            is_platform_admin=False,
        )

        db.add_all([organization1, organization2, test_user])
        db.commit()

        db.add(
            OrganizationMember(
                user_id=test_user.id,
                organization_id=organization1.id,
                role="owner",
                is_active=True,
            )
        )
        db.commit()

        organization_id = organization1.id
        inactive_id = organization2.id

        # Fournir une session de test aux routes.
        def override_get_db():
            session = TestingSessionLocal()
            try:
                yield session
            finally:
                session.close()

        def override_get_current_user():
            return test_user

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_user] = override_get_current_user

        db.close()
        db = None

        with TestClient(app) as test_client:
            yield test_client, organization_id, inactive_id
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


def test_route_liste_organisations(client):
    test_client, organization_id, inactive_id = client

    response = test_client.get("/organizations/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == organization_id


def test_route_recuperer_organisation(client):
    test_client, organization_id, inactive_id = client

    response = test_client.get(f"/organizations/{organization_id}")

    assert response.status_code == 200
    assert response.json()["name"] == "Entreprise Alpha"


def test_route_organisation_introuvable(client):
    test_client, organization_id, inactive_id = client

    response = test_client.get("/organizations/999")

    assert response.status_code == 404


def test_route_modifier_organisation(client):
    test_client, organization_id, inactive_id = client

    response = test_client.patch(
        f"/organizations/{organization_id}",
        json={"name": "Nouvelle Entreprise"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Nouvelle Entreprise"


def test_owner_ne_peut_pas_modifier_organisation_inactive(client):
    test_client, _, inactive_id = client

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        inactive_organization = db.get(Organization, inactive_id)
        original_values = {
            "name": inactive_organization.name,
            "email": inactive_organization.email,
            "organization_type": inactive_organization.organization_type,
            "description": inactive_organization.description,
            "is_active": inactive_organization.is_active,
        }
        owner = db.query(User).filter_by(email="owner@test.com").one()
        db.add(
            OrganizationMember(
                user_id=owner.id,
                organization_id=inactive_id,
                role="owner",
                is_active=True,
            )
        )
        db.commit()
    finally:
        db_generator.close()

    response = test_client.patch(
        f"/organizations/{inactive_id}",
        json={
            "name": "Modification interdite",
            "email": "changed@example.com",
            "description": "Description modifiée malgré le refus.",
        },
    )

    assert response.status_code == 403

    db_generator = app.dependency_overrides[get_db]()
    db = next(db_generator)
    try:
        inactive_organization = db.get(Organization, inactive_id)
        assert {
            "name": inactive_organization.name,
            "email": inactive_organization.email,
            "organization_type": inactive_organization.organization_type,
            "description": inactive_organization.description,
            "is_active": inactive_organization.is_active,
        } == original_values
    finally:
        db_generator.close()


def test_route_desactiver_organisation(client):
    test_client, organization_id, inactive_id = client

    response = test_client.patch(
        f"/organizations/{organization_id}/deactivate"
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_route_double_desactivation(client):
    test_client, organization_id, inactive_id = client

    response = test_client.patch(
        f"/organizations/{inactive_id}/deactivate"
    )

    assert response.status_code == 403
