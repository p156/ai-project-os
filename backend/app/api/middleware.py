from __future__ import annotations

from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.domain.common import ConflictError
from app.infrastructure.restore_gate import acquire_data_lease
from app.paths import get_data_root
from app.security.session import MAX_JSON_BODY_BYTES, allowed_hosts, token_matches, valid_origin


class RestoreMaintenanceMiddleware:
    """Hold the HTTP lease through response streaming, including file downloads."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/v1"):
            return await self.app(scope, receive, send)
        try:
            lease = acquire_data_lease(get_data_root())
        except ConflictError as exc:
            state = scope.get("state", {})
            response = JSONResponse(
                status_code=409,
                content={
                    "error": {
                        "code": "CONFLICT",
                        "message": str(exc),
                        "request_id": state.get("request_id"),
                    }
                },
            )
            return await response(scope, receive, send)
        scope.setdefault("state", {})["restore_request_lease"] = lease
        try:
            await self.app(scope, receive, send)
        finally:
            lease.close()


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        values = request.headers.getlist("X-Request-ID")
        candidate = values[0] if len(values) == 1 else ""
        request_id = (
            candidate
            if candidate.strip()
            and len(candidate) <= 100
            and all(32 <= ord(char) <= 126 for char in candidate)
            else str(uuid4())
        )
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class LocalHTTPSecurityMiddleware:
    """Validate framing and bound actual bytes before any downstream mutation."""

    def __init__(self, app, port: int = 8000):
        self.app = app
        self.port = port

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/v1"):
            return await self.app(scope, receive, send)
        request = Request(scope)
        port = getattr(request.app.state, "local_http_port", self.port)
        request_id = getattr(request.state, "request_id", None)

        async def reject(status, code, message):
            return await self._error(status, code, message, request_id)(scope, receive, send)

        if request.headers.get("host", "") not in allowed_hosts(port):
            return await reject(421, "INVALID_HOST", "Host is not allowed.")
        try:
            authenticated = token_matches(request.headers.get("authorization"))
        except TypeError:
            # compare_digest rejects non-ASCII strings; these cannot be valid tokens.
            authenticated = False
        if not authenticated:
            return await reject(401, "UNAUTHORIZED", "Valid Bearer token required.")
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            try:
                origin_allowed = valid_origin(request.headers.get("origin"), port)
            except ValueError:
                # Malformed URLs are outside the existing exact Origin allowlist.
                origin_allowed = False
            if not origin_allowed:
                return await reject(403, "INVALID_ORIGIN", "Origin is not allowed.")
        content_type = request.headers.get("content-type", "").lower()
        lengths = request.headers.getlist("content-length")
        if len(lengths) > 1 or (
            lengths
            and (
                not lengths[0]
                or not lengths[0].isascii()
                or not lengths[0].isdecimal()
                or request.headers.get("transfer-encoding") is not None
            )
        ):
            return await reject(400, "INVALID_CONTENT_LENGTH", "Invalid Content-Length.")
        if not lengths and content_type.startswith("application/json"):
            return await reject(
                411, "LENGTH_REQUIRED", "Content-Length is required for JSON requests."
            )
        # Compare decimal strings to avoid integer conversion limits on hostile headers.
        digits = lengths[0].lstrip("0") or "0" if lengths else "0"
        multipart = content_type.split(";", 1)[0].strip() == "multipart/form-data"
        maximum = str(MAX_JSON_BODY_BYTES)
        if not multipart and (
            len(digits) > len(maximum) or (len(digits) == len(maximum) and digits > maximum)
        ):
            return await reject(413, "REQUEST_TOO_LARGE", "JSON request exceeds 1 MiB.")
        if multipart:
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > MAX_JSON_BODY_BYTES:
                return await reject(413, "REQUEST_TOO_LARGE", "JSON request exceeds 1 MiB.")
            body.extend(chunk)
            if not message.get("more_body", False):
                break
        if lengths and str(len(body)) != digits:
            return await reject(
                400, "INVALID_CONTENT_LENGTH", "Content-Length does not match body."
            )
        delivered = False

        async def bounded_receive():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        return await self.app(scope, bounded_receive, send)

    @staticmethod
    def _error(status_code, code, message, request_id):
        return JSONResponse(
            status_code=status_code,
            content={"error": {"code": code, "message": message, "request_id": request_id}},
        )
