
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, EmailStr


# Informations envoyées pour créer une demande
class OrganizationRequestCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    organization_type: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=10, max_length=2000)


# Informations envoyées pour rejeter une demande
class OrganizationRequestReject(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    rejection_reason: str = Field(min_length=3, max_length=2000)


# Informations retournées pour une demande
class OrganizationRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    organization_type: str
    description: str
    requested_by: int
    status: str
    reviewed_by: int | None
    reviewed_at: datetime | None
    rejection_reason: str | None
    organization_id: int | None
    created_at: datetime
