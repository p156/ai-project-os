from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    backend = Path(__file__).resolve().parents[1]
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(backend / "mcp_server.py")],
        cwd=str(backend),
    )

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("tools:", ", ".join(tool.name for tool in tools.tools))

            for name in ("ping", "get_app_info"):
                result = await session.call_tool(name, {})
                print(f"{name}: error={result.isError}")
                print(f"{name}: {result.structuredContent}")


if __name__ == "__main__":
    asyncio.run(main())
