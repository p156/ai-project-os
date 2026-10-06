import asyncio
from typing import Any
from uuid import UUID

from app.domain.common import InternalError, NotFoundError
from app.mcp.correlation import CorrelatedFastMCP, current_request_id, request_scope
from app.mcp.server import _mcp_error, mcp


def test_error_ids_and_internal_sanitization():
    first = _mcp_error(NotFoundError("Project was not found."))
    second = _mcp_error(InternalError("C:/private/token traceback"))
    assert UUID(first["request_id"]) and UUID(second["request_id"])
    assert first["request_id"] != second["request_id"]
    assert first["error"]["recoverable"] is True
    assert second["error"]["recoverable"] is False
    assert second["error"]["message"] == "MCP operation failed."


def test_nested_request_scope_keeps_error_identity_and_resets():
    with request_scope() as identifier:
        with request_scope() as nested:
            assert identifier == nested
            assert _mcp_error(ValueError())["request_id"] == identifier
    assert current_request_id() is None


def test_concurrent_and_consecutive_transport_metadata_preserve_bodies():
    async def exercise():
        server = CorrelatedFastMCP("test")

        @server.tool()
        async def probe() -> dict[str, Any]:
            before = current_request_id()
            await asyncio.sleep(0)
            assert before == current_request_id()
            return {"values": ["unchanged"]}

        results = await asyncio.gather(*(server.call_tool("probe", {}) for _ in range(8)))
        results.append(await server.call_tool("probe", {}))
        assert len({result.meta["request_id"] for result in results}) == 9
        assert all(result.structuredContent == {"values": ["unchanged"]} for result in results)
        assert current_request_id() is None

    asyncio.run(exercise())


def test_sdk_argument_error_uses_common_boundary_without_leaking_input():
    async def exercise():
        result = await mcp.call_tool(
            "create_task", {"payload": {"project_id": "C:/PRIVATE_SECRET", "title": "x"}}
        )
        assert result.structuredContent["error"]["code"] == "VALIDATION_ERROR"
        assert result.isError is True
        assert result.structuredContent["request_id"] == result.meta["request_id"]
        assert "PRIVATE_SECRET" not in str(result)

    asyncio.run(exercise())


def test_legacy_unstructured_dict_and_list_conversion_are_preserved():
    from mcp.server.fastmcp import FastMCP

    async def exercise():
        old, new = FastMCP("old"), CorrelatedFastMCP("new")

        def dictionary() -> dict:
            return {"unchanged": "dict"}

        def listing() -> list[dict]:
            return [{"unchanged": "list"}]

        for server in (old, new):
            server.tool()(dictionary)
            server.tool()(listing)
        for name in ("dictionary", "listing"):
            original = await old.call_tool(name, {})
            current = await new.call_tool(name, {})
            content, structured = original if isinstance(original, tuple) else (original, None)
            assert current.content == list(content)
            assert current.structuredContent == structured
            assert UUID(current.meta["request_id"])

    asyncio.run(exercise())
