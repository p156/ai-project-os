from fastapi import FastAPI

from app.api.errors import app_error_handler
from app.api.middleware import RequestIdMiddleware
from app.api.router import router
from app.domain.common import AppError

app = FastAPI(
    title="AI Project OS",
    version="0.1.0",
    docs_url="/docs",
    redoc_url=None,
)

app.add_middleware(RequestIdMiddleware)
app.add_exception_handler(AppError, app_error_handler)
app.include_router(router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Backward-compatible Phase 0 liveness endpoint."""
    return {"status": "ok"}
