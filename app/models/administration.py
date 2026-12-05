"""Administrative audit and shared monitoring state."""
from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Index, String, event, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint("actor_type IN ('user', 'system')", name="ck_audit_actor_type"),
        Index("ix_audit_occurrence", "occurred_at", "id"),
        Index("ix_audit_organization", "organization_id", "occurred_at", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actor_type: Mapped[str] = mapped_column(String(12))
    actor_id: Mapped[int | None]
    action: Mapped[str] = mapped_column(String(48))
    resource_type: Mapped[str] = mapped_column(String(32))
    resource_id: Mapped[int]
    organization_id: Mapped[int | None]
    result: Mapped[str] = mapped_column(String(16))
    source_type: Mapped[str | None] = mapped_column(String(32))
    source_id: Mapped[int | None]
    details: Mapped[dict] = mapped_column(JSON)


@event.listens_for(AuditEvent, "before_update")
@event.listens_for(AuditEvent, "before_delete")
def reject_audit_mutation(*_):
    raise ValueError("Audit events are append-only")


class MonitoringSnapshot(Base):
    __tablename__ = "monitoring_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    components: Mapped[dict] = mapped_column(JSON)


class MonitoringHeartbeat(Base):
    __tablename__ = "monitoring_heartbeats"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    succeeded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    data: Mapped[dict] = mapped_column(JSON)


class MonitoringIncident(Base):
    __tablename__ = "monitoring_incidents"
    __table_args__ = (Index("ix_monitoring_incident_component", "component", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    component: Mapped[str] = mapped_column(String(48))
    code: Mapped[str] = mapped_column(String(48))
    consecutive_bad: Mapped[int]
    consecutive_good: Mapped[int]
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
