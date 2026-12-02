
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.controllers.user_controller import get_current_user
from app.core.security import create_access_token


def test_current_user_valid():
    user = SimpleNamespace(id=1, is_active=True)
    db = Mock()
    db.get.return_value = user

    result = get_current_user(
        token=create_access_token(1),
        db=db
    )

    assert result is user
    db.get.assert_called_once()


def test_current_user_invalid_token():
    db = Mock()

    with pytest.raises(HTTPException) as exc:
        get_current_user(token="token-invalide", db=db)

    assert exc.value.status_code == 401
    db.get.assert_not_called()


def test_current_user_not_found():
    db = Mock()
    db.get.return_value = None

    with pytest.raises(HTTPException) as exc:
        get_current_user(
            token=create_access_token(999),
            db=db
        )

    assert exc.value.status_code == 401


def test_current_user_inactive():
    user = SimpleNamespace(id=1, is_active=False)
    db = Mock()
    db.get.return_value = user

    with pytest.raises(HTTPException) as exc:
        get_current_user(
            token=create_access_token(1),
            db=db
        )

    assert exc.value.status_code == 401


def test_deactivation_invalidates_jwt_after_reactivation():
    user = SimpleNamespace(id=1, is_active=True, auth_version=1)
    db = Mock()
    db.get.return_value = user

    with pytest.raises(HTTPException) as exc:
        get_current_user(token=create_access_token(1, auth_version=0), db=db)

    assert exc.value.status_code == 401
    assert get_current_user(token=create_access_token(1, auth_version=1), db=db) is user
