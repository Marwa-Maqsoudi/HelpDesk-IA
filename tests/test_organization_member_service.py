
import pytest

from app.models.organization import Organization
from app.models.user import User

from app.repositories.organization_member_repository import (
    OrganizationMemberRepository
)

from app.services.organization_member_service import (
    OrganizationMemberService
)


# ---------------------------------------------------------
# Fonctions auxiliaires
# ---------------------------------------------------------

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


def creer_utilisateur(db_session, email):
    user = User(
        full_name="Test User",
        email=email,
        password_hash="hashed_password"
    )

    db_session.add(user)
    db_session.flush()

    return user


def creer_adhesion(
    db_session,
    user_id,
    organization_id,
    role="member",
    is_active=True
):
    membership = OrganizationMemberRepository.create(
        db_session,
        user_id,
        organization_id,
        role
    )

    membership.is_active = is_active
    db_session.flush()

    return membership


# ---------------------------------------------------------
# Tests de add_member()
# ---------------------------------------------------------

def test_owner_add_member(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    new_user = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    result = OrganizationMemberService.add_member(
        db_session,
        owner.id,
        organization.id,
        new_user.id,
        "member"
    )

    assert result.user_id == new_user.id
    assert result.organization_id == organization.id
    assert result.role == "member"
    assert result.is_active is True


def test_owner_add_admin(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    new_user = creer_utilisateur(db_session, "admin@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    result = OrganizationMemberService.add_member(
        db_session,
        owner.id,
        organization.id,
        new_user.id,
        "admin"
    )

    assert result.role == "admin"
    assert result.is_active is True


def test_admin_add_member(db_session):
    organization = creer_organisation(db_session)

    admin = creer_utilisateur(db_session, "admin@test.com")
    new_user = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, admin.id, organization.id, "admin"
    )

    result = OrganizationMemberService.add_member(
        db_session,
        admin.id,
        organization.id,
        new_user.id,
        "member"
    )

    assert result.role == "member"


def test_admin_cannot_add_another_admin(db_session):
    organization = creer_organisation(db_session)

    admin = creer_utilisateur(db_session, "admin@test.com")
    new_user = creer_utilisateur(db_session, "newadmin@test.com")

    creer_adhesion(
        db_session, admin.id, organization.id, "admin"
    )

    with pytest.raises(PermissionError):
        OrganizationMemberService.add_member(
            db_session,
            admin.id,
            organization.id,
            new_user.id,
            "admin"
        )


def test_member_cannot_add_member(db_session):
    organization = creer_organisation(db_session)

    member = creer_utilisateur(db_session, "member@test.com")
    new_user = creer_utilisateur(db_session, "new@test.com")

    creer_adhesion(
        db_session, member.id, organization.id, "member"
    )

    with pytest.raises(PermissionError):
        OrganizationMemberService.add_member(
            db_session,
            member.id,
            organization.id,
            new_user.id
        )


def test_add_nonexistent_user(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    with pytest.raises(ValueError):
        OrganizationMemberService.add_member(
            db_session,
            owner.id,
            organization.id,
            999999,
            "member"
        )


def test_add_member_already_active(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    creer_adhesion(
        db_session, member.id, organization.id, "member"
    )

    with pytest.raises(ValueError):
        OrganizationMemberService.add_member(
            db_session,
            owner.id,
            organization.id,
            member.id,
            "member"
        )


def test_reactivate_inactive_membership(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    old_membership = creer_adhesion(
        db_session,
        member.id,
        organization.id,
        "member",
        is_active=False
    )

    result = OrganizationMemberService.add_member(
        db_session,
        owner.id,
        organization.id,
        member.id,
        "admin"
    )

    assert result.id == old_membership.id
    assert result.is_active is True
    assert result.role == "admin"


def test_user_cannot_add_themselves(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    with pytest.raises(ValueError):
        OrganizationMemberService.add_member(
            db_session,
            owner.id,
            organization.id,
            owner.id,
            "member"
        )


# ---------------------------------------------------------
# Tests de get_members()
# ---------------------------------------------------------

def test_get_members_returns_only_active_members(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    member1 = creer_utilisateur(db_session, "member1@test.com")
    member2 = creer_utilisateur(db_session, "member2@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )
    creer_adhesion(
        db_session, member1.id, organization.id, "member"
    )
    creer_adhesion(
        db_session,
        member2.id,
        organization.id,
        "member",
        is_active=False
    )

    result = OrganizationMemberService.get_members(
        db_session, owner.id, organization.id
    )

    assert len(result) == 2
    assert all(member.is_active for member in result)


def test_non_member_cannot_get_members(db_session):
    organization = creer_organisation(db_session)

    user = creer_utilisateur(db_session, "user@test.com")

    with pytest.raises(PermissionError):
        OrganizationMemberService.get_members(
            db_session, user.id, organization.id
        )


# ---------------------------------------------------------
# Tests de get_membership()
# ---------------------------------------------------------

def test_get_membership_success(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    target = creer_adhesion(
        db_session, member.id, organization.id, "member"
    )

    result = OrganizationMemberService.get_membership(
        db_session,
        owner.id,
        organization.id,
        member.id
    )

    assert result.id == target.id
    assert result.user_id == member.id


def test_get_membership_rejects_inactive_target(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    creer_adhesion(
        db_session,
        member.id,
        organization.id,
        "member",
        is_active=False
    )

    with pytest.raises(ValueError):
        OrganizationMemberService.get_membership(
            db_session,
            owner.id,
            organization.id,
            member.id
        )


# ---------------------------------------------------------
# Tests de deactivate_member()
# ---------------------------------------------------------

def test_owner_can_deactivate_member(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    membership = creer_adhesion(
        db_session, member.id, organization.id, "member"
    )

    result = OrganizationMemberService.deactivate_member(
        db_session, owner.id, organization.id, member.id
    )

    assert result.id == membership.id
    assert result.is_active is False


def test_admin_can_deactivate_member(db_session):
    organization = creer_organisation(db_session)

    admin = creer_utilisateur(db_session, "admin@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, admin.id, organization.id, "admin"
    )

    creer_adhesion(
        db_session, member.id, organization.id, "member"
    )

    result = OrganizationMemberService.deactivate_member(
        db_session, admin.id, organization.id, member.id
    )

    assert result.is_active is False



def test_cannot_deactivate_owner(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    admin = creer_utilisateur(db_session, "admin@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    creer_adhesion(
        db_session, admin.id, organization.id, "admin"
    )

    # Conserver les données de préparation du test
    # dans le savepoint de la session
    db_session.commit()

    # Vérifier qu'on ne peut pas désactiver l'Owner
    with pytest.raises(ValueError):
        OrganizationMemberService.deactivate_member(
            db_session,
            admin.id,
            organization.id,
            owner.id
        )

    # Vérifier que l'Owner existe toujours et reste actif
    membership = (
        OrganizationMemberRepository
        .get_by_user_and_organization(
            db_session, owner.id, organization.id
        )
    )

    assert membership is not None
    assert membership.is_active is True
    assert membership.role == "owner"



# ---------------------------------------------------------
# Tests de transfer_ownership()
# ---------------------------------------------------------

def test_transfer_ownership_success(db_session):
    organization = creer_organisation(db_session)

    old_owner = creer_utilisateur(db_session, "owner@test.com")
    new_owner = creer_utilisateur(db_session, "newowner@test.com")

    old_membership = creer_adhesion(
        db_session, old_owner.id, organization.id, "owner"
    )

    new_membership = creer_adhesion(
        db_session, new_owner.id, organization.id, "member"
    )

    old_result, new_result = (
        OrganizationMemberService.transfer_ownership(
            db_session,
            old_owner.id,
            organization.id,
            new_owner.id
        )
    )

    assert old_result.id == old_membership.id
    assert old_result.role == "admin"

    assert new_result.id == new_membership.id
    assert new_result.role == "owner"

    assert old_result.is_active is True
    assert new_result.is_active is True


def test_non_owner_cannot_transfer_ownership(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    admin = creer_utilisateur(db_session, "admin@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    creer_adhesion(
        db_session, admin.id, organization.id, "admin"
    )

    creer_adhesion(
        db_session, member.id, organization.id, "member"
    )

    with pytest.raises(PermissionError):
        OrganizationMemberService.transfer_ownership(
            db_session,
            admin.id,
            organization.id,
            member.id
        )


def test_cannot_transfer_ownership_to_inactive_member(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    creer_adhesion(
        db_session,
        member.id,
        organization.id,
        "member",
        is_active=False
    )

    with pytest.raises(ValueError):
        OrganizationMemberService.transfer_ownership(
            db_session,
            owner.id,
            organization.id,
            member.id
        )



# ---------------------------------------------------------
# Tests de update_member_role()
# ---------------------------------------------------------

def test_owner_can_update_member_role(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    membership = creer_adhesion(
        db_session, member.id, organization.id, "member"
    )

    result = OrganizationMemberService.update_member_role(
        db_session,
        owner.id,
        organization.id,
        member.id,
        "admin"
    )

    assert result.id == membership.id
    assert result.role == "admin"


def test_admin_cannot_update_member_role(db_session):
    organization = creer_organisation(db_session)

    admin = creer_utilisateur(db_session, "admin@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, admin.id, organization.id, "admin"
    )

    creer_adhesion(
        db_session, member.id, organization.id, "member"
    )

    with pytest.raises(PermissionError):
        OrganizationMemberService.update_member_role(
            db_session,
            admin.id,
            organization.id,
            member.id,
            "admin"
        )


def test_owner_cannot_update_own_role(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    with pytest.raises(ValueError):
        OrganizationMemberService.update_member_role(
            db_session,
            owner.id,
            organization.id,
            owner.id,
            "member"
        )


def test_cannot_assign_owner_role_with_update(db_session):
    organization = creer_organisation(db_session)

    owner = creer_utilisateur(db_session, "owner@test.com")
    member = creer_utilisateur(db_session, "member@test.com")

    creer_adhesion(
        db_session, owner.id, organization.id, "owner"
    )

    creer_adhesion(
        db_session, member.id, organization.id, "member"
    )

    with pytest.raises(ValueError):
        OrganizationMemberService.update_member_role(
            db_session,
            owner.id,
            organization.id,
            member.id,
            "owner"
        )

