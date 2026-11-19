from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_project_service, get_search_session, get_session_factory
from app.application.project_deletion import delete_project, deletion_summary
from app.application.projects import ProjectService
from app.domain.common import ValidationError
from app.domain.project import Project
from app.domain.status import ProjectStatus
from app.paths import ensure_app_paths

router = APIRouter(prefix="/projects", tags=["projects"])


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: ProjectStatus | None = None


class ProjectDeleteRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    status: ProjectStatus
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
    limit: int
    offset: int


def _response(project: Project) -> ProjectResponse:
    return ProjectResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        status=project.status,
        created_at=project.created_at,
        updated_at=project.updated_at,
        archived_at=project.archived_at,
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    request: Request,
    service: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectResponse:
    project = service.create(
        name=payload.name,
        description=payload.description,
        request_id=request.state.request_id,
    )
    return _response(project)


@router.get("", response_model=ProjectListResponse)
def list_projects(
    service: Annotated[ProjectService, Depends(get_project_service)],
    status_filter: Annotated[ProjectStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ProjectListResponse:
    items, total = service.list(
        status=status_filter,
        query=q,
        limit=limit,
        offset=offset,
    )
    return ProjectListResponse(
        items=[_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: UUID,
    service: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectResponse:
    return _response(service.get(project_id))


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: UUID,
    payload: ProjectUpdateRequest,
    request: Request,
    service: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectResponse:
    fields = payload.model_fields_set
    if not fields:
        raise ValidationError("At least one project field must be provided.")
    if "name" in fields and payload.name is None:
        raise ValidationError("Project name cannot be null.")
    project = service.update(
        project_id,
        name=payload.name,
        description=payload.description,
        update_description="description" in fields,
        status=payload.status,
        request_id=request.state.request_id,
    )
    return _response(project)


@router.get("/{project_id}/deletion")
def preview_delete_project(
    project_id: UUID,
    db: Annotated[Session, Depends(get_search_session)],
):
    return deletion_summary(db, project_id)


@router.delete("/{project_id}")
def permanently_delete_project(
    project_id: UUID,
    payload: ProjectDeleteRequest,
    factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
):
    files_removed = delete_project(factory, ensure_app_paths(), project_id, payload.name)
    return {"files_removed": files_removed}


@router.post("/{project_id}/archive", response_model=ProjectResponse)
def archive_project(
    project_id: UUID,
    request: Request,
    service: Annotated[ProjectService, Depends(get_project_service)],
) -> ProjectResponse:
    return _response(service.archive(project_id, request_id=request.state.request_id))
