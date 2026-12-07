"""Explicitly opt-in SMTP validation against a loopback-only Mailpit sink."""
import json
import os
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.notification import MailDispatch
from app.models.public_portal import PortalMail
from app.services.mail_dispatch_service import poll_mail_dispatches
from app.services.organization_invitation_service import OrganizationInvitationService
from app.services.public_portal_mail import poll_portal_mail
from test_public_portal import PAYLOAD, portal


def test_mailpit_loopback_delivers_once_per_flow(portal, monkeypatch):
    if os.environ.get("A5_RUN_MAILPIT") != "1":
        pytest.skip("Requires explicit A5_RUN_MAILPIT=1 and isolated loopback Mailpit.")
    # Disable system proxy configuration for the loopback Mailpit API too.
    opener = build_opener(ProxyHandler({}))

    def messages():
        with opener.open("http://127.0.0.1:18025/api/v1/messages", timeout=5) as response:
            return json.load(response)["messages"] or []

    assert messages() == [], "Use a fresh isolated Mailpit inbox."
    monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("SMTP_PORT", "11025")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "helpdesk-a5@example.invalid")
    monkeypatch.setenv("FRONTEND_URL", "http://localhost:5173")
    client, sessions = portal
    suffix = uuid4().hex[:8]
    invitation_email = f"a5-invite-{suffix}@example.org"
    confirmation_email = f"a5-confirm-{suffix}@example.org"
    with sessions() as db:
        OrganizationInvitationService.create_invitation(db, 1, 1, invitation_email, "member")
    assert client.post("/public/organizations/org-2/tickets", json=PAYLOAD | {
        "email": confirmation_email, "locale": "en",
    }).status_code == 202
    for _ in range(2):
        poll_mail_dispatches(sessions)
        poll_portal_mail(sessions)
    with sessions() as db:
        assert db.scalars(select(MailDispatch)).one().sent_at is not None
        assert db.scalars(select(PortalMail)).one().sent_at is not None
    received = messages()
    assert len(received) == 2
    assert {entry["Subject"] for entry in received} == {"Invitation HelpDesk IA", "Confirm your support request"}
    assert {address["Address"] for entry in received for address in entry["To"]} == {
        invitation_email, confirmation_email,
    }
    for entry in received:
        with opener.open(f"http://127.0.0.1:18025/api/v1/message/{entry['ID']}/raw", timeout=5) as response:
            from email import policy
            from email.parser import BytesParser

            message = BytesParser(policy=policy.default).parse(response)
        html = message.get_body(preferencelist=("html",)).get_content()
        plain = message.get_body(preferencelist=("plain",)).get_content()
        assert 'src="cid:helpdesk-brand"' in html and "#2563EB" in html and "#FF1744" in html
        logo = next(part for part in message.walk() if part.get("Content-ID") == "<helpdesk-brand>")
        assert logo.get_content_type() == "image/png" and logo.get_payload(decode=True).startswith(b"\x89PNG")
        link = "/accept-invitation?token=" if entry["Subject"] == "Invitation HelpDesk IA" else "/support/confirm#token="
        assert link in html and link in plain
        assert ('lang="fr"' if "invitation" in link else 'lang="en"') in html
