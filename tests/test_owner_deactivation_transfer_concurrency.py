from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.dialects import postgresql

from app.controllers.user_controller import get_current_user
from app.core.security import create_access_token
from app.database import SessionLocal
from app.models.administration import AuditEvent
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.user import User
from app.repositories.organization_member_repository import (
    OrganizationMemberRepository,
)
from app.repositories.user_repository import UserRepository
from app.services.organization_member_service import OrganizationMemberService
from app.services.subscription_service import SubscriptionService
from app.services.user_service import UserService


TEST_DATABASE = "helpdesk_ia_test"


def _assert_isolated_postgres_database(db):
    assert db.get_bind().dialect.name == "postgresql", (
        "Ces tests de concurrence exigent PostgreSQL."
    )
    database_name = db.scalar(text("SELECT current_database()"))
    assert database_name == TEST_DATABASE, (
        "Refus d'écrire hors de la base PostgreSQL isolée helpdesk_ia_test."
    )


def _wait_until_blocked(db, pid, timeout=10):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        blocked = db.scalar(
            text(
                "SELECT cardinality(pg_blocking_pids(:pid)) > 0"
            ),
            {"pid": pid},
        )
        if blocked:
            return
        sleep(0.02)
    pytest.fail(f"Le backend PostgreSQL {pid} n'a pas attendu un verrou.")


def _selects_locked_entity(statement, model):
    descriptions = getattr(statement, "column_descriptions", ())
    return (
        bool(descriptions)
        and descriptions[0].get("entity") is model
        and "FOR UPDATE" in str(
            statement.compile(dialect=postgresql.dialect())
        )
    )


@pytest.fixture
def ownership_race_data():
    suffix = uuid.uuid4().hex[:12]
    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        organization = Organization(
            name=f"Owner race {suffix}",
            email=f"org-{suffix}@example.com",
            slug=f"owner-race-{suffix}",
            organization_type="Enterprise",
            description="Owner transfer/deactivation concurrency test",
        )
        old_owner = User(
            full_name="Old Owner",
            email=f"old-owner-{suffix}@example.com",
            password_hash="test-hash",
        )
        new_owner = User(
            full_name="New Owner",
            email=f"new-owner-{suffix}@example.com",
            password_hash="test-hash",
        )
        db.add_all([organization, old_owner, new_owner])
        db.flush()
        OrganizationMemberRepository.create(
            db, old_owner.id, organization.id, "owner"
        )
        OrganizationMemberRepository.create(
            db, new_owner.id, organization.id, "admin"
        )
        db.commit()
        data = {
            "organization_id": organization.id,
            "old_owner_id": old_owner.id,
            "new_owner_id": new_owner.id,
        }

    yield data

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        db.query(OrganizationMember).filter_by(
            organization_id=data["organization_id"]
        ).delete(synchronize_session=False)
        db.query(Organization).filter_by(
            id=data["organization_id"]
        ).delete(synchronize_session=False)
        db.query(User).filter(
            User.id.in_([data["old_owner_id"], data["new_owner_id"]])
        ).delete(synchronize_session=False)
        db.commit()


def _deactivate_old_owner(data):
    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        actor = db.get(User, data["old_owner_id"])
        return UserService(db).deactivate_user(data["old_owner_id"], actor)


def _transfer(data):
    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        return OrganizationMemberService.transfer_ownership(
            db,
            data["old_owner_id"],
            data["organization_id"],
            data["new_owner_id"],
        )


def test_deactivation_after_completed_transfer_does_not_deactivate_organization(
    ownership_race_data,
):
    data = ownership_race_data
    transferred_old_membership, _ = _transfer(data)
    assert transferred_old_membership.role == "admin"
    assert transferred_old_membership.is_active is True

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        old_user = db.get(User, data["old_owner_id"])
        old_auth_version = old_user.auth_version
        old_token = create_access_token(old_user.id, old_auth_version)
        assert get_current_user(token=old_token, db=db).id == old_user.id

    _deactivate_old_owner(data)

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        organization = db.get(Organization, data["organization_id"])
        old_user = db.get(User, data["old_owner_id"])
        new_user = db.get(User, data["new_owner_id"])
        old_membership = OrganizationMemberRepository.get_by_user_and_organization(
            db, data["old_owner_id"], data["organization_id"]
        )
        new_membership = OrganizationMemberRepository.get_by_user_and_organization(
            db, data["new_owner_id"], data["organization_id"]
        )
        assert organization.is_active is True
        assert old_user.is_active is False
        assert old_user.invitation_reactivation_allowed is True
        assert old_user.auth_version == old_auth_version + 1
        assert old_membership.id == transferred_old_membership.id
        assert old_membership.role == "admin"
        assert old_membership.is_active is False
        assert new_membership.role == "owner"
        assert new_membership.is_active is True
        assert new_membership.quota_suspended is False

        with pytest.raises(HTTPException) as error:
            get_current_user(token=old_token, db=db)
        assert error.value.status_code == 401

        new_token = create_access_token(new_user.id, new_user.auth_version)
        actor = get_current_user(token=new_token, db=db)
        assert SubscriptionService(db, organization.id).access(
            actor.id, owner=True, read_only=True
        ).id == new_membership.id

        transfer_audit = db.scalars(select(AuditEvent).where(
            AuditEvent.organization_id == organization.id,
            AuditEvent.action == "ownership_transferred",
        )).one()
        assert transfer_audit.actor_id == old_user.id
        assert transfer_audit.resource_id == new_membership.id


def test_deactivation_holding_organization_lock_makes_transfer_fail(
    ownership_race_data, monkeypatch
):
    data = ownership_race_data
    deactivation_has_locks = Event()
    release_deactivation = Event()
    transfer_attempting = Event()
    transfer_pid = {}
    original_deactivate = UserRepository.deactivate

    def pause_before_user_deactivation(repository, user):
        deactivation_has_locks.set()
        if not release_deactivation.wait(timeout=10):
            raise TimeoutError("Timed out waiting to release deactivation locks")
        return original_deactivate(repository, user)

    monkeypatch.setattr(UserRepository, "deactivate", pause_before_user_deactivation)

    def transfer_worker():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            transfer_pid["pid"] = db.scalar(text("SELECT pg_backend_pid()"))
            transfer_attempting.set()
            return OrganizationMemberService.transfer_ownership(
                db,
                data["old_owner_id"],
                data["organization_id"],
                data["new_owner_id"],
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        deactivation = executor.submit(_deactivate_old_owner, data)
        transfer = None
        try:
            assert deactivation_has_locks.wait(timeout=10)
            transfer = executor.submit(transfer_worker)
            assert transfer_attempting.wait(timeout=10)
            with SessionLocal() as monitor:
                _assert_isolated_postgres_database(monitor)
                _wait_until_blocked(monitor, transfer_pid["pid"])
            release_deactivation.set()

            deactivation.result(timeout=10)
            with pytest.raises(ValueError, match="inactive"):
                transfer.result(timeout=10)
        finally:
            release_deactivation.set()
            if transfer is not None:
                transfer.cancel()

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        organization = db.get(Organization, data["organization_id"])
        memberships = db.scalars(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == data["organization_id"]
            )
        ).all()
        assert organization.is_active is False
        assert all(not membership.is_active for membership in memberships)


def test_transfer_first_is_revalidated_before_deactivation_cascade(
    ownership_race_data,
):
    data = ownership_race_data
    transfer_holds_locks = Event()
    release_transfer = Event()
    deactivation_at_organization_lock = Event()
    release_deactivation_lock = Event()
    transfer_completed = Event()

    def transfer_worker():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            original_execute = db.execute

            def pause_after_account_locks(statement, *args, **kwargs):
                if _selects_locked_entity(statement, OrganizationMember):
                    transfer_holds_locks.set()
                    if not release_transfer.wait(timeout=10):
                        raise TimeoutError("Timed out waiting to release transfer locks")
                return original_execute(statement, *args, **kwargs)

            db.execute = pause_after_account_locks
            result = OrganizationMemberService.transfer_ownership(
                db,
                data["old_owner_id"],
                data["organization_id"],
                data["new_owner_id"],
            )
            transfer_completed.set()
            return result

    def deactivation_worker():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            original_execute = db.execute

            def pause_before_organization_lock(statement, *args, **kwargs):
                if _selects_locked_entity(statement, Organization):
                    deactivation_at_organization_lock.set()
                    if not release_deactivation_lock.wait(timeout=10):
                        raise TimeoutError("Timed out waiting to release organization lock")
                return original_execute(statement, *args, **kwargs)

            db.execute = pause_before_organization_lock
            actor = db.get(User, data["old_owner_id"])
            return UserService(db).deactivate_user(data["old_owner_id"], actor)

    with ThreadPoolExecutor(max_workers=2) as executor:
        transfer = executor.submit(transfer_worker)
        deactivation = None
        try:
            assert transfer_holds_locks.wait(timeout=10)
            deactivation = executor.submit(deactivation_worker)
            assert deactivation_at_organization_lock.wait(timeout=10)
            release_transfer.set()

            transfer.result(timeout=10)
            assert transfer_completed.is_set()
            release_deactivation_lock.set()
            deactivation.result(timeout=10)
        finally:
            release_transfer.set()
            release_deactivation_lock.set()
            transfer.cancel()
            if deactivation is not None:
                deactivation.cancel()

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        organization = db.get(Organization, data["organization_id"])
        old_user = db.get(User, data["old_owner_id"])
        old_membership = OrganizationMemberRepository.get_by_user_and_organization(
            db, data["old_owner_id"], data["organization_id"]
        )
        new_membership = OrganizationMemberRepository.get_by_user_and_organization(
            db, data["new_owner_id"], data["organization_id"]
        )
        assert old_user.is_active is False
        assert organization.is_active is True
        assert old_membership.role == "admin"
        assert old_membership.is_active is False
        assert new_membership.role == "owner"
        assert new_membership.is_active is True


def test_inactive_user_cannot_receive_ownership(ownership_race_data):
    data = ownership_race_data
    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        new_owner = db.get(User, data["new_owner_id"])
        new_owner.is_active = False
        db.commit()

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        with pytest.raises(ValueError, match="nouvel Owner doit être actif"):
            OrganizationMemberService.transfer_ownership(
                db,
                data["old_owner_id"],
                data["organization_id"],
                data["new_owner_id"],
            )

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        organization = db.get(Organization, data["organization_id"])
        old_membership = OrganizationMemberRepository.get_by_user_and_organization(
            db, data["old_owner_id"], data["organization_id"]
        )
        new_membership = OrganizationMemberRepository.get_by_user_and_organization(
            db, data["new_owner_id"], data["organization_id"]
        )
        assert organization.is_active is True
        assert old_membership.role == "owner"
        assert old_membership.is_active is True
        assert new_membership.role == "admin"
        assert new_membership.is_active is True
