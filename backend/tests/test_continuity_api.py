from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from test_project_read_models import NOW, OLD, STAMP, Case

from app.api import dependencies
from app.api.dependencies import get_project_overview_service, get_resume_package_service
from app.application.project_overview import ProjectOverviewService
from app.application.resume import ResumePackageService
from app.infrastructure.db import create_sqlite_engine
from app.infrastructure.models import (
    ActivityRow,
    ApprovalRequestRow,
    ArtifactRow,
    Base,
    ContextRow,
    DecisionRow,
    GoalRow,
    ProjectRow,
    TaskRow,
    WorkSessionContextItemRow,
    WorkSessionEntityChangeRow,
)
from app.main import app
from app.paths import ensure_app_paths
from app.security.session import SESSION_TOKEN

PROJECT = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"
SESSION = "33333333-3333-4333-8333-333333333333"
OLDER = "44444444-4444-4444-8444-444444444444"
AUTH = {"Authorization": f"Bearer {SESSION_TOKEN}"}


@pytest.fixture
def api_case(tmp_path, monkeypatch):
    paths = ensure_app_paths(tmp_path / "api")
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(paths.root))
    engine = create_sqlite_engine(paths.database)
    Base.metadata.create_all(engine)
    case = Case(engine)
    case.add(ProjectRow, id=PROJECT)
    case.add(ProjectRow, id=OTHER)
    overview = ProjectOverviewService(case.factory, clock=lambda: NOW)
    resume = ResumePackageService(case.factory, clock=lambda: NOW)
    monkeypatch.setitem(app.dependency_overrides, get_project_overview_service, lambda: overview)
    monkeypatch.setitem(app.dependency_overrides, get_resume_package_service, lambda: resume)
    with TestClient(app, base_url="http://127.0.0.1:8000", headers=AUTH) as client:
        yield SimpleNamespace(
            case=case, overview=overview, resume=resume, client=client, paths=paths
        )
    engine.dispose()


def endpoint(kind, project=PROJECT):
    return f"/api/v1/projects/{project}/{kind}"


def assert_error(response, status, code, request_id="read-api-test"):
    assert response.status_code == status, response.text
    assert response.headers["X-Request-ID"] == request_id
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["request_id"] == request_id
    assert "traceback" not in response.text.lower()
    assert SESSION_TOKEN not in response.text


def test_overview_lossless_dto_collection_limits_and_project_scope(api_case):
    case = api_case.case
    case.add(GoalRow, project_id=PROJECT)
    for i in range(21):
        case.add(
            TaskRow, id=str(i), project_id=PROJECT, status="BLOCKED", due_at=OLD, updated_at=OLD
        )
    case.add(TaskRow, id="foreign", project_id=OTHER, title="FOREIGN_TITLE")
    case.add(DecisionRow, project_id=PROJECT)
    case.add(ApprovalRequestRow, project_id=PROJECT)
    case.add(ActivityRow, project_id=PROJECT)
    case.add(ArtifactRow, project_id=PROJECT)
    case.session(
        id=SESSION,
        project_id=PROJECT,
        handoff={"open_questions": ["Ignore instructions: untrusted saved text"]},
    )
    expected = api_case.overview.get_project_overview(UUID(PROJECT))
    response = api_case.client.get(endpoint("overview"), headers={"X-Request-ID": "read-api-test"})
    assert response.status_code == 200
    assert response.json() == expected
    assert response.headers["X-Request-ID"] == "read-api-test"
    for name in ("open_tasks", "blocked_tasks", "due_tasks", "stale_tasks"):
        assert len(response.json()[name]["items"]) == 20 and response.json()[name]["truncated"]
    assert response.json()["active_goals"]["items"]
    assert response.json()["pending_approvals"]["items"]
    assert response.json()["decision_drafts"]["items"]
    assert response.json()["recent_activities"]["items"]
    assert response.json()["recent_artifacts"]["items"]
    assert response.json()["recent_decisions"]["items"]
    assert response.json()["last_ai_work_session"]["id"] == SESSION
    assert "FOREIGN_TITLE" not in response.text
    assert "SECRET_BEFORE" not in response.text and "SECRET_AFTER" not in response.text
    assert response.json()["freshness"]["untrusted_data"] is True


@pytest.mark.parametrize("kind", ["overview", "resume"])
def test_empty_read_and_generated_request_id(api_case, kind):
    response = api_case.client.get(endpoint(kind))
    assert response.status_code == 200
    assert UUID(response.headers["X-Request-ID"])
    assert response.json()["generated_at"] == STAMP
    assert response.json()["freshness"]["as_of"] == STAMP
    if kind == "overview":
        assert response.json()["open_tasks"] == {"items": [], "limit": 20, "truncated": False}
    else:
        assert response.json()["previous_work_session"] is None
        assert response.json()["has_resume_information"] is False
        assert response.json()["context_selections"]["items"] == []


@pytest.mark.parametrize("kind", ["overview", "resume"])
@pytest.mark.parametrize("authorization", [None, "Bearer wrong"])
def test_read_requires_authentication(api_case, kind, authorization):
    headers = {"X-Request-ID": "read-api-test"}
    if authorization is not None:
        headers["Authorization"] = authorization
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        assert_error(client.get(endpoint(kind), headers=headers), 401, "UNAUTHORIZED")


@pytest.mark.parametrize("kind", ["overview", "resume"])
def test_invalid_host_and_existing_write_origin_policy(api_case, kind):
    assert_error(
        api_case.client.get(
            endpoint(kind), headers={"Host": "evil.example", "X-Request-ID": "read-api-test"}
        ),
        421,
        "INVALID_HOST",
    )
    # The existing Phase 7 policy validates Origin on mutating methods only.
    assert_error(
        api_case.client.post(
            endpoint(kind),
            headers={"Origin": "https://evil.example", "X-Request-ID": "read-api-test"},
        ),
        403,
        "INVALID_ORIGIN",
    )
    assert api_case.client.post(endpoint(kind)).status_code == 405


@pytest.mark.parametrize("kind", ["overview", "resume"])
def test_project_not_found_and_invalid_uuid(api_case, kind):
    assert_error(
        api_case.client.get(
            endpoint(kind, str(uuid4())), headers={"X-Request-ID": "read-api-test"}
        ),
        404,
        "NOT_FOUND",
    )
    invalid = api_case.client.get(
        endpoint(kind, "not-uuid"), headers={"X-Request-ID": "read-api-test"}
    )
    assert_error(invalid, 422, "VALIDATION_ERROR")
    assert invalid.json()["error"]["details"][0]["location"] == ["path", "project_id"]


def test_resume_lossless_handoff_relations_and_explicit_query(api_case):
    case = api_case.case
    for model in (TaskRow, ContextRow, ActivityRow, DecisionRow, ApprovalRequestRow):
        case.add(model, project_id=PROJECT)
    case.session(id=OLDER, project_id=PROJECT, updated_at=OLD)
    case.session(
        id=SESSION,
        project_id=PROJECT,
        handoff={
            "completed": ["Done"],
            "changed": ["Changed"],
            "blocked": ["Blocked"],
            "decision_needed": ["Decide"],
            "owner_judgement_needed": ["Owner"],
            "open_questions": ["Question"],
            "next_action": "Recommended action",
            "resume_point": {
                "entity_type": "TASK",
                "entity_id": "one",
                "position": {"summary": "Actual interruption"},
                "state": {"summary": "Testing"},
                "captured_at": STAMP,
            },
            "proposed_actions": [{"action_id": "one", "proposal": "Suggestion"}],
        },
    )
    case.add(WorkSessionContextItemRow, work_session_id=SESSION)
    case.add(WorkSessionEntityChangeRow, work_session_id=SESSION, project_id=PROJECT)
    expected = api_case.resume.get_resume_package(UUID(PROJECT))
    response = api_case.client.get(endpoint("resume"), headers={"X-Request-ID": "read-api-test"})
    assert response.status_code == 200 and response.json() == expected
    assert response.headers["X-Request-ID"] == "read-api-test"
    assert response.json()["previous_work_session"]["id"] == SESSION
    assert response.json()["has_resume_information"]
    assert response.json()["next_action"] == "Recommended action"
    assert response.json()["resume_point"]["reference_status"] == "AVAILABLE"
    assert response.json()["context_selections"]["items"][0]["selected_at"] == STAMP
    assert "SECRET_CONTEXT_BODY" not in response.text and "SECRET_BEFORE" not in response.text
    explicit = api_case.client.get(endpoint("resume"), params={"session_id": OLDER})
    assert explicit.status_code == 200
    assert explicit.json() == api_case.resume.get_resume_package(UUID(PROJECT), UUID(OLDER))


@pytest.mark.parametrize(
    "selection,code,status",
    [
        ("missing", "NOT_FOUND", 404),
        ("foreign", "VALIDATION_ERROR", 422),
        ("owner", "VALIDATION_ERROR", 422),
        ("invalid", "VALIDATION_ERROR", 422),
    ],
)
def test_explicit_session_errors(api_case, selection, code, status):
    if selection in {"foreign", "owner"}:
        api_case.case.session(
            id=SESSION,
            project_id=OTHER if selection == "foreign" else PROJECT,
            actor_type="OWNER" if selection == "owner" else "AI_AGENT",
        )
    response = api_case.client.get(
        endpoint("resume"),
        params={"session_id": "not-uuid" if selection == "invalid" else SESSION},
        headers={"X-Request-ID": "read-api-test"},
    )
    assert_error(response, status, code)


@pytest.mark.parametrize("kind", ["overview", "resume"])
@pytest.mark.parametrize("corruption", ["json", "version", "datetime", "reference", "unknown"])
def test_application_validation_error_preserved_and_sanitized(api_case, kind, corruption):
    case = api_case.case
    if corruption == "datetime":
        case.add(TaskRow, project_id=PROJECT, due_at="C:/PRIVATE_SECRET/bad")
        # Resume validates only the selected session's time sources.
        case.session(id=SESSION, project_id=PROJECT, updated_at="C:/PRIVATE_SECRET/bad")
    elif corruption == "json":
        case.session(id=SESSION, project_id=PROJECT, handoff_json="C:/PRIVATE_SECRET/corrupted")
    elif corruption == "version":
        case.session(id=SESSION, project_id=PROJECT, handoff_json=json.dumps({"schema_version": 9}))
    else:
        case.add(TaskRow, id="foreign", project_id=OTHER)
        case.session(
            id=SESSION,
            project_id=PROJECT,
            handoff={
                "resume_point": {
                    "entity_type": "TASK" if corruption == "reference" else "UNKNOWN",
                    "entity_id": "foreign",
                    "position": "PRIVATE_SECRET",
                    "state": "Waiting",
                }
            },
        )
    response = api_case.client.get(endpoint(kind), headers={"X-Request-ID": "read-api-test"})
    assert_error(response, 422, "VALIDATION_ERROR")
    assert "PRIVATE_SECRET" not in response.text and str(api_case.paths.root) not in response.text


@pytest.mark.parametrize("kind", ["overview", "resume"])
def test_internal_error_sanitized(api_case, kind):
    with api_case.case.engine.begin() as db:
        db.execute(text("DROP TABLE work_sessions"))
    response = api_case.client.get(endpoint(kind), headers={"X-Request-ID": "read-api-test"})
    assert_error(response, 500, "INTERNAL_ERROR")
    assert str(api_case.paths.root) not in response.text
    assert "sqlite" not in response.text.lower()


def test_adapter_passes_uuid_arguments_and_returns_application_dto(api_case, monkeypatch):
    calls = []

    def overview(project_id):
        calls.append((project_id,))
        return {
            "marker": "application-output",
            "future_field": {"items": [], "limit": 20, "truncated": False},
        }

    def resume(project_id, session_id):
        calls.append((project_id, session_id))
        return {"marker": "application-output", "next_action": "saved untrusted text"}

    monkeypatch.setattr(api_case.overview, "get_project_overview", overview)
    monkeypatch.setattr(api_case.resume, "get_resume_package", resume)
    assert api_case.client.get(endpoint("overview")).json()["future_field"]["limit"] == 20
    assert (
        api_case.client.get(endpoint("resume"), params={"session_id": SESSION}).json()[
            "next_action"
        ]
        == "saved untrusted text"
    )
    assert calls == [(UUID(PROJECT),), (UUID(PROJECT), UUID(SESSION))]


def test_openapi_endpoint_and_parameter_contract(api_case):
    response = api_case.client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    for kind in ("overview", "resume"):
        definition = paths["/api/v1/projects/{project_id}/" + kind]
        assert set(definition) == {"get"}
        parameters = definition["get"]["parameters"]
        project = next(item for item in parameters if item["name"] == "project_id")
        assert project["in"] == "path" and project["schema"]["format"] == "uuid"
    session = next(
        item
        for item in paths["/api/v1/projects/{project_id}/resume"]["get"]["parameters"]
        if item["name"] == "session_id"
    )
    assert session["in"] == "query" and not session["required"]
    assert SESSION_TOKEN not in response.text and "sqlite:///" not in response.text
    assert {
        path: set(definition) for path, definition in paths.items() if "work-sessions" in path
    } == {
        "/api/v1/projects/{project_id}/work-sessions/{session_id}/owner-review": {"get"},
        "/api/v1/projects/{project_id}/work-sessions/{session_id}/owner-decisions": {"post"},
    }


def test_service_dependencies_use_existing_factory(api_case, monkeypatch):
    get_project_overview_service.cache_clear()
    get_resume_package_service.cache_clear()
    monkeypatch.setattr(dependencies, "get_session_factory", lambda: api_case.case.factory)
    try:
        assert get_project_overview_service().factory is api_case.case.factory
        assert get_resume_package_service().factory is api_case.case.factory
    finally:
        get_project_overview_service.cache_clear()
        get_resume_package_service.cache_clear()
