from redis import Redis
from sqlalchemy import select

from app.core.security import create_access_token
from app.models import OrganizationMember, Ticket, User
from app.models.ticket_workflow import TicketEvent, TicketNotice, TicketProcessing, TicketPublication
from app.models.subscription import MonthlyUsage
from app.services import ticket_pipeline
from app.services.subscription_service import now_utc, utc
from test_public_portal import confirm, deposit, latest_token, portal


def setup_ticket(client, sessions):
    assert confirm(client, deposit(client, sessions, "org-2")).status_code == 201
    with sessions.begin() as db:
        db.add(OrganizationMember(organization_id=2, user_id=1, role="owner"))
        return db.scalar(select(Ticket.id))


def headers(user_id):
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def test_publication_requires_validation_and_survives_archive_and_reopening(portal, monkeypatch):
    client, sessions = portal
    tid = setup_ticket(client, sessions)
    ticket = f"/tickets/{tid}"
    org = {"organization_id": 2}
    agent, owner = headers(2), headers(1)

    def version():
        return client.get(ticket, params=org, headers=owner).json()["business_version"]

    def request(method, suffix, actor=agent, body=None, **params):
        return client.request(method, f"{ticket}{suffix}", params={**org, "expected_version": version(), **params},
                              headers=actor, json=body)

    _, link = latest_token(sessions, "created")
    access = client.post("/public/ticket-tracking/exchange", json={"token": link}).json()["access_token"]

    def tracked():
        return client.get("/public/ticket-tracking/current", headers={"Tracking-Session": access}).json()

    assert request("PATCH", "/status", body={"status": "resolved"}).status_code == 409
    assert request("PATCH", "/status", body={"status": "in_progress"}).status_code == 200
    unsafe = [{"kind": "paragraph", "runs": [{"text": "Open", "href": "javascript:alert(1)"}]}]
    assert request("POST", "/answers/manual", body={"content": unsafe}).status_code == 422
    content = [{"kind": "paragraph", "runs": [{"text": "Solution", "marks": ["bold"]}]}]
    draft = request("POST", "/answers/manual", body={"content": content})
    assert draft.status_code == 201, draft.text
    answer = f"/answers/{draft.json()['id']}"
    assert request("POST", f"{answer}/publish").status_code == 409
    assert request("POST", f"{answer}/validate", owner).status_code == 403
    assert request("POST", f"{answer}/validate").status_code == 200
    assert tracked()["published_response"] is None
    first_publish_version = version()
    published = request("POST", f"{answer}/publish", expected_version=first_publish_version)
    assert published.status_code == 200, published.text
    assert request("POST", f"{answer}/publish", expected_version=first_publish_version).json() == published.json()
    assert version() == first_publish_version + 1
    first_close_version = version()
    assert tracked()["published_response"] == "Solution"
    assert tracked()["published_content"][0]["runs"][0]["marks"] == ["bold"]
    assert request("PATCH", "/status", owner, {"status": "closed"}).status_code == 200
    assert request("DELETE", "", owner, reason="Conservation").status_code == 200
    assert request("POST", "/processing/retry").status_code == 404
    assert client.get(ticket, params=org, headers=agent).status_code == 200
    assert client.get("/tickets/deleted", params=org, headers=agent).status_code == 403
    assert tracked()["published_response"] == "Solution"
    assert request("PATCH", "/restore", owner).status_code == 200
    assert request("PATCH", "/status", owner, {"status": "in_progress", "reason": "Follow-up"}).status_code == 200
    assert tracked()["published_response"] == "Solution"
    assert request("POST", f"{answer}/publish").status_code == 409
    with sessions.begin() as db:
        db.get(TicketProcessing, tid).state = "completed"
    assert request("POST", "/classify").status_code == 202
    assert tracked()["published_response"] == "Solution"
    another = request("POST", "/answers/manual", body={"text": "Follow-up solution"}).json()["id"]
    assert request("POST", f"/answers/{another}/validate").status_code == 200
    assert request("POST", f"/answers/{another}/publish").status_code == 200
    assert tracked()["published_response"] == "Follow-up solution"
    stale_close = request("PATCH", "/status", owner, {"status": "closed"}, expected_version=first_close_version)
    assert stale_close.status_code == 409
    assert stale_close.json()["detail"]["code"] == "stale_ticket_version"
    assert client.get(ticket, params=org, headers=owner).json()["status"] == "resolved"
    with sessions() as db:
        rows = db.scalars(select(TicketPublication).order_by(TicketPublication.cycle)).all()
        assert [row.text for row in rows] == ["Solution", "Follow-up solution"]
        assert len(db.scalars(select(TicketNotice).where(TicketNotice.audience == "client")).all()) == 3
        assert db.scalar(select(MonthlyUsage.tickets)) == 1

    from app.services import public_portal_mail

    delivered = []
    monkeypatch.setattr(public_portal_mail.EmailService, "send_email", lambda *values: delivered.append(values))
    public_portal_mail.poll_ticket_notices(sessions)
    public_portal_mail.poll_ticket_notices(sessions)
    assert len(delivered) == 3
    assert all(destination == "customer@example.org" and "#token=" not in body
               and "http://localhost:5173/support/recover" in body
               for destination, _subject, body in delivered)


def test_stage_retries_and_abstains_without_ollama(portal, monkeypatch):
    client, sessions = portal
    tid = setup_ticket(client, sessions)
    monkeypatch.setattr(ticket_pipeline, "SessionLocal", sessions)
    calls = []

    def classify(*_):
        calls.append("classify")
        if len(calls) == 1:
            raise TimeoutError()
        return dict(category="other", intent="incident", urgency="low", language="en")

    monkeypatch.setattr(ticket_pipeline, "classify_ticket", classify)
    monkeypatch.setattr(ticket_pipeline.KnowledgeService, "search", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(ticket_pipeline, "OllamaProvider", lambda: calls.append("generation"))

    with sessions() as db:
        old_revision = db.get(TicketProcessing, tid).revision
    ticket_pipeline.execute_stage(tid, old_revision)
    with sessions.begin() as db:
        processing = db.get(TicketProcessing, tid)
        revision = processing.revision
        assert revision != old_revision
        assert processing.attempts == 1
        assert 20 < (utc(processing.due_at) - now_utc()).total_seconds() <= 30
        processing.due_at = now_utc()
    ticket_pipeline.execute_stage(tid, old_revision)
    ticket_pipeline.execute_stage(tid, revision)
    with sessions() as db:
        processing = db.get(TicketProcessing, tid)
        assert processing.stage == "retrieving"
        retrieval_revision = processing.revision
    ticket_pipeline.execute_stage(tid, retrieval_revision)
    with sessions() as db:
        processing = db.get(TicketProcessing, tid)
        assert (processing.state, processing.result) == ("completed", "abstained")
    assert calls == ["classify", "classify"]

def test_dispatch_outage_and_retry_limit(portal, monkeypatch):
    client, sessions = portal
    token = deposit(client, sessions, "org-2")
    with sessions() as db:
        assert db.scalar(select(TicketProcessing)) is None
    assert confirm(client, token).status_code == 201
    assert confirm(client, deposit(client, sessions, "org-1")).status_code == 201

    def unavailable(*_args, **_kwargs):
        raise ConnectionError()

    monkeypatch.setattr(Redis, "from_url", unavailable)
    monkeypatch.setattr(ticket_pipeline, "SessionLocal", sessions)
    monkeypatch.setattr(ticket_pipeline, "classify_ticket", unavailable)
    ticket_pipeline.poll_ticket_processing(sessions)
    with sessions() as db:
        tid = db.scalars(select(TicketProcessing.ticket_id)).one()
    for attempt in (1, 2, 3):
        with sessions.begin() as db:
            job = db.get(TicketProcessing, tid)
            assert job.state == "queued"
            job.due_at = now_utc()
            revision = job.revision
        ticket_pipeline.execute_stage(tid, revision)
        with sessions() as db:
            job = db.get(TicketProcessing, tid)
            assert job.attempts == attempt
            if attempt == 2:
                assert 110 < (utc(job.due_at) - now_utc()).total_seconds() <= 120
    with sessions() as db:
        assert db.get(TicketProcessing, tid).state == "failed"
    retried = client.post(f"/tickets/{tid}/processing/retry", params={"organization_id": 2, "expected_version": 1}, headers=headers(2))
    assert retried.status_code == 202
    assert retried.json()["stage"] == "classifying"
    assert retried.json()["attempts"] == 0


def test_agent_deactivation_preserves_history_and_revokes_access(portal):
    from app.services.ticket_workflow_service import redistribute

    client, sessions = portal
    tid = setup_ticket(client, sessions)
    query = {"organization_id": 2}
    with sessions.begin() as db:
        db.add(User(id=4, email="colleague@example.org", full_name="Colleague", password_hash="fixture"))
        db.add(OrganizationMember(organization_id=2, user_id=4, role="member", is_active=False))
    assert client.get(f"/tickets/{tid}", params=query, headers=headers(4)).status_code == 403
    with sessions.begin() as db:
        db.get(User, 2).is_active = False
        redistribute(db, 2)
    with sessions() as db:
        assert db.get(Ticket, tid).assigned_to is None
        assert db.get(TicketProcessing, tid).state == "skipped"
        assert "reassigned" in db.scalars(select(TicketEvent.kind)).all()
    assert client.get(f"/tickets/{tid}", params=query, headers=headers(2)).status_code == 401
    assert client.get(f"/tickets/{tid}", params=query, headers=headers(1)).status_code == 200


def seed_source(db):
    from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
    from app.schemas.knowledge import KnowledgeSearchPassage

    db.add(KnowledgeDocument(id=20, organization_id=2, filename="guide.md", file_type="md", file_size=20,
                             storage_key="guide.md", checksum="fixture", status="ready"))
    db.add(KnowledgeChunk(id=21, document_id=20, content="Current instructions.", chunk_index=0,
                          token_count=3, embedding=[0.0] * 384, embedding_model="fixture"))
    return KnowledgeSearchPassage(chunk_id=21, document_id=20, document_name="guide.md", page_number=None,
                                  section_title=None, content="Current instructions.", score=0.8, rank=1)


def test_reclassification_invalidates_only_ia_proposals_in_the_current_cycle(portal):
    from app.models.ticket_answer import TicketAnswer, TicketAnswerSource

    client, sessions = portal
    tid = setup_ticket(client, sessions)
    path = f"/tickets/{tid}"
    actor = headers(2)

    def mutate(method, suffix, body=None):
        current = client.get(path, headers=actor, params={"organization_id": 2}).json()
        return client.request(method, path + suffix, headers=actor, json=body,
                              params={"organization_id": 2, "expected_version": current["business_version"]})

    assert mutate("PATCH", "/status", {"status": "in_progress"}).status_code == 200
    manual = mutate("POST", "/answers/manual", {"text": "Manual answer"})
    assert manual.status_code == 201
    manual_id = manual.json()["id"]
    with sessions.begin() as db:
        seed_source(db)
        job = db.get(TicketProcessing, tid)
        job.state, job.result = "completed", "generated"
        answers = [
            TicketAnswer(ticket_id=tid, origin="ai", workflow_cycle=0, generation_status="generated",
                         review_status="pending", generated_text="Suggested draft")
            for _ in range(2)
        ]
        db.add_all(answers)
        db.flush()
        stale, corrected = (answer.id for answer in answers)
        for answer in answers:
            db.add(TicketAnswerSource(answer_id=answer.id, chunk_id=21, document_id=20,
                                      document_name="guide.md", retrieval_score=0.8, rank=1,
                                      source_excerpt="Current instructions."))

    assert mutate("POST", f"/answers/{stale}/accept").status_code == 200
    assert mutate("POST", f"/answers/{stale}/validate").status_code == 200
    assert mutate("POST", f"/answers/{corrected}/correct", {"text": "Human correction"}).status_code == 200
    relaunch = mutate("POST", "/classify")
    assert relaunch.status_code == 202, relaunch.text
    for action in ("validate", "publish"):
        refused = mutate("POST", f"/answers/{stale}/{action}")
        assert refused.status_code == 409
        assert refused.json()["detail"]["code"] == "answer_stale"
    with sessions.begin() as db:
        fresh = TicketAnswer(ticket_id=tid, origin="ai", workflow_cycle=0, generation_status="generated",
                             review_status="pending", generated_text="New draft")
        db.add(fresh)
        db.flush()
        fresh_id = fresh.id
    assert mutate("POST", f"/answers/{manual_id}/validate").status_code == 200
    assert mutate("POST", f"/answers/{corrected}/validate").status_code == 200
    assert mutate("PUT", "", {"urgency": "high"}).status_code == 200
    with sessions() as db:
        archived_proposal = db.get(TicketAnswer, stale)
        assert archived_proposal.obsolete_at is not None
        assert archived_proposal.validated_at is not None
        assert archived_proposal.workflow_cycle == 0
        assert db.get(TicketAnswer, fresh_id).obsolete_at is not None
        assert db.get(TicketAnswer, corrected).obsolete_at is None
        assert db.get(TicketAnswer, manual_id).obsolete_at is None
    assert mutate("POST", f"/answers/{corrected}/publish").status_code == 200
    with sessions() as db:
        assert db.scalars(select(TicketPublication.text)).one() == "Human correction"


def test_changed_rag_dependency_blocks_publication_of_validated_answer(portal, monkeypatch):
    from app.ai.generation.provider import GenerationOutput
    from app.models.knowledge import KnowledgeChunk
    from app.models.ticket_answer import TicketAnswer
    from types import SimpleNamespace

    client, sessions = portal
    tid = setup_ticket(client, sessions)
    path = f"/tickets/{tid}"
    actor = headers(2)
    org = {"organization_id": 2}
    assert client.patch(path + "/status", headers=actor, params=org | {"expected_version": 1},
                        json={"status": "in_progress"}).status_code == 200
    with sessions.begin() as db:
        passage = seed_source(db)
        job = db.get(TicketProcessing, tid)
        job.stage, job.state = "generating", "queued"
        job.passages = [passage.model_dump(mode="json")]
        revision = job.revision

    result = GenerationOutput(status="generated", text="Grounded answer", language="en",
                              source_ids=[21], abstention_reason=None)
    monkeypatch.setattr(ticket_pipeline, "SessionLocal", sessions)
    monkeypatch.setattr(ticket_pipeline, "OllamaProvider", lambda: SimpleNamespace(
        model_name="fixture", model_version=None, generate=lambda *_: result
    ))
    ticket_pipeline.execute_stage(tid, revision)
    assert client.get(path, headers=actor, params=org).json()["business_version"] == 2
    with sessions() as db:
        answer_id = db.scalars(select(TicketAnswer.id)).one()
    answer = f"{path}/answers/{answer_id}"
    assert client.post(answer + "/accept", headers=actor, params=org | {"expected_version": 2}).status_code == 200
    assert client.post(answer + "/validate", headers=actor, params=org | {"expected_version": 3}).status_code == 200
    with sessions.begin() as db:
        db.get(KnowledgeChunk, 21).content = "Reindexed, different instructions."
    blocked = client.post(answer + "/publish", headers=actor, params=org | {"expected_version": 4})
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "answer_sources_changed"
    with sessions() as db:
        assert db.scalar(select(TicketPublication)) is None


def test_late_generation_is_discarded_after_human_correction(portal, monkeypatch):
    from app.ai.generation.provider import GenerationOutput
    from app.models.ticket_answer import TicketAnswer
    from types import SimpleNamespace

    client, sessions = portal
    tid = setup_ticket(client, sessions)
    with sessions.begin() as db:
        passage = seed_source(db)
        job = db.get(TicketProcessing, tid)
        job.stage, job.state = "generating", "queued"
        job.passages = [passage.model_dump(mode="json")]
        revision = job.revision
    corrections = []

    def generate(*_):
        corrections.append(client.put(f"/tickets/{tid}", headers=headers(2),
                                      params={"organization_id": 2, "expected_version": 1},
                                      json={"urgency": "critical"}))
        return GenerationOutput(status="generated", text="Late result", language="en",
                                source_ids=[21], abstention_reason=None)

    monkeypatch.setattr(ticket_pipeline, "SessionLocal", sessions)
    monkeypatch.setattr(ticket_pipeline, "OllamaProvider", lambda: SimpleNamespace(generate=generate))
    ticket_pipeline.execute_stage(tid, revision)
    assert [response.status_code for response in corrections] == [200]
    with sessions() as db:
        assert db.scalar(select(TicketAnswer)) is None
        job = db.get(TicketProcessing, tid)
        assert (job.stage, job.state) == ("retrieving", "queued")
        assert job.revision != revision and job.passages is None
        assert db.get(Ticket, tid).urgency == "critical"


def test_sensitive_mutations_require_version_and_ticket_update_rejects_other_fields(portal):
    client, sessions = portal
    tid = setup_ticket(client, sessions)
    path = f"/tickets/{tid}"
    actor = headers(2)
    org = {"organization_id": 2}
    missing = client.patch(path + "/status", headers=actor, params=org, json={"status": "in_progress"})
    assert missing.status_code == 422
    assert any(error["loc"] == ["query", "expected_version"] for error in missing.json()["detail"])
    rejected = client.put(path, headers=actor, params=org | {"expected_version": 1},
                          json={"subject": "Out of scope", "urgency": "critical"})
    assert rejected.status_code == 422
    unchanged = client.get(path, headers=actor, params=org).json()
    assert unchanged["business_version"] == 1
    assert unchanged["urgency"] is None
