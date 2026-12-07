
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app.controllers.user_controller import get_current_user
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.user import User
from app.services.organization_member_service import (
    OrganizationMemberService,
)


client = TestClient(app)


@pytest.fixture
def membership_routes_client():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    override_keys = (get_db, get_current_user)
    missing_override = object()
    previous_overrides = {
        key: app.dependency_overrides.get(key, missing_override)
        for key in override_keys
    }
    setup_db = None
    metadata_created = False

    try:
        metadata_created = True
        Base.metadata.create_all(bind=engine)
        # SQLite ignores the PostgreSQL partial-index predicate from the model.
        # Recreate that index with its intended Owner-only condition for tests.
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "DROP INDEX uq_one_owner_per_organization"
            )
            connection.exec_driver_sql(
                "CREATE UNIQUE INDEX uq_one_owner_per_organization "
                "ON organization_members (organization_id) WHERE role = 'owner'"
            )
        setup_db = TestingSessionLocal()

        active_organization = Organization(
            name="Active test organization",
            email="active-org@example.com",
            slug="active-test-organization",
            organization_type="Company",
            description="Active organization for route tests",
            is_active=True,
        )
        inactive_organization = Organization(
            name="Inactive test organization",
            email="inactive-org@example.com",
            slug="inactive-test-organization",
            organization_type="Company",
            description="Inactive organization for route tests",
            is_active=False,
        )
        requester = User(
            full_name="Membership Requester",
            email="membership-requester@example.com",
            password_hash="test-hash",
            is_active=True,
            is_platform_admin=False,
        )
        target_user = User(
            full_name="Membership Target",
            email="membership-target@example.com",
            password_hash="test-hash",
            is_active=True,
            is_platform_admin=False,
        )
        outsider = User(
            full_name="Organization Outsider",
            email="organization-outsider@example.com",
            password_hash="test-hash",
            is_active=True,
            is_platform_admin=False,
        )

        setup_db.add_all(
            [
                active_organization,
                inactive_organization,
                requester,
                target_user,
                outsider,
            ]
        )
        setup_db.commit()

        setup_db.add_all(
            [
                OrganizationMember(
                    user_id=requester.id,
                    organization_id=active_organization.id,
                    role="member",
                    is_active=True,
                ),
                OrganizationMember(
                    user_id=target_user.id,
                    organization_id=active_organization.id,
                    role="admin",
                    is_active=True,
                ),
                OrganizationMember(
                    user_id=requester.id,
                    organization_id=inactive_organization.id,
                    role="member",
                    is_active=True,
                ),
                OrganizationMember(
                    user_id=target_user.id,
                    organization_id=inactive_organization.id,
                    role="admin",
                    is_active=True,
                ),
            ]
        )
        setup_db.commit()

        requester_id = requester.id
        target_user_id = target_user.id
        outsider_id = outsider.id
        active_organization_id = active_organization.id
        inactive_organization_id = inactive_organization.id

        def override_get_db():
            db = TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        def override_current_user():
            return requester

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_user] = override_current_user

        setup_db.close()
        setup_db = None

        with TestClient(app) as test_client:
            yield (
                test_client,
                requester_id,
                target_user_id,
                outsider_id,
                active_organization_id,
                inactive_organization_id,
            )
    finally:
        try:
            for key, previous_override in previous_overrides.items():
                if previous_override is missing_override:
                    app.dependency_overrides.pop(key, None)
                else:
                    app.dependency_overrides[key] = previous_override
        finally:
            try:
                if setup_db is not None:
                    setup_db.close()
            finally:
                try:
                    if metadata_created:
                        Base.metadata.drop_all(bind=engine)
                finally:
                    engine.dispose()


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


# ---------------------------------------------------------
# 15. Consulter une adhésion avec le service réel et une base isolée
# ---------------------------------------------------------
def test_get_membership_in_active_organization(membership_routes_client):
    (
        test_client,
        requester_id,
        target_user_id,
        _outsider_id,
        organization_id,
        _inactive_organization_id,
    ) = membership_routes_client

    response = test_client.get(
        f"/organizations/{organization_id}/members/{target_user_id}"
    )

    assert response.status_code == 200
    assert response.json()["user_id"] == target_user_id
    assert response.json()["organization_id"] == organization_id


def test_get_membership_in_inactive_organization_returns_404(
    membership_routes_client,
):
    (
        test_client,
        _requester_id,
        target_user_id,
        _outsider_id,
        _organization_id,
        inactive_organization_id,
    ) = membership_routes_client

    response = test_client.get(
        f"/organizations/{inactive_organization_id}/members/{target_user_id}"
    )

    assert response.status_code == 404


def test_get_membership_without_active_requester_membership_returns_403(
    membership_routes_client,
):
    (
        test_client,
        _requester_id,
        target_user_id,
        outsider_id,
        organization_id,
        _inactive_organization_id,
    ) = membership_routes_client
    app.dependency_overrides[get_current_user] = lambda: type(
        "FakeUser", (), {"id": outsider_id}
    )()

    response = test_client.get(
        f"/organizations/{organization_id}/members/{target_user_id}"
    )

    assert response.status_code == 403

def test_member_profiles_are_reserved_to_operational_tenant_managers(membership_routes_client):
    client, requester_id, admin_id, outsider_id, organization_id, other_id = membership_routes_client
    path = f"/organizations/{organization_id}/members/profiles"

    assert client.get(path).status_code == 403

    app.dependency_overrides[get_current_user] = lambda: User(id=admin_id, is_active=True)
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    rows = {row["user_id"]: row for row in response.json()}
    assert set(rows) == {requester_id, admin_id}
    assert rows[requester_id]["full_name"] == "Membership Requester"
    assert rows[requester_id]["email"] == "membership-requester@example.com"
    assert set(rows[requester_id]) == {
        "id", "user_id", "organization_id", "role", "joined_at", "quota_suspended",
        "is_active", "full_name", "email", "account_active", "can_reactivate",
    }
    assert client.get(f"/organizations/{other_id}/members/profiles").status_code == 403

    app.dependency_overrides[get_current_user] = lambda: User(id=outsider_id, is_active=True)
    assert client.get(path).status_code == 403


def test_exact_email_add_is_authorized_and_reuses_membership_rules(membership_routes_client):
    client, requester_id, admin_id, outsider_id, organization_id, _ = membership_routes_client
    path = f"/organizations/{organization_id}/members/by-email"
    match = {"email": "ORGANIZATION-OUTSIDER@example.com"}

    assert client.post(path, json=match).status_code == 403
    app.dependency_overrides[get_current_user] = lambda: User(id=outsider_id, is_active=True)
    assert client.post(path, json=match).status_code == 403

    app.dependency_overrides[get_current_user] = lambda: User(id=admin_id, is_active=True)
    assert client.post(path, json={**match, "role": "admin"}).status_code == 403
    missing = client.post(path, json={"email": "unknown-member@example.com"})
    full = client.post(path, json=match)
    assert missing.status_code == full.status_code == 400
    assert missing.json() == full.json()

    members = f"/organizations/{organization_id}/members"
    assert client.patch(f"{members}/{requester_id}/deactivate").status_code == 200
    inactive = next(row for row in client.get(f"{members}/profiles").json() if row["user_id"] == requester_id)
    assert inactive["is_active"] is False
    assert inactive["account_active"] is True
    assert inactive["quota_suspended"] is False
    assert inactive["can_reactivate"] is True

    added = client.post(path, json=match)
    assert added.status_code == 201
    assert added.json()["user_id"] == outsider_id
    assert added.json()["role"] == "member"
    inactive = next(row for row in client.get(f"{members}/profiles").json() if row["user_id"] == requester_id)
    assert inactive["can_reactivate"] is False
    duplicate = client.post(path, json=match)
    assert duplicate.status_code == 400
    assert duplicate.json() == missing.json()
