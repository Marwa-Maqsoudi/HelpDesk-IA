from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


DocumentStatus = Literal["pending", "processing", "ready", "failed"]


class KnowledgeDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    uploaded_by: int | None
    filename: str
    file_type: Literal["pdf", "md"]
    file_size: int
    quota_suspended: bool = False
    status: DocumentStatus
    error_message: str | None
    created_at: datetime
    updated_at: datetime
    processed_at: datetime | None


class KnowledgeSearchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=5, ge=1, le=20)


class KnowledgeSearchPassage(BaseModel):
    chunk_id: int
    document_id: int
    document_name: str
    page_number: int | None
    section_title: str | None
    content: str
    score: float
    rank: int
