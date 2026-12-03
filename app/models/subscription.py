from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, UniqueConstraint, CheckConstraint, event, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Plan(Base):
    __tablename__ = "plans"
    code: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str] = mapped_column(String(20))
    price: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    currency: Mapped[str] = mapped_column(String(3))
    tickets: Mapped[int]
    documents: Mapped[int]
    admins: Mapped[int]
    agents: Mapped[int]
    dashboard: Mapped[str] = mapped_column(String(20))


PLAN_ROWS = (
    dict(code="free", name="Free", price=Decimal("0.00"), currency="MAD",
         tickets=200, documents=20, admins=1, agents=1, dashboard="standard"),
    dict(code="pro", name="Pro", price=Decimal("99.00"), currency="MAD",
         tickets=10000, documents=500, admins=5, agents=20, dashboard="advanced"),
)


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint("(plan_code = 'free' AND ends_at IS NULL AND NOT cancel_at_end) OR "
                        "(plan_code = 'pro' AND ends_at IS NOT NULL AND ends_at > starts_at)", name="ck_subscription_period"),
    )
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True)
    plan_code: Mapped[str] = mapped_column(ForeignKey("plans.code"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    admin_selection_required: Mapped[bool] = mapped_column(default=False, server_default=false())
    agent_selection_required: Mapped[bool] = mapped_column(default=False, server_default=false())
    document_selection_required: Mapped[bool] = mapped_column(default=False, server_default=false())
    cancel_at_end: Mapped[bool] = mapped_column(Boolean, default=False)


class MonthlyUsage(Base):
    __tablename__ = "monthly_usage"
    __table_args__ = (CheckConstraint("tickets >= 0", name="ck_monthly_usage_tickets"),)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True)
    month: Mapped[date] = mapped_column(primary_key=True)
    tickets: Mapped[int]


class SimulatedPayment(Base):
    __tablename__ = "simulated_payments"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_simulated_payment_key"),
        CheckConstraint("operation IN ('upgrade', 'renew') AND status IN ('success', 'failed')",
                        name="ck_simulated_payment_result"),
        CheckConstraint("mode = 'academic' AND amount >= 0", name="ck_simulated_payment_mode"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("subscriptions.organization_id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    mode: Mapped[str] = mapped_column(String(10), default="academic", server_default="academic")
    operation: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(10))
    amount: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    currency: Mapped[str] = mapped_column(String(3))
    reference: Mapped[str] = mapped_column(String(36), unique=True)
    idempotency_key: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SubscriptionHistory(Base):
    __tablename__ = "subscription_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("subscriptions.organization_id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("simulated_payments.id", ondelete="SET NULL"))
    old_plan: Mapped[str | None] = mapped_column(ForeignKey("plans.code"))
    new_plan: Mapped[str] = mapped_column(ForeignKey("plans.code"))
    event: Mapped[str] = mapped_column(String(24))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SubscriptionNotification(Base):
    __tablename__ = "subscription_notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("subscriptions.organization_id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(128), unique=True)
    event: Mapped[str] = mapped_column(String(24))
    subject: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(String(2500))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    canceled: Mapped[bool] = mapped_column(default=False)
    attempts: Mapped[int] = mapped_column(default=0)
    last_error: Mapped[str | None] = mapped_column(String(100))

@event.listens_for(Plan.__table__, "after_create")
def seed_sqlite_plans(table, connection, **_kwargs):
    if connection.dialect.name == "sqlite":
        connection.execute(table.insert(), list(PLAN_ROWS))
