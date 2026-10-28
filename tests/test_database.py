
from sqlalchemy import text

from app.database import engine


def test_connexion_postgresql():
    with engine.connect() as connexion:
        resultat = connexion.execute(text("SELECT 1"))
        assert resultat.scalar_one() == 1
