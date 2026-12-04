"""Add durable A5 inbox and mail dispatches without historical replay."""
import sqlalchemy as sa
from alembic import op

revision = "d51e79ac642b"
down_revision = "b6c9e203f471"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_key", sa.String(160), nullable=False),
        sa.Column("recipient_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE")),
        sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("tickets.id", ondelete="CASCADE")),
        sa.Column("required_role", sa.String(12)),
        sa.Column("scope", sa.String(16), nullable=False),
        sa.Column("kind", sa.String(48), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("event_key", "recipient_id", name="uq_notification_event_recipient"),
        sa.CheckConstraint("scope IN ('organization', 'platform', 'personal')", name="ck_notification_scope"),
    )
    op.create_index("ix_notification_recipient_cursor", "notifications", ["recipient_id", "id"])
    op.create_table(
        "mail_dispatches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_key", sa.String(160), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=False),
        sa.Column("nonce", sa.String(64)),
        sa.Column("locale", sa.String(2), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("discarded_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(64)),
        sa.UniqueConstraint("event_key", name="uq_mail_dispatch_event"),
    )
    op.create_index("ix_mail_dispatch_due", "mail_dispatches", ["due_at", "id"])


def downgrade():
    raise RuntimeError("La conservation des notifications et des envois A5 impose une reprise vers l’avant.")
