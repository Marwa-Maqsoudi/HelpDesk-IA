from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class TicketAnswer(Base):
    __tablename__ = "ticket_answers"
    __table_args__ = (
        CheckConstraint("origin IN ('ai','manual')", name="ck_answer_origin"),
        CheckConstraint(
            "generation_status IN ('pending','processing','generated','abstained','failed')",
            name="ck_answer_generation_status",
        ),
        CheckConstraint("review_status IN ('pending','accepted','corrected','rejected')", name="ck_answer_review_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="RESTRICT"), index=True)
    requested_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    origin: Mapped[str] = mapped_column(String(6))
    content: Mapped[list | None] = mapped_column(JSON)
    rag_dependencies: Mapped[list | None] = mapped_column(JSON)
    obsolete_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    workflow_cycle: Mapped[int | None]
    validated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    generated_text: Mapped[str | None] = mapped_column(Text)
    generation_status: Mapped[str] = mapped_column(String(10))
    review_status: Mapped[str] = mapped_column(String(10), default="pending")
    language: Mapped[str | None] = mapped_column(String(30))
    model_name: Mapped[str | None] = mapped_column(String(100))
    model_version: Mapped[str | None] = mapped_column(String(100))
    prompt_version: Mapped[str | None] = mapped_column(String(50))
    generation_time_ms: Mapped[int | None]
    abstention_reason: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    sources: Mapped[list["TicketAnswerSource"]] = relationship(order_by="TicketAnswerSource.rank")


    @property
    def requires_human_review(self) -> bool:
        return self.origin == "ai" and self.review_status == "pending"


class TicketAnswerSource(Base):
    __tablename__ = "ticket_answer_sources"
    __table_args__ = (UniqueConstraint("answer_id", "rank", name="uq_ticket_answer_source_rank"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("ticket_answers.id", ondelete="CASCADE"))
    # Snapshot identifiers survive reindexing and removal of old chunks.
    chunk_id: Mapped[int]
    document_id: Mapped[int]
    document_name: Mapped[str] = mapped_column(String(255))
    page_number: Mapped[int | None]
    section_title: Mapped[str | None] = mapped_column(String(255))
    retrieval_score: Mapped[float]
    rank: Mapped[int]
    source_excerpt: Mapped[str] = mapped_column(Text)


class AnswerReview(Base):
    __tablename__ = "answer_reviews"
    __table_args__ = (
        CheckConstraint("decision IN ('accepted','corrected','rejected','manual')", name="ck_answer_review_decision"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_answer_id: Mapped[int] = mapped_column(
        ForeignKey("ticket_answers.id", ondelete="CASCADE"), unique=True
    )
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    decision: Mapped[str] = mapped_column(String(10))
    corrected_text: Mapped[str | None] = mapped_column(Text)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
