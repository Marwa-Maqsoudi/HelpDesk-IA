"""Create a platform admin in the isolated demonstration database."""

import argparse
from getpass import getpass

from pydantic import BaseModel, EmailStr
from sqlalchemy import select, text

from app.core.security import hash_password
from app.database import SessionLocal, engine
from app.models.user import User


class DemoAdmin(BaseModel):
    email: EmailStr


def create(email: str) -> None:
    if engine.url.database != "helpdesk_ia_test":
        raise ValueError("Configuration refusée. Utilisez helpdesk_ia_test.")
    admin = DemoAdmin(email=email)
    normalized = str(admin.email).lower()
    with SessionLocal.begin() as db:
        if db.scalar(text("SELECT current_database()")) != "helpdesk_ia_test":
            raise ValueError("Le serveur ne confirme pas le nom de la base isolée.")
        if db.scalar(select(User.id).where(User.email == normalized)) is not None:
            raise ValueError("L'identifiant de démonstration est déjà utilisé.")
        password = getpass("Mot de passe du Platform Admin de test (12 caractères minimum) : ")
        if not 12 <= len(password) <= 128:
            raise ValueError("Longueur du mot de passe invalide.")
        db.add(User(
            full_name="Platform Admin de démonstration",
            email=normalized, password_hash=hash_password(password), is_platform_admin=True,
        ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    create(parser.parse_args().email)
