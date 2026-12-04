from app.services.ticket_pipeline import poll_ticket_processing
from app.services.public_portal_mail import poll_portal_mail, poll_ticket_notices
"""Poll durable subscription work. Business events commit before delivery."""

from datetime import timedelta
import logging
import os
from time import sleep

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.organization_member import OrganizationMember
from app.models.subscription import Subscription, SubscriptionNotification
from app.models.user import User
from app.services.email_service import EmailService
from app.services.subscription_service import SubscriptionService, now_utc, utc


logger = logging.getLogger(__name__)


def deliver(db: Session, organization_id: int, notification_id: int) -> None:
    service = SubscriptionService(db, organization_id)
    organization = service.lock()
    _, _, now = service.effective()
    notification = db.get(SubscriptionNotification, notification_id, populate_existing=True, with_for_update=True)
    if (
        notification is None or notification.organization_id != organization_id
        or notification.sent_at is not None or notification.canceled
        or utc(notification.due_at) > now
    ):
        return
    if not organization.is_active:
        notification.canceled = True
        return
    email = db.scalar(select(User.email).join(OrganizationMember).where(
        OrganizationMember.organization_id == organization_id, OrganizationMember.role == "owner",
        OrganizationMember.is_active.is_(True), User.is_active.is_(True),
    ))
    notification.attempts += 1
    try:
        if email is None:
            raise LookupError("No active subscription owner")
        EmailService.send_email(email, notification.subject, notification.body)
    except Exception as error:
        notification.last_error = type(error).__name__
        notification.due_at = now + timedelta(minutes=min(360, 2 ** min(notification.attempts, 9)))
        logger.warning("Échec notification d’abonnement %s (%s).", notification_id, type(error).__name__)
    else:
        notification.sent_at = now
        notification.last_error = None


def run_once() -> None:
    now = now_utc()
    with SessionLocal() as db:
        expiring = list(db.scalars(select(Subscription.organization_id).where(
            Subscription.ends_at <= now,
        ).order_by(Subscription.ends_at, Subscription.organization_id).limit(100)))

    for organization_id in expiring:
        try:
            with SessionLocal.begin() as db:
                SubscriptionService(db, organization_id).effective()
        except Exception:
            logger.exception("Échec expiration organisation %s.", organization_id)

    with SessionLocal() as db:
        pending = db.execute(select(
            SubscriptionNotification.organization_id, SubscriptionNotification.id
        ).where(
            SubscriptionNotification.sent_at.is_(None), SubscriptionNotification.canceled.is_(False),
            SubscriptionNotification.due_at <= now,
        ).order_by(SubscriptionNotification.due_at, SubscriptionNotification.id).limit(100)).all()

    for organization_id, notification_id in pending:
        try:
            with SessionLocal.begin() as db:
                deliver(db, organization_id, notification_id)
        except Exception:
            logger.exception("Échec traitement notification %s.", notification_id)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    interval = max(10, int(os.environ.get("SUBSCRIPTION_POLL_SECONDS", "60")))
    while True:
        for task in (run_once, poll_portal_mail, poll_ticket_processing, poll_ticket_notices):
            try:
                if task is run_once:
                    task()
                else:
                    task(SessionLocal)
            except Exception:
                logger.exception("Échec de la maintenance (%s).", task.__name__)
        sleep(interval)
