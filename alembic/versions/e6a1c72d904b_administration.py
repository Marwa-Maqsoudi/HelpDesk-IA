"""Persist A6 audit records and monitoring state."""
import sqlalchemy as sa
from alembic import op

revision = "e6a1c72d904b"
down_revision = "d51e79ac642b"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("actor_type", sa.String(12), nullable=False),
        sa.Column("actor_id", sa.Integer()),
        sa.Column("action", sa.String(48), nullable=False),
        sa.Column("resource_type", sa.String(32), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Integer()),
        sa.Column("result", sa.String(16), nullable=False),
        sa.Column("source_type", sa.String(32)),
        sa.Column("source_id", sa.Integer()),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.CheckConstraint("actor_type IN ('user', 'system')", name="ck_audit_actor_type"),
    )
    op.create_index("ix_audit_occurrence", "audit_events", ["occurred_at", "id"])
    op.create_index("ix_audit_organization", "audit_events", ["organization_id", "occurred_at", "id"])
    op.execute("""
        CREATE FUNCTION reject_audit_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit_events is append-only' USING ERRCODE = '55000';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER protect_audit_events BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_events
        FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_mutation()
    """)
    op.create_table(
        "monitoring_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("components", sa.JSON(), nullable=False),
    )
    op.create_table(
        "monitoring_heartbeats",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("succeeded_at", sa.DateTime(timezone=True)),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.create_table(
        "monitoring_incidents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("component", sa.String(48), nullable=False),
        sa.Column("code", sa.String(48), nullable=False),
        sa.Column("consecutive_bad", sa.Integer(), nullable=False),
        sa.Column("consecutive_good", sa.Integer(), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True)),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_monitoring_incident_component", "monitoring_incidents", ["component", "id"])


def downgrade():
    raise RuntimeError("Le journal administratif exige une reprise vers l’avant.")
