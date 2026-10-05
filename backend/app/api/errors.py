from __future__ import annotations

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.application.restore_api import RestoreAPIError
from app.domain.common import AppError


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    status = {
        "NOT_FOUND": 404,
        "VALIDATION_ERROR": 422,
        "CONFLICT": 409,
        "INVALID_STATE": 409,
        "STORAGE_ERROR": 500,
        "INTERNAL_ERROR": 500,
    }.get(exc.code, 500)
    metadata = {}
    if isinstance(exc, RestoreAPIError):
        status = exc.http_status
        metadata = exc.metadata
    return JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": exc.code,
                "message": str(exc) or exc.code,
                "request_id": request_id,
                **metadata,
            }
        },
    )


async def request_validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    details = [
        {
            "location": list(error.get("loc", ())),
            "message": error.get("msg", "Invalid value"),
            "type": error.get("type", "value_error"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "request_id": request_id,
                "details": details,
            }
        },
    )
