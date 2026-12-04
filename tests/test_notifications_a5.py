from datetime import timedelta
from email import policy
from email.parser import BytesParser
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import select

from app.core.security import create_access_token
from app.models import OrganizationMember, Ticket, User
from app.models.notification import MailDispatch, Notification
from app.models.organization_invitation import OrganizationInvitation
from app.schemas.organization_request import VisitorOrganizationRequestCreate
from app.services import mail_dispatch_service as mail
from app.services.email_service import EmailService
from app.services.email_templates import MailBody, html_email
from app.services.notification_service import notify_roles
from app.services.organization_invitation_service import OrganizationInvitationService
from app.services.organization_request_service import OrganizationRequestService
from app.services.subscription_service import SubscriptionService, now_utc
from app.services.ticket_workflow_service import event
from test_public_portal import confirm, deposit, portal


def auth(user_id):
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def setup_members(sessions):
    with sessions.begin() as db:
        db.add_all([
            User(id=4, email="admin-a5@example.org", full_name="Admin A5", password_hash="fixture"),
            User(id=5, email="platform-a5@example.org", full_name="Platform A5", password_hash="fixture",
                 is_platform_admin=True),
        ])
        db.add_all([OrganizationMember(organization_id=2, user_id=1, role="owner"),
                    OrganizationMember(organization_id=2, user_id=4, role="admin")])


def test_event_fanout_cursor_filters_and_idempotent_read(portal):
    client, sessions = portal
    setup_members(sessions)
    assert confirm(client, deposit(client, sessions, "org-2")).status_code == 201
    with sessions.begin() as db:
        ticket = db.scalar(select(Ticket))
        for _ in range(2):
            notify_roles(db, "fixture:one-event", "document_indexed", 2, ("owner", "admin"),
                         data={"document_id": 12})
        event(db, ticket, "processing_completed", details={"result": "generated"}, audience="agent")
        event(db, ticket, "processing_failed", details={"attempt": 3})
    with sessions() as db:
        assert len(db.scalars(select(Notification).where(Notification.event_key == "fixture:one-event")).all()) == 2

    path = "/notifications"
    response = client.get(path, headers=auth(1), params={"organization_id": 2, "limit": 1})
    assert response.headers["cache-control"] == "private, no-store"
    page = response.json()
    assert page["unread_count"] == 2
    first = page["items"][0]
    second = client.get(path, headers=auth(1), params={"organization_id": 2, "cursor": page["next_cursor"]}).json()
    assert [item["kind"] for item in second["items"]] == ["ticket_confirmed"]
    assert client.patch(f"{path}/{first['id']}/read", headers=auth(4)).status_code == 404
    read = client.patch(f"{path}/{first['id']}/read", headers=auth(1)).json()
    assert read["read_at"] is not None
    assert client.patch(f"{path}/{first['id']}/read", headers=auth(1)).json() == read
    assert client.get(path, headers=auth(1), params={"unread": False}).json()["unread_count"] == 1
    assert client.get(path, headers=auth(1), params={"organization_id": 1}).json()["items"] == []
    assert client.post(path + "/read-all", headers=auth(1), params={"organization_id": 2}).json() == {"updated": 1}
    assert client.post(path + "/read-all", headers=auth(1)).json() == {"updated": 0}
    assert client.get(path, headers=auth(4)).json()["unread_count"] == 2
    assert {item["kind"] for item in client.get(path, headers=auth(2)).json()["items"]} == {
        "ticket_assigned", "ai_proposal_available", "ai_processing_failed",
    }
    with sessions.begin() as db:
        member = db.scalar(select(OrganizationMember).where(OrganizationMember.user_id == 4))
        member.quota_suspended = True
    assert client.get(path, headers=auth(4)).json()["items"] == []
    assert client.get(path, headers=auth(5)).json()["items"] == []
    with sessions.begin() as db:
        db.scalar(select(Ticket)).assigned_to = None
    assert client.get(path, headers=auth(2)).json()["items"] == []


def test_quota_thresholds_and_payment_notifications_are_deduplicated(portal):
    client, sessions = portal
    with sessions.begin() as db:
        service = SubscriptionService(db, 1)
        for _ in range(2):
            service.notify_quota("tickets", 200, 200, "free", now_utc())
        failed = service.pay(1, "upgrade", "failed", "fixture-failure")
        assert service.pay(1, "upgrade", "failed", "fixture-failure").id == failed.id
        service.pay(1, "upgrade", "success", "fixture-success")
    messages = client.get("/notifications", headers=auth(1)).json()["items"]
    assert {item["data"]["threshold"] for item in messages if item["kind"] == "quota_threshold"} == {80, 100}
    assert sorted(item["kind"] for item in messages) == [
        "payment_failed", "payment_success", "quota_threshold", "quota_threshold", "subscription_activated",
    ]


def test_invitation_outbox_retries_without_raw_token_and_delivers_once(portal, monkeypatch):
    client, sessions = portal
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:5173")
    with sessions() as db:
        invitation, token = OrganizationInvitationService.create_invitation(db, 1, 1, "invitee@example.org", "member")
        invitation_id = invitation.id
    delivered = []

    def flaky(*args):
        delivered.append(args)
        if len(delivered) == 1:
            raise OSError("fixture")

    monkeypatch.setattr(EmailService, "send_email", flaky)
    with sessions() as db:
        job = db.scalars(select(MailDispatch)).one()
        job_id = job.id
        assert job.nonce and token != job.nonce and token not in job.event_key and job.nonce not in job.event_key
    mail.poll_mail_dispatches(sessions)
    mail.poll_mail_dispatches(sessions)
    assert len(delivered) == 1
    with sessions.begin() as db:
        job = db.get(MailDispatch, job_id)
        assert job.attempts == 1 and job.last_error == "OSError"
        job.due_at = mail.now() - timedelta(seconds=1)
    mail.poll_mail_dispatches(sessions)
    mail.poll_mail_dispatches(sessions)
    assert len(delivered) == 2
    address, title, body = delivered[-1]
    assert address == "invitee@example.org"
    assert parse_qs(urlsplit(body.link).query)["token"] == [token]
    assert body.link.replace("&", "&amp;") in html_email(title, body)
    with sessions() as db:
        assert db.get(MailDispatch, job_id).sent_at is not None
        assert db.get(MailDispatch, job_id).nonce is None
        assert db.get(OrganizationInvitation, invitation_id).token_hash != token
    assert [item["kind"] for item in client.get("/notifications", headers=auth(1)).json()["items"]] == [
        "invitation_created",
    ]


def test_request_mail_and_platform_notifications_share_business_commit(portal, monkeypatch):
    client, sessions = portal
    setup_members(sessions)
    delivered = []
    monkeypatch.setattr(EmailService, "send_email", lambda *args: delivered.append(args))
    with sessions() as db:
        request = OrganizationRequestService(db).submit_visitor(VisitorOrganizationRequestCreate(
            name="Test Organization", email="organization-a5@example.org", full_name="Visitor A5",
            personal_email="visitor-a5@example.org", password="Visitor-password-123",
            organization_type="Test", description="Test support organization",
        ))
        request_id = request.id
    assert delivered == []
    assert client.get("/notifications", headers=auth(5), params={"scope": "platform"}).json()["unread_count"] == 1
    mail.poll_mail_dispatches(sessions)
    with sessions() as db:
        OrganizationRequestService(db).reject_request(request_id, 5, "Motif <b>privé</b>")
    mail.poll_mail_dispatches(sessions)
    assert len(delivered) == 2
    assert all(address == "visitor-a5@example.org" for address, _, _ in delivered)
    assert "&lt;b&gt;privé&lt;/b&gt;" in html_email(*delivered[1][1:])


def test_mime_contains_plain_and_html_with_safe_localized_cta(monkeypatch):
    from app.services import email_service

    sent = []

    class SMTP:
        def __init__(self, *_args, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def send_message(self, message):
            sent.append(BytesParser(policy=policy.default).parsebytes(message.as_bytes()))

    monkeypatch.setattr(email_service.smtplib, "SMTP", SMTP)
    monkeypatch.setenv("FRONTEND_URL", "https://helpdesk.example.org")
    for locale in ("fr", "en"):
        title, body = mail.invitation_message("<Other & Company>", "token", locale)
        EmailService.send_email("fixture@example.org", title, body)
    for locale, message in zip(("fr", "en"), sent, strict=True):
        assert "<Other & Company>" in message.get_body(preferencelist=("plain",)).get_content()
        html = message.get_body(preferencelist=("html",)).get_content()
        assert f'lang="{locale}"' in html and "&lt;Other &amp; Company&gt;" in html
        assert "Open secure link" in html if locale == "en" else "Ouvrir le lien sécurisé" in html
    untrusted = html_email("Subject", MailBody("https://untrusted.example.org"))
    assert 'href="https://untrusted.example.org"' not in untrusted


def test_document_dispatch_failure_persists_notifications_without_filename(portal, monkeypatch, tmp_path):
    from app.services import knowledge_indexing
    from app.services.knowledge_service import KnowledgeService

    client, sessions = portal
    setup_members(sessions)
    monkeypatch.setenv("KNOWLEDGE_STORAGE_DIR", str(tmp_path))

    def unavailable(*_):
        raise ConnectionError("fixture")

    monkeypatch.setattr(knowledge_indexing, "enqueue_index", unavailable)
    with sessions() as db:
        document = KnowledgeService(db, 4, 2).upload("private-a5.md", b"Example content.")
        doc_id = document.id
        assert document.status == "failed"
    for actor in (1, 4):
        response = client.get("/notifications", headers=auth(actor))
        assert response.status_code == 200 and "private-a5.md" not in response.text
        assert response.json()["items"][0]["data"] == {"document_id": doc_id}
        assert response.json()["items"][0]["kind"] == "document_index_failed"
    assert client.get("/notifications", headers=auth(2)).json()["items"] == []


def test_queued_mail_stops_after_five_attempts(portal, monkeypatch):
    _, sessions = portal
    with sessions() as db:
        OrganizationInvitationService.create_invitation(db, 1, 1, "exhausted-a5@example.org", "member")
    calls = []

    def unavailable(*_):
        calls.append(True)
        raise OSError()

    monkeypatch.setattr(EmailService, "send_email", unavailable)
    for _ in range(6):
        with sessions.begin() as db:
            job = db.scalars(select(MailDispatch)).one()
            job.due_at = mail.now() - timedelta(seconds=1)
        mail.poll_mail_dispatches(sessions)
    with sessions() as db:
        job = db.scalars(select(MailDispatch)).one()
        assert job.attempts == 5 and job.discarded_at is not None and job.nonce is None
    assert len(calls) == 5


def test_platform_event_and_private_notifications_hidden_after_org_deactivation(portal):
    from app.services.organization_service import OrganizationService

    client, sessions = portal
    setup_members(sessions)
    assert confirm(client, deposit(client, sessions, "org-2")).status_code == 201
    assert client.get("/notifications", headers=auth(4)).json()["unread_count"] == 1
    with sessions() as db:
        OrganizationService(db).deactivate_organization(2)
    assert client.get("/notifications", headers=auth(4)).json()["items"] == []
    items = client.get("/notifications", headers=auth(5), params={"scope": "platform"}).json()["items"]
    assert [(row["kind"], row["data"]) for row in items] == [
        ("organization_deactivated", {"organization_id": 2}),
    ]


def test_acceptance_notifies_owner_and_counts_agent_quota_without_late_mail(portal, monkeypatch):
    client, sessions = portal
    with sessions() as db:
        _, token = OrganizationInvitationService.create_invitation(db, 1, 1, "agent@example.org", "member")
        member = OrganizationInvitationService.accept_invitation(db, 2, token)
        assert member.user_id == 2 and member.organization_id == 1
    sent = []
    monkeypatch.setattr(EmailService, "send_email", lambda *args: sent.append(args))
    mail.poll_mail_dispatches(sessions)
    assert sent == []
    items = client.get("/notifications", headers=auth(1)).json()["items"]
    assert sorted(item["kind"] for item in items) == [
        "invitation_accepted", "invitation_created", "quota_threshold", "quota_threshold",
    ]


def test_reminder_inbox_is_created_once_even_when_smtp_retries(portal, monkeypatch):
    from app.models.subscription import SubscriptionNotification
    from app.services import subscription_maintenance
    from app.services.subscription_service import utc

    client, sessions = portal
    with sessions.begin() as db:
        SubscriptionService(db, 1).pay(1, "upgrade", "success", "reminder-fixture")
    with sessions() as db:
        job = db.scalars(select(SubscriptionNotification).where(SubscriptionNotification.event == "reminder")).one()
        reminder_id, due_at = job.id, utc(job.due_at)
    sent = []

    def flaky(*args):
        sent.append(args)
        if len(sent) == 1:
            raise OSError()

    monkeypatch.setattr(EmailService, "send_email", flaky)
    for instant in (due_at, due_at + timedelta(minutes=3), due_at + timedelta(minutes=4)):
        monkeypatch.setattr(subscription_maintenance, "now_utc", lambda: instant)
        with sessions.begin() as db:
            subscription_maintenance.deliver(db, 1, reminder_id)
    assert len(sent) == 2
    items = client.get("/notifications", headers=auth(1)).json()["items"]
    assert [item["kind"] for item in items].count("subscription_reminder") == 1


def test_legacy_invitation_with_only_a_hash_can_still_be_accepted(portal):
    import hashlib

    client, sessions = portal
    legacy_token = "legacy-invitation-fixture-token"
    with sessions.begin() as db:
        db.add(OrganizationInvitation(
            organization_id=1, email="agent@example.org", token_hash=hashlib.sha256(legacy_token.encode()).hexdigest(),
            role="member", status="pending", invited_by=1, expires_at=now_utc() + timedelta(days=1),
        ))
    response = client.post("/invitations/accept", headers=auth(2), json={"token": legacy_token})
    assert response.status_code == 200, response.text
    assert legacy_token not in response.text
    invalid = "private-token-" + "x" * 512
    rejected = client.post("/invitations/accept", headers=auth(2), json={"token": invalid})
    assert rejected.status_code == 422 and invalid not in rejected.text
    with sessions() as db:
        assert db.scalars(select(OrganizationInvitation.status)).one() == "accepted"
        assert db.scalar(select(MailDispatch)) is None


def test_mail_discards_superseded_revoked_and_expired_invitation_jobs(portal, monkeypatch):
    _, sessions = portal
    sent = []
    monkeypatch.setattr(EmailService, "send_email", lambda *args: sent.append(args))
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:5173")
    with sessions() as db:
        invitation, old_token = OrganizationInvitationService.create_invitation(db, 1, 1, "rotate@example.org", "member")
        _, new_token = OrganizationInvitationService.resend_invitation(db, 1, 1, invitation.id)
    assert old_token != new_token
    mail.poll_mail_dispatches(sessions)
    assert len(sent) == 1 and new_token in sent[0][2] and old_token not in sent[0][2]
    with sessions() as db:
        OrganizationInvitationService.revoke_invitation(db, 1, 1, invitation.id)
        revoked, _ = OrganizationInvitationService.create_invitation(db, 1, 1, "revoke@example.org", "member")
        OrganizationInvitationService.revoke_invitation(db, 1, 1, revoked.id)
        expired, _ = OrganizationInvitationService.create_invitation(db, 1, 1, "expire@example.org", "member")
        expired.expires_at = now_utc() - timedelta(seconds=1)
        db.commit()
    mail.poll_mail_dispatches(sessions)
    assert len(sent) == 1
    with sessions() as db:
        rows = db.scalars(select(MailDispatch).order_by(MailDispatch.id)).all()
        assert [row.sent_at is not None for row in rows] == [False, True, False, False]
        assert all(row.nonce is None for row in rows)
        assert sum(row.discarded_at is not None for row in rows) == 3


def test_transaction_rolls_back_inbox_and_mail_together(portal):
    import pytest

    _, sessions = portal
    with pytest.raises(RuntimeError, match="fixture rollback"):
        with sessions.begin() as db:
            notify_roles(db, "fixture:rollback", "document_indexed", 1, ("owner",))
            mail.queue_mail(db, "request_received", 99, "rollback@example.org")
            raise RuntimeError("fixture rollback")
    with sessions() as db:
        assert db.scalar(select(Notification)) is None
        assert db.scalar(select(MailDispatch)) is None


def test_role_change_hides_org_notifications_but_keeps_personal_scope(portal):
    from app.services.notification_service import notify_personal

    client, sessions = portal
    setup_members(sessions)
    with sessions.begin() as db:
        notify_roles(db, "fixture:admin-only", "document_indexed", 2, ("admin",))
        notify_personal(db, 4, "fixture:personal", "organization_request_approved", data={"request_id": 1})
        private_id = db.scalar(select(Notification.id).where(Notification.event_key == "fixture:admin-only"))
    with sessions.begin() as db:
        original_agent = db.scalar(select(OrganizationMember).where(OrganizationMember.user_id == 2))
        original_agent.is_active = False
        membership = db.scalar(select(OrganizationMember).where(OrganizationMember.user_id == 4))
        membership.role = "member"
    result = client.get("/notifications", headers=auth(4)).json()
    assert result["unread_count"] == 1 and [row["scope"] for row in result["items"]] == ["personal"]
    assert client.patch(f"/notifications/{private_id}/read", headers=auth(4)).status_code == 404
    assert client.post("/notifications/read-all", headers=auth(4), params={"organization_id": 2}).json() == {"updated": 0}
    assert client.post("/notifications/read-all", headers=auth(4), params={"scope": "personal"}).json() == {"updated": 1}


def test_invalid_origin_rejects_browser_ambiguous_forms():
    import pytest

    from app.services.email_templates import secure_origin

    for origin in ("https://example.org:invalid", "https://example.org\\path",
                   "https://example.org\n", "https://user@example.org", "http://example.org",
                   "https://example.org?", "https://example.org#", "https://@example.org"):
        with pytest.raises(ValueError):
            secure_origin(origin)


def test_legitimate_reassignments_keep_distinct_event_keys(portal):
    from app.services.ticket_workflow_service import assign

    client, sessions = portal
    setup_members(sessions)
    assert confirm(client, deposit(client, sessions, "org-2")).status_code == 201
    with sessions.begin() as db:
        SubscriptionService(db, 2).pay(1, "upgrade", "success", "pro-reassign")
        db.add(User(id=7, full_name="Second Agent", email="second-a5@example.org", password_hash="fixture"))
        db.flush()
        db.add(OrganizationMember(organization_id=2, user_id=7, role="member"))
        db.flush()
        ticket = db.scalar(select(Ticket))
        assign(db, ticket, 7, actor_id=1)
        assign(db, ticket, 2, actor_id=1)
        assign(db, ticket, 7, actor_id=1)
    items = client.get("/notifications", headers=auth(7)).json()["items"]
    reassigned = [item["event_key"] for item in items if item["kind"] == "ticket_reassigned"]
    assert len(reassigned) == len(set(reassigned)) == 2
    assert client.get("/notifications", headers=auth(2)).json()["items"] == []
