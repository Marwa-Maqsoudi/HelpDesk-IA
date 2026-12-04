"""SQL aggregates and authorization shared by JSON dashboards and exports."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import Date, case, cast, distinct, extract, func, select

from app.models.knowledge import KnowledgeDocument
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.organization_request import OrganizationRequest
from app.models.subscription import SimulatedPayment, Subscription, SubscriptionHistory
from app.models.ticket import Ticket
from app.models.ticket_answer import AnswerReview, TicketAnswer
from app.models.ticket_workflow import TicketEvent, TicketPublication
from app.models.user import User
from app.schemas.statistics import OrganizationStatistics, PersonalStatistics, PlatformStatistics
from app.services.subscription_service import SubscriptionService, next_month, now_utc, problem, utc


STATUSES = ("pending", "in_progress", "resolved", "closed")
URGENCIES = ("low", "medium", "high", "critical")
PROCESSING_EVENTS = ("processing_retried", "classified", "retrieved", "processing_completed", "processing_failed")


class StatisticsService:
    def __init__(self, db, start: date, end: date):
        self.db = db
        self.start, self.end = start, end
        self.lower = datetime.combine(start, time.min, timezone.utc)
        self.upper = datetime.combine(end, time.min, timezone.utc)
        self.sqlite = db.get_bind().dialect.name == "sqlite"

    @property
    def window(self):
        return {"start": self.start, "end": self.end}

    def period(self, column):
        return column >= self.lower, column < self.upper

    def days(self):
        return (self.start + timedelta(days=index) for index in range((self.end - self.start).days))

    def daily(self, query, column, *filters):
        day = func.date(column) if self.sqlite else cast(func.timezone("UTC", column), Date)
        grouped = query.with_only_columns(day, func.count(), maintain_column_froms=True)
        return {date.fromisoformat(key) if isinstance(key, str) else key: value
                for key, value in self.db.execute(grouped.where(*filters, *self.period(column)).group_by(day))}

    def breakdown(self, query, column, *filters, keys=(), cap=None):
        count = func.count()
        grouped = query.with_only_columns(column, count, maintain_column_froms=True).where(*filters).group_by(column)
        if cap is None:
            return dict.fromkeys(keys, 0) | {key or "(non renseigné)": value for key, value in self.db.execute(grouped)}
        rows = self.db.execute(grouped.order_by(count.desc(), column.asc().nulls_last()).limit(cap)).all()
        total = self.db.scalar(query.with_only_columns(count, maintain_column_froms=True).where(*filters))
        values = {}
        for key, value in rows:
            label = key if key else "(non renseigné)"
            values[label] = values.get(label, 0) + value
        remainder = total - sum(values.values())
        if remainder:
            values["(autres valeurs)"] = values.get("(autres valeurs)", 0) + remainder
        return values

    def ticket_counts(self, scope, *, historical=True):
        filters = (*scope, *self.period(Ticket.created_at)) if historical else scope
        total, unassigned = self.db.execute(select(
            func.count(), func.count().filter(Ticket.assigned_to.is_(None))
        ).select_from(Ticket).where(*filters)).one()
        return {"total": total, "unassigned": unassigned,
                "by_status": self.breakdown(select(Ticket.id), Ticket.status, *filters, keys=STATUSES),
                "by_urgency": self.breakdown(select(Ticket.id), Ticket.urgency, *filters, keys=URGENCIES)}

    def tenant_access(self, organization_id, actor_id, roles):
        service = SubscriptionService(self.db, organization_id)
        member = service.access(actor_id, owner=roles == {"owner"})
        # Platform privileges alone confer no tenant statistics access.
        if member is None or member.role not in roles:
            raise problem("statistics_forbidden", "Accès aux statistiques refusé.", 403)
        service.require_operational(member)
        subscription, plan, now = service.effective()
        return service, subscription, plan, now

    def usage(self, service, subscription, plan, now):
        usage = service.ticket_usage(now)
        used = usage.tickets if usage else 0
        result = {"tickets": {"limit": plan.tickets, "used": used, "remaining": max(0, plan.tickets - used),
                              "over_limit": used > plan.tickets, "reset_at": next_month(now.replace(day=1, hour=0, minute=0, second=0, microsecond=0))},
                  "required_actions": []}
        for key, query, column, flag in (
            ("admins", service.members("admin"), OrganizationMember.quota_suspended, "admin_selection_required"),
            ("agents", service.members("member"), OrganizationMember.quota_suspended, "agent_selection_required"),
            ("documents", service.documents(), KnowledgeDocument.quota_suspended, "document_selection_required"),
        ):
            total, suspended = self.db.execute(query.with_only_columns(
                func.count(), func.count().filter(column.is_(True)), maintain_column_froms=True
            )).one()
            limit = getattr(plan, key)
            result[key] = {"limit": limit, "operational": total - suspended, "suspended": suspended,
                           "over_limit": total > limit}
            if getattr(subscription, flag):
                result["required_actions"].append(key)
        return result

    def organization(self, organization_id, actor_id, limit=10, *, export=False):
        service, subscription, plan, now = self.tenant_access(organization_id, actor_id, {"admin", "owner"})
        if export and plan.code != "pro":
            raise problem("export_requires_pro", "Les exports sont réservés au plan Pro.", 403)
        scope = (Ticket.organization_id == organization_id,)
        active = (*scope, Ticket.is_deleted.is_(False))
        recent = self.db.execute(select(Ticket.id, Ticket.status, Ticket.urgency, Ticket.created_at)
            .where(*active, *self.period(Ticket.created_at))
            .order_by(Ticket.created_at.desc(), Ticket.id.desc()).limit(limit))
        recent_tickets = [dict(row._mapping, created_at=utc(row.created_at)) for row in recent]
        members = self.db.scalar(select(func.count()).select_from(OrganizationMember).join(User).where(
            OrganizationMember.organization_id == organization_id, OrganizationMember.is_active.is_(True),
            OrganizationMember.quota_suspended.is_(False), User.is_active.is_(True)))
        document_scope = (KnowledgeDocument.organization_id == organization_id, KnowledgeDocument.is_active.is_(True))
        documents, suspended = self.db.execute(select(
            func.count(), func.count().filter(KnowledgeDocument.quota_suspended.is_(True))
        ).select_from(KnowledgeDocument).where(*document_scope)).one()
        return OrganizationStatistics(
            organization_id=organization_id, window=self.window, plan=plan.code, tickets=self.ticket_counts(scope),
            operational_tickets=self.ticket_counts(active, historical=False),
            recent_tickets=recent_tickets, operational_members=members,
            documents={"total": documents, "suspended": suspended, "operational_by_status": self.breakdown(
                select(KnowledgeDocument.id), KnowledgeDocument.status, *document_scope,
                KnowledgeDocument.quota_suspended.is_(False), keys=("pending", "processing", "ready", "failed"))},
            usage=self.usage(service, subscription, plan, now),
            advanced=self.advanced(scope) if plan.code == "pro" else None,
        )

    def personal(self, organization_id, actor_id, limit):
        _, _, plan, _ = self.tenant_access(organization_id, actor_id, {"member"})
        scope = (Ticket.organization_id == organization_id, Ticket.assigned_to == actor_id)
        active = (*scope, Ticket.is_deleted.is_(False))
        rows = self.db.execute(select(TicketEvent.ticket_id, TicketEvent.kind, TicketEvent.at).join(
            Ticket, Ticket.id == TicketEvent.ticket_id
        ).where(*active, TicketEvent.organization_id == organization_id, TicketEvent.actor_id == actor_id,
                *self.period(TicketEvent.at)).order_by(TicketEvent.at.desc(), TicketEvent.id.desc()).limit(limit))
        return PersonalStatistics(
            organization_id=organization_id, window=self.window, plan=plan.code, tickets=self.ticket_counts(scope),
            operational_tickets=self.ticket_counts(active, historical=False),
            recent_activity=[dict(row._mapping, at=utc(row.at)) for row in rows],
            advanced=self.advanced(scope, actor_id=actor_id) if plan.code == "pro" else None,
        )

    def advanced(self, scope, actor_id=None):
        cohort = (*scope, *self.period(Ticket.created_at))
        received = self.daily(select(Ticket.id), Ticket.created_at, *scope)
        publications = select(TicketPublication.ticket_id, TicketPublication.actor_id, TicketPublication.cycle,
                              TicketPublication.at, func.row_number().over(
                                  partition_by=TicketPublication.ticket_id,
                                  order_by=(TicketPublication.at, TicketPublication.id),
                              ).label("publication_number")).join(
            Ticket, Ticket.id == TicketPublication.ticket_id
        ).where(*scope).subquery()
        author = () if actor_id is None else (publications.c.actor_id == actor_id,)
        resolved = self.daily(select(publications.c.ticket_id), publications.c.at, *author)
        authored = (*author, *self.period(publications.c.at))
        joined = select().select_from(publications).join(Ticket, Ticket.id == publications.c.ticket_id)
        first_response = self.duration(joined.where(*authored, publications.c.publication_number == 1),
                                       Ticket.created_at, publications.c.at)
        reopened = select(TicketEvent.ticket_id, TicketEvent.at, func.row_number().over(
            partition_by=TicketEvent.ticket_id, order_by=TicketEvent.id,
        ).label("cycle")).join(Ticket, Ticket.id == TicketEvent.ticket_id).where(
            *scope, TicketEvent.organization_id == Ticket.organization_id, TicketEvent.kind == "reopened"
        ).subquery()
        opened = case((publications.c.cycle == 0, Ticket.created_at), else_=reopened.c.at)
        resolution = self.duration(joined.outerjoin(reopened, (reopened.c.ticket_id == publications.c.ticket_id)
                                                    & (reopened.c.cycle == publications.c.cycle)).where(*authored),
                                   opened, publications.c.at)
        return {
            "timeline": [{"day": day, "received": received.get(day, 0), "resolved": resolved.get(day, 0)}
                         for day in self.days()],
            "by_category": self.breakdown(select(Ticket.id), Ticket.category, *cohort, cap=30),
            "by_language": self.breakdown(select(Ticket.id), Ticket.language, *cohort, cap=30),
            "by_urgency": self.breakdown(select(Ticket.id), Ticket.urgency, *cohort, keys=URGENCIES),
            "agent_load": self.agent_load(scope, actor_id),
            "first_response": first_response, "resolution": resolution,
            "ai": self.ai(scope, actor_id),
        }

    def duration(self, query, start, end):
        seconds = (func.julianday(end) - func.julianday(start)) * 86400 if self.sqlite else (
            extract("epoch", end - start))
        mean, samples = self.db.execute(query.with_only_columns(func.avg(seconds), func.count(),
            maintain_column_froms=True).where(start.is_not(None), end >= start)).one()
        return {"average_seconds": round(float(mean), 3) if mean is not None else None, "samples": samples}

    def agent_load(self, scope, actor_id):
        current = dict(self.db.execute(select(Ticket.assigned_to, func.count()).where(
            *scope, Ticket.is_deleted.is_(False), Ticket.status.in_(STATUSES[:2]),
            Ticket.assigned_to.is_not(None)
        ).group_by(Ticket.assigned_to).order_by(func.count().desc(), Ticket.assigned_to).limit(50)).all())
        query = select(TicketPublication.actor_id, func.count(distinct(TicketPublication.ticket_id))).join(
            Ticket, Ticket.id == TicketPublication.ticket_id
        ).where(*scope, *self.period(TicketPublication.at), TicketPublication.actor_id.is_not(None))
        if actor_id is not None:
            query = query.where(TicketPublication.actor_id == actor_id)
        historical = dict(self.db.execute(query.group_by(TicketPublication.actor_id)
                          .order_by(func.count(distinct(TicketPublication.ticket_id)).desc(),
                                    TicketPublication.actor_id).limit(50)).all())
        return [{"agent_id": key, "active_tickets": current.get(key, 0), "resolved_tickets": historical.get(key, 0)}
                for key in sorted(current.keys() | historical.keys(), key=lambda key: (-current.get(key, 0), key))][:50]

    def ai(self, scope, actor_id):
        events = select(TicketEvent.id).join(Ticket, Ticket.id == TicketEvent.ticket_id)
        event_scope = (*scope, *self.period(TicketEvent.at))
        answers = select(TicketAnswer.id).join(Ticket, Ticket.id == TicketAnswer.ticket_id)
        answer_scope = (*scope, TicketAnswer.origin == "ai", *self.period(TicketAnswer.created_at))
        reviews = select(AnswerReview.id).join(TicketAnswer).join(Ticket, Ticket.id == TicketAnswer.ticket_id)
        review_scope = (*scope, TicketAnswer.origin == "ai", *self.period(AnswerReview.created_at))
        if actor_id is not None:
            event_scope += (TicketEvent.actor_id == actor_id,)
            answer_scope += (TicketAnswer.requested_by == actor_id,)
            review_scope += (AnswerReview.reviewed_by == actor_id,)
        activity = self.breakdown(events, TicketEvent.kind, *event_scope,
                                  TicketEvent.kind.in_(PROCESSING_EVENTS), keys=PROCESSING_EVENTS)
        generation = self.breakdown(answers, TicketAnswer.generation_status, *answer_scope)
        decisions = self.breakdown(reviews, AnswerReview.decision, *review_scope,
                                   keys=("accepted", "corrected", "rejected"))
        reviewed = sum(decisions.values())
        no_proposal = self.db.scalar(events.with_only_columns(func.count(), maintain_column_froms=True).where(
            *event_scope, TicketEvent.kind == "processing_completed",
            TicketEvent.details["result"].as_string() == "abstained",
            TicketEvent.details["answer_id"].as_string().is_(None)))
        # A3 writes one event per failed attempt. Its third attempt terminates the run.
        exhausted = self.db.scalar(events.with_only_columns(func.count(), maintain_column_froms=True).where(
            *event_scope, TicketEvent.kind == "processing_failed",
            TicketEvent.details["attempt"].as_integer() == 3))
        return {"pipeline_events": activity, "generated": generation.get("generated", 0), **decisions,
                "abstentions": generation.get("abstained", 0) + no_proposal,
                "failed_attempts": activity["processing_failed"], "exhausted_runs": exhausted,
                "failed_proposals": generation.get("failed", 0),
                "reviewed": reviewed, "acceptance_rate": decisions["accepted"] / reviewed if reviewed else None}

    def platform(self):
        now = now_utc()
        subscriptions = select(Organization.id).outerjoin(Subscription)
        pro = Subscription.plan_code == "pro"
        live_pro = pro & (Subscription.ends_at > now)
        subscription_state = case(
            (Subscription.organization_id.is_(None), "missing"),
            (pro & (Subscription.ends_at <= now), "expired"),
            (live_pro & Subscription.cancel_at_end.is_(True), "cancel_at_end"), else_="active",
        )
        payments = select(SimulatedPayment.id)
        period = self.period(SimulatedPayment.created_at)
        amount = self.db.scalar(select(func.sum(SimulatedPayment.amount)).where(
            *period, SimulatedPayment.status == "success", SimulatedPayment.currency == "MAD"))
        sources = {
            "organizations_created": self.daily(select(Organization.id), Organization.created_at),
            "requests_received": self.daily(select(OrganizationRequest.id), OrganizationRequest.created_at),
            "tickets_received": self.daily(select(Ticket.id), Ticket.created_at),
            "simulated_transactions": self.daily(payments, SimulatedPayment.created_at),
        }
        def active_label(flag):
            return case((flag.is_(True), "active"), else_="inactive")
        return PlatformStatistics(
            window=self.window,
            organizations=self.breakdown(select(Organization.id), active_label(Organization.is_active),
                                         keys=("active", "inactive")),
            users=self.breakdown(select(User.id), active_label(User.is_active), keys=("active", "inactive")),
            memberships=self.breakdown(select(OrganizationMember.id).join(User), case(
                (OrganizationMember.is_active.is_(False) | User.is_active.is_(False), "inactive"),
                (OrganizationMember.quota_suspended.is_(True), "suspended"), else_="operational"),
                keys=("inactive", "suspended", "operational")),
            organization_requests=self.breakdown(select(OrganizationRequest.id), OrganizationRequest.status,
                *self.period(OrganizationRequest.created_at), keys=("pending", "approved", "rejected")),
            plans=self.breakdown(subscriptions, case((live_pro, "pro"),
                (Subscription.organization_id.is_(None), "missing"), else_="free"), keys=("free", "pro", "missing")),
            subscriptions=self.breakdown(subscriptions, subscription_state,
                                          keys=("active", "expired", "cancel_at_end", "missing")),
            subscription_expirations=self.db.scalar(select(func.count()).select_from(SubscriptionHistory).where(
                SubscriptionHistory.event == "expired", *self.period(SubscriptionHistory.period_end))),
            simulated_payments=self.breakdown(payments, SimulatedPayment.status, *period, keys=("success", "failed")),
            successful_simulated_amount_mad=amount if amount is not None else Decimal("0.00"),
            tickets=self.ticket_counts(()),
            operational_tickets=self.ticket_counts((Ticket.is_deleted.is_(False),), historical=False),
            archived_tickets=self.db.scalar(select(func.count()).select_from(Ticket).where(
                Ticket.is_deleted.is_(True), *self.period(Ticket.created_at))),
            timeline=[{"day": day, **{key: values.get(day, 0) for key, values in sources.items()}} for day in self.days()],
        )


def receipt_data(db, organization_id, actor_id, payment_id):
    service = SubscriptionService(db, organization_id)
    member = service.access(actor_id, owner=True)
    service.require_operational(member)
    payment = db.scalar(select(SimulatedPayment).where(
        SimulatedPayment.id == payment_id, SimulatedPayment.organization_id == organization_id,
        SimulatedPayment.status == "success", SimulatedPayment.mode == "academic"))
    if payment is None:
        raise problem("receipt_not_found", "Reçu introuvable.", 404)
    plan = db.scalar(select(SubscriptionHistory.new_plan).where(
        SubscriptionHistory.payment_id == payment.id, SubscriptionHistory.organization_id == organization_id,
        SubscriptionHistory.event.in_(("activated", "renewed")),
    ).order_by(SubscriptionHistory.id).limit(1))
    organization = db.get(Organization, organization_id)
    return {
        "reference": payment.reference, "organisation": organization.name,
        "abonnement": plan, "operation": payment.operation,
        "date UTC": utc(payment.confirmed_at or payment.created_at).isoformat(),
        "montant": format(payment.amount, ".2f"), "devise": payment.currency, "statut": "Réussi",
    }
