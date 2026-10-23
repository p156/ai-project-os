from __future__ import annotations

from datetime import datetime
from types import TracebackType
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.application.activity import record_activity
from app.domain.common import ActorType, ConflictError, ValidationError
from app.domain.goal import Goal
from app.domain.status import GoalStatus, TaskStatus
from app.domain.task import Task
from app.infrastructure.models import GoalRow, ProjectRow, TaskRow


def _text_dt(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat().replace("+00:00", "Z")


def _dt(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value.replace("Z", "+00:00"))


def _goal(row: GoalRow) -> Goal:
    created = _dt(row.created_at)
    updated = _dt(row.updated_at)
    assert created is not None and updated is not None
    parent_goal_id = UUID(row.parent_goal_id) if row.parent_goal_id else None
    return Goal(
        UUID(row.id),
        UUID(row.project_id),
        parent_goal_id,
        row.title,
        row.description,
        row.current_state,
        row.completion_criteria,
        GoalStatus(row.status),
        row.priority,
        row.sort_order,
        created,
        updated,
        _dt(row.completed_at),
        _dt(row.archived_at),
    )


def _task(row: TaskRow) -> Task:
    created = _dt(row.created_at)
    updated = _dt(row.updated_at)
    assert created is not None and updated is not None
    return Task(
        UUID(row.id),
        UUID(row.project_id),
        UUID(row.goal_id) if row.goal_id else None,
        row.title,
        row.description,
        TaskStatus(row.status),
        row.priority,
        _dt(row.due_at),
        row.sort_order,
        created,
        updated,
        _dt(row.completed_at),
        _dt(row.archived_at),
        block_reason=row.block_reason,
        ownership=row.ownership,
        next_action=row.next_action,
        revision=row.revision,
    )


class SqlAlchemyGoalRepository:
    def __init__(self, session: Session):
        self.session = session

    def project_exists(self, project_id: UUID) -> bool:
        return self.session.get(ProjectRow, str(project_id)) is not None

    def add(self, goal: Goal) -> None:
        self.session.add(
            GoalRow(
                id=str(goal.id),
                project_id=str(goal.project_id),
                parent_goal_id=str(goal.parent_goal_id) if goal.parent_goal_id else None,
                title=goal.title,
                description=goal.description,
                current_state=goal.current_state,
                completion_criteria=goal.completion_criteria,
                status=goal.status.value,
                priority=goal.priority,
                sort_order=goal.sort_order,
                created_at=_text_dt(goal.created_at),
                updated_at=_text_dt(goal.updated_at),
                completed_at=_text_dt(goal.completed_at),
                archived_at=_text_dt(goal.archived_at),
            )
        )
        self.session.flush()

    def get(self, goal_id: UUID) -> Goal | None:
        row = self.session.get(GoalRow, str(goal_id))
        return None if row is None else _goal(row)

    def list(
        self,
        project_id: UUID,
        *,
        status: GoalStatus | None = None,
        parent_goal_id: UUID | None = None,
        parent_filter: bool = False,
        include_archived: bool = False,
    ) -> list[Goal]:
        filters = [GoalRow.project_id == str(project_id)]
        if status is not None:
            filters.append(GoalRow.status == status.value)
        elif not include_archived:
            filters.append(GoalRow.status != GoalStatus.ARCHIVED.value)
        if parent_filter:
            parent_id = str(parent_goal_id) if parent_goal_id else None
            filters.append(GoalRow.parent_goal_id == parent_id)
        rows = self.session.scalars(
            select(GoalRow).where(*filters).order_by(GoalRow.sort_order, GoalRow.created_at)
        ).all()
        return [_goal(row) for row in rows]

    def descendants_contain(self, goal_id: UUID, candidate_id: UUID) -> bool:
        current = self.get(candidate_id)
        seen: set[UUID] = set()
        while current is not None and current.id not in seen:
            if current.id == goal_id:
                return True
            seen.add(current.id)
            current = self.get(current.parent_goal_id) if current.parent_goal_id else None
        return False

    def save(self, goal: Goal) -> None:
        row = self.session.get(GoalRow, str(goal.id))
        assert row is not None
        row.parent_goal_id = str(goal.parent_goal_id) if goal.parent_goal_id else None
        row.title, row.description = goal.title, goal.description
        row.current_state, row.completion_criteria = goal.current_state, goal.completion_criteria
        row.status, row.priority, row.sort_order = goal.status.value, goal.priority, goal.sort_order
        row.updated_at = _text_dt(goal.updated_at)
        row.completed_at, row.archived_at = _text_dt(goal.completed_at), _text_dt(goal.archived_at)


class SqlAlchemyTaskRepository:
    def __init__(self, session: Session):
        self.session = session

    def project_exists(self, project_id: UUID) -> bool:
        return self.session.get(ProjectRow, str(project_id)) is not None

    def goal(self, goal_id: UUID) -> Goal | None:
        row = self.session.get(GoalRow, str(goal_id))
        return None if row is None else _goal(row)

    def add(self, task: Task) -> None:
        self.session.add(
            TaskRow(
                id=str(task.id),
                project_id=str(task.project_id),
                goal_id=str(task.goal_id) if task.goal_id else None,
                title=task.title,
                description=task.description,
                status=task.status.value,
                priority=task.priority,
                due_at=_text_dt(task.due_at),
                sort_order=task.sort_order,
                created_at=_text_dt(task.created_at),
                updated_at=_text_dt(task.updated_at),
                completed_at=_text_dt(task.completed_at),
                archived_at=_text_dt(task.archived_at),
                block_reason=task.block_reason,
                ownership=task.ownership.value,
                next_action=task.next_action,
                revision=task.revision,
            )
        )
        self.session.flush()

    def get(self, task_id: UUID) -> Task | None:
        row = self.session.get(TaskRow, str(task_id))
        return None if row is None else _task(row)

    def list(
        self,
        project_id: UUID,
        *,
        goal_id: UUID | None,
        status: TaskStatus | None,
        priority: int | None,
        due_before: datetime | None,
        due_after: datetime | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Task], int]:
        filters = [TaskRow.project_id == str(project_id), TaskRow.archived_at.is_(None)]
        if goal_id is not None:
            filters.append(TaskRow.goal_id == str(goal_id))
        if status is not None:
            filters.append(TaskRow.status == status.value)
        if priority is not None:
            filters.append(TaskRow.priority == priority)
        if due_before is not None:
            filters.append(TaskRow.due_at <= _text_dt(due_before))
        if due_after is not None:
            filters.append(TaskRow.due_at >= _text_dt(due_after))
        total = self.session.scalar(select(func.count()).select_from(TaskRow).where(*filters)) or 0
        rows = self.session.scalars(
            select(TaskRow)
            .where(*filters)
            .order_by(TaskRow.sort_order, TaskRow.created_at)
            .limit(limit)
            .offset(offset)
        ).all()
        return [_task(row) for row in rows], total

    def save(self, task: Task) -> None:
        row = self.session.get(TaskRow, str(task.id))
        assert row is not None
        row.goal_id = str(task.goal_id) if task.goal_id else None
        row.title, row.description, row.status = task.title, task.description, task.status.value
        row.priority = task.priority
        row.due_at = _text_dt(task.due_at)
        row.sort_order = task.sort_order
        row.updated_at = _text_dt(task.updated_at)
        row.completed_at, row.archived_at = _text_dt(task.completed_at), _text_dt(task.archived_at)
        row.block_reason = task.block_reason
        row.ownership = task.ownership.value
        row.next_action = task.next_action
        row.revision = task.revision

    def save_conditional(self, task: Task, *, revision: int, fields: set[str]) -> None:
        if not self.session.info.get("task_immediate"):
            raise RuntimeError("Task writes require a fresh reserved transaction.")
        writable = {
            "goal_id",
            "title",
            "description",
            "status",
            "priority",
            "due_at",
            "block_reason",
            "ownership",
            "next_action",
            "completed_at",
            "archived_at",
            "updated_at",
            "revision",
        }
        if fields - writable or not {"updated_at", "revision"} <= fields:
            raise ValidationError("Invalid conditional Task write fields.")
        if task.revision != revision + 1:
            raise ValidationError("Task revision must increase exactly once.")
        values = {}
        for field in fields:
            value = getattr(task, field)
            if field in {"status", "ownership"}:
                value = value.value
            elif field.endswith("_at"):
                value = _text_dt(value)
            elif field == "goal_id":
                value = str(value) if value is not None else None
            values[field] = value
        result = self.session.execute(
            update(TaskRow.__table__)
            .where(TaskRow.id == str(task.id), TaskRow.revision == revision)
            .values(**values)
        )
        if result.rowcount != 1:
            raise ConflictError("Task revision changed; reload before deciding again.")
        # Core UPDATE must not leave a stale ORM identity in this Session.
        self.session.expire_all()


class SqlAlchemyWorkUnitOfWork:
    def __init__(self, factory: sessionmaker[Session]):
        self.factory = factory

    def __enter__(self):
        self.session = self.factory()
        self.task_write = False
        self.goals = SqlAlchemyGoalRepository(self.session)
        self.tasks = SqlAlchemyTaskRepository(self.session)
        return self

    def begin_task_write(self) -> None:
        connection = self.session.connection()
        if connection.connection.driver_connection.in_transaction:
            raise RuntimeError("Task requires a fresh SQLite transaction.")
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        self.task_write = True
        self.session.info["task_immediate"] = True

    def __exit__(self, exc_type, exc_value, traceback: TracebackType | None):
        try:
            self.session.commit() if exc_type is None else self.session.rollback()
        except BaseException:
            if self.task_write:
                self.session.rollback()
            raise
        finally:
            self.session.close()

    def activity(
        self,
        *,
        actor_type: ActorType,
        operation: str,
        project_id: UUID,
        target_type: str,
        target_id: UUID,
        before: dict | None,
        after: dict | None,
        request_id: str | None,
    ) -> None:
        record_activity(
            self.session,
            actor_type=actor_type,
            operation=operation,
            project_id=str(project_id),
            target_type=target_type,
            target_id=str(target_id),
            before=before,
            after=after,
            request_id=request_id,
        )
