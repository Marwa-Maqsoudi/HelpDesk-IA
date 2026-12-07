from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.security import create_access_token
from app.models import Organization, OrganizationMember, Ticket, User
from app.models.administration import AuditEvent, MonitoringIncident
from app.models.notification import Notification
from app.models.public_portal import PortalMail, PublicTracking
from app.models.subscription import MonthlyUsage, Subscription, SubscriptionHistory
from app.services import monitoring_probe, public_portal_mail
from app.services.audit_service import record_audit
from app.services.monitoring_state import observation, persist_snapshot
from app.services.organization_invitation_service import OrganizationInvitationService
from app.services.organization_service import OrganizationService
from app.services.subscription_service import now_utc
from test_public_portal import PAYLOAD, confirm, deposit, latest_token, portal


def auth(actor):
    return {"Authorization": f"Bearer {create_access_token(actor)}"}


def seed_admin(sessions):
    with sessions.begin() as db:
        db.add(User(id=9, email="a6@example.org", full_name="A6 Admin", password_hash="fixture", is_platform_admin=True))


def test_platform_dtos_and_tenant_membership_remain_separate(portal):
    client, sessions = portal
    seed_admin(sessions)
    assert confirm(client, deposit(client, sessions, "org-2")).status_code == 201
    with sessions() as db:
        tid = db.scalar(select(Ticket.id))
    assert client.get("/admin/memberships").status_code == 401
    assert client.get("/admin/memberships", headers=auth(1)).status_code == 403
    response = client.get("/admin/memberships", headers=auth(9), params={"limit": 1, "organization_id": 2})
    assert response.status_code == 200 and response.json()["items"][0]["role"] == "member"
    assert "email" not in response.text
    assert client.get(f"/tickets/{tid}", headers=auth(9), params={"organization_id": 2}).status_code in (403, 404)
    assert client.get("/organizations/2/knowledge/documents", headers=auth(9)).status_code == 403
    with sessions.begin() as db:
        db.add(OrganizationMember(organization_id=2, user_id=9, role="admin"))
    assert client.get(f"/tickets/{tid}", headers=auth(9), params={"organization_id": 2}).status_code == 200


def test_operational_invitation_guard_for_four_actions(portal):
    client, sessions = portal
    with sessions() as db:
        invitation, _ = OrganizationInvitationService.create_invitation(db, 1, 1, "a6-invited@example.org")
        iid = invitation.id
    with sessions.begin() as db:
        db.scalar(select(OrganizationMember).where(OrganizationMember.organization_id == 1)).quota_suspended = True
    path = "/organizations/1/invitations"
    for method, suffix, body in (("GET", "", None), ("POST", "", {"email": "new@example.org"}),
                                  ("POST", f"/{iid}/resend", None), ("PATCH", f"/{iid}/revoke", None)):
        response = client.request(method, path + suffix, headers=auth(1), json=body)
        assert response.status_code == 403, response.text


def test_activation_invalidates_portal_access_but_recovery_survives(portal, monkeypatch):
    client, sessions = portal
    seed_admin(sessions)
    reference = confirm(client, deposit(client, sessions, "org-2")).json()["reference"]
    _, old_link = latest_token(sessions, "created")
    old_session = client.post("/public/ticket-tracking/exchange", json={"token": old_link}).json()["access_token"]
    assert client.post("/public/ticket-tracking/recovery", json={"reference": reference, "email": PAYLOAD["email"]}).status_code == 202
    _, obsolete_recovery = latest_token(sessions, "recovery")
    pending = deposit(client, sessions, "org-2")
    with sessions() as db:
        OrganizationService(db).deactivate_organization(2, actor_id=9)
    activation = "/admin/organizations/2/activate"
    body = {"reason_code": "operations_restored"}
    conflict = client.post(activation, headers=auth(9), json=body)
    assert conflict.status_code == 409 and conflict.json()["detail"]["code"] == "owner_recovery_required"
    with sessions.begin() as db:
        db.add(OrganizationMember(organization_id=2, user_id=1, role="owner"))
        db.add(User(id=10, full_name="Prior member", email="prior@example.org", password_hash="fixture"))
        db.add(User(id=11, full_name="Second agent", email="secondary@example.org", password_hash="fixture"))
        db.flush()
        db.add(OrganizationMember(organization_id=2, user_id=10, role="member", is_active=False))
        db.add(OrganizationMember(organization_id=2, user_id=11, role="member"))
        prior = db.get(Subscription, 2)
        prior.plan_code = "pro"
        prior.starts_at = now_utc() - timedelta(days=31)
        prior.ends_at = now_utc() - timedelta(days=1)
    activated = client.post(activation, headers=auth(9), json=body)
    assert activated.status_code == 200, activated.text
    assert client.post(activation, headers=auth(9), json=body).status_code == 409
    assert client.get("/public/organizations/org-2").status_code == 200
    assert confirm(client, pending).status_code == 410
    for token in (old_link, obsolete_recovery):
        assert client.post("/public/ticket-tracking/exchange", json={"token": token}).status_code == 401
    assert client.get("/public/ticket-tracking/current", headers={"Tracking-Session": old_session}).status_code == 401
    with sessions() as db:
        assert db.get(Subscription, 2).plan_code == "free"
        members = {m.user_id: m for m in db.scalars(select(OrganizationMember).where(
            OrganizationMember.organization_id == 2))}
        assert not members[10].is_active
        assert members[2].quota_suspended and members[11].quota_suspended
        assert db.scalar(select(MonthlyUsage.tickets)) == 1
        assert len(db.scalars(select(Ticket)).all()) == 1
        assert all(row.nonce is None for row in db.scalars(select(PortalMail)))
    monkeypatch.setattr(public_portal_mail.EmailService, "send_email", lambda *_: None)
    assert client.post("/public/ticket-tracking/recovery", json={"reference": reference, "email": PAYLOAD["email"]}).status_code == 202
    _, recovered = latest_token(sessions, "recovery")
    assert recovered not in {old_link, obsolete_recovery}
    public_portal_mail.poll_portal_mail(sessions)
    assert client.post("/public/ticket-tracking/exchange", json={"token": recovered}).status_code == 200
    with sessions() as db:
        assert db.scalars(select(PublicTracking.reference)).one() == reference


def test_audit_pagination_allowlist_append_only_and_atomic_rollback(portal, monkeypatch):
    from app.services import organization_activation

    client, sessions = portal
    seed_admin(sessions)
    with sessions.begin() as db:
        row = record_audit(db, "organization_deactivated", 3, actor_id=9, organization_id=3)
        other = record_audit(db, "organization_updated", 3, actor_id=9, organization_id=3)
        other.occurred_at = row.occurred_at
        db.flush()
        row_id = row.id
    first = client.get("/admin/audit-events", headers=auth(9), params={"organization_id": 3, "limit": 1}).json()
    second = client.get("/admin/audit-events", headers=auth(9), params={
        "organization_id": 3, "cursor": first["next_cursor"],
    }).json()
    assert first["items"][0]["id"] != second["items"][0]["id"]
    assert second["items"][0]["details"] == {}
    assert client.get("/admin/audit-events", headers=auth(9), params={"cursor": "%%%"}).status_code == 422
    with pytest.raises(ValueError, match="append-only"):
        with sessions.begin() as db:
            db.delete(db.get(AuditEvent, row_id))
    with pytest.raises(ValueError, match="Invalid audit metadata"):
        with sessions.begin() as db:
            record_audit(db, "organization_updated", 3, details={"email": "secret@example.org"})

    # Force rollback after both the audit and inbox insertions.
    original_notify = organization_activation.notify_platform

    def failed(*args, **kwargs):
        original_notify(*args, **kwargs)
        raise RuntimeError("fixture")

    with sessions.begin() as db:
        db.add(OrganizationMember(organization_id=3, user_id=1, role="owner"))
    monkeypatch.setattr(organization_activation, "notify_platform", failed)
    with pytest.raises(RuntimeError, match="fixture"):
        with sessions() as db:
            organization_activation.activate_organization(db, 3, 9, "administrative_review")
    with sessions() as db:
        assert not db.get(Organization, 3).is_active
        assert not db.scalars(select(AuditEvent).where(AuditEvent.action == "organization_activated")).all()
        assert not db.scalars(select(Notification)).all()


def test_superadmin_subscription_get_is_read_only_even_when_pro_expired(portal):
    client, sessions = portal
    seed_admin(sessions)
    with sessions.begin() as db:
        db.add(Subscription(organization_id=1, plan_code="pro", starts_at=now_utc() - timedelta(days=31),
                            ends_at=now_utc() - timedelta(days=1)))
    for path in ("/admin/subscriptions", "/admin/subscriptions/1", "/organizations/1/subscription",
                 "/organizations/1/subscription/usage", "/organizations/1/subscription/history",
                 "/organizations/1/subscription/compliance"):
        assert client.get(path, headers=auth(9)).status_code == 200
    with sessions() as db:
        assert db.get(Subscription, 1).plan_code == "pro"
        assert db.scalar(select(SubscriptionHistory)) is None
        assert db.scalar(select(AuditEvent)) is None


def test_monitoring_uses_snapshot_and_incident_hysteresis(portal, monkeypatch):
    client, sessions = portal
    seed_admin(sessions)
    at = now_utc()
    assert client.get("/admin/monitoring", headers=auth(9)).status_code == 503
    original = {
        "fastapi": observation("available", "ok"),
        "redis": observation("unavailable", "unreachable", counts={"secret": 123}),
        "smtp": observation("degraded", "missing"),
        "rq_knowledge": observation("unknown", "dependency"),
    }
    original["redis"]["internal_url"] = "secret-url"
    for sample in range(4):
        with sessions.begin() as db:
            persist_snapshot(db, original, at + timedelta(seconds=sample))

    def forbidden(*_args):
        raise AssertionError("HTTP read must not run probes")

    monkeypatch.setattr(monitoring_probe, "collect", forbidden)
    response = client.get("/admin/monitoring", headers=auth(9))
    assert response.status_code == 200 and response.headers["cache-control"] == "private, no-store"
    assert "secret" not in response.text
    states = {row["state"] for row in response.json()["components"]}
    assert states == {"available", "degraded", "unavailable", "unknown"}
    assert client.get("/admin/monitoring", headers=auth(1)).status_code == 403
    for state in ("unknown", "available", "available"):
        with sessions.begin() as db:
            persist_snapshot(db, {"redis": observation(state, "ok" if state == "available" else "dependency")},
                             at - timedelta(minutes=10))
    stale = client.get("/admin/monitoring", headers=auth(9)).json()
    assert stale["stale"] and {row["state"] for row in stale["components"]} == {"unknown"}
    with sessions() as db:
        redis_notifications = [row.kind for row in db.scalars(select(Notification)) if row.data["component"] == "redis"]
        assert sorted(redis_notifications) == ["monitoring_incident_opened", "monitoring_incident_resolved"]
        assert db.scalars(select(MonitoringIncident).where(MonitoringIncident.component == "redis")).one().resolved_at


def test_smtp_probe_ehlo_and_ollama_catalog_only(monkeypatch):
    class FakeSMTP:
        def __init__(self, *_, timeout):
            assert timeout <= 2

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def ehlo(self):
            return 250, b"fixture"

    monkeypatch.setattr(monitoring_probe.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setenv("OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "fixture")
    monkeypatch.setattr(monitoring_probe, "fetch_json", lambda origin, path: (
        {"models": [{"name": "fixture"}]} if path == "/api/tags" else pytest.fail("not a catalog request")))
    assert monitoring_probe.smtp()["smtp"]["state"] == "available"
    assert monitoring_probe.ollama()["state"] == "available"


def test_activation_revokes_pending_internal_invitation(portal):
    from app.models.notification import MailDispatch
    from app.models.organization_invitation import OrganizationInvitation

    client, sessions = portal
    seed_admin(sessions)
    with sessions() as db:
        invite, token = OrganizationInvitationService.create_invitation(db, 1, 1, "agent@example.org")
        invite_id = invite.id
        OrganizationService(db).deactivate_organization(1, actor_id=9)
    response = client.post("/admin/organizations/1/activate", headers=auth(9),
                           json={"reason_code": "compliance_resolved"})
    assert response.status_code == 200, response.text
    assert client.post("/invitations/accept", headers=auth(2), json={"token": token}).status_code == 400
    with sessions() as db:
        assert db.get(OrganizationInvitation, invite_id).status == "revoked"
        delivery = db.scalars(select(MailDispatch).where(MailDispatch.resource_id == invite_id)).one()
        assert delivery.discarded_at is not None and delivery.nonce is None


@pytest.mark.parametrize(("manifest", "expected"), [
    pytest.param(b'{"version":"1","scikit_learn":"1.7","metadata":"' + b"x" * (109 * 1024) + b'"}',
                 "available", id="valid-over-64-kib"),
    pytest.param(b'{"version":', "degraded", id="invalid-json"),
    pytest.param(b'[]', "degraded", id="not-an-object"),
    pytest.param(b'{"scikit_learn":"1.7"}', "degraded", id="missing-version"),
    pytest.param(b'{"version":"1","scikit_learn":17}', "degraded", id="invalid-scikit-learn"),
    pytest.param(b'{"version":"1","scikit_learn":"1.7"}' + b" " * (1024 * 1024),
                 "degraded", id="valid-json-over-one-mib"),
])
def test_classification_artifacts_validate_bounded_manifest(tmp_path, monkeypatch, manifest, expected):
    monkeypatch.setenv("CLASSIFICATION_MODEL_DIR", str(tmp_path))
    monkeypatch.setenv("EMBEDDING_MODEL_DIR", str(tmp_path / "minilm"))
    for name in ("category.joblib", "intent.joblib"):
        (tmp_path / name).write_bytes(b"readable but not a Joblib payload")
    (tmp_path / "manifest.json").write_bytes(manifest)

    classifiers = monitoring_probe.artifacts()["classifiers"]

    assert classifiers["state"] == expected
    assert classifiers["code"] == ("artifacts_present" if expected == "available" else "artifacts_invalid")


def test_redis_failure_leaves_rq_unknown(monkeypatch):
    from redis import Redis

    def disconnected(*_args, **_kwargs):
        raise TimeoutError("fixture")

    monkeypatch.setattr(Redis, "from_url", disconnected)
    result = monitoring_probe.redis_and_rq()
    assert result["redis"]["state"] == "unavailable"
    assert result["rq_knowledge"]["state"] == result["rq_ticket_ai"]["state"] == "unknown"


@pytest.mark.parametrize("interrupted", [False, True])
def test_monitor_collector_is_reaped_after_deadline_or_stop(monkeypatch, interrupted):
    from app.services import subscription_maintenance

    waits = []
    events = []

    class Stop:
        def is_set(self):
            return len(waits) >= (1 if interrupted else 25)

        def wait(self, timeout):
            waits.append(timeout)
            return self.is_set()

    class Child:
        def __init__(self, command, **_params):
            assert command[-1] == "app.services.monitoring_probe"

        def __enter__(self):
            return self

        def __exit__(self, *_):
            events.append("reaped")

        def poll(self):
            return None

        def kill(self):
            events.append("killed")

    monkeypatch.setenv("MONITOR_BUDGET_SECONDS", "6")
    monkeypatch.setattr(subscription_maintenance.subprocess, "Popen", Child)
    subscription_maintenance.monitor_loop(Stop())
    assert events == ["killed", "reaped"]
    assert waits[:-1] == [0.25] * (1 if interrupted else 24)


def test_monitoring_db_failure_returns_generic_503(portal):
    from sqlalchemy.exc import OperationalError

    from app.database import get_db
    from app.main import app

    client, _ = portal
    old = app.dependency_overrides[get_db]

    def offline():
        raise OperationalError("internal secret statement", {}, OSError("private host"))

    app.dependency_overrides[get_db] = offline
    try:
        response = client.get("/admin/monitoring", headers=auth(9))
    finally:
        app.dependency_overrides[get_db] = old
    assert response.status_code == 503
    assert response.headers["cache-control"] == "private, no-store"
    assert "secret" not in response.text and "private host" not in response.text


def test_rq_probe_empty_queues_are_available_with_fresh_worker(monkeypatch):
    from redis import Redis
    from rq import Queue, Worker
    from rq.utils import utcformat

    class ReadOnlyRedis:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def ping(self):
            return True

        def pipeline(self, *, transaction):
            assert transaction is False
            return self

        def hget(self, _key, field):
            assert field == "last_heartbeat"

        def execute(self):
            return [utcformat(now_utc()).encode("ascii")]

    monkeypatch.setattr(Redis, "from_url", lambda *_args, **_kwargs: ReadOnlyRedis())
    monkeypatch.setattr(Worker, "all_keys", lambda **_: ["worker-fixture"])
    monkeypatch.setattr(Queue, "count", property(lambda _: 0))
    monkeypatch.setattr(Queue, "get_job_ids", lambda *_args, **_kwargs: [])
    result = monitoring_probe.redis_and_rq()
    for key in ("rq_knowledge", "rq_ticket_ai"):
        assert result[key]["state"] == "available"
        assert result[key]["counts"] == {"workers": 1, "queued": 0, "oldest_seconds": 0}


def test_b7_platform_directories_and_pagination(portal):
    client, sessions = portal
    seed_admin(sessions)
    with sessions.begin() as db:
        for index in range(24):
            db.add(Organization(name=f"B7 directory {index}", slug=f"b7-directory-{index}",
                                email=f"b7-{index}@example.org", organization_type="Test",
                                description="Administrative fixture", is_active=index % 2 == 0))
    paths = ("/admin/requests", "/admin/organizations", "/admin/users",
             "/admin/transactions", "/admin/monitoring/incidents")
    for path in paths:
        assert client.get(path).status_code == 401
        assert client.get(path, headers=auth(1)).status_code == 403
        assert client.get(path, headers=auth(9)).status_code == 200
    rows = [
        client.get("/admin/organizations", headers=auth(9),
                   params={"search": "B7 directory", "limit": 10, "skip": offset}).json()
        for offset in (0, 10, 20)
    ]
    assert [len(page) for page in rows] == [10, 10, 4]
    assert len({row["id"] for page in rows for row in page}) == 24
    assert any(not row["is_active"] for row in rows[0])
    assert client.get(f"/admin/organizations/{rows[0][0]['id']}", headers=auth(9)).status_code == 200
    assert "password_hash" not in client.get("/admin/users/9", headers=auth(9)).json()
    assert client.get("/admin/users/9", headers=auth(9)).json()["is_platform_admin"] is True

def test_b718_administrative_identity_projection_and_search(portal):
    client, sessions = portal
    seed_admin(sessions)
    with sessions.begin() as db:
        organization = db.get(Organization, 2)
        organization.logo_url = "/public/logos/" + "a" * 32
        db.get(User, 2).email = "unique-search-value@example.org"
        record_audit(db, "organization_updated", 2, organization_id=2, actor_id=9)
        record_audit(db, "organization_updated", 2, organization_id=2)
    headers = auth(9)
    found = client.get("/admin/users", headers=headers, params={"search": "unique-search-value", "organization_id": 2})
    assert found.status_code == 200
    assert [row["id"] for row in found.json()] == [2]
    assert found.json()[0]["organization_roles"] == ["member"]

    memberships = client.get("/admin/memberships", headers=headers, params={"organization_id": 2}).json()
    member = next(row for row in memberships["items"] if row["user_id"] == 2)
    assert member["user"]["full_name"]
    assert "email" not in member["user"]
    assert member["organization"]["logo_url"] == "/public/logos/" + "a" * 32

    audit = client.get("/admin/audit-events", headers=headers,
                       params={"action": "organization_updated", "organization_id": 2}).json()["items"]
    assert next(row for row in audit if row["actor_type"] == "system")["actor"] is None
    event = next(row for row in audit if row["actor_type"] == "user")
    assert event["actor"] == {"id": 9, "full_name": "A6 Admin"}
    assert event["organization"] == member["organization"]
    assert client.get("/admin/audit-events", headers=auth(2)).status_code == 403

def test_b719_request_identity_uses_visitor_snapshot_or_account(portal):
    from app.models.organization_request import OrganizationRequest

    client, sessions = portal
    seed_admin(sessions)
    with sessions.begin() as db:
        db.get(Organization, 1).logo_url = "/public/logos/" + "a" * 32
        db.add_all([
            OrganizationRequest(name="Historical account", email="org@example.org", slug="account-history",
                                organization_type="Test", description="History", status="approved",
                                requested_by=1, organization_id=1),
            OrganizationRequest(name="Visitor", email="org@example.org", slug="visitor-history",
                                organization_type="Test", description="History", requested_by=1,
                                applicant_name="Original visitor", applicant_email="visitor@example.org"),
            OrganizationRequest(name="Unlinked", email="org@example.org", slug="unlinked-history",
                                organization_type="Test", description="History"),
        ])
    path = "/admin/requests"
    rows = {row["name"]: row for row in client.get(path, headers=auth(9)).json()}
    assert rows["Historical account"]["applicant"] == {"full_name": "Owner", "email": "owner@example.org"}
    assert rows["Historical account"]["organization"]["logo_url"] == "/public/logos/" + "a" * 32
    assert rows["Visitor"]["applicant"] == {"full_name": "Original visitor", "email": "visitor@example.org"}
    assert rows["Unlinked"]["applicant"] is None
    found = client.get(path, headers=auth(9), params={"search": "owner@example.org", "status": "approved"}).json()
    assert [row["name"] for row in found] == ["Historical account"]
    assert "applicant_password_hash" not in rows["Historical account"]
    assert client.get(path, headers=auth(1)).status_code == 403
