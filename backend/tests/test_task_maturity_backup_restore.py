"""Step 5F: isolated historical/current backups and post-Restore wire writes."""

import asyncio
import base64
import json
import os
import pickle
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from sqlalchemy import MetaData, Table, event, select
from sqlalchemy.exc import OperationalError
from test_migration_0008 import NOW, upgrade
from test_task_maturity_api import http_wire
from test_task_maturity_services import patch

from app.api.dependencies import get_task_service
from app.application.backup import create_backup
from app.application.restore import RestoreService, check_restore_startup
from app.application.work import TaskService
from app.domain.common import InternalError
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import ActivityRow, ProjectRow
from app.infrastructure.work import SqlAlchemyWorkUnitOfWork
from app.main import app
from app.paths import ensure_app_paths


def snapshot(database):
    with closing(sqlite3.connect(database)) as db:
        return {
            name: sorted(db.execute(f'SELECT * FROM "{name}"').fetchall(), key=repr)
            for (name,) in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        }


@pytest.mark.parametrize("source", ["0007", "0008", "0009"])
@pytest.mark.parametrize("first", ["http", "mcp"])
def test_restore_preserves_rows_and_post_restart_http_stdio_contract(
    tmp_path, monkeypatch, source, first
):
    paths = ensure_app_paths(tmp_path / "synthetic-root")
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(paths.root))
    engine = create_sqlite_engine(paths.database)
    project_id, task_id = uuid4(), uuid4()
    try:
        upgrade(engine, source)
        factory = make_session_factory(engine)
        with factory.begin() as db:
            db.add(
                ProjectRow(
                    id=str(project_id),
                    name="synthetic",
                    status="ACTIVE",
                    created_at=NOW.isoformat(),
                    updated_at=NOW.isoformat(),
                )
            )
            db.flush()
            table = Table("tasks", MetaData(), autoload_with=db.connection())
            values = dict(
                id=str(task_id),
                project_id=str(project_id),
                title="original",
                status="BLOCKED",
                priority=3,
                sort_order=0,
                created_at=NOW.isoformat(),
                updated_at=NOW.isoformat(),
            )
            if source == "0009":
                values.update(
                    block_reason="過去の理由\n保持",
                    ownership="AI",
                    next_action="Task固有の行動",
                    revision=7,
                )
            db.execute(table.insert().values(**values))
        historical = snapshot(paths.database)
        package = create_backup(paths.database, paths.artifacts, paths.backups).package_path
        # Build the expected migration result separately from Restore itself.
        upgrade(engine, "0011")
        expected = snapshot(paths.database)
        service = TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))
        original = service.get(task_id)
        assert original.revision == (7 if source == "0009" else 1)
        patch(service, task_id, title="changed after backup")
        engine.dispose()
        restored = RestoreService(paths).restore(package)
        assert restored.status == "COMPLETED", restored
        assert restored.restart_required and not restored.manual_recovery_required
        assert len(restored.emergency_backup_ids) == 2
        assert snapshot(paths.database) == expected
        assert historical["projects"] == expected["projects"]
        with closing(sqlite3.connect(paths.database)) as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        # Explicit successful-startup acknowledgement; browser restart/token checks
        # are covered independently by the preserved Step 5E real-browser evidence.
    finally:
        engine.dispose()

    run_restarted(post_restore_wire, paths.root, task_id, original, first)


def run_restarted(target, *args):
    code = (
        "import sys,base64,pickle; "
        "sys.path.insert(0,sys.argv[1]); "
        "import test_task_maturity_backup_restore as test; "
        "getattr(test,sys.argv[2])(*pickle.loads(base64.b64decode(sys.argv[3])))"
    )
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            code,
            str(Path(__file__).parent),
            target.__name__,
            base64.b64encode(pickle.dumps(args)).decode("ascii"),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=150,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    assert result.returncode == 0, result.stderr + result.stdout


def post_restore_wire(root, task_id, original, first):
    os.environ["AI_PROJECT_OS_DATA_DIR"] = str(root)
    check_restore_startup(root)
    paths = ensure_app_paths(root)
    engine = create_sqlite_engine(paths.database)
    factory = make_session_factory(engine)
    service = TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))
    app.dependency_overrides[get_task_service] = lambda: service
    url = f"/api/v1/tasks/{task_id}"
    revision = original.revision

    async def exercise(http):
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "app.mcp.server"],
            cwd=str(Path(__file__).parents[1]),
            env={**os.environ, "AI_PROJECT_OS_DATA_DIR": str(paths.root)},
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = {t.name: t for t in (await session.list_tools()).tools}
                assert len(tools) == 23
                assert (
                    len(
                        tools["record_work_session"].inputSchema["properties"]["payload"][
                            "discriminator"
                        ]["mapping"]
                    )
                    == 8
                )

                async def mcp_update(payload, conflict=False):
                    result = await session.call_tool(
                        "update_task", {"payload": {"task_id": str(task_id), **payload}}
                    )
                    data = result.structuredContent
                    if data is None:
                        data = json.loads(result.content[0].text)
                    if conflict:
                        assert data["ok"] is False and data["error"]["code"] == "CONFLICT"
                    else:
                        assert not result.isError and not (
                            isinstance(data, dict) and data.get("ok") is False
                        ), data
                    return data

                before = http("GET", url)[1]
                assert before["revision"] == revision
                assert datetime.fromisoformat(before["created_at"]) == original.created_at
                for field in ("block_reason", "next_action"):
                    assert before[field] == getattr(original, field)
                assert before["ownership"] == original.ownership.value
                payload = {"next_action": "after restore", "expected_revision": revision}
                if first == "http":
                    assert http("PATCH", url, payload)[1]["revision"] == revision + 1
                    await mcp_update(payload, conflict=True)
                else:
                    assert (await mcp_update(payload))["revision"] == revision + 1
                    code, rejected = http("PATCH", url, payload)
                    assert code == 409 and rejected["error"]["code"] == "CONFLICT"
                current = http("GET", url)[1]
                noop = {"next_action": "after restore", "expected_revision": revision + 1}
                assert http("PATCH", url, noop) == (200, current)
                assert await mcp_update(noop) == current
                await mcp_update(payload, conflict=True)
                # Legacy same-value PATCH remains a real write.
                assert (
                    http("PATCH", url, {"title": current["title"]})[1]["revision"] == revision + 2
                )
                assert (await mcp_update({"title": current["title"]}))["revision"] == revision + 3
                for operation, expected_revision in (
                    ("complete", revision + 3),
                    ("archive", revision + 4),
                ):
                    code, changed = http(
                        "POST", url + "/" + operation, {"expected_revision": expected_revision}
                    )
                    assert code == 200 and changed["revision"] == expected_revision + 1
                    assert (
                        http(
                            "POST", url + "/" + operation, {"expected_revision": expected_revision}
                        )[0]
                        == 409
                    )
                    assert http(
                        "POST", url + "/" + operation, {"expected_revision": expected_revision + 1}
                    ) == (200, changed)
                with factory() as db:
                    audits = db.scalars(
                        select(ActivityRow)
                        .where(ActivityRow.target_id == str(task_id))
                        .order_by(ActivityRow.created_at)
                    ).all()
                    assert len(audits) == 5
                    for offset, audit in enumerate(audits, 1):
                        assert json.loads(audit.before_json)["revision"] == revision + offset - 1
                        assert json.loads(audit.after_json)["revision"] == revision + offset
                    assert audits[0].actor_type == ("OWNER" if first == "http" else "AI_AGENT")
                    assert all(a.user_approved is None for a in audits)

    try:
        with http_wire() as http:
            asyncio.run(asyncio.wait_for(exercise(http), timeout=120))
    finally:
        engine.dispose()


def test_activity_flush_failure_after_restore_is_atomic(tmp_path, monkeypatch):
    paths = ensure_app_paths(tmp_path / "synthetic-atomic")
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(paths.root))
    engine = create_sqlite_engine(paths.database)
    try:
        upgrade(engine, "0011")
        factory = make_session_factory(engine)
        from app.application.projects import ProjectService
        from app.infrastructure.projects import SqlAlchemyProjectUnitOfWork

        project = ProjectService(lambda: SqlAlchemyProjectUnitOfWork(factory)).create(
            name="synthetic", description=None
        )
        service = TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))
        task = service.create(
            project.id,
            goal_id=None,
            title="task",
            description=None,
            priority=3,
            due_at=None,
            ownership="AI",
            next_action="before",
        )
        package = create_backup(paths.database, paths.artifacts, paths.backups).package_path
        engine.dispose()
        assert RestoreService(paths).restore(package).status == "COMPLETED"
    finally:
        engine.dispose()
    run_restarted(post_restore_atomic, paths.root, task.id)


def post_restore_atomic(root, task_id):
    os.environ["AI_PROJECT_OS_DATA_DIR"] = str(root)
    check_restore_startup(root)
    paths = ensure_app_paths(root)
    engine = create_sqlite_engine(paths.database)
    factory = make_session_factory(engine)
    service = TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))
    before = snapshot(paths.database)

    def fail_activity(session, flush_context, instances):
        if any(isinstance(row, ActivityRow) for row in session.new):
            raise OperationalError("injected", {}, Exception("synthetic Activity flush failure"))

    event.listen(factory.class_, "before_flush", fail_activity)
    try:
        with pytest.raises(InternalError):
            patch(service, UUID(str(task_id)), next_action="must rollback", expected_revision=1)
        assert snapshot(paths.database) == before
    finally:
        event.remove(factory.class_, "before_flush", fail_activity)
        engine.dispose()
