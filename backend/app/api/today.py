"""Thin Owner HTTP adapter; business validation remains in TodayService."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr
from starlette.exceptions import HTTPException

from app.api.dependencies import get_today_service
from app.application.today import TodayService
from app.domain.common import AppError, InternalError, ValidationError


class OwnerRoute(APIRoute):
    """Keep unexpected adapter/serialization errors and hostile input private."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def safe(request):
            try:
                return await handler(request)
            except RequestValidationError:
                return JSONResponse(
                    status_code=422,
                    content={
                        "error": {
                            "code": "VALIDATION_ERROR",
                            "message": "Request validation failed",
                            "request_id": request.state.request_id,
                        }
                    },
                )
            except AppError:
                raise
            except HTTPException as exc:
                return JSONResponse(
                    status_code=exc.status_code,
                    content={
                        "error": {
                            "code": "VALIDATION_ERROR"
                            if exc.status_code < 500
                            else "INTERNAL_ERROR",
                            "message": "Request could not be processed.",
                            "request_id": request.state.request_id,
                        }
                    },
                )
            except Exception as exc:
                raise InternalError("HTTP operation failed.") from exc

        return safe


router = APIRouter(tags=["today"], route_class=OwnerRoute)


class TodayWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    timezone: StrictStr = "Asia/Tokyo"
    state: StrictStr
    expected_revision: StrictInt
    expected_task_updated_at: StrictStr = None


def checked_query(request: Request, allowed=()):
    keys = [key for key, _ in request.query_params.multi_items()]
    if set(keys) - set(allowed) or len(keys) != len(set(keys)):
        raise ValidationError("Unknown or duplicate query parameter.")


@router.get("/projects/{project_id}/today")
def read_today(
    project_id: UUID,
    request: Request,
    service: Annotated[TodayService, Depends(get_today_service)],
    date: Annotated[str, Query()],
    timezone: Annotated[str, Query()] = "Asia/Tokyo",
):
    checked_query(request, ("date", "timezone"))
    return service.read(project_id, date, timezone=timezone)


@router.put("/projects/{project_id}/today/{date}/tasks/{task_id}")
def write_today(
    project_id: UUID,
    date: str,
    task_id: UUID,
    payload: TodayWrite,
    request: Request,
    service: Annotated[TodayService, Depends(get_today_service)],
):
    checked_query(request)
    return service.write(
        project_id,
        date,
        task_id,
        payload.model_dump(exclude_unset=True),
        request_id=request.state.request_id,
    )
