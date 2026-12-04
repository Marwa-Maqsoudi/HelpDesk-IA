from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator


class AnswerNote(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    comment: str | None = Field(None, max_length=2000)


class RichRun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=2000)
    marks: list[Literal["bold", "italic", "underline"]] = Field(default_factory=list, max_length=3)
    href: HttpUrl | None = None

    @field_validator("href")
    @classmethod
    def secure_href(cls, value):
        if value is not None and (value.scheme != "https" or value.username or value.password):
            raise ValueError("Un lien HTTPS sans identifiants est requis.")
        return value


class RichBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["paragraph", "ordered_item", "unordered_item"]
    runs: list[RichRun] = Field(min_length=1, max_length=40)


class ManualAnswer(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    text: str | None = Field(None, min_length=1, max_length=12000)
    content: list[RichBlock] | None = Field(None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def validate_content(self):
        if (self.text is None) == (self.content is None):
            raise ValueError("Indiquez un texte ou un contenu structuré.")
        if self.content is not None and not (1 <= len(self.plain_text()) <= 12000 and self.plain_text().strip()):
            raise ValueError("Contenu vide ou trop long.")
        return self

    def plain_text(self) -> str:
        return self.text if self.content is None else "\n".join(
            "".join(run.text for run in block.runs) for block in self.content
        )

    def structured(self):
        return [block.model_dump(mode="json") for block in self.content] if self.content else None


class CorrectAnswer(ManualAnswer):
    comment: str | None = Field(None, max_length=2000)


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
    content: list[RichBlock] | None = None
    validated_at: datetime | None = None
    obsolete_at: datetime | None = None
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
