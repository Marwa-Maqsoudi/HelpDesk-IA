import re
from pathlib import Path

from fastapi import HTTPException
import numpy as np
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import KnowledgeChunk, Organization, OrganizationMember, User
from app.services import knowledge_indexing
from app.services.knowledge_service import KnowledgeService


class Tokenizer:
    def __call__(self, text, **_options):
        return {"offset_mapping": [part.span() for part in re.finditer(r"\S+", text)]}

    def num_special_tokens_to_add(self, *, pair):
        return 2


class Encoder:
    max_seq_length = 128
    tokenizer = Tokenizer()

    def encode(self, texts, **_options):
        return np.tile(np.array([1.0] + [0.0] * 383), (len(texts), 1))


def test_tenant_upload_and_indexing(tmp_path: Path, monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    monkeypatch.setenv("KNOWLEDGE_STORAGE_DIR", str(tmp_path))
    monkeypatch.setattr(knowledge_indexing, "SessionLocal", sessions)
    monkeypatch.setattr(knowledge_indexing, "load_embedder", lambda _: Encoder())
    queued = []
    monkeypatch.setattr(knowledge_indexing, "enqueue_index", lambda *args: queued.append(args))

    with sessions.begin() as db:
        for uid in (1, 2):
            db.add(User(id=uid, full_name="Tester", email=f"tester{uid}@example.com", password_hash="test"))
            db.add(Organization(
                id=uid, name=f"Org {uid}", email=f"org{uid}@example.com", slug=f"org-{uid}",
                description="Test organization", organization_type="Test",
            ))
            db.add(OrganizationMember(user_id=uid, organization_id=uid, role="owner"))

    with sessions() as db:
        service = KnowledgeService(db, 1, 1)
        content = b"# Livraison\nLa livraison est gratuite."
        document = service.upload("faq.md", content)
        document_id = document.id
        assert document.status == "pending"
        assert queued == [(1, document_id)]
        with pytest.raises(HTTPException) as duplicate:
            service.upload("copy.md", content)
        assert duplicate.value.status_code == 409

    knowledge_indexing.index_document(1, document_id)
    with sessions() as db:
        service = KnowledgeService(db, 1, 1)
        assert service.get_document(document_id).status == "ready"
        chunk = db.scalars(select(KnowledgeChunk)).one()
        assert chunk.document_id == document_id
        assert chunk.section_title == "Livraison"
        assert len(chunk.embedding) == 384
        with pytest.raises(HTTPException) as other_org:
            KnowledgeService(db, 2, 2).get_document(document_id)
        assert other_org.value.status_code == 404
        with pytest.raises(HTTPException) as unauthorized:
            KnowledgeService(db, 2, 1).list_documents(None, 0, 10)
        assert unauthorized.value.status_code == 403
        service.disable(document_id)
        assert service.list_documents(None, 0, 10) == []
