from app.mcp.server import get_app_info, ping


def test_ping_tool_payload():
    assert ping() == {"status": "ok", "service": "ai-project-os"}


def test_app_info_contains_no_runtime_secret():
    result = get_app_info()
    assert result["name"] == "AI Project OS"
    assert result["mode"] == "local"
    assert "token" not in result
