
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# Ajouter un utilisateur déjà inscrit
class OrganizationMemberCreate(BaseModel):
    user_id: int = Field(gt=0)
    role: Literal["admin", "member"] = "member"


class OrganizationMemberByEmail(BaseModel):
    email: EmailStr = Field(max_length=255)
    role: Literal["admin", "member"] = "member"


# Modifier le rôle d'une adhésion
class OrganizationMemberUpdate(BaseModel):
    role: Literal["admin", "member"]

class OrganizationOwnershipTransfer(BaseModel):
    new_owner_id: int = Field(gt=0)
    

# Informations retournées par l'API
class OrganizationMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    organization_id: int
    role: Literal["owner", "admin", "member"]
    joined_at: datetime
    quota_suspended: bool = False
    is_active: bool
    
class OrganizationMemberProfile(OrganizationMemberResponse):
    full_name: str
    email: str
    account_active: bool
    can_reactivate: bool


class OrganizationOwnershipTransferResponse(BaseModel):
    old_owner: OrganizationMemberResponse
    new_owner: OrganizationMemberResponse
