import asyncio
import os
import sys
from pathlib import Path
from uuid import UUID, uuid4

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from test_project_read_models import Case

from app.application.backup import create_backup
from app.application.restore import RestoreService
from app.infrastructure.db import create_sqlite_engine
from app.infrastructure.migrations import migrate_working_database
from app.infrastructure.models import ProjectRow
from app.paths import ensure_app_paths


async def exercise(root, project, *, resume_only=False):
    backend = Path(__file__).parents[1]
    # Same successful-restore startup validation as the Owner launcher, in a fresh process.
    startup = (
        "from app.paths import get_data_root; "
        "from app.application.restore import check_restore_startup; "
        "check_restore_startup(get_data_root()); from app.mcp.server import main; main()"
    )
    params = StdioServerParameters(
        command=sys.executable,
        args=["-c", startup],
        cwd=str(backend),
        env={**os.environ, "AI_PROJECT_OS_DATA_DIR": str(root)},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listing = await session.list_tools()
            tools = {tool.name: tool for tool in listing.tools}
            assert len(tools) == 23
            assert tools["get_project_overview"].annotations.readOnlyHint is True
            assert tools["get_resume_package"].annotations.readOnlyHint is True
            assert tools["record_work_session"].annotations.readOnlyHint is False
            schema = tools["record_work_session"].inputSchema
            assert len(schema["properties"]["payload"]["discriminator"]["mapping"]) == 8
            ids = set()

            async def call(name, arguments):
                result = await session.call_tool(name, arguments)
                assert not result.isError, result
                assert UUID(result.meta["request_id"])
                assert result.meta["request_id"] not in ids
                ids.add(result.meta["request_id"])
                return result.structuredContent

            if resume_only:
                return await call("get_resume_package", {"project_id": project})
            overview = await call("get_project_overview", {"project_id": project})
            assert overview["project"]["id"] == project
            assert overview["last_ai_work_session"] is None
            empty = await call("get_resume_package", {"project_id": project})
            assert empty["previous_work_session"] is None
            started = await call(
                "record_work_session",
                {
                    "payload": {
                        "project_id": project,
                        "action": "START",
                        "purpose": "stdio continuity",
                    }
                },
            )
            identifier = started["work_session_id"]
            assert started["request_id"] in ids
            await call(
                "record_work_session",
                {
                    "payload": {
                        "project_id": project,
                        "session_id": identifier,
                        "action": "HANDOFF",
                        "handoff": {
                            "schema_version": 1,
                            "completed": ["Recorded via stdio"],
                            "next_action": "Continue",
                            "resume_point": {"position": "Checkpoint", "state": "Waiting"},
                        },
                    }
                },
            )
            ended = await call(
                "record_work_session",
                {
                    "payload": {
                        "project_id": project,
                        "session_id": identifier,
                        "action": "COMPLETE",
                        "result_summary": "Finished",
                    }
                },
            )
            assert ended["status"] == "COMPLETED"
            resumed = await call(
                "get_resume_package", {"project_id": project, "session_id": identifier}
            )
            assert resumed["previous_work_session"]["actor_type"] == "AI_AGENT"
            assert resumed["completed"]["items"] == ["Recorded via stdio"]
            return resumed


def test_actual_stdio_write_backup_restore_new_process_resume(tmp_path):
    source = ensure_app_paths(tmp_path / "source")
    migrate_working_database(source.database)
    engine = create_sqlite_engine(source.database)
    case = Case(engine)
    project = str(uuid4())
    case.add(ProjectRow, id=project)
    previous = asyncio.run(exercise(source.root, project))
    backup = create_backup(source.database, source.artifacts, source.backups)
    target = ensure_app_paths(tmp_path / "target")
    migrate_working_database(target.database)
    result = RestoreService(target).restore(backup.package_path)
    assert result.status == "COMPLETED", result
    resumed = asyncio.run(exercise(target.root, project, resume_only=True))
    assert resumed["previous_work_session"] == previous["previous_work_session"]
    assert resumed["resume_point"] == previous["resume_point"]
    assert resumed["next_action"] == "Continue"
    engine.dispose()
