from concurrent.futures import ThreadPoolExecutor
from queue import SimpleQueue
from threading import Event
from time import monotonic, sleep
import uuid

import pytest
from sqlalchemy import select, text
from sqlalchemy.dialects import postgresql

from app.database import SessionLocal
from app.models.organization import Organization
from app.models.organization_invitation import OrganizationInvitation
from app.models.organization_member import OrganizationMember
from app.models.organization_request import OrganizationRequest
from app.models.user import User
from app.repositories.organization_invitation_repository import (
    OrganizationInvitationRepository,
)
from app.repositories.organization_member_repository import (
    OrganizationMemberRepository,
)
from app.repositories.user_repository import UserRepository
from app.services.organization_invitation_service import (
    OrganizationInvitationService,
)
from app.services.organization_request_service import OrganizationRequestService
from app.services.user_service import UserService


TEST_DATABASE = "helpdesk_ia_test"


def _assert_isolated_postgres_database(db):
    assert db.get_bind().dialect.name == "postgresql", (
        "Ces tests de concurrence exigent PostgreSQL."
    )
    assert db.scalar(text("SELECT current_database()")) == TEST_DATABASE, (
        "Refus d'écrire hors de la base PostgreSQL isolée helpdesk_ia_test."
    )


def _is_locked_select(statement, model):
    descriptions = getattr(statement, "column_descriptions", ())
    return (
        bool(descriptions)
        and descriptions[0].get("entity") is model
        and "FOR UPDATE" in str(statement.compile(dialect=postgresql.dialect()))
    )


def _wait_until_blocked(db, pid, timeout=10):
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if db.scalar(
            text("SELECT cardinality(pg_blocking_pids(:pid)) > 0"),
            {"pid": pid},
        ):
            return
        sleep(0.02)
    pytest.fail(f"Le backend PostgreSQL {pid} n'a pas attendu un verrou.")


@pytest.fixture
def invitation_deactivation_data():
    suffix = uuid.uuid4().hex[:12]
    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        organization = Organization(
            name=f"Invitation race {suffix}",
            email=f"invitation-race-{suffix}@example.com",
            slug=f"invitation-race-{suffix}",
            organization_type="Enterprise",
            description="Invitation/deactivation concurrency test",
        )
        owner = User(
            full_name="Invitation Owner",
            email=f"invitation-owner-{suffix}@example.com",
            password_hash="test-hash",
        )
        platform_admin = User(
            full_name="Platform Admin",
            email=f"platform-admin-{suffix}@example.com",
            password_hash="test-hash",
            is_platform_admin=True,
        )
        db.add_all([organization, owner, platform_admin])
        db.flush()
        OrganizationMemberRepository.create(
            db, owner.id, organization.id, "owner"
        )
        db.commit()
        data = {
            "organization_id": organization.id,
            "owner_id": owner.id,
            "platform_admin_id": platform_admin.id,
        }

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        invitation, token = OrganizationInvitationService.create_invitation(
            db,
            data["owner_id"],
            data["organization_id"],
            f"invitee-{suffix}@example.com",
            "member",
        )
        data["invitation_id"] = invitation.id
        data["token"] = token

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        invitee = User(
            full_name="Invitation Recipient",
            email=f"invitee-{suffix}@example.com",
            password_hash="test-hash",
        )
        db.add(invitee)
        db.commit()
        data["invitee_id"] = invitee.id

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        request_service = OrganizationRequestService(db)
        request = request_service.create_request(
            {
                "name": f"Request Race {suffix}",
                "email": f"request-contact-{suffix}@example.com",
                "organization_type": "Enterprise",
                "description": "Concurrency test request description",
            },
            data["invitee_id"],
        )
        data["request_id"] = request.id
        data["request_slug"] = f"request-race-{suffix}"

    yield data

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        request = db.get(OrganizationRequest, data["request_id"])
        request_organization_id = request.organization_id if request else None
        organization_ids = {data["organization_id"]}
        if request_organization_id is not None:
            organization_ids.add(request_organization_id)

        db.query(OrganizationInvitation).filter_by(
            organization_id=data["organization_id"]
        ).delete(synchronize_session=False)
        db.query(OrganizationMember).filter(
            OrganizationMember.organization_id.in_(organization_ids)
        ).delete(synchronize_session=False)
        db.query(OrganizationRequest).filter_by(
            id=data["request_id"]
        ).delete(synchronize_session=False)
        db.query(Organization).filter(
            Organization.id.in_(organization_ids)
        ).delete(synchronize_session=False)
        db.query(User).filter(
            User.id.in_(
                [
                    data["owner_id"],
                    data["invitee_id"],
                    data["platform_admin_id"],
                ]
            )
        ).delete(synchronize_session=False)
        db.commit()


def _deactivate_invitee(data, observe_organization_locks=None):
    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        if observe_organization_locks is not None:
            original_execute = db.execute

            def observe_execute(statement, *args, **kwargs):
                if _is_locked_select(statement, Organization):
                    observe_organization_locks.append(statement)
                return original_execute(statement, *args, **kwargs)

            db.execute = observe_execute

        actor = db.get(User, data["invitee_id"])
        return UserService(db).deactivate_user(data["invitee_id"], actor)


def test_acceptance_commits_first_then_deactivation_retries_discovery(
    invitation_deactivation_data, monkeypatch
):
    data = invitation_deactivation_data
    acceptance_has_created_membership = Event()
    release_acceptance = Event()
    deactivation_pid = {}
    deactivation_ready = Event()
    organization_locks = []
    original_update = OrganizationInvitationRepository.update

    def pause_after_membership_flush(db, invitation, **values):
        if values.get("status") == "accepted":
            acceptance_has_created_membership.set()
            if not release_acceptance.wait(timeout=10):
                raise TimeoutError("Timed out waiting to release invitation acceptance")
        return original_update(db, invitation, **values)

    monkeypatch.setattr(
        OrganizationInvitationRepository,
        "update",
        staticmethod(pause_after_membership_flush),
    )

    def accept_worker():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            return OrganizationInvitationService.accept_invitation(
                db, data["invitee_id"], data["token"]
            )

    def deactivate_worker():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            deactivation_pid["pid"] = db.scalar(text("SELECT pg_backend_pid()"))
            deactivation_ready.set()
            original_execute = db.execute

            def observe_execute(statement, *args, **kwargs):
                if _is_locked_select(statement, Organization):
                    organization_locks.append(statement)
                return original_execute(statement, *args, **kwargs)

            db.execute = observe_execute
            actor = db.get(User, data["invitee_id"])
            return UserService(db).deactivate_user(data["invitee_id"], actor)

    with ThreadPoolExecutor(max_workers=2) as executor:
        acceptance = executor.submit(accept_worker)
        deactivation = None
        try:
            assert acceptance_has_created_membership.wait(timeout=10)
            deactivation = executor.submit(deactivate_worker)
            assert deactivation_ready.wait(timeout=10)
            with SessionLocal() as monitor:
                _assert_isolated_postgres_database(monitor)
                _wait_until_blocked(monitor, deactivation_pid["pid"])

            release_acceptance.set()
            accepted_membership = acceptance.result(timeout=15)
            deactivation.result(timeout=15)
        finally:
            release_acceptance.set()
            acceptance.cancel()
            if deactivation is not None:
                deactivation.cancel()

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        invitee = db.get(User, data["invitee_id"])
        invitation = db.get(OrganizationInvitation, data["invitation_id"])
        membership = OrganizationMemberRepository.get_by_user_and_organization(
            db, data["invitee_id"], data["organization_id"]
        )
        assert accepted_membership.id == membership.id
        assert invitation.status == "accepted"
        assert invitee.is_active is False
        # Voluntary deactivation disables the membership created before it.
        assert membership.is_active is False
        # The first scan missed the uncommitted membership; retry locked its org.
        assert len(organization_locks) == 1


def test_deactivation_commits_first_then_acceptance_rejects_inactive_user(
    invitation_deactivation_data, monkeypatch
):
    data = invitation_deactivation_data
    deactivation_holds_user = Event()
    release_deactivation = Event()
    acceptance_pid = {}
    acceptance_ready = Event()
    original_deactivate = UserRepository.deactivate

    def pause_before_deactivate(repository, user):
        deactivation_holds_user.set()
        if not release_deactivation.wait(timeout=10):
            raise TimeoutError("Timed out waiting to release user deactivation")
        return original_deactivate(repository, user)

    monkeypatch.setattr(UserRepository, "deactivate", pause_before_deactivate)

    def accept_worker():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            acceptance_pid["pid"] = db.scalar(text("SELECT pg_backend_pid()"))
            acceptance_ready.set()
            return OrganizationInvitationService.accept_invitation(
                db, data["invitee_id"], data["token"]
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        deactivation = executor.submit(_deactivate_invitee, data)
        acceptance = None
        try:
            assert deactivation_holds_user.wait(timeout=10)
            acceptance = executor.submit(accept_worker)
            assert acceptance_ready.wait(timeout=10)
            with SessionLocal() as monitor:
                _assert_isolated_postgres_database(monitor)
                _wait_until_blocked(monitor, acceptance_pid["pid"])

            release_deactivation.set()
            deactivation.result(timeout=15)
            with pytest.raises(ValueError, match="inactif"):
                acceptance.result(timeout=15)
        finally:
            release_deactivation.set()
            if acceptance is not None:
                acceptance.cancel()

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        invitee = db.get(User, data["invitee_id"])
        invitation = db.get(OrganizationInvitation, data["invitation_id"])
        membership = OrganizationMemberRepository.get_by_user_and_organization(
            db, data["invitee_id"], data["organization_id"]
        )
        assert invitee.is_active is False
        assert invitation.status == "pending"
        assert membership is None


def test_approval_commits_first_then_deactivation_retries_and_cascades(
    invitation_deactivation_data
):
    data = invitation_deactivation_data
    approval_progress = SimpleQueue()
    release_approval = Event()
    deactivation_pid = {}
    deactivation_ready = Event()
    organization_locks = []

    def approve_worker():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            original_scalar = db.scalar

            def pause_after_owner_user_lock(statement, *args, **kwargs):
                result = original_scalar(statement, *args, **kwargs)
                if _is_locked_select(statement, User):
                    assert result is not None and result.id == data["invitee_id"]
                    approval_progress.put(True)
                    if not release_approval.wait(timeout=10):
                        raise TimeoutError("Timed out waiting to release approval locks")
                return result

            db.scalar = pause_after_owner_user_lock
            return OrganizationRequestService(db).approve_request(
                data["request_id"], data["platform_admin_id"]
            )

    def deactivate_worker():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            deactivation_pid["pid"] = db.scalar(text("SELECT pg_backend_pid()"))
            deactivation_ready.set()
            original_execute = db.execute

            def observe_execute(statement, *args, **kwargs):
                if _is_locked_select(statement, Organization):
                    organization_locks.append(statement)
                return original_execute(statement, *args, **kwargs)

            db.execute = observe_execute
            actor = db.get(User, data["invitee_id"])
            return UserService(db).deactivate_user(data["invitee_id"], actor)

    with ThreadPoolExecutor(max_workers=2) as executor:
        approval = executor.submit(approve_worker)
        approval.add_done_callback(lambda _: approval_progress.put(False))
        deactivation = None
        try:
            if not approval_progress.get(timeout=10):
                approval.result()
                pytest.fail("L’approbation s’est terminée sans verrouiller le demandeur.")
            deactivation = executor.submit(deactivate_worker)
            assert deactivation_ready.wait(timeout=10)
            with SessionLocal() as monitor:
                _assert_isolated_postgres_database(monitor)
                _wait_until_blocked(monitor, deactivation_pid["pid"])

            release_approval.set()
            approved_request = approval.result(timeout=15)
            deactivation.result(timeout=15)
        finally:
            release_approval.set()
            approval.cancel()
            if deactivation is not None:
                deactivation.cancel()

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        invitee = db.get(User, data["invitee_id"])
        request = db.get(OrganizationRequest, data["request_id"])
        organization = db.get(Organization, approved_request.organization_id)
        membership = OrganizationMemberRepository.get_by_user_and_organization(
            db, data["invitee_id"], approved_request.organization_id
        )
        assert request.status == "approved"
        assert invitee.is_active is False
        assert organization.is_active is False
        assert membership.role == "owner"
        assert membership.is_active is False
        assert len(organization_locks) == 1


def test_deactivation_commits_first_then_approval_rolls_back_organization(
    invitation_deactivation_data, monkeypatch
):
    data = invitation_deactivation_data
    deactivation_holds_user = Event()
    release_deactivation = Event()
    approval_pid = {}
    approval_ready = Event()
    original_deactivate = UserRepository.deactivate

    def pause_before_deactivate(repository, user):
        deactivation_holds_user.set()
        if not release_deactivation.wait(timeout=10):
            raise TimeoutError("Timed out waiting to release user deactivation")
        return original_deactivate(repository, user)

    monkeypatch.setattr(UserRepository, "deactivate", pause_before_deactivate)

    def approve_worker():
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            approval_pid["pid"] = db.scalar(text("SELECT pg_backend_pid()"))
            approval_ready.set()
            return OrganizationRequestService(db).approve_request(
                data["request_id"], data["platform_admin_id"]
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        deactivation = executor.submit(_deactivate_invitee, data)
        approval = None
        try:
            assert deactivation_holds_user.wait(timeout=10)
            approval = executor.submit(approve_worker)
            assert approval_ready.wait(timeout=10)
            with SessionLocal() as monitor:
                _assert_isolated_postgres_database(monitor)
                _wait_until_blocked(monitor, approval_pid["pid"])

            release_deactivation.set()
            deactivation.result(timeout=15)
            with pytest.raises(ValueError, match="demandeur.*inactif"):
                approval.result(timeout=15)
        finally:
            release_deactivation.set()
            if approval is not None:
                approval.cancel()

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        invitee = db.get(User, data["invitee_id"])
        request = db.get(OrganizationRequest, data["request_id"])
        organization = db.scalar(
            select(Organization).where(Organization.slug == data["request_slug"])
        )
        assert invitee.is_active is False
        assert request.status == "pending"
        assert request.organization_id is None
        assert organization is None
