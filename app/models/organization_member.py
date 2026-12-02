
from datetime import datetime


from sqlalchemy import (
    String,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    Index,
    text,
    func
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.organization import Organization


class OrganizationMember(Base):
    __tablename__ = "organization_members"

    # Contraintes
    __table_args__ = (
        # Un utilisateur ne peut avoir qu'une adhésion
        # par organisation.
        UniqueConstraint(
            "user_id",
            "organization_id",
            name="uq_user_organization"
        ),

        # Limiter les rôles autorisés.
        CheckConstraint(
            "role IN ('owner', 'admin', 'member')",
            name="ck_organization_member_role"
        ),

        # Au maximum un Owner par organisation.
        Index(
            "uq_one_owner_per_organization",
            "organization_id",
            unique=True,
            postgresql_where=text("role = 'owner'"),
            sqlite_where=text("role = 'owner'"),
        ),
        # Preserve inactive membership history while limiting active Members.
        Index(
            "uq_one_active_member_per_organization",
            "organization_id",
            unique=True,
            postgresql_where=text("role = 'member' AND is_active IS TRUE"),
            sqlite_where=text("role = 'member' AND is_active IS 1"),
        ),
    )


    # Identification
    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    # Clés étrangères
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Rôle
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # Dates et état
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),  #server_default:Donne automatiquement True à is_active côté PostgreSQL
        nullable=False
    )

    # Relations
    user: Mapped["User"] = relationship(
        back_populates="organization_memberships"
    )

    organization: Mapped["Organization"] = relationship(
        back_populates="memberships"
    )
