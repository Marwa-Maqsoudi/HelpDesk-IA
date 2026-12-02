"""Store classification state and provenance alongside existing ticket fields."""

from alembic import op
import sqlalchemy as sa

revision = "45ae43b73149"
down_revision = "31c7ad519f24"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tickets", sa.Column("classification_status", sa.String(12)))
    op.add_column("tickets", sa.Column("classification_run", sa.String(32)))
    op.add_column("tickets", sa.Column("classification_details", sa.JSON()))
    op.add_column("tickets", sa.Column("classification_error", sa.String(255)))
    op.add_column("tickets", sa.Column("classified_at", sa.DateTime(timezone=True)))
    op.create_check_constraint(
        "ck_ticket_classification_status", "tickets",
        "classification_status IS NULL OR classification_status IN ('pending','processing','classified','failed')",
    )


def downgrade():
    op.drop_constraint("ck_ticket_classification_status", "tickets", type_="check")
    for name in ("classified_at", "classification_error", "classification_details", "classification_run", "classification_status"):
        op.drop_column("tickets", name)
