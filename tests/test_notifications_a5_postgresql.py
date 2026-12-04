"""Opt-in notification deduplication race on an isolated PostgreSQL database."""
from concurrent.futures import ThreadPoolExecutor
import os
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session

from app.models.notification import Notification
from app.models.user import User
from app.services.notification_service import notify_personal


def verify(db):
    if db.scalar(text("SELECT current_database()")) != "helpdesk_ia_test":
        pytest.fail("A5 requires current_database() = helpdesk_ia_test.", pytrace=False)


def test_concurrent_notification_deduplication_postgresql():
    dsn = os.environ.get("A5_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Configure A5_TEST_DATABASE_URL for the dedicated PostgreSQL database.")
    try:
        url = make_url(dsn)
    except ArgumentError:
        pytest.fail("A5_TEST_DATABASE_URL is not a valid SQLAlchemy URL.", pytrace=False)
    if url.get_backend_name() != "postgresql" or url.database != "helpdesk_ia_test":
        pytest.fail("A5 accepts only a PostgreSQL URL with database helpdesk_ia_test.", pytrace=False)

    suffix = uuid4().hex
    event_key = f"a5-test:{suffix}"
    barrier = Barrier(2)
    recipient_ids = []
    engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 5})

    def publish():
        with Session(engine) as db, db.begin():
            verify(db)
            db.execute(text("SET LOCAL lock_timeout = '5s'"))
            barrier.wait(timeout=15)
            for recipient in recipient_ids:
                notify_personal(db, recipient, event_key, "fixture")

    try:
        with Session(engine) as db, db.begin():
            verify(db)
            users = [User(email=f"a5-{index}-{suffix}@example.org", full_name="A5 test", password_hash="fixture")
                     for index in (1, 2)]
            db.add_all(users)
            db.flush()
            recipient_ids = sorted(user.id for user in users)

        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(publish) for _ in range(2)]
            for future in pending:
                future.result(timeout=30)

        with Session(engine) as db:
            verify(db)
            recipients = list(db.scalars(select(Notification.recipient_id)
                              .where(Notification.event_key == event_key).order_by(Notification.recipient_id)))
            assert recipients == recipient_ids
    finally:
        try:
            if recipient_ids:
                with Session(engine) as db, db.begin():
                    verify(db)
                    db.execute(delete(User).where(User.id.in_(recipient_ids)))
        finally:
            engine.dispose()
