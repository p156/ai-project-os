from fastapi.testclient import TestClient

from app.main import app


def test_health() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_request_validation_error_uses_common_format() -> None:
    from fastapi import Query

    @app.get("/api/v1/_test/validation", include_in_schema=False)
    def validation_probe(value: int = Query(...)) -> dict[str, int]:
        return {"value": value}

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/_test/validation",
            params={"value": "not-an-integer"},
            headers={"X-Request-ID": "validation-test-request"},
        )

    assert response.status_code == 422
    assert response.headers["X-Request-ID"] == "validation-test-request"
    assert response.json() == {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": "Request validation failed",
            "request_id": "validation-test-request",
            "details": [
                {
                    "location": ["query", "value"],
                    "message": (
                        "Input should be a valid integer, "
                        "unable to parse string as an integer"
                    ),
                    "type": "int_parsing",
                }
            ],
        }
    }
