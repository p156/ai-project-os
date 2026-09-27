import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.dependencies import get_project_service
from app.application.projects import ProjectService
from app.domain.common import InvalidStateError, NotFoundError, ValidationError
from app.domain.status import ProjectStatus
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import ActivityRow, Base, ProjectRow
from app.infrastructure.projects import SqlAlchemyProjectUnitOfWork
from app.main import app
from app.security.session import SESSION_TOKEN


@pytest.fixture
def project_env(tmp_path):
    engine = create_sqlite_engine(tmp_path / "projects.db")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    service = ProjectService(lambda: SqlAlchemyProjectUnitOfWork(factory))
    return service, factory


def test_project_create_get_list_update_archive_and_activity(project_env):
    service, factory = project_env

    created = service.create(
        name="  Project Alpha  ",
        description=" first ",
        request_id="req-create",
    )
    assert created.name == "Project Alpha"
    assert created.description == "first"
    assert created.status is ProjectStatus.ACTIVE

    fetched = service.get(created.id)
    assert fetched == created

    items, total = service.list(
        status=ProjectStatus.ACTIVE,
        query="alpha",
        limit=50,
        offset=0,
    )
    assert total == 1
    assert [item.id for item in items] == [created.id]

    updated = service.update(
        created.id,
        name="Project Beta",
        description=None,
        update_description=True,
        status=ProjectStatus.PAUSED,
        request_id="req-update",
    )
    assert updated.name == "Project Beta"
    assert updated.description is None
    assert updated.status is ProjectStatus.PAUSED

    archived = service.archive(created.id, request_id="req-archive")
    assert archived.status is ProjectStatus.ARCHIVED
    assert archived.archived_at is not None

    with factory() as session:
        activities = session.scalars(select(ActivityRow).order_by(ActivityRow.created_at)).all()

    assert [row.operation for row in activities] == [
        "PROJECT_CREATE",
        "PROJECT_UPDATE",
        "PROJECT_ARCHIVE",
    ]
    assert [row.request_id for row in activities] == [
        "req-create",
        "req-update",
        "req-archive",
    ]
    assert all(row.target_type == "PROJECT" for row in activities)
    assert json.loads(activities[0].after_json)["name"] == "Project Alpha"
    assert json.loads(activities[1].before_json)["name"] == "Project Alpha"
    assert json.loads(activities[2].after_json)["status"] == "ARCHIVED"


def test_project_validation_and_not_found(project_env):
    service, _factory = project_env

    with pytest.raises(ValidationError):
        service.create(name="   ", description=None)

    project = service.create(name="Valid", description=None)

    with pytest.raises(InvalidStateError):
        service.update(
            project.id,
            name=None,
            description=None,
            update_description=False,
            status=ProjectStatus.ARCHIVED,
        )

    with pytest.raises(NotFoundError):
        service.get(uuid4())


def test_project_write_rolls_back_when_activity_fails(project_env, monkeypatch):
    service, factory = project_env

    def fail_activity(*args, **kwargs):
        raise RuntimeError("activity failed")

    monkeypatch.setattr("app.infrastructure.projects.record_activity", fail_activity)

    with pytest.raises(RuntimeError, match="activity failed"):
        service.create(name="Rollback Me", description=None)

    with factory() as session:
        assert session.scalars(select(ProjectRow)).all() == []
        assert session.scalars(select(ActivityRow)).all() == []


def test_project_api(project_env):
    service, _factory = project_env
    app.dependency_overrides[get_project_service] = lambda: service
    try:
        with TestClient(app, headers={"Authorization": f"Bearer {SESSION_TOKEN}"}) as client:
            created_response = client.post(
                "/api/v1/projects",
                json={"name": "API Project", "description": "from api"},
                headers={"X-Request-ID": "api-create"},
            )
            assert created_response.status_code == 201
            created = created_response.json()
            project_id = created["id"]
            assert created["status"] == "ACTIVE"

            list_response = client.get(
                "/api/v1/projects",
                params={"status": "ACTIVE", "q": "API", "limit": 10, "offset": 0},
            )
            assert list_response.status_code == 200
            listing = list_response.json()
            assert listing["total"] == 1
            assert listing["items"][0]["id"] == project_id

            get_response = client.get(f"/api/v1/projects/{project_id}")
            assert get_response.status_code == 200

            update_response = client.patch(
                f"/api/v1/projects/{project_id}",
                json={"name": "Renamed", "status": "PAUSED"},
                headers={"X-Request-ID": "api-update"},
            )
            assert update_response.status_code == 200
            assert update_response.json()["name"] == "Renamed"
            assert update_response.json()["status"] == "PAUSED"

            archive_response = client.post(
                f"/api/v1/projects/{project_id}/archive",
                headers={"X-Request-ID": "api-archive"},
            )
            assert archive_response.status_code == 200
            assert archive_response.json()["status"] == "ARCHIVED"
            assert archive_response.json()["archived_at"] is not None

            missing_response = client.get(f"/api/v1/projects/{uuid4()}")
            assert missing_response.status_code == 404
            assert missing_response.json()["error"]["code"] == "NOT_FOUND"

            invalid_response = client.post(
                "/api/v1/projects",
                json={"name": ""},
            )
            assert invalid_response.status_code == 422
            assert invalid_response.json()["error"]["code"] == "VALIDATION_ERROR"
    finally:
        app.dependency_overrides.clear()
