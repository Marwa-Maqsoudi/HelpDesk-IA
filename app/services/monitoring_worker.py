"""Run the locally configured RQ worker and report its runtime-side artifacts."""
import logging
import os
import signal
import subprocess
from time import sleep

from sqlalchemy.orm import sessionmaker

from app.services.monitoring_probe import artifacts, monitoring_engine, ollama
from app.services.monitoring_state import heartbeat, interval


logger = logging.getLogger(__name__)


def run():
    engine = monitoring_engine()
    sessions = sessionmaker(bind=engine)
    worker = subprocess.Popen(["rq", "worker", "--url", os.environ["REDIS_URL"], "knowledge", "ticket-ai"])
    try:
        while worker.poll() is None:
            try:
                heartbeat(sessions, "worker_artifacts", data={**artifacts(), "ollama": ollama()})
            except Exception:
                logger.warning("Signal des artefacts indisponible.")
            # Poll the process regularly so shutdown does not wait for a full interval.
            for _ in range(interval()):
                if worker.poll() is not None:
                    break
                sleep(1)
        return worker.returncode
    finally:
        if worker.poll() is None:
            worker.terminate()
            try:
                worker.wait(timeout=10)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait()
        engine.dispose()


def stop(_signal, _frame):
    raise SystemExit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)
    raise SystemExit(run())
