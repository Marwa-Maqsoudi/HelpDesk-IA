from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import KnowledgeDocument, Organization, OrganizationMember, User
from app.models.subscription import MonthlyUsage, SimulatedPayment, SubscriptionHistory, SubscriptionNotification
from app.services import subscription_maintenance
from app.services.subscription_service import SubscriptionService, next_month, utc


START = datetime(2028, 1, 31, 12, tzinfo=timezone.utc)


@pytest.fixture
def billing_db():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as db:
        db.add_all([
            Organization(id=i, name=f"Org {i}", slug=f"org-{i}", email=f"org{i}@example.org",
                         organization_type="Test", description="Abonnements de démonstration")
            for i in (1, 2)
        ])
        db.add_all([
            User(id=i, full_name=f"Test {i}", email=f"user{i}@example.org", password_hash="fixture",
                 is_platform_admin=i == 4)
            for i in range(1, 7)
        ])
        db.add_all([
            OrganizationMember(id=1, organization_id=1, user_id=1, role="owner"),
            OrganizationMember(id=2, organization_id=2, user_id=2, role="owner"),
            OrganizationMember(id=3, organization_id=1, user_id=3, role="member"),
            OrganizationMember(id=4, organization_id=2, user_id=3, role="member"),
        ])
        db.commit()
        yield db
    engine.dispose()


@pytest.mark.parametrize(("year", "month", "day", "expected"), [
    (2027, 1, 31, (2027, 2, 28)),
    (2028, 1, 31, (2028, 2, 29)),
    (2028, 3, 31, (2028, 4, 30)),
    (2028, 12, 31, (2029, 1, 31)),
])
def test_calendar_month(year, month, day, expected):
    result = next_month(datetime(year, month, day, 12, tzinfo=timezone.utc))
    assert (result.year, result.month, result.day) == expected
    assert result.hour == 12 and result.tzinfo == timezone.utc


def test_free_and_payment_idempotence(billing_db):
    db = billing_db
    service = SubscriptionService(db, 1, START)
    subscription, plan, _ = service.effective()
    assert (plan.code, plan.tickets, subscription.ends_at) == ("free", 200, None)
    failed = service.pay(1, "upgrade", "failed", "failure")
    assert failed.status == "failed" and subscription.plan_code == "free"
    payment = service.pay(1, "upgrade", "success", "same-key")
    db.commit()
    assert payment.amount == Decimal("99.00")
    reference = payment.reference
    assert service.pay(1, "upgrade", "success", "same-key").reference == reference
    with pytest.raises(HTTPException) as exc:
        service.pay(1, "upgrade", "failed", "same-key")
    assert exc.value.detail["code"] == "idempotency_conflict"
    assert utc(subscription.ends_at) == next_month(START)
    assert len(db.scalars(select(SimulatedPayment)).all()) == 2
    assert SubscriptionService(db, 2, START).effective()[1].code == "free"


def test_renewal_cancellation_and_exact_expiry(billing_db):
    db = billing_db
    service = SubscriptionService(db, 1, START)
    service.pay(1, "upgrade", "success", "upgrade")
    db.flush()
    service.cancellation(1, True)
    db.flush()
    assert service.cancellation(1, False).cancel_at_end is False
    db.flush()
    service.cancellation(1, True)
    db.flush()
    renewed = SubscriptionService(db, 1, START + timedelta(days=10))
    renewed.pay(1, "renew", "success", "renew")
    db.commit()
    end = next_month(next_month(START))
    subscription, _, _ = renewed.effective()
    assert utc(subscription.ends_at) == end and subscription.cancel_at_end is False
    reminders = db.scalars(select(SubscriptionNotification).where(
        SubscriptionNotification.event == "reminder")).all()
    assert sum(not reminder.canceled for reminder in reminders) == 1
    assert utc(next(reminder.due_at for reminder in reminders if not reminder.canceled)) == end - timedelta(days=3)
    expired = SubscriptionService(db, 1, end)
    assert expired.effective()[1].code == "free"
    assert expired.effective()[1].code == "free"
    assert len(db.scalars(select(SubscriptionHistory).where(SubscriptionHistory.event == "expired")).all()) == 1
    expired.pay(1, "renew", "success", "renew-late")
    db.flush()
    assert utc(expired.effective()[0].starts_at) == end


@pytest.mark.parametrize(("pro", "limit"), [(False, 200), (True, 10000)])
def test_ticket_quota_and_month_boundary(billing_db, pro, limit):
    db = billing_db
    service = SubscriptionService(db, 1, START)
    if pro:
        service.pay(1, "upgrade", "success", "upgrade")
    db.add(MonthlyUsage(organization_id=1, month=START.date().replace(day=1), tickets=limit - 1))
    db.commit()
    service.consume_ticket()
    db.commit()
    with pytest.raises(HTTPException) as exc:
        service.consume_ticket()
    assert exc.value.detail["code"] == "ticket_quota_reached"
    db.rollback()
    february = START.replace(month=2, day=1)
    SubscriptionService(db, 1, february).consume_ticket()
    db.flush()
    assert SubscriptionService(db, 1, february).ticket_usage(february).tickets == 1


def test_quota_suspension_selection_and_reactivation(billing_db):
    db = billing_db
    pro = SubscriptionService(db, 1, START)
    pro.pay(1, "upgrade", "success", "initial")
    for user_id in (5, 6):
        db.add(OrganizationMember(id=user_id, organization_id=1, user_id=user_id, role="admin"))
    db.add(OrganizationMember(id=7, organization_id=1, user_id=2, role="member"))
    db.add_all([
        KnowledgeDocument(id=i, organization_id=1, filename=f"doc{i}.md", file_type="md",
                          file_size=8, storage_key=f"{i}.md", checksum=f"{i:064x}", status="pending",
                          is_active=i != 22)
        for i in range(1, 23)
    ])
    db.add(MonthlyUsage(organization_id=1, month=next_month(START).date().replace(day=1), tickets=450))
    db.commit()

    free = SubscriptionService(db, 1, next_month(START))
    _, plan, now = free.effective()
    assert plan.code == "free"
    assert set(free.usage(plan, now)["required_actions"]) == {"admins", "agents", "documents"}
    assert free.usage(plan, now)["tickets"]["remaining"] == 0
    assert all(member.quota_suspended for member in db.scalars(free.members("member")))
    with pytest.raises(HTTPException) as exc:
        free.require_operational(db.get(OrganizationMember, 3))
    assert exc.value.detail["code"] == "membership_suspended"
    assert not db.get(OrganizationMember, 4).quota_suspended
    with pytest.raises(HTTPException):
        free.select_resources(1, "documents", [99])
    free.select_resources(1, "documents", list(range(1, 21)))
    free.select_resources(1, "member", [3])
    free.select_resources(1, "admin", [])
    assert free.usage(plan, now)["required_actions"] == []
    assert free.usage(plan, now)["documents"]["suspended"] == 1
    free.pay(1, "upgrade", "success", "return")
    db.flush()
    assert not db.get(KnowledgeDocument, 21).quota_suspended
    assert not db.get(KnowledgeDocument, 22).is_active
    assert not db.get(OrganizationMember, 7).quota_suspended
    assert free.ticket_usage(now).tickets == 450


@pytest.mark.parametrize("actor", [2, 3, 4])
def test_upgrade_requires_organization_owner(billing_db, actor):
    with pytest.raises(HTTPException) as exc:
        SubscriptionService(billing_db, 1, START).pay(actor, "upgrade", "success", "denied")
    assert exc.value.status_code in {403, 404}


def test_notification_retry_is_durable_and_sent_once(billing_db, monkeypatch):
    db = billing_db
    service = SubscriptionService(db, 1, START)
    service.pay(1, "upgrade", "success", "notification")
    db.commit()
    notification = db.scalar(select(SubscriptionNotification).where(
        SubscriptionNotification.event == "activated"))
    monkeypatch.setattr("app.services.subscription_maintenance.now_utc", lambda: START)
    sent = []
    def send(email, subject, body):
        sent.append(email)
        if len(sent) == 1:
            raise OSError("test SMTP failure")
    monkeypatch.setattr(subscription_maintenance.EmailService, "send_email", send)
    subscription_maintenance.deliver(db, 1, notification.id)
    db.commit()
    assert notification.last_error == "OSError"
    assert notification.sent_at is None
    later = START + timedelta(minutes=3)
    monkeypatch.setattr("app.services.subscription_maintenance.now_utc", lambda: later)
    subscription_maintenance.deliver(db, 1, notification.id)
    db.commit()
    subscription_maintenance.deliver(db, 1, notification.id)
    assert notification.attempts == 2 and notification.last_error is None
    assert sent == ["user1@example.org", "user1@example.org"]


@pytest.mark.parametrize(("pro", "limit"), [(False, 20), (True, 500)])
def test_document_slot_counts_unsuccessful_and_inflight_jobs(billing_db, pro, limit):
    db = billing_db
    service = SubscriptionService(db, 1, START)
    if pro:
        service.pay(1, "upgrade", "success", "doc-activation")
    else:
        service.effective()
    db.add_all([
        KnowledgeDocument(organization_id=1, filename=f"{i}.md", file_type="md", file_size=7,
                          checksum=f"{i:064x}", storage_key=f"doc-{i}.md", status=("failed", "processing")[i % 2])
        for i in range(limit)
    ])
    db.flush()
    with pytest.raises(HTTPException) as exc:
        service.check_document()
    assert exc.value.detail["code"] == "document_quota_reached"
    db.scalars(service.documents()).first().is_active = False
    db.flush()
    service.check_document()


def test_zero_operational_selection_is_valid(billing_db):
    service = SubscriptionService(billing_db, 1, START)
    service.effective()
    service.select_resources(1, "member", [])
    billing_db.flush()
    subscription, plan, now = service.effective()
    assert subscription.agent_selection_required is False
    assert service.usage(plan, now)["agents"]["operational"] == 0
    assert service.usage(plan, now)["agents"]["suspended"] == 1


def test_ticket_failure_and_soft_delete_do_not_change_committed_usage(billing_db, monkeypatch):
    from app.schemas.ticket import TicketCreate
    from app.services import ticket_service

    db = billing_db
    monkeypatch.setattr("app.services.subscription_service.now_utc", lambda: START)
    payload = TicketCreate(requester_name="Customer", requester_email="customer@example.org",
                           subject="Request", description="Support request")
    service = ticket_service.TicketService(db)
    with monkeypatch.context() as patch:
        def fail(*_args):
            raise RuntimeError("Ticket insertion failed")
        patch.setattr(ticket_service.repo, "create_ticket", fail)
        with pytest.raises(RuntimeError, match="insertion failed"):
            service.create_ticket(1, payload)
    assert SubscriptionService(db, 1, START).ticket_usage(START) is None
    ticket = service.create_ticket(1, payload)
    service.delete_ticket(ticket.id, 1)
    assert SubscriptionService(db, 1, START).ticket_usage(START).tickets == 1


def test_payment_schema_refuses_client_amount():
    from pydantic import ValidationError
    from app.schemas.subscription import PaymentRequest

    with pytest.raises(ValidationError):
        PaymentRequest.model_validate({"result": "success", "amount": 1})


def test_subscription_api_permissions_payment_and_usage(billing_db):
    from fastapi.testclient import TestClient

    from app.core.security import create_access_token
    from app.database import get_db
    from app.main import app

    def headers(user_id):
        return {"Authorization": f"Bearer {create_access_token(user_id)}", "Idempotency-Key": "api-test"}

    app.dependency_overrides[get_db] = lambda: billing_db
    try:
        with TestClient(app) as client:
            plan = client.get("/plans/pro")
            assert plan.status_code == 200 and plan.json()["price"] == "99.00"
            scope = "/organizations/1/subscription"
            assert client.post(scope + "/upgrade", json={"result": "success"},
                               headers=headers(3)).status_code == 403
            assert client.post(scope + "/upgrade", json={"result": "success", "amount": 0},
                               headers=headers(1)).status_code == 422
            paid = client.post(scope + "/upgrade", json={"result": "success"}, headers=headers(1))
            assert paid.status_code == 200, paid.text
            assert paid.json()["mode"] == "academic"
            replay = client.post(scope + "/upgrade", json={"result": "success"}, headers=headers(1))
            assert replay.json() == paid.json()
            assert client.get(scope + "/usage", headers=headers(3)).json()["tickets"]["limit"] == 10000
            assert client.get(scope + "/payments", headers=headers(3)).status_code == 403
            assert client.get(scope, headers=headers(2)).status_code == 404
            assert client.get("/admin/subscriptions/1", headers=headers(4)).json()["plan"]["code"] == "pro"
    finally:
        app.dependency_overrides.pop(get_db, None)

def test_b8_payment_filters_summary_and_cancellation_notifications(billing_db):
    from fastapi.testclient import TestClient

    from app.core.security import create_access_token
    from app.database import get_db
    from app.main import app
    from app.models.notification import Notification
    from app.services.subscription_service import now_utc

    db = billing_db
    db.add(OrganizationMember(organization_id=1, user_id=5, role="admin"))
    db.commit()
    app.dependency_overrides[get_db] = lambda: db
    def auth(actor, key=None):
        headers = {"Authorization": f"Bearer {create_access_token(actor)}"}
        if key:
            headers["Idempotency-Key"] = key
        return headers

    try:
        with TestClient(app) as client:
            base = "/organizations/1/subscription"
            assert client.get(base, headers=auth(1)).json()["can_renew"] is False
            failed = client.post(base + "/upgrade", headers=auth(1, "b8-fail"), json={"result": "failed"}).json()
            paid = client.post(base + "/upgrade", headers=auth(1, "b8-pay"), json={"result": "success"}).json()
            assert failed["status"] == "failed" and paid["status"] == "success"
            assert client.get(base, headers=auth(1)).json()["can_renew"] is True
            assert client.get(base, headers=auth(5)).json()["can_renew"] is False
            assert client.post(base + "/upgrade", headers=auth(1, "b8-pay"), json={"result": "success"}).json() == paid
            for action in ("cancel", "cancel", "resume"):
                assert client.post(base + "/" + action, headers=auth(1)).status_code == 200
            assert db.scalars(select(Notification.kind).where(
                Notification.kind.in_(("subscription_canceled", "subscription_resumed"))
            ).order_by(Notification.id)).all() == ["subscription_canceled", "subscription_resumed"]
            day = now_utc().date()
            window = {"start": day.isoformat(), "end": (day + timedelta(days=1)).isoformat()}
            path = base + "/payments"
            assert client.get(path, headers=auth(1), params={
                **window, "search": paid["reference"][:8], "status": "success", "operation": "upgrade",
            }).json() == [paid]
            assert client.get(path, headers=auth(1), params={**window, "operation": "renew"}).json() == []
            assert len(client.get(path, headers=auth(1), params={**window, "limit": 1}).json()) == 1
            summary = client.get(path + "/summary", headers=auth(1), params=window)
            assert summary.status_code == 200 and summary.json() == {
                "successful": 1, "failed": 1, "successful_amount_mad": "99.00",
            }
            assert client.get(path + "/summary", params=window).status_code == 401
            for actor, status in ((2, 404), (3, 403), (4, 403), (5, 403)):
                assert client.get(path + "/summary", headers=auth(actor), params=window).status_code == status
            assert client.get(path + "/summary", headers=auth(1), params={"start": window["start"], "end": window["start"]}).status_code == 422
    finally:
        app.dependency_overrides.pop(get_db, None)
