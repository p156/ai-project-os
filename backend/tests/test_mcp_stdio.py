from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def _exercise_stdio_server() -> None:
    backend = Path(__file__).resolve().parents[1]
    server = backend / "mcp_server.py"
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(server)],
        cwd=str(backend),
    )

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            assert len(names) == 23
            assert {
                "search_projects",
                "get_project",
                "get_project_state",
                "get_goal",
                "list_tasks",
                "search_knowledge",
                "list_decisions",
                "search_artifacts",
                "get_recent_activity",
                "build_context_package",
                "create_task",
                "update_task",
                "add_context",
                "add_note",
                "create_decision_draft",
                "register_artifact",
                "ping",
                "get_app_info",
            } <= names

            ping = await session.call_tool("ping", {})
            assert ping.isError is False
            assert UUID(ping.meta["request_id"])
            assert ping.structuredContent == {
                "status": "ok",
                "service": "ai-project-os",
            }

            info = await session.call_tool("get_app_info", {})
            assert info.isError is False
            assert UUID(info.meta["request_id"])
            assert ping.meta["request_id"] != info.meta["request_id"]
            assert info.structuredContent == {
                "name": "AI Project OS",
                "version": "0.1.0",
                "mode": "local",
            }
            invalid = await session.call_tool(
                "create_task", {"payload": {"project_id": "PRIVATE_INPUT", "title": "x"}}
            )
            assert invalid.structuredContent["error"]["code"] == "VALIDATION_ERROR"
            assert invalid.structuredContent["request_id"] == invalid.meta["request_id"]
            assert "PRIVATE_INPUT" not in str(invalid)
            identifiers = {
                ping.meta["request_id"],
                info.meta["request_id"],
                invalid.meta["request_id"],
            }
            for name in ("write_today", "owner_decisions", "set_owner_decision"):
                missing = await session.call_tool(name, {"private": "PRIVATE_INPUT"})
                assert missing.isError is True
                body = missing.structuredContent
                assert body["ok"] is False
                assert body["error"] == {
                    "code": "TOOL_NOT_FOUND",
                    "message": "Tool was not found.",
                    "recoverable": True,
                }
                assert body["request_id"] == missing.meta["request_id"]
                assert UUID(body["request_id"])
                assert body["request_id"] not in identifiers
                identifiers.add(body["request_id"])
                assert json.loads(missing.content[0].text) == body
                assert name not in str(missing) and "PRIVATE_INPUT" not in str(missing)
            # A failed lookup must not poison this connection or register a new tool.
            assert {tool.name for tool in (await session.list_tools()).tools} == names
            assert (await session.call_tool("ping", {})).structuredContent == ping.structuredContent


def test_mcp_stdio_round_trip() -> None:
    asyncio.run(_exercise_stdio_server())
