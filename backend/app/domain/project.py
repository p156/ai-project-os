from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from app.domain.common import InvalidStateError, ValidationError, new_id, utc_now
from app.domain.status import ProjectStatus


@dataclass(frozen=True, slots=True)
class Project:
    id: UUID
    name: str
    description: str | None
    status: ProjectStatus
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None = None

    @classmethod
    def create(cls, *, name: str, description: str | None = None) -> Project:
        now = utc_now()
        return cls(
            id=new_id(),
            name=_validate_name(name),
            description=_normalize_description(description),
            status=ProjectStatus.ACTIVE,
            created_at=now,
            updated_at=now,
        )

    def update(
        self,
        *,
        name: str | None = None,
        description: str | None = None,
        status: ProjectStatus | None = None,
        update_description: bool = False,
    ) -> Project:
        if self.status is ProjectStatus.ARCHIVED:
            raise InvalidStateError("Archived project cannot be updated.")
        if status is ProjectStatus.ARCHIVED:
            raise InvalidStateError("Use the archive operation to archive a project.")

        return replace(
            self,
            name=self.name if name is None else _validate_name(name),
            description=(
                _normalize_description(description) if update_description else self.description
            ),
            status=self.status if status is None else status,
            updated_at=utc_now(),
        )

    def archive(self) -> Project:
        if self.status is ProjectStatus.ARCHIVED:
            return self
        now = utc_now()
        return replace(
            self,
            status=ProjectStatus.ARCHIVED,
            updated_at=now,
            archived_at=now,
        )


def _validate_name(value: str) -> str:
    name = value.strip()
    if not name:
        raise ValidationError("Project name is required.")
    if len(name) > 200:
        raise ValidationError("Project name must be 200 characters or fewer.")
    return name


def _normalize_description(value: str | None) -> str | None:
    if value is None:
        return None
    description = value.strip()
    return description or None
