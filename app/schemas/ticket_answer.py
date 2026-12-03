from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AnswerNote(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    comment: str | None = Field(None, max_length=2000)


class CorrectAnswer(AnswerNote):
    text: str = Field(min_length=1, max_length=12000)


class ManualAnswer(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    text: str = Field(min_length=1, max_length=12000)


class AnswerSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    chunk_id: int
    document_id: int
    document_name: str
    page_number: int | None
    section_title: str | None
    retrieval_score: float
    rank: int
    source_excerpt: str


class TicketAnswerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    origin: Literal["ai", "manual"]
    generation_status: str
    review_status: str
    generated_text: str | None
    language: str | None
    model_name: str | None
    model_version: str | None
    prompt_version: str | None
    generation_time_ms: int | None
    abstention_reason: str | None
    error_message: str | None
    requires_human_review: bool = True
    created_at: datetime
    updated_at: datetime
    sources: list[AnswerSourceResponse]


class AnswerReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_answer_id: int
    reviewed_by: int | None
    decision: str
    corrected_text: str | None
    comment: str | None
    created_at: datetime
