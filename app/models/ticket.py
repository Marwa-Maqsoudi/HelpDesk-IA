
from datetime import datetime

from sqlalchemy import (
    String,
    Text,
    DateTime,
    ForeignKey,
    JSON,
    CheckConstraint,
    Boolean,
    func
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.organization import Organization
    from app.models.user import User


class Ticket(Base):
    __tablename__ = "tickets"

    # Contraintes
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'resolved', 'closed')",
            name="ck_ticket_status"
        ),
        CheckConstraint(
            "urgency IS NULL OR urgency IN ('low', 'medium', 'high', 'critical')",
            name="ck_ticket_urgency"
        ),
        CheckConstraint(
            "channel IN ('form', 'api', 'email')",
            name="ck_ticket_channel"
        ),
    )

    # Identification
    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    business_version: Mapped[int] = mapped_column(default=1, server_default="1")
    workflow_cycle: Mapped[int] = mapped_column(default=0, server_default="0")
    latest_publication_id: Mapped[int | None] = mapped_column(
        ForeignKey("ticket_publications.id", use_alter=True, name="fk_latest_ticket_publication")
    )
    archived_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    assigned_to: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    portal_origin: Mapped[str | None] = mapped_column(String(16))

    # Informations du client
    requester_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    requester_email: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    # Contenu du ticket
    subject: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    # Traitement du ticket
    status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False
    )

    category: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    intent: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    urgency: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True
    )

    language: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True
    )

    # Canal de réception
    channel: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    # Dates
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    is_deleted: Mapped[bool] = mapped_column(
    Boolean,
    default=False,
    nullable=False
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    classification_status: Mapped[str | None] = mapped_column(String(12))
    classification_run: Mapped[str | None] = mapped_column(String(32))
    classification_details: Mapped[dict | None] = mapped_column(JSON)
    classification_error: Mapped[str | None] = mapped_column(String(255))
    classified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Informations liées à l'IA
    ai_suggested_response: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    source_references: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True
    )

    ai_review_status: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True
    )

    final_response: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # Relations
    organization: Mapped["Organization"] = relationship(
        back_populates="tickets",
        foreign_keys=[organization_id]
    )

    assigned_agent: Mapped["User | None"] = relationship(
        back_populates="assigned_tickets",
        foreign_keys=[assigned_to]
    )
