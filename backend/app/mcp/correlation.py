"""Per-call server-generated correlation without changing legacy tool bodies."""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import uuid4

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent
from pydantic import ValidationError as PydanticValidationError

_request_id = ContextVar("mcp_request_id", default=None)


def current_request_id():
    return _request_id.get()


@contextmanager
def request_scope(*, fresh=False):
    request_id = None if fresh else current_request_id()
    token = _request_id.set(request_id or str(uuid4()))
    try:
        yield current_request_id()
    finally:
        _request_id.reset(token)


class CorrelatedFastMCP(FastMCP):
    async def call_tool(self, name, arguments):
        with request_scope(fresh=True) as request_id:
            try:
                # Classify registry misses only; ToolError text can also come from a handler.
                if self._tool_manager.get_tool(name) is None:
                    payload = {
                        "ok": False,
                        "request_id": request_id,
                        "error": {
                            "code": "TOOL_NOT_FOUND",
                            "message": "Tool was not found.",
                            "recoverable": True,
                        },
                    }
                    result = CallToolResult(
                        content=[TextContent(type="text", text=json.dumps(payload))],
                        structuredContent=payload,
                        isError=True,
                    )
                    result.meta = {"request_id": request_id}
                    return result
                result = await self._tool_manager.call_tool(
                    name, arguments, context=self.get_context(), convert_result=False
                )
                if isinstance(result, dict) and result.get("ok") is False:
                    result = CallToolResult(
                        content=[TextContent(type="text", text=json.dumps(result))],
                        structuredContent=result,
                    )
                else:
                    result = self._tool_manager.get_tool(name).fn_metadata.convert_result(result)
                if isinstance(result, CallToolResult):
                    result = result.model_copy(deep=True)
                elif isinstance(result, tuple):
                    content, structured = result
                    result = CallToolResult(content=list(content), structuredContent=structured)
                else:
                    result = CallToolResult(content=list(result))
            except Exception as exc:
                # FastMCP wraps argument validation failures before safe_tool executes.
                from app.mcp.server import _mcp_error

                cause = exc
                while cause.__cause__ is not None:
                    cause = cause.__cause__
                payload = _mcp_error(
                    ValueError("Invalid MCP input")
                    if isinstance(cause, PydanticValidationError)
                    else RuntimeError("MCP failure")
                )
                result = CallToolResult(
                    content=[TextContent(type="text", text=json.dumps(payload))],
                    structuredContent=payload,
                    isError=True,
                )
            result.meta = {**(result.meta or {}), "request_id": request_id}
            return result
