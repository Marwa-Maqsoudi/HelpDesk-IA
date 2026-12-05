"""Bounded A6 probes. This module runs in a disposable collector subprocess."""
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import timedelta
import json
import os
from pathlib import Path
import smtplib
from time import monotonic
from urllib.parse import urlsplit

import httpx
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.database import engine
from app.models.administration import MonitoringHeartbeat, MonitoringSnapshot
from app.models.knowledge import KnowledgeDocument
from app.models.notification import MailDispatch
from app.models.public_portal import PortalMail
from app.models.subscription import SubscriptionNotification
from app.models.ticket_workflow import TicketNotice, TicketProcessing
from app.services.monitoring_state import interval, network_timeout, observation, persist_snapshot, setting, ttl
from app.services.subscription_service import now_utc, utc


ADVISORY_KEY = 0x48444136
CLASSIFICATION_MANIFEST_MAX_BYTES = 1024 * 1024
MAINTENANCE_KEYS = ("expire_subscriptions", "poll_ticket_processing", "poll_subscription_mail",
                    "poll_portal_mail", "poll_ticket_notices", "poll_mail_dispatches")


def monitoring_engine():
    idle_timeout_ms = (budget() + 5) * 1000
    args = {
        "connect_timeout": network_timeout(),
        "options": f"-c statement_timeout=1500 -c lock_timeout=1000 "
                   f"-c idle_in_transaction_session_timeout={idle_timeout_ms}",
    }
    return create_engine(engine.url, connect_args=args, poolclass=NullPool, hide_parameters=True)


def budget():
    return setting("MONITOR_BUDGET_SECONDS", 12, 5, 25)


def unavailable():
    return observation("unavailable", "unreachable")


def probe_url(value):
    if any(char.isspace() for char in value) or "\\" in value:
        raise ValueError("Invalid origin")
    parsed = urlsplit(value)
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname or "@" in parsed.netloc
        or parsed.path not in {"", "/"} or parsed.query or parsed.fragment or parsed.port == 0):
        raise ValueError("Invalid origin")
    return value.rstrip("/")


def fetch_json(origin, path):
    with httpx.Client(timeout=network_timeout(), trust_env=False, follow_redirects=False) as client:
        with client.stream("GET", f"{probe_url(origin)}{path}") as response:
            response.raise_for_status()
            body = bytearray()
            for chunk in response.iter_bytes():
                body.extend(chunk)
                if len(body) > 262144:
                    raise ValueError("Oversize response")
    return json.loads(body)


def fastapi():
    origin = os.getenv("MONITOR_API_ORIGIN")
    if not origin:
        return {"fastapi": observation("unknown", "not_configured")}
    try:
        healthy = fetch_json(origin, "/health").get("status") == "ok"
    except Exception:
        return {"fastapi": unavailable()}
    return {"fastapi": observation("available" if healthy else "degraded", "ok" if healthy else "missing")}


def ollama():
    origin = os.getenv("OLLAMA_URL")
    if not origin:
        return observation("unknown", "not_configured")
    try:
        parsed = urlsplit(probe_url(origin))
        if parsed.hostname not in {"localhost", "127.0.0.1", "::1", "host.docker.internal"}:
            return observation("unknown", "not_configured")
        model = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")
        names = {item.get("name") or item.get("model") for item in fetch_json(origin, "/api/tags")["models"]}
        return observation("available" if model in names else "degraded", "ok" if model in names else "model_missing")
    except Exception:
        return unavailable()


def smtp():
    try:
        with smtplib.SMTP(os.getenv("SMTP_HOST", "localhost"), int(os.getenv("SMTP_PORT", "1025")),
                          timeout=network_timeout()) as client:
            code, _ = client.ehlo()
        return {"smtp": observation("available", "ok") if code == 250 else observation("degraded", "missing")}
    except Exception:
        return {"smtp": unavailable()}


def redis_and_rq():
    from redis import Redis
    from rq import Queue, Worker
    from rq.defaults import DEFAULT_WORKER_TTL
    from rq.job import Job
    from rq.utils import as_text, utcparse

    result = {}
    unknown = observation("unknown", "dependency")
    try:
        with Redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0"),
                            socket_connect_timeout=network_timeout(), socket_timeout=network_timeout()) as client:
            started = monotonic()
            client.ping()
            result["redis"] = observation("available", "ok", latency_ms=round((monotonic() - started) * 1000))
            for name, key in (("knowledge", "rq_knowledge"), ("ticket-ai", "rq_ticket_ai")):
                try:
                    now = now_utc()
                    queue = Queue(name, connection=client)
                    keys = Worker.all_keys(queue=queue)[:200]
                    # Worker.all() can clean stale Redis keys. Observe only the heartbeat field.
                    with client.pipeline(transaction=False) as pipe:
                        for worker_key in keys:
                            pipe.hget(worker_key, "last_heartbeat")
                        timestamps = pipe.execute()
                    tolerance = timedelta(seconds=max(ttl(), DEFAULT_WORKER_TTL + 60))
                    recent = sum(now - utc(utcparse(as_text(value))) < tolerance
                                 for value in timestamps if value)
                    queued = queue.count
                    ids = queue.get_job_ids(length=1)
                    enqueued = client.hget(Job.key_for(ids[0]), "enqueued_at") if ids else None
                    oldest = utcparse(as_text(enqueued)) if enqueued else None
                    age = max(0, int((now - utc(oldest)).total_seconds())) if oldest else 0
                    code = "no_worker" if not recent else "backlog" if age > ttl() else "ok"
                    result[key] = observation("available" if code == "ok" else "degraded", code,
                                              counts={"workers": recent, "queued": queued, "oldest_seconds": age})
                except Exception:
                    result[key] = unknown
    except Exception:
        result["redis"] = unavailable()
    return {"rq_knowledge": unknown, "rq_ticket_ai": unknown, **result}


def relational(sessions):
    result = {}
    with sessions() as db:
        started = monotonic()
        db.execute(text("SELECT 1"))
        result["postgresql"] = observation("available", "ok", latency_ms=round((monotonic() - started) * 1000))
        version = db.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
        if version is None:
            result["pgvector"] = observation("degraded", "missing")
        else:
            parts = version.split(".")
            counts = {key: int(value) for key, value in zip(("major", "minor", "patch"), parts) if value.isdecimal()}
            result["pgvector"] = observation("available", "ok", counts=counts)
        result.update(heartbeats(db))
    return result


def heartbeats(db):
    now = now_utc()
    rows = {row.key: row for row in db.scalars(select(MonitoringHeartbeat))}
    result = {}
    worker = rows.get("worker_artifacts")
    for key in ("minilm", "classifiers", "ollama"):
        if worker is None or now - utc(worker.checked_at) >= timedelta(seconds=ttl()):
            result[key] = observation("unknown", "not_observed" if worker is None else "stale")
        else:
            result[key] = worker.data.get(key, observation("unknown", "not_observed"))
    loops = [rows.get(key) for key in MAINTENANCE_KEYS]
    healthy = sum(row is not None and row.succeeded_at is not None
                  and now - utc(row.succeeded_at) < timedelta(seconds=max(
                      ttl(), setting("SUBSCRIPTION_POLL_SECONDS", 60, 10, 1800) * 2,
                  )) and row.checked_at == row.succeeded_at for row in loops)
    if not any(loops):
        state, code = "unknown", "not_observed"
    elif healthy == len(loops):
        state, code = "available", "ok"
    else:
        state, code = "degraded", "loop_failed"
    result["maintenance"] = observation(state, code, counts={"loops": len(loops), "healthy_loops": healthy})
    return result


def queue_metrics(sessions):
    now = now_utc()
    due, exhausted, oldest, terminal = 0, 0, 0, 0
    with sessions() as db:
        for model, pending, terminal_filter in (
            (PortalMail, (PortalMail.nonce.is_not(None), PortalMail.expires_at > now), PortalMail.attempts >= 5),
            (TicketNotice, (TicketNotice.audience == "client",), (TicketNotice.attempts >= 5) & (TicketNotice.audience == "client")),
            (SubscriptionNotification, (SubscriptionNotification.canceled.is_(False),), SubscriptionNotification.attempts >= 5),
            (MailDispatch, (MailDispatch.discarded_at.is_(None),), MailDispatch.attempts >= 5),
        ):
            count, at = db.execute(select(func.count(), func.min(model.due_at)).where(
                model.sent_at.is_(None), model.attempts < 5, model.due_at <= now, *pending)).one()
            due += count
            if at:
                oldest = max(oldest, int((now - utc(at)).total_seconds()))
            ended = db.scalar(select(func.count()).select_from(model).where(
                model.sent_at.is_(None), terminal_filter, model.due_at >= now - timedelta(days=1)))
            if model is TicketNotice:
                terminal += ended  # A3 also uses the terminal sentinel for ineligible recipients.
            else:
                exhausted += ended
        failed = db.scalar(select(func.count()).select_from(TicketProcessing).where(TicketProcessing.state == "failed"))
        failed += db.scalar(select(func.count()).select_from(KnowledgeDocument).where(
            KnowledgeDocument.is_active.is_(True), KnowledgeDocument.status == "failed"))
        expired = db.scalar(select(func.count()).select_from(TicketProcessing).where(TicketProcessing.lease_until <= now))
        ready, oldest_job = db.execute(select(func.count(), func.min(TicketProcessing.due_at)).where(
            TicketProcessing.state == "queued", TicketProcessing.due_at <= now)).one()
        age = max(0, int((now - utc(oldest_job)).total_seconds())) if oldest_job else 0
    return {
        "email_queues": observation("degraded" if oldest > ttl() or exhausted else "available",
                                    "backlog" if oldest > ttl() or exhausted else "ok",
                                    counts={"due": due, "exhausted": exhausted, "terminal": terminal, "oldest_seconds": oldest}),
        "processing": observation("degraded" if expired or age > ttl() else "available",
                                  "backlog" if expired or age > ttl() else "ok",
                                  counts={"failed": failed, "expired_leases": expired, "due": ready, "oldest_seconds": age}),
    }


def artifacts():
    mini = Path(os.getenv("EMBEDDING_MODEL_DIR", "data/models/minilm"))
    classifier = Path(os.getenv("CLASSIFICATION_MODEL_DIR", "data/models/classification"))

    def readable(path):
        try:
            with path.open("rb") as file:
                return bool(file.read(1))
        except OSError:
            return False

    mini_ok = all(readable(mini / name) for name in ("modules.json", "config.json", "tokenizer.json")) and any(
        readable(mini / name) for name in ("model.safetensors", "pytorch_model.bin"))
    ml_ok = all(readable(classifier / name) for name in ("category.joblib", "intent.joblib"))
    try:
        with (classifier / "manifest.json").open("rb") as file:
            raw_manifest = file.read(CLASSIFICATION_MANIFEST_MAX_BYTES + 1)
        if len(raw_manifest) > CLASSIFICATION_MANIFEST_MAX_BYTES:
            ml_ok = False
        else:
            manifest = json.loads(raw_manifest)
            ml_ok = (ml_ok and isinstance(manifest, dict) and isinstance(manifest.get("version"), str)
                     and isinstance(manifest.get("scikit_learn"), str))
    except (OSError, ValueError, RecursionError):
        ml_ok = False
    return {key: observation("available" if ok else "degraded", "artifacts_present" if ok else "artifacts_invalid")
            for key, ok in (("minilm", mini_ok), ("classifiers", ml_ok))}


def claim(db, at):
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": ADVISORY_KEY}):
        return False
    snapshot = db.get(MonitoringSnapshot, 1)
    return snapshot is None or at - utc(snapshot.generated_at) >= timedelta(seconds=interval())


def collect(sessions):
    at = now_utc()
    with sessions.begin() as db:
        if not claim(db, at):
            return
        executor = ThreadPoolExecutor(max_workers=4)
        futures = {
            executor.submit(fastapi): ("fastapi",),
            executor.submit(smtp): ("smtp",),
            executor.submit(redis_and_rq): ("redis", "rq_knowledge", "rq_ticket_ai"),
            executor.submit(relational, sessions): ("postgresql", "pgvector", "maintenance"),
            executor.submit(queue_metrics, sessions): ("email_queues", "processing"),
        }
        result = {}
        try:
            completed, _ = wait(futures, timeout=max(1, budget() - 4))
            for future in completed:
                try:
                    result.update(future.result())
                except Exception:
                    if "postgresql" in futures[future]:
                        result["postgresql"] = unavailable()
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        if result.get("smtp", {}).get("state") == "unavailable" and "email_queues" in result:
            result["email_queues"].update(state="unknown", code="dependency")
        if ("processing" in result and (result.get("redis", {}).get("state") == "unavailable"
            or result.get("rq_ticket_ai", {}).get("state") == "degraded")):
            result["processing"].update(state="unknown", code="dependency")
        persist_snapshot(db, result, now_utc())


if __name__ == "__main__":
    probe_engine = monitoring_engine()
    try:
        collect(sessionmaker(bind=probe_engine))
    finally:
        probe_engine.dispose()
