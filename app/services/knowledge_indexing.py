"""Index files asynchronously and finalize each attempt atomically."""

from datetime import datetime, timezone
import logging
import os
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete, select

from app.ai.retrieval.chunking import chunk_passages
from app.ai.retrieval.embeddings import encode_texts, load_embedder
from app.ai.retrieval.extraction import DocumentContentError, extract_text
from app.ai.retrieval.storage import KnowledgeStorage
from app.database import SessionLocal
from app.services.notification_service import notify_roles
from app.services.subscription_service import SubscriptionService
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.organization import Organization
from app.repositories.knowledge_repository import get_document


logger = logging.getLogger(__name__)


def storage() -> KnowledgeStorage:
    return KnowledgeStorage(Path(os.environ.get("KNOWLEDGE_STORAGE_DIR", "data/private-knowledge")))


def max_file_bytes() -> int:
    return int(os.environ.get("KNOWLEDGE_MAX_BYTES", 10 * 1024 * 1024))


def model_settings() -> tuple[Path, str]:
    return (
        Path(os.environ.get("EMBEDDING_MODEL_DIR", "data/models/minilm")),
        os.environ.get("EMBEDDING_MODEL_ID", "multilingual-minilm-l12-v2"),
    )


def enqueue_index(organization_id: int, document_id: int) -> None:
    from redis import Redis
    from rq import Queue, Retry

    redis = Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
                           socket_connect_timeout=3, socket_timeout=5)
    Queue("knowledge", connection=redis).enqueue(
        index_document, organization_id, document_id, job_timeout=300, retry=Retry(max=2)
    )


def index_document(organization_id: int, document_id: int) -> None:
    attempt = uuid4().hex
    with SessionLocal.begin() as db:
        organization = db.get(Organization, organization_id, with_for_update=True)
        if organization is None or not organization.is_active:
            return
        SubscriptionService(db, organization_id).effective()
        document = get_document(db, organization_id, document_id, lock=True)
        if (
            document is None or document.quota_suspended
            or document.status not in {"pending", "failed"}
        ):
            return
        document.status = "processing"
        document.processing_token = attempt
        document.error_message = None
        storage_key, file_type = document.storage_key, document.file_type

    try:
        content = storage().read(organization_id, storage_key, max_file_bytes())
        passages = extract_text(content, file_type)
        model_path, model_id = model_settings()
        model = load_embedder(model_path)
        capacity = model.max_seq_length - model.tokenizer.num_special_tokens_to_add(pair=False)
        if capacity < 8:
            raise ValueError("Le modèle d'embedding ne dispose pas d'une fenêtre suffisante.")
        max_tokens = min(112, capacity)
        chunks = chunk_passages(
            passages, model.tokenizer, max_tokens=max_tokens,
            overlap=min(20, max_tokens // 4),
        )
        if not chunks:
            raise DocumentContentError("Le tokenizer n'a produit aucun fragment.")
        embeddings = encode_texts(model, [chunk.text for chunk in chunks])

        with SessionLocal.begin() as db:
            organization = db.get(Organization, organization_id, with_for_update=True)
            if organization is not None and organization.is_active:
                SubscriptionService(db, organization_id).effective()
            document = get_document(db, organization_id, document_id, lock=True)
            if document is None or document.quota_suspended or document.processing_token != attempt:
                return
            if organization is None or not organization.is_active:
                document.status = "failed"
                document.error_message = "Organisation inactive."
                document.processing_token = None
                return
            db.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id))
            db.add_all([
                KnowledgeChunk(
                    document_id=document_id, content=chunk.text, chunk_index=chunk.index,
                    page_number=chunk.page_number, section_title=chunk.section_title,
                    token_count=chunk.token_count, embedding=vector, embedding_model=model_id,
                )
                for chunk, vector in zip(chunks, embeddings, strict=True)
            ])
            document.status = "ready"
            document.processed_at = datetime.now(timezone.utc)
            document.processing_token = None
            notify_roles(db, f"index:{document_id}:{attempt}", "document_indexed", organization_id,
                         ("admin", "owner"), data={"document_id": document_id})
    except Exception as error:
        with SessionLocal.begin() as db:
            document = get_document(db, organization_id, document_id, lock=True)
            if document is not None and document.processing_token == attempt:
                document.status = "failed"
                document.processing_token = None
                document.error_message = (
                    str(error) if isinstance(error, DocumentContentError)
                    else "Le traitement documentaire a échoué."
                )
                notify_roles(db, f"index:{document_id}:{attempt}", "document_index_failed", organization_id,
                             ("admin", "owner"), data={"document_id": document_id})
        logger.warning("Indexation en échec pour le document %s (%s).",
                       document_id, type(error).__name__)
        if not isinstance(error, DocumentContentError):
            raise
