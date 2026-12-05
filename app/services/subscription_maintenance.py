from app.services.ticket_pipeline import poll_ticket_processing
from app.services.public_portal_mail import poll_portal_mail, poll_ticket_notices
"""Poll durable subscription work. Business events commit before delivery."""

from datetime import timedelta
import logging
import os
import signal
import subprocess
import sys
from threading import Event, Thread
from time import sleep

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.subscription import Subscription, SubscriptionNotification
from app.models.user import User
from app.services.email_service import EmailService
from app.services.email_templates import MailBody
from app.services.mail_dispatch_service import poll_mail_dispatches
from app.services.monitoring_probe import budget
from app.services.monitoring_state import heartbeat, interval as monitor_interval
from app.services.notification_service import notify_roles
from app.services.subscription_service import SubscriptionService, now_utc, utc


logger = logging.getLogger(__name__)


def deliver(db: Session, organization_id: int, notification_id: int) -> None:
    now = now_utc()
    notification = db.get(SubscriptionNotification, notification_id, populate_existing=True,
                          with_for_update={"skip_locked": True})
    if (
        notification is None or notification.organization_id != organization_id
        or notification.sent_at is not None or notification.canceled or notification.attempts >= 5
        or utc(notification.due_at) > now
    ):
        return
    organization = db.get(Organization, organization_id)
    if organization is None or not organization.is_active:
        notification.canceled = True
        return
    email = db.scalar(select(User.email).join(OrganizationMember).where(
        OrganizationMember.organization_id == organization_id, OrganizationMember.role == "owner",
        OrganizationMember.is_active.is_(True), OrganizationMember.quota_suspended.is_(False),
        User.is_active.is_(True),
    ))
    if notification.event == "reminder":
        subscription = db.get(Subscription, organization_id)
        if subscription is None or subscription.ends_at is None or utc(subscription.ends_at) <= now:
            notification.canceled = True
            return
        notify_roles(db, f"subscription:{notification.key}", "subscription_reminder", organization_id,
                     ("owner",), data={"event": "reminder"})
    notification.attempts += 1
    try:
        if email is None:
            raise LookupError("No active subscription owner")
        content = MailBody(f"{notification.body}\n\nPaiement simulé dans le cadre d’un projet académique.")
        EmailService.send_email(email, notification.subject, content)
    except Exception as error:
        notification.last_error = type(error).__name__
        notification.due_at = now + timedelta(minutes=min(360, 2 ** min(notification.attempts, 9)))
        logger.warning("Échec notification d’abonnement %s (%s).", notification_id, type(error).__name__)
    else:
        notification.sent_at = now
        notification.last_error = None


def expire_subscriptions(sessions) -> None:
    now = now_utc()
    with sessions() as db:
        expiring = list(db.scalars(select(Subscription.organization_id).where(
            Subscription.ends_at <= now,
        ).order_by(Subscription.ends_at, Subscription.organization_id).limit(100)))

    for organization_id in expiring:
        try:
            with sessions.begin() as db:
                SubscriptionService(db, organization_id).effective()
        except Exception:
            logger.exception("Échec expiration organisation %s.", organization_id)


def poll_subscription_mail(sessions) -> None:
    now = now_utc()
    with sessions() as db:
        pending = db.execute(select(
            SubscriptionNotification.organization_id, SubscriptionNotification.id
        ).where(
            SubscriptionNotification.sent_at.is_(None), SubscriptionNotification.canceled.is_(False),
            SubscriptionNotification.due_at <= now, SubscriptionNotification.attempts < 5,
        ).order_by(SubscriptionNotification.due_at, SubscriptionNotification.id).limit(25)).all()

    for organization_id, notification_id in pending:
        try:
            with sessions.begin() as db:
                deliver(db, organization_id, notification_id)
        except Exception as error:
            logger.warning("Échec traitement notification %s (%s).", notification_id, type(error).__name__)


MAIL_POLLERS = (poll_subscription_mail, poll_portal_mail, poll_ticket_notices, poll_mail_dispatches)


def monitor_loop(stop: Event):
    while not stop.is_set():
        try:
            # Wake promptly on shutdown and always reap the direct child.
            command = [sys.executable, "-m", "app.services.monitoring_probe"]
            timeout = budget()
            with subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
                try:
                    for _ in range(timeout * 4):
                        if child.poll() is not None or stop.wait(0.25):
                            break
                    if not stop.is_set():
                        status = child.poll()
                        if status is None:
                            raise subprocess.TimeoutExpired(command, timeout)
                        if status:
                            raise subprocess.CalledProcessError(status, command)
                finally:
                    if child.poll() is None:
                        child.kill()
        except (OSError, subprocess.SubprocessError) as error:
            logger.warning("Collecte du monitoring indisponible (%s).", type(error).__name__)
        stop.wait(monitor_interval())


def poll_safely(task, sessions):
    ok = False
    try:
        task(sessions)
        ok = True
    except Exception as error:
        logger.warning("Échec de la maintenance %s (%s).", task.__name__, type(error).__name__)
    try:
        heartbeat(sessions, task.__name__, ok=ok)
    except Exception:
        logger.warning("Signal de maintenance indisponible.")


def poll_mail_loop(task, sessions, interval):
    while True:
        poll_safely(task, sessions)
        sleep(interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    interval = max(10, int(os.environ.get("SUBSCRIPTION_POLL_SECONDS", "60")))
    stop = Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    Thread(target=monitor_loop, args=(stop,), name="monitoring").start()
    for task in MAIL_POLLERS:
        Thread(target=poll_mail_loop, args=(task, SessionLocal, interval), name=task.__name__, daemon=True).start()
    try:
        while not stop.is_set():
            for task in (expire_subscriptions, poll_ticket_processing):
                if stop.is_set():
                    break
                poll_safely(task, SessionLocal)
            stop.wait(interval)
    finally:
        stop.set()
