"""Trusted Owner application boundary. HTTP authorization belongs to Step 3E."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.application.activity import record_activity
from app.application.work_sessions import _uuid
from app.domain.common import (
    ActorType,
    ConflictError,
    InvalidStateError,
    NotFoundError,
    ValidationError,
)
from app.infrastructure.models import ProjectRow
from app.infrastructure.read_time import utc_instant
from app.infrastructure.today import STATES, TodayUnitOfWork, local_day_bounds
from app.infrastructure.write_conflicts import sqlite_conflicts


def checked_request_id(value):
    from app.domain.common import new_id

    if value is not None and (not isinstance(value, str) or not value.strip() or len(value) > 100):
        raise ValidationError("Invalid request ID.")
    return value or str(new_id())


def plan(value, timezone):
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
            if parsed.isoformat() != value:
                raise ValueError
            value = parsed
        except ValueError as exc:
            raise ValidationError("Invalid plan date.") from exc
    try:
        local_day_bounds(value, timezone)
    except (OverflowError, ValueError) as exc:
        raise ValidationError("Invalid plan date.") from exc
    return value


def task_dto(task, now):
    result = {
        key: getattr(task, key)
        for key in (
            "id",
            "title",
            "status",
            "priority",
            "due_at",
            "completed_at",
            "updated_at",
            "archived_at",
            "block_reason",
            "ownership",
            "next_action",
            "revision",
        )
    }
    for field in ("due_at", "completed_at", "updated_at", "archived_at"):
        if result[field] is not None:
            result[field] = utc_instant(result[field], field).isoformat()
    result["blocked"] = task.status == "BLOCKED"
    result["stale"] = now - utc_instant(task.updated_at, "updated_at") >= timedelta(hours=168)
    result["reference_state"] = "ARCHIVED" if task.archived_at else "FOUND"
    return result


def selection_dto(row, task, now):
    return {
        **{
            key: getattr(row, key)
            for key in (
                "id",
                "project_id",
                "task_id",
                "plan_date",
                "timezone",
                "state",
                "revision",
                "created_at",
                "updated_at",
            )
        },
        "task": task_dto(task, now),
    }


class TodayService:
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
            candidates = uow.today.candidates(plan_date, timezone, now)
            saved = uow.today.saved(plan_date, timezone)
            return {
                "project_id": str(project_id),
                "plan_date": plan_date.isoformat(),
                "timezone": timezone,
                "snapshot_at": now.isoformat(),
                "limit": 20,
                "truncated": len(candidates) > 20,
                "candidates": [
                    {
                        "task": task_dto(task, now),
                        "reason": ("OVERDUE", "DUE_TODAY", "IN_PROGRESS", "OPEN")[rank],
                    }
                    for task, rank in candidates[:20]
                ],
                "saved": [selection_dto(row, task, now) for row, task in saved],
            }

    def write(self, project_id, plan_date, task_id, payload, *, request_id=None):
        project_id, task_id = _uuid(project_id), _uuid(task_id)
        if (
            not isinstance(payload, dict)
            or set(payload) - {"timezone", "state", "expected_revision", "expected_task_updated_at"}
            or not {"state", "expected_revision"} <= payload.keys()
        ):
            raise ValidationError("Invalid Today fields.")
        timezone = payload.get("timezone", "Asia/Tokyo")
        plan_date = plan(plan_date, timezone)
        state, revision = payload["state"], payload["expected_revision"]
        if (
            not isinstance(state, str)
            or state not in STATES
            or type(revision) is not int
            or revision < 0
        ):
            raise ValidationError("Invalid Today state or revision.")
        expected_task_time = (
            utc_instant(payload["expected_task_updated_at"], "expected_task_updated_at")
            if "expected_task_updated_at" in payload
            else None
        )
        request_id = checked_request_id(request_id)
        with sqlite_conflicts(), TodayUnitOfWork(self.factory, project_id, write=True) as uow:
            # A single clock read follows acquisition of the write lock.
            now = utc_instant(self.clock(), "clock")
            if now.astimezone(ZoneInfo(timezone)).date() != plan_date:
                raise ConflictError("Plan date changed; reload Today.")
            if uow.session.get(ProjectRow, str(project_id)) is None:
                raise NotFoundError("Project was not found.")
            task = uow.today.task(task_id)
            saved = uow.today.saved(plan_date, timezone)
            row = next((row for row, _ in saved if row.task_id == str(task_id)), None)
            if revision != (row.revision if row else 0):
                raise ConflictError("Today revision changed.")
            is_open = task.archived_at is None and task.status in {"TODO", "IN_PROGRESS", "BLOCKED"}
            if is_open:
                if "expected_task_updated_at" not in payload:
                    raise ValidationError("Task updated_at is required.")
                if expected_task_time != utc_instant(task.updated_at, "updated_at"):
                    raise ConflictError("Task changed; reload Today.")
            elif task.status not in {"TODO", "IN_PROGRESS", "BLOCKED", "COMPLETED", "CANCELLED"}:
                raise ValidationError("Invalid Task state.")
            elif row is None or state != "REMOVED":
                raise InvalidStateError("Only an existing selection may be removed.")
            if row is None and state != "SELECTED":
                raise InvalidStateError("A new selection must be SELECTED.")
            changed = row is None or row.state != state
            audit = None
            if changed:
                before = selection_dto(row, task, now) if row else None
                if row is None:
                    row = uow.today.insert(task_id, plan_date, timezone, now)
                else:
                    uow.today.update(task_id, plan_date, timezone, state, revision, now)
                    uow.session.refresh(row)
                after = selection_dto(row, task, now)
                audit = record_activity(
                    uow.session,
                    actor_type=ActorType.OWNER,
                    project_id=str(project_id),
                    operation="TODAY_SELECTION",
                    target_type="TODAY_TASK_SELECTION",
                    target_id=row.id,
                    before={
                        key: before[key]
                        for key in ("task_id", "plan_date", "timezone", "state", "revision")
                    }
                    if before
                    else None,
                    after={
                        key: after[key]
                        for key in ("task_id", "plan_date", "timezone", "state", "revision")
                    },
                    request_id=request_id,
                )
                uow.session.flush()
            return {
                "selection": selection_dto(row, task, now),
                "revision": row.revision,
                "changed": changed,
                "request_id": request_id,
                "activity_id": audit.id if audit else None,
            }
