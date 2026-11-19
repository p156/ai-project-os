from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, field_validator

from app.api.dependencies import get_goal_service, get_task_service
from app.application.work import GoalService, TaskService
from app.domain.common import ValidationError
from app.domain.goal import Goal
from app.domain.status import GoalStatus, TaskStatus
from app.domain.task import Task, TaskOwnership

router = APIRouter(tags=["work"])


class GoalCreate(BaseModel):
    parent_goal_id: UUID | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    current_state: str | None = None
    completion_criteria: str | None = None
    priority: int = 100
    sort_order: int = 0


class GoalUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    current_state: str | None = None
    completion_criteria: str | None = None
    status: GoalStatus | None = None
    priority: int | None = None


class GoalMove(BaseModel):
    parent_goal_id: UUID | None = None
    sort_order: int = 0


class GoalOut(BaseModel):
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
    completed_at: datetime | None
    archived_at: datetime | None


class GoalTreeOut(GoalOut):
    children: list[GoalTreeOut]


def _non_null_task_input(schema):
    """Optional means omitted, never an explicit null for these Task inputs."""
    schema.pop("default", None)
    for variant in schema.pop("anyOf", []):
        if variant.get("type") != "null":
            schema.update(variant)
            break


class TaskRevision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: Annotated[StrictInt, Field(gt=0)] | None = Field(
        default=None, json_schema_extra=_non_null_task_input
    )

    @field_validator("expected_revision", mode="before")
    @classmethod
    def reject_null_revision(cls, value):
        if value is None:
            raise ValueError("expected_revision cannot be null.")
        return value


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    block_reason: StrictStr | None = None
    ownership: TaskOwnership = TaskOwnership.UNASSIGNED
    next_action: StrictStr | None = None
    goal_id: UUID | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    priority: int = 100
    due_at: datetime | None = None
    sort_order: int = 0


class TaskUpdate(TaskRevision):
    block_reason: StrictStr | None = None
    ownership: TaskOwnership | None = Field(default=None, json_schema_extra=_non_null_task_input)
    next_action: StrictStr | None = None

    @field_validator("ownership", mode="before")
    @classmethod
    def reject_null_ownership(cls, value):
        if value is None:
            raise ValueError("ownership cannot be null.")
        return value

    goal_id: UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: TaskStatus | None = None
    priority: int | None = None
    due_at: datetime | None = None


class TaskOut(BaseModel):
    block_reason: str | None
    ownership: TaskOwnership
    next_action: str | None
    revision: int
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
    completed_at: datetime | None
    archived_at: datetime | None


class TaskListOut(BaseModel):
    items: list[TaskOut]
    total: int
    limit: int
    offset: int


def goal_out(g: Goal) -> GoalOut:
    return GoalOut(**{name: getattr(g, name) for name in GoalOut.model_fields})


def task_out(t: Task) -> TaskOut:
    return TaskOut(**{name: getattr(t, name) for name in TaskOut.model_fields})


@router.post("/projects/{project_id}/goals", response_model=GoalOut, status_code=201)
def create_goal(
    project_id: UUID,
    payload: GoalCreate,
    request: Request,
    service: Annotated[GoalService, Depends(get_goal_service)],
) -> GoalOut:
    goal = service.create(project_id, **payload.model_dump(), request_id=request.state.request_id)
    return goal_out(goal)


@router.get("/projects/{project_id}/goals", response_model=list[GoalOut])
def list_goals(
    project_id: UUID,
    service: Annotated[GoalService, Depends(get_goal_service)],
    status: Annotated[GoalStatus | None, Query()] = None,
    parent_goal_id: Annotated[UUID | None, Query()] = None,
    include_archived: bool = False,
) -> list[GoalOut]:
    parent_filter = parent_goal_id is not None
    goals = service.list(
        project_id,
        status=status,
        parent_goal_id=parent_goal_id,
        parent_filter=parent_filter,
        include_archived=include_archived,
    )
    return [goal_out(goal) for goal in goals]


@router.get("/projects/{project_id}/goals/tree", response_model=list[GoalTreeOut])
def goal_tree(
    project_id: UUID,
    service: Annotated[GoalService, Depends(get_goal_service)],
    include_archived: bool = False,
):
    def convert(node):
        data = goal_out(node["goal"]).model_dump()
        data["children"] = [convert(child) for child in node["children"]]
        return GoalTreeOut(**data)

    return [convert(node) for node in service.tree(project_id, include_archived)]


@router.get("/goals/{goal_id}", response_model=GoalOut)
def get_goal(goal_id: UUID, service: Annotated[GoalService, Depends(get_goal_service)]) -> GoalOut:
    return goal_out(service.get(goal_id))


@router.patch("/goals/{goal_id}", response_model=GoalOut)
def update_goal(
    goal_id: UUID,
    payload: GoalUpdate,
    request: Request,
    service: Annotated[GoalService, Depends(get_goal_service)],
) -> GoalOut:
    if not payload.model_fields_set:
        raise ValidationError("At least one goal field must be provided.")
    if "title" in payload.model_fields_set and payload.title is None:
        raise ValidationError("Goal title cannot be null.")
    return goal_out(
        service.update(
            goal_id,
            **payload.model_dump(),
            fields=payload.model_fields_set,
            request_id=request.state.request_id,
        )
    )


@router.post("/goals/{goal_id}/move", response_model=GoalOut)
def move_goal(
    goal_id: UUID,
    payload: GoalMove,
    request: Request,
    service: Annotated[GoalService, Depends(get_goal_service)],
) -> GoalOut:
    goal = service.move(goal_id, **payload.model_dump(), request_id=request.state.request_id)
    return goal_out(goal)


@router.post("/goals/{goal_id}/archive", response_model=GoalOut)
def archive_goal(
    goal_id: UUID, request: Request, service: Annotated[GoalService, Depends(get_goal_service)]
) -> GoalOut:
    return goal_out(service.archive(goal_id, request.state.request_id))


@router.post("/projects/{project_id}/tasks", response_model=TaskOut, status_code=201)
def create_task(
    project_id: UUID,
    payload: TaskCreate,
    request: Request,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> TaskOut:
    task = service.create(project_id, **payload.model_dump(), request_id=request.state.request_id)
    return task_out(task)


@router.post("/projects/{project_id}/tasks/batch", response_model=list[TaskOut], status_code=201)
def create_task_batch(
    project_id: UUID,
    payload: Annotated[list[TaskCreate], Body(min_length=1, max_length=30)],
    request: Request,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> list[TaskOut]:
    tasks = service.create_many(project_id, [item.model_dump() for item in payload],
                                request_id=request.state.request_id)
    return [task_out(task) for task in tasks]


@router.get("/projects/{project_id}/tasks", response_model=TaskListOut)
def list_tasks(
    project_id: UUID,
    service: Annotated[TaskService, Depends(get_task_service)],
    goal_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[TaskStatus | None, Query()] = None,
    priority: Annotated[int | None, Query()] = None,
    due_before: Annotated[datetime | None, Query()] = None,
    due_after: Annotated[datetime | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TaskListOut:
    items, total = service.list(
        project_id,
        goal_id=goal_id,
        status=status,
        priority=priority,
        due_before=due_before,
        due_after=due_after,
        limit=limit,
        offset=offset,
    )
    return TaskListOut(items=[task_out(t) for t in items], total=total, limit=limit, offset=offset)


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: UUID, service: Annotated[TaskService, Depends(get_task_service)]) -> TaskOut:
    return task_out(service.get(task_id))


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(
    task_id: UUID,
    payload: TaskUpdate,
    request: Request,
    service: Annotated[TaskService, Depends(get_task_service)],
) -> TaskOut:
    fields = payload.model_fields_set - {"expected_revision"}
    if not fields:
        raise ValidationError("At least one task field must be provided.")
    if "title" in payload.model_fields_set and payload.title is None:
        raise ValidationError("Task title cannot be null.")
    return task_out(
        service.update(
            task_id,
            **payload.model_dump(exclude={"expected_revision"}),
            **(
                {"expected_revision": payload.expected_revision}
                if "expected_revision" in payload.model_fields_set
                else {}
            ),
            fields=fields,
            request_id=request.state.request_id,
        )
    )


async def task_revision_input(
    request: Request,
    payload: Annotated[TaskRevision | None, Body(json_schema_extra=_non_null_task_input)] = None,
):
    if payload is None:
        if await request.body():
            raise ValidationError("Task operation body must be an object.")
        return {}
    return payload.model_dump(exclude_unset=True)


@router.post("/tasks/{task_id}/complete", response_model=TaskOut)
def complete_task(
    task_id: UUID,
    request: Request,
    service: Annotated[TaskService, Depends(get_task_service)],
    revision: Annotated[dict, Depends(task_revision_input)],
) -> TaskOut:
    return task_out(service.complete(task_id, request.state.request_id, **revision))


@router.post("/tasks/{task_id}/archive", response_model=TaskOut)
def archive_task(
    task_id: UUID,
    request: Request,
    service: Annotated[TaskService, Depends(get_task_service)],
    revision: Annotated[dict, Depends(task_revision_input)],
) -> TaskOut:
    return task_out(service.archive(task_id, request.state.request_id, **revision))
