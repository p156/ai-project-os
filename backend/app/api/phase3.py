from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_phase3_service
from app.application.phase3 import Phase3Service

router = APIRouter(prefix="/projects/{project_id}", tags=["phase3"])
MAX_HTTP_ARTIFACT_BYTES = 250 * 1024 * 1024


class DecisionIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    decision: str = Field(min_length=1)
    reason: str | None = None
    goal_id: UUID | None = None
    supersedes_decision_id: UUID | None = None


class ContextIn(BaseModel):
    type: str = Field(min_length=1, max_length=50)
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    source: str | None = None
    goal_id: UUID | None = None
    task_id: UUID | None = None


class NoteIn(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    content: str = Field(min_length=1)


def _row(row):
    return {key: value for key, value in row.__dict__.items() if not key.startswith("_")}


@router.post("/decisions", status_code=status.HTTP_201_CREATED)
def create_decision(
    project_id: UUID,
    payload: DecisionIn,
    service: Annotated[Phase3Service, Depends(get_phase3_service)],
):
    return _row(
        service.decision(
            project_id,
            payload.title,
            payload.decision,
            payload.supersedes_decision_id,
            payload.goal_id,
            payload.reason,
        )
    )


@router.post("/contexts", status_code=status.HTTP_201_CREATED)
def create_context(
    project_id: UUID,
    payload: ContextIn,
    service: Annotated[Phase3Service, Depends(get_phase3_service)],
):
    return _row(
        service.context(
            project_id,
            payload.type,
            payload.title,
            payload.content,
            payload.source,
            payload.goal_id,
            payload.task_id,
        )
    )


@router.post("/notes", status_code=status.HTTP_201_CREATED)
def create_note(
    project_id: UUID,
    payload: NoteIn,
    service: Annotated[Phase3Service, Depends(get_phase3_service)],
):
    return _row(service.note(project_id, payload.title, payload.content))


@router.post("/artifacts", status_code=status.HTTP_201_CREATED)
async def upload_artifact(
    project_id: UUID,
    service: Annotated[Phase3Service, Depends(get_phase3_service)],
    file: Annotated[UploadFile, File()],
    description: Annotated[str | None, Form()] = None,
):
    data = bytearray()
    while chunk := await file.read(1024 * 1024):
        data.extend(chunk)
        if len(data) > MAX_HTTP_ARTIFACT_BYTES:
            from app.domain.common import ValidationError

            raise ValidationError("HTTP artifact exceeds the 250 MiB limit.")
    artifact, version = service.artifact(
        project_id,
        file.filename or "upload",
        bytes(data),
        file.content_type,
        description,
    )
    return {"artifact": _row(artifact), "version": _row(version)}
