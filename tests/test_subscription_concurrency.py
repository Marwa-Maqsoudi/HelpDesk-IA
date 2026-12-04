"""PostgreSQL-only concurrency checks. Run against the explicitly isolated database."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal, engine
from app.models import KnowledgeDocument, Organization, OrganizationMember, Ticket, User
from app.models.subscription import MonthlyUsage, SimulatedPayment
from app.schemas.ticket import TicketCreate
from app.services.knowledge_service import KnowledgeService
from app.services.organization_member_service import OrganizationMemberService
from app.services.subscription_service import SubscriptionService
from app.services.ticket_service import TicketService


def verify_test_database(db):
    assert db.get_bind().dialect.name == "postgresql"
    assert db.scalar(text("SELECT current_database()")) == "helpdesk_ia_test"


@pytest.fixture
def quota_tenant():
    if engine.url.database != "helpdesk_ia_test":
        pytest.skip("Requires the explicitly configured helpdesk_ia_test database")
    suffix = uuid4().hex
    with SessionLocal.begin() as db:
        verify_test_database(db)
        organization = Organization(
            name=f"Quota {suffix}", email=f"org-{suffix}@example.org", slug=f"quota-{suffix}",
            organization_type="Test", description="Synthetic concurrency fixture",
        )
        users = [User(full_name=f"Quota {i}", email=f"user-{i}-{suffix}@example.org",
                      password_hash="fixture") for i in range(4)]
        db.add_all([organization, *users])
        db.flush()
        organization_id = organization.id
        user_ids = [user.id for user in users]
        SubscriptionService(db, organization_id).initialize(datetime.now(timezone.utc))
        db.add(OrganizationMember(organization_id=organization_id, user_id=user_ids[0], role="owner"))
    yield organization_id, user_ids
    with SessionLocal.begin() as db:
        verify_test_database(db)
        db.get(Organization, organization_id).is_active = False


def race(operation):
    barrier = Barrier(2)

    def execute(index):
        with SessionLocal() as db:
            verify_test_database(db)
            barrier.wait(timeout=15)
            try:
                value = operation(db, index)
                db.commit()
                return value
            except HTTPException as error:
                db.rollback()
                return error.detail["code"]

    with ThreadPoolExecutor(max_workers=2) as executor:
        return list(executor.map(execute, (0, 1)))


def test_concurrent_tickets_cannot_share_last_place(quota_tenant):
    organization_id, (owner, agent, *_others) = quota_tenant
    now = datetime.now(timezone.utc)
    with SessionLocal.begin() as db:
        verify_test_database(db)
        db.add(OrganizationMember(organization_id=organization_id, user_id=agent, role="member"))
        db.add(MonthlyUsage(organization_id=organization_id, month=now.date().replace(day=1), tickets=199))

    def create(db, index):
        TicketService(db).create_ticket(organization_id, TicketCreate(
            requester_name="Test Client", requester_email="client@example.org",
            subject=f"Concurrent ticket {index}", description="Synthetic quota test",
        ))
        return "created"

    assert sorted(race(create)) == ["created", "ticket_quota_reached"]
    with SessionLocal() as db:
        verify_test_database(db)
        assert db.scalar(select(func.count(Ticket.id)).where(Ticket.organization_id == organization_id)) == 1


def test_concurrent_document_uploads_reserve_one_place(quota_tenant, tmp_path, monkeypatch):
    organization_id, (owner, *_others) = quota_tenant
    monkeypatch.setenv("KNOWLEDGE_STORAGE_DIR", str(tmp_path))
    monkeypatch.setattr("app.services.knowledge_indexing.enqueue_index", lambda *_: None)
    with SessionLocal.begin() as db:
        verify_test_database(db)
        db.add_all([
            KnowledgeDocument(organization_id=organization_id, filename=f"{i}.md", file_type="md",
                              file_size=8, storage_key=uuid4().hex, checksum=f"{i:064x}", status="processing")
            for i in range(19)
        ])

    def upload(db, index):
        KnowledgeService(db, owner, organization_id).upload(f"upload-{index}.md", f"Content {index}".encode())
        return "created"

    assert sorted(race(upload)) == ["created", "document_quota_reached"]


def test_concurrent_member_additions_cannot_exceed_free(quota_tenant):
    organization_id, (owner, candidate_a, candidate_b, _other) = quota_tenant

    def add(db, index):
        OrganizationMemberService.add_member(db, owner, organization_id, (candidate_a, candidate_b)[index], "member")
        return "created"

    assert sorted(race(add)) == ["agent_quota_reached", "created"]


def test_concurrent_repeat_payment_has_one_reference(quota_tenant):
    organization_id, (owner, *_others) = quota_tenant

    def pay(db, _index):
        return SubscriptionService(db, organization_id).pay(owner, "upgrade", "success", "repeat").reference

    left, right = race(pay)
    assert left == right
    with SessionLocal() as db:
        verify_test_database(db)
        assert db.scalar(select(func.count(SimulatedPayment.id)).where(
            SimulatedPayment.organization_id == organization_id
        )) == 1


def test_postgres_trigger_rejects_direct_quota_bypass(quota_tenant):
    organization_id, (_owner, first, second, _other) = quota_tenant
    with SessionLocal() as db:
        verify_test_database(db)
        db.add(OrganizationMember(organization_id=organization_id, user_id=first, role="member"))
        db.commit()
        db.add(OrganizationMember(organization_id=organization_id, user_id=second, role="member"))
        with pytest.raises(IntegrityError) as exc:
            db.flush()
        assert exc.value.orig.diag.constraint_name == "ck_subscription_operational_quota"
        db.rollback()


def test_concurrent_role_changes_cannot_exceed_pro(quota_tenant):
    organization_id, (owner, candidate_a, candidate_b, _other) = quota_tenant
    with SessionLocal.begin() as db:
        verify_test_database(db)
        SubscriptionService(db, organization_id).pay(owner, "upgrade", "success", "role-race-upgrade")
        accounts = [
            User(full_name=f"Quota Agent {i}", email=f"agent-{uuid4().hex}@example.org", password_hash="fixture")
            for i in range(19)
        ]
        db.add_all(accounts)
        db.flush()
        db.add_all([OrganizationMember(organization_id=organization_id, user_id=user.id, role="member")
                    for user in accounts])
        db.add_all([OrganizationMember(organization_id=organization_id, user_id=uid, role="admin")
                    for uid in (candidate_a, candidate_b)])

    def change(db, index):
        OrganizationMemberService.update_member_role(
            db, owner, organization_id, (candidate_a, candidate_b)[index], "member"
        )
        return "changed"

    assert sorted(race(change)) == ["agent_quota_reached", "changed"]


def test_concurrent_external_confirmation_debits_once(quota_tenant, monkeypatch):
    from app.models.public_portal import PortalMail, PublicDeposit
    from app.schemas.public_portal import DepositRequest
    from app.services.public_portal_service import confirm, mail_token, submit

    monkeypatch.setenv("PORTAL_TOKEN_KEY", "test-fixtures-only-" * 4)
    organization_id, _ = quota_tenant
    with SessionLocal() as db:
        verify_test_database(db)
        slug = db.get(Organization, organization_id).slug
        submit(db, slug, DepositRequest(email="customer@example.org", subject="Test", description="Test"))
        outbox = db.scalar(select(PortalMail).join(PublicDeposit).where(PublicDeposit.organization_id == organization_id))
        token = mail_token(outbox.kind, outbox.nonce)

    def operation(db, _):
        confirm(db, token)
        return "created"

    assert sorted(race(operation)) == ["confirmation_invalid", "created"]
    with SessionLocal() as db:
        verify_test_database(db)
        assert db.scalar(select(func.count(Ticket.id)).where(Ticket.organization_id == organization_id)) == 1
        assert db.scalar(select(MonthlyUsage.tickets).where(MonthlyUsage.organization_id == organization_id)) == 1


def test_concurrent_publication_creates_one_snapshot_and_notice(quota_tenant):
    from app.models.ticket_workflow import TicketEvent, TicketNotice, TicketPublication
    from app.services.ticket_answer_service import TicketAnswerService

    organization_id, (_owner, agent, *_others) = quota_tenant
    with SessionLocal.begin() as db:
        verify_test_database(db)
        db.add(OrganizationMember(organization_id=organization_id, user_id=agent, role="member"))
        ticket = Ticket(
            organization_id=organization_id, assigned_to=agent, status="in_progress", channel="form",
            requester_name="Synthetic", requester_email="client@example.org", subject="Publication race",
            description="Fixture for a concurrency test on the isolated database.",
        )
        db.add(ticket)
        db.flush()
        ticket_id = ticket.id
    with SessionLocal() as db:
        verify_test_database(db)
        service = TicketAnswerService(db, organization_id, ticket_id, agent)
        answer_id = service.manual("Validated test content.")[0].id
        service.validate(answer_id)
        expected_version = service.ticket().business_version

    def publish(db, _index):
        return TicketAnswerService(db, organization_id, ticket_id, agent).publish(answer_id, expected_version=expected_version).id

    left, right = race(publish)
    assert left == right and isinstance(left, int)
    with SessionLocal() as db:
        verify_test_database(db)
        assert db.scalars(select(TicketPublication.id).where(TicketPublication.ticket_id == ticket_id)).one() == left
        assert db.scalars(select(TicketNotice.audience).join(TicketEvent).where(
            TicketEvent.ticket_id == ticket_id, TicketEvent.kind == "published",
        )).one() == "client"
