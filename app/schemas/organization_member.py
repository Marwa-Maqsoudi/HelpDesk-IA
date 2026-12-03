
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# Ajouter un utilisateur déjà inscrit
class OrganizationMemberCreate(BaseModel):
    user_id: int = Field(gt=0)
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
    
class OrganizationOwnershipTransferResponse(BaseModel):
    old_owner: OrganizationMemberResponse
    new_owner: OrganizationMemberResponse
