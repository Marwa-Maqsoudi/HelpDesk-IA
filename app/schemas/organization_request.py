
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, EmailStr, SecretStr, field_validator


# Informations envoyées pour créer une demande
class OrganizationRequestCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    organization_type: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=10, max_length=2000)
    slug: str | None = Field(default=None, min_length=1, max_length=100)
    logo_url: str | None = Field(
        default=None, max_length=500,
        pattern=r"^/media/logos/[a-f0-9]{32}\.(png|jpg|webp)$",
    )


class VisitorOrganizationRequestCreate(OrganizationRequestCreate):
    model_config = ConfigDict(str_strip_whitespace=False, extra="forbid")

    full_name: str = Field(min_length=2, max_length=150)
    personal_email: EmailStr = Field(max_length=255)
    password: SecretStr = Field(min_length=8, max_length=128)

    @field_validator(
        "name", "email", "organization_type", "description", "slug", "logo_url",
        "full_name", "personal_email", mode="before",
    )
    @classmethod
    def strip_profile_fields(cls, value):
        return value.strip() if isinstance(value, str) else value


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
    slug: str | None = None
    logo_url: str | None = None
    applicant_name: str | None = None
    applicant_email: EmailStr | None = None
    requested_by: int | None
    status: str
    reviewed_by: int | None
    reviewed_at: datetime | None
    rejection_reason: str | None
    organization_id: int | None
    created_at: datetime
