
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.controllers.user_controller import get_current_user
from app.services.organization_member_service import (
    OrganizationMemberService,
)


client = TestClient(app)


# ---------------------------------------------------------
# 1. Vérifier qu'une authentification est obligatoire
# ---------------------------------------------------------
def test_add_member_without_authentication():
    response = client.post(
        "/organizations/1/members/",
        json={
            "user_id": 2,
            "role": "member",
        },
    )

    assert response.status_code == 401


# ---------------------------------------------------------
# 2. Owner ajoute un membre
# ---------------------------------------------------------
def test_owner_can_add_member():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    def override_current_user():
        return fake_actor

    def override_get_db():
        yield fake_db

    app.dependency_overrides[get_current_user] = override_current_user
    app.dependency_overrides[get_db] = override_get_db

    fake_membership = {
        "id": 10,
        "user_id": 2,
        "organization_id": 1,
        "role": "member",
        "is_active": True,
        "joined_at": "2026-11-18T10:00:00",
    }

    try:
        with patch.object(
            OrganizationMemberService,
            "add_member",
            return_value=fake_membership,
        ) as mock_add:
            response = client.post(
                "/organizations/1/members/",
                json={
                    "user_id": 2,
                    "role": "member",
                },
            )

        assert response.status_code == 201
        assert response.json()["user_id"] == 2
        assert response.json()["role"] == "member"

        mock_add.assert_called_once_with(
            db=fake_db,
            current_user_id=1,
            organization_id=1,
            user_id=2,
            role="member",
        )
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 3. Un membre simple ne peut pas ajouter de membre
# ---------------------------------------------------------
def test_member_cannot_add_member():
    fake_actor = type("FakeUser", (), {"id": 3})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationMemberService,
            "add_member",
            side_effect=PermissionError("Permission insuffisante."),
        ):
            response = client.post(
                "/organizations/1/members/",
                json={
                    "user_id": 4,
                    "role": "member",
                },
            )

        assert response.status_code == 403
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 4. Refuser un rôle non autorisé
# ---------------------------------------------------------
def test_invalid_role_is_rejected():
    fake_actor = type("FakeUser", (), {"id": 1})()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: object()

    try:
        with patch.object(
            OrganizationMemberService,
            "add_member",
        ) as mock_add:
            response = client.post(
                "/organizations/1/members/",
                json={
                    "user_id": 2,
                    "role": "owner",
                },
            )

        assert response.status_code == 422
        mock_add.assert_not_called()
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 5. Consulter les membres actifs
# ---------------------------------------------------------
def test_get_members_success():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    fake_members = [
        {
            "id": 10,
            "user_id": 1,
            "organization_id": 1,
            "role": "owner",
            "is_active": True,
            "joined_at": "2026-11-18T10:00:00",
        },
        {
            "id": 11,
            "user_id": 2,
            "organization_id": 1,
            "role": "member",
            "is_active": True,
            "joined_at": "2026-11-18T11:00:00",
        },
    ]

    try:
        with patch.object(
            OrganizationMemberService,
            "get_members",
            return_value=fake_members,
        ) as mock_get:
            response = client.get(
                "/organizations/1/members/"
            )

        assert response.status_code == 200
        assert len(response.json()) == 2

        mock_get.assert_called_once_with(
            db=fake_db,
            current_user_id=1,
            organization_id=1,
        )
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 6. Consulter une adhésion précise
# ---------------------------------------------------------
def test_get_membership_success():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    fake_membership = {
        "id": 11,
        "user_id": 2,
        "organization_id": 1,
        "role": "member",
        "is_active": True,
        "joined_at": "2026-11-18T11:00:00",
    }

    try:
        with patch.object(
            OrganizationMemberService,
            "get_membership",
            return_value=fake_membership,
        ) as mock_get:
            response = client.get(
                "/organizations/1/members/2"
            )

        assert response.status_code == 200
        assert response.json()["user_id"] == 2

        mock_get.assert_called_once_with(
            db=fake_db,
            current_user_id=1,
            organization_id=1,
            target_user_id=2,
        )
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 7. Modifier le rôle d'un membre
# ---------------------------------------------------------
def test_update_member_role_success():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    fake_membership = {
        "id": 11,
        "user_id": 2,
        "organization_id": 1,
        "role": "admin",
        "is_active": True,
        "joined_at": "2026-11-18T11:00:00",
    }

    try:
        with patch.object(
            OrganizationMemberService,
            "update_member_role",
            return_value=fake_membership,
        ) as mock_update:
            response = client.patch(
                "/organizations/1/members/2/role",
                json={"role": "admin"},
            )

        assert response.status_code == 200
        assert response.json()["role"] == "admin"

        mock_update.assert_called_once_with(
            db=fake_db,
            current_user_id=1,
            organization_id=1,
            target_user_id=2,
            new_role="admin",
        )
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 8. Désactiver un membre
# ---------------------------------------------------------
def test_deactivate_member_success():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    fake_membership = {
        "id": 11,
        "user_id": 2,
        "organization_id": 1,
        "role": "member",
        "is_active": False,
        "joined_at": "2026-11-18T11:00:00",
    }

    try:
        with patch.object(
            OrganizationMemberService,
            "deactivate_member",
            return_value=fake_membership,
        ) as mock_deactivate:
            response = client.patch(
                "/organizations/1/members/2/deactivate"
            )

        assert response.status_code == 200
        assert response.json()["is_active"] is False

        mock_deactivate.assert_called_once_with(
            db=fake_db,
            current_user_id=1,
            organization_id=1,
            user_id=2,
        )
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 9. Transférer la propriété
# ---------------------------------------------------------
def test_transfer_ownership_success():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    old_owner = {
        "id": 10,
        "user_id": 1,
        "organization_id": 1,
        "role": "admin",
        "is_active": True,
        "joined_at": "2026-11-18T10:00:00",
    }

    new_owner = {
        "id": 11,
        "user_id": 2,
        "organization_id": 1,
        "role": "owner",
        "is_active": True,
        "joined_at": "2026-11-18T11:00:00",
    }

    try:
        with patch.object(
            OrganizationMemberService,
            "transfer_ownership",
            return_value=(old_owner, new_owner),
        ) as mock_transfer:
            response = client.post(
                "/organizations/1/members/transfer-ownership",
                json={"new_owner_id": 2},
            )

        assert response.status_code == 200
        assert response.json()["old_owner"]["role"] == "admin"
        assert response.json()["new_owner"]["role"] == "owner"

        mock_transfer.assert_called_once_with(
            db=fake_db,
            current_owner_id=1,
            organization_id=1,
            new_owner_id=2,
        )
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 10. Refuser la consultation sans permission
# ---------------------------------------------------------
def test_get_members_permission_denied():
    fake_actor = type("FakeUser", (), {"id": 3})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationMemberService,
            "get_members",
            side_effect=PermissionError("Accès refusé."),
        ):
            response = client.get(
                "/organizations/1/members/"
            )

        assert response.status_code == 403
        assert response.json()["detail"] == "Accès refusé."

    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 11. Adhésion introuvable
# ---------------------------------------------------------
def test_get_membership_not_found():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationMemberService,
            "get_membership",
            side_effect=ValueError("Adhésion introuvable."),
        ):
            response = client.get(
                "/organizations/1/members/999"
            )

        assert response.status_code == 404

    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 12. Un non-Owner ne peut pas modifier les rôles
# ---------------------------------------------------------
def test_update_role_permission_denied():
    fake_actor = type("FakeUser", (), {"id": 3})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationMemberService,
            "update_member_role",
            side_effect=PermissionError(
                "Seul l'Owner peut modifier les rôles."
            ),
        ):
            response = client.patch(
                "/organizations/1/members/2/role",
                json={"role": "admin"},
            )

        assert response.status_code == 403

    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 13. Empêcher la désactivation de l'Owner
# ---------------------------------------------------------
def test_cannot_deactivate_owner():
    fake_actor = type("FakeUser", (), {"id": 1})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationMemberService,
            "deactivate_member",
            side_effect=ValueError(
                "Transférez d'abord la propriété."
            ),
        ):
            response = client.patch(
                "/organizations/1/members/1/deactivate"
            )

        assert response.status_code == 400

    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------
# 14. Refuser le transfert sans permission
# ---------------------------------------------------------
def test_transfer_ownership_permission_denied():
    fake_actor = type("FakeUser", (), {"id": 3})()
    fake_db = object()

    app.dependency_overrides[get_current_user] = lambda: fake_actor
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with patch.object(
            OrganizationMemberService,
            "transfer_ownership",
            side_effect=PermissionError(
                "Seul l'Owner actuel peut transférer la propriété."
            ),
        ):
            response = client.post(
                "/organizations/1/members/transfer-ownership",
                json={"new_owner_id": 2},
            )

        assert response.status_code == 403

    finally:
        app.dependency_overrides.clear()
