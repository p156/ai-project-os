from __future__ import annotations

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("AI Project OS")


@mcp.tool()
def ping() -> dict[str, str]:
    """Verify that the AI Project OS MCP process is reachable."""
    return {"status": "ok", "service": "ai-project-os"}


@mcp.tool()
def get_app_info() -> dict[str, str]:
    """Return non-sensitive application identity information."""
    return {"name": "AI Project OS", "version": "0.1.0", "mode": "local"}


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
