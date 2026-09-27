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
