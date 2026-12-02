
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# Valeurs autorisées
TicketStatus = Literal["open", "pending", "resolved", "closed"]
TicketUrgency = Literal["low", "medium", "high", "critical"]
TicketChannel = Literal["form", "api", "email"]


# Création d'un ticket
class TicketCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    requester_name: str = Field(min_length=1, max_length=150)
    requester_email: EmailStr

    subject: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    channel: TicketChannel = "form"


# Modification des informations du ticket
class TicketUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    requester_name: str | None = Field(default=None, min_length=1, max_length=150)
    requester_email: EmailStr | None = None

    subject: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, min_length=1)

    category: str | None = None
    intent: str | None = None
    urgency: TicketUrgency | None = None
    language: str | None = None


# Modification du statut
class TicketStatusUpdate(BaseModel):
    status: TicketStatus


# Affectation à un agent
class TicketAssign(BaseModel):
    assigned_to: int = Field(gt=0)


# Réponse finale au client
class TicketFinalResponseUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    final_response: str = Field(min_length=1)


# Réponse de l'API
class TicketResponse(BaseModel):
    id: int
    organization_id: int
    assigned_to: int | None

    requester_name: str
    requester_email: EmailStr

    subject: str
    description: str

    status: TicketStatus
    category: str | None
    intent: str | None
    urgency: TicketUrgency | None
    language: str | None

    channel: TicketChannel

    classification_status: str | None = None
    classification_details: dict | None = None
    classification_error: str | None = None
    classified_at: datetime | None = None

    ai_suggested_response: str | None
    source_references: list | None
    ai_review_status: str | None
    final_response: str | None

    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None

    model_config = ConfigDict(from_attributes=True)
