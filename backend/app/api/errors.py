from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse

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
    return JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": exc.code,
                "message": str(exc) or exc.code,
                "request_id": request_id,
            }
        },
    )
