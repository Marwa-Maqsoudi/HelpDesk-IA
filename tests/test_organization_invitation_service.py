from fastapi import HTTPException

import hashlib
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, call, patch
import pytest
from sqlalchemy import select

from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.organization_invitation import OrganizationInvitation
from app.models.subscription import Plan, Subscription
from app.models.user import User

from app.repositories.organization_member_repository import (
    OrganizationMemberRepository
)
from app.services.organization_invitation_service import (
    OrganizationInvitationService
)
from app.services.mail_dispatch_service import invitation_secret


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


def creer_owner(db_session, organization):
    owner = creer_utilisateur(db_session, "owner@test.com")

    OrganizationMemberRepository.create(
        db_session,
        owner.id,
        organization.id,
        "owner"
    )
    return owner


# ---------------------------------------------------------
# Tests de create_invitation()
# ---------------------------------------------------------

def test_owner_can_create_invitation(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation, token = OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "invite@test.com",
        "member"
    )

    assert invitation.id is not None
    assert invitation.email == "invite@test.com"
    assert invitation.role == "member"
    assert invitation.status == "pending"
    assert invitation.invited_by == owner.id
    assert isinstance(token, str)
    assert len(token) > 20


def test_cannot_create_second_pending_member_invitation(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)
    OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "first-invite@test.com", "member"
    )

    with pytest.raises(HTTPException, match="agent_quota_reached"):
        OrganizationInvitationService.create_invitation(
            db_session, owner.id, organization.id, "second-invite@test.com", "member"
        )


def test_cannot_invite_member_when_active_member_exists(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)
    member = creer_utilisateur(db_session, "member@test.com")
    OrganizationMemberRepository.create(
        db_session, member.id, organization.id, "member"
    )
    db_session.commit()

    with pytest.raises(HTTPException, match="agent_quota_reached"):
        OrganizationInvitationService.create_invitation(
            db_session, owner.id, organization.id, "invite@test.com", "member"
        )


def test_token_is_hashed(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation, token = OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "invite@test.com"
    )

    expected_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    assert invitation.token_hash == expected_hash
    assert invitation.token_hash != token


def test_email_is_normalized(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation, _ = OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "  INVITE@Test.COM  "
    )

    assert invitation.email == "invite@test.com"


def test_invitation_expires_after_seven_days(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    before = datetime.now(timezone.utc)

    invitation, _ = OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "invite@test.com"
    )

    after = datetime.now(timezone.utc)

    assert before + timedelta(days=7) <= invitation.expires_at
    assert invitation.expires_at <= after + timedelta(days=7)


def test_admin_cannot_create_invitation(db_session):
    organization = creer_organisation(db_session)
    admin = creer_utilisateur(db_session, "admin@test.com")

    OrganizationMemberRepository.create(
        db_session, admin.id, organization.id, "admin"
    )

    with pytest.raises(PermissionError):
        OrganizationInvitationService.create_invitation(
            db_session,
            admin.id,
            organization.id,
            "invite@test.com"
        )


def test_member_cannot_create_invitation(db_session):
    organization = creer_organisation(db_session)
    member = creer_utilisateur(db_session, "member@test.com")

    OrganizationMemberRepository.create(
        db_session, member.id, organization.id, "member"
    )

    with pytest.raises(PermissionError):
        OrganizationInvitationService.create_invitation(
            db_session,
            member.id,
            organization.id,
            "invite@test.com"
        )


def test_can_invite_registered_user(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)
    user = creer_utilisateur(db_session, "registered@test.com")

    _, token = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "registered@test.com"
    )
    membership = OrganizationInvitationService.accept_invitation(db_session, user.id, token)

    assert membership.user_id == user.id
    assert membership.organization_id == organization.id


def test_cannot_create_duplicate_pending_invitation(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "invite@test.com"
    )

    with pytest.raises(ValueError):
        OrganizationInvitationService.create_invitation(
            db_session,
            owner.id,
            organization.id,
            "invite@test.com"
        )


def test_expired_invitation_can_be_replaced(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    old_invitation, _ = OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "invite@test.com"
    )

    old_invitation.expires_at = datetime.now(
        timezone.utc
    ) - timedelta(days=1)

    db_session.commit()

    new_invitation, new_token = (
        OrganizationInvitationService.create_invitation(
            db_session,
            owner.id,
            organization.id,
            "invite@test.com"
        )
    )

    db_session.refresh(old_invitation)

    assert old_invitation.status == "expired"
    assert new_invitation.status == "pending"
    assert new_invitation.id != old_invitation.id
    assert len(new_token) > 20


def test_invalid_invitation_role(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    with pytest.raises(ValueError):
        OrganizationInvitationService.create_invitation(
            db_session,
            owner.id,
            organization.id,
            "invite@test.com",
            "owner"
        )
        
        

# ---------------------------------------------------------
# Tests de accept_invitation()
# ---------------------------------------------------------

def test_accept_invitation_success(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation, token = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invite@test.com"
    )

    invited_user = creer_utilisateur(db_session, "invite@test.com")
    db_session.commit()

    membership = OrganizationInvitationService.accept_invitation(
        db_session, invited_user.id, token
    )

    assert membership is not None
    assert membership.user_id == invited_user.id
    assert membership.organization_id == organization.id
    assert membership.role == "member"
    assert membership.is_active is True

    db_session.refresh(invitation)
    assert invitation.status == "accepted"
    assert invitation.accepted_at is not None


def test_accept_invitation_with_admin_role(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    _, token = OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "invite@test.com",
        "admin"
    )

    invited_user = creer_utilisateur(db_session, "invite@test.com")
    db_session.commit()

    membership = OrganizationInvitationService.accept_invitation(
        db_session, invited_user.id, token
    )

    assert membership.role == "admin"


def test_cannot_accept_invalid_token(db_session):
    user = creer_utilisateur(db_session, "user@test.com")
    db_session.commit()

    with pytest.raises(ValueError):
        OrganizationInvitationService.accept_invitation(
            db_session, user.id, "invalid-token"
        )


def test_cannot_accept_invitation_twice(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    _, token = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invite@test.com"
    )

    invited_user = creer_utilisateur(db_session, "invite@test.com")
    db_session.commit()

    OrganizationInvitationService.accept_invitation(
        db_session, invited_user.id, token
    )

    with pytest.raises(ValueError):
        OrganizationInvitationService.accept_invitation(
            db_session, invited_user.id, token
        )


def test_cannot_accept_invitation_with_wrong_email(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    _, token = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invite@test.com"
    )

    wrong_user = creer_utilisateur(db_session, "other@test.com")
    db_session.commit()

    with pytest.raises(PermissionError):
        OrganizationInvitationService.accept_invitation(
            db_session, wrong_user.id, token
        )


def test_expired_invitation_cannot_be_accepted(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation, token = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invite@test.com"
    )

    invited_user = creer_utilisateur(db_session, "invite@test.com")

    invitation.expires_at = (
        datetime.now(timezone.utc) - timedelta(days=1)
    )
    db_session.commit()

    result = OrganizationInvitationService.accept_invitation(
        db_session, invited_user.id, token
    )

    assert result is None

    db_session.refresh(invitation)
    assert invitation.status == "expired"


def test_accept_invitation_reactivates_membership(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation, token = OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "invite@test.com",
        "admin"
    )

    invited_user = creer_utilisateur(db_session, "invite@test.com")

    old_membership = OrganizationMemberRepository.create(
        db_session,
        invited_user.id,
        organization.id,
        "member"
    )

    old_membership.is_active = False
    db_session.commit()

    membership = OrganizationInvitationService.accept_invitation(
        db_session, invited_user.id, token
    )

    assert membership.id == old_membership.id
    assert membership.is_active is True
    assert membership.role == "admin"

    db_session.refresh(invitation)
    assert invitation.status == "accepted"


def test_cannot_accept_if_already_active_member(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    _, token = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invite@test.com"
    )

    invited_user = creer_utilisateur(db_session, "invite@test.com")

    OrganizationMemberRepository.create(
        db_session,
        invited_user.id,
        organization.id,
        "member"
    )
    db_session.commit()

    with pytest.raises(ValueError):
        OrganizationInvitationService.accept_invitation(
            db_session, invited_user.id, token
        )


def test_cannot_accept_member_invitation_when_place_is_occupied(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)
    invitation, token = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invited@test.com", "member"
    )
    invited_user = creer_utilisateur(db_session, "invited@test.com")
    active_member = creer_utilisateur(db_session, "active-member@test.com")
    OrganizationMemberRepository.create(
        db_session, active_member.id, organization.id, "member"
    )
    db_session.commit()

    with pytest.raises(HTTPException, match="agent_quota_reached"):
        OrganizationInvitationService.accept_invitation(
            db_session, invited_user.id, token
        )

    db_session.refresh(invitation)
    assert invitation.status == "pending"


def test_cannot_reactivate_member_invitation_when_place_is_occupied(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)
    invitation, token = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invited@test.com", "member"
    )
    invited_user = creer_utilisateur(db_session, "invited@test.com")
    old_membership = OrganizationMemberRepository.create(
        db_session, invited_user.id, organization.id, "member"
    )
    old_membership.is_active = False
    active_member = creer_utilisateur(db_session, "active-member@test.com")
    OrganizationMemberRepository.create(
        db_session, active_member.id, organization.id, "member"
    )
    db_session.commit()

    with pytest.raises(HTTPException, match="agent_quota_reached"):
        OrganizationInvitationService.accept_invitation(
            db_session, invited_user.id, token
        )

    db_session.refresh(old_membership)
    assert old_membership.is_active is False


# ---------------------------------------------------------
# Tests de revoke_invitation()
# ---------------------------------------------------------

def test_owner_can_revoke_invitation(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation, _ = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invite@test.com"
    )

    result = OrganizationInvitationService.revoke_invitation(
        db_session,
        owner.id,
        organization.id,
        invitation.id
    )

    assert result.status == "revoked"


def test_admin_cannot_revoke_invitation(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    admin = creer_utilisateur(db_session, "admin@test.com")

    OrganizationMemberRepository.create(
        db_session, admin.id, organization.id, "admin"
    )

    invitation, _ = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invite@test.com"
    )

    with pytest.raises(PermissionError):
        OrganizationInvitationService.revoke_invitation(
            db_session,
            admin.id,
            organization.id,
            invitation.id
        )


def test_cannot_revoke_accepted_invitation(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation, token = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invite@test.com"
    )

    invited_user = creer_utilisateur(db_session, "invite@test.com")
    db_session.commit()

    OrganizationInvitationService.accept_invitation(
        db_session, invited_user.id, token
    )

    with pytest.raises(ValueError):
        OrganizationInvitationService.revoke_invitation(
            db_session,
            owner.id,
            organization.id,
            invitation.id
        )


def test_cannot_revoke_twice(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation, _ = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invite@test.com"
    )

    OrganizationInvitationService.revoke_invitation(
        db_session,
        owner.id,
        organization.id,
        invitation.id
    )

    with pytest.raises(ValueError):
        OrganizationInvitationService.revoke_invitation(
            db_session,
            owner.id,
            organization.id,
            invitation.id
        )


def test_revoked_invitation_cannot_be_accepted(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation, token = OrganizationInvitationService.create_invitation(
        db_session, owner.id, organization.id, "invite@test.com"
    )

    invited_user = creer_utilisateur(db_session, "invite@test.com")
    db_session.commit()

    OrganizationInvitationService.revoke_invitation(
        db_session,
        owner.id,
        organization.id,
        invitation.id
    )

    with pytest.raises(ValueError):
        OrganizationInvitationService.accept_invitation(
            db_session,
            invited_user.id,
            token
        )


# ---------------------------------------------------------
# Tests de get_invitations()
# ---------------------------------------------------------

def test_owner_can_get_invitations(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    invitation1, _ = OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "invite1@test.com"
    )

    invitation2, _ = OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "invite2@test.com",
        "admin",
    )

    result = OrganizationInvitationService.get_invitations(
        db_session,
        owner.id,
        organization.id
    )

    assert len(result) == 2
    assert {item.id for item in result} == {
        invitation1.id,
        invitation2.id
    }


def test_admin_can_get_invitations(db_session):
    organization = creer_organisation(db_session)
    owner = creer_owner(db_session, organization)

    admin = creer_utilisateur(db_session, "admin@test.com")

    OrganizationMemberRepository.create(
        db_session,
        admin.id,
        organization.id,
        "admin"
    )

    OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization.id,
        "invite@test.com"
    )

    result = OrganizationInvitationService.get_invitations(
        db_session,
        admin.id,
        organization.id
    )

    assert len(result) == 1


def test_member_cannot_get_invitations(db_session):
    organization = creer_organisation(db_session)

    member = creer_utilisateur(db_session, "member@test.com")

    OrganizationMemberRepository.create(
        db_session,
        member.id,
        organization.id,
        "member"
    )

    db_session.commit()

    with pytest.raises(PermissionError):
        OrganizationInvitationService.get_invitations(
            db_session,
            member.id,
            organization.id
        )


def test_non_member_cannot_get_invitations(db_session):
    organization = creer_organisation(db_session)

    user = creer_utilisateur(db_session, "outsider@test.com")
    db_session.commit()

    with pytest.raises(PermissionError):
        OrganizationInvitationService.get_invitations(
            db_session,
            user.id,
            organization.id
        )


def test_inactive_admin_cannot_get_invitations(db_session):
    organization = creer_organisation(db_session)

    admin = creer_utilisateur(db_session, "admin@test.com")

    membership = OrganizationMemberRepository.create(
        db_session,
        admin.id,
        organization.id,
        "admin"
    )

    membership.is_active = False
    db_session.commit()

    with pytest.raises(PermissionError):
        OrganizationInvitationService.get_invitations(
            db_session,
            admin.id,
            organization.id
        )


def test_invitations_are_isolated_by_organization(db_session):
    organization1 = creer_organisation(db_session)

    owner = creer_owner(db_session, organization1)

    invitation, _ = OrganizationInvitationService.create_invitation(
        db_session,
        owner.id,
        organization1.id,
        "invite@test.com"
    )

    # Créer une deuxième organisation
    organization2 = Organization(
        name="Second Organization",
        email="second@organization.com",
        slug="second-organization",
        organization_type="Enterprise",
        description="Deuxième organisation de test"
    )

    db_session.add(organization2)
    db_session.flush()

    OrganizationMemberRepository.create(
        db_session,
        owner.id,
        organization2.id,
        "owner"
    )

    db_session.commit()

    result = OrganizationInvitationService.get_invitations(
        db_session,
        owner.id,
        organization2.id
    )

    assert result == []

#----------------------------------------
#L'Owner peut renvoyer une invitation
#----------------------------------------
def configure_resend_session(db, organization, current_user):
    rows = {
        Organization: organization,
        User: current_user,
        Subscription: Subscription(plan_code="free", agent_selection_required=False),
        Plan: Plan(agents=1),
    }
    db.get.side_effect = lambda model, *_args, **_kwargs: rows[model]
    db.scalars.return_value = []
    db.scalar.return_value = 0


def test_resend_invitation_owner_success():
    db = MagicMock()

    organization = MagicMock()
    organization.is_active = True

    current_user = MagicMock()
    current_user.is_active = True

    membership = MagicMock()
    membership.is_active = True
    membership.role = "owner"
    membership.quota_suspended = False

    invitation = MagicMock()
    invitation.id = 10
    invitation.organization_id = 1
    invitation.email = "invite@example.com"
    invitation.role = "member"
    invitation.status = "pending"
    invitation.token_hash = "old-token-hash"
    invitation.last_sent_at = None

    # Premier execute() : organisation
    # Deuxième execute() : invitation
    db.execute.side_effect = [
        MagicMock(
            scalar_one_or_none=lambda: organization
        ),
        MagicMock(
            scalar_one_or_none=lambda: invitation
        ),
    ]

    configure_resend_session(db, organization, current_user)
    nonce = "resend-test-nonce"

    with patch(
        "app.services.organization_invitation_service."
        "OrganizationMemberRepository.get_by_user_and_organization",
        return_value=membership,
    ), patch(
        "app.services.mail_dispatch_service.secrets.token_urlsafe",
        return_value=nonce,
    ) as generate_nonce, patch(
        "app.services.organization_invitation_service.queue_mail",
    ) as queue_mail, patch(
        "app.services.organization_invitation_service.notify_roles",
    ), patch(
        "app.services.organization_invitation_service."
        "OrganizationInvitationRepository.get_pending_by_email_and_organization",
        return_value=invitation,
    ):
        result, token = (
            OrganizationInvitationService.resend_invitation(
                db=db,
                current_user_id=1,
                organization_id=1,
                invitation_id=10,
            )
        )

    assert result is invitation
    expected_token = invitation_secret(nonce)
    assert token == expected_token
    assert token != nonce

    expected_hash = hashlib.sha256(
        expected_token.encode("utf-8")
    ).hexdigest()

    assert invitation.token_hash == expected_hash
    assert invitation.status == "pending"
    assert invitation.expires_at > datetime.now(timezone.utc)

    generate_nonce.assert_called_once_with(32)
    queue_mail.assert_called_once_with(db, "invitation", invitation.id, invitation.email, nonce=nonce)
    db.commit.assert_called_once()
    assert db.refresh.call_args_list == [call(membership), call(invitation)]
    db.rollback.assert_not_called()

#--------------------------------------------
#L'Admin ne peut pas renvoyer une invitation
#--------------------------------------------
def test_resend_invitation_admin_forbidden():
    db = MagicMock()

    organization = MagicMock()
    organization.is_active = True

    current_user = MagicMock()
    current_user.is_active = True

    membership = MagicMock()
    membership.is_active = True
    membership.role = "admin"

    db.execute.return_value.scalar_one_or_none.return_value = (
        organization
    )
    db.get.return_value = current_user

    with patch(
        "app.services.organization_invitation_service."
        "OrganizationMemberRepository.get_by_user_and_organization",
        return_value=membership,
    ):
        with pytest.raises(
            PermissionError,
            match="Seul l'Owner",
        ):
            OrganizationInvitationService.resend_invitation(
                db=db,
                current_user_id=2,
                organization_id=1,
                invitation_id=10,
            )

    db.commit.assert_not_called()
    db.rollback.assert_called_once()


def test_resend_expired_invitation_duplicate_pending():
    db = MagicMock()

    organization = MagicMock()
    organization.is_active = True

    current_user = MagicMock()
    current_user.is_active = True

    membership = MagicMock()
    membership.is_active = True
    membership.role = "owner"
    membership.quota_suspended = False

    old_invitation = MagicMock()
    old_invitation.id = 10
    old_invitation.organization_id = 1
    old_invitation.email = "invite@example.com"
    old_invitation.status = "expired"

    new_invitation = MagicMock()
    new_invitation.id = 11
    new_invitation.status = "pending"

    db.execute.side_effect = [
        MagicMock(
            scalar_one_or_none=lambda: organization
        ),
        MagicMock(
            scalar_one_or_none=lambda: old_invitation
        ),
    ]

    configure_resend_session(db, organization, current_user)

    with patch(
        "app.services.organization_invitation_service."
        "OrganizationMemberRepository.get_by_user_and_organization",
        return_value=membership,
    ), patch(
        "app.services.organization_invitation_service."
        "OrganizationInvitationRepository.get_pending_by_email_and_organization",
        return_value=new_invitation,
    ), patch(
        "app.services.organization_invitation_service.new_invitation_secret",
    ) as mock_token:
        with pytest.raises(
            ValueError,
            match="Une autre invitation est déjà en attente",
        ):
            OrganizationInvitationService.resend_invitation(
                db=db,
                current_user_id=1,
                organization_id=1,
                invitation_id=10,
            )

    assert old_invitation.status == "expired"
    mock_token.assert_not_called()
    db.commit.assert_not_called()
    db.rollback.assert_called_once()


@pytest.mark.parametrize("invitation_status", [
    "accepted",
    "revoked",
])
def test_resend_invitation_invalid_status(invitation_status):
    db = MagicMock()

    organization = MagicMock()
    organization.is_active = True

    current_user = MagicMock()
    current_user.is_active = True

    membership = MagicMock()
    membership.is_active = True
    membership.role = "owner"
    membership.quota_suspended = False

    invitation = MagicMock()
    invitation.id = 10
    invitation.organization_id = 1
    invitation.status = invitation_status

    db.execute.side_effect = [
        MagicMock(
            scalar_one_or_none=lambda: organization
        ),
        MagicMock(
            scalar_one_or_none=lambda: invitation
        ),
    ]

    configure_resend_session(db, organization, current_user)

    with patch(
        "app.services.organization_invitation_service."
        "OrganizationMemberRepository.get_by_user_and_organization",
        return_value=membership,
    ), patch(
        "app.services.organization_invitation_service."
        "new_invitation_secret",
    ) as mock_token:

        with pytest.raises(
            ValueError,
            match="Cette invitation ne peut pas être renvoyée",
        ):
            OrganizationInvitationService.resend_invitation(
                db=db,
                current_user_id=1,
                organization_id=1,
                invitation_id=10,
            )

    mock_token.assert_not_called()
    db.commit.assert_not_called()
    db.rollback.assert_called_once()


def test_resend_invitation_cooldown():
    db = MagicMock()

    organization = MagicMock()
    organization.is_active = True

    current_user = MagicMock()
    current_user.is_active = True

    membership = MagicMock()
    membership.is_active = True
    membership.role = "owner"
    membership.quota_suspended = False

    invitation = MagicMock()
    invitation.id = 10
    invitation.organization_id = 1
    invitation.email = "invite@example.com"
    invitation.status = "pending"

    # Dernier renvoi effectué il y a 30 secondes
    invitation.last_sent_at = (
        datetime.now(timezone.utc) - timedelta(seconds=30)
    )

    db.execute.side_effect = [
        MagicMock(
            scalar_one_or_none=lambda: organization
        ),
        MagicMock(
            scalar_one_or_none=lambda: invitation
        ),
    ]

    configure_resend_session(db, organization, current_user)

    with patch(
        "app.services.organization_invitation_service."
        "OrganizationMemberRepository.get_by_user_and_organization",
        return_value=membership,
    ), patch(
        "app.services.organization_invitation_service."
        "OrganizationInvitationRepository.get_pending_by_email_and_organization",
        return_value=invitation,
    ), patch(
        "app.services.organization_invitation_service."
        "new_invitation_secret",
    ) as mock_token:

        with pytest.raises(
            ValueError,
            match="Veuillez attendre 60 secondes",
        ):
            OrganizationInvitationService.resend_invitation(
                db=db,
                current_user_id=1,
                organization_id=1,
                invitation_id=10,
            )

    # Aucun nouveau token ne doit être généré
    mock_token.assert_not_called()

    # Aucune modification enregistrée
    db.commit.assert_not_called()
    db.rollback.assert_called_once()
