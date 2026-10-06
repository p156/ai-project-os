from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.application.serialization import snapshot
from app.domain.common import ActorType, NotFoundError, ValidationError
from app.domain.goal import Goal
from app.domain.status import GoalStatus, TaskStatus
from app.domain.task import Task


class WorkUnitOfWork(Protocol):
    goals: GoalRepository
    tasks: TaskRepository

    def __enter__(self) -> WorkUnitOfWork: ...

    def __exit__(self, exc_type, exc_value, traceback) -> None: ...


WorkUnitOfWorkFactory = Callable[[], WorkUnitOfWork]


class GoalRepository(Protocol):
    def get(self, goal_id: UUID) -> Goal | None: ...
    def save(self, goal: Goal) -> None: ...
    def add(self, goal: Goal) -> None: ...
    def project_exists(self, project_id: UUID) -> bool: ...
    def list(self, project_id: UUID, **kwargs) -> list[Goal]: ...
    def descendants_contain(self, goal_id: UUID, candidate_id: UUID) -> bool: ...


class TaskRepository(Protocol):
    def get(self, task_id: UUID) -> Task | None: ...
    def save(self, task: Task) -> None: ...
    def add(self, task: Task) -> None: ...
    def goal(self, goal_id: UUID) -> Goal | None: ...
    def project_exists(self, project_id: UUID) -> bool: ...
    def list(self, project_id: UUID, **kwargs) -> tuple[list[Task], int]: ...


class GoalService:
    def __init__(self, uow_factory: WorkUnitOfWorkFactory):
        self.uow_factory = uow_factory

    def _parent(self, uow, project_id: UUID, parent_id: UUID | None) -> Goal | None:
        if parent_id is None:
            return None
        parent = uow.goals.get(parent_id)
        if parent is None:
            raise NotFoundError("Parent goal was not found.")
        if parent.project_id != project_id:
            raise ValidationError("Parent goal must belong to the same project.")
        if parent.status is GoalStatus.ARCHIVED:
            raise ValidationError("Archived goal cannot be used as a parent.")
        return parent

    def create(
        self,
        project_id: UUID,
        *,
        parent_goal_id: UUID | None,
        title: str,
        description: str | None,
        current_state: str | None,
        completion_criteria: str | None,
        priority: int,
        sort_order: int = 0,
        request_id: str | None = None,
        actor_type: ActorType = ActorType.OWNER,
    ) -> Goal:
        with self.uow_factory() as uow:
            if not uow.goals.project_exists(project_id):
                raise NotFoundError("Project was not found.")
            self._parent(uow, project_id, parent_goal_id)
            goal = Goal.create(
                project_id=project_id,
                parent_goal_id=parent_goal_id,
                title=title,
                description=description,
                current_state=current_state,
                completion_criteria=completion_criteria,
                priority=priority,
                sort_order=sort_order,
            )
            uow.goals.add(goal)
            uow.activity(
                actor_type=actor_type,
                operation="GOAL_CREATE",
                project_id=project_id,
                target_type="GOAL",
                target_id=goal.id,
                before=None,
                after=snapshot(goal),
                request_id=request_id,
            )
        return goal

    def get(self, goal_id: UUID) -> Goal:
        with self.uow_factory() as uow:
            goal = uow.goals.get(goal_id)
        if goal is None:
            raise NotFoundError("Goal was not found.")
        return goal

    def list(self, project_id: UUID, **kwargs) -> list[Goal]:
        with self.uow_factory() as uow:
            if not uow.goals.project_exists(project_id):
                raise NotFoundError("Project was not found.")
            return uow.goals.list(project_id, **kwargs)

    def tree(self, project_id: UUID, include_archived: bool = False) -> list[dict]:
        goals = self.list(project_id, include_archived=include_archived)
        nodes = {g.id: {"goal": g, "children": []} for g in goals}
        roots = []
        for goal in goals:
            node = nodes[goal.id]
            parent = nodes.get(goal.parent_goal_id)
            (parent["children"] if parent else roots).append(node)
        return roots

    def update(
        self,
        goal_id: UUID,
        *,
        title: str | None,
        description: str | None,
        current_state: str | None,
        completion_criteria: str | None,
        status: GoalStatus | None,
        priority: int | None,
        fields: set[str],
        request_id: str | None = None,
        actor_type: ActorType = ActorType.OWNER,
    ) -> Goal:
        with self.uow_factory() as uow:
            current = uow.goals.get(goal_id)
            if current is None:
                raise NotFoundError("Goal was not found.")
            updated = current.update(
                title=title,
                description=description,
                current_state=current_state,
                completion_criteria=completion_criteria,
                status=status,
                priority=priority,
                fields=fields,
            )
            uow.goals.save(updated)
            uow.activity(
                actor_type=actor_type,
                operation="GOAL_UPDATE",
                project_id=updated.project_id,
                target_type="GOAL",
                target_id=updated.id,
                before=snapshot(current),
                after=snapshot(updated),
                request_id=request_id,
            )
        return updated

    def move(
        self,
        goal_id: UUID,
        *,
        parent_goal_id: UUID | None,
        sort_order: int,
        request_id: str | None = None,
    ) -> Goal:
        with self.uow_factory() as uow:
            current = uow.goals.get(goal_id)
            if current is None:
                raise NotFoundError("Goal was not found.")
            self._parent(uow, current.project_id, parent_goal_id)
            if parent_goal_id == current.id:
                raise ValidationError("Goal cannot be its own parent.")
            if parent_goal_id and uow.goals.descendants_contain(current.id, parent_goal_id):
                raise ValidationError("Goal move would create a cycle.")
            moved = current.move(parent_goal_id=parent_goal_id, sort_order=sort_order)
            uow.goals.save(moved)
            uow.activity(
                actor_type=ActorType.OWNER,
                operation="GOAL_MOVE",
                project_id=moved.project_id,
                target_type="GOAL",
                target_id=moved.id,
                before=snapshot(current),
                after=snapshot(moved),
                request_id=request_id,
            )
        return moved

    def archive(self, goal_id: UUID, request_id: str | None = None) -> Goal:
        with self.uow_factory() as uow:
            current = uow.goals.get(goal_id)
            if current is None:
                raise NotFoundError("Goal was not found.")
            archived = current.archive()
            if archived != current:
                uow.goals.save(archived)
                uow.activity(
                    actor_type=ActorType.OWNER,
                    operation="GOAL_ARCHIVE",
                    project_id=archived.project_id,
                    target_type="GOAL",
                    target_id=archived.id,
                    before=snapshot(current),
                    after=snapshot(archived),
                    request_id=request_id,
                )
        return archived


class TaskService:
    def __init__(self, uow_factory: WorkUnitOfWorkFactory):
        self.uow_factory = uow_factory

    def _goal(self, uow, project_id: UUID, goal_id: UUID | None):
        if goal_id is None:
            return None
        goal = uow.tasks.goal(goal_id)
        if goal is None:
            raise NotFoundError("Goal was not found.")
        if goal.project_id != project_id:
            raise ValidationError("Task goal must belong to the same project.")
        if goal.status is GoalStatus.ARCHIVED:
            raise ValidationError("Task cannot be linked to an archived goal.")
        return goal

    def create(
        self,
        project_id: UUID,
        *,
        goal_id: UUID | None,
        title: str,
        description: str | None,
        priority: int,
        due_at: datetime | None,
        sort_order: int = 0,
        request_id: str | None = None,
        actor_type: ActorType = ActorType.OWNER,
    ) -> Task:
        with self.uow_factory() as uow:
            if not uow.tasks.project_exists(project_id):
                raise NotFoundError("Project was not found.")
            self._goal(uow, project_id, goal_id)
            task = Task.create(
                project_id=project_id,
                goal_id=goal_id,
                title=title,
                description=description,
                priority=priority,
                due_at=due_at,
                sort_order=sort_order,
            )
            uow.tasks.add(task)
            uow.activity(
                actor_type=actor_type,
                operation="TASK_CREATE",
                project_id=project_id,
                target_type="TASK",
                target_id=task.id,
                before=None,
                after=snapshot(task),
                request_id=request_id,
            )
        return task

    def get(self, task_id: UUID) -> Task:
        with self.uow_factory() as uow:
            task = uow.tasks.get(task_id)
        if task is None:
            raise NotFoundError("Task was not found.")
        return task

    def list(self, project_id: UUID, **kwargs):
        with self.uow_factory() as uow:
            if not uow.tasks.project_exists(project_id):
                raise NotFoundError("Project was not found.")
            return uow.tasks.list(project_id, **kwargs)

    def update(
        self,
        task_id: UUID,
        *,
        title: str | None,
        description: str | None,
        status: TaskStatus | None,
        priority: int | None,
        due_at: datetime | None,
        goal_id: UUID | None,
        fields: set[str],
        request_id: str | None = None,
        actor_type: ActorType = ActorType.OWNER,
    ) -> Task:
        with self.uow_factory() as uow:
            current = uow.tasks.get(task_id)
            if current is None:
                raise NotFoundError("Task was not found.")
            if "goal_id" in fields:
                self._goal(uow, current.project_id, goal_id)
            updated = current.update(
                title=title,
                description=description,
                status=status,
                priority=priority,
                due_at=due_at,
                goal_id=goal_id,
                fields=fields,
            )
            uow.tasks.save(updated)
            uow.activity(
                actor_type=actor_type,
                operation="TASK_UPDATE",
                project_id=updated.project_id,
                target_type="TASK",
                target_id=updated.id,
                before=snapshot(current),
                after=snapshot(updated),
                request_id=request_id,
            )
        return updated

    def complete(self, task_id: UUID, request_id: str | None = None) -> Task:
        with self.uow_factory() as uow:
            current = uow.tasks.get(task_id)
            if current is None:
                raise NotFoundError("Task was not found.")
            completed = current.complete()
            if completed != current:
                uow.tasks.save(completed)
                uow.activity(
                    actor_type=ActorType.OWNER,
                    operation="TASK_COMPLETE",
                    project_id=completed.project_id,
                    target_type="TASK",
                    target_id=completed.id,
                    before=snapshot(current),
                    after=snapshot(completed),
                    request_id=request_id,
                )
        return completed

    def archive(self, task_id: UUID, request_id: str | None = None) -> Task:
        with self.uow_factory() as uow:
            current = uow.tasks.get(task_id)
            if current is None:
                raise NotFoundError("Task was not found.")
            archived = current.archive()
            if archived != current:
                uow.tasks.save(archived)
                uow.activity(
                    actor_type=ActorType.OWNER,
                    operation="TASK_ARCHIVE",
                    project_id=archived.project_id,
                    target_type="TASK",
                    target_id=archived.id,
                    before=snapshot(current),
                    after=snapshot(archived),
                    request_id=request_id,
                )
        return archived
