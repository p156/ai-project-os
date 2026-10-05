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
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class LocalHTTPSecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, port: int = 8000):
        super().__init__(app)
        self.port = port

    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/api/v1"):
            port = getattr(request.app.state, "local_http_port", self.port)
            request_id = getattr(request.state, "request_id", None)
            host = request.headers.get("host", "")
            if host not in allowed_hosts(port):
                return self._error(421, "INVALID_HOST", "Host is not allowed.", request_id)
            if not token_matches(request.headers.get("authorization")):
                return self._error(401, "UNAUTHORIZED", "Valid Bearer token required.", request_id)
            if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not valid_origin(
                request.headers.get("origin"), port
            ):
                return self._error(403, "INVALID_ORIGIN", "Origin is not allowed.", request_id)
            content_type = request.headers.get("content-type", "").lower()
            content_length = request.headers.get("content-length")
            if content_length is None and content_type.startswith("application/json"):
                return self._error(
                    411,
                    "LENGTH_REQUIRED",
                    "Content-Length is required for JSON requests.",
                    request_id,
                )
            try:
                length = int(content_length or 0)
            except ValueError:
                return self._error(
                    400, "INVALID_CONTENT_LENGTH", "Invalid Content-Length.", request_id
                )
            if length > MAX_JSON_BODY_BYTES and "multipart/form-data" not in content_type:
                return self._error(
                    413, "REQUEST_TOO_LARGE", "JSON request exceeds 1 MiB.", request_id
                )
        return await call_next(request)

    @staticmethod
    def _error(status_code, code, message, request_id):
        return JSONResponse(
            status_code=status_code,
            content={"error": {"code": code, "message": message, "request_id": request_id}},
        )
