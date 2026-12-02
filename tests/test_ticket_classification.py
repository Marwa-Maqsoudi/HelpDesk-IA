import pytest

from app.ai.classification.classifier import classify_ticket, detect_language, detect_urgency


@pytest.mark.parametrize(("text", "expected"), [
    ("My account was compromised after a data breach.", "critical"),
    ("Le service indisponible bloque mon travail.", "high"),
    ("Un message d'erreur apparaît après le paiement.", "medium"),
    ("What are your normal delivery hours?", "low"),
    ("There is no data breach. What is the support phone number?", "low"),
])
def test_urgency_rules(text, expected):
    assert detect_urgency(text)[0] == expected


def test_language_and_abstention_for_short_texts():
    assert detect_language("Comment puis-je modifier la commande dans mon espace ?")[0] == "fr"
    assert detect_language("How can I reset my password?")[0] == "en"
    assert detect_language("OK")[0] is None


def test_french_classification_returns_rules_only():
    result = classify_ticket("Livraison", "Comment suivre ma commande dans mon espace ?")
    assert result["language"] == "fr"
    assert result["category"] is None
    assert result["intent"] is None
    assert result["requires_review"] is True


def test_classification_worker_preserves_an_explicit_empty_correction(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.database import Base
    from app.models import Organization, Ticket
    from app.schemas.ticket import TicketUpdate
    from app.services import ticket_classification_service as worker
    from app.services.ticket_service import TicketService

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    monkeypatch.delenv("OLLAMA_URL", raising=False)
    monkeypatch.setattr(worker, "SessionLocal", sessions)
    monkeypatch.setattr(worker, "classify_ticket", lambda *_: {
        "category": "ORDER", "intent": "track_order", "urgency": "low", "language": "en",
    })
    with sessions.begin() as db:
        db.add(Organization(id=1, name="Shop", email="shop@example.com", slug="shop",
                            description="Fictional organization", organization_type="Test"))
        db.add(Ticket(id=1, organization_id=1, subject="Order", description="Where is my order?",
                      requester_name="User", requester_email="user@example.com", channel="form",
                      classification_status="pending", classification_run="test"))
    with sessions() as db:
        TicketService(db).update_ticket(1, 1, TicketUpdate(category=None))
    worker.classify_job(1, 1, "test")
    with sessions() as db:
        ticket = db.get(Ticket, 1)
        assert ticket.classification_status == "classified"
        assert ticket.classification_details["category"] == "ORDER"
        assert ticket.category is None
        assert ticket.intent == "track_order"
    engine.dispose()
