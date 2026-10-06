from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from queue import Queue
from threading import Event, Thread

import pytest
from alembic import command
from fastapi.testclient import TestClient
from test_restore_core import current_data, rows
from test_restore_core import restore_case as restore_case
from test_restore_validation import recovery as recovery

from app.api.dependencies import get_restore_api_service
from app.application.backup import create_backup
from app.application.restore import RestoreResult
from app.application.restore_api import MAX_REVIEWS, RestoreAPIService
from app.infrastructure import restore_files
from app.infrastructure.migrations import migration_config
from app.infrastructure.restore_gate import operation_lock
from app.main import app
from app.security.session import SESSION_TOKEN


@pytest.fixture
def api_case(restore_case):
    paths, package, expected, core = restore_case
    service = RestoreAPIService(paths, core)
    app.dependency_overrides[get_restore_api_service] = lambda: service
    try:
        with TestClient(
            app,
            base_url="http://127.0.0.1:8000",
            headers={
                "Authorization": f"Bearer {SESSION_TOKEN}",
                "X-Request-ID": "restore-api-test",
            },
        ) as client:
            yield paths, package, expected, service, client
    finally:
        app.dependency_overrides.pop(get_restore_api_service, None)


def review(client, package):
    response = client.post(f"/api/v1/backups/{package.stem}/validate")
    assert response.status_code == 200, response.text
    return response.json()


def execute(client, package, payload):
    return client.post(
        f"/api/v1/backups/{package.stem}/restore",
        json={
            "confirmed": True,
            "review_token": payload["review_token"],
        },
    )


def test_real_review_and_restore_with_own_http_lease_removed(api_case):
    paths, package, expected, service, client = api_case
    payload = review(client, package)
    assert payload["status"] == "VALID"
    assert payload["backup_id"] == package.stem
    assert payload["database_valid"] and payload["artifacts_valid"]
    assert payload["schema_version"] == "0007"
    assert payload["artifact_count"] == 2
    assert payload["backup_status"] == "COMPLETED"
    assert payload["created_at"] and payload["backup_size"] == package.stat().st_size
    assert payload["restore_space_required"] > 0
    assert len(payload["review_token"]) == 64
    assert "current/" not in json.dumps(payload) and str(paths.root) not in json.dumps(payload)
    response = execute(client, package, payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "COMPLETED" and result["restart_required"]
    assert not result["manual_recovery_required"]
    assert len(result["emergency_backup_ids"]) == 2
    assert result["request_id"] == response.headers["X-Request-ID"] == "restore-api-test"
    assert rows(paths.database) == expected
    for backup_id in result["emergency_backup_ids"]:
        assert (paths.backups / "emergency" / (backup_id + ".zip")).exists()
    assert client.post("/api/v1/projects", json={"name": "blocked"}).status_code == 409
    assert client.get("/api/v1/backups").status_code == 409
    assert service.core.marker.exists()


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"confirmed": True},
        {"confirmed": False, "review_token": "a" * 64},
        {"confirmed": "true", "review_token": "a" * 64},
        {"confirmed": 1, "review_token": "a" * 64},
        {"confirmed": True, "review_token": "a" * 64, "path": "C:/private/secret.zip"},
    ],
)
def test_confirmation_contract_rejects_missing_coercion_extra_path(api_case, body):
    paths, package, _, _, client = api_case
    before = current_data(paths)
    response = client.post(f"/api/v1/backups/{package.stem}/restore", json=body)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] in {"VALIDATION_ERROR", "CONFIRMATION_REQUIRED"}
    assert error["request_id"] == "restore-api-test"
    assert "secret.zip" not in response.text
    assert current_data(paths) == before


def test_invalid_archive_has_no_review_token_and_cannot_restore(api_case):
    paths, package, _, _, client = api_case
    before = current_data(paths)
    package.write_bytes(b"invalid")
    payload = review(client, package)
    assert payload["status"] == "INVALID" and payload["review_token"] is None
    assert payload["errors"]
    response = client.post(
        f"/api/v1/backups/{package.stem}/restore",
        json={
            "confirmed": True,
            "review_token": "a" * 64,
        },
    )
    assert response.status_code == 409 and response.json()["error"]["code"] == "REVIEW_EXPIRED"
    assert current_data(paths) == before


@pytest.mark.parametrize("operation", ["validate", "restore"])
@pytest.mark.parametrize("backup_id", ["unknown", "backup-20261004T000000-aaaaaaaaaaaa", "C:evil"])
def test_unknown_backup_has_safe_error_contract(api_case, operation, backup_id):
    _, _, _, _, client = api_case
    response = client.post(
        f"/api/v1/backups/{backup_id}/{operation}",
        json={
            "confirmed": True,
            "review_token": "a" * 64,
        }
        if operation == "restore"
        else None,
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    assert response.json()["error"]["request_id"] == "restore-api-test"


def test_review_migration_backup(api_case):
    paths, _, _, service, client = api_case
    with closing(sqlite3.connect(paths.database)) as connection:
        connection.execute("DELETE FROM approval_requests")
        connection.commit()
    command.downgrade(migration_config(), "0005")
    package = create_backup(paths.database, paths.artifacts, paths.backups).package_path
    command.upgrade(migration_config(), "head")
    payload = review(client, package)
    assert payload["status"] == "VALID_REQUIRES_MIGRATION" and payload["requires_migration"]
    assert payload["schema_version"] == "0005"
    response = execute(client, package, payload)
    assert response.status_code == 200, response.text
    assert service.core.validator._database(paths.database, "0007")


def test_restore_busy_uses_lock_and_consumes_review(api_case):
    paths, package, _, _, client = api_case
    payload = review(client, package)
    before = current_data(paths)
    with operation_lock(paths.backups):
        response = execute(client, package, payload)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "RESTORE_BUSY"
    assert current_data(paths) == before
    replay = execute(client, package, payload)
    assert replay.status_code == 409 and replay.json()["error"]["code"] == "REVIEW_EXPIRED"


@pytest.mark.parametrize("case", ["expired", "different_backup"])
def test_review_cannot_be_reused_for_other_backup_or_after_expiry(api_case, case):
    paths, package, _, service, client = api_case
    payload = review(client, package)
    before = current_data(paths)
    if case == "expired":
        entry = service.reviews[payload["review_token"]]
        service.reviews[payload["review_token"]] = replace(entry, expires=-1)
    else:
        package = create_backup(paths.database, paths.artifacts, paths.backups).package_path
    response = execute(client, package, payload)
    assert response.status_code == 409 and response.json()["error"]["code"] == "REVIEW_EXPIRED"
    assert current_data(paths) == before


@pytest.mark.parametrize(
    "code,public,status",
    [
        ("INSUFFICIENT_DISK_SPACE", "INSUFFICIENT_SPACE", 409),
        ("EMERGENCY_BACKUP_FAILED", "EMERGENCY_BACKUP_FAILED", 500),
        ("MIGRATION_FAILED", "MIGRATION_FAILED", 500),
        ("FINAL_VERIFICATION_FAILED", "FINAL_VERIFICATION_FAILED", 500),
        ("SWITCH_FAILED", "SWITCH_FAILED", 500),
        ("RECOVERY_FAILED", "RECOVERY_REQUIRED", 409),
        ("C:/private/secret-token stack trace SQL", "RESTORE_FAILED", 500),
    ],
)
def test_core_error_mapping_preserves_blocking_flags_without_exposure(
    api_case, monkeypatch, code, public, status
):
    _, package, _, service, client = api_case
    payload = review(client, package)
    monkeypatch.setattr(
        service.core,
        "restore",
        lambda *args, **kwargs: RestoreResult(
            "FAILED",
            code,
            restart_required=True,
            manual_recovery_required=code == "RECOVERY_FAILED",
            emergency_backup_ids=(package.stem, "C:/private/secret"),
        ),
    )
    response = execute(client, package, payload)
    assert response.status_code == status
    error = response.json()["error"]
    assert error["code"] == public and error["restart_required"]
    assert error["manual_recovery_required"] == (code == "RECOVERY_FAILED")
    assert error["emergency_backup_ids"] == [package.stem]
    assert "private" not in response.text and "secret" not in response.text
    assert error["request_id"] == "restore-api-test"


@pytest.mark.parametrize("tamper", ["invalid", "different_valid", "after_initial_validation"])
def test_package_changed_after_review_is_refused_without_current_mutation(
    api_case, monkeypatch, tamper
):
    paths, package, _, service, client = api_case
    payload = review(client, package)
    before = current_data(paths)
    if tamper == "invalid":
        package.write_bytes(b"tampered")
    else:
        # Another fully valid package must not substitute for the reviewed identity.
        other = create_backup(paths.database, paths.artifacts, paths.backups).package_path
        if tamper == "different_valid":
            package.write_bytes(other.read_bytes())
        else:
            freeze = restore_files.freeze_package

            def injected(source, destination, maximum):
                if source == package:
                    source.write_bytes(other.read_bytes())
                freeze(source, destination, maximum)

            monkeypatch.setattr(restore_files, "freeze_package", injected)
    response = execute(client, package, payload)
    assert response.status_code in {409, 422}, response.text
    assert response.json()["error"]["code"] in {"BACKUP_CHANGED", "INVALID_BACKUP"}
    assert current_data(paths) == before
    assert not service.core.marker.exists()


@pytest.mark.parametrize("operation", ["validate", "restore"])
@pytest.mark.parametrize(
    "security,status",
    [
        ("missing_token", 401),
        ("invalid_token", 401),
        ("host", 421),
        ("origin", 403),
    ],
)
def test_restore_endpoints_do_not_bypass_phase7_security(api_case, operation, security, status):
    paths, package, _, _, client = api_case
    before = current_data(paths)
    headers = {"Authorization": f"Bearer {SESSION_TOKEN}", "X-Request-ID": "security-test"}
    if security == "missing_token":
        headers["Authorization"] = ""
    elif security == "invalid_token":
        headers["Authorization"] = "Bearer wrong"
    elif security == "host":
        headers["Host"] = "evil.invalid"
    else:
        headers["Origin"] = "https://evil.invalid"
    response = client.post(
        f"/api/v1/backups/{package.stem}/{operation}",
        headers=headers,
        json={"confirmed": True, "review_token": "a" * 64},
    )
    assert response.status_code == status
    assert response.json()["error"]["request_id"] == "security-test"
    assert current_data(paths) == before


def test_review_cache_is_bounded(api_case):
    _, package, _, service, client = api_case
    payload = review(client, package)
    entry = service.reviews[payload["review_token"]]
    service.reviews = {str(i): entry for i in range(MAX_REVIEWS)}
    fresh = review(client, package)
    assert len(service.reviews) == MAX_REVIEWS
    assert fresh["review_token"] in service.reviews and "0" not in service.reviews


@pytest.mark.parametrize("same_review", [True, False])
def test_concurrent_restore_requests_do_not_deadlock_or_double_restore(
    api_case, monkeypatch, same_review
):
    _, package, _, _, client = api_case
    first = review(client, package)
    second = first if same_review else review(client, package)
    preparing, proceed = Event(), Event()
    materialize = restore_files.materialize
    responses = Queue()

    def paused(*args):
        preparing.set()
        assert proceed.wait(timeout=10)
        materialize(*args)

    monkeypatch.setattr(restore_files, "materialize", paused)
    worker = Thread(target=lambda: responses.put(execute(client, package, first)), daemon=True)
    worker.start()
    try:
        assert preparing.wait(timeout=10)
        rejected = execute(client, package, second)
        assert rejected.status_code == 409
        assert rejected.json()["error"]["code"] == (
            "REVIEW_EXPIRED" if same_review else "RESTORE_BUSY"
        )
        assert client.get("/api/v1/health").status_code == 200
    finally:
        proceed.set()
        worker.join(timeout=15)
    assert not worker.is_alive()
    response = responses.get(timeout=1)
    assert response.status_code == 200, response.text
    assert response.json()["restart_required"]


@pytest.mark.parametrize("marker", [False, True])
def test_unexpected_core_exception_is_sanitized_and_blocks_if_uncertain(
    api_case, monkeypatch, marker
):
    _, package, _, service, client = api_case
    payload = review(client, package)

    def unexpected(*args, **kwargs):
        if marker:
            service.core.marker.write_text('{"state":"VERIFYING"}')
        raise OSError("C:/private/secret token SQL stack")

    monkeypatch.setattr(service.core, "restore", unexpected)
    response = execute(client, package, payload)
    error = response.json()["error"]
    assert error["code"] == ("RECOVERY_REQUIRED" if marker else "RESTORE_FAILED")
    assert error["manual_recovery_required"] == marker
    assert "private" not in response.text and "secret" not in response.text


def test_incomplete_working_package_and_manifest_alias_are_not_reviewable(api_case):
    paths, package, _, _, client = api_case
    working = paths.backups / (".working-" + package.stem)
    working.mkdir()
    (working / "database.sqlite3").write_bytes(b"partial")
    missing_id = "backup-20261005T000000-aaaaaaaaaaaa"
    assert client.post(f"/api/v1/backups/{missing_id}/validate").status_code == 404
    # A valid ZIP whose manifest identifies another package is not a completed named backup.
    alias = paths.backups / (missing_id + ".zip")
    alias.write_bytes(package.read_bytes())
    payload = client.post(f"/api/v1/backups/{missing_id}/validate").json()
    assert payload["status"] == "INVALID" and payload["review_token"] is None


def test_actual_working_verification_failure_has_specific_safe_code(api_case, monkeypatch):
    paths, package, _, service, client = api_case
    payload = review(client, package)
    before = current_data(paths)
    materialize = restore_files.materialize

    def tamper(*args):
        materialize(*args)
        work = args[1]
        (work / "artifacts/a1/1/hello.txt").write_bytes(b"bad")

    monkeypatch.setattr(restore_files, "materialize", tamper)
    response = execute(client, package, payload)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "FINAL_VERIFICATION_FAILED"
    assert not response.json()["error"]["restart_required"]
    assert current_data(paths) == before and not service.core.marker.exists()
