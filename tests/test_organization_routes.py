
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.main import app
from app.controllers.organization_controller import get_db
from app.models import Organization


@pytest.fixture
def client():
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

    # Créer deux organisations de test.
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

    db.add_all([organization1, organization2])
    db.commit()

    organization_id = organization1.id
    inactive_id = organization2.id
    db.close()

    # Fournir une session de test aux routes.
    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client, organization_id, inactive_id

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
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

    assert response.status_code == 400
