"""Shared, expurgated snapshots and transactional incident transitions."""
import os
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models.administration import MonitoringHeartbeat, MonitoringIncident, MonitoringSnapshot
from app.services.notification_service import notify_platform
from app.services.subscription_service import now_utc, utc


KEYS = ("fastapi", "postgresql", "pgvector", "redis", "rq_knowledge", "rq_ticket_ai",
        "minilm", "classifiers", "ollama", "smtp", "maintenance", "email_queues", "processing")
STATES = {"available", "degraded", "unavailable", "unknown"}
CODES = {"ok", "unreachable", "missing", "dependency", "stale", "not_observed", "not_configured",
         "backlog", "no_worker", "artifacts_present", "artifacts_invalid", "model_missing", "loop_failed"}
COUNT_KEYS = {"workers", "queued", "oldest_seconds", "due", "failed", "exhausted", "terminal", "expired_leases",
              "loops", "healthy_loops", "major", "minor", "patch"}


def setting(name, default, low, high):
    try:
        return min(high, max(low, int(os.getenv(name, str(default)))))
    except ValueError:
        return default


def interval():
    return setting("MONITOR_INTERVAL_SECONDS", 30, 10, 600)


def ttl():
    return setting("MONITOR_STALE_SECONDS", 90, 20, 1800)


def network_timeout():
    return setting("MONITOR_TIMEOUT_SECONDS", 2, 1, 2)


def observation(state, code, *, counts=None, latency_ms=None):
    result = {"state": state, "code": code, "checked_at": now_utc().isoformat(), "counts": counts or {}}
    if latency_ms is not None:
        result["latency_ms"] = latency_ms
    return result


def heartbeat(sessions, key, *, ok=True, data=None):
    at = now_utc()
    with sessions.begin() as db:
        insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
        table = MonitoringHeartbeat.__table__
        row = insert(table).values(key=key, checked_at=at, succeeded_at=at if ok else None, data=data or {})
        db.execute(row.on_conflict_do_update(index_elements=[table.c.key], set_={
            "checked_at": row.excluded.checked_at,
            "succeeded_at": func.coalesce(row.excluded.succeeded_at, table.c.succeeded_at),
            "data": row.excluded.data,
        }, where=table.c.checked_at <= row.excluded.checked_at))


def component_view(key, data, generated_at, stale=False):
    if not isinstance(data, dict):
        data = {}
    state, code = data.get("state"), data.get("code")
    if state not in STATES or code not in CODES:
        state, code = "unknown", "not_observed"
    if stale:
        state, code = "unknown", "stale"
    counts = data.get("counts")
    try:
        at = utc(datetime.fromisoformat(data.get("checked_at", ""))).isoformat()
    except (ValueError, TypeError, OverflowError):
        at = generated_at if isinstance(generated_at, str) else generated_at.isoformat()
    return {"key": key, "state": state, "code": code,
            "checked_at": at,
            "latency_ms": data.get("latency_ms") if type(data.get("latency_ms")) is int else None,
            "counts": {k: v for k, v in counts.items() if k in COUNT_KEYS and type(v) is int and v >= 0}
                      if isinstance(counts, dict) else {}}


def snapshot_view(snapshot, now):
    generated_at = utc(snapshot.generated_at)
    stale = now - generated_at >= timedelta(seconds=ttl())
    return {"generated_at": generated_at, "stale": stale,
            "components": [component_view(key, snapshot.components.get(key), generated_at, stale) for key in KEYS]}


def update_incident(db, key, data, at):
    state, code = data["state"], data["code"]
    # Artifact presence is a signal, not an incident for the unobserved inference capacity.
    row = db.scalar(select(MonitoringIncident).where(MonitoringIncident.component == key,
        MonitoringIncident.resolved_at.is_(None)).order_by(MonitoringIncident.id.desc()).limit(1))
    if state in {"degraded", "unavailable"}:
        if row is None:
            row = MonitoringIncident(component=key, code=code, consecutive_bad=1, consecutive_good=0)
            db.add(row)
        else:
            row.consecutive_bad = row.consecutive_bad + 1 if row.code == code else 1
            row.code, row.consecutive_good = code, 0
        if row.consecutive_bad == 3 and row.opened_at is None:
            row.opened_at = at
            db.flush()
            notify_platform(db, f"incident:{row.id}:opened", "monitoring_incident_opened",
                            data={"incident_id": row.id, "component": key, "code": code})
    elif row is not None:
        row.consecutive_bad = 0
        row.consecutive_good = row.consecutive_good + 1 if state == "available" else 0
        if row.opened_at is not None and row.consecutive_good == 2:
            row.resolved_at = at
            notify_platform(db, f"incident:{row.id}:resolved", "monitoring_incident_resolved",
                            data={"incident_id": row.id, "component": key})


def persist_snapshot(db, components, at):
    snapshot = db.get(MonitoringSnapshot, 1)
    safe = {key: component_view(key, components.get(key), at.isoformat()) for key in KEYS}
    for key, data in safe.items():
        update_incident(db, key, data, at)
    if snapshot is None:
        db.add(MonitoringSnapshot(id=1, generated_at=at, components=safe))
    else:
        snapshot.generated_at, snapshot.components = at, safe
