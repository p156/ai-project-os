import asyncio
import json
from dataclasses import replace

import pytest
from fastapi import Request
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError

from app.api.errors import app_error_handler
from app.application.projects import ProjectService
from app.application.work import TaskService
from app.domain.common import (
    ActorType,
    ConflictError,
    InternalError,
    InvalidStateError,
    ValidationError,
)
from app.domain.status import TaskStatus
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import ActivityRow, Base, TaskRow
from app.infrastructure.projects import SqlAlchemyProjectUnitOfWork
from app.infrastructure.work import SqlAlchemyTaskRepository, SqlAlchemyWorkUnitOfWork


@pytest.fixture
def maturity(tmp_path):
    engine = create_sqlite_engine(tmp_path / "maturity.sqlite3")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    project = ProjectService(lambda: SqlAlchemyProjectUnitOfWork(factory)).create(
        name="isolated", description=None
    )
    service = TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))
    task = service.create(
        project.id,
        goal_id=None,
        title="Task",
        description=None,
        priority=5,
        due_at=None,
        block_reason="past reason",
        ownership="AI",
        next_action="next",
    )
    yield engine, factory, service, task
    engine.dispose()


def patch(service, task_id, **kwargs):
    controls = {
        key: kwargs.pop(key)
        for key in ("expected_revision", "actor_type", "request_id")
        if key in kwargs
    }
    values = dict(
        title=None, description=None, status=None, priority=None, due_at=None, goal_id=None
    )
    return service.update(task_id, **(values | kwargs), fields=set(kwargs), **controls)


def activities(factory, task):
    with factory() as session:
        return session.scalars(
            select(ActivityRow)
            .where(ActivityRow.target_id == str(task.id))
            .order_by(ActivityRow.created_at)
        ).all()


def state(factory, task):
    with factory() as session:
        row = session.get(TaskRow, str(task.id))
        return {column.name: getattr(row, column.name) for column in TaskRow.__table__.columns}


def test_writers_revision_noops_and_actor_audit(maturity):
    _, factory, service, task = maturity
    assert task.revision == 1
    assert activities(factory, task)[0].actor_type == "OWNER"  # ownership=AI is independent
    legacy = patch(service, task.id, title="Task", request_id="old-write")
    assert legacy.revision == 2 and legacy.updated_at > task.updated_at
    mixed = patch(service, task.id, title="Task", ownership="AI", expected_revision=2)
    assert mixed.revision == 3
    no_op = patch(service, task.id, block_reason=" past reason\r\n", expected_revision=3)
    assert no_op == mixed and len(activities(factory, task)) == 3
    changed = patch(
        service, task.id, ownership="HUMAN", expected_revision=3, actor_type=ActorType.AI_AGENT
    )
    assert changed.revision == 4
    completed = service.complete(task.id, expected_revision=4)
    assert completed.revision == 5 and service.complete(task.id, expected_revision=5) == completed
    archived = service.archive(task.id, expected_revision=5)
    assert archived.revision == 6 and service.archive(task.id, expected_revision=6) == archived
    assert (archived.block_reason, archived.ownership.value, archived.next_action) == (
        "past reason",
        "HUMAN",
        "next",
    )
    history = activities(factory, task)
    assert len(history) == 6
    for revision, row in enumerate(history, 1):
        after = json.loads(row.after_json)
        assert after["revision"] == revision
        assert {"block_reason", "ownership", "next_action"} <= set(after)
        assert row.user_approved is None
        if revision > 1:
            assert json.loads(row.before_json)["revision"] == revision - 1
    assert history[3].actor_type == "AI_AGENT"
    assert json.loads(history[3].after_json)["ownership"] == "HUMAN"
    assert history[1].request_id == "old-write"


@pytest.mark.parametrize(
    "field,value", [("block_reason", None), ("next_action", None), ("ownership", "AI")]
)
def test_new_fields_require_expected_even_null_or_same(maturity, field, value):
    _, factory, service, task = maturity
    before = state(factory, task)
    with pytest.raises(ValidationError, match="required"):
        patch(service, task.id, **{field: value})
    assert state(factory, task) == before and len(activities(factory, task)) == 1


@pytest.mark.parametrize("expected", [None, True, False, "1", 1.0, 0, -1])
@pytest.mark.parametrize("operation", ["update", "complete", "archive"])
def test_invalid_expected_rejected_without_write(maturity, expected, operation):
    _, factory, service, task = maturity
    before = state(factory, task)
    with pytest.raises(ValidationError):
        if operation == "update":
            patch(service, task.id, next_action="new", expected_revision=expected)
        else:
            getattr(service, operation)(task.id, expected_revision=expected)
    assert state(factory, task) == before and len(activities(factory, task)) == 1


@pytest.mark.parametrize(
    "operation",
    ["new_noop", "legacy_noop", "complete", "archive", "archived_complete", "archived_update"],
)
def test_stale_before_noop_and_state_validation(maturity, operation):
    _, factory, service, task = maturity
    if operation == "complete":
        service.complete(task.id)
    elif operation in {"archive", "archived_complete", "archived_update"}:
        service.archive(task.id)
    else:
        patch(service, task.id, title="Task")
    before, count = state(factory, task), len(activities(factory, task))
    with pytest.raises(ConflictError):
        if operation in {"new_noop", "archived_update"}:
            patch(service, task.id, next_action="next", expected_revision=1)
        elif operation == "legacy_noop":
            patch(service, task.id, title="Task", expected_revision=1)
        else:
            getattr(service, "complete" if operation == "archived_complete" else operation)(
                task.id, expected_revision=1
            )
    assert state(factory, task) == before and len(activities(factory, task)) == count


def test_old_noops_archived_complete_rejection_and_maturity_clear(maturity):
    _, factory, service, task = maturity
    cleared = patch(service, task.id, block_reason=None, next_action=None, expected_revision=1)
    assert cleared.block_reason is None and cleared.next_action is None and cleared.revision == 2
    blocked = patch(service, task.id, status=TaskStatus.BLOCKED)
    assert blocked.block_reason is None
    complete = service.complete(task.id)
    assert service.complete(task.id) == complete
    archived = service.archive(task.id)
    assert service.archive(task.id) == archived
    before = state(factory, task)
    with pytest.raises(InvalidStateError):
        service.complete(task.id)
    assert state(factory, task) == before


def test_conditional_predicate_and_limited_update_columns(maturity):
    engine, factory, service, task = maturity
    statements = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("UPDATE tasks"):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        patch(service, task.id, title="changed")
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert len(statements) == 1
    sql = statements[0]
    assert "tasks.revision = ?" in sql.split("WHERE")[1]
    assignments = sql.split(" SET ")[1].split(" WHERE ")[0]
    assert {part.split("=")[0].strip() for part in assignments.split(",")} == {
        "title",
        "revision",
        "updated_at",
    }
    before = state(factory, task)
    with pytest.raises(ConflictError):
        with SqlAlchemyWorkUnitOfWork(factory) as uow:
            uow.begin_task_write()
            uow.tasks.save_conditional(
                replace(task, revision=2, title="stale"),
                revision=1,
                fields={"title", "updated_at", "revision"},
            )
    assert state(factory, task) == before and len(activities(factory, task)) == 2


@pytest.mark.parametrize("operation", ["create", "update", "complete", "archive"])
@pytest.mark.parametrize("failure", ["task_save", "activity_flush", "commit"])
def test_atomic_rollback_failure_injection(maturity, monkeypatch, operation, failure):
    engine, factory, service, task = maturity
    before = state(factory, task)
    history = len(activities(factory, task))
    observed = []

    def observe_sql(conn, cursor, statement, parameters, context, executemany):
        observed.append(statement)

    event.listen(engine, "after_cursor_execute", observe_sql)

    def fail(message):
        raise OperationalError("injected", {}, Exception(message))

    if failure == "task_save":
        method = "add" if operation == "create" else "save_conditional"
        original = getattr(SqlAlchemyTaskRepository, method)

        def save_then_fail(self, *args, **kwargs):
            original(self, *args, **kwargs)
            fail("after Task SQL")

        monkeypatch.setattr(SqlAlchemyTaskRepository, method, save_then_fail)
    elif failure == "activity_flush":

        def after_flush(session, flush_context):
            if any(
                isinstance(row, ActivityRow) and row.target_type == "TASK" for row in session.new
            ):
                fail("after Activity INSERT")

        event.listen(factory, "after_flush", after_flush)
    else:

        def before_commit(connection):
            fail("before DBAPI commit")

        event.listen(engine, "commit", before_commit)
    try:
        with pytest.raises(InternalError):
            if operation == "create":
                service.create(
                    task.project_id,
                    goal_id=None,
                    title="must rollback",
                    description=None,
                    priority=1,
                    due_at=None,
                )
            elif operation == "update":
                patch(service, task.id, next_action="must rollback", expected_revision=1)
            else:
                getattr(service, operation)(task.id, expected_revision=1)
    finally:
        event.remove(engine, "after_cursor_execute", observe_sql)
        if failure == "activity_flush":
            event.remove(factory, "after_flush", after_flush)
        elif failure == "commit":
            event.remove(engine, "commit", before_commit)
    assert any(s.startswith(("UPDATE tasks", "INSERT INTO tasks")) for s in observed)
    if failure != "task_save":
        assert any(s.startswith("INSERT INTO activities") for s in observed)
    assert state(factory, task) == before
    assert len(activities(factory, task)) == history
    with factory() as session:
        assert len(session.scalars(select(TaskRow)).all()) == 1
    # No leaked lock/transaction; an explicit later Owner decision can succeed.
    monkeypatch.undo()
    assert patch(service, task.id, title="after rollback").revision == 2


@pytest.mark.parametrize("field", ["revision", "actor_type", "user_approved", "unknown"])
def test_unknown_or_server_owned_fields_rejected(maturity, field):
    _, factory, service, task = maturity
    with pytest.raises(ValidationError):
        service.update(
            task.id,
            title=None,
            description=None,
            status=None,
            priority=None,
            due_at=None,
            goal_id=None,
            fields={"next_action", field},
            next_action="bad",
            expected_revision=1,
        )
    assert state(factory, task)["revision"] == 1


def test_conflict_uses_existing_http_409_mapping(maturity):
    _, _, service, task = maturity
    patch(service, task.id, title="advanced")
    with pytest.raises(ConflictError) as failure:
        patch(service, task.id, next_action="stale", expected_revision=1)
    response = asyncio.run(app_error_handler(Request({"type": "http"}), failure.value))
    assert response.status_code == 409
    assert json.loads(response.body)["error"]["code"] == "CONFLICT"


def test_existing_http_and_mcp_writers_use_revision_and_keep_maturity(maturity, monkeypatch):
    from fastapi.testclient import TestClient

    from app.api.dependencies import get_task_service
    from app.main import app
    from app.mcp import server
    from app.security.session import SESSION_TOKEN

    _, factory, service, task = maturity
    monkeypatch.setattr(server, "get_task_service", lambda: service)
    app.dependency_overrides[get_task_service] = lambda: service
    try:
        with TestClient(app, headers={"Authorization": f"Bearer {SESSION_TOKEN}"}) as client:
            created = client.post(
                f"/api/v1/projects/{task.project_id}/tasks", json={"title": "HTTP"}
            )
            assert created.status_code == 201
            from uuid import UUID

            assert service.get(UUID(created.json()["id"])).revision == 1
            response = client.patch(f"/api/v1/tasks/{task.id}", json={"title": task.title})
            assert response.status_code == 200 and service.get(task.id).revision == 2
            updated = server.update_task(server.UpdateTask(task_id=task.id, title="MCP legacy"))
            assert updated.title == "MCP legacy"
            assert service.get(task.id).revision == 3
            for operation, revision in [
                ("complete", 4),
                ("complete", 4),
                ("archive", 5),
                ("archive", 5),
            ]:
                assert client.post(f"/api/v1/tasks/{task.id}/{operation}").status_code == 200
                assert service.get(task.id).revision == revision
            ai_task = server.create_task(
                server.WriteTask(project_id=task.project_id, title="MCP created")
            )
            saved = service.get(ai_task.id)
            assert saved.revision == 1 and saved.ownership.value == "UNASSIGNED"
            assert activities(factory, saved)[0].actor_type == "AI_AGENT"
    finally:
        app.dependency_overrides.pop(get_task_service, None)
    saved = state(factory, task)
    assert saved["next_action"] == "next" and saved["ownership"] == "AI"
    rows = activities(factory, task)
    assert len(rows) == 5 and rows[2].actor_type == "AI_AGENT"


def test_backup_restore_revision_then_new_process_cas(tmp_path, monkeypatch):
    import subprocess
    import sys

    from alembic import command

    from app.application.backup import create_backup
    from app.application.restore import RestoreService
    from app.infrastructure.migrations import migration_config
    from app.paths import ensure_app_paths

    root = tmp_path / "isolated-restore"
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(root))
    paths = ensure_app_paths(root)
    command.upgrade(migration_config(), "head")
    engine = create_sqlite_engine(paths.database)
    factory = make_session_factory(engine)
    project = ProjectService(lambda: SqlAlchemyProjectUnitOfWork(factory)).create(
        name="restore", description=None
    )
    service = TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))
    task = service.create(
        project.id,
        goal_id=None,
        title="Task",
        description=None,
        priority=1,
        due_at=None,
        block_reason="kept reason",
        ownership="HUMAN",
        next_action="kept next",
    )
    saved = patch(service, task.id, title="snapshot")
    assert saved.revision == 2
    package = create_backup(paths.database, paths.artifacts, paths.backups).package_path
    patch(service, task.id, title="after snapshot")
    result = RestoreService(paths).restore(package)
    assert result.status == "COMPLETED" and result.restart_required
    with pytest.raises(ConflictError):
        service.get(task.id)
    script = """
from pathlib import Path
from uuid import UUID
import sys
from app.application.restore import check_restore_startup
from app.application.work import TaskService
from app.infrastructure.db import create_sqlite_engine,make_session_factory
from app.infrastructure.work import SqlAlchemyWorkUnitOfWork
from app.infrastructure.models import ActivityRow
from sqlalchemy import select
root=Path(sys.argv[1]); check_restore_startup(root)
f=make_session_factory(create_sqlite_engine(root/'data/project-os.sqlite3'))
s=TaskService(lambda:SqlAlchemyWorkUnitOfWork(f)); t=s.get(UUID(sys.argv[2]))
assert t.revision==2 and t.title=='snapshot'
assert (t.block_reason,t.ownership.value,t.next_action)==('kept reason','HUMAN','kept next')
with f() as session:
 assert len(session.scalars(select(ActivityRow).where(ActivityRow.target_id==str(t.id))).all())==2
u=s.update(
 t.id,title='after restore',description=None,status=None,priority=None,
 due_at=None,goal_id=None,fields={'title'},expected_revision=2
)
assert u.revision==3
with f() as session:
 assert len(session.scalars(select(ActivityRow).where(ActivityRow.target_id==str(t.id))).all())==3
"""
    subprocess.run([sys.executable, "-c", script, str(root), str(task.id)], check=True, timeout=30)
    assert not RestoreService(paths).marker.exists()
    with pytest.raises(ConflictError):
        service.get(task.id)
    engine.dispose()
