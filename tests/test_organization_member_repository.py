
from app.models.organization import Organization
from app.models.user import User
from app.repositories.organization_member_repository import (
    OrganizationMemberRepository
)


def creer_organisation(db_session):
    organization = Organization(
        name="Test Organization",
        email="test@organization.com",
        slug="test-organization",
        organization_type="Enterprise",
        description="Organisation de test"
    )
    db_session.add(organization)
    db_session.flush()
    return organization


def creer_utilisateur(db_session):
    user = User(
        full_name="Test User",
        email="user@test.com",
        password_hash="hashed_password"
    )
    db_session.add(user)
    db_session.flush()
    return user


def test_create_membership(db_session):
    organization = creer_organisation(db_session)
    user = creer_utilisateur(db_session)

    membership = OrganizationMemberRepository.create(
        db_session, user.id, organization.id, "member"
    )

    assert membership.id is not None
    assert membership.user_id == user.id
    assert membership.organization_id == organization.id
    assert membership.role == "member"


def test_get_by_id(db_session):
    organization = creer_organisation(db_session)
    user = creer_utilisateur(db_session)

    membership = OrganizationMemberRepository.create(
        db_session, user.id, organization.id
    )

    result = OrganizationMemberRepository.get_by_id(
        db_session, membership.id
    )

    assert result is not None
    assert result.id == membership.id


def test_get_by_user_and_organization(db_session):
    organization = creer_organisation(db_session)
    user = creer_utilisateur(db_session)

    membership = OrganizationMemberRepository.create(
        db_session, user.id, organization.id
    )

    result = OrganizationMemberRepository.get_by_user_and_organization(
        db_session, user.id, organization.id
    )

    assert result is not None
    assert result.id == membership.id


def test_get_by_organization(db_session):
    organization = creer_organisation(db_session)
    user = creer_utilisateur(db_session)

    OrganizationMemberRepository.create(
        db_session, user.id, organization.id
    )

    result = OrganizationMemberRepository.get_by_organization(
        db_session, organization.id
    )

    assert len(result) == 1
    assert result[0].user_id == user.id


def test_get_by_user(db_session):
    organization = creer_organisation(db_session)
    user = creer_utilisateur(db_session)

    OrganizationMemberRepository.create(
        db_session, user.id, organization.id
    )

    result = OrganizationMemberRepository.get_by_user(
        db_session, user.id
    )

    assert len(result) == 1
    assert result[0].organization_id == organization.id


def test_update_membership(db_session):
    organization = creer_organisation(db_session)
    user = creer_utilisateur(db_session)

    membership = OrganizationMemberRepository.create(
        db_session, user.id, organization.id
    )

    result = OrganizationMemberRepository.update(
        db_session, membership, role="admin"
    )

    assert result.role == "admin"


def test_deactivate_membership(db_session):
    organization = creer_organisation(db_session)
    user = creer_utilisateur(db_session)

    membership = OrganizationMemberRepository.create(
        db_session, user.id, organization.id
    )

    result = OrganizationMemberRepository.deactivate(
        db_session, membership
    )

    assert result.is_active is False
