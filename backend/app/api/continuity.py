"""Read-only HTTP adapters for the Phase 9 application read models."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_project_overview_service, get_resume_package_service
from app.application.project_overview import ProjectOverviewService
from app.application.resume import ResumePackageService

router = APIRouter(tags=["continuity"])


@router.get("/projects/{project_id}/overview")
def project_overview(
    project_id: UUID,
    service: Annotated[ProjectOverviewService, Depends(get_project_overview_service)],
) -> dict[str, Any]:
    return service.get_project_overview(project_id)


@router.get("/projects/{project_id}/resume")
def resume_package(
    project_id: UUID,
    service: Annotated[ResumePackageService, Depends(get_resume_package_service)],
    session_id: Annotated[UUID | None, Query(description="Explicit AI Work Session ID.")] = None,
) -> dict[str, Any]:
    return service.get_resume_package(project_id, session_id)
