from datetime import date, timedelta
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import Organization, OrganizationMember, Ticket, User
from app.models.public_portal import PortalMail, PublicDeposit, PublicTracking
from app.models.subscription import MonthlyUsage
from app.services import public_portal_mail as mail
from app.services.public_portal_service import mail_token
from app.services.subscription_service import now_utc


@pytest.fixture
def portal(monkeypatch, tmp_path):
    monkeypatch.setenv("PORTAL_TOKEN_KEY", "fixtures-only-" * 4)
    monkeypatch.setenv("PORTAL_LOGO_DIR", str(tmp_path))
    monkeypatch.setenv("PORTAL_FRONTEND_URL", "http://localhost:5173")
    monkeypatch.delenv("REDIS_URL", raising=False)
    for module in ("public_portal_controller", "ticket_controller", "auth_controller"):
        monkeypatch.setattr(f"app.controllers.{module}.enforce_limit", lambda *_: None)
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, autoflush=False)
    with sessions.begin() as db:
        db.add_all([
            Organization(id=i, name=f"Organization {i}", slug=f"org-{i}", email=f"org{i}@example.org",
                         organization_type="Test", description="Private", is_active=i != 3)
            for i in (1, 2, 3)
        ])
        db.add_all([
            User(id=1, email="owner@example.org", full_name="Owner", password_hash=hash_password("Initial-password")),
            User(id=2, email="agent@example.org", full_name="Agent", password_hash="fixture"),
        ])
        db.add_all([
            OrganizationMember(organization_id=1, user_id=1, role="owner"),
            OrganizationMember(organization_id=2, user_id=2, role="member"),
        ])

    def database():
        with sessions() as db:
            yield db

    from app.controllers import ticket_controller
    app.dependency_overrides[get_db] = database
    app.dependency_overrides[ticket_controller.get_db] = database
    try:
        with TestClient(app) as client:
            yield client, sessions
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(ticket_controller.get_db, None)
        engine.dispose()


PAYLOAD = {"email": "customer@example.org", "subject": "Assistance", "description": "Question", "locale": "EN-gb"}


def deposit(client, sessions, slug="org-1"):
    response = client.post(f"/public/organizations/{slug}/tickets", json=PAYLOAD)
    assert response.status_code == 202, response.text
    with sessions() as db:
        item = db.scalars(select(PortalMail).where(PortalMail.kind == "confirm").order_by(PortalMail.id.desc())).first()
        return mail_token(item.kind, item.nonce)


def confirm(client, token):
    return client.post("/public/ticket-confirmations", json={"token": token})


def latest_token(sessions, kind):
    with sessions() as db:
        item = db.scalars(select(PortalMail).where(PortalMail.kind == kind).order_by(PortalMail.id.desc())).first()
        return item.id, mail_token(kind, item.nonce)


def test_public_directory_is_allowlisted_and_stable(portal):
    client, _ = portal
    result = client.get("/public/organizations", params={"limit": 1}).json()
    assert result["next_cursor"] == "org-1"
    assert set(result["items"][0]) == {"name", "slug", "organization_type", "public_description", "logo_url"}
    assert result["items"][0]["public_description"] is None
    assert len(client.get("/public/organizations", params={"cursor": "org-1"}).json()["items"]) == 1
    assert client.get("/public/organizations/org-3").json() == client.get("/public/organizations/absent").json()


@pytest.mark.parametrize(("slug", "assigned", "status"), [("org-1", None, "pending"), ("org-2", 2, "pending")])
def test_confirm_atomic_admission_and_replay(portal, slug, assigned, status):
    client, sessions = portal
    token = deposit(client, sessions, slug)
    assert deposit(client, sessions, slug) == token
    with sessions() as db:
        assert db.scalar(select(func.count(PublicDeposit.id))) == 1
        assert db.scalar(select(func.count(Ticket.id))) == 0
        assert db.scalar(select(func.count(MonthlyUsage.organization_id))) == 0
    assert client.get("/public/ticket-confirmations", params={"token": token}).status_code == 405
    result = confirm(client, token)
    assert result.status_code == 201, result.text
    assert set(result.json()) == {"reference"}
    assert confirm(client, token).status_code == 410
    with sessions() as db:
        ticket = db.scalars(select(Ticket)).one()
        assert (ticket.assigned_to, ticket.status, ticket.portal_origin) == (assigned, status, "external")
        assert db.scalars(select(MonthlyUsage)).one().tickets == 1
        assert db.scalar(select(func.count(User.id))) == 2


def test_confirmation_expiration_and_quota_rollback(portal):
    client, sessions = portal
    token = deposit(client, sessions)
    assert confirm(client, "A" * 43).status_code == 410
    with sessions.begin() as db:
        item = db.scalars(select(PublicDeposit)).one()
        item.expires_at = now_utc() - timedelta(minutes=1)
    assert confirm(client, token).status_code == 410
    token = deposit(client, sessions)
    with sessions.begin() as db:
        db.add(MonthlyUsage(organization_id=1, month=now_utc().date().replace(day=1), tickets=200))
    response = confirm(client, token)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "admission_unavailable"
    assert "limit" not in response.json()["detail"]
    with sessions() as db:
        assert db.scalar(select(func.count(Ticket.id))) == 0
        assert db.scalars(select(MonthlyUsage)).one().tickets == 200


def test_tracking_scope_recovery_and_smtp_failure(portal, monkeypatch):
    client, sessions = portal
    reference = confirm(client, deposit(client, sessions)).json()["reference"]
    _, link = latest_token(sessions, "created")
    exchange_url = "/public/ticket-tracking/exchange"
    old_access = client.post(exchange_url, json={"token": link}).json()["access_token"]
    assert confirm(client, deposit(client, sessions, "org-2")).status_code == 201
    tracked = client.get("/public/ticket-tracking/current", params={"organization_id": 2},
                         headers={"Tracking-Session": old_access})
    assert tracked.json()["organization"]["slug"] == "org-1"
    assert tracked.json()["published_response"] is None
    assert tracked.headers["cache-control"] == "no-store"
    assert "email" not in tracked.text
    recovery = "/public/ticket-tracking/recovery"
    assert client.post(recovery, json={"reference": reference, "email": PAYLOAD["email"]}).json() ==            client.post(recovery, json={"reference": reference, "email": "nobody@example.org"}).json()
    mail_id, next_link = latest_token(sessions, "recovery")
    def fail(*_):
        raise OSError("fixture")
    monkeypatch.setattr(mail.EmailService, "send_email", fail)
    with sessions.begin() as db:
        mail.deliver_portal_mail(db, mail_id)
    assert client.post(exchange_url, json={"token": link}).status_code == 200
    monkeypatch.setattr(mail.EmailService, "send_email", lambda *_: None)
    with sessions.begin() as db:
        db.get(PortalMail, mail_id).due_at = now_utc() - timedelta(seconds=1)
    with sessions.begin() as db:
        mail.deliver_portal_mail(db, mail_id)
    assert client.post(exchange_url, json={"token": link}).status_code == 401
    assert client.get("/public/ticket-tracking/current", headers={"Tracking-Session": old_access}).status_code == 401
    assert client.post(exchange_url, json={"token": next_link}).status_code == 200
    with sessions() as db:
        assert db.get(PortalMail, mail_id).nonce is None


def test_legacy_creation_requires_auth_and_still_verifies_email(portal):
    client, sessions = portal
    ticket = {"requester_email": PAYLOAD["email"], "requester_name": "Externe",
              "subject": PAYLOAD["subject"], "description": PAYLOAD["description"]}
    assert client.post("/tickets/?organization_id=1", json=ticket).status_code == 401
    auth = {"Authorization": f"Bearer {create_access_token(1)}"}
    result = client.post("/tickets/?organization_id=1", json=ticket, headers=auth)
    assert result.status_code == 202 and set(result.json()) == {"message"}
    with sessions() as db:
        assert db.scalar(select(func.count(Ticket.id))) == 0


def test_logo_content_and_permissions(portal):
    client, _ = portal
    owner = {"Authorization": f"Bearer {create_access_token(1)}"}
    agent = {"Authorization": f"Bearer {create_access_token(2)}"}
    content = BytesIO()
    Image.new("RGB", (4, 4), "blue").save(content, "PNG")
    files = {"file": ("logo.png", content.getvalue(), "image/png")}
    assert client.put("/organizations/2/logo", files=files, headers=agent).status_code == 403
    assert client.put("/organizations/1/logo", files={"file": ("x.png", b"not-image")}, headers=owner).status_code == 422
    result = client.put("/organizations/1/logo", files=files, headers=owner)
    assert result.status_code == 200, result.text
    response = client.get(result.json()["logo_url"])
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.content.startswith(b"\x89PNG")


def test_password_change_revokes_prior_jwt(portal):
    client, _ = portal
    auth = {"Authorization": f"Bearer {create_access_token(1)}"}
    response = client.patch("/users/1/password", headers=auth, json={
        "current_password": "Initial-password", "new_password": "Replacement-password",
    })
    assert response.status_code == 200, response.text
    assert client.get("/users/1", headers=auth).status_code == 401


def test_unassigned_queue_and_validation_require_correct_scope(portal):
    client, sessions = portal
    assert confirm(client, deposit(client, sessions)).status_code == 201
    owner = {"Authorization": f"Bearer {create_access_token(1)}"}
    agent = {"Authorization": f"Bearer {create_access_token(2)}"}
    assert len(client.get("/tickets/?organization_id=1&unassigned=true", headers=owner).json()) == 1
    assert client.get("/tickets/?organization_id=2&unassigned=true", headers=agent).status_code == 403
    unexpected = client.post("/public/organizations/org-1/tickets", json=PAYLOAD | {"status": "closed"})
    assert unexpected.status_code == 422
    too_large = client.post("/public/organizations/org-1/tickets",
                            json=PAYLOAD | {"description": "x" * 40000})
    assert too_large.status_code == 413


def test_redis_limit_denies_on_failure_and_threshold(monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    from redis import Redis
    from app.core.portal_security import enforce_limit

    def unavailable(*_args, **_kwargs):
        raise OSError("fixture")
    request = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))
    monkeypatch.setattr(Redis, "from_url", unavailable)
    with pytest.raises(HTTPException) as failure:
        enforce_limit(request, "login", 12)
    assert failure.value.status_code == 503

    from contextlib import nullcontext
    monkeypatch.setattr(Redis, "from_url",
                        lambda *_args, **_kwargs: nullcontext(SimpleNamespace(eval=lambda *_: 13)))
    with pytest.raises(HTTPException) as denied:
        enforce_limit(request, "login", 12)
    assert denied.value.status_code == 429
