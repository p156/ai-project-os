from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from app.domain.common import InvalidStateError, ValidationError, new_id, utc_now
from app.domain.status import TaskStatus

_ALLOWED = {
    TaskStatus.TODO: {
        TaskStatus.IN_PROGRESS,
        TaskStatus.BLOCKED,
        TaskStatus.COMPLETED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.IN_PROGRESS: {
        TaskStatus.TODO,
        TaskStatus.BLOCKED,
        TaskStatus.COMPLETED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.BLOCKED: {
        TaskStatus.TODO,
        TaskStatus.IN_PROGRESS,
        TaskStatus.COMPLETED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.COMPLETED: {TaskStatus.TODO, TaskStatus.IN_PROGRESS},
    TaskStatus.CANCELLED: {TaskStatus.TODO},
}


@dataclass(frozen=True, slots=True)
class Task:
    id: UUID
    project_id: UUID
    goal_id: UUID | None
    title: str
    description: str | None
    status: TaskStatus
    priority: int
    due_at: datetime | None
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
        goal_id: UUID | None,
        title: str,
        description: str | None,
        priority: int,
        due_at: datetime | None,
        sort_order: int = 0,
    ) -> Task:
        now = utc_now()
        return cls(
            new_id(),
            project_id,
            goal_id,
            _title(title),
            _text(description),
            TaskStatus.TODO,
            priority,
            due_at,
            sort_order,
            now,
            now,
        )

    def update(
        self,
        *,
        title: str | None,
        description: str | None,
        status: TaskStatus | None,
        priority: int | None,
        due_at: datetime | None,
        goal_id: UUID | None,
        fields: set[str],
    ) -> Task:
        if self.archived_at is not None:
            raise InvalidStateError("Archived task cannot be updated.")
        next_status = self.status if status is None else status
        if next_status is not self.status and next_status not in _ALLOWED[self.status]:
            raise InvalidStateError(f"Invalid task transition: {self.status} -> {next_status}.")
        now = utc_now()
        completed_at = self.completed_at
        if next_status is TaskStatus.COMPLETED and self.status is not TaskStatus.COMPLETED:
            completed_at = now
        elif next_status is not TaskStatus.COMPLETED:
            completed_at = None
        return replace(
            self,
            goal_id=goal_id if "goal_id" in fields else self.goal_id,
            title=self.title if title is None else _title(title),
            description=_text(description) if "description" in fields else self.description,
            status=next_status,
            priority=self.priority if priority is None else priority,
            due_at=due_at if "due_at" in fields else self.due_at,
            updated_at=now,
            completed_at=completed_at,
        )

    def complete(self) -> Task:
        if self.archived_at is not None:
            raise InvalidStateError("Archived task cannot be completed.")
        if self.status is TaskStatus.COMPLETED:
            return self
        return self.update(
            title=None,
            description=None,
            status=TaskStatus.COMPLETED,
            priority=None,
            due_at=None,
            goal_id=None,
            fields=set(),
        )

    def archive(self) -> Task:
        if self.archived_at is not None:
            return self
        return replace(self, updated_at=utc_now(), archived_at=utc_now())


def _title(value: str) -> str:
    result = value.strip()
    if not result:
        raise ValidationError("Task title is required.")
    if len(result) > 200:
        raise ValidationError("Task title must be 200 characters or fewer.")
    return result


def _text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None
