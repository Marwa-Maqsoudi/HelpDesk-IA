import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO, StringIO

import pytest
from pypdf import PdfReader

from app.core.security import create_access_token
from app.models import Organization, OrganizationMember, Ticket, User
from app.models.knowledge import KnowledgeDocument
from app.models.organization_request import OrganizationRequest
from app.models.subscription import MonthlyUsage, SimulatedPayment, Subscription, SubscriptionHistory
from app.models.ticket_answer import AnswerReview, TicketAnswer
from app.models.ticket_workflow import TicketEvent, TicketPublication
from app.services.subscription_service import now_utc
from test_public_portal import portal


START = datetime(2025, 6, 1, tzinfo=timezone.utc)
WINDOW = {"start": "2025-06-01", "end": "2025-06-04"}
ORG = "/organizations/2"


def at(days=0, hours=0):
    return START + timedelta(days=days, hours=hours)


def auth(actor):
    return {"Authorization": f"Bearer {create_access_token(actor)}"}


@pytest.fixture
def analytics(portal):
    client, sessions = portal
    now = now_utc()
    with sessions.begin() as db:
        for actor in (4, 5, 6, 7, 8, 9):
            db.add(User(id=actor, email=f"private{actor}@example.org", full_name=f"Private User {actor}",
                        password_hash="fixture", is_platform_admin=actor == 6, is_active=actor != 8))
        db.get(Organization, 2).name = "École <A & B> 漢"
        db.add_all([
            OrganizationMember(organization_id=2, user_id=4, role="owner"),
            OrganizationMember(organization_id=2, user_id=5, role="admin"),
            OrganizationMember(organization_id=2, user_id=7, role="member", quota_suspended=True),
            OrganizationMember(organization_id=2, user_id=8, role="member"),
            OrganizationMember(organization_id=1, user_id=9, role="member"),
        ])
        db.add_all([
            Subscription(organization_id=2, plan_code="pro", starts_at=now - timedelta(days=1),
                         ends_at=now + timedelta(days=20)),
            Subscription(organization_id=1, plan_code="free", starts_at=now),
            MonthlyUsage(organization_id=2, month=now.date().replace(day=1), tickets=10),
        ])
        for number, org, actor, status, created, archived in (
            (1, 2, 2, "in_progress", at(), False),
            (2, 2, 2, "closed", at(1), True),
            (3, 2, None, "pending", at(2), False),
            (4, 2, 2, "closed", at(3), False),
            (5, 1, None, "pending", at(), False),
            (6, 2, 7, "resolved", at(2), False),
        ):
            db.add(Ticket(id=number, organization_id=org, assigned_to=actor, status=status, created_at=created,
                          is_deleted=archived, subject="SECRET-SUBJECT", description="SECRET-MESSAGE",
                          requester_name="SECRET-NAME", requester_email="private-client@example.org", channel="form",
                          category="=1+1" if number == 1 else "Été <R & D> 漢" if number == 3 else None, language="fr", urgency="high"))
        for number, status, suspended in ((1, "ready", False), (2, "failed", True)):
            db.add(KnowledgeDocument(id=number, organization_id=2, filename="PRIVATE-DOC", file_type="md",
                                     file_size=10, storage_key=f"{number}.md", checksum=str(number),
                                     status=status, quota_suspended=suspended))
        db.add(OrganizationRequest(name="PRIVATE-REQUEST", email="private-request@example.org",
                                   status="approved", created_at=at(1), organization_type="Test", description="Fixture"))
        for number, status, amount, org in ((11, "success", "79.25", 2), (12, "failed", "99.00", 2),
                                             (13, "success", "15.75", 1)):
            db.add(SimulatedPayment(id=number, organization_id=org, operation="upgrade", status=status,
                                    amount=Decimal(amount), currency="MAD", reference=f"fixture-reference-{number}",
                                    idempotency_key=f"payment-{number}", created_at=at(1),
                                    confirmed_at=at(1, 1) if status == "success" else None))
        db.add(SubscriptionHistory(organization_id=2, payment_id=11, event="activated", new_plan="pro",
                                   occurred_at=at(1, 1)))
        for number, ticket, actor, cycle, status, decision in (
            (21, 1, 2, 0, "generated", "accepted"),
            (22, 1, 7, 1, "generated", "corrected"),
            (23, 2, 2, 0, "generated", "rejected"),
            (24, 3, 2, 0, "abstained", None),
            (25, 1, 2, 1, "failed", None),
        ):
            db.add(TicketAnswer(id=number, ticket_id=ticket, requested_by=actor, workflow_cycle=cycle,
                                origin="ai", generation_status=status, review_status=decision or "pending",
                                generated_text="SECRET-ANSWER", created_at=at(1)))
            if decision:
                db.add(AnswerReview(ticket_answer_id=number, reviewed_by=actor,
                                    decision=decision, created_at=at(1)))
        db.add_all([
            TicketPublication(ticket_id=1, answer_id=21, actor_id=2, cycle=0, text="SECRET-ANSWER", at=at(0, 2)),
            TicketPublication(ticket_id=1, answer_id=22, actor_id=7, cycle=1, text="SECRET-ANSWER", at=at(2)),
            TicketPublication(ticket_id=2, answer_id=23, actor_id=2, cycle=0, text="SECRET-ANSWER", at=at(1, 4)),
            TicketEvent(organization_id=2, ticket_id=1, actor_id=2, actor_type="user", kind="reopened", at=at(1)),
            TicketEvent(organization_id=2, ticket_id=1, actor_id=7, actor_type="user", kind="answer_drafted", at=at(2)),
            TicketEvent(organization_id=2, ticket_id=1, actor_type="system", kind="processing_failed",
                        details={"attempt": 1}, at=at(1)),
            TicketEvent(organization_id=2, ticket_id=1, actor_type="system", kind="processing_failed",
                        details={"attempt": 3, "answer_id": 25}, at=at(1)),
            TicketEvent(organization_id=2, ticket_id=3, actor_type="system", kind="processing_completed",
                        details={"result": "abstained"}, at=at(2)),
        ])
    return client


def get(client, path, actor, params=WINDOW):
    return client.get(path, params=params, headers=auth(actor))


def test_organization_metrics_use_utc_bounds_history_and_real_quotas(analytics):
    response = get(analytics, ORG + "/statistics", 5)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["tickets"]["total"] == 4 and data["tickets"]["unassigned"] == 1
    assert data["operational_tickets"]["total"] == 4
    assert data["tickets"]["by_status"] == {"pending": 1, "in_progress": 1, "resolved": 1, "closed": 1}
    assert data["operational_members"] == 3
    assert data["usage"]["tickets"]["used"] == 10
    reset = datetime.fromisoformat(data["usage"]["tickets"]["reset_at"])
    assert (reset.day, reset.hour, reset.minute, reset.second) == (1, 0, 0, 0)
    assert data["usage"]["agents"]["suspended"] == 1
    assert data["documents"]["total"] == 2 and data["documents"]["suspended"] == 1
    assert data["documents"]["operational_by_status"]["failed"] == 0
    assert {item["id"] for item in data["recent_tickets"]} == {1, 3, 6}
    advanced = data["advanced"]
    assert [point["received"] for point in advanced["timeline"]] == [1, 1, 2]
    assert [point["resolved"] for point in advanced["timeline"]] == [1, 1, 1]
    assert advanced["first_response"] == {"average_seconds": 10800, "samples": 2}
    assert advanced["resolution"] == {"average_seconds": 36000, "samples": 3}
    assert {item["agent_id"]: item["resolved_tickets"] for item in advanced["agent_load"]} == {2: 2, 7: 1}
    ai = advanced["ai"]
    assert (ai["generated"], ai["accepted"], ai["corrected"], ai["rejected"]) == (3, 1, 1, 1)
    assert (ai["abstentions"], ai["reviewed"]) == (2, 3)
    assert (ai["failed_attempts"], ai["exhausted_runs"], ai["failed_proposals"]) == (2, 1, 1)
    assert ai["acceptance_rate"] == pytest.approx(1 / 3)
    empty = get(analytics, ORG + "/statistics", 4, {"start": "2025-07-01", "end": "2025-07-02"}).json()
    assert empty["tickets"]["total"] == 0 and empty["operational_tickets"]["total"] == 4
    assert empty["advanced"]["first_response"] == {"average_seconds": None, "samples": 0}
    assert empty["advanced"]["ai"]["acceptance_rate"] is None
    assert get(analytics, ORG + "/statistics", 4, {"start": "2025-01-01", "end": "2026-02-01"}).status_code == 422


def test_role_plan_and_tenant_access(analytics):
    assert get(analytics, "/organizations/1/statistics", 1).json()["advanced"] is None
    assert get(analytics, "/organizations/1/exports/csv", 1).status_code == 403
    free_personal = get(analytics, "/me/ticket-statistics", 9, WINDOW | {"organization_id": 1})
    assert free_personal.status_code == 200 and free_personal.json()["advanced"] is None
    assert get(analytics, ORG + "/statistics", 1).status_code == 404
    assert get(analytics, ORG + "/statistics", 2).status_code == 403
    assert get(analytics, ORG + "/statistics", 6).status_code == 403
    assert get(analytics, "/admin/statistics", 4).status_code == 403
    params = WINDOW | {"organization_id": 2}
    personal = get(analytics, "/me/ticket-statistics", 2, params).json()
    assert personal["tickets"]["total"] == 2
    assert personal["operational_tickets"]["total"] == 2
    assert personal["recent_activity"][0]["kind"] == "reopened"
    assert len(personal["recent_activity"]) == 1
    assert {entry["agent_id"] for entry in personal["advanced"]["agent_load"]} == {2}
    assert personal["advanced"]["ai"]["corrected"] == 0
    assert get(analytics, "/me/ticket-statistics", 7, params).status_code == 403
    assert get(analytics, "/me/ticket-statistics", 4, params).status_code == 403
    assert get(analytics, ORG + "/exports/xlsx", 4).status_code == 422


def test_platform_reports_aggregates_and_simulated_mad(analytics):
    response = get(analytics, "/admin/statistics", 6)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["organizations"] == {"active": 2, "inactive": 1}
    assert data["simulated_payments"] == {"success": 2, "failed": 1}
    assert data["successful_simulated_amount_mad"] == "95.00"
    assert data["tickets"]["total"] == 5 and data["archived_tickets"] == 1
    assert data["organization_requests"]["approved"] == 1
    assert data["timeline"][1]["simulated_transactions"] == 3
    assert data["plans"] == {"free": 1, "pro": 1, "missing": 1}
    for path in ("/admin/statistics", "/admin/exports/csv", "/admin/exports/pdf"):
        response = get(analytics, path, 6)
        assert response.status_code == 200
        if path.endswith("/pdf"):
            material = "\n".join(page.extract_text() for page in PdfReader(BytesIO(response.content)).pages)
        else:
            material = response.text
        for private in ("SECRET-", "private-client@", "PRIVATE-DOC", "PRIVATE-REQUEST", "fixture-reference"):
            assert private not in material


def test_csv_pdf_and_receipt_downloads(analytics, tmp_path):
    response = get(analytics, ORG + "/exports/csv", 5)
    assert response.status_code == 200 and response.content.startswith(b"\xef\xbb\xbf")
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == 'attachment; filename="statistiques-organisation-2.csv"'
    rows = dict(list(csv.reader(StringIO(response.content.decode("utf-8-sig")), delimiter=";"))[1:])
    json_result = get(analytics, ORG + "/statistics", 5).json()
    assert rows["tickets / total"] == str(json_result["tickets"]["total"])
    assert rows["operational_tickets / total"] == str(json_result["operational_tickets"]["total"])
    assert rows["advanced / by_category / =1+1"] == "1"
    from app.services.statistics_export import csv_cell
    assert csv_cell(" \t=cmd") == "' \t=cmd"
    assert csv_cell("@cmd") == "'@cmd"
    assert csv_cell("\u00a0\u200b\x00=cmd") == "'\u00a0\u200b\x00=cmd"
    assert csv_cell("\ufeff\x1f＠cmd") == "'\ufeff\x1f＠cmd"
    pdf = get(analytics, ORG + "/exports/pdf", 4)
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    pages = PdfReader(BytesIO(pdf.content)).pages
    assert len(pages) > 1 and all("Page " in page.extract_text() for page in pages)
    assert "Statistiques de l’organisation" in pages[0].extract_text()
    assert "Été <R & D> ?" in "\n".join(page.extract_text() for page in pages)
    (tmp_path / "statistics.pdf").write_bytes(pdf.content)
    receipt = ORG + "/subscription/payments/"
    result = get(analytics, receipt + "11/receipt", 4)
    assert result.status_code == 200 and result.headers["cache-control"] == "private, no-store"
    text = PdfReader(BytesIO(result.content)).pages[0].extract_text()
    assert "fixture-reference-11" in text and "79.25" in text and "99.00" not in text
    assert "MAD" in text and "projet académique" in text
    assert "École <A & B> ?" in text
    historical = get(analytics, "/organizations/1/subscription/payments/13/receipt", 1)
    assert historical.status_code == 200
    assert "Indisponible" in PdfReader(BytesIO(historical.content)).pages[0].extract_text()
    (tmp_path / "receipt.pdf").write_bytes(result.content)
    for actor, payment, code in ((4, 12, 404), (4, 13, 404), (5, 11, 403), (2, 11, 403), (6, 11, 403),
                                  (1, 11, 404)):
        assert get(analytics, receipt + f"{payment}/receipt", actor).status_code == code


def test_expired_pro_is_free_for_exports_but_visible_to_platform(analytics, portal):
    _, sessions = portal
    with sessions.begin() as db:
        subscription = db.get(Subscription, 2)
        subscription.starts_at = now_utc() - timedelta(days=31)
        subscription.ends_at = now_utc() - timedelta(days=1)
    platform = get(analytics, "/admin/statistics", 6).json()
    assert platform["subscriptions"]["expired"] == 1
    assert platform["plans"]["pro"] == 0 and platform["plans"]["free"] == 2
    tenant = get(analytics, ORG + "/statistics", 4)
    assert tenant.status_code == 200
    assert tenant.json()["plan"] == "free" and tenant.json()["advanced"] is None
    assert get(analytics, ORG + "/exports/pdf", 4).status_code == 403
    assert get(analytics, ORG + "/subscription/payments/11/receipt", 4).status_code == 200
    with sessions() as db:
        assert db.get(Subscription, 2).plan_code == "pro"


def test_archiving_changes_stock_and_recent_but_not_history_or_quotas(analytics, portal):
    _, sessions = portal
    before = get(analytics, ORG + "/statistics", 4).json()
    with sessions.begin() as db:
        db.get(Ticket, 6).is_deleted = True
    after = get(analytics, ORG + "/statistics", 4).json()
    assert before["tickets"] == after["tickets"]
    assert before["advanced"]["timeline"] == after["advanced"]["timeline"]
    assert before["usage"] == after["usage"]
    assert after["operational_tickets"]["total"] == before["operational_tickets"]["total"] - 1
    assert 6 not in {item["id"] for item in after["recent_tickets"]}
