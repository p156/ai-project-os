from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from app.api.dependencies import get_backup_service, get_restore_api_service
from app.application.backup import BackupService
from app.application.restore_api import RestoreAPIService

router = APIRouter(prefix="/backups", tags=["backups"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_backup(
    service: Annotated[BackupService, Depends(get_backup_service)],
) -> dict[str, object]:
    return service.create()


@router.get("")
def list_backups(
    service: Annotated[BackupService, Depends(get_backup_service)],
) -> list[dict[str, object]]:
    return service.list()


@router.get("/{backup_id}")
def get_backup(
    backup_id: str, service: Annotated[BackupService, Depends(get_backup_service)]
) -> dict[str, object]:
    return service.get(backup_id)


class RestoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: StrictBool
    review_token: str = Field(pattern=r"^[0-9a-f]{64}$")


@router.post("/{backup_id}/validate")
def validate_restore(
    backup_id: str,
    request: Request,
    service: Annotated[RestoreAPIService, Depends(get_restore_api_service)],
) -> dict[str, object]:
    return {**service.validate(backup_id), "request_id": request.state.request_id}


@router.post("/{backup_id}/restore")
def restore_backup(
    backup_id: str,
    body: RestoreRequest,
    request: Request,
    service: Annotated[RestoreAPIService, Depends(get_restore_api_service)],
) -> dict[str, object]:
    result = service.restore(
        backup_id,
        confirmed=body.confirmed,
        review_token=body.review_token,
        release_request=request.state.restore_request_lease.close,
    )
    return {**result, "request_id": request.state.request_id}
