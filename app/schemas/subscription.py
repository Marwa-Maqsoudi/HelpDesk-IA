from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, PositiveInt, computed_field, field_validator, model_validator


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    @field_validator("starts_at", "ends_at", "created_at", "confirmed_at", "occurred_at",
                     "period_end", "reset_at", check_fields=False)
    @classmethod
    def normalize_timestamp(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


class PlanResponse(Output):
    code: Literal["free", "pro"]
    name: str
    price: Decimal
    currency: str
    tickets: int
    documents: int
    admins: int
    agents: int
    dashboard: str
    owners: Literal[1] = 1

    @computed_field
    @property
    def capabilities(self) -> dict[str, bool]:
        return dict(classification=True, rag=True, generation=True, human_review=True)


class SubscriptionResponse(Output):
    organization_id: int
    plan: PlanResponse
    starts_at: datetime
    ends_at: datetime | None
    cancel_at_end: bool
    status: Literal["active"] = "active"
    membership_suspended: bool = False
    can_renew: bool = False


class TicketUsage(Output):
    limit: int
    used: int
    remaining: int
    reset_at: datetime
    over_limit: bool


class ResourceUsage(Output):
    limit: int
    operational: int
    suspended: int
    over_limit: bool


class UsageResponse(Output):
    tickets: TicketUsage
    documents: ResourceUsage
    admins: ResourceUsage
    agents: ResourceUsage
    required_actions: list[str]


class PaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    result: Literal["success", "failed"]


class PaymentResponse(Output):
    id: int
    organization_id: int
    operation: str
    status: str
    amount: Decimal
    currency: str
    reference: str
    created_at: datetime
    confirmed_at: datetime | None
    mode: Literal['academic']
    simulated: bool = True

    @computed_field
    @property
    def failure_code(self) -> str | None:
        return "simulated_payment_failed" if self.status == "failed" else None


class PaymentSummary(Output):
    successful: int
    failed: int
    successful_amount_mad: Decimal


class HistoryResponse(Output):
    id: int
    old_plan: str | None
    new_plan: str
    event: str
    actor_id: int | None
    payment_id: int | None
    occurred_at: datetime
    period_end: datetime | None


class MemberSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    admin_ids: list[PositiveInt] | None = None
    agent_ids: list[PositiveInt] | None = None

    @model_validator(mode="after")
    def has_category(self):
        if self.admin_ids is None and self.agent_ids is None:
            raise ValueError("Indiquez au moins une catégorie à régulariser.")
        return self


class DocumentSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_ids: list[PositiveInt]


class ComplianceItem(Output):
    id: int
    suspended: bool
    filename: str | None = None
    user_id: int | None = None


class ComplianceResponse(Output):
    usage: UsageResponse
    membership_suspended: bool
    admins: list[ComplianceItem]
    agents: list[ComplianceItem]
    documents: list[ComplianceItem]
