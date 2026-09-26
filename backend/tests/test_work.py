from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.application.projects import ProjectService
from app.application.work import GoalService, TaskService
from app.domain.common import InvalidStateError, ValidationError
from app.domain.status import GoalStatus, TaskStatus
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import ActivityRow, Base
from app.infrastructure.projects import SqlAlchemyProjectUnitOfWork
from app.infrastructure.work import SqlAlchemyWorkUnitOfWork


@pytest.fixture
def services(tmp_path):
    engine = create_sqlite_engine(tmp_path / "work.db")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    projects = ProjectService(lambda: SqlAlchemyProjectUnitOfWork(factory))
    goals = GoalService(lambda: SqlAlchemyWorkUnitOfWork(factory))
    tasks = TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))
    return projects, goals, tasks, factory


def make_project(projects, name):
    return projects.create(name=name, description=None)


def test_goal_tree_move_cycle_cross_project_and_activity(services):
    projects, goals, _tasks, factory = services
    p1, p2 = make_project(projects, "P1"), make_project(projects, "P2")
    root = goals.create(
        p1.id,
        parent_goal_id=None,
        title="Root",
        description=None,
        current_state="now",
        completion_criteria="done",
        priority=100,
    )
    child = goals.create(
        p1.id,
        parent_goal_id=root.id,
        title="Child",
        description=None,
        current_state=None,
        completion_criteria=None,
        priority=50,
    )
    grandchild = goals.create(
        p1.id,
        parent_goal_id=child.id,
        title="Grand",
        description=None,
        current_state=None,
        completion_criteria=None,
        priority=10,
    )

    tree = goals.tree(p1.id)
    assert tree[0]["goal"].id == root.id
    assert tree[0]["children"][0]["goal"].id == child.id

    with pytest.raises(ValidationError, match="own parent"):
        goals.move(root.id, parent_goal_id=root.id, sort_order=0)
    with pytest.raises(ValidationError, match="cycle"):
        goals.move(root.id, parent_goal_id=grandchild.id, sort_order=0)

    other = goals.create(
        p2.id,
        parent_goal_id=None,
        title="Other",
        description=None,
        current_state=None,
        completion_criteria=None,
        priority=1,
    )
    with pytest.raises(ValidationError, match="same project"):
        goals.move(child.id, parent_goal_id=other.id, sort_order=0)

    completed = goals.update(
        child.id,
        title=None,
        description=None,
        current_state=None,
        completion_criteria=None,
        status=GoalStatus.COMPLETED,
        priority=None,
        fields={"status"},
    )
    assert completed.completed_at is not None
    archived = goals.archive(child.id)
    assert archived.status is GoalStatus.ARCHIVED
    assert archived.archived_at is not None

    with factory() as session:
        ops = [
            row.operation
            for row in session.scalars(
                select(ActivityRow).where(ActivityRow.target_type == "GOAL")
            ).all()
        ]
    assert {"GOAL_CREATE", "GOAL_UPDATE", "GOAL_ARCHIVE"} <= set(ops)


def test_task_states_completion_cross_project_archive_and_activity(services):
    projects, goals, tasks, factory = services
    p1, p2 = make_project(projects, "P1"), make_project(projects, "P2")
    g1 = goals.create(
        p1.id,
        parent_goal_id=None,
        title="G1",
        description=None,
        current_state=None,
        completion_criteria=None,
        priority=1,
    )
    g2 = goals.create(
        p2.id,
        parent_goal_id=None,
        title="G2",
        description=None,
        current_state=None,
        completion_criteria=None,
        priority=1,
    )

    with pytest.raises(ValidationError, match="same project"):
        tasks.create(p1.id, goal_id=g2.id, title="Bad", description=None, priority=1, due_at=None)

    task = tasks.create(
        p1.id,
        goal_id=g1.id,
        title="Task",
        description=None,
        priority=100,
        due_at=datetime(2030, 1, 1, tzinfo=UTC),
    )
    assert task.status is TaskStatus.TODO

    active = tasks.update(
        task.id,
        title=None,
        description=None,
        status=TaskStatus.IN_PROGRESS,
        priority=None,
        due_at=None,
        goal_id=None,
        fields={"status"},
    )
    assert active.status is TaskStatus.IN_PROGRESS

    completed = tasks.complete(task.id)
    assert completed.status is TaskStatus.COMPLETED
    assert completed.completed_at is not None

    with pytest.raises(InvalidStateError):
        tasks.update(
            task.id,
            title=None,
            description=None,
            status=TaskStatus.BLOCKED,
            priority=None,
            due_at=None,
            goal_id=None,
            fields={"status"},
        )

    reopened = tasks.update(
        task.id,
        title=None,
        description=None,
        status=TaskStatus.TODO,
        priority=None,
        due_at=None,
        goal_id=None,
        fields={"status"},
    )
    assert reopened.completed_at is None

    archived = tasks.archive(task.id)
    assert archived.archived_at is not None
    with pytest.raises(InvalidStateError):
        tasks.update(
            task.id,
            title="No",
            description=None,
            status=None,
            priority=None,
            due_at=None,
            goal_id=None,
            fields={"title"},
        )

    with factory() as session:
        ops = [
            row.operation
            for row in session.scalars(
                select(ActivityRow).where(ActivityRow.target_type == "TASK")
            ).all()
        ]
    assert {"TASK_CREATE", "TASK_UPDATE", "TASK_COMPLETE", "TASK_ARCHIVE"} <= set(ops)


def test_goal_task_not_found_project(services):
    _projects, goals, tasks, _factory = services
    with pytest.raises(Exception) as goal_error:
        goals.create(
            uuid4(),
            parent_goal_id=None,
            title="x",
            description=None,
            current_state=None,
            completion_criteria=None,
            priority=1,
        )
    assert getattr(goal_error.value, "code", None) == "NOT_FOUND"
    with pytest.raises(Exception) as task_error:
        tasks.create(uuid4(), goal_id=None, title="x", description=None, priority=1, due_at=None)
    assert getattr(task_error.value, "code", None) == "NOT_FOUND"
