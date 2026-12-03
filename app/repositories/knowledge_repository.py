"""Tenant-scoped queries for knowledge documents and vector retrieval."""

from sqlalchemy import Float, bindparam, select
from sqlalchemy.orm import Session

from app.models.knowledge import KnowledgeChunk, KnowledgeDocument, Vector384


def document_query(organization_id: int):
    return select(KnowledgeDocument).where(
        KnowledgeDocument.organization_id == organization_id,
        KnowledgeDocument.is_active.is_(True),
    )


def get_document(
    db: Session, organization_id: int, document_id: int, *, lock: bool = False
) -> KnowledgeDocument | None:
    query = document_query(organization_id).where(KnowledgeDocument.id == document_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return db.scalar(query)


def search_chunks(
    db: Session, organization_id: int, vector: list[float], model_id: str,
    limit: int, min_score: float,
):
    query_vector = bindparam("query_vector", vector, type_=Vector384())
    distance = KnowledgeChunk.embedding.op("<=>", return_type=Float())(query_vector)
    score = (1.0 - distance).label("score")
    return db.execute(
        select(KnowledgeChunk, KnowledgeDocument.filename, score)
        .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
        .where(
            KnowledgeDocument.organization_id == organization_id,
            KnowledgeDocument.is_active.is_(True),
            KnowledgeDocument.quota_suspended.is_(False),
            KnowledgeDocument.status == "ready",
            KnowledgeChunk.embedding_model == model_id,
            score >= min_score,
        )
        .order_by(distance, KnowledgeChunk.id)
        .limit(limit)
    ).all()
