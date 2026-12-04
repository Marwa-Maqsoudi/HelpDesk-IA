from uuid import uuid4

from app.services.notification_service import notify_roles
from app.services.subscription_service import SubscriptionService, problem
"""Authorize tenant knowledge operations, then manage indexing and retrieval."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import logging
import os

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.retrieval.embeddings import EmbeddingUnavailable, encode_texts, load_embedder
from app.ai.retrieval.extraction import validate_upload
from app.models.knowledge import KnowledgeDocument
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.user import User
from app.repositories import knowledge_repository as repository
from app.schemas.knowledge import KnowledgeSearchPassage
from app.services import knowledge_indexing as indexing


logger = logging.getLogger(__name__)


class KnowledgeService:
    def __init__(self, db: Session, actor_id: int, organization_id: int):
        self.db = db
        self.actor_id = actor_id
        self.organization_id = organization_id

    def authorize(self, *, manage: bool = False) -> None:
        org = self.db.get(Organization, self.organization_id, populate_existing=True, with_for_update=True)
        actor = self.db.get(User, self.actor_id, populate_existing=True, with_for_update=manage)
        if org is None:
            raise HTTPException(404, "Organisation introuvable.")
        if not org.is_active or actor is None or not actor.is_active:
            raise HTTPException(403, "Organisation ou compte inactif.")
        statement = select(OrganizationMember).where(
            OrganizationMember.organization_id == self.organization_id,
            OrganizationMember.user_id == self.actor_id,
            OrganizationMember.is_active.is_(True),
        )
        if manage:
            statement = statement.with_for_update()
        membership = self.db.scalar(statement.execution_options(populate_existing=True))
        if membership is None or (manage and membership.role not in {"owner", "admin"}):
            raise HTTPException(403, "Adhésion ou rôle insuffisant.")
        SubscriptionService(self.db, self.organization_id).require_operational(membership)

    def list_documents(self, status: str | None, skip: int, limit: int):
        self.authorize()
        statement = repository.document_query(self.organization_id)
        if status is not None:
            statement = statement.where(KnowledgeDocument.status == status)
        return self.db.scalars(
            statement.order_by(KnowledgeDocument.id.desc()).offset(skip).limit(limit)
        ).all()

    def get_document(self, document_id: int, *, manage: bool = False) -> KnowledgeDocument:
        self.authorize(manage=manage)
        document = repository.get_document(self.db, self.organization_id, document_id, lock=manage)
        if document is None:
            raise HTTPException(404, "Document introuvable.")
        return document

    def upload(self, filename: str, content: bytes) -> KnowledgeDocument:
        self.authorize(manage=True)
        file_type = validate_upload(filename, content, indexing.max_file_bytes())
        checksum = sha256(content).hexdigest()
        duplicate = self.db.scalar(
            repository.document_query(self.organization_id).where(KnowledgeDocument.checksum == checksum)
        )
        if duplicate is not None:
            raise HTTPException(409, "Ce document existe déjà dans cette organisation.")

        SubscriptionService(self.db, self.organization_id).check_document()
        storage = indexing.storage()
        key = storage.save(self.organization_id, file_type, content)
        try:
            document = KnowledgeDocument(
                organization_id=self.organization_id, uploaded_by=self.actor_id,
                filename=filename, file_type=file_type, file_size=len(content),
                storage_key=key, checksum=checksum,
            )
            self.db.add(document)
            self.db.flush()
            document_id = document.id
            SubscriptionService(self.db, self.organization_id).alert_resource_quota("documents")
            self.db.commit()
        except Exception:
            self.db.rollback()
            storage.remove(self.organization_id, key)
            raise

        return self._enqueue(document_id)

    def disable(self, document_id: int) -> None:
        document = self.get_document(document_id, manage=True)
        document.is_active = False
        document.processing_token = None
        self.db.commit()

    def reprocess(self, document_id: int) -> KnowledgeDocument:
        document = self.get_document(document_id, manage=True)
        if document.quota_suspended:
            raise problem("document_suspended", "Document suspendu par quota.")
        updated = document.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if document.status == "processing" and updated > datetime.now(timezone.utc) - timedelta(minutes=10):
            raise HTTPException(409, "Un traitement est en cours.")
        document.status = "pending"
        document.processing_token = None
        document.error_message = None
        self.db.commit()
        return self._enqueue(document_id)

    def _enqueue(self, document_id: int) -> KnowledgeDocument:
        try:
            indexing.enqueue_index(self.organization_id, document_id)
        except Exception as error:
            logger.warning("Mise en file impossible pour le document %s (%s).",
                           document_id, type(error).__name__)
            document = repository.get_document(self.db, self.organization_id, document_id, lock=True)
            if document is not None and document.status == "pending":
                document.status = "failed"
                document.error_message = "File indisponible. Relancez le traitement."
                notify_roles(self.db, f"index:{document_id}:dispatch:{uuid4().hex}", "document_index_failed",
                             self.organization_id, ("admin", "owner"), data={"document_id": document_id})
                self.db.commit()
        return self.get_document(document_id)

    def search(self, question: str, limit: int, *, truncate: bool = False) -> list[KnowledgeSearchPassage]:
        self.authorize()
        self.db.commit()
        model_path, model_id = indexing.model_settings()
        try:
            model = load_embedder(model_path)
            tokens = model.tokenizer.encode(question)
            if len(tokens) > model.max_seq_length:
                if not truncate:
                    raise HTTPException(422, "La question dépasse la capacité du modèle de recherche.")
                capacity = model.max_seq_length - model.tokenizer.num_special_tokens_to_add(pair=False)
                offsets = model.tokenizer(
                    question, return_offsets_mapping=True, add_special_tokens=False,
                )["offset_mapping"]
                question = question[:offsets[capacity - 1][1]]
            vector = encode_texts(model, [question])[0]
        except EmbeddingUnavailable as error:
            raise HTTPException(503, str(error)) from error

        self.authorize()
        subscription, _, _ = SubscriptionService(self.db, self.organization_id).effective()
        if subscription.document_selection_required:
            raise problem("compliance_required", "L’Owner doit sélectionner les documents opérationnels.")
        threshold = float(os.environ.get("KNOWLEDGE_MIN_SCORE", "0.45"))
        rows = repository.search_chunks(self.db, self.organization_id, vector, model_id, limit, threshold)
        return [
            KnowledgeSearchPassage(
                chunk_id=chunk.id, document_id=chunk.document_id, document_name=filename,
                page_number=chunk.page_number, section_title=chunk.section_title,
                content=chunk.content, score=score, rank=rank,
            )
            for rank, (chunk, filename, score) in enumerate(rows, start=1)
        ]
