from app.schemas.ticket_answer import RichBlock
from typing import Literal
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class PortalInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DepositRequest(PortalInput):
    email: EmailStr = Field(max_length=255)
    subject: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=8000)
    name: str | None = Field(default=None, max_length=150)
    locale: Literal["fr", "en"] = "fr"

    @field_validator("locale", mode="before")
    @classmethod
    def normalize_locale(cls, value):
        if isinstance(value, str):
            code = value.strip().lower().replace("_", "-").split("-", 1)[0]
            return code if code in {"fr", "en"} else "fr"
        return value


class TokenRequest(PortalInput):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


class RecoveryRequest(PortalInput):
    email: EmailStr = Field(max_length=255)
    reference: str = Field(pattern=r"^[0-9a-fA-F]{32}$")


class PublicOrganization(BaseModel):
    name: str
    slug: str
    organization_type: str
    public_description: str | None
    logo_url: str | None


class OrganizationPage(BaseModel):
    items: list[PublicOrganization]
    next_cursor: str | None


class Acknowledgement(BaseModel):
    message: str


class Confirmed(BaseModel):
    reference: str


class TrackingSessionResponse(BaseModel):
    access_token: str
    expires_in: int


class PublicEvent(BaseModel):
    type: Literal["created", "started", "published", "reopened", "closed"]
    at: datetime


class PublicTicket(BaseModel):
    reference: str
    organization: PublicOrganization
    status: Literal["received", "in_progress", "closed"]
    created_at: datetime
    events: list[PublicEvent]
    published_response: str | None = None
    published_content: list[RichBlock] | None = None
