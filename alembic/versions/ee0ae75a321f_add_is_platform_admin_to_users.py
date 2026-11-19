
"""add is_platform_admin to users

Revision ID: ee0ae75a321f
Revises: a266991e2baf
Create Date: 2026-11-18 10:08:33.909416

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "ee0ae75a321f"
down_revision: Union[str, Sequence[str], None] = "a266991e2baf"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Ajouter la colonne avec False pour les utilisateurs existants.
    op.add_column(
        "users",
        sa.Column(
            "is_platform_admin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    # Retirer le défaut SQL après avoir initialisé les anciennes lignes.
    op.alter_column(
        "users",
        "is_platform_admin",
        server_default=None,
    )

    # Garantir au maximum un Owner par organisation.
    op.create_index(
        "uq_one_owner_per_organization",
        "organization_members",
        ["organization_id"],
        unique=True,
        postgresql_where=sa.text("role = 'owner'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_one_owner_per_organization",
        table_name="organization_members",
    )

    op.drop_column("users", "is_platform_admin")
