"""Owner decisions use the existing transactional Service and opaque CAS token."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, StrictStr

from app.api.dependencies import get_owner_review_service
from app.api.today import OwnerRoute, checked_query
from app.application.owner_review import OwnerReviewService

router = APIRouter(tags=["owner-review"], route_class=OwnerRoute)


class OwnerDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action_id: StrictStr
    decision: StrictStr
    expected_handoff_revision: StrictStr
    modified_value: StrictStr = None


@router.get("/projects/{project_id}/work-sessions/{session_id}/owner-review")
def read_review(
    project_id: UUID,
    session_id: UUID,
    request: Request,
    service: Annotated[OwnerReviewService, Depends(get_owner_review_service)],
):
    checked_query(request)
    return service.read(project_id, session_id)


@router.post("/projects/{project_id}/work-sessions/{session_id}/owner-decisions")
def decide(
    project_id: UUID,
    session_id: UUID,
    payload: OwnerDecision,
    request: Request,
    service: Annotated[OwnerReviewService, Depends(get_owner_review_service)],
):
    checked_query(request)
    return service.decide(
        project_id,
        session_id,
        payload.model_dump(exclude_unset=True),
        request_id=request.state.request_id,
    )
