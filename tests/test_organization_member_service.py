from fastapi import HTTPException

import pytest
from sqlalchemy import select

from app.models.administration import AuditEvent
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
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
    membership = OrganizationMember(
        user_id=user_id,
        organization_id=organization_id,
        role=role,
        is_active=is_active,
    )
    db_session.add(membership)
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


def test_owner_cannot_add_second_active_member(db_session):
    organization = creer_organisation(db_session)
    owner = creer_utilisateur(db_session, "owner@test.com")
    first_member = creer_utilisateur(db_session, "first-member@test.com")
    second_member = creer_utilisateur(db_session, "second-member@test.com")
    creer_adhesion(db_session, owner.id, organization.id, "owner")
    creer_adhesion(db_session, first_member.id, organization.id, "member")
    db_session.commit()

    with pytest.raises(HTTPException, match="agent_quota_reached"):
        OrganizationMemberService.add_member(
            db_session, owner.id, organization.id, second_member.id, "member"
        )

    active_members = db_session.query(OrganizationMember).filter_by(
        organization_id=organization.id, role="member", is_active=True
    ).all()
    assert [membership.user_id for membership in active_members] == [first_member.id]


def test_inactive_global_member_does_not_use_an_operational_place(db_session):
    organization = creer_organisation(db_session)
    owner = creer_utilisateur(db_session, "owner@test.com")
    inactive_user = creer_utilisateur(db_session, "inactive-member@test.com")
    replacement = creer_utilisateur(db_session, "replacement@test.com")
    inactive_user.is_active = False
    creer_adhesion(db_session, owner.id, organization.id, "owner")
    membership = creer_adhesion(db_session, inactive_user.id, organization.id, "member")

    created = OrganizationMemberService.add_member(
        db_session, owner.id, organization.id, replacement.id, "member"
    )
    assert created.user_id == replacement.id
    assert created.quota_suspended is False
    assert membership.is_active is True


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


def test_cannot_reactivate_member_when_another_member_is_active(db_session):
    organization = creer_organisation(db_session)
    owner = creer_utilisateur(db_session, "owner@test.com")
    old_member = creer_utilisateur(db_session, "old-member@test.com")
    active_member = creer_utilisateur(db_session, "active-member@test.com")
    creer_adhesion(db_session, owner.id, organization.id, "owner")
    old_membership = creer_adhesion(
        db_session, old_member.id, organization.id, "member", is_active=False
    )
    active_membership = creer_adhesion(
        db_session, active_member.id, organization.id, "member"
    )
    db_session.commit()

    with pytest.raises(HTTPException, match="agent_quota_reached"):
        OrganizationMemberService.add_member(
            db_session, owner.id, organization.id, old_member.id, "member"
        )

    assert old_membership.is_active is False
    assert active_membership.is_active is True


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
    assert db_session.query(OrganizationMember).filter_by(
        organization_id=organization.id,
        role="member",
        is_active=True,
    ).count() == 0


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


def test_admin_cannot_deactivate_another_admin(db_session):
    from app.services.subscription_service import SubscriptionService

    organization = creer_organisation(db_session)
    owner = creer_utilisateur(db_session, "billing-owner@test.com")
    creer_adhesion(db_session, owner.id, organization.id, "owner")
    SubscriptionService(db_session, organization.id).pay(owner.id, "upgrade", "success", "admin-permission")
    admin = creer_utilisateur(db_session, "admin@test.com")
    other_admin = creer_utilisateur(db_session, "other-admin@test.com")

    creer_adhesion(db_session, admin.id, organization.id, "admin")
    target_membership = creer_adhesion(
        db_session, other_admin.id, organization.id, "admin"
    )
    db_session.commit()

    with pytest.raises(PermissionError, match="autre Admin"):
        OrganizationMemberService.deactivate_member(
            db_session, admin.id, organization.id, other_admin.id
        )

    db_session.refresh(target_membership)
    assert target_membership.is_active is True


def test_owner_can_deactivate_admin(db_session):
    organization = creer_organisation(db_session)
    owner = creer_utilisateur(db_session, "owner@test.com")
    admin = creer_utilisateur(db_session, "admin@test.com")

    creer_adhesion(db_session, owner.id, organization.id, "owner")
    admin_membership = creer_adhesion(
        db_session, admin.id, organization.id, "admin"
    )

    result = OrganizationMemberService.deactivate_member(
        db_session, owner.id, organization.id, admin.id
    )

    assert result.id == admin_membership.id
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
    assert db_session.query(OrganizationMember).filter_by(
        organization_id=organization.id,
        role="member",
        is_active=True,
    ).count() == 0

    audit = db_session.scalars(select(AuditEvent).where(
        AuditEvent.organization_id == organization.id,
        AuditEvent.action == "ownership_transferred",
    )).one()
    assert audit.actor_type == "user"
    assert audit.actor_id == old_owner.id
    assert audit.resource_id == new_membership.id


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


def test_owner_cannot_promote_admin_when_member_slot_is_occupied(db_session):
    organization = creer_organisation(db_session)
    owner = creer_utilisateur(db_session, "owner@test.com")
    admin = creer_utilisateur(db_session, "admin@test.com")
    member = creer_utilisateur(db_session, "member@test.com")
    creer_adhesion(db_session, owner.id, organization.id, "owner")
    admin_membership = creer_adhesion(
        db_session, admin.id, organization.id, "admin"
    )
    creer_adhesion(db_session, member.id, organization.id, "member")
    db_session.commit()

    with pytest.raises(HTTPException, match="agent_quota_reached"):
        OrganizationMemberService.update_member_role(
            db_session, owner.id, organization.id, admin.id, "member"
        )

    assert admin_membership.role == "admin"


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

