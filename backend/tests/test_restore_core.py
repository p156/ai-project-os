from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from queue import Queue
from threading import Thread

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import Integer, text
from test_restore_validation import recovery as recovery

from app.application import restore as core
from app.application.backup import BackupError, create_backup
from app.application.restore_validation import RestoreValidationService
from app.domain.common import ConflictError
from app.infrastructure import restore_files as files
from app.infrastructure.db import LeasedConnection, create_sqlite_engine
from app.infrastructure.migrations import migration_config
from app.infrastructure.models import Base
from app.infrastructure.restore_gate import acquire_data_lease, drain, operation_lock
from app.main import app
from app.paths import ensure_app_paths
from app.security.session import SESSION_TOKEN


def fail(*args, **kwargs):
    raise OSError("C:/private/secret/token - simulated failure")


def rows(database):
    with closing(sqlite3.connect(database)) as connection:
        return {
            table.name: connection.execute(
                f'SELECT * FROM "{table.name}" ORDER BY rowid'
            ).fetchall()
            for table in Base.metadata.sorted_tables
            if connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name=?", (table.name,)
            ).fetchone()
        }


def current_data(paths):
    # SQLite readonly readers may create empty WAL/SHM coordination files, not data writes.
    return {
        key: value
        for key, value in files.fingerprint(paths).items()
        if not key[1].endswith(("-wal", "-shm"))
    }


@pytest.fixture
def restore_case(recovery):
    root, _, _, _ = recovery
    paths = ensure_app_paths(root)
    # Include all domain entities, not just file existence, in the recovery point.
    statuses = {
        "goals": "ACTIVE",
        "tasks": "TODO",
        "decisions": "DRAFT",
        "notes": "INBOX",
        "approval_requests": "PENDING",
        "work_sessions": "ACTIVE",
    }
    with closing(sqlite3.connect(paths.database)) as connection:
        for table in Base.metadata.sorted_tables:
            if table.name in {"projects", "artifacts", "artifact_versions"}:
                continue
            values = {}
            for column in table.columns:
                value = None if column.nullable else "sample"
                if isinstance(column.type, Integer):
                    value = None if column.nullable else 0
                if column.name == "id":
                    value = table.name
                elif column.name == "project_id":
                    value = "p1"
                elif column.name == "decision_id":
                    value = "decisions"
                elif column.name == "work_session_id":
                    value = "work_sessions"
                elif column.name == "context_id":
                    value = "contexts"
                elif column.name == "activity_id":
                    value = "activities"
                elif column.name == "status":
                    value = statuses[table.name]
                elif table.name == "tasks":
                    value = {
                        "block_reason": "記録した理由",
                        "ownership": "AI",
                        "next_action": "復元する次の行動",
                        "revision": 7,
                    }.get(column.name, value)
                elif table.name == "today_task_selections":
                    value = {
                        "task_id": "tasks",
                        "plan_date": "2026-10-15",
                        "timezone": "Asia/Tokyo",
                        "state": "SELECTED",
                        "revision": 1,
                        "created_at": "2026-10-15T00:00:00+00:00",
                        "updated_at": "2026-10-15T00:00:00+00:00",
                    }.get(column.name, value)
                values[column.name] = value
            names = ",".join(f'"{name}"' for name in values)
            placeholders = ",".join("?" for _ in values)
            connection.execute(
                f'INSERT INTO "{table.name}" ({names}) VALUES ({placeholders})',
                tuple(values.values()),
            )
        connection.commit()
    expected = rows(paths.database)
    backup = create_backup(paths.database, paths.artifacts, paths.backups)
    with closing(sqlite3.connect(paths.database)) as connection:
        connection.execute("UPDATE projects SET name='Current, not snapshot'")
        connection.commit()
    return paths, backup.package_path, expected, core.RestoreService(paths)


def assert_emergencies(paths, result):
    validator = RestoreValidationService(paths.temp / "check")
    for backup_id in result.emergency_backup_ids:
        package = paths.backups / "emergency" / (backup_id + ".zip")
        assert package.is_file()
        assert validator.validate(package).status == "VALID"


def test_restore_current_full_domain_and_versions(restore_case):
    paths, package, expected, service = restore_case
    result = service.restore(package)
    assert result.status == "COMPLETED", result
    assert result.restart_required and not result.manual_recovery_required
    assert rows(paths.database) == expected
    assert [p.read_bytes() for p in sorted(paths.artifacts.rglob("hello.txt"))] == [
        b"hello 1",
        b"hello 2",
    ]
    assert len(result.emergency_backup_ids) == 2
    assert_emergencies(paths, result)
    assert service.marker.exists()
    with pytest.raises(ConflictError):
        acquire_data_lease(paths.root)
    # Actual new process: acknowledge successful switch, verify again, remove short-term rollback.
    script = (
        "from pathlib import Path; from app.application.restore import check_restore_startup; "
        "from app.paths import ensure_app_paths; "
        "from app.infrastructure.db import create_sqlite_engine; "
        "from sqlalchemy import text; import sys; root=Path(sys.argv[1]); "
        "check_restore_startup(root); p=ensure_app_paths(root); "
        "e=create_sqlite_engine(p.database); c=e.connect(); "
        "assert c.execute(text('SELECT name FROM projects')).scalar()=='Example'; c.close()"
    )
    subprocess.run([sys.executable, "-c", script, str(paths.root)], check=True, timeout=20)
    assert not service.marker.exists()
    assert not list(paths.temp.glob("restore-*"))
    assert_emergencies(paths, result)
    # An old MCP/API process must not reconnect even after the new launcher cleared the marker.
    with pytest.raises(ConflictError):
        acquire_data_lease(paths.root)


@pytest.mark.parametrize("stage", ["validation", "disk", "emergency", "materialize", "final"])
def test_pre_switch_failures_do_not_change_current(restore_case, monkeypatch, stage):
    paths, package, _, service = restore_case
    before = current_data(paths)
    if stage == "validation":
        package = paths.temp / "bad.zip"
        package.write_bytes(b"not a zip")
    elif stage == "disk":
        monkeypatch.setattr(files.shutil, "disk_usage", lambda _: type("Space", (), {"free": 0})())
    elif stage == "emergency":
        monkeypatch.setattr(service, "_emergency", fail)
    elif stage == "materialize":
        monkeypatch.setattr(files, "materialize", fail)
    else:
        monkeypatch.setattr(service.validator, "verify_materialized", fail)
    result = service.restore(package)
    assert result.status == "FAILED"
    assert "private" not in repr(result) and "secret" not in repr(result)
    assert current_data(paths) == before
    assert not service.marker.exists()
    assert not list(paths.temp.glob("restore-*"))
    assert_emergencies(paths, result)


@pytest.mark.parametrize("index", range(4))
def test_each_switch_failure_recovers_current(restore_case, monkeypatch, index):
    paths, package, _, service = restore_case
    before = current_data(paths)
    rename = files.rename
    calls = 0

    def injected(source, destination):
        nonlocal calls
        current = calls
        calls += 1
        if current == index:
            fail()
        rename(source, destination)

    monkeypatch.setattr(files, "rename", injected)
    result = service.restore(package)
    assert result.status == "FAILED" and result.code == "SWITCH_FAILED"
    assert not result.manual_recovery_required
    assert current_data(paths) == before
    assert result.restart_required == (index > 0)
    assert_emergencies(paths, result)
    if index:
        assert json.loads(service.marker.read_text())["state"] == "ROLLED_BACK_RESTART_REQUIRED"


def test_post_switch_failure_rolls_back(restore_case, monkeypatch):
    paths, package, _, service = restore_case
    before = current_data(paths)
    verify = service.validator.verify_materialized
    calls = 0

    def injected(*args):
        nonlocal calls
        calls += 1
        if calls == 2:
            fail()
        verify(*args)

    monkeypatch.setattr(service.validator, "verify_materialized", injected)
    result = service.restore(package)
    assert result.code == "POST_SWITCH_VERIFICATION_FAILED"
    assert result.restart_required and not result.manual_recovery_required
    assert current_data(paths) == before
    assert_emergencies(paths, result)


def test_rollback_failure_retains_recovery_material_and_refuses_startup(restore_case, monkeypatch):
    paths, package, _, service = restore_case
    rename = files.rename
    calls = 0

    def injected(source, destination):
        nonlocal calls
        calls += 1
        if calls in {4, 5}:
            fail()
        rename(source, destination)

    monkeypatch.setattr(files, "rename", injected)
    result = service.restore(package)
    assert result.code == "RECOVERY_FAILED"
    assert result.manual_recovery_required and result.restart_required
    assert list(paths.temp.glob("restore-*/rollback/data"))
    assert_emergencies(paths, result)
    with pytest.raises(ConflictError, match="Manual recovery"):
        core.check_restore_startup(paths.root)


@pytest.mark.parametrize("index", range(4))
def test_crash_after_each_rename_is_not_automatically_replayed(restore_case, monkeypatch, index):
    paths, package, _, service = restore_case
    rename = files.rename
    calls = 0

    class Crash(BaseException):
        pass

    def injected(source, destination):
        nonlocal calls
        current = calls
        calls += 1
        rename(source, destination)
        if current == index:
            raise Crash()

    monkeypatch.setattr(files, "rename", injected)
    with pytest.raises(Crash):
        service.restore(package)
    before = current_data(paths)
    with pytest.raises(ConflictError):
        core.check_restore_startup(paths.root)
    assert current_data(paths) == before
    assert service.marker.exists() and list(paths.backups.glob("emergency/*.zip"))


def test_shared_operation_lock(restore_case):
    paths, package, _, service = restore_case
    with operation_lock(paths.backups):
        assert service.restore(package).code == "OPERATION_BUSY"
        with pytest.raises(BackupError):
            create_backup(paths.database, paths.artifacts, paths.backups)


def test_prepare_allows_write_and_latest_emergency_preserves_it(restore_case, monkeypatch):
    paths, package, _, service = restore_case
    engine = create_sqlite_engine(paths.database)
    materialize = files.materialize

    def preparing(*args):
        assert service.restore(package).code == "OPERATION_BUSY"
        with pytest.raises(BackupError):
            create_backup(paths.database, paths.artifacts, paths.backups)
        with engine.begin() as connection:
            connection.execute(text("UPDATE projects SET name='Written during preparation'"))
        materialize(*args)

    monkeypatch.setattr(files, "materialize", preparing)
    result = service.restore(package)
    assert result.status == "COMPLETED", result
    with pytest.raises(ConflictError):
        engine.connect()
    import zipfile

    with zipfile.ZipFile(
        paths.backups / "emergency" / (result.emergency_backup_ids[-1] + ".zip")
    ) as archive:
        snapshot = paths.temp / "emergency.sqlite3"
        snapshot.write_bytes(archive.read("database.sqlite3"))
    with closing(sqlite3.connect(snapshot)) as connection:
        assert (
            connection.execute("SELECT name FROM projects").fetchone()[0]
            == "Written during preparation"
        )


def test_active_data_connection_prevents_switch(restore_case):
    paths, package, _, service = restore_case
    engine = create_sqlite_engine(paths.database)
    before = current_data(paths)
    service.drain_timeout = 0.02
    with engine.connect():
        result = service.restore(package)
        assert result.code == "MAINTENANCE_BUSY"
    # WAL headers can change on opening a connection; domain data and binaries cannot.
    assert rows(paths.database)["projects"][0][1] == "Current, not snapshot"
    assert paths.artifacts.joinpath("a1/1/hello.txt").read_bytes() == b"hello 1"
    assert before.keys() == current_data(paths).keys()
    assert not service.marker.exists()


@pytest.mark.parametrize("migration_fails", [False, True])
def test_supported_older_schema_only_migrates_working(restore_case, monkeypatch, migration_fails):
    paths, _, _, service = restore_case
    with closing(sqlite3.connect(paths.database)) as connection:
        connection.execute("DELETE FROM approval_requests")
        connection.commit()
    command.downgrade(migration_config(), "0005")
    package = create_backup(paths.database, paths.artifacts, paths.backups).package_path
    command.upgrade(migration_config(), "head")
    before = current_data(paths)
    migrate = core.migrate_working_database

    def working_only(database):
        assert database != paths.database
        assert current_data(paths) == before
        if migration_fails:
            fail()
        migrate(database)

    monkeypatch.setattr(core, "migrate_working_database", working_only)
    result = service.restore(package)
    if migration_fails:
        assert result.code == "MIGRATION_FAILED"
        assert current_data(paths) == before
        assert not service.marker.exists()
    else:
        assert result.status == "COMPLETED", result
        with closing(sqlite3.connect(paths.database)) as connection:
            assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
                "0009",
            )
            assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        assert paths.artifacts.joinpath("a1/2/hello.txt").read_bytes() == b"hello 2"
    assert_emergencies(paths, result)


def test_materialized_artifact_tampering_is_rejected(restore_case, monkeypatch):
    paths, package, _, service = restore_case
    before = current_data(paths)
    materialize = files.materialize

    def corrupt(package, work, validator):
        materialize(package, work, validator)
        (work / "artifacts/a1/1/hello.txt").write_bytes(b"tampered")

    monkeypatch.setattr(files, "materialize", corrupt)
    result = service.restore(package)
    assert result.status == "FAILED"
    assert current_data(paths) == before


def test_disk_gate_counts_emergency_and_margin(restore_case, monkeypatch):
    paths, _, _, _ = restore_case
    monkeypatch.setattr(files, "current_size", lambda _: 100)
    monkeypatch.setattr(files.shutil, "disk_usage", lambda _: type("Space", (), {"free": 10**12})())
    assert files.disk_gate(paths, 200, 300) == 900 + files.SAFETY_MARGIN + 45
    assert files.disk_gate(paths, 0, 0, critical=True) == 200 + files.SAFETY_MARGIN + 10


def test_stale_operation_lock_startup_refusal(restore_case):
    paths, _, _, _ = restore_case
    (paths.backups / ".backup.lock").write_bytes(b"crashed")
    with pytest.raises(ConflictError, match="Manual recovery"):
        core.check_restore_startup(paths.root)


def test_cross_process_connection_is_drained_before_switch(restore_case):
    paths, package, _, service = restore_case
    script = (
        "from pathlib import Path; import sys; "
        "from app.infrastructure.db import create_sqlite_engine; "
        "e=create_sqlite_engine(Path(sys.argv[1])); c=e.connect(); "
        "print('READY', flush=True); input(); c.close()"
    )
    child = subprocess.Popen(
        [sys.executable, "-c", script, str(paths.database)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    ready = Queue()
    Thread(target=lambda: ready.put(child.stdout.readline()), daemon=True).start()
    try:
        assert ready.get(timeout=10).strip() == "READY"
        service.drain_timeout = 0.05
        result = service.restore(package)
        assert result.code == "MAINTENANCE_BUSY"
        assert rows(paths.database)["projects"][0][1] == "Current, not snapshot"
        assert not service.marker.exists()
    finally:
        child.communicate("finish\n", timeout=10)
    assert child.returncode == 0
    assert service.restore(package).status == "COMPLETED"


def test_critical_section_blocks_http_and_cached_database_writes(restore_case, monkeypatch):
    paths, package, _, service = restore_case
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(paths.root))
    engine = create_sqlite_engine(paths.database)
    verify = service.validator.verify_materialized
    calls = 0

    def verifying(*args):
        nonlocal calls
        calls += 1
        if calls == 2:
            with pytest.raises(ConflictError):
                with engine.begin() as connection:
                    connection.execute(text("UPDATE projects SET name='forbidden'"))
            with TestClient(app, base_url="http://127.0.0.1:8000") as client:
                blocked = client.post(
                    "/api/v1/projects",
                    json={"name": "forbidden"},
                    headers={
                        "Authorization": f"Bearer {SESSION_TOKEN}",
                        "X-Request-ID": "restore-check",
                    },
                )
                assert blocked.status_code == 409
                assert blocked.json()["error"]["code"] == "CONFLICT"
                assert blocked.json()["error"]["request_id"] == "restore-check"
                assert blocked.headers["X-Request-ID"] == "restore-check"
                assert client.get("/api/v1/backups").status_code == 401
                assert (
                    client.post(
                        "/api/v1/backups",
                        headers={
                            "Authorization": f"Bearer {SESSION_TOKEN}",
                            "Origin": "https://evil.invalid",
                        },
                    ).status_code
                    == 403
                )
                assert (
                    client.get(
                        "/api/v1/backups",
                        headers={
                            "Authorization": f"Bearer {SESSION_TOKEN}",
                            "Host": "evil.invalid",
                        },
                    ).status_code
                    == 421
                )
        verify(*args)

    monkeypatch.setattr(service.validator, "verify_materialized", verifying)
    assert service.restore(package).status == "COMPLETED"


@pytest.mark.parametrize("stage", ["freeze", "working", "critical_disk", "critical_emergency"])
def test_additional_pre_switch_failures(restore_case, monkeypatch, stage):
    paths, package, _, service = restore_case
    before = current_data(paths)
    if stage == "freeze":
        monkeypatch.setattr(files, "freeze_package", fail)
    elif stage == "working":
        monkeypatch.setattr(files, "new_working", fail)
    elif stage == "critical_disk":
        gate = files.disk_gate

        def disk(*args, **kwargs):
            if kwargs.get("critical"):
                fail()
            return gate(*args, **kwargs)

        monkeypatch.setattr(files, "disk_gate", disk)
    else:
        emergency = service._emergency
        calls = 0

        def backup():
            nonlocal calls
            calls += 1
            if calls == 2:
                fail()
            return emergency()

        monkeypatch.setattr(service, "_emergency", backup)
    result = service.restore(package)
    assert result.status == "FAILED"
    assert current_data(paths) == before
    assert not service.marker.exists()
    assert not list(paths.temp.glob("restore-*"))
    assert_emergencies(paths, result)


def test_invalid_marker_does_not_recreate_missing_current_directory(restore_case):
    paths, _, _, service = restore_case
    paths.data.rename(paths.temp / "held-data")
    service.marker.write_text('{"state":"NEW_DATABASE"}')
    with pytest.raises(ConflictError):
        core.check_restore_startup(paths.root)
    with pytest.raises(ConflictError):
        ensure_app_paths(paths.root)
    assert not paths.data.exists()


def test_marker_cannot_cleanup_outside_working_root(restore_case):
    paths, _, _, service = restore_case
    sentinel = paths.temp / "outside"
    sentinel.mkdir()
    (sentinel / "keep").write_bytes(b"keep")
    service.marker.write_text(
        json.dumps(
            {
                "state": "ROLLED_BACK_RESTART_REQUIRED",
                "working_name": str(sentinel.resolve()),
            }
        )
    )
    with pytest.raises(ConflictError):
        core.check_restore_startup(paths.root)
    assert (sentinel / "keep").read_bytes() == b"keep"
    assert service.marker.exists()


def test_switch_marker_write_failure_still_attempts_rollback(restore_case, monkeypatch):
    paths, package, _, service = restore_case
    before = current_data(paths)
    write = core.durable_json

    def injected(path, value):
        if value.get("state") in {"NEW_ARTIFACTS", "ROLLING_BACK"}:
            fail()
        write(path, value)

    monkeypatch.setattr(core, "durable_json", injected)
    result = service.restore(package)
    assert result.status == "FAILED" and not result.manual_recovery_required
    assert current_data(paths) == before
    assert json.loads(service.marker.read_text())["state"] == "ROLLED_BACK_RESTART_REQUIRED"


def test_launcher_checks_crash_before_directory_creation_or_migration(restore_case, monkeypatch):
    from types import SimpleNamespace

    from app import launcher

    paths, _, _, service = restore_case
    service.marker.write_text('{"state":"VERIFYING"}')
    monkeypatch.setattr(
        launcher, "parse_args", lambda: SimpleNamespace(host="127.0.0.1", port=8000)
    )
    monkeypatch.setattr(launcher, "acquire_or_focus", lambda *args: True)
    monkeypatch.setattr(launcher, "ensure_app_paths", lambda: pytest.fail("must not create paths"))
    monkeypatch.setattr(
        launcher, "upgrade_database", lambda: pytest.fail("must not migrate current")
    )
    with pytest.raises(ConflictError):
        launcher.main()


def test_failed_connection_close_does_not_release_live_handle_lease(restore_case):
    paths, _, _, _ = restore_case
    connection = sqlite3.connect(":memory:", factory=LeasedConnection)
    connection._data_lease = acquire_data_lease(paths.root)
    errors = []

    def wrong_thread():
        try:
            connection.close()
        except sqlite3.ProgrammingError as error:
            errors.append(error)

    thread = Thread(target=wrong_thread)
    thread.start()
    thread.join(timeout=5)
    assert errors
    try:
        with pytest.raises(ConflictError):
            drain(paths.root, 0.01)
    finally:
        connection.close()
    drain(paths.root, 0.01)


def test_rollback_startup_preserves_preexisting_unreferenced_regular_files(
    restore_case, monkeypatch
):
    paths, package, _, service = restore_case
    orphan = paths.artifacts / "preexisting-orphan"
    orphan.write_bytes(b"keep previous current state")
    before = current_data(paths)
    rename = files.rename
    calls = 0

    def injected(source, destination):
        nonlocal calls
        calls += 1
        if calls == 2:
            fail()
        rename(source, destination)

    monkeypatch.setattr(files, "rename", injected)
    result = service.restore(package)
    assert result.status == "FAILED" and not result.manual_recovery_required
    assert current_data(paths) == before
    core.check_restore_startup(paths.root)
    assert orphan.read_bytes() == b"keep previous current state"
    assert not service.marker.exists()
