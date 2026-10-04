import os

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app.api.errors import app_error_handler, request_validation_error_handler
from app.api.middleware import (
    LocalHTTPSecurityMiddleware,
    RequestIdMiddleware,
    RestoreMaintenanceMiddleware,
)
from app.api.router import router
from app.domain.common import AppError
from app.static_files import mount_frontend

app = FastAPI(
    title="AI Project OS",
    version="0.1.0",
    docs_url="/docs",
    redoc_url=None,
)

app.add_middleware(RestoreMaintenanceMiddleware)
app.add_middleware(
    LocalHTTPSecurityMiddleware, port=int(os.environ.get("AI_PROJECT_OS_PORT", "8000"))
)
app.add_middleware(RequestIdMiddleware)
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, request_validation_error_handler)
app.include_router(router)
mount_frontend(app)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Backward-compatible Phase 0 liveness endpoint."""
    return {"status": "ok"}
