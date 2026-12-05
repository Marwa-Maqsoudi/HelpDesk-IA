"""Opt-in A6 PostgreSQL integration. All mutations stay inside an isolated test DB."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.models import Organization, OrganizationMember, User
from app.models.administration import AuditEvent
from app.services.audit_service import record_audit
from app.services.monitoring_probe import claim
from app.services.organization_activation import activate_organization
from app.services.organization_service import OrganizationService
from app.services.subscription_service import SubscriptionService, now_utc
from app.services.user_service import UserService


def verify(db):
    if db.scalar(text("SELECT current_database()")) != "helpdesk_ia_test":
        pytest.fail("A6 requires current_database() = helpdesk_ia_test.", pytrace=False)


@pytest.fixture
def isolated_engine():
    dsn = os.getenv("A6_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Configure A6_TEST_DATABASE_URL for isolated PostgreSQL.")
    url = make_url(dsn)
    if url.get_backend_name() != "postgresql" or url.database != "helpdesk_ia_test":
        pytest.fail("A6 accepts only PostgreSQL database helpdesk_ia_test.", pytrace=False)
    engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 5})
    try:
        yield engine
    finally:
        engine.dispose()


def test_audit_trigger_rejects_update_delete_and_truncate(isolated_engine):
    with Session(isolated_engine) as db:
        verify(db)
        audit = record_audit(db, "organization_updated", 1)
        db.flush()
        for sql in ("UPDATE audit_events SET result = 'changed' WHERE id = :id",
                    "DELETE FROM audit_events WHERE id = :id", "TRUNCATE audit_events"):
            with pytest.raises(DBAPIError) as error:
                with db.begin_nested():
                    db.execute(text(sql), {"id": audit.id})
            assert error.value.orig.sqlstate == "55000"
        db.rollback()


def test_collectors_serialize_and_release_advisory_lock(isolated_engine):
    later = now_utc() + timedelta(days=2)
    with Session(isolated_engine) as first, Session(isolated_engine) as second:
        verify(first)
        verify(second)
        assert claim(first, later)
        assert not claim(second, later)
        first.rollback()
        assert claim(second, later)
        second.rollback()


def test_activation_and_deactivation_serialize_on_organization(isolated_engine):
    suffix = uuid4().hex
    tenant_id, user_id = None, None
    try:
        with Session(isolated_engine) as setup, setup.begin():
            verify(setup)
            organization = Organization(name="A6 lock fixture", slug=f"a6-{suffix}", email=f"a6-org-{suffix}@example.org",
                                        organization_type="Test", description="Temporary fixture", is_active=False)
            user = User(full_name="A6 fixture", email=f"a6-user-{suffix}@example.org",
                        password_hash="fixture", is_platform_admin=True)
            setup.add_all([organization, user])
            setup.flush()
            tenant_id, user_id = organization.id, user.id
            setup.add(OrganizationMember(organization_id=tenant_id, user_id=user_id, role="owner"))

        def deactivate(owner_account):
            with Session(isolated_engine) as contender:
                verify(contender)
                contender.execute(text("SET LOCAL lock_timeout = '500ms'"))
                with pytest.raises(DBAPIError) as error:
                    if owner_account:
                        UserService(contender).deactivate_user(user_id, contender.get(User, user_id))
                    else:
                        OrganizationService(contender).deactivate_organization(tenant_id, actor_id=user_id)
                assert error.value.orig.sqlstate == "55P03"

        with isolated_engine.connect() as connection, ThreadPoolExecutor(max_workers=1) as pool:
            transaction = connection.begin()
            try:
                with Session(bind=connection, join_transaction_mode="create_savepoint") as db:
                    verify(db)
                    SubscriptionService(db, tenant_id).lock()
                    for owner_account in (False, True):
                        pool.submit(deactivate, owner_account).result(timeout=8)
                    assert activate_organization(db, tenant_id, user_id, "administrative_review")["is_active"]
            finally:
                if transaction.is_active:
                    transaction.rollback()
        with Session(isolated_engine) as db:
            verify(db)
            assert not db.get(Organization, tenant_id).is_active
            assert not db.scalar(select(AuditEvent.id).where(AuditEvent.organization_id == tenant_id))
    finally:
        if tenant_id is not None:
            with Session(isolated_engine) as cleanup, cleanup.begin():
                verify(cleanup)
                cleanup.execute(delete(OrganizationMember).where(OrganizationMember.organization_id == tenant_id))
                cleanup.execute(delete(Organization).where(Organization.id == tenant_id))
                cleanup.execute(delete(User).where(User.id == user_id))
