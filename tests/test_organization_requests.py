
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import User, Organization, OrganizationMember
from app.services.organization_request_service import OrganizationRequestService


@pytest.fixture
def db():
    # Créer une base SQLite temporaire en mémoire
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
def user(db):
    # Créer un utilisateur de test
    test_user = User(
        full_name="Utilisateur Test",
        email="test@example.com",
        password_hash="hash_test",
        is_active=True,
    )

    db.add(test_user)
    db.commit()
    db.refresh(test_user)

    return test_user


def test_creation_demande(db, user):
    service = OrganizationRequestService(db)

    request = service.create_request(
        {
            "name": "Entreprise Test",
            "email": "contact@example.com",
            "organization_type": "Entreprise",
            "description": "Description de test suffisamment longue",
        },
        user.id,
    )

    assert request.id is not None
    assert request.status == "pending"
    assert request.requested_by == user.id


def test_refus_demande_dupliquee(db, user):
    service = OrganizationRequestService(db)

    data = {
        "name": "Entreprise Test",
        "email": "contact@example.com",
        "organization_type": "Entreprise",
        "description": "Description de test suffisamment longue",
    }

    service.create_request(data, user.id)

    with pytest.raises(ValueError):
        service.create_request(data, user.id)


def test_approbation_demande(db, user, platform_admin):
    service = OrganizationRequestService(db)

    request = service.create_request(
        {
            "name": "Entreprise Test",
            "email": "contact@example.com",
            "organization_type": "Entreprise",
            "description": "Description de test suffisamment longue",
        },
        user.id,
    )

    service.approve_request(request.id, platform_admin.id)

    db.refresh(request)

    organization = db.get(Organization, request.organization_id)

    assert request.status == "approved"
    assert organization is not None
    assert organization.name == "Entreprise Test"

    membership = db.query(OrganizationMember).filter_by(
        user_id=user.id,
        organization_id=organization.id,
    ).first()

    assert membership is not None
    assert membership.role == "owner"
    assert membership.is_active is True
    assert db.query(OrganizationMember).filter_by(
        organization_id=organization.id,
        role="member",
        is_active=True,
    ).count() == 0


def test_approbation_compte_demandeur_inactif_rollbacke_organisation(
    db, user, platform_admin
):
    service = OrganizationRequestService(db)
    request = service.create_request(
        {
            "name": "Organisation Demandeur Inactif",
            "email": "contact-inactif@example.com",
            "organization_type": "Entreprise",
            "description": "Description de test suffisamment longue.",
        },
        user.id,
    )
    user.is_active = False
    db.commit()

    with pytest.raises(ValueError, match="demandeur.*inactif"):
        service.approve_request(request.id, platform_admin.id)

    db.refresh(request)
    assert request.status == "pending"
    assert request.organization_id is None
    assert db.query(Organization).filter_by(
        slug="organisation-demandeur-inactif"
    ).count() == 0
    assert db.query(OrganizationMember).filter_by(
        user_id=user.id
    ).count() == 0


def test_rejet_demande(db, user, platform_admin):
    service = OrganizationRequestService(db)

    request = service.create_request(
        {
            "name": "Entreprise Test",
            "email": "contact@example.com",
            "organization_type": "Entreprise",
            "description": "Description de test suffisamment longue",
        },
        user.id,
    )

    service.reject_request(
        request.id,
        platform_admin.id,
        "Informations insuffisantes",
    )

    db.refresh(request)

    assert request.status == "rejected"
    assert request.rejection_reason == "Informations insuffisantes"
    assert request.reviewed_by == platform_admin.id
    assert request.reviewed_at is not None

@pytest.fixture
def platform_admin(db):
    admin = User(
        full_name="Platform Admin",
        email="admin@example.com",
        password_hash="hash_admin",
        is_active=True,
        is_platform_admin=True,
    )

    db.add(admin)
    db.commit()
    db.refresh(admin)

    return admin

def test_approbation_demande_introuvable(db, platform_admin):
    service = OrganizationRequestService(db)

    with pytest.raises(ValueError, match="Demande introuvable"):
        service.approve_request(999, platform_admin.id)

def test_double_approbation_demande(db, user, platform_admin):
    service = OrganizationRequestService(db)

    request = service.create_request(
        {
            "name": "Entreprise Test",
            "email": "contact@test.com",
            "organization_type": "Entreprise",
            "description": "Description de test suffisamment longue.",
        },
        user.id,
    )

    service.approve_request(request.id, platform_admin.id)

    with pytest.raises(ValueError, match="déjà"):
        service.approve_request(request.id, platform_admin.id)

def test_double_rejet_demande(db, user, platform_admin):
    service = OrganizationRequestService(db)

    request = service.create_request(
        {
            "name": "Entreprise Test",
            "email": "contact@test.com",
            "organization_type": "Entreprise",
            "description": "Description de test suffisamment longue.",
        },
        user.id,
    )

    service.reject_request(
        request.id,
        platform_admin.id,
        "Informations insuffisantes",
    )

    with pytest.raises(ValueError):
        service.reject_request(
            request.id,
            platform_admin.id,
            "Deuxième motif de rejet",
        )

def test_rejet_demande_sans_motif(db, user, platform_admin):
    service = OrganizationRequestService(db)

    request = service.create_request(
        {
            "name": "Entreprise Test",
            "email": "contact@test.com",
            "organization_type": "Entreprise",
            "description": "Description de test suffisamment longue.",
        },
        user.id,
    )

    with pytest.raises(ValueError):
        service.reject_request(
            request.id,
            platform_admin.id,
            "   ",
        )


@pytest.mark.parametrize("operation", ["approve", "reject"])
@pytest.mark.parametrize("actor_kind", ["non_admin", "missing", "inactive_admin"])
def test_approbation_et_rejet_refusent_acteur_non_autorise(
    db, user, operation, actor_kind
):
    service = OrganizationRequestService(db)
    request = service.create_request(
        {
            "name": "Entreprise Test",
            "email": f"{operation}-{actor_kind}@example.com",
            "organization_type": "Entreprise",
            "description": "Description de test suffisamment longue",
        },
        user.id,
    )

    if actor_kind == "non_admin":
        actor_id = user.id
    elif actor_kind == "missing":
        actor_id = 99999
    else:
        inactive_admin = User(
            full_name="Platform Admin Inactif",
            email=f"inactive-admin-{operation}@example.com",
            password_hash="hash_admin",
            is_active=False,
            is_platform_admin=True,
        )
        db.add(inactive_admin)
        db.commit()
        actor_id = inactive_admin.id

    with pytest.raises(PermissionError, match="Platform Admin"):
        if operation == "approve":
            service.approve_request(request.id, actor_id)
        else:
            service.reject_request(
                request.id, actor_id, "Motif de rejet de test"
            )

    db.refresh(request)
    assert request.status == "pending"
    assert request.rejection_reason is None
    assert request.reviewed_by is None
    assert request.reviewed_at is None
    assert request.organization_id is None
    assert db.query(Organization).count() == 0
    assert db.query(OrganizationMember).count() == 0


def test_refus_doublon_avec_espaces_multiples(db, user):
    service = OrganizationRequestService(db)

    service.create_request(
        {
            "name": "Entreprise Test",
            "email": "contact@example.com",
            "organization_type": "Entreprise",
            "description": "Description de test suffisamment longue.",
        },
        user.id,
    )

    with pytest.raises(ValueError):
        service.create_request(
            {
                "name": "Entreprise  Test",
                "email": "contact@example.com",
                "organization_type": "Entreprise",
                "description": "Description de test suffisamment longue.",
            },
            user.id,
        )


def test_refuser_demande_utilisateur_introuvable(db):
    service = OrganizationRequestService(db)

    with pytest.raises(ValueError, match="Utilisateur introuvable"):
        service.create_request(
            {
                "name": "Entreprise Test",
                "email": "contact@example.com",
                "organization_type": "Entreprise",
                "description": "Description de test suffisamment longue",
            },
            999,
        )


def test_refuser_demande_utilisateur_inactif(db):
    inactive_user = User(
        full_name="Utilisateur Inactif",
        email="inactive@example.com",
        password_hash="hash_test",
        is_active=False,
    )
    db.add(inactive_user)
    db.commit()

    service = OrganizationRequestService(db)

    with pytest.raises(ValueError, match="compte de cet utilisateur est inactif"):
        service.create_request(
            {
                "name": "Entreprise Test",
                "email": "contact@example.com",
                "organization_type": "Entreprise",
                "description": "Description de test suffisamment longue",
            },
            inactive_user.id,
        )
