"""Outbox for invitations and organization requests. The maintenance worker owns SMTP."""
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import os
import secrets
from urllib.parse import urlencode

from sqlalchemy import select

from app.core.security import JWT_SECRET_KEY
from app.models.notification import MailDispatch
from app.models.organization import Organization
from app.models.organization_invitation import OrganizationInvitation
from app.models.organization_request import OrganizationRequest
from app.services.email_service import EmailService
from app.services.email_templates import MailBody, language, secure_origin
from app.services.notification_service import insert_once


logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 5


def now():
    return datetime.now(timezone.utc)


def utc(value):
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def invitation_secret(nonce):
    signed = hmac.digest(JWT_SECRET_KEY.encode(), f"helpdesk-invitation-v1:{nonce}".encode(), "sha256")
    return base64.urlsafe_b64encode(signed).rstrip(b"=").decode("ascii")


def new_invitation_secret():
    nonce = secrets.token_urlsafe(32)
    return nonce, invitation_secret(nonce)


def queue_mail(db, kind, resource_id, email, *, nonce=None, locale="fr"):
    if not email:
        return
    key = f"{kind}:{resource_id}"
    if nonce is not None:
        key += ":" + hashlib.sha256(nonce.encode()).hexdigest()
    insert_once(db, MailDispatch, dict(event_key=key, resource_id=resource_id, kind=kind, email=email,
                                      locale=language(locale), due_at=now(), nonce=nonce), ["event_key"])


def request_message(kind, locale, reason=None):
    en = language(locale) == "en"
    messages = {
        "request_received": ("Organization request received", "Your request is awaiting a decision.") if en else (
            "Demande d’organisation reçue", "Votre demande est en attente de décision."),
        "request_approved": ("Organization request approved", "Your organization was created. You can sign in.") if en else (
            "Demande d’organisation approuvée", "Votre organisation a été créée. Vous pouvez vous connecter à HelpDesk IA."),
        "request_rejected": ("Organization request declined", "A decision has been made on your request.") if en else (
            "Demande d’organisation refusée", "Une décision a été prise au sujet de votre demande."),
    }
    subject, body = messages[kind]
    if kind == "request_rejected" and reason:
        body += f"\n\n{reason}"
    return subject, MailBody(body, locale)


def invitation_message(organization_name, token, locale):
    base = secure_origin(os.getenv("FRONTEND_URL", "http://localhost:5173"))
    link = f"{base}/accept-invitation?{urlencode({'token': token})}"
    if language(locale) == "en":
        subject = "HelpDesk IA invitation"
        intro = f"You have been invited to join {organization_name} on HelpDesk IA."
        followup = "Open the invitation within 7 days. If you were not expecting this email, you can ignore it."
    else:
        subject = "Invitation HelpDesk IA"
        intro = f"Vous avez été invité(e) à rejoindre {organization_name} sur HelpDesk IA."
        followup = "Ouvrez l’invitation dans les 7 jours. Si vous n’attendiez pas cet email, vous pouvez l’ignorer."
    return subject, MailBody(f"{intro}\n\n{link}\n\n{followup}", locale, link=link)


def dispatch_message(db, job):
    if job.kind == "invitation":
        # Serialize SMTP acceptance with token rotation, revocation and acceptance.
        invitation = db.get(OrganizationInvitation, job.resource_id, with_for_update=True, populate_existing=True)
        if (invitation is None or job.nonce is None or invitation.status != "pending"
            or utc(invitation.expires_at) <= now()):
            return None
        token = invitation_secret(job.nonce)
        if not hmac.compare_digest(hashlib.sha256(token.encode()).hexdigest(), invitation.token_hash):
            return None
        org = db.get(Organization, invitation.organization_id)
        if org is None or not org.is_active or job.email != invitation.email:
            return None
        return invitation_message(org.name, token, job.locale)
    request = db.get(OrganizationRequest, job.resource_id)
    expected = {"request_received": "pending", "request_approved": "approved", "request_rejected": "rejected"}
    if request is None or request.status != expected[job.kind]:
        return None
    return request_message(job.kind, job.locale, request.rejection_reason)


def deliver_dispatch(db, dispatch_id):
    job = db.get(MailDispatch, dispatch_id, with_for_update={"skip_locked": True}, populate_existing=True)
    timestamp = now()
    if (job is None or job.sent_at is not None or job.discarded_at is not None
        or job.attempts >= MAX_ATTEMPTS or utc(job.due_at) > timestamp):
        return
    job.attempts += 1
    try:
        message = dispatch_message(db, job)
        if message is None:
            job.discarded_at, job.nonce = timestamp, None
            return
        EmailService.send_email(job.email, *message)
    except Exception as error:
        job.last_error = type(error).__name__
        job.due_at = timestamp + timedelta(minutes=2 ** job.attempts)
        if job.attempts >= MAX_ATTEMPTS:
            job.discarded_at, job.nonce = timestamp, None
        logger.warning("Échec du courriel transactionnel %s (%s).", dispatch_id, type(error).__name__)
    else:
        job.sent_at, job.nonce, job.last_error = timestamp, None, None


def poll_mail_dispatches(sessions):
    with sessions() as db:
        ids = list(db.scalars(select(MailDispatch.id).where(
            MailDispatch.sent_at.is_(None), MailDispatch.discarded_at.is_(None), MailDispatch.due_at <= now(),
            MailDispatch.attempts < MAX_ATTEMPTS,
        ).order_by(MailDispatch.due_at, MailDispatch.id).limit(25)))
    for dispatch_id in ids:
        try:
            with sessions.begin() as db:
                deliver_dispatch(db, dispatch_id)
        except Exception as error:
            logger.warning("Courriel transactionnel %s indisponible (%s).", dispatch_id, type(error).__name__)
