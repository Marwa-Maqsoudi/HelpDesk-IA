"""Opt-in PostgreSQL A4 integration test. All fixture writes roll back."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session

from app.models import Organization, OrganizationMember, Ticket, User
from app.models.subscription import MonthlyUsage, SimulatedPayment, Subscription
from app.models.ticket_answer import AnswerReview, TicketAnswer
from app.models.ticket_workflow import TicketEvent, TicketPublication
from app.services.statistics_service import StatisticsService
from app.services.subscription_service import now_utc


@pytest.fixture
def a4_postgres():
    dsn = os.environ.get("A4_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("A4_TEST_DATABASE_URL must point to a migrated helpdesk_ia_test database.")
    try:
        url = make_url(dsn)
    except ArgumentError:
        pytest.fail("A4_TEST_DATABASE_URL is not a valid SQLAlchemy URL.", pytrace=False)
    if url.get_backend_name() != "postgresql" or url.database != "helpdesk_ia_test":
        pytest.fail("A4 integration accepts only PostgreSQL database helpdesk_ia_test.", pytrace=False)

    engine = create_engine(url, hide_parameters=True)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                if connection.scalar(text("SELECT current_database()")) != "helpdesk_ia_test":
                    pytest.fail("PostgreSQL reports a database other than helpdesk_ia_test.", pytrace=False)
                # Verify the server's configured display zone cannot change UTC bucketing.
                connection.execute(text("SET LOCAL TIME ZONE 'America/New_York'"))
                # A failed flush rolls back the savepoint and leaves the outer transaction intact.
                with Session(bind=connection, autoflush=False, join_transaction_mode="create_savepoint") as db:
                    yield db
            finally:
                if transaction.is_active:
                    transaction.rollback()
    finally:
        engine.dispose()


def test_postgresql_utc_archives_reopening_tenant_and_decimal(a4_postgres):
    db = a4_postgres
    start = datetime(2025, 10, 25, tzinfo=timezone.utc)
    end = start + timedelta(days=3)
    now = now_utc()
    service = StatisticsService(db, date(2025, 10, 25), date(2025, 10, 28))
    before = service.platform()
    suffix = uuid4().hex

    organizations = [
        Organization(name=f"A4 {index}", slug=f"a4-{index}-{suffix}", email=f"a4-{index}-{suffix}@example.org",
                     organization_type="Test", description="Temporary fixture", created_at=start)
        for index in (1, 2)
    ]
    owner, agent = [
        User(email=f"{role}-{suffix}@example.org", full_name=role, password_hash="fixture")
        for role in ("owner", "agent")
    ]
    db.add_all([*organizations, owner, agent])
    db.flush()
    tenant, other = (organization.id for organization in organizations)
    db.add_all([
        Subscription(organization_id=tenant, plan_code="pro", starts_at=now - timedelta(days=1),
                     ends_at=now + timedelta(days=7)),
        Subscription(organization_id=other, plan_code="free", starts_at=now),
        OrganizationMember(organization_id=tenant, user_id=owner.id, role="owner"),
        OrganizationMember(organization_id=tenant, user_id=agent.id, role="member"),
        MonthlyUsage(organization_id=tenant, month=now.date().replace(day=1), tickets=5),
    ])
    db.flush()

    def add_ticket(organization_id, status, created_at, archived=False):
        ticket = Ticket(organization_id=organization_id, assigned_to=agent.id if organization_id == tenant else None,
                        status=status, created_at=created_at, is_deleted=archived, subject="Private",
                        description="Private", requester_name="Private", requester_email="client@example.org",
                        channel="form", language="fr", urgency="high")
        db.add(ticket)
        return ticket

    reopened = add_ticket(tenant, "resolved", start)
    archived = add_ticket(tenant, "closed", start + timedelta(days=1), archived=True)
    add_ticket(tenant, "pending", end)
    add_ticket(tenant, "pending", start - timedelta(microseconds=1))
    add_ticket(other, "pending", start)
    db.flush()

    reopened_at = start + timedelta(days=1, hours=1)
    db.add(TicketEvent(organization_id=tenant, ticket_id=reopened.id, kind="reopened",
                       actor_type="user", actor_id=owner.id, at=reopened_at))
    for ticket, cycle, published_at in (
        (reopened, 0, start + timedelta(hours=2)),
        (reopened, 1, reopened_at + timedelta(hours=4)),
        (archived, 0, start + timedelta(days=1, hours=3)),
    ):
        answer = TicketAnswer(ticket_id=ticket.id, requested_by=agent.id, workflow_cycle=cycle, origin="ai",
                              generation_status="generated", review_status="accepted",
                              generated_text="Private", created_at=published_at)
        db.add(answer)
        db.flush()
        db.add_all([
            AnswerReview(ticket_answer_id=answer.id, reviewed_by=agent.id, decision="accepted",
                         created_at=published_at),
            TicketPublication(ticket_id=ticket.id, answer_id=answer.id, cycle=cycle, actor_id=agent.id,
                              at=published_at, text="Private"),
        ])

    for attempt in (1, 3):
        db.add(TicketEvent(organization_id=tenant, ticket_id=reopened.id, kind="processing_failed",
                           actor_type="system", at=reopened_at, details={"attempt": attempt}))
    db.add_all([
        TicketEvent(organization_id=tenant, ticket_id=reopened.id, kind="processing_completed",
                    actor_type="system", at=reopened_at, details={"result": "abstained"}),
        SimulatedPayment(organization_id=tenant, operation="upgrade", status="success", amount=Decimal("12.34"),
                         currency="MAD", reference=str(uuid4()), idempotency_key=suffix,
                         created_at=start, confirmed_at=start),
    ])
    db.flush()

    result = service.organization(tenant, owner.id)
    assert result.tickets.total == 2 and result.tickets.by_status["closed"] == 1
    assert result.operational_tickets.total == 3
    assert [row.id for row in result.recent_tickets] == [reopened.id]
    assert result.usage.tickets.used == 5
    advanced = result.advanced
    assert [row.received for row in advanced.timeline] == [1, 1, 0]
    assert [row.resolved for row in advanced.timeline] == [1, 2, 0]
    assert advanced.first_response.model_dump() == {"average_seconds": 9000, "samples": 2}
    assert advanced.resolution.model_dump() == {"average_seconds": 10800, "samples": 3}
    assert advanced.agent_load[0].agent_id == agent.id and advanced.agent_load[0].resolved_tickets == 2
    assert advanced.ai.acceptance_rate == 1.0 and advanced.ai.reviewed == 3
    assert (advanced.ai.failed_attempts, advanced.ai.exhausted_runs, advanced.ai.abstentions) == (2, 1, 1)
    after = service.platform()
    assert after.tickets.total - before.tickets.total == 3
    assert after.archived_tickets - before.archived_tickets == 1
    assert after.successful_simulated_amount_mad - before.successful_simulated_amount_mad == Decimal("12.34")
