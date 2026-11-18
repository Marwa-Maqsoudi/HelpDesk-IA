
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Organization
from app.services.organization_service import OrganizationService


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
    organization1 = Organization(
        name="Entreprise Alpha",
        email="alpha@example.com",
        slug="entreprise-alpha",
        organization_type="Entreprise",
        description="Première organisation de test",
        is_active=True,
    )

    organization2 = Organization(
        name="Entreprise Beta",
        email="beta@example.com",
        slug="entreprise-beta",
        organization_type="Association",
        description="Deuxième organisation de test",
        is_active=True,
    )

    organization3 = Organization(
        name="Entreprise Gamma",
        email="gamma@example.com",
        slug="entreprise-gamma",
        organization_type="Entreprise",
        description="Troisième organisation de test",
        is_active=False,
    )

    db.add_all([organization1, organization2, organization3])
    db.commit()

    db.refresh(organization1)
    db.refresh(organization2)
    db.refresh(organization3)

    return [organization1, organization2, organization3]


def test_recuperer_organisation_par_id(db, organizations):
    service = OrganizationService(db)

    organization = service.get_organization(organizations[0].id)

    assert organization.name == "Entreprise Alpha"


def test_organisation_introuvable(db):
    service = OrganizationService(db)

    with pytest.raises(ValueError, match="Organisation introuvable"):
        service.get_organization(999)


def test_recuperer_toutes_les_organisations(db, organizations):
    service = OrganizationService(db)

    result = service.get_all_organizations()

    assert len(result) == 3
    assert any(org.is_active is False for org in result)


def test_recuperer_uniquement_les_organisations_actives(db, organizations):
    service = OrganizationService(db)

    result = service.list_active_organizations()

    assert len(result) == 2
    assert all(org.is_active is True for org in result)


def test_pagination_organisations(db, organizations):
    service = OrganizationService(db)

    result = service.list_active_organizations(skip=1, limit=1)

    assert len(result) == 1
    assert result[0].name == "Entreprise Beta"


def test_pagination_invalide(db):
    service = OrganizationService(db)

    with pytest.raises(ValueError, match="Paramètres de pagination invalides"):
        service.list_active_organizations(skip=-1)

    with pytest.raises(ValueError, match="Paramètres de pagination invalides"):
        service.list_active_organizations(limit=101)


def test_modifier_organisation(db, organizations):
    service = OrganizationService(db)

    updated = service.update_organization(
        organizations[0].id,
        {"name": "Nouvelle Entreprise"},
    )

    assert updated.name == "Nouvelle Entreprise"


def test_refuser_champ_non_autorise(db, organizations):
    service = OrganizationService(db)

    with pytest.raises(ValueError, match="Champ de modification non autorisé"):
        service.update_organization(
            organizations[0].id,
            {"is_active": False},
        )


def test_refuser_modification_vide(db, organizations):
    service = OrganizationService(db)

    with pytest.raises(ValueError, match="Aucune modification fournie"):
        service.update_organization(organizations[0].id, {})


def test_refuser_valeur_none_pour_champ_obligatoire(db, organizations):
    service = OrganizationService(db)

    with pytest.raises(ValueError, match="ne peut pas être vide"):
        service.update_organization(
            organizations[0].id,
            {"name": None},
        )


def test_desactiver_organisation(db, organizations):
    service = OrganizationService(db)

    organization = service.deactivate_organization(organizations[0].id)

    assert organization.is_active is False

    # Vérifier qu'elle n'apparaît plus dans la liste active.
    active_organizations = service.list_active_organizations()

    assert all(org.id != organization.id for org in active_organizations)


def test_desactiver_organisation_introuvable(db):
    service = OrganizationService(db)

    with pytest.raises(ValueError, match="Organisation introuvable"):
        service.deactivate_organization(999)


def test_refuser_double_desactivation(db, organizations):
    service = OrganizationService(db)

    with pytest.raises(ValueError, match="déjà désactivée"):
        service.deactivate_organization(organizations[2].id)
