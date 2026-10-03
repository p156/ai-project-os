from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_backup_service
from app.application.backup import BackupService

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
