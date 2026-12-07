"""Subscription state and usage. A tenant row serializes all quota mutations."""

from calendar import monthrange
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.services.audit_service import record_audit
from app.services.notification_service import notify_roles
from app.models.knowledge import KnowledgeDocument
from app.models.organization import Organization
from app.models.organization_invitation import OrganizationInvitation
from app.models.organization_member import OrganizationMember
from app.models.subscription import (
    MonthlyUsage, Plan, SimulatedPayment, Subscription, SubscriptionHistory, SubscriptionNotification,
)
from app.models.user import User


def utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def next_month(value: datetime) -> datetime:
    year, month = divmod(value.year * 12 + value.month, 12)
    month += 1
    return value.replace(year=year, month=month, day=min(value.day, monthrange(year, month)[1]))


def problem(code: str, message: str, status: int = 409, **details):
    return HTTPException(status, {"code": code, "message": message, **details})


class SubscriptionService:
    def __init__(self, db: Session, organization_id: int, now: datetime | None = None):
        self.db = db
        self.organization_id = organization_id
        self.clock = utc(now) if now is not None else None

    def lock(self) -> Organization:
        org = self.db.get(Organization, self.organization_id, populate_existing=True, with_for_update=True)
        if org is None:
            raise problem("organization_not_found", "Organisation introuvable.", 404)
        return org

    def access(self, actor_id: int, *, owner: bool = False, detailed: bool = False, read_only=False):
        actor = self.db.get(User, actor_id, populate_existing=True)
        if actor is None or not actor.is_active or (owner and actor.is_platform_admin):
            raise problem("forbidden", "Accès refusé.", 403)
        statement = select(OrganizationMember).where(
            OrganizationMember.organization_id == self.organization_id,
            OrganizationMember.user_id == actor_id, OrganizationMember.is_active.is_(True),
        ).execution_options(populate_existing=True)
        privileged = actor.is_platform_admin and not owner
        if not privileged and self.db.scalar(statement) is None:
            raise problem("organization_not_found", "Organisation introuvable.", 404)

        org = self.db.get(Organization, self.organization_id) if read_only else self.lock()
        if org is None:
            raise problem("organization_not_found", "Organisation introuvable.", 404)
        membership = self.db.scalar(statement)
        actor = self.db.get(User, actor_id, populate_existing=True)
        if actor is None or not actor.is_active:
            raise problem("forbidden", "Accès refusé.", 403)
        if privileged and actor.is_platform_admin:
            return membership
        if not org.is_active or membership is None or (
            (owner or detailed) and membership.role != "owner"
        ):
            raise problem("forbidden", "Accès refusé.", 403)
        return membership

    def record(self, event: str, old: str | None, new: str, now: datetime,
               actor_id: int | None = None, payment_id: int | None = None,
               period_end: datetime | None = None) -> SubscriptionHistory:
        history = SubscriptionHistory(
            organization_id=self.organization_id, event=event, old_plan=old, new_plan=new,
            actor_id=actor_id, payment_id=payment_id, occurred_at=now, period_end=period_end,
        )
        self.db.add(history)
        if event in {"activated", "renewed", "expired", "canceled", "resumed"}:
            self.db.flush()
            record_audit(self.db, f"subscription_{event}", self.organization_id, actor_id=actor_id,
                         organization_id=self.organization_id, source=("subscription_history", history.id),
                         details={"plan": new})
        return history

    def initialize(self, now: datetime) -> Subscription:
        subscription = Subscription(
            organization_id=self.organization_id, plan_code="free",
            starts_at=now, ends_at=None, cancel_at_end=False,
        )
        self.db.add(subscription)
        self.db.flush()
        self.record("initial_free", None, "free", now)
        self.db.flush()
        return subscription

    def effective(self, *, preserve_suspensions=False, redistribute_tickets=True) -> tuple[Subscription, Plan, datetime]:
        org = self.lock()
        now = self.clock or now_utc()
        subscription = self.db.get(Subscription, org.id, populate_existing=True)
        if subscription is None:
            subscription = self.initialize(now)
        if subscription.plan_code == "pro" and utc(subscription.ends_at) <= now:
            end = utc(subscription.ends_at)
            subscription.plan_code = "free"
            subscription.starts_at = end
            subscription.ends_at = None
            subscription.cancel_at_end = False
            free = self.db.get(Plan, "free")
            self.reconcile(subscription, free, preserve_suspensions=preserve_suspensions,
                           redistribute_tickets=redistribute_tickets)
            self.record("expired", "pro", "free", now, period_end=end)
            self.record("returned_to_free", "pro", "free", now, period_end=end)
            usage = self.usage(free, now)
            excess = ", ".join(usage["required_actions"]) or "aucune"
            for resource in ("agents", "admins", "documents"):
                stats = usage[resource]
                self.notify_quota(resource, stats["operational"] + stats["suspended"], stats["limit"], free.code, now)
            self.notify_quota("tickets", usage["tickets"]["used"], free.tickets, free.code, now)
            self.cancel_reminders()
            self.notify("expired", end.isoformat(), now, "Retour à Free",
                        f"{org.name} est repassée à Free. Limites : {free.tickets} tickets/mois, "
                        f"{free.documents} documents, {free.admins} Admin et {free.agents} Agent. "
                        f"Actions de régularisation : {excess}.")
            self.db.flush()
        plan = self.db.get(Plan, subscription.plan_code)
        return subscription, plan, now

    def project(self):
        """Compute plan state without initializing, expiring, flushing or notifying."""
        row = self.db.get(Subscription, self.organization_id)
        now = self.clock or now_utc()
        if row is not None and (row.plan_code != "pro" or utc(row.ends_at) > now):
            return row, self.db.get(Plan, row.plan_code), now
        org = self.db.get(Organization, self.organization_id)
        if org is None:
            raise problem("organization_not_found", "Organisation introuvable.", 404)
        plan = self.db.get(Plan, "free")
        flags = {}
        for key, query, maximum in (
            ("admin", self.members("admin"), plan.admins),
            ("agent", self.members("member"), plan.agents),
            ("document", self.documents(), plan.documents),
        ):
            count = self.db.scalar(query.with_only_columns(func.count(), maintain_column_froms=True))
            flags[f"{key}_selection_required"] = count > maximum
        projection = Subscription(organization_id=org.id, plan_code="free",
                                  starts_at=utc(row.ends_at) if row else utc(org.created_at),
                                  ends_at=None, cancel_at_end=False, **flags)
        return projection, plan, now

    @staticmethod
    def projected_suspended(member, projection):
        return member.quota_suspended or (
            (member.role == "admin" and projection.admin_selection_required)
            or (member.role == "member" and projection.agent_selection_required)
        )

    def require_projected_operational(self, member, projection=None):
        org = self.db.get(Organization, self.organization_id)
        if org is None or not org.is_active:
            raise problem("organization_inactive", "Organisation inactive.", 403)
        projection = projection if projection is not None else self.project()[0]
        if not member.is_active or self.projected_suspended(member, projection):
            raise problem("membership_suspended", "Adhésion suspendue ou inactive.", 403)

    def members(self, role: str):
        return select(OrganizationMember).join(User, User.id == OrganizationMember.user_id).where(
            OrganizationMember.organization_id == self.organization_id,
            OrganizationMember.role == role, OrganizationMember.is_active.is_(True),
            User.is_active.is_(True),
        ).execution_options(populate_existing=True)

    def documents(self):
        return select(KnowledgeDocument).where(
            KnowledgeDocument.organization_id == self.organization_id, KnowledgeDocument.is_active.is_(True),
        ).execution_options(populate_existing=True)

    def reconcile(self, subscription: Subscription, plan: Plan, *, preserve_suspensions=False,
                  redistribute_tickets=True) -> None:
        for role, limit in (("admin", plan.admins), ("member", plan.agents)):
            members = list(self.db.scalars(self.members(role)))
            suspended = len(members) > limit
            flag = "admin_selection_required" if role == "admin" else "agent_selection_required"
            setattr(subscription, flag, suspended)
            for member in members:
                member.quota_suspended = suspended or (preserve_suspensions and member.quota_suspended)
        documents = list(self.db.scalars(self.documents()))
        subscription.document_selection_required = len(documents) > plan.documents
        for document in documents:
            self.suspend_document(document, subscription.document_selection_required
                                  or (preserve_suspensions and document.quota_suspended))
        self.db.flush()
        if redistribute_tickets:
            from app.services.ticket_workflow_service import redistribute
            redistribute(self.db, self.organization_id)

    @staticmethod
    def suspend_document(document: KnowledgeDocument, suspended: bool) -> None:
        document.quota_suspended = suspended
        if suspended and document.status == "processing":
            document.status = "pending"
            document.processing_token = None

    def select_resources(self, actor_id: int, category: str, ids: list[int]) -> None:
        self.access(actor_id, owner=True)
        subscription, plan, _ = self.effective()
        if category == "documents":
            resources = list(self.db.scalars(self.documents()))
            limit = plan.documents
        else:
            resources = list(self.db.scalars(self.members(category)))
            limit = plan.admins if category == "admin" else plan.agents
        selected = set(ids)
        if len(selected) != len(ids) or len(selected) > limit or not selected <= {r.id for r in resources}:
            code = "invalid_document_selection" if category == "documents" else "invalid_member_selection"
            raise problem(code, "Sélection invalide pour cette organisation.", 422, limit=limit)
        # Release old places before claiming replacements; PostgreSQL also checks each row.
        for resource in resources:
            if resource.id not in selected:
                if category == "documents":
                    self.suspend_document(resource, True)
                else:
                    resource.quota_suspended = True
        self.db.flush()
        for resource in resources:
            if resource.id in selected:
                resource.quota_suspended = False
        flag = {"documents": "document_selection_required", "admin": "admin_selection_required",
                "member": "agent_selection_required"}[category]
        setattr(subscription, flag, False)
        self.db.flush()
        record_audit(self.db, "subscription_compliance_changed", self.organization_id, actor_id=actor_id,
                     organization_id=self.organization_id, details={"category": category})
        from app.services.ticket_workflow_service import redistribute
        redistribute(self.db, self.organization_id)

    def check_member(self, role: str, excluded_id: int | None = None, *, invitation=False,
                     invitation_id: int | None = None) -> None:
        subscription, plan, now = self.effective()
        limit = plan.admins if role == "admin" else plan.agents
        eligible = [m for m in self.db.scalars(self.members(role)) if m.id != excluded_id]
        operational = sum(not m.quota_suspended for m in eligible)
        flag = "admin_selection_required" if role == "admin" else "agent_selection_required"
        if getattr(subscription, flag):
            raise problem("compliance_required", "L’Owner doit régulariser cette catégorie.", resource=role)
        if invitation:
            pending = select(func.count()).select_from(OrganizationInvitation).where(
                OrganizationInvitation.organization_id == self.organization_id,
                OrganizationInvitation.role == role, OrganizationInvitation.status == "pending",
                OrganizationInvitation.expires_at > now,
            )
            if invitation_id is not None:
                pending = pending.where(OrganizationInvitation.id != invitation_id)
            operational += self.db.scalar(pending)
        if operational >= limit:
            code = "admin_quota_reached" if role == "admin" else "agent_quota_reached"
            raise problem(code, "Quota de membres atteint.", limit=limit)

    def check_document(self) -> None:
        subscription, plan, _ = self.effective()
        docs = list(self.db.scalars(self.documents()))
        operational = sum(not doc.quota_suspended for doc in docs)
        if subscription.document_selection_required:
            raise problem("compliance_required", "L’Owner doit sélectionner les documents opérationnels.")
        if operational >= plan.documents:
            raise problem("document_quota_reached", "Quota documentaire atteint.", limit=plan.documents)

    def require_operational(self, membership: OrganizationMember) -> None:
        self.effective()
        self.db.refresh(membership)
        if not self.db.get(Organization, self.organization_id).is_active:
            raise problem("organization_inactive", "Organisation inactive.", 403)
        if not membership.is_active or membership.quota_suspended:
            raise problem("membership_suspended", "Adhésion suspendue ou inactive.", 403)

    def ticket_usage(self, now: datetime) -> MonthlyUsage | None:
        return self.db.get(MonthlyUsage, (self.organization_id, now.date().replace(day=1)))

    def consume_ticket(self) -> datetime:
        _, plan, now = self.effective()
        usage = self.ticket_usage(now)
        if usage is None:
            usage = MonthlyUsage(organization_id=self.organization_id,
                                 month=now.date().replace(day=1), tickets=0)
            self.db.add(usage)
        if usage.tickets >= plan.tickets:
            raise problem("ticket_quota_reached", "Quota mensuel de tickets atteint.", limit=plan.tickets)
        usage.tickets += 1
        self.notify_quota("tickets", usage.tickets, plan.tickets, plan.code, now)
        return now

    def notify_quota(self, resource, used, limit, plan, at):
        if limit <= 0 or used * 100 < limit * 80:
            return
        month = at.strftime("%Y-%m")
        for threshold in (80, 100):
            if used * 100 >= limit * threshold:
                notify_roles(self.db, f"quota:{self.organization_id}:{plan}:{resource}:{month}:{threshold}",
                             "quota_threshold", self.organization_id, ("owner",),
                             data={"resource": resource, "used": used, "limit": limit, "threshold": threshold})

    def alert_resource_quota(self, resource):
        _, plan, at = self.effective()
        key = {"admin": "admins", "member": "agents", "documents": "documents"}.get(resource)
        if key is None:
            return
        statement = self.documents() if resource == "documents" else self.members(resource)
        used = self.db.scalar(statement.with_only_columns(func.count(), maintain_column_froms=True))
        self.notify_quota(key, used, getattr(plan, key), plan.code, at)

    def usage(self, plan: Plan, now: datetime, *, projection=None) -> dict:
        usage = self.ticket_usage(now)
        tickets = usage.tickets if usage else 0
        result = {"tickets": {"limit": plan.tickets, "used": tickets,
                              "remaining": max(0, plan.tickets - tickets),
                              "over_limit": tickets > plan.tickets,
                              "reset_at": next_month(now.replace(day=1, hour=0, minute=0, second=0, microsecond=0))}}
        subscription = projection if projection is not None else self.db.get(Subscription, self.organization_id)
        required = []
        for name, statement, limit, column in (
            ("admins", self.members("admin"), plan.admins, OrganizationMember.quota_suspended),
            ("agents", self.members("member"), plan.agents, OrganizationMember.quota_suspended),
            ("documents", self.documents(), plan.documents, KnowledgeDocument.quota_suspended),
        ):
            total, suspended = self.db.execute(statement.with_only_columns(
                func.count(), func.count().filter(column.is_(True)), maintain_column_froms=True,
            )).one()
            flag = {"admins": "admin_selection_required", "agents": "agent_selection_required",
                    "documents": "document_selection_required"}[name]
            if getattr(subscription, flag):
                required.append(name)
                suspended = total
            result[name] = {"limit": limit, "operational": total - suspended,
                            "suspended": suspended, "over_limit": total > limit}
        result["required_actions"] = required
        return result

    def cancel_reminders(self) -> None:
        self.db.execute(update(SubscriptionNotification).where(
            SubscriptionNotification.organization_id == self.organization_id,
            SubscriptionNotification.event == "reminder", SubscriptionNotification.sent_at.is_(None),
        ).values(canceled=True))

    def notify(self, event: str, identity: str, due_at: datetime, subject: str, body: str,
               *, in_app: bool = True) -> None:
        key = f"{self.organization_id}:{event}:{identity}"
        if in_app and event != "reminder":
            notify_roles(self.db, f"subscription:{key}", f"subscription_{event}", self.organization_id,
                         ("owner",), data={"event": event})
        self.db.add(SubscriptionNotification(
            organization_id=self.organization_id, key=key,
            event=event, due_at=due_at, subject=subject, body=body,
        ))

    def can_renew(self, plan_code: str) -> bool:
        return plan_code == "pro" or self.db.scalar(
            select(SubscriptionHistory.id).where(
                SubscriptionHistory.organization_id == self.organization_id,
                SubscriptionHistory.new_plan == "pro",
            ).limit(1)
        ) is not None

    def pay(self, actor_id: int, operation: str, status: str, key: str) -> SimulatedPayment:
        self.access(actor_id, owner=True)
        previous = self.db.scalar(select(SimulatedPayment).where(
            SimulatedPayment.organization_id == self.organization_id,
            SimulatedPayment.idempotency_key == key,
        ))
        if previous is not None:
            if (previous.operation, previous.status, previous.actor_id) != (operation, status, actor_id):
                raise problem("idempotency_conflict", "Clé d’idempotence déjà utilisée.")
            return previous
        subscription, _, now = self.effective()
        if operation == "upgrade" and subscription.plan_code == "pro":
            raise problem("already_pro", "L’organisation dispose déjà de Pro.")
        if operation == "renew" and not self.can_renew(subscription.plan_code):
            raise problem("invalid_renewal", "Aucune période Pro à renouveler.")
        plan = self.db.get(Plan, "pro")
        payment = SimulatedPayment(
            organization_id=self.organization_id, actor_id=actor_id, operation=operation,
            status=status, amount=plan.price, currency=plan.currency, reference=str(uuid4()),
            idempotency_key=key, confirmed_at=now if status == "success" else None,
        )
        self.db.add(payment)
        self.db.flush()
        record_audit(self.db, f"payment_{status}", payment.id, actor_id=actor_id,
                     organization_id=self.organization_id, source=("simulated_payment", payment.id))
        notify_roles(self.db, f"payment:{payment.id}", f"payment_{status}", self.organization_id,
                     ("owner",), data={"payment_id": payment.id, "simulated": True, "reference": payment.reference})
        if status == "failed":
            self.notify("payment_failed", payment.reference, now, "Paiement simulé échoué",
                        f"Le paiement simulé a échoué. Référence : {payment.reference}.", in_app=False)
            return payment
        old = subscription.plan_code
        start = utc(subscription.ends_at) if old == "pro" else now
        end = next_month(start)
        if old == "free":
            subscription.starts_at = now
            subscription.plan_code = "pro"
        subscription.ends_at = end
        if old == "free":
            self.db.flush()
            self.reconcile(subscription, plan)
        subscription.cancel_at_end = False
        event = "renewed" if operation == "renew" else "activated"
        self.record(event, old, "pro", now, actor_id, payment.id, end)
        org = self.db.get(Organization, self.organization_id)
        self.cancel_reminders()
        self.notify(event, payment.reference, now, "Abonnement Pro",
                    f"{org.name} : période Pro du {subscription.starts_at} au {end}. "
                    f"Montant fictif : {plan.price} {plan.currency}. Référence simulée : {payment.reference}.")
        self.notify("reminder", end.isoformat(), end - timedelta(days=3), "Échéance de Pro",
                    f"{org.name} : Pro expire le {end}. Renouvellement manuel. "
                    "À échéance, les quotas Free s’appliquent et peuvent exiger une sélection des ressources.")
        return payment

    def cancellation(self, actor_id: int, value: bool) -> Subscription:
        self.access(actor_id, owner=True)
        subscription, _, now = self.effective()
        if subscription.plan_code != "pro":
            raise problem("invalid_cancellation", "Une période Pro active est requise.")
        if subscription.cancel_at_end != value:
            subscription.cancel_at_end = value
            event = "canceled" if value else "resumed"
            history = self.record(event, "pro", "pro", now, actor_id, period_end=subscription.ends_at)
            notify_roles(self.db, f"subscription-history:{history.id}", f"subscription_{event}",
                         self.organization_id, ("owner",), data={"event": event})
        return subscription
