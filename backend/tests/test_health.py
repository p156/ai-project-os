from fastapi.testclient import TestClient

from app.main import app
from app.security.session import SESSION_TOKEN


def test_health() -> None:
    with TestClient(app, headers={"Authorization": f"Bearer {SESSION_TOKEN}"}) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_request_validation_error_uses_common_format() -> None:
    from fastapi import Query

    @app.get("/api/v1/_test/validation", include_in_schema=False)
    def validation_probe(value: int = Query(...)) -> dict[str, int]:
        return {"value": value}

    with TestClient(app, headers={"Authorization": f"Bearer {SESSION_TOKEN}"}) as client:
        response = client.get(
            "/api/v1/_test/validation",
            params={"value": "not-an-integer"},
            headers={"X-Request-ID": "validation-test-request"},
        )

    assert response.status_code == 422
    assert response.headers["X-Request-ID"] == "validation-test-request"

    payload = response.json()
    assert payload["error"]["code"] == "VALIDATION_ERROR"
    assert payload["error"]["message"] == "Request validation failed"
    assert payload["error"]["request_id"] == "validation-test-request"

    details = payload["error"]["details"]
    assert len(details) == 1
    assert details[0]["location"] == ["query", "value"]
    assert details[0]["type"] == "int_parsing"
    assert details[0]["message"]


def test_openapi_does_not_expose_internal_or_test_routes() -> None:
    with TestClient(app) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    paths = schema["paths"]

    assert "/api/v1/health" in paths
    assert "/api/v1/health/detail" in paths
    assert "/api/v1/_test/validation" not in paths

    serialized = response.text.lower()
    assert "traceback" not in serialized
    assert "placeholder.db" not in serialized
    assert "sqlite:///" not in serialized
    assert "secret" not in serialized
