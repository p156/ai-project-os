import json
from contextlib import contextmanager
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from test_phase10_http_security import running_server
from test_task_maturity_services import activities, state
from test_task_maturity_services import maturity as maturity

from app.api.dependencies import get_task_service
from app.main import app
from app.security.session import SESSION_TOKEN


@pytest.fixture
def api(maturity, monkeypatch):
    _, factory, service, task = maturity
    monkeypatch.setitem(app.dependency_overrides, get_task_service, lambda: service)
    with TestClient(app, headers={"Authorization": f"Bearer {SESSION_TOKEN}"}) as client:
        yield client, factory, service, task


def test_confirmed_small_goals_are_registered_together(api):
    client, _, _, task = api
    tasks_url = f"/api/v1/projects/{task.project_id}/tasks"
    drafts = [
        {"title": "Story", "description": "Opening and ending", "next_action": "Pick a setting"},
        {"title": "Map", "next_action": "Sketch the entrance"},
    ]
    failed = client.post(
        tasks_url + "/batch", json=[drafts[0], {**drafts[1], "goal_id": str(uuid4())}]
    )
    assert failed.status_code == 404
    assert client.get(tasks_url).json()["total"] == 1
    response = client.post(tasks_url + "/batch", json=drafts)
    assert response.status_code == 201
    assert [row["title"] for row in response.json()] == ["Story", "Map"]
    assert client.get(tasks_url).json()["total"] == 3


@contextmanager
def http_wire(protocol="h11"):
    with running_server(app, protocol) as send:

        def call(method, path, payload=None, *, no_body=False, authorization=None):
            body = b"" if no_body or method == "GET" else json.dumps(payload).encode()
            headers = f"Content-Type: application/json\r\nContent-Length: {len(body)}"
            raw = send(headers, body, method, path, authorization=authorization)
            head, data = raw.split(b"\r\n\r\n", 1)
            return int(head.split(b" ")[1]), json.loads(data)

        yield call


@pytest.mark.parametrize("protocol", ["h11", "httptools"])
def test_real_http_full_task_contract(api, protocol):
    _, factory, service, task = api
    from app.api.work import TaskRevision, TaskUpdate

    for model in [TaskRevision, TaskUpdate]:
        schema = model.model_json_schema()
        expected = schema["properties"]["expected_revision"]
        assert expected["type"] == "integer" and expected["exclusiveMinimum"] == 0
        assert "anyOf" not in expected and "default" not in expected
        assert "expected_revision" not in schema.get("required", [])
    ownership = TaskUpdate.model_json_schema()["properties"]["ownership"]
    assert "$ref" in ownership and "anyOf" not in ownership
    app.openapi_schema = None
    operation = app.openapi()["paths"]["/api/v1/tasks/{task_id}/complete"]["post"]
    body_schema = operation["requestBody"]["content"]["application/json"]["schema"]
    assert "$ref" in body_schema and "anyOf" not in body_schema
    url = f"/api/v1/tasks/{task.id}"
    with http_wire(protocol) as call:
        status, created = call(
            "POST",
            f"/api/v1/projects/{task.project_id}/tasks",
            {
                "title": "Created",
                "block_reason": " reason\r\nline ",
                "ownership": "AI",
                "next_action": "😀" * 1000,
            },
        )
        assert status == 201 and created["revision"] == 1
        assert (
            created["block_reason"] == "reason\nline"
            and len(created["next_action"].encode()) == 4000
        )
        assert call("GET", f"/api/v1/tasks/{created['id']}")[1] == created
        status, listing = call("GET", f"/api/v1/projects/{task.project_id}/tasks")
        assert status == 200 and any(
            t["id"] == created["id"] and t["ownership"] == "AI" for t in listing["items"]
        )
        assert call("PATCH", url, {"next_action": "x"})[0] == 422
        status, changed = call("PATCH", url, {"next_action": "new", "expected_revision": 1})
        assert status == 200 and changed["revision"] == 2
        saved = state(factory, task)
        count = len(activities(factory, task))
        status, noop = call("PATCH", url, {"next_action": " new ", "expected_revision": 2})
        assert status == 200 and noop == changed and state(factory, task) == saved
        status, conflict = call("PATCH", url, {"next_action": "new", "expected_revision": 1})
        assert status == 409 and conflict["error"]["code"] == "CONFLICT"
        assert len(activities(factory, task)) == count
        status, legacy = call("PATCH", url, {"title": "Task"})
        assert status == 200 and legacy["revision"] == 3 and legacy["next_action"] == "new"
        for operation, expected, result in [
            ("complete", 2, 409),
            ("complete", 3, 200),
            ("complete", 3, 409),
            ("complete", 4, 200),
            ("archive", 3, 409),
            ("archive", 4, 200),
            ("archive", 4, 409),
            ("archive", 5, 200),
        ]:
            assert call("POST", url + "/" + operation, {"expected_revision": expected})[0] == result
        assert call("POST", url + "/archive", no_body=True)[1]["revision"] == 5
        assert call("GET", url, authorization=b"invalid")[0] == 401
        assert state(factory, task)["revision"] == 5
        assert len(activities(factory, task)) == 5
        # Domain validation is exercised through the actual network path too.
        for field, value in [
            ("next_action", "😀" * 1024),
            ("block_reason", "x" * 1001),
            ("ownership", None),
            ("next_action", 7),
        ]:
            assert (
                call(
                    "POST",
                    f"/api/v1/projects/{task.project_id}/tasks",
                    {"title": "bad", field: value},
                )[0]
                == 422
            )


INVALID = [
    ("block_reason", 7),
    ("block_reason", True),
    ("block_reason", []),
    ("next_action", {}),
    ("next_action", "x" * 1001),
    ("next_action", "😀" * 1024),
    ("next_action", "😀" * 1025),
    ("next_action", "\ud800"),
    ("next_action", "bad\x00"),
    ("block_reason", "bad\x7f"),
    ("ownership", None),
    ("ownership", "OWNER"),
    ("ownership", "ai"),
    ("ownership", 1),
    ("ownership", True),
]


@pytest.mark.parametrize("field,value", INVALID)
@pytest.mark.parametrize("operation", ["create", "update"])
def test_http_invalid_fields_no_write(api, field, value, operation):
    client, factory, _, task = api
    before, count = state(factory, task), len(activities(factory, task))
    if operation == "create":
        response = client.post(
            f"/api/v1/projects/{task.project_id}/tasks",
            content=json.dumps({"title": "bad", field: value}),
            headers={"Content-Type": "application/json"},
        )
    else:
        response = client.patch(
            f"/api/v1/tasks/{task.id}",
            content=json.dumps({field: value, "expected_revision": 1}),
            headers={"Content-Type": "application/json"},
        )
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert state(factory, task) == before and len(activities(factory, task)) == count


@pytest.mark.parametrize("expected", [None, True, False, "1", 1.0, 0, -1, [], {}])
@pytest.mark.parametrize("operation", ["update", "complete", "archive"])
def test_http_expected_strict_invalid(api, expected, operation):
    client, factory, _, task = api
    url = f"/api/v1/tasks/{task.id}"
    payload = {"expected_revision": expected}
    response = (
        client.patch(url, json=payload | {"next_action": "new"})
        if operation == "update"
        else client.post(url + "/" + operation, json=payload)
    )
    assert response.status_code == 422
    assert state(factory, task)["revision"] == 1 and len(activities(factory, task)) == 1


@pytest.mark.parametrize(
    "payload", [{"unknown": 1}, {"revision": 9}, {"actor_type": "OWNER"}, {"user_approved": True}]
)
@pytest.mark.parametrize("operation", ["create", "update", "complete", "archive"])
def test_http_unknown_and_server_fields_rejected(api, payload, operation):
    client, factory, _, task = api
    url = f"/api/v1/tasks/{task.id}"
    if operation == "create":
        response = client.post(
            f"/api/v1/projects/{task.project_id}/tasks", json=payload | {"title": "bad"}
        )
    elif operation == "update":
        response = client.patch(url, json=payload | {"next_action": "bad", "expected_revision": 1})
    else:
        response = client.post(url + "/" + operation, json=payload)
    assert response.status_code == 422
    assert state(factory, task)["revision"] == 1 and len(activities(factory, task)) == 1


def test_http_null_space_unicode_legacy_and_empty_operation_bodies(api):
    client, factory, _, task = api
    url = f"/api/v1/tasks/{task.id}"
    for revision, payload, reason, action in [
        (1, {"block_reason": None, "next_action": None}, None, None),
        (2, {"block_reason": " \r\n\t", "next_action": " "}, None, None),
        (2, {"block_reason": "😀" * 1000, "next_action": "a\r\nb\rc"}, "😀" * 1000, "a\nb\nc"),
    ]:
        response = client.patch(url, json=payload | {"expected_revision": revision})
        assert response.status_code == 200
        assert (
            response.json()["block_reason"] == reason and response.json()["next_action"] == action
        )
    assert client.patch(url, json={"expected_revision": 3}).status_code == 422
    for operation in ["complete", "archive"]:
        assert (
            client.post(
                url + "/" + operation, content="null", headers={"Content-Type": "application/json"}
            ).status_code
            == 422
        )
        assert client.post(url + "/" + operation).status_code == 200
    assert state(factory, task)["revision"] == 5
