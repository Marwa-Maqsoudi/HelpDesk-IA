
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Charger les variables du fichier .env
load_dotenv()

# Lire les paramètres de connexion
DATABASE_URL = (
    f"postgresql+psycopg://{os.getenv('POSTGRES_USER')}:"
    f"{os.getenv('POSTGRES_PASSWORD')}@"
    f"{os.getenv('POSTGRES_HOST', 'localhost')}:"
    f"{os.getenv('POSTGRES_PORT', '5432')}/"
    f"{os.getenv('POSTGRES_DB')}"
)

# Créer le moteur de connexion
engine = create_engine(DATABASE_URL, pool_pre_ping=True, hide_parameters=True)

# Fabriquer des sessions pour communiquer avec la base
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)

# Classe de base de tous nos modèles
class Base(DeclarativeBase):
    pass


# Fournir une session SQLAlchemy aux Controllers FastAPI
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()