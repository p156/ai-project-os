from __future__ import annotations

from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.api.dependencies import get_approval_service, get_phase5_service, get_search_session
from app.api.search import ContextPackageRequest
from app.application.approvals import ApprovalService
from app.application.phase5 import Phase5Service
from app.application.search import build_context_package
from app.domain.status import NoteStatus

router = APIRouter(tags=["phase5"])


def _out(row):
    return {key: value for key, value in vars(row).items() if not key.startswith("_")}


class DecisionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    decision: str | None = Field(default=None, min_length=1)
    reason: str | None = None
    goal_id: UUID | None = None


class ContextUpdate(BaseModel):
    type: str | None = Field(default=None, min_length=1, max_length=50)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1)
    source: str | None = None
    goal_id: UUID | None = None
    task_id: UUID | None = None


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    content: str | None = Field(default=None, min_length=1)
    status: NoteStatus | None = None


class ApprovalRequest(BaseModel):
    operation: str = Field(pattern="^(ACTIVATE|SUPERSEDE)$")
    reason: str | None = None


class ApprovalDecision(BaseModel):
    pass


@router.get("/projects/{project_id}/decisions")
def decisions(
    project_id: UUID,
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
    status: str | None = None,
):
    return [_out(row) for row in service.decisions(project_id, status)]


@router.get("/decisions/{decision_id}")
def decision(decision_id: UUID, service: Annotated[Phase5Service, Depends(get_phase5_service)]):
    return _out(service.decision(decision_id))


@router.patch("/decisions/{decision_id}")
def edit_decision(
    decision_id: UUID,
    payload: DecisionUpdate,
    request: Request,
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
):
    changes = payload.model_dump(include=payload.model_fields_set)
    return _out(service.edit_decision(decision_id, changes, request.state.request_id))


@router.post("/decisions/{decision_id}/activate")
def activate_decision(
    decision_id: UUID,
    request: Request,
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
):
    return _out(service.activate_decision(decision_id, request.state.request_id))


@router.post("/decisions/{decision_id}/approval-requests", status_code=201)
def request_approval(
    decision_id: UUID,
    payload: ApprovalRequest,
    service: Annotated[ApprovalService, Depends(get_approval_service)],
):
    return _out(service.request(decision_id, payload.operation, payload.reason))


@router.get("/approval-requests/{approval_id}")
def approval(approval_id: UUID, service: Annotated[ApprovalService, Depends(get_approval_service)]):
    return _out(service.get(approval_id))


@router.get("/approvals")
def approvals(
    service: Annotated[ApprovalService, Depends(get_approval_service)],
    status: str | None = None,
):
    return [_out(row) for row in service.list(status)]


@router.post("/approval-requests/{approval_id}/approve")
def approve_approval(
    approval_id: UUID,
    request: Request,
    service: Annotated[ApprovalService, Depends(get_approval_service)],
):
    return _out(service.approve(approval_id, request.state.request_id))


@router.post("/approval-requests/{approval_id}/reject")
def reject_approval(
    approval_id: UUID,
    request: Request,
    service: Annotated[ApprovalService, Depends(get_approval_service)],
):
    return _out(service.reject(approval_id, request.state.request_id))


@router.get("/projects/{project_id}/contexts")
def contexts(
    project_id: UUID,
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
    type: str | None = None,
    goal_id: UUID | None = None,
    task_id: UUID | None = None,
    q: str | None = None,
):
    return [_out(row) for row in service.contexts(project_id, type, goal_id, task_id, q)]


@router.get("/projects/{project_id}/notes")
def notes(
    project_id: UUID,
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
    status: NoteStatus | None = None,
):
    return [_out(row) for row in service.notes(project_id, status)]


@router.get("/notes/{note_id}")
def note(note_id: UUID, service: Annotated[Phase5Service, Depends(get_phase5_service)]):
    return _out(service.note(note_id))


@router.patch("/notes/{note_id}")
def edit_note(
    note_id: UUID,
    payload: NoteUpdate,
    request: Request,
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
):
    changes = payload.model_dump(include=payload.model_fields_set)
    return _out(service.edit_note(note_id, changes, request.state.request_id))


@router.get("/contexts/{context_id}")
def context(context_id: UUID, service: Annotated[Phase5Service, Depends(get_phase5_service)]):
    return _out(service.context(context_id))


@router.patch("/contexts/{context_id}")
def edit_context(
    context_id: UUID,
    payload: ContextUpdate,
    request: Request,
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
):
    changes = payload.model_dump(include=payload.model_fields_set)
    return _out(service.edit_context(context_id, changes, request.state.request_id))


@router.get("/projects/{project_id}/artifacts")
def artifacts(
    project_id: UUID,
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
    task_id: UUID | None = None,
):
    return [_out(row) for row in service.artifacts(project_id, task_id=task_id)]


@router.get("/artifacts/{artifact_id}")
def artifact(artifact_id: UUID, service: Annotated[Phase5Service, Depends(get_phase5_service)]):
    return _out(service.artifact(artifact_id))


@router.get("/artifacts/{artifact_id}/versions")
def versions(artifact_id: UUID, service: Annotated[Phase5Service, Depends(get_phase5_service)]):
    return [_out(row) for row in service.versions(artifact_id)]


@router.post("/artifacts/{artifact_id}/versions", status_code=201)
async def add_version(
    artifact_id: UUID,
    file: Annotated[UploadFile, File()],
    request: Request,
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
):
    row = service.add_version_stream(
        artifact_id,
        file.filename or "upload",
        file.file,
        file.content_type,
        request.state.request_id,
    )
    return _out(row)


def _download(service, artifact_id, version=None):
    data, name, mime_type = service.download(artifact_id, version)
    return Response(
        content=data,
        media_type=mime_type or "application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


@router.get("/artifacts/{artifact_id}/download")
def download(artifact_id: UUID, service: Annotated[Phase5Service, Depends(get_phase5_service)]):
    return _download(service, artifact_id)


@router.get("/artifacts/{artifact_id}/versions/{version}/download")
def download_version(
    artifact_id: UUID, version: int, service: Annotated[Phase5Service, Depends(get_phase5_service)]
):
    return _download(service, artifact_id, version)


@router.get("/projects/{project_id}/activities")
def activities(
    project_id: UUID,
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
    actor_type: str | None = None,
    operation: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    return [
        _out(row) for row in service.activities(project_id, actor_type, operation, limit, offset)
    ]


@router.get("/activities/{activity_id}")
def activity(activity_id: UUID, service: Annotated[Phase5Service, Depends(get_phase5_service)]):
    return _out(service.activity(activity_id))


@router.post("/projects/{project_id}/context-preview")
def context_preview(
    project_id: UUID,
    payload: ContextPackageRequest,
    session: Annotated[object, Depends(get_search_session)],
    service: Annotated[Phase5Service, Depends(get_phase5_service)],
):
    service.artifacts(project_id)
    return build_context_package(
        session,
        str(project_id),
        payload.query,
        str(payload.goal_id) if payload.goal_id else None,
        payload.max_context_items,
        payload.max_characters,
    )
