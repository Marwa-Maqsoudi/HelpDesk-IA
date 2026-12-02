
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr


# Créer une invitation pour un nouvel utilisateur
class OrganizationInvitationCreate(BaseModel):
    email: EmailStr
    role: Literal["admin", "member"] = "member"


# Accepter une invitation
class OrganizationInvitationAccept(BaseModel):
    token: str = Field(min_length=1, max_length=512)


class InvitationRegistration(OrganizationInvitationAccept):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=150, pattern=r"\S")
    password: SecretStr = Field(min_length=8, max_length=128)


class InvitationReactivation(OrganizationInvitationAccept):
    model_config = ConfigDict(extra="forbid")

    password: SecretStr = Field(min_length=1, max_length=128)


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
