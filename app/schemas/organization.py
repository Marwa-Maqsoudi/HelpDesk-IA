from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, EmailStr
# datetime : permet de définir le type des dates.
#BaseModel : classe de base pour créer un Schema Pydantic.
#ConfigDict : permet de configurer le comportement du Schema.
# Field : permet d'ajouter des règles de validation à un champ.#

class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # Normalement, Pydantic travaille facilement avec des dictionnaires.
                                                        #Mais SQLAlchemy nous retourne généralement des objets Python.
                                                        #from_attributes=True permet à Pydantic de lire directement les attributs d'un objet SQLAlchemy.

    id: int
    name: str
    email: EmailStr
    organization_type: str
    description: str
    slug: str
    logo_url: str | None
    public_description: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

# Ce Schema sert à modifier une organisation existante
class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    organization_type: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, min_length=10, max_length=2000)
    public_description: str | None = Field(default=None, max_length=2000)
    logo_url: None = None
    model_config = ConfigDict(str_strip_whitespace=True) # permet de supprimer les espaces au début et à la fin des chaînes
