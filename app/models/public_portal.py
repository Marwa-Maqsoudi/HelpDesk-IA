from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PublicDeposit(Base):
    __tablename__ = "public_deposits"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    email: Mapped[str] = mapped_column(String(255))
    name: Mapped[str | None] = mapped_column(String(150))
    subject: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    locale: Mapped[str] = mapped_column(String(2))
    confirmation_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ticket_id: Mapped[int | None] = mapped_column(ForeignKey("tickets.id"), unique=True)


class PublicTracking(Base):
    __tablename__ = "public_tracking"
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), primary_key=True)
    reference: Mapped[str] = mapped_column(String(32), unique=True)
    verified_email: Mapped[str] = mapped_column(String(255))
    locale: Mapped[str] = mapped_column(String(2))
    link_hash: Mapped[str] = mapped_column(String(64), unique=True)
    link_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_recovery_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PublicTrackingSession(Base):
    __tablename__ = "public_tracking_sessions"
    session_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("public_tracking.ticket_id"), index=True)
    link_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class PortalMail(Base):
    __tablename__ = "portal_mail"
    __table_args__ = (UniqueConstraint("dedup_key", name="uq_portal_mail_dedup"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    dedup_key: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(16))
    deposit_id: Mapped[int | None] = mapped_column(ForeignKey("public_deposits.id"))
    ticket_id: Mapped[int | None] = mapped_column(ForeignKey("public_tracking.ticket_id"), index=True)
    nonce: Mapped[str | None] = mapped_column(String(64))
    token_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(default=0)
    last_error: Mapped[str | None] = mapped_column(String(100))
