
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# Créer une invitation pour un nouvel utilisateur
class OrganizationInvitationCreate(BaseModel):
    email: EmailStr
    role: Literal["admin", "member"] = "member"


# Accepter une invitation
class OrganizationInvitationAccept(BaseModel):
    token: str = Field(min_length=1)


# Informations de l'invitation retournées par l'API
class OrganizationInvitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    email: EmailStr
    role: Literal["admin", "member"]
    status: Literal["pending", "accepted", "expired", "revoked"]
    invited_by: int | None
    created_at: datetime
    expires_at: datetime
    accepted_at: datetime | None
