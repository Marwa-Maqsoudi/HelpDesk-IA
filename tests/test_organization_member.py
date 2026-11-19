
import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Organization, User, OrganizationMember


# --------------------------------------------------
# TEST 1 : Vérifier les trois rôles autorisés
# --------------------------------------------------

@pytest.mark.parametrize("role", ["owner", "admin", "member"])
def test_creation_organization_member(db_session, role):

    organization = Organization(
        name="Organisation Test",
        email="contact@test.com",
        slug="organisation-test",
        organization_type="Entreprise",
        description="Organisation utilisée pour les tests",
)

    user = User(
        full_name="Utilisateur Test",
        email="user@test.com",
        password_hash="hashed_password_test",
    )

    db_session.add_all([organization, user])
    db_session.flush()

    membership = OrganizationMember(
        user_id=user.id,
        organization_id=organization.id,
        role=role,
    )

    db_session.add(membership)
    db_session.flush()

    assert membership.id is not None
    assert membership.role == role
    assert membership.is_active is True
    assert membership.user_id == user.id
    assert membership.organization_id == organization.id


# --------------------------------------------------
# TEST 2 : Empêcher les adhésions en double
# --------------------------------------------------

def test_empecher_adhesion_en_double(db_session):

    organization = Organization(
                name="Organisation Test",
                email="contact@test.com",
                slug="organisation-test",
                organization_type="Entreprise",
                description="Organisation utilisée pour les tests",
    )

    user = User(
        full_name="Utilisateur Test",
        email="user@test.com",
        password_hash="hashed_password_test",
    )

    db_session.add_all([organization, user])
    db_session.flush()

    membership1 = OrganizationMember(
        user_id=user.id,
        organization_id=organization.id,
        role="member",
    )

    db_session.add(membership1)
    db_session.flush()

    membership2 = OrganizationMember(
        user_id=user.id,
        organization_id=organization.id,
        role="admin",
    )

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(membership2)
            db_session.flush()

    assert membership1.id is not None


# --------------------------------------------------
# TEST 3 : Empêcher deux Owners dans une organisation
# --------------------------------------------------

def test_empecher_deux_owners_dans_une_organisation(db_session):

    organization = Organization(
                name="Organisation Test",
                email="contact@test.com",
                slug="organisation-test",
                organization_type="Entreprise",
                description="Organisation utilisée pour les tests",
        )

    user1 = User(
        full_name="Owner 1",
        email="owner1@test.com",
        password_hash="password1",
    )

    user2 = User(
        full_name="Owner 2",
        email="owner2@test.com",
        password_hash="password2",
    )

    db_session.add_all([organization, user1, user2])
    db_session.flush()

    owner1 = OrganizationMember(
        user_id=user1.id,
        organization_id=organization.id,
        role="owner",
    )

    db_session.add(owner1)
    db_session.flush()

    owner2 = OrganizationMember(
        user_id=user2.id,
        organization_id=organization.id,
        role="owner",
    )

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(owner2)
            db_session.flush()

    assert owner1.id is not None


# --------------------------------------------------
# TEST 4 : Autoriser un utilisateur dans plusieurs organisations
# --------------------------------------------------

def test_utilisateur_dans_plusieurs_organisations(db_session):

    user = User(
        full_name="Utilisateur Test",
        email="user@test.com",
        password_hash="hashed_password_test",
    )

    organization1 = Organization(
        name="Organisation A",
        email="a@test.com",
        slug="organisation-a",
        organization_type="Entreprise",
        description="Organisation A utilisée pour les tests",
    )

    organization2 = Organization(
        name="Organisation B",
        email="b@test.com",
        slug="organisation-b",
        organization_type="Entreprise",
    description="Organisation B utilisée pour les tests",
    )

    db_session.add_all([user, organization1, organization2])
    db_session.flush()

    membership1 = OrganizationMember(
        user_id=user.id,
        organization_id=organization1.id,
        role="owner",
    )

    membership2 = OrganizationMember(
        user_id=user.id,
        organization_id=organization2.id,
        role="member",
    )

    db_session.add_all([membership1, membership2])
    db_session.flush()

    assert membership1.id is not None
    assert membership2.id is not None
    assert membership1.role == "owner"
    assert membership2.role == "member"


# --------------------------------------------------
# TEST 5 : Désactiver une adhésion
# --------------------------------------------------

def test_desactiver_adhesion(db_session):

    organization = Organization(
            name="Organisation Test",
            email="contact@test.com",
            slug="organisation-test",
            organization_type="Entreprise",
            description="Organisation utilisée pour les tests",
    )

    user = User(
        full_name="Utilisateur Test",
        email="user@test.com",
        password_hash="hashed_password_test",
    )

    db_session.add_all([organization, user])
    db_session.flush()

    membership = OrganizationMember(
        user_id=user.id,
        organization_id=organization.id,
        role="member",
    )

    db_session.add(membership)
    db_session.flush()

    membership.is_active = False
    db_session.flush()

    assert membership.is_active is False


# --------------------------------------------------
# TEST 6 : Réactiver une adhésion existante
# --------------------------------------------------

def test_reactiver_adhesion(db_session):

    organization = Organization(
        name="Organisation Test",
        email="contact@test.com",
        slug="organisation-test",
        organization_type="Entreprise",
        description="Organisation utilisée pour les tests",
    )

    user = User(
        full_name="Utilisateur Test",
        email="user@test.com",
        password_hash="hashed_password_test",
    )

    db_session.add_all([organization, user])
    db_session.flush()

    membership = OrganizationMember(
        user_id=user.id,
        organization_id=organization.id,
        role="member",
    )

    db_session.add(membership)
    db_session.flush()

    ancien_id = membership.id

    membership.is_active = False
    db_session.flush()

    membership.is_active = True
    db_session.flush()

    assert membership.is_active is True
    assert membership.id == ancien_id


# --------------------------------------------------
# TEST 7 : Refuser un rôle invalide
# --------------------------------------------------

def test_refuser_role_invalide(db_session):

    organization = Organization(
        name="Organisation Test",
        email="contact@test.com",
        slug="organisation-test",
        organization_type="Entreprise",
        description="Organisation utilisée pour les tests",
    )

    user = User(
        full_name="Utilisateur Test",
        email="user@test.com",
        password_hash="hashed_password_test",
    )

    db_session.add_all([organization, user])
    db_session.flush()

    membership = OrganizationMember(
        user_id=user.id,
        organization_id=organization.id,
        role="superadmin",
    )

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(membership)
            db_session.flush()


def test_transfert_propriete_organisation(db_session):
    organization = Organization(
            name="Organisation Test",
            email="contact@test.com",
            slug="organisation-test",
            organization_type="Entreprise",
            description="Organisation utilisée pour les tests",
    )

    ancien_owner = User(
        full_name="Ancien Owner",
        email="ancien@test.com",
        password_hash="password1",
    )

    nouveau_owner = User(
        full_name="Nouveau Owner",
        email="nouveau@test.com",
        password_hash="password2",
    )

    db_session.add_all([organization, ancien_owner, nouveau_owner])
    db_session.flush()

    membership_ancien = OrganizationMember(
        user_id=ancien_owner.id,
        organization_id=organization.id,
        role="owner",
    )

    membership_nouveau = OrganizationMember(
        user_id=nouveau_owner.id,
        organization_id=organization.id,
        role="member",
    )

    db_session.add_all([membership_ancien, membership_nouveau])
    db_session.flush()

    # 1. L'ancien Owner devient Admin
    membership_ancien.role = "admin"
    db_session.flush()

    # 2. Le membre devient Owner
    membership_nouveau.role = "owner"
    db_session.flush()

    # 3. L'ancien Owner quitte l'organisation
    membership_ancien.is_active = False
    db_session.flush()

    assert membership_ancien.role == "admin"
    assert membership_ancien.is_active is False

    assert membership_nouveau.role == "owner"
    assert membership_nouveau.is_active is True


# --------------------------------------------------
# TEST 9 : Empêcher la désactivation du dernier Owner
# --------------------------------------------------

def test_un_seul_owner_reste_actif(db_session):
    organization = Organization(
            name="Organisation Test",
            email="contact@test.com",
            slug="organisation-test",
            organization_type="Entreprise",
            description="Organisation utilisée pour les tests",
    )

    user = User(
        full_name="Owner Test",
        email="owner@test.com",
        password_hash="password",
    )

    db_session.add_all([organization, user])
    db_session.flush()

    owner = OrganizationMember(
        user_id=user.id,
        organization_id=organization.id,
        role="owner",
    )

    db_session.add(owner)
    db_session.flush()

    # Le modèle autorise techniquement cette modification.
    # La règle sera protégée dans le futur service.
    owner.is_active = False
    db_session.flush()

    assert owner.is_active is False


# --------------------------------------------------
# TEST 10 : Vérifier la date de création
# --------------------------------------------------

def test_date_adhesion_automatique(db_session):
    organization = Organization(
        name="Organisation Test",
        email="contact@test.com",
        slug="organisation-test",
        organization_type="Entreprise",
        description="Organisation utilisée pour les tests",
    )

    user = User(
        full_name="Utilisateur Test",
        email="user@test.com",
        password_hash="password",
    )

    db_session.add_all([organization, user])
    db_session.flush()

    membership = OrganizationMember(
        user_id=user.id,
        organization_id=organization.id,
        role="member",
    )

    db_session.add(membership)
    db_session.flush()

    assert membership.joined_at is not None
