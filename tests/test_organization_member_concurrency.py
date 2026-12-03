from fastapi import HTTPException
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import uuid

import pytest
from sqlalchemy import text

from app.database import SessionLocal
from app.models.organization import Organization
from app.models.organization_invitation import OrganizationInvitation
from app.models.organization_member import OrganizationMember
from app.models.user import User
from app.repositories.organization_member_repository import (
    OrganizationMemberRepository,
)
from app.services.organization_invitation_service import (
    OrganizationInvitationService,
)
from app.services.organization_member_service import OrganizationMemberService


def _assert_isolated_postgres_database(db):
    assert db.get_bind().dialect.name == "postgresql", (
        "Ces tests de concurrence exigent PostgreSQL."
    )
    assert db.scalar(text("SELECT current_database()")) == "helpdesk_ia_test", (
        "Refus d'écrire hors de la base PostgreSQL isolée helpdesk_ia_test."
    )


@pytest.fixture
def member_race_data():
    suffix = uuid.uuid4().hex[:12]
    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        organization = Organization(
            name=f"Member Race {suffix}",
            email=f"org-{suffix}@example.com",
            slug=f"member-race-{suffix}",
            organization_type="Enterprise",
            description="Concurrent active Member test",
        )
        owner = User(
            full_name="Owner",
            email=f"owner-{suffix}@example.com",
            password_hash="test-hash",
        )
        candidates = [
            User(
                full_name=f"Candidate {index}",
                email=f"candidate-{index}-{suffix}@example.com",
                password_hash="test-hash",
            )
            for index in range(2)
        ]
        db.add_all([organization, owner, *candidates])
        db.flush()
        OrganizationMemberRepository.create(
            db, owner.id, organization.id, "owner"
        )
        db.commit()
        data = {
            "organization_id": organization.id,
            "owner_id": owner.id,
            "candidate_ids": [candidate.id for candidate in candidates],
            "user_ids": [owner.id, *(candidate.id for candidate in candidates)],
        }

    yield data

    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        db.query(OrganizationInvitation).filter_by(
            organization_id=data["organization_id"]
        ).delete(synchronize_session=False)
        db.query(OrganizationMember).filter_by(
            organization_id=data["organization_id"]
        ).delete(synchronize_session=False)
        db.query(Organization).filter_by(
            id=data["organization_id"]
        ).delete(synchronize_session=False)
        db.query(User).filter(
            User.id.in_(data["user_ids"])
        ).delete(synchronize_session=False)
        db.commit()


def test_concurrent_adds_never_create_two_active_members(member_race_data):
    barrier = Barrier(2)

    def add_member(user_id):
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            barrier.wait(timeout=10)
            try:
                OrganizationMemberService.add_member(
                    db,
                    member_race_data["owner_id"],
                    member_race_data["organization_id"],
                    user_id,
                    "member",
                )
                return "added"
            except HTTPException as error:
                assert error.detail["code"] == "agent_quota_reached"
                return "rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(add_member, member_race_data["candidate_ids"]))

    assert sorted(results) == ["added", "rejected"]
    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        assert db.query(OrganizationMember).filter_by(
            organization_id=member_race_data["organization_id"],
            role="member",
            is_active=True,
        ).count() == 1


def test_concurrent_member_invitations_leave_one_pending(member_race_data):
    barrier = Barrier(2)

    def invite(index):
        with SessionLocal() as db:
            _assert_isolated_postgres_database(db)
            barrier.wait(timeout=10)
            try:
                OrganizationInvitationService.create_invitation(
                    db,
                    member_race_data["owner_id"],
                    member_race_data["organization_id"],
                    f"invite-{index}-{uuid.uuid4().hex[:8]}@example.com",
                    "member",
                )
                return "created"
            except HTTPException as error:
                assert error.detail["code"] == "agent_quota_reached"
                return "rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(invite, range(2)))

    assert sorted(results) == ["created", "rejected"]
    with SessionLocal() as db:
        _assert_isolated_postgres_database(db)
        assert db.query(OrganizationInvitation).filter_by(
            organization_id=member_race_data["organization_id"],
            role="member",
            status="pending",
        ).count() == 1
