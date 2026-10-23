import asyncio
import json
import os
import sys
from pathlib import Path
from uuid import UUID

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from sqlalchemy import select
from test_task_maturity_api import INVALID, http_wire

from app.api.dependencies import get_task_service
from app.application.projects import ProjectService
from app.application.work import TaskService
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.migrations import migrate_working_database
from app.infrastructure.models import ActivityRow, TaskRow, WorkSessionRow
from app.infrastructure.projects import SqlAlchemyProjectUnitOfWork
from app.infrastructure.work import SqlAlchemyWorkUnitOfWork
from app.main import app
from app.paths import ensure_app_paths


@pytest.fixture
def stdio_case(tmp_path, monkeypatch):
    paths = ensure_app_paths(tmp_path / "stdio-root")
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(paths.root))
    migrate_working_database(paths.database)
    engine = create_sqlite_engine(paths.database)
    factory = make_session_factory(engine)
    project = ProjectService(lambda: SqlAlchemyProjectUnitOfWork(factory)).create(
        name="wire", description=None
    )
    service = TaskService(lambda: SqlAlchemyWorkUnitOfWork(factory))
    monkeypatch.setitem(app.dependency_overrides, get_task_service, lambda: service)
    yield paths, project, factory
    engine.dispose()


@pytest.mark.parametrize("first", ["http", "mcp"])
def test_actual_stdio_task_writes_reads_and_cross_http_cas(stdio_case, first):
    paths, project, factory = stdio_case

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
                listing = await session.list_tools()
                tools = {t.name: t for t in listing.tools}
                assert len(tools) == 23
                schema = tools["update_task"].inputSchema
                payload_ref = schema["properties"]["payload"]["$ref"].split("/")[-1]
                update_schema = schema["$defs"][payload_ref]
                expected = update_schema["properties"]["expected_revision"]
                assert expected["type"] == "integer" and expected["exclusiveMinimum"] == 0
                assert "anyOf" not in expected and "default" not in expected
                assert "expected_revision" not in update_schema.get("required", [])
                assert "anyOf" not in update_schema["properties"]["ownership"]
                actions = tools["record_work_session"].inputSchema["properties"]["payload"][
                    "discriminator"
                ]["mapping"]
                assert len(actions) == 8
                assert (
                    not {
                        "complete_task",
                        "archive_task",
                        "activate_decision",
                        "owner_decisions",
                        "execute_sql",
                    }
                    & tools.keys()
                )
                seen = set()

                async def call(name, payload, *, error=None, wrapped=True):
                    args = {"payload": payload} if wrapped else payload
                    result = await session.call_tool(name, args)
                    request_id = result.meta["request_id"]
                    assert UUID(request_id) and request_id not in seen
                    seen.add(request_id)
                    data = result.structuredContent
                    if data is None:
                        data = json.loads(result.content[0].text)
                    if error:
                        assert data["ok"] is False and data["error"]["code"] == error, data
                    else:
                        assert not result.isError and not (
                            isinstance(data, dict) and data.get("ok") is False
                        ), data
                    return data

                task = await call(
                    "create_task",
                    {
                        "project_id": str(project.id),
                        "title": "stdio",
                        "block_reason": " reason\r\nline ",
                        "ownership": "HUMAN",
                        "next_action": "task action",
                    },
                )
                assert task["revision"] == 1 and task["block_reason"] == "reason\nline"
                identifier = task["id"]
                url = f"/api/v1/tasks/{identifier}"
                assert http("GET", url)[1]["revision"] == 1
                started = await call(
                    "record_work_session",
                    {"action": "START", "project_id": str(project.id), "purpose": "isolated"},
                )
                await call(
                    "record_work_session",
                    {
                        "action": "HANDOFF",
                        "project_id": str(project.id),
                        "session_id": started["work_session_id"],
                        "handoff": {"schema_version": 1, "next_action": "handoff action"},
                    },
                )
                with factory() as db:
                    handoff = db.get(WorkSessionRow, started["work_session_id"]).handoff_json
                if first == "http":
                    assert (
                        http("PATCH", url, {"next_action": "HTTP winner", "expected_revision": 1})[
                            0
                        ]
                        == 200
                    )
                    await call(
                        "update_task",
                        {"task_id": identifier, "next_action": "loser", "expected_revision": 1},
                        error="CONFLICT",
                    )
                else:
                    winner = await call(
                        "update_task",
                        {
                            "task_id": identifier,
                            "next_action": "MCP winner",
                            "expected_revision": 1,
                        },
                    )
                    assert winner["revision"] == 2
                    status, error = http(
                        "PATCH", url, {"next_action": "loser", "expected_revision": 1}
                    )
                    assert status == 409 and error["error"]["code"] == "CONFLICT"
                current = http("GET", url)[1]
                noop = await call(
                    "update_task",
                    {
                        "task_id": identifier,
                        "next_action": current["next_action"],
                        "expected_revision": 2,
                    },
                )
                assert noop == current
                await call(
                    "update_task",
                    {
                        "task_id": identifier,
                        "next_action": current["next_action"],
                        "expected_revision": 1,
                    },
                    error="CONFLICT",
                )
                await call(
                    "update_task",
                    {"task_id": identifier, "next_action": None},
                    error="VALIDATION_ERROR",
                )
                legacy = await call("update_task", {"task_id": identifier, "title": "legacy"})
                assert (
                    legacy["revision"] == 3
                    and legacy["ownership"] == "HUMAN"
                    and legacy["next_action"] == current["next_action"]
                )
                assert http("PATCH", url, {"title": "legacy"})[1]["revision"] == 4
                listing = await call("list_tasks", {"project_id": str(project.id)}, wrapped=False)
                row = next(t for t in listing["result"] if t["id"] == identifier)
                assert row["revision"] == 4 and row["block_reason"] == "reason\nline"
                project_state = await call(
                    "get_project_state", {"project_id": str(project.id)}, wrapped=False
                )
                assert project_state["tasks"][0]["revision"] == 4
                old = await call("create_task", {"project_id": str(project.id), "title": "old"})
                assert old["revision"] == 1 and old["ownership"] == "UNASSIGNED"
                with factory() as db:
                    audits = db.scalars(
                        select(ActivityRow)
                        .where(ActivityRow.target_id == identifier)
                        .order_by(ActivityRow.created_at)
                    ).all()
                    assert len(audits) == 4
                    assert (
                        audits[0].actor_type == "AI_AGENT"
                        and json.loads(audits[0].after_json)["ownership"] == "HUMAN"
                    )
                    assert audits[1].actor_type == ("OWNER" if first == "http" else "AI_AGENT")
                    assert all(a.user_approved is None for a in audits)
                    assert (
                        db.get(WorkSessionRow, started["work_session_id"]).handoff_json == handoff
                    )

    with http_wire() as http:
        asyncio.run(asyncio.wait_for(exercise(http), timeout=120))


def test_actual_stdio_validation_boundaries_and_no_activity(stdio_case):
    paths, project, factory = stdio_case

    async def exercise():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "app.mcp.server"],
            cwd=str(Path(__file__).parents[1]),
            env={**os.environ, "AI_PROJECT_OS_DATA_DIR": str(paths.root)},
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                async def call(name, payload, error=False):
                    result = await session.call_tool(name, {"payload": payload})
                    data = result.structuredContent
                    assert UUID(result.meta["request_id"])
                    if error:
                        assert (
                            data["ok"] is False and data["error"]["code"] == "VALIDATION_ERROR"
                        ), data
                    else:
                        assert not result.isError and data.get("ok") is not False, data
                    return data

                task = await call(
                    "create_task",
                    {"project_id": str(project.id), "title": "unicode", "next_action": "😀" * 1000},
                )
                assert (
                    len(task["next_action"]) == 1000 and len(task["next_action"].encode()) == 4000
                )
                identifier = task["id"]
                for field, value in INVALID:
                    if isinstance(value, str) and any(0xD800 <= ord(c) <= 0xDFFF for c in value):
                        raw_invalid_unicode(paths, project.id, identifier, field, value)
                        continue
                    await call(
                        "create_task",
                        {"project_id": str(project.id), "title": "bad", field: value},
                        True,
                    )
                    await call(
                        "update_task",
                        {"task_id": identifier, field: value, "expected_revision": 1},
                        True,
                    )
                for expected in [None, True, False, "1", 1.0, 0, -1, [], {}]:
                    await call(
                        "update_task",
                        {
                            "task_id": identifier,
                            "next_action": "bad",
                            "expected_revision": expected,
                        },
                        True,
                    )
                for field in ["unknown", "revision", "actor_type", "user_approved"]:
                    await call(
                        "create_task",
                        {"project_id": str(project.id), "title": "bad", field: 1},
                        True,
                    )
                    await call(
                        "update_task",
                        {
                            "task_id": identifier,
                            "next_action": "bad",
                            "expected_revision": 1,
                            field: 1,
                        },
                        True,
                    )
                with factory() as db:
                    assert len(db.scalars(select(TaskRow)).all()) == 1
                    assert (
                        len(
                            db.scalars(
                                select(ActivityRow).where(ActivityRow.target_type == "TASK")
                            ).all()
                        )
                        == 1
                    )
                cleared = await call(
                    "update_task",
                    {
                        "task_id": identifier,
                        "next_action": None,
                        "block_reason": " \r\n",
                        "expected_revision": 1,
                    },
                )
                assert (
                    cleared["revision"] == 2
                    and cleared["next_action"] is None
                    and cleared["block_reason"] is None
                )
                noop = await call(
                    "update_task",
                    {"task_id": identifier, "next_action": " \t", "expected_revision": 2},
                )
                assert noop == cleared

    asyncio.run(asyncio.wait_for(exercise(), timeout=120))


def raw_invalid_unicode(paths, project_id, task_id, field, value):
    import subprocess
    from queue import Queue
    from threading import Thread

    with (paths.temp / "invalid-unicode-stderr.log").open("wb") as errors:
        process = subprocess.Popen(
            [sys.executable, "-m", "app.mcp.server"],
            cwd=Path(__file__).parents[1],
            env={**os.environ, "AI_PROJECT_OS_DATA_DIR": str(paths.root)},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=errors,
        )
        replies = Queue()
        notifications = []

        def reader():
            for line in process.stdout:
                replies.put(json.loads(line))

        def receive():
            # Server log notifications can precede a JSON-RPC response.
            while True:
                message = replies.get(timeout=10)
                if "method" not in message:
                    return message
                notifications.append(message)

        worker = Thread(target=reader, daemon=True)
        worker.start()

        def send(message):
            process.stdin.write((json.dumps(message, ensure_ascii=True) + "\n").encode("ascii"))
            process.stdin.flush()

        try:
            send(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-06-18",
                        "capabilities": {},
                        "clientInfo": {"name": "isolated-unicode-test", "version": "1"},
                    },
                }
            )
            assert receive()["id"] == 1
            send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            for request_id, name, payload in [
                (2, "create_task", {"project_id": str(project_id), "title": "bad", field: value}),
                (3, "update_task", {"task_id": task_id, field: value, "expected_revision": 1}),
            ]:
                send(
                    {
                        "jsonrpc": "2.0",
                        "id": request_id,
                        "method": "tools/call",
                        "params": {"name": name, "arguments": {"payload": payload}},
                    }
                )
            send(
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "ping", "arguments": {}},
                }
            )
            reply = receive()
            assert reply["id"] == 4 and reply["result"]["structuredContent"]["status"] == "ok"
            # Invalid surrogate escapes are rejected by JSON-RPC parsing before tool dispatch.
            # The existing transport emits error notifications instead of a tool response.
            assert len(notifications) == 2
            assert all(n["method"] == "notifications/message" for n in notifications)
            assert all(n["params"]["level"] == "error" for n in notifications)
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=10)
            worker.join(timeout=10)
            process.stdout.close()
