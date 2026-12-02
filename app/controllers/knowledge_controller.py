from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.ai.retrieval.extraction import DocumentContentError
from app.controllers.user_controller import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.knowledge import (
    DocumentStatus, KnowledgeDocumentResponse, KnowledgeSearchPassage, KnowledgeSearchRequest,
)
from app.services.knowledge_indexing import max_file_bytes
from app.services.knowledge_service import KnowledgeService


router = APIRouter(
    prefix="/organizations/{organization_id}/knowledge",
    tags=["Knowledge"],
)


def get_knowledge_service(
    organization_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> KnowledgeService:
    return KnowledgeService(db, user.id, organization_id)


Service = Annotated[KnowledgeService, Depends(get_knowledge_service)]


@router.post("/documents", response_model=KnowledgeDocumentResponse, status_code=202)
def upload_document(file: UploadFile, service: Service):
    limit = max_file_bytes()
    if file.size is not None and file.size > limit:
        raise HTTPException(413, "Fichier trop volumineux.")
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, "Fichier trop volumineux.")
    try:
        return service.upload(file.filename or "", content)
    except DocumentContentError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/documents", response_model=list[KnowledgeDocumentResponse])
def list_documents(
    service: Service, status: DocumentStatus | None = None,
    skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
):
    return service.list_documents(status, skip, limit)


@router.get("/documents/{document_id}", response_model=KnowledgeDocumentResponse)
def get_document(document_id: int, service: Service):
    return service.get_document(document_id)


@router.delete("/documents/{document_id}", status_code=204)
def disable_document(document_id: int, service: Service):
    service.disable(document_id)


@router.post("/documents/{document_id}/reprocess", response_model=KnowledgeDocumentResponse, status_code=202)
def reprocess_document(document_id: int, service: Service):
    return service.reprocess(document_id)


@router.post("/search", response_model=list[KnowledgeSearchPassage])
def search(payload: KnowledgeSearchRequest, service: Service):
    return service.search(payload.question, payload.limit)
