"""Tenant-owned documents and their text fragments."""

from datetime import datetime

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Index, JSON,
    String, Text, UniqueConstraint, cast, func, text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import UserDefinedType

from app.database import Base


class Vector384(UserDefinedType):
    """PostgreSQL pgvector transport with an explicit fixed dimension."""

    cache_ok = True

    def get_col_spec(self, **_kwargs):
        return "vector(384)"

    def bind_processor(self, _dialect):
        def bind(value):
            return None if value is None else "[" + ",".join(map(str, value)) + "]"
        return bind

    def bind_expression(self, bindvalue):
        return cast(bindvalue, self)

    def result_processor(self, _dialect, _column_type):
        def parse(value):
            return None if value is None else [float(x) for x in value[1:-1].split(",")]
        return parse


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint("status IN ('pending','processing','ready','failed')", name="ck_knowledge_status"),
        CheckConstraint("file_type IN ('pdf','md') AND file_size > 0", name="ck_knowledge_file"),
        Index("ix_knowledge_documents_org_status", "organization_id", "status"),
        Index(
            "uq_knowledge_documents_active_checksum", "organization_id", "checksum",
            unique=True, postgresql_where=text("is_active IS TRUE"),
            sqlite_where=text("is_active IS TRUE"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    filename: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(3))
    file_size: Mapped[int]
    storage_key: Mapped[str] = mapped_column(String(40), unique=True)
    checksum: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(10), default="pending")
    quota_suspended: Mapped[bool] = mapped_column(default=False, server_default=text('false'))
    processing_token: Mapped[str | None] = mapped_column(String(32))
    error_message: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_knowledge_chunk_index"),
        CheckConstraint(
            "chunk_index >= 0 AND token_count > 0 AND (page_number IS NULL OR page_number > 0)",
            name="ck_knowledge_chunk_metadata",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("knowledge_documents.id", ondelete="CASCADE"))
    content: Mapped[str] = mapped_column(Text)
    chunk_index: Mapped[int]
    page_number: Mapped[int | None]
    section_title: Mapped[str | None] = mapped_column(String(255))
    token_count: Mapped[int]
    embedding: Mapped[list[float]] = mapped_column(Vector384().with_variant(JSON(), "sqlite"))
    embedding_model: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
