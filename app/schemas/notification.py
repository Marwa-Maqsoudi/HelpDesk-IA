from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from app.services.subscription_service import utc


Scope = Literal["organization", "personal", "platform"]


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_key: str
    organization_id: int | None
    ticket_id: int | None
    scope: Scope
    kind: str
    data: dict
    created_at: datetime
    read_at: datetime | None

    @field_validator("created_at", "read_at")
    @classmethod
    def normalize(cls, value):
        return utc(value) if value is not None else None


class NotificationPage(BaseModel):
    items: list[NotificationResponse]
    next_cursor: int | None
    unread_count: int


class ReadAllResult(BaseModel):
    updated: int
