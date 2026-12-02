
from pwdlib import PasswordHash
import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from jwt.exceptions import InvalidTokenError

load_dotenv()

# Configuration du hashage avec Argon2
password_hash = PasswordHash.recommended()

def hash_password(password: str) -> str:
    """Transforme un mot de passe en hash sécurisé."""
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Vérifie si un mot de passe correspond au hash enregistré."""
    return password_hash.verify(password, hashed_password)




JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY est absent du fichier .env")

def create_access_token(user_id: int, auth_version: int = 0) -> str:
    """Crée un token JWT pour un utilisateur."""
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "ver": auth_version,
        "iat": now,
        "exp": now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> int:
    return decode_access_credentials(token)[0]


def decode_access_credentials(token: str) -> tuple[int, int]:
    """Vérifie le JWT et retourne l'identifiant utilisateur."""
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "iat", "exp"]},
        )

        user_id = int(payload["sub"])

        if user_id <= 0:
            raise ValueError("Identifiant invalide")

        version = payload.get("ver", 0)
        if type(version) is not int or version < 0:
            raise ValueError("Version de session invalide")
        return user_id, version

    except (InvalidTokenError, ValueError, TypeError) as exc:
        raise ValueError("Token JWT invalide ou expiré") from exc


