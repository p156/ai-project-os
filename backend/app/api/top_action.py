"""Dedicated GET; reuse the established Owner HTTP validation/security boundary."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.api.dependencies import get_top_action_service
from app.api.today import OwnerRoute, checked_query
from app.application.top_action import TopActionService

router = APIRouter(tags=["top-action"], route_class=OwnerRoute)


@router.get("/projects/{project_id}/top-action")
def read_top_action(
    project_id: UUID,
    request: Request,
    service: Annotated[TopActionService, Depends(get_top_action_service)],
    date: Annotated[str, Query()],
    timezone: Annotated[str, Query()] = "Asia/Tokyo",
):
    checked_query(request, ("date", "timezone"))
    return service.read(project_id, date, timezone=timezone)
