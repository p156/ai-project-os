import json
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.dependencies import get_approval_service, get_phase3_service, get_phase5_service
from app.application.phase3 import Phase3Service
from app.application.phase5 import Phase5Service
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import Base, ProjectRow
from app.main import app
from app.paths import ensure_app_paths
from app.security.session import SESSION_TOKEN


def test_approval_list_endpoint_returns_requests(tmp_path):
    paths = ensure_app_paths(tmp_path / "AIProjectOS")
    engine = create_sqlite_engine(paths.database)
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    project_id = str(uuid4())
    with factory.begin() as session:
        session.add(
            ProjectRow(
                id=project_id,
                name="Project",
                description=None,
                status="ACTIVE",
                created_at="t",
                updated_at="t",
                archived_at=None,
            )
        )
    phase3 = Phase3Service(factory, paths)
    phase5 = Phase5Service(factory, paths)
    app.dependency_overrides[get_phase3_service] = lambda: phase3
    app.dependency_overrides[get_phase5_service] = lambda: phase5
    app.dependency_overrides[get_approval_service] = lambda: __import__(
        "app.application.approvals", fromlist=["ApprovalService"]
    ).ApprovalService(factory, phase3.decisions_service)
    try:
        with TestClient(app, headers={"Authorization": f"Bearer {SESSION_TOKEN}"}) as client:
            decision = client.post(
                f"/api/v1/projects/{project_id}/decisions",
                json={"title": "Choose", "decision": "First"},
            ).json()
            created = client.post(
                f"/api/v1/decisions/{decision['id']}/approval-requests",
                json={"operation": "ACTIVATE", "reason": "Review"},
            )
            assert created.status_code == 201
            listed = client.get("/api/v1/approvals")
            assert listed.status_code == 200
            assert listed.json()[0]["id"] == created.json()["id"]
            approved = client.post(f"/api/v1/approval-requests/{created.json()['id']}/approve")
            assert approved.status_code == 200
            assert approved.json()["status"] == "EXECUTED"
            activities = client.get(f"/api/v1/projects/{project_id}/activities").json()
            executed = next(item for item in activities if item["operation"] == "APPROVAL_EXECUTED")
            assert executed["user_approved"] == 1
            assert json.loads(executed["before_json"])["decision"]["status"] == "DRAFT"
            assert json.loads(executed["after_json"])["decision"]["status"] == "ACTIVE"
    finally:
        app.dependency_overrides.clear()
