from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from app.domain.common import InvalidStateError, ValidationError, new_id, utc_now
from app.domain.status import GoalStatus


@dataclass(frozen=True, slots=True)
class Goal:
    id: UUID
    project_id: UUID
    parent_goal_id: UUID | None
    title: str
    description: str | None
    current_state: str | None
    completion_criteria: str | None
    status: GoalStatus
    priority: int
    sort_order: int
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None
    archived_at: datetime | None = None

    @classmethod
    def create(
        cls,
        *,
        project_id: UUID,
        parent_goal_id: UUID | None,
        title: str,
        description: str | None,
        current_state: str | None,
        completion_criteria: str | None,
        priority: int,
        sort_order: int = 0,
    ) -> Goal:
        now = utc_now()
        return cls(
            new_id(),
            project_id,
            parent_goal_id,
            _title(title),
            _text(description),
            _text(current_state),
            _text(completion_criteria),
            GoalStatus.PLANNED,
            priority,
            sort_order,
            now,
            now,
        )

    def update(
        self,
        *,
        title: str | None = None,
        description: str | None = None,
        current_state: str | None = None,
        completion_criteria: str | None = None,
        status: GoalStatus | None = None,
        priority: int | None = None,
        fields: set[str],
    ) -> Goal:
        if self.status is GoalStatus.ARCHIVED:
            raise InvalidStateError("Archived goal cannot be updated.")
        if status is GoalStatus.ARCHIVED:
            raise InvalidStateError("Use the archive operation to archive a goal.")
        next_status = self.status if status is None else status
        now = utc_now()
        completed_at = self.completed_at
        if next_status is GoalStatus.COMPLETED and self.status is not GoalStatus.COMPLETED:
            completed_at = now
        elif next_status is not GoalStatus.COMPLETED:
            completed_at = None
        return replace(
            self,
            title=self.title if title is None else _title(title),
            description=_text(description) if "description" in fields else self.description,
            current_state=_text(current_state) if "current_state" in fields else self.current_state,
            completion_criteria=(
                _text(completion_criteria)
                if "completion_criteria" in fields
                else self.completion_criteria
            ),
            status=next_status,
            priority=self.priority if priority is None else priority,
            updated_at=now,
            completed_at=completed_at,
        )

    def move(self, *, parent_goal_id: UUID | None, sort_order: int) -> Goal:
        if self.status is GoalStatus.ARCHIVED:
            raise InvalidStateError("Archived goal cannot be moved.")
        if parent_goal_id == self.id:
            raise ValidationError("Goal cannot be its own parent.")
        return replace(
            self,
            parent_goal_id=parent_goal_id,
            sort_order=sort_order,
            updated_at=utc_now(),
        )

    def archive(self) -> Goal:
        if self.status is GoalStatus.ARCHIVED:
            return self
        now = utc_now()
        return replace(self, status=GoalStatus.ARCHIVED, updated_at=now, archived_at=now)


def _title(value: str) -> str:
    result = value.strip()
    if not result:
        raise ValidationError("Goal title is required.")
    if len(result) > 200:
        raise ValidationError("Goal title must be 200 characters or fewer.")
    return result


def _text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None
