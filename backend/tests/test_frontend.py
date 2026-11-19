import re
from hashlib import sha256

from fastapi.testclient import TestClient

from app.main import app


def test_root_serves_frontend():
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert "AI Project OS" in response.text
    assert 'id="project-select"' in response.text
    assert 'id="global-search"' in response.text
    assert 'href="#/decisions"' in response.text
    assert 'href="#/approvals"' in response.text
    assert 'id="approval-count"' in response.text
    assert response.headers["cache-control"] == "no-cache"


def test_frontend_asset_urls_match_the_served_files():
    with TestClient(app) as client:
        index = client.get("/").text
        for name in ("app.js", "app.css"):
            pattern = rf"/static/{re.escape(name)}\?v=([0-9a-f]{{16}})"
            match = re.search(pattern, index)
            assert match is not None
            asset = client.get(match.group())
            assert asset.status_code == 200
            assert match[1] == sha256(asset.content).hexdigest()[:16]
            assert asset.headers["cache-control"] == "no-cache"


def test_static_javascript_is_served():
    with TestClient(app) as client:
        response = client.get("/static/app.js")
    assert response.status_code == 200
    assert "checkHealth" in response.text
    assert "context-preview" in response.text
    assert "new_parent_goal_id" in response.text
    assert "operation-filter" in response.text
    assert "decisionList" in response.text
    assert "approvalDetail" in response.text
    assert "approval-approve" in response.text
    assert "approval-reject" in response.text
