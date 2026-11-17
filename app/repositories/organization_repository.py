from sqlalchemy import select
from sqlalchemy.orm import Session  # Session : communiquer avec la base de données

from app.models.organization import Organization

# Récupérer une organisation grâce à son identifiant
def get_by_id(db: Session, organization_id: int):
    return db.scalar(  # db.scalar() retourne directement l'objet trouvé
        select(Organization).where(Organization.id == organization_id)
    )

# Récupérer une organisation grâce à son slug
def get_by_slug(db: Session, slug: str):
    return db.scalar(select(Organization).where(Organization.slug == slug))

# Récupérer uniquement les organisations actives
def list_active(db: Session, skip: int = 0, limit: int = 100):
    statement = (
        select(Organization)
        .where(Organization.is_active.is_(True))
        .order_by(Organization.id) 
        .offset(skip) # Ignorer les premières lignes.
                         # Utile pour passer d'une page à une autre.
        .limit(limit)   # Limiter le nombre de résultats
    )
    # db.scalars() récupère les objets Organization.
    # all() récupère tous les résultats.
    # list() transforme le résultat en liste Python.
    return list(db.scalars(statement).all())

# Ajouter une nouvelle organisation dans la session SQLAlchemy
def create(db: Session, organization: Organization):
    db.add(organization)
    db.flush() # Envoyer les changements à la base de données sans valider définitivement la transaction.
    return organization

# Modifier les informations d'une organisation existante.
def update(db: Session, organization: Organization, values: dict):
    for field, value in values.items():
        setattr(organization, field, value) # Modifier dynamiquement l'attribut de l'objet.
    db.flush()
    return organization


# Récupérer toutes les organisations
def get_all(db: Session):
    statement = (
        select(Organization)
        .order_by(Organization.id)
    )
    return list(db.scalars(statement).all())