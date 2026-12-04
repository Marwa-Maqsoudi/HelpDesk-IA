"""Shared rate limiting for authentication and the public portal."""
import hashlib
import os

from fastapi import HTTPException, Request


def enforce_limit(request: Request, action: str, default: int) -> None:
    try:
        from redis import Redis
        limit = int(os.environ.get(f"PORTAL_RATE_{action.upper()}", str(default)))
        if limit < 1:
            raise ValueError("Invalid rate")
        client = request.client.host if request.client else "unknown"
        identity = hashlib.sha256(client.encode()).hexdigest()
        with Redis.from_url(os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0"),
                            socket_timeout=1, socket_connect_timeout=1) as connection:
            count = connection.eval(
                "local n=redis.call('INCR',KEYS[1]); "
                "if n==1 then redis.call('EXPIRE',KEYS[1],60) end; return n",
                1, f"helpdesk:portal-limit:{action}:{identity}",
            )
    except Exception:
        raise HTTPException(503, detail={"code": "rate_limit_unavailable"}) from None
    if count > limit:
        raise HTTPException(429, detail={"code": "rate_limit_exceeded"}, headers={"Retry-After": "60"})


class PortalRequestBounds:
    """Cap bodies before form/JSON parsing and protect tracking responses."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"].rstrip("/")
        public = path.startswith("/public/")
        secret = public and not path.startswith("/public/logos/")
        sensitive = secret or path in {"/auth/login", "/tickets"}
        logo = path.startswith("/organizations/") and path.endswith("/logo")
        if sensitive or logo:
            from starlette.responses import JSONResponse
            limit = 32768 if sensitive else int(os.environ.get("PORTAL_LOGO_MAX_BYTES", "2097152")) + 16384
            if scope["method"] in {"POST", "PUT"}:
                data = bytearray()
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    data.extend(message.get("body", b""))
                    if len(data) > limit:
                        response = JSONResponse({"detail": {"code": "body_too_large"}}, status_code=413,
                                                headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
                        return await response(scope, receive, send)
                    if not message.get("more_body", False):
                        break
                original_receive = receive
                consumed = False

                async def replay():
                    nonlocal consumed
                    if consumed:
                        return await original_receive()
                    consumed = True
                    return {"type": "http.request", "body": bytes(data), "more_body": False}

                receive = replay

        async def protected_send(message):
            if secret and message["type"] == "http.response.start":
                message["headers"] = list(message.get("headers", [])) + [
                    (b"cache-control", b"no-store"), (b"referrer-policy", b"no-referrer"),
                ]
            await send(message)

        return await self.app(scope, receive, protected_send)
