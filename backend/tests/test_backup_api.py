from fastapi.testclient import TestClient

from app.api.dependencies import get_backup_service
from app.application.backup import BackupService
from app.main import app
from app.security.session import SESSION_TOKEN


class FakeBackupService(BackupService):
    def __init__(self):
        self.created = {
            "backup_id": "backup-test",
            "created_at": "2026-10-04T00:00:00+00:00",
            "status": "COMPLETED",
            "verification_result": "PASSED",
            "backup_size": 123,
            "failure_reason": None,
            "format_version": 1,
            "application_version": None,
            "schema_version": "0006",
            "database": {"file": "database.sqlite3", "verification": "PASSED"},
            "artifact_count": 0,
            "artifact_total_size": 0,
        }

    def create(self):
        return self.created

    def list(self):
        return [self.created]

    def get(self, backup_id):
        if backup_id != "backup-test":
            from app.domain.common import NotFoundError

            raise NotFoundError("Backup was not found.")
        return self.created


def test_backup_api_and_security_boundary():
    app.dependency_overrides[get_backup_service] = FakeBackupService
    auth = {"Authorization": f"Bearer {SESSION_TOKEN}"}
    try:
        with TestClient(app, base_url="http://127.0.0.1:8000") as client:
            created = client.post(
                "/api/v1/backups", headers={**auth, "Origin": "http://127.0.0.1:8000"}
            )
            assert created.status_code == 201
            assert created.json()["verification_result"] == "PASSED"
            assert (
                client.get("/api/v1/backups", headers=auth).json()[0]["backup_id"] == "backup-test"
            )
            detail = client.get("/api/v1/backups/backup-test", headers=auth)
            assert detail.status_code == 200
            assert "database.sqlite3" in detail.text
            missing = client.get("/api/v1/backups/unknown", headers=auth)
            assert missing.status_code == 404
            assert missing.json()["error"]["code"] == "NOT_FOUND"
            assert (
                client.post(
                    "/api/v1/backups", headers={"Origin": "http://127.0.0.1:8000"}
                ).status_code
                == 401
            )
            assert (
                client.post(
                    "/api/v1/backups",
                    headers={**auth, "Origin": "https://evil.example"},
                ).status_code
                == 403
            )
    finally:
        app.dependency_overrides.pop(get_backup_service, None)
