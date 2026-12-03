"""Persist answer versions, source snapshots and final human decisions."""

from alembic import op
import sqlalchemy as sa

revision = "5abdaab39a71"
down_revision = "45ae43b73149"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "ticket_answers",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("ticket_id", sa.Integer, sa.ForeignKey("tickets.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("requested_by", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("origin", sa.String(6), nullable=False),
        sa.Column("generated_text", sa.Text),
        sa.Column("generation_status", sa.String(10), nullable=False),
        sa.Column("review_status", sa.String(10), nullable=False),
        sa.Column("language", sa.String(30)),
        sa.Column("model_name", sa.String(100)),
        sa.Column("model_version", sa.String(100)),
        sa.Column("prompt_version", sa.String(50)),
        sa.Column("generation_time_ms", sa.Integer),
        sa.Column("abstention_reason", sa.String(100)),
        sa.Column("error_message", sa.String(255)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("origin IN ('ai','manual')", name="ck_answer_origin"),
        sa.CheckConstraint(
            "generation_status IN ('pending','processing','generated','abstained','failed')",
            name="ck_answer_generation_status",
        ),
        sa.CheckConstraint("review_status IN ('pending','accepted','corrected','rejected')", name="ck_answer_review_status"),
    )
    op.create_index("ix_ticket_answers_ticket_id", "ticket_answers", ["ticket_id"])
    op.create_table(
        "ticket_answer_sources",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("answer_id", sa.Integer, sa.ForeignKey("ticket_answers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_id", sa.Integer, nullable=False),
        sa.Column("document_id", sa.Integer, nullable=False),
        sa.Column("document_name", sa.String(255), nullable=False),
        sa.Column("page_number", sa.Integer),
        sa.Column("section_title", sa.String(255)),
        sa.Column("retrieval_score", sa.Float, nullable=False),
        sa.Column("rank", sa.Integer, nullable=False),
        sa.Column("source_excerpt", sa.Text, nullable=False),
        sa.UniqueConstraint("answer_id", "rank", name="uq_ticket_answer_source_rank"),
    )
    op.create_table(
        "answer_reviews",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("ticket_answer_id", sa.Integer, sa.ForeignKey("ticket_answers.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("reviewed_by", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("decision", sa.String(10), nullable=False),
        sa.Column("corrected_text", sa.Text),
        sa.Column("comment", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("decision IN ('accepted','corrected','rejected','manual')", name="ck_answer_review_decision"),
    )


def downgrade():
    op.drop_table("answer_reviews")
    op.drop_table("ticket_answer_sources")
    op.drop_table("ticket_answers")
