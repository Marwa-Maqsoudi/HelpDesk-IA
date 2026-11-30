"""limit active members per organization

Revision ID: 2eb8ad74c921
Revises: 110886590e68
Create Date: 2026-11-30

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


revision: str = "2eb8ad74c921"
down_revision: Union[str, Sequence[str], None] = "110886590e68"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    if not context.is_offline_mode():
        duplicates = bind.execute(
            sa.text(
                "SELECT organization_id, COUNT(*) AS member_count "
                "FROM organization_members "
                "WHERE role = 'member' AND is_active IS TRUE "
                "GROUP BY organization_id "
                "HAVING COUNT(*) > 1 "
                "ORDER BY organization_id"
            )
        ).all()
        if duplicates:
            organizations = ", ".join(
                f"{row.organization_id} ({row.member_count} actifs)"
                for row in duplicates
            )
            raise RuntimeError(
                "Migration interrompue : plusieurs adhésions Member actives "
                "existent pour les organisations suivantes : "
                f"{organizations}. Corrigez ces données explicitement avant "
                "de relancer la migration. Aucune donnée n'a été modifiée."
            )

    op.create_index(
        "uq_one_active_member_per_organization",
        "organization_members",
        ["organization_id"],
        unique=True,
        postgresql_where=sa.text(
            "role = 'member' AND is_active IS TRUE"
        ),
        sqlite_where=sa.text(
            "role = 'member' AND is_active IS 1"
        ),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_one_active_member_per_organization",
        table_name="organization_members",
    )
