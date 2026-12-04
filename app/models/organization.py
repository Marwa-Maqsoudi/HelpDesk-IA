
from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, Boolean, DateTime, Text, func

from app.database import Base
from typing import TYPE_CHECKING

# importer ces classes pour les outils de verification de types sans effectuer ces imports à l'exécution
if TYPE_CHECKING:
    from app.models.organization_member import OrganizationMember
    from app.models.ticket import Ticket


class Organization(Base):
    __tablename__ = "organizations"

    # Identification
    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    slug: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        index=True,
        nullable=False
    )

    public_description: Mapped[str | None] = mapped_column(Text)
    managed_logo_key: Mapped[str | None] = mapped_column(String(36), unique=True)

    logo_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    # État de l'organisation
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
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
        onupdate=func.now(),  #mettre à jour la date lorsque la ligne est modifiée via SQLAlchemy
        nullable=False
    )

    #le type d'organisation
    organization_type: Mapped[str] = mapped_column(
    String(100),
    nullable=False
    )

    # Description de l'organisation
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    # Relations
    memberships: Mapped[list["OrganizationMember"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

    tickets: Mapped[list["Ticket"]] = relationship(
        back_populates="organization",
        foreign_keys="Ticket.organization_id"
    )
