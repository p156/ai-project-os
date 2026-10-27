"""Read-only Top Action: validate every saved row before selecting by Task priority."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.application.today import plan, selection_dto
from app.application.work_sessions import _uuid
from app.domain.common import ConflictError, NotFoundError, ValidationError
from app.domain.task import _maturity_text, _ownership
from app.infrastructure.models import ProjectRow
from app.infrastructure.read_time import utc_instant
from app.infrastructure.today import STATES, TodayUnitOfWork
from app.infrastructure.write_conflicts import sqlite_conflicts

OPEN = frozenset({"TODO", "IN_PROGRESS", "BLOCKED"})


def validate_saved(row, task):
    # Validate even excluded/terminal rows, without normalizing or repairing storage.
    for value in (row.id, row.project_id, row.task_id, task.id, task.project_id):
        _uuid(value)
    if row.state not in STATES or type(row.revision) is not int or row.revision < 1:
        raise ValidationError("Invalid saved Today state or revision.")
    for value in (row.created_at, row.updated_at, task.created_at, task.updated_at):
        utc_instant(value, "saved source")
    for field in ("due_at", "completed_at", "archived_at"):
        value = getattr(task, field)
        if value is not None:
            utc_instant(value, field)
    if task.status not in OPEN | {"COMPLETED", "CANCELLED"}:
        raise ValidationError("Invalid saved Task state.")
    if type(task.revision) is not int or task.revision < 1:
        raise ValidationError("Invalid saved Task revision.")
    if not isinstance(task.title, str) or not task.title.strip():
        raise ValidationError("Invalid saved Task title.")
    try:
        task.title.encode("utf-8")
    except UnicodeError as exc:
        raise ValidationError("Invalid saved Task title.") from exc
    if type(task.priority) is not int:
        raise ValidationError("Invalid saved Task priority.")
    _ownership(task.ownership)
    for field in ("block_reason", "next_action"):
        value = getattr(task, field)
        if _maturity_text(value, field) != value:
            raise ValidationError("Invalid saved Task text representation.")


class TopActionService:
    def __init__(self, factory, *, clock=None):
        self.factory = factory
        self.clock = clock or (lambda: datetime.now(UTC))

    def read(self, project_id, plan_date, *, timezone="Asia/Tokyo"):
        project_id = _uuid(project_id)
        plan_date = plan(plan_date, timezone)
        with sqlite_conflicts(), TodayUnitOfWork(self.factory, project_id) as uow:
            if uow.session.get(ProjectRow, str(project_id)) is None:
                raise NotFoundError("Project was not found.")
            now = utc_instant(self.clock(), "clock")
            if now.astimezone(ZoneInfo(timezone)).date() != plan_date:
                raise ConflictError("Plan date changed; reload Top Action.")
            saved = uow.today.saved(plan_date, timezone)
            if len(saved) > 20:
                raise ValidationError("Invalid saved Today selection count.")
            # Materialize all DTOs in the transaction, including rows after the target.
            selected = []
            for row, task in saved:
                validate_saved(row, task)
                dto = selection_dto(row, task, now)
                if row.state == "SELECTED":
                    selected.append(dto)
            target = next(
                (
                    item
                    for item in selected
                    if item["task"]["archived_at"] is None and item["task"]["status"] in OPEN
                ),
                None,
            )
            return {
                "project_id": str(project_id),
                "plan_date": plan_date.isoformat(),
                "timezone": timezone,
                "snapshot_at": now.isoformat(),
                "selection_method": "TODAY_PRIORITY_ORDER",
                "target": {
                    "selection": {k: v for k, v in target.items() if k != "task"},
                    "task": target["task"],
                }
                if target
                else None,
                "empty_reason": None
                if target
                else ("ALL_SELECTED_INVALID" if selected else "NO_SELECTED"),
            }
