"""Public contracts for the bounded A4 analytics endpoints."""
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.schemas.subscription import UsageResponse
from app.schemas.ticket import TicketStatus


class Window(BaseModel):
    start: date
    end: date


class TicketCounts(BaseModel):
    total: int
    by_status: dict[str, int]
    unassigned: int
    by_urgency: dict[str, int]


class RecentTicket(BaseModel):
    id: int
    subject: str
    assigned_to: int | None
    updated_at: datetime
    status: TicketStatus
    urgency: str | None
    created_at: datetime


class Activity(BaseModel):
    ticket_id: int
    kind: str
    at: datetime


class SeriesPoint(BaseModel):
    day: date
    received: int
    resolved: int


class AgentLoad(BaseModel):
    agent_id: int
    active_tickets: int
    resolved_tickets: int


class Duration(BaseModel):
    average_seconds: float | None
    samples: int


class AIStatistics(BaseModel):
    pipeline_events: dict[str, int]
    generated: int
    accepted: int
    corrected: int
    rejected: int
    abstentions: int
    failed_attempts: int
    exhausted_runs: int
    failed_proposals: int
    reviewed: int
    acceptance_rate: float | None


class Advanced(BaseModel):
    timeline: list[SeriesPoint]
    by_category: dict[str, int]
    by_language: dict[str, int]
    by_urgency: dict[str, int]
    agent_load: list[AgentLoad]
    first_response: Duration
    resolution: Duration
    ai: AIStatistics


class DocumentCounts(BaseModel):
    total: int
    suspended: int
    operational_by_status: dict[str, int]


class OrganizationStatistics(BaseModel):
    organization_id: int
    window: Window
    plan: Literal["free", "pro"]
    tickets: TicketCounts
    operational_tickets: TicketCounts
    recent_tickets: list[RecentTicket]
    operational_members: int
    documents: DocumentCounts
    usage: UsageResponse
    advanced: Advanced | None


class PersonalStatistics(BaseModel):
    organization_id: int
    window: Window
    plan: Literal["free", "pro"]
    tickets: TicketCounts
    operational_tickets: TicketCounts
    recent_activity: list[Activity]
    advanced: Advanced | None


class PlatformPoint(BaseModel):
    day: date
    organizations_created: int
    requests_received: int
    tickets_received: int
    simulated_transactions: int


class PlatformStatistics(BaseModel):
    window: Window
    organizations: dict[str, int]
    users: dict[str, int]
    memberships: dict[str, int]
    organization_requests: dict[str, int]
    plans: dict[str, int]
    subscriptions: dict[str, int]
    subscription_expirations: int
    simulated_payments: dict[str, int]
    successful_simulated_amount_mad: Decimal
    tickets: TicketCounts
    operational_tickets: TicketCounts
    archived_tickets: int
    timeline: list[PlatformPoint]
