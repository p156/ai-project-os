from fastapi.testclient import TestClient

from app.main import app
from app.security.session import SESSION_TOKEN


def test_api_requires_bearer_session_token():
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        assert client.get("/api/v1/health").status_code == 401
        assert (
            client.get("/api/v1/health", headers={"Authorization": "Bearer wrong"}).status_code
            == 401
        )
        assert (
            client.get(
                "/api/v1/health", headers={"Authorization": f"Bearer {SESSION_TOKEN}"}
            ).status_code
            == 200
        )


def test_host_and_origin_are_restricted():
    auth = {"Authorization": f"Bearer {SESSION_TOKEN}"}
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        assert (
            client.get("/api/v1/health", headers={**auth, "Host": "evil.example"}).status_code
            == 421
        )
        assert (
            client.post(
                "/api/v1/projects",
                headers={**auth, "Origin": "https://evil.example"},
                json={"name": "x"},
            ).status_code
            == 403
        )


def test_security_rejection_preserves_request_id():
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        response = client.get("/api/v1/health", headers={"X-Request-ID": "security-test"})
    assert response.status_code == 401
    assert response.json()["error"]["request_id"] == "security-test"
