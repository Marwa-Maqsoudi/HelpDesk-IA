from datetime import timedelta
import hmac
import logging
import os
from urllib.parse import urlsplit

from sqlalchemy import select

from app.models.organization import Organization
from app.models.public_portal import PortalMail, PublicDeposit, PublicTracking
from app.models.ticket import Ticket
from app.services.email_service import EmailService
from app.services.public_portal_service import digest, mail_token
from app.services.subscription_service import now_utc, utc


logger = logging.getLogger(__name__)


def message_for(kind: str, locale: str, token: str, reference: str | None):
    base = os.environ.get("PORTAL_FRONTEND_URL", "http://localhost:5173").rstrip("/")
    url = urlsplit(base)
    if (
        not url.hostname or url.username or url.password or url.path or url.query or url.fragment
        or (url.scheme != "https" and not (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}))
    ):
        raise ValueError("Invalid portal frontend origin")
    confirmation = kind == "confirm"
    path = "/support/confirm" if confirmation else "/support/track"
    link = f"{base}{path}#token={token}"
    if locale == "en":
        title = "Confirm your support request" if confirmation else "Track your support ticket"
        body = "Confirm your email within 30 minutes." if confirmation else f"Ticket {reference}. This link is valid for up to 30 days."
    else:
        title = "Confirmez votre demande d’assistance" if confirmation else "Suivez votre ticket d’assistance"
        body = "Confirmez votre adresse email sous 30 minutes." if confirmation else f"Ticket {reference}. Ce lien est valable jusqu’à 30 jours."
    return title, f"{body}\n\n{link}"


def deliver_portal_mail(db, mail_id: int) -> None:
    mail = db.get(PortalMail, mail_id, with_for_update=True, populate_existing=True)
    if mail is None or mail.nonce is None:
        return
    now = now_utc()
    if utc(mail.expires_at) <= now or mail.attempts >= 5:
        mail.nonce = None
        return
    if utc(mail.due_at) > now:
        return
    tracking = None
    if mail.kind == "confirm":
        deposit = db.get(PublicDeposit, mail.deposit_id)
        org = db.get(Organization, deposit.organization_id)
        if deposit.confirmed_at is not None or not org.is_active:
            mail.nonce = None
            return
        email, locale, reference = deposit.email, deposit.locale, None
    else:
        tracking = db.get(PublicTracking, mail.ticket_id, with_for_update=True, populate_existing=True)
        ticket = db.get(Ticket, mail.ticket_id)
        org = db.get(Organization, ticket.organization_id)
        if not org.is_active or (mail.kind == "created" and tracking.link_hash != mail.token_hash):
            mail.nonce = None
            return
        email, locale, reference = tracking.verified_email, tracking.locale, tracking.reference

    mail.attempts += 1
    try:
        token = mail_token(mail.kind, mail.nonce)
        if not hmac.compare_digest(digest(token), mail.token_hash):
            raise RuntimeError("Portal key changed")
        subject, body = message_for(mail.kind, locale, token, reference)
        EmailService.send_email(email, subject, body)
    except Exception as error:
        mail.last_error = type(error).__name__
        mail.due_at = now + timedelta(minutes=2 ** mail.attempts)
        if mail.attempts >= 5:
            mail.nonce = None
    else:
        if mail.kind == "recovery":
            tracking.link_hash = mail.token_hash
            tracking.link_expires_at = mail.expires_at
        mail.sent_at = now
        mail.last_error = None
        mail.nonce = None


def poll_portal_mail(sessions) -> None:
    now = now_utc()
    with sessions() as db:
        ids = list(db.scalars(select(PortalMail.id).where(
            PortalMail.nonce.is_not(None),
            (PortalMail.due_at <= now) | (PortalMail.expires_at <= now),
        ).order_by(PortalMail.due_at, PortalMail.id).limit(25)))
    for mail_id in ids:
        try:
            with sessions.begin() as db:
                deliver_portal_mail(db, mail_id)
        except Exception as error:
            logger.warning("Échec du traitement de la notification portail %s (%s).",
                           mail_id, type(error).__name__)
def poll_ticket_notices(sessions) -> None:
    """Deliver only requested client notices. Agent outbox is reserved for A5."""
    from app.models.ticket_workflow import TicketEvent, TicketNotice

    now = now_utc()
    with sessions() as db:
        ids = list(db.scalars(select(TicketNotice.event_id).where(
            TicketNotice.audience == "client", TicketNotice.sent_at.is_(None),
            TicketNotice.attempts < 5, TicketNotice.due_at <= now,
        ).order_by(TicketNotice.due_at, TicketNotice.event_id).limit(25)))
    for event_id in ids:
        with sessions.begin() as db:
            notice = db.get(TicketNotice, event_id, with_for_update=True, populate_existing=True)
            if notice is None or notice.sent_at is not None or notice.attempts >= 5 or utc(notice.due_at) > now_utc():
                continue
            event = db.get(TicketEvent, event_id)
            tracking = db.get(PublicTracking, event.ticket_id)
            org = db.get(Organization, event.organization_id)
            if tracking is None or not org.is_active:
                notice.attempts = 5
                continue
            notice.attempts += 1
            try:
                # Reuse origin validation. The notification never needs a new tracking secret.
                _, message = message_for("created", tracking.locale, "", tracking.reference)
                link = message.splitlines()[-1].removesuffix("/support/track#token=") + "/support/recover"
                if tracking.locale == "en":
                    subject = "Support response available" if event.kind == "published" else "Support ticket reopened"
                    body = f"Ticket {tracking.reference}. Use your existing tracking link or recover access at {link}."
                else:
                    subject = "Réponse disponible" if event.kind == "published" else "Ticket rouvert"
                    body = f"Ticket {tracking.reference}. Utilisez votre lien de suivi ou récupérez l’accès sur {link}."
                EmailService.send_email(tracking.verified_email, subject, body)
            except Exception as error:
                notice.due_at = now_utc() + timedelta(minutes=2 ** notice.attempts)
                logger.warning("Notification A3 %s en échec (%s).", event_id, type(error).__name__)
            else:
                notice.sent_at = now_utc()
