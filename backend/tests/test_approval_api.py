from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.dependencies import get_approval_service, get_phase3_service
from app.application.phase3 import Phase3Service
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
    app.dependency_overrides[get_phase3_service] = lambda: phase3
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
    finally:
        app.dependency_overrides.clear()
