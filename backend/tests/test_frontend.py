from fastapi.testclient import TestClient

from app.main import app


def test_root_serves_frontend():
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert "AI Project OS" in response.text
    assert "Static HTML / CSS / JavaScript" in response.text


def test_static_javascript_is_served():
    with TestClient(app) as client:
        response = client.get("/static/app.js")
    assert response.status_code == 200
    assert "checkHealth" in response.text
