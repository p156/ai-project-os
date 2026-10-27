"""Today persistence only; Service owns transitions, clock, authorization and Activity."""

from datetime import date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import case, func, select, update

from app.domain.common import ConflictError, NotFoundError, ValidationError
from app.infrastructure.models import ProjectRow, TaskRow, TodayTaskSelectionRow
from app.infrastructure.read_time import instant_microseconds, utc_instant

STATES = frozenset({"SELECTED", "DEFERRED", "HELD", "REMOVED"})


def task_priority_key(task):
    """Priority alone chooses precedence; creation instant/id only break ties."""
    if type(task.priority) is not int:
        raise ValidationError("Invalid saved Task priority.")
    return task.priority, utc_instant(task.created_at, "created_at"), task.id


def local_day_bounds(plan_date: date, timezone: str):
    if type(plan_date) is not date:
        raise ValidationError("Invalid plan date.")
    try:
        zone = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError, TypeError) as exc:
        raise ValidationError("Invalid timezone.") from exc
    start = datetime.combine(plan_date, time.min, zone)
    end = datetime.combine(plan_date + timedelta(days=1), time.min, zone)
    return utc_instant(start, "plan date"), utc_instant(end, "plan date")


class TodayRepository:
    def __init__(self, session, project_id, *, writable=False):
        self.session = session
        self.project_id = str(project_id)
        self.writable = writable

    def _plan(self, plan_date, timezone):
        local_day_bounds(plan_date, timezone)
        model = TodayTaskSelectionRow
        return (
            model.project_id == self.project_id,
            model.plan_date == plan_date.isoformat(),
            model.timezone == timezone,
        )

    def task(self, task_id):
        task = self.session.get(TaskRow, str(task_id))
        if task is None:
            raise NotFoundError("Task not found.")
        if task.project_id != self.project_id:
            raise ValidationError("Task must belong to the same Project.")
        return task

    def candidates(self, plan_date, timezone, now):
        start, end = local_day_bounds(plan_date, timezone)
        now = utc_instant(now, "now")
        instant = func.phase9_instant
        due = instant(TaskRow.due_at)
        filters = (
            TaskRow.project_id == self.project_id,
            TaskRow.archived_at.is_(None),
            TaskRow.status.in_(("TODO", "IN_PROGRESS", "BLOCKED")),
        )
        # The shared SQL converter returns NULL for invalid source timestamps.
        # Check every eligible Task in this snapshot before ranking or LIMIT 21.
        invalid_timestamp = (TaskRow.due_at.is_not(None) & due.is_(None)) | instant(
            TaskRow.created_at
        ).is_(None)
        if self.session.scalar(
            select(select(TaskRow.id).where(*filters, invalid_timestamp).exists())
        ):
            raise ValidationError("Invalid timestamp in Today candidate source.")
        rank = case(
            (due <= instant_microseconds(now), 0),
            ((due >= instant_microseconds(start)) & (due < instant_microseconds(end)), 1),
            (TaskRow.status == "IN_PROGRESS", 2),
            else_=3,
        )
        return self.session.execute(
            select(TaskRow, rank.label("rank"))
            .where(*filters)
            .order_by(
                TaskRow.priority,
                instant(TaskRow.created_at),
                TaskRow.id,
            )
            .limit(21)
        ).all()

    def saved(self, plan_date, timezone):
        rows = self.session.scalars(
            select(TodayTaskSelectionRow)
            .where(*self._plan(plan_date, timezone))
            .order_by(TodayTaskSelectionRow.created_at, TodayTaskSelectionRow.id)
        ).all()
        # Independent of candidate eligibility and LIMIT; missing/cross-project references stop.
        return sorted(
            [(row, self.task(row.task_id)) for row in rows],
            key=lambda pair: task_priority_key(pair[1]),
        )

    def _write(self):
        if not self.writable or not self.session.info.get("today_immediate"):
            raise ValidationError("Read-only Today repository.")
        if not self.session.connection().connection.driver_connection.in_transaction:
            raise RuntimeError("Today write transaction is not active.")

    def insert(self, task_id, plan_date, timezone, now):
        self._write()
        self.task(task_id)
        if self.session.get(ProjectRow, self.project_id) is None:
            raise NotFoundError("Project not found.")
        filters = self._plan(plan_date, timezone)
        count = self.session.scalar(
            select(func.count()).select_from(TodayTaskSelectionRow).where(*filters)
        )
        if count >= 20:
            raise ConflictError("Today selection limit reached.")
        existing = self.session.scalar(
            select(TodayTaskSelectionRow.id).where(
                *filters, TodayTaskSelectionRow.task_id == str(task_id)
            )
        )
        if existing is not None:
            raise ConflictError("Today selection already exists.")
        timestamp = utc_instant(now, "now").isoformat()
        row = TodayTaskSelectionRow(
            id=str(uuid4()),
            project_id=self.project_id,
            task_id=str(task_id),
            plan_date=plan_date.isoformat(),
            timezone=timezone,
            state="SELECTED",
            revision=1,
            created_at=timestamp,
            updated_at=timestamp,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def update(self, task_id, plan_date, timezone, state, expected_revision, now):
        self._write()
        self.task(task_id)
        if state not in STATES or type(expected_revision) is not int or expected_revision < 1:
            raise ValidationError("Invalid Today state or revision.")
        result = self.session.execute(
            update(TodayTaskSelectionRow)
            .where(
                *self._plan(plan_date, timezone),
                TodayTaskSelectionRow.task_id == str(task_id),
                TodayTaskSelectionRow.revision == expected_revision,
            )
            .values(
                state=state,
                revision=TodayTaskSelectionRow.revision + 1,
                updated_at=utc_instant(now, "now").isoformat(),
            )
        )
        if result.rowcount != 1:
            raise ConflictError("Today revision changed.")


class TodayUnitOfWork:
    """Own a fresh Session: BEGIN precedes all reads; writes acquire the reserved lock."""

    def __init__(self, factory, project_id, *, write=False):
        self.factory, self.project_id, self.write = factory, project_id, write

    def __enter__(self):
        self.session = self.factory()
        try:
            connection = self.session.connection()
            raw = connection.connection.driver_connection
            if raw.in_transaction:
                raise RuntimeError("Today requires a fresh SQLite transaction.")
            raw.create_function("phase9_instant", 1, instant_microseconds, deterministic=True)
            if not self.write:
                connection.exec_driver_sql("PRAGMA query_only = ON")
            connection.exec_driver_sql("BEGIN IMMEDIATE" if self.write else "BEGIN")
            self.session.info["today_immediate"] = self.write
            self.today = TodayRepository(self.session, self.project_id, writable=self.write)
            return self
        except BaseException:
            self.session.rollback()
            self.session.close()
            raise

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            if exc_type is None and self.write:
                self.session.commit()
            else:
                self.session.rollback()
        except BaseException:
            self.session.rollback()
            raise
        finally:
            self.session.close()
