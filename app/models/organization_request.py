
from datetime import datetime

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    Text,
    CheckConstraint,
    Index,
    text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class OrganizationRequest(Base):
    __tablename__ = "organization_requests"

    __table_args__ = (
        Index(
            "uq_organization_requests_pending_applicant",
            "applicant_email",
            unique=True,
            postgresql_where=text("status = 'pending' AND applicant_email IS NOT NULL"),
            sqlite_where=text("status = 'pending' AND applicant_email IS NOT NULL"),
        ),  #impose à PostgreSQL de n'accepter que trois valeurs pour status
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_organization_request_status",
        ),
    )

    # Identifiant de la demande
    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    # Nom de l'organisation
    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    # Email professionnel de l'organisation
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # id de l'utilisateur qui a fait la demande
    requested_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),  #ondelete="RESTRICT" : empêche la suppression d'un utilisateur qui possède encore cette demande.
                # ForeignKey("users.id") : référence la colonne id de la table users
        nullable=True,
        index=True, # facilite la recherche des demandes par utilisateur
    )

    applicant_name: Mapped[str | None] = mapped_column(String(150))
    applicant_email: Mapped[str | None] = mapped_column(String(255))
    applicant_password_hash: Mapped[str | None] = mapped_column(String(255))
    slug: Mapped[str | None] = mapped_column(String(100))
    logo_url: Mapped[str | None] = mapped_column(String(500))

    # Statut de la demande 
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        nullable=False,
    )

    # id de l'utilisateur qui a approuvé ou rejeté la demande
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), # Si l'utilisateur qui a examiné la demande est supprimé, PostgreSQL met cette référence à NULL, au lieu de supprimer la demande.
        nullable=True,
    )

    # Date d'examen de la demande
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Motif du refus
    rejection_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Organisation créée après approbation
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), # ondelete="SET NULL" permet de conserver la demande si l'organisation liée est supprimée
        nullable=True,
    )

    # Date de création de la demande
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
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
