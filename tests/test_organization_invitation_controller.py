
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import smtplib

from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.controllers.user_controller import get_current_user
from app.services.organization_invitation_service import (
    OrganizationInvitationService,
)
from app.services.email_service import EmailService


client = TestClient(app)

#Refuser une invitation sans authentification:
#un utilisateur non connecté ne doit pas pouvoir inviter quelqu'un dans une organisation
def test_create_invitation_without_authentication():
    response = client.post(
        "/organizations/1/invitations",
        json={
            "email": "invite@example.com",
            "role": "member",
        },
    )

    assert response.status_code == 401

#L'Owner peut créer une invitation
#Ce test vérifie que le Controller appelle correctement le Service et ne renvoie pas le token secret dans la réponse HTTP
def test_owner_can_create_invitation():
    fake_actor = type("FakeUser", (), {"id": 1})()

    fake_db = Mock()
    fake_db.get.return_value.name = "Entreprise Demo"

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    now = datetime.now(timezone.utc)

    invitation = {
        "id": 10,
        "organization_id": 1,
        "email": "invite@example.com",
        "role": "member",
        "status": "pending",
        "invited_by": 1,
        "created_at": now,
        "expires_at": now + timedelta(days=7),
        "accepted_at": None,
    }

    try:
        with patch.object(
            OrganizationInvitationService,
            "create_invitation",
            return_value=(invitation, "secret-token"),
        ) as mock_create, patch.object(
            EmailService,
            "send_invitation_email",
        ) as mock_email:

            response = client.post(
                "/organizations/1/invitations",
                json={
                    "email": "invite@example.com",
                    "role": "member",
                },
            )

        # Vérifier la réponse HTTP
        assert response.status_code == 201
        assert response.json()["email"] == "invite@example.com"
        assert response.json()["status"] == "pending"
        assert "secret-token" not in response.text

        # Vérifier l'appel du Service
        mock_create.assert_called_once_with(
            db=fake_db,
            current_user_id=1,
            organization_id=1,
            email="invite@example.com",
            role="member",
        )

        # Vérifier l'envoi de l'email
        mock_email.assert_called_once_with(
            to_email="invite@example.com",
            token="secret-token",
            organization_name="Entreprise Demo",
        )

    finally:
        app.dependency_overrides.clear()


#Un utilisateur sans permission ne peut pas inviter
def test_create_invitation_permission_denied():
    fake_actor = type("FakeUser", (), {"id": 3})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationInvitationService,
            "create_invitation",
            side_effect=PermissionError(
                "Seul l'Owner peut inviter un utilisateur."
            ),
        ):
            response = client.post(
                "/organizations/1/invitations",
                json={
                    "email": "invite@example.com",
                    "role": "member",
                },
            )

        assert response.status_code == 403

    finally:
        app.dependency_overrides.clear()

#Refuser un rôle invalide
def test_create_invitation_invalid_role():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationInvitationService,
            "create_invitation",
        ) as mock_create:

            response = client.post(
                "/organizations/1/invitations",
                json={
                    "email": "invite@example.com",
                    "role": "owner",
                },
            )

        assert response.status_code == 422
        mock_create.assert_not_called()

    finally:
        app.dependency_overrides.clear()

#L'Owner ou l'Admin peut consulter les invitations
def test_get_invitations_success():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    now = datetime.now(timezone.utc)

    invitations = [
        {
            "id": 10,
            "organization_id": 1,
            "email": "invite1@example.com",
            "role": "member",
            "status": "pending",
            "invited_by": 1,
            "created_at": now,
            "expires_at": now + timedelta(days=7),
            "accepted_at": None,
        },
        {
            "id": 11,
            "organization_id": 1,
            "email": "invite2@example.com",
            "role": "admin",
            "status": "accepted",
            "invited_by": 1,
            "created_at": now,
            "expires_at": now + timedelta(days=7),
            "accepted_at": now,
        },
    ]

    try:
        with patch.object(
            OrganizationInvitationService,
            "get_invitations",
            return_value=invitations,
        ) as mock_get:

            response = client.get(
                "/organizations/1/invitations"
            )

        assert response.status_code == 200
        assert len(response.json()) == 2
        assert response.json()[0]["email"] == "invite1@example.com"
        assert response.json()[1]["status"] == "accepted"

        mock_get.assert_called_once_with(
            db=fake_db,
            current_user_id=1,
            organization_id=1,
        )

    finally:
        app.dependency_overrides.clear()

#Refuser la consultation sans permission

def test_get_invitations_permission_denied():
    fake_actor = type("FakeUser", (), {"id": 3})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationInvitationService,
            "get_invitations",
            side_effect=PermissionError(
                "Accès refusé."
            ),
        ):
            response = client.get(
                "/organizations/1/invitations"
            )

        assert response.status_code == 403
        assert response.json()["detail"] == "Accès refusé."

    finally:
        app.dependency_overrides.clear()

#Accepter une invitation valide

def test_accept_invitation_success():
    fake_actor = type("FakeUser", (), {"id": 2})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    membership = {
        "id": 20,
        "user_id": 2,
        "organization_id": 1,
        "role": "member",
        "joined_at": datetime.now(timezone.utc),
        "is_active": True,
    }

    try:
        with patch.object(
            OrganizationInvitationService,
            "accept_invitation",
            return_value=membership,
        ) as mock_accept:

            response = client.post(
                "/invitations/accept",
                json={"token": "valid-secret-token"},
            )

        assert response.status_code == 200
        assert response.json()["user_id"] == 2
        assert response.json()["organization_id"] == 1
        assert response.json()["role"] == "member"
        assert response.json()["is_active"] is True

        mock_accept.assert_called_once_with(
            db=fake_db,
            current_user_id=2,
            token="valid-secret-token",
        )

    finally:
        app.dependency_overrides.clear()

#Refuser une invitation expirée
def test_accept_expired_invitation():
    fake_actor = type("FakeUser", (), {"id": 2})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationInvitationService,
            "accept_invitation",
            return_value=None,
        ):
            response = client.post(
                "/invitations/accept",
                json={"token": "expired-token"},
            )

        assert response.status_code == 410
        assert response.json()["detail"] == (
            "Cette invitation a expiré."
        )

    finally:
        app.dependency_overrides.clear()

#Refuser un token invalide

def test_accept_invalid_token():
    fake_actor = type("FakeUser", (), {"id": 2})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationInvitationService,
            "accept_invitation",
            side_effect=ValueError(
                "Token d'invitation invalide."
            ),
        ):
            response = client.post(
                "/invitations/accept",
                json={"token": "invalid-token"},
            )

        assert response.status_code == 400
        assert response.json()["detail"] == (
            "Token d'invitation invalide."
        )

    finally:
        app.dependency_overrides.clear()

#L'Owner peut révoquer une invitation

def test_revoke_invitation_success():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    now = datetime.now(timezone.utc)

    invitation = {
        "id": 10,
        "organization_id": 1,
        "email": "invite@example.com",
        "role": "member",
        "status": "revoked",
        "invited_by": 1,
        "created_at": now,
        "expires_at": now + timedelta(days=7),
        "accepted_at": None,
    }

    try:
        with patch.object(
            OrganizationInvitationService,
            "revoke_invitation",
            return_value=invitation,
        ) as mock_revoke:

            response = client.patch(
                "/organizations/1/invitations/10/revoke"
            )

        assert response.status_code == 200
        assert response.json()["id"] == 10
        assert response.json()["status"] == "revoked"

        mock_revoke.assert_called_once_with(
            db=fake_db,
            current_user_id=1,
            organization_id=1,
            invitation_id=10,
        )

    finally:
        app.dependency_overrides.clear()

#Refuser la révocation sans permission

def test_revoke_invitation_permission_denied():
    fake_actor = type("FakeUser", (), {"id": 3})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationInvitationService,
            "revoke_invitation",
            side_effect=PermissionError(
                "Seul l'Owner peut révoquer une invitation."
            ),
        ):
            response = client.patch(
                "/organizations/1/invitations/10/revoke"
            )

        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Seul l'Owner peut révoquer une invitation."
        )

    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 12. Échec de l'envoi de l'email d'invitation
# ---------------------------------------------------------
def test_create_invitation_email_failure():
    fake_actor = type("FakeUser", (), {"id": 1})()

    fake_db = Mock()
    fake_db.get.return_value.name = "Entreprise Demo"

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    now = datetime.now(timezone.utc)

    invitation = {
        "id": 10,
        "organization_id": 1,
        "email": "invite@example.com",
        "role": "member",
        "status": "pending",
        "invited_by": 1,
        "created_at": now,
        "expires_at": now + timedelta(days=7),
        "accepted_at": None,
    }

    try:
        with patch.object(
            OrganizationInvitationService,
            "create_invitation",
            return_value=(invitation, "secret-token"),
        ) as mock_create, patch.object(
            EmailService,
            "send_invitation_email",
            side_effect=smtplib.SMTPException(
                "Serveur SMTP indisponible"
            ),
        ) as mock_email:

            response = client.post(
                "/organizations/1/invitations",
                json={
                    "email": "invite@example.com",
                    "role": "member",
                },
            )

        # Vérifier le code HTTP
        assert response.status_code == 503

        # Vérifier le message d'erreur
        assert response.json()["detail"] == (
            "Invitation créée, mais l'envoi de "
            "l'email a échoué."
        )

        # Vérifier que l'invitation a été créée
        mock_create.assert_called_once()

        # Vérifier que l'envoi a été tenté
        mock_email.assert_called_once_with(
            to_email="invite@example.com",
            token="secret-token",
            organization_name="Entreprise Demo",
        )

        # Ne jamais exposer le token secret
        assert "secret-token" not in response.text

    finally:
        app.dependency_overrides.clear()


def test_resend_invitation_owner_success():
    now = datetime.now(timezone.utc)

    
    invitation = Mock()

    invitation.id = 10
    invitation.organization_id = 1
    invitation.email = "invite@example.com"
    invitation.role = "member"
    invitation.status = "pending"
    invitation.invited_by = 1
    invitation.created_at = now
    invitation.expires_at = now + timedelta(days=7)
    invitation.accepted_at = None


    actor = Mock()
    actor.id = 1

    fake_db = Mock()
    fake_db.get.return_value.name = "Entreprise Demo"

    app.dependency_overrides[get_current_user] = lambda: actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch(
            "app.controllers.organization_invitation_controller."
            "OrganizationInvitationService.resend_invitation",
            return_value=(invitation, "new-secret-token"),
        ) as mock_resend, patch(
            "app.controllers.organization_invitation_controller."
            "EmailService.send_invitation_email",
        ) as mock_email:

            response = TestClient(app).post(
                "/organizations/1/invitations/10/resend"
            )

        assert response.status_code == 200

        assert response.json()["id"] == 10
        assert response.json()["status"] == "pending"

        assert "new-secret-token" not in response.text
        assert "token" not in response.json()

        mock_resend.assert_called_once_with(
            db=fake_db,
            current_user_id=1,
            organization_id=1,
            invitation_id=10,
        )

        mock_email.assert_called_once_with(
            to_email="invite@example.com",
            token="new-secret-token",
            organization_name="Entreprise Demo",
        )

    finally:
        app.dependency_overrides.clear()

#------------------------------------------------
#Un Admin ne peut pas renvoyer une invitation
#------------------------------------------------

def test_resend_invitation_permission_denied():
    actor = Mock()
    actor.id = 2

    fake_db = Mock()

    app.dependency_overrides[get_current_user] = lambda: actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch(
            "app.controllers.organization_invitation_controller."
            "OrganizationInvitationService.resend_invitation",
            side_effect=PermissionError(
                "Seul l'Owner peut renvoyer une invitation."
            ),
        ):
            response = TestClient(app).post(
                "/organizations/1/invitations/10/resend"
            )

        assert response.status_code == 403
        assert "Owner" in response.json()["detail"]

    finally:
        app.dependency_overrides.clear()

#-----------------------------------------
#Invitation invalide
#-----------------------------------------

def test_resend_invitation_invalid():
    actor = Mock()
    actor.id = 1

    fake_db = Mock()

    app.dependency_overrides[get_current_user] = lambda: actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch(
            "app.controllers.organization_invitation_controller."
            "OrganizationInvitationService.resend_invitation",
            side_effect=ValueError(
                "Cette invitation ne peut pas être renvoyée."
            ),
        ):
            response = TestClient(app).post(
                "/organizations/1/invitations/10/resend"
            )

        assert response.status_code == 400
        assert "ne peut pas être renvoyée" in (
            response.json()["detail"]
        )

    finally:
        app.dependency_overrides.clear()

#---------------------------------------
#Échec de l'envoi SMTP
#---------------------------------------

def test_resend_invitation_email_failure():
    now = datetime.now(timezone.utc)

    invitation = Mock()
    invitation.id = 10
    invitation.organization_id = 1
    invitation.email = "invite@example.com"
    invitation.role = "member"
    invitation.status = "pending"
    invitation.invited_by = 1
    invitation.created_at = now
    invitation.expires_at = now + timedelta(days=7)
    invitation.accepted_at = None

    actor = Mock()
    actor.id = 1

    fake_db = Mock()
    fake_db.get.return_value.name = "Entreprise Demo"

    app.dependency_overrides[get_current_user] = lambda: actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch(
            "app.controllers.organization_invitation_controller."
            "OrganizationInvitationService.resend_invitation",
            return_value=(invitation, "new-secret-token"),
        ), patch(
            "app.controllers.organization_invitation_controller."
            "EmailService.send_invitation_email",
            side_effect=smtplib.SMTPException(
                "SMTP indisponible"
            ),
        ):
            response = TestClient(app).post(
                "/organizations/1/invitations/10/resend"
            )

        assert response.status_code == 503
        assert "new-secret-token" not in response.text
        assert "token" not in response.json()

    finally:
        app.dependency_overrides.clear()
