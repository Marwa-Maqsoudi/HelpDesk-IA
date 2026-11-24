
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch
from pydantic import ValidationError

import pytest

from app.models.user import User
from app.schemas.auth import RegisterRequest
from app.services.auth_service import AuthService
from app.services.user_service import UserService


# =========================
# Register
# =========================

def test_register_user():
    db = MagicMock()
    service = AuthService(db)
    service.user_repository = MagicMock()

    service.user_repository.get_by_email.return_value = None

    user_data = RegisterRequest(
        full_name="Test User",
        email="test@example.com",
        password="TestPass123!"
    )

    service.user_repository.create.side_effect = (
        lambda data: User(id=1, **data)
    )

    result = service.register(user_data)

    assert result.id == 1
    assert result.email == "test@example.com"

    assert UserService.verify_password(
        "TestPass123!",
        result.password_hash
    ) is True

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(result)


def test_register_duplicate_email():
    db = MagicMock()
    service = AuthService(db)
    service.user_repository = MagicMock()

    existing_user = User(
        id=1,
        full_name="Existing User",
        email="test@example.com",
        password_hash="fake_hash"
    )

    service.user_repository.get_by_email.return_value = existing_user

    user_data = RegisterRequest(
        full_name="New User",
        email="test@example.com",
        password="TestPass123!"
    )

    with pytest.raises(ValueError, match="Email already exists"):
        service.register(user_data)

    db.rollback.assert_called_once()


# =========================
# Login
# =========================

def test_login_success():
    db = MagicMock()
    service = AuthService(db)
    service.user_repository = MagicMock()

    user = User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        password_hash=UserService.hash_password("TestPass123!"),
        is_active=True
    )

    service.user_repository.get_by_email.return_value = user

    with patch(
        "app.services.auth_service.create_access_token",
        return_value="fake_jwt_token"
    ):
        result = service.login(
            "test@example.com",
            "TestPass123!"
        )

    assert result == {
        "access_token": "fake_jwt_token",
        "token_type": "bearer"
    }


def test_login_wrong_password():
    db = MagicMock()
    service = AuthService(db)
    service.user_repository = MagicMock()

    user = User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        password_hash=UserService.hash_password("TestPass123!"),
        is_active=True
    )

    service.user_repository.get_by_email.return_value = user

    with pytest.raises(ValueError, match="Email ou mot de passe incorrect"):
        service.login(
            "test@example.com",
            "WrongPassword123!"
        )


def test_login_user_not_found():
    db = MagicMock()
    service = AuthService(db)
    service.user_repository = MagicMock()

    service.user_repository.get_by_email.return_value = None

    with pytest.raises(ValueError, match="Email ou mot de passe incorrect"):
        service.login(
            "unknown@example.com",
            "TestPass123!"
        )


def test_login_inactive_account():
    db = MagicMock()
    service = AuthService(db)
    service.user_repository = MagicMock()

    user = User(
        id=1,
        full_name="Inactive User",
        email="inactive@example.com",
        password_hash=UserService.hash_password("TestPass123!"),
        is_active=False
    )

    service.user_repository.get_by_email.return_value = user

    with pytest.raises(ValueError, match="Compte inactif"):
        service.login(
            "inactive@example.com",
            "TestPass123!"
        )


# =========================
# Security: User Response
# =========================

def test_user_response_does_not_expose_password_hash():
    from app.schemas.user import UserResponse

    now = datetime.now(timezone.utc)

    user = User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        password_hash="secret_hash",
        is_active=True,
        is_platform_admin=False,
        created_at=now,
        updated_at=now
    )

    response = UserResponse.model_validate(user)

    assert "password_hash" not in response.model_dump()

def test_register_invalid_data():
    with pytest.raises(ValidationError):
        RegisterRequest(
            full_name="A",
            email="invalid-email",
            password="123"
        )
