import base64
from datetime import timedelta
import hashlib
import hmac
import os
import secrets
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.organization import Organization
from app.models.public_portal import PortalMail, PublicDeposit, PublicTracking, PublicTrackingSession
from app.models.ticket import Ticket
from app.schemas.public_portal import DepositRequest, PublicOrganization
from app.schemas.ticket import TicketCreate
from app.services.subscription_service import now_utc, utc, problem
from app.services.ticket_service import TicketService


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def mail_token(kind: str, nonce: str) -> str:
    secret = os.environ.get("PORTAL_TOKEN_KEY", "")
    if len(secret.encode()) < 32:
        raise problem("portal_unavailable", "Service momentanément indisponible.", 503)
    # The stored nonce does not grant access without the independent delivery key.
    signed = hmac.digest(secret.encode(), f"portal-v1:{kind}:{nonce}".encode(), "sha256")
    return base64.urlsafe_b64encode(signed).decode().rstrip("=")


def prepare_mail(kind: str, now, *, deposit_id=None, ticket_id=None) -> PortalMail:
    nonce = secrets.token_hex(32)
    return PortalMail(
        dedup_key=f"{kind}:{nonce}", kind=kind, deposit_id=deposit_id, ticket_id=ticket_id,
        nonce=nonce, token_hash=digest(mail_token(kind, nonce)), due_at=now,
        expires_at=now + (timedelta(minutes=30) if kind == "confirm" else timedelta(days=30)),
    )


def public_organization(org: Organization) -> PublicOrganization:
    return PublicOrganization(
        name=org.name, slug=org.slug, organization_type=org.organization_type,
        public_description=org.public_description,
        logo_url=f"/public/logos/{org.managed_logo_key}" if org.managed_logo_key else None,
    )


def active_organization(db: Session, slug: str) -> Organization:
    org = db.scalar(select(Organization).where(Organization.slug == slug, Organization.is_active.is_(True)))
    if org is None:
        raise problem("organization_not_found", "Organisation introuvable.", 404)
    return org


def submit(db: Session, slug: str, data: DepositRequest) -> None:
    org = active_organization(db, slug)
    org = db.get(Organization, org.id, with_for_update=True, populate_existing=True)
    if not org.is_active:
        raise problem("organization_not_found", "Organisation introuvable.", 404)
    now = now_utc()
    email = str(data.email).lower()
    # Suppress exact repeat submissions while an identical confirmation is valid.
    duplicate = db.scalar(select(PublicDeposit.id).where(
        PublicDeposit.organization_id == org.id, PublicDeposit.email == email,
        PublicDeposit.subject == data.subject, PublicDeposit.description == data.description,
        PublicDeposit.confirmed_at.is_(None), PublicDeposit.expires_at > now,
    ).limit(1))
    if duplicate is not None:
        return
    mail = prepare_mail("confirm", now)
    deposit = PublicDeposit(
        organization_id=org.id, email=email, name=data.name or None, subject=data.subject,
        description=data.description, locale=data.locale, confirmation_hash=mail.token_hash,
        expires_at=mail.expires_at,
    )
    db.add(deposit)
    db.flush()
    mail.deposit_id = deposit.id
    db.add(mail)
    db.commit()


def confirm(db: Session, token: str) -> tuple[PublicTracking, Ticket]:
    token_hash = digest(token)
    candidate = db.scalar(select(PublicDeposit).where(PublicDeposit.confirmation_hash == token_hash))
    if candidate is None:
        raise problem("confirmation_invalid", "Lien invalide ou expiré.", 410)
    org = db.get(Organization, candidate.organization_id, with_for_update=True, populate_existing=True)
    deposit = db.get(PublicDeposit, candidate.id, with_for_update=True, populate_existing=True)
    now = now_utc()
    if not org.is_active or deposit.confirmed_at is not None or utc(deposit.expires_at) <= now:
        raise problem("confirmation_invalid", "Lien invalide ou expiré.", 410)
    try:
        ticket = TicketService(db).admit_ticket(org.id, TicketCreate(
            requester_name=deposit.name or ("Client externe" if deposit.locale == "fr" else "External customer"),
            requester_email=deposit.email, subject=deposit.subject, description=deposit.description, channel="form",
        ), verified_portal=True)
    except HTTPException as error:
        if error.status_code == 409:
            raise problem("admission_unavailable", "Dépôt momentanément indisponible.", 409) from None
        raise
    mail = prepare_mail("created", now, ticket_id=ticket.id)
    tracking = PublicTracking(
        ticket_id=ticket.id, reference=uuid4().hex, verified_email=deposit.email,
        locale=deposit.locale, link_hash=mail.token_hash, link_expires_at=mail.expires_at,
    )
    db.add(tracking)
    db.flush()
    db.add(mail)
    deposit.confirmed_at = now
    deposit.ticket_id = ticket.id
    db.commit()
    return tracking, ticket


def lookup():
    return (select(PublicTracking, Ticket, Organization).join(Ticket, Ticket.id == PublicTracking.ticket_id)
            .join(Organization, Organization.id == Ticket.organization_id)
            .where(Organization.is_active.is_(True)))


def exchange(db: Session, token: str) -> tuple[str, int]:
    row = db.execute(lookup().where(PublicTracking.link_hash == digest(token))).first()
    if row is not None:
        org = db.get(Organization, row[2].id, with_for_update=True, populate_existing=True)
        row = db.execute(lookup().where(PublicTracking.link_hash == digest(token))
                         .execution_options(populate_existing=True)).first() if org.is_active else None
    now = now_utc()
    if row is None or utc(row[0].link_expires_at) <= now:
        raise problem("tracking_invalid", "Accès invalide ou expiré.", 401)
    tracking = row[0]
    raw = secrets.token_urlsafe(32)
    expiry = min(now + timedelta(minutes=15), utc(tracking.link_expires_at))
    db.add(PublicTrackingSession(
        session_hash=digest(raw), ticket_id=tracking.ticket_id, link_hash=tracking.link_hash, expires_at=expiry,
    ))
    db.commit()
    return raw, int((expiry - now).total_seconds())


def current(db: Session, token: str):
    row = db.execute(lookup().join(
        PublicTrackingSession, PublicTrackingSession.ticket_id == PublicTracking.ticket_id,
    ).where(
        PublicTrackingSession.session_hash == digest(token),
        PublicTrackingSession.link_hash == PublicTracking.link_hash,
        PublicTrackingSession.expires_at > now_utc(), PublicTracking.link_expires_at > now_utc(),
    )).first()
    if row is None:
        raise problem("tracking_invalid", "Accès invalide ou expiré.", 401)
    return row


def recover(db: Session, email: str, reference: str) -> None:
    mail_token("recovery", "configuration-check")
    scope = lookup().where(PublicTracking.reference == reference.lower(), PublicTracking.verified_email == email.lower())
    row = db.execute(scope).first()
    if row is None:
        return
    org = db.get(Organization, row[2].id, with_for_update=True, populate_existing=True)
    if not org.is_active:
        return
    row = db.execute(scope.with_for_update(of=PublicTracking).execution_options(populate_existing=True)).first()
    if row is None:
        return
    tracking = row[0]
    now = now_utc()
    if tracking.last_recovery_at and utc(tracking.last_recovery_at) > now - timedelta(minutes=5):
        return
    pending = db.scalar(select(PortalMail.id).where(
        PortalMail.ticket_id == tracking.ticket_id, PortalMail.kind == "recovery",
        PortalMail.nonce.is_not(None), PortalMail.expires_at > now,
    ).limit(1))
    if pending is not None:
        return
    db.add(prepare_mail("recovery", now, ticket_id=tracking.ticket_id))
    tracking.last_recovery_at = now
    db.commit()
