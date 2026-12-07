"""Minimal platform DTOs. Resource records and settings never cross this boundary."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ActivationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason_code: Literal["administrative_review", "compliance_resolved", "operations_restored"]


class ActivationResponse(BaseModel):
    organization_id: int
    is_active: bool
    activated_at: datetime
    audit_event_id: int


class OrganizationIdentity(BaseModel):
    id: int
    name: str
    logo_url: str | None


class UserIdentity(BaseModel):
    id: int
    full_name: str


class AuditItem(BaseModel):
    id: int
    occurred_at: datetime
    actor_type: Literal["system", "user"]
    actor_id: int | None
    action: str
    resource_type: str
    resource_id: int
    organization_id: int | None
    result: str
    source_type: str | None
    source_id: int | None
    details: dict[str, str]
    actor: UserIdentity | None = None
    organization: OrganizationIdentity | None = None


class AuditPage(BaseModel):
    items: list[AuditItem]
    next_cursor: str | None


class MembershipItem(BaseModel):
    id: int
    organization_id: int
    user_id: int
    role: Literal["owner", "admin", "member"]
    joined_at: datetime
    membership_active: bool
    quota_suspended: bool
    user_active: bool
    organization_active: bool
    user: UserIdentity
    organization: OrganizationIdentity


class MembershipPage(BaseModel):
    items: list[MembershipItem]
    next_cursor: int | None


class MonitoringComponent(BaseModel):
    key: str
    state: Literal["available", "degraded", "unavailable", "unknown"]
    checked_at: datetime
    code: str
    latency_ms: int | None = None
    counts: dict[str, int] = {}


class MonitoringResponse(BaseModel):
    generated_at: datetime
    stale: bool
    components: list[MonitoringComponent]
