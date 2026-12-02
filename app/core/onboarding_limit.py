"""Bound attempts on public onboarding endpoints within an API process."""

from collections import OrderedDict
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request


class OnboardingAttemptLimit:
    def __init__(self, attempts: int, window_seconds: int = 60):
        self.attempts = attempts
        self.window_seconds = window_seconds
        self._clients: OrderedDict[str, tuple[float, int]] = OrderedDict()
        self._lock = Lock()

    def check(self, request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        with self._lock:
            now = monotonic()
            while self._clients:
                first_client = next(iter(self._clients))
                if self._clients[first_client][0] > now:
                    break
                del self._clients[first_client]

            entry = self._clients.get(client)
            if entry is None:
                if len(self._clients) >= 10_000:
                    raise HTTPException(status_code=503, detail="Réessayez dans un instant.")
                entry = (now + self.window_seconds, 0)

            deadline, count = entry
            if count >= self.attempts:
                raise HTTPException(
                    status_code=429,
                    detail="Trop de tentatives.",
                    headers={"Retry-After": str(max(1, int(deadline - now) + 1))},
                )
            self._clients[client] = (deadline, count + 1)


visitor_request_limit = OnboardingAttemptLimit(attempts=12)
invitation_attempt_limit = OnboardingAttemptLimit(attempts=20)
