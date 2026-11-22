
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.security import (
    JWT_ALGORITHM,
    JWT_SECRET_KEY,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_password():
    password = "Bonjour123!"
    hashed = hash_password(password)

    assert hashed != password
    assert hashed.startswith("$argon2")
    assert verify_password(password, hashed) is True


def test_wrong_password():
    hashed = hash_password("Bonjour123!")

    assert verify_password("Incorrect123!", hashed) is False


def test_create_and_decode_token():
    token = create_access_token(1)

    assert decode_access_token(token) == 1


def test_invalid_token():
    with pytest.raises(ValueError):
        decode_access_token("token-invalide")


def test_expired_token():
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": "1",
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
        },
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )

    with pytest.raises(ValueError):
        decode_access_token(token)


def test_invalid_user_id():
    token = create_access_token(0)

    with pytest.raises(ValueError):
        decode_access_token(token)
