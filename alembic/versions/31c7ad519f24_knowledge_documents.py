"""Add tenant knowledge documents and pgvector fragments."""

from alembic import op
import sqlalchemy as sa

revision = "31c7ad519f24"
down_revision = "7cb29c162af1"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("uploaded_by", sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("file_type", sa.String(3), nullable=False),
        sa.Column("file_size", sa.Integer, nullable=False),
        sa.Column("storage_key", sa.String(40), nullable=False, unique=True),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("processing_token", sa.String(32)),
        sa.Column("error_message", sa.String(500)),
        sa.Column("is_active", sa.Boolean, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('pending','processing','ready','failed')", name="ck_knowledge_status"),
        sa.CheckConstraint("file_type IN ('pdf','md') AND file_size > 0", name="ck_knowledge_file"),
    )
    op.create_index("ix_knowledge_documents_org_status", "knowledge_documents", ["organization_id", "status"])
    op.create_index(
        "uq_knowledge_documents_active_checksum", "knowledge_documents",
        ["organization_id", "checksum"], unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("document_id", sa.Integer, sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("chunk_index", sa.Integer, nullable=False),
        sa.Column("page_number", sa.Integer),
        sa.Column("section_title", sa.String(255)),
        sa.Column("token_count", sa.Integer, nullable=False),
        sa.Column("embedding_model", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_knowledge_chunk_index"),
        sa.CheckConstraint(
            "chunk_index >= 0 AND token_count > 0 AND (page_number IS NULL OR page_number > 0)",
            name="ck_knowledge_chunk_metadata",
        ),
    )
    op.execute("ALTER TABLE knowledge_chunks ADD COLUMN embedding vector(384) NOT NULL")


def downgrade():
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_documents")
