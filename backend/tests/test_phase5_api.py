from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.dependencies import get_phase3_service, get_phase5_service, get_search_session
from app.application.phase3 import Phase3Service
from app.application.phase5 import Phase5Service
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import Base, ProjectRow
from app.main import app
from app.paths import ensure_app_paths
from app.security.session import SESSION_TOKEN


def test_phase5_owner_flow(tmp_path):
    paths = ensure_app_paths(tmp_path / "AIProjectOS")
    engine = create_sqlite_engine(paths.database)
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            """CREATE VIRTUAL TABLE search_index USING fts5(
            entity_type UNINDEXED, entity_id UNINDEXED, project_id UNINDEXED,
            goal_id UNINDEXED, status UNINDEXED, updated_at UNINDEXED,
            title, content, tokenize='unicode61')"""
        )
    with factory.begin() as session:
        for project_id in (
            "11111111-1111-1111-1111-111111111111",
            "22222222-2222-2222-2222-222222222222",
        ):
            session.add(
                ProjectRow(
                    id=project_id,
                    name="Project",
                    description=None,
                    status="ACTIVE",
                    created_at="2026-09-27T00:00:00Z",
                    updated_at="2026-09-27T00:00:00Z",
                    archived_at=None,
                )
            )
    phase3 = Phase3Service(factory, paths)
    phase5 = Phase5Service(factory, paths)
    app.dependency_overrides[get_phase3_service] = lambda: phase3
    app.dependency_overrides[get_phase5_service] = lambda: phase5

    def search_session():
        with factory() as session:
            yield session

    app.dependency_overrides[get_search_session] = search_session
    project_id = "11111111-1111-1111-1111-111111111111"
    try:
        with TestClient(app, headers={"Authorization": f"Bearer {SESSION_TOKEN}"}) as client:
            draft = client.post(
                f"/api/v1/projects/{project_id}/decisions",
                json={"title": "Choose", "decision": "First"},
            )
            assert draft.status_code == 201
            decision_id = draft.json()["id"]
            assert (
                client.get(f"/api/v1/projects/{project_id}/decisions").json()[0]["id"]
                == decision_id
            )
            edit = client.patch(f"/api/v1/decisions/{decision_id}", json={"reason": "Needed"})
            assert edit.status_code == 200, edit.text
            active = client.post(f"/api/v1/decisions/{decision_id}/activate")
            assert active.status_code == 200, active.text
            assert active.json()["decided_at"]
            assert (
                client.patch(f"/api/v1/decisions/{decision_id}", json={"title": "No"}).status_code
                == 409
            )
            successor = client.post(
                f"/api/v1/projects/{project_id}/decisions",
                json={
                    "title": "Replace",
                    "decision": "Second",
                    "supersedes_decision_id": decision_id,
                },
            )
            assert successor.status_code == 201, successor.text
            assert (
                client.post(f"/api/v1/decisions/{successor.json()['id']}/activate").status_code
                == 200
            )
            assert client.get(f"/api/v1/decisions/{decision_id}").json()["status"] == "SUPERSEDED"

            context = client.post(
                f"/api/v1/projects/{project_id}/contexts",
                json={"type": "REFERENCE", "title": "Ref", "content": "Body"},
            )
            assert context.status_code == 201, context.text
            context_id = context.json()["id"]
            assert (
                client.patch(
                    f"/api/v1/contexts/{context_id}", json={"title": "Updated"}
                ).status_code
                == 200
            )
            assert len(client.get(f"/api/v1/projects/{project_id}/contexts?q=Updated").json()) == 1

            note = client.post(f"/api/v1/projects/{project_id}/notes", json={"content": "Inbox"})
            assert note.status_code == 201
            note_id = note.json()["id"]
            assert client.get(f"/api/v1/projects/{project_id}/notes?status=INBOX").json()
            organized = client.patch(f"/api/v1/notes/{note_id}", json={"status": "ORGANIZED"})
            assert organized.status_code == 200
            assert organized.json()["status"] == "ORGANIZED"

            uploaded = client.post(
                f"/api/v1/projects/{project_id}/artifacts",
                files={"file": ("first.txt", b"first", "text/plain")},
            )
            assert uploaded.status_code == 201, uploaded.text
            artifact_id = uploaded.json()["artifact"]["id"]
            added = client.post(
                f"/api/v1/artifacts/{artifact_id}/versions",
                files={"file": ("second.txt", b"second", "text/plain")},
            )
            assert added.status_code == 201, added.text
            assert added.json()["version"] == 2
            assert client.get(f"/api/v1/artifacts/{artifact_id}/download").content == b"second"
            assert (
                client.get(f"/api/v1/artifacts/{artifact_id}/versions/1/download").content
                == b"first"
            )
            assert len(client.get(f"/api/v1/artifacts/{artifact_id}/versions").json()) == 2
            assert (
                client.get(f"/api/v1/artifacts/{artifact_id}/versions/3/download").status_code
                == 404
            )
            assert (
                client.post(
                    f"/api/v1/artifacts/{artifact_id}/versions", files={"file": ("../bad", b"bad")}
                ).status_code
                == 422
            )
            assert len(client.get(f"/api/v1/projects/{project_id}/activities").json()) >= 4
            assert (
                client.post(
                    f"/api/v1/projects/{project_id}/context-preview", json={"query": "Choose"}
                ).status_code
                == 200
            )
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
