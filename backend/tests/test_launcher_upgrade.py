import json
import sqlite3
from contextlib import closing

import pytest
from alembic import command

from app.application import upgrade
from app.application.restore import check_restore_startup
from app.application.restore_validation import RestoreValidationService
from app.domain.common import ConflictError, StorageError
from app.infrastructure.db import create_sqlite_engine
from app.infrastructure.migrations import migration_config
from app.infrastructure.restore_gate import STATE_FILE, acquire_data_lease
from app.paths import ensure_app_paths


@pytest.fixture
def previous(tmp_path, request):
    paths = ensure_app_paths(tmp_path / "isolated")
    engine = create_sqlite_engine(paths.database)
    config = migration_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, getattr(request, "param", "0010"))
        connection.exec_driver_sql(
            "INSERT INTO projects VALUES ('demo', 'Synthetic', NULL, 'ACTIVE', 'x', 'x', NULL)"
        )
    engine.dispose()
    return paths


def marker(paths):
    return paths.runtime / STATE_FILE


@pytest.mark.parametrize("previous", ["0009", "0010"], indirect=True)
def test_verified_backup_precedes_upgrade_and_existing_data_survives(previous, monkeypatch):
    original = upgrade.migrate_working_database
    source = upgrade._schema(previous)

    def migrate(database):
        state = json.loads(marker(previous).read_text())
        assert state["state"] == "UPGRADE_IN_PROGRESS"
        assert state["source_schema"] == source and state["target_schema"] == "0011"
        package = previous.backups / (state["backup_id"] + ".zip")
        report = RestoreValidationService(previous.temp / "check").validate(package)
        assert report.status == "VALID_REQUIRES_MIGRATION" and report.schema_version == source
        with pytest.raises(ConflictError):
            acquire_data_lease(previous.root)
        original(database)

    monkeypatch.setattr(upgrade, "migrate_working_database", migrate)
    upgrade.upgrade_database(previous)
    assert upgrade._schema(previous) == "0011"
    assert not marker(previous).exists()
    acquire_data_lease(previous.root).close()
    with closing(sqlite3.connect(previous.database)) as db:
        assert db.execute("SELECT name FROM projects").fetchone() == ("Synthetic",)
    upgrade.upgrade_database(previous)
    assert len(list(previous.backups.glob("backup-*.zip"))) == 1


@pytest.mark.parametrize("step", ["disk_gate", "_create_backup", "validate"])
def test_preparation_failure_retains_old_schema_and_does_not_start_migration(
    previous, monkeypatch, step
):
    def fail(*args):
        raise OSError("synthetic preparation failure")

    if step == "validate":
        monkeypatch.setattr(RestoreValidationService, step, fail)
    else:
        monkeypatch.setattr(upgrade, step, fail)
    monkeypatch.setattr(
        upgrade, "migrate_working_database", lambda *_: pytest.fail("migration ran")
    )
    with pytest.raises(StorageError, match="No migration was started"):
        upgrade.upgrade_database(previous)
    assert upgrade._schema(previous) == "0010"
    assert not marker(previous).exists()


def test_migration_failure_blocks_restart_and_keeps_verified_backup(previous, monkeypatch):
    def fail(_):
        raise RuntimeError("synthetic interrupted migration")

    monkeypatch.setattr(upgrade, "migrate_working_database", fail)
    with pytest.raises(StorageError, match="Recovery is required"):
        upgrade.upgrade_database(previous)
    state = json.loads(marker(previous).read_text())
    assert state["state"] == "UPGRADE_IN_PROGRESS"
    assert (previous.backups / (state["backup_id"] + ".zip")).is_file()
    with pytest.raises(ConflictError):
        check_restore_startup(previous.root)
    with pytest.raises(ConflictError):
        upgrade.upgrade_database(previous)


def test_verification_failure_blocks_even_when_database_reached_new_schema(previous, monkeypatch):
    def fail(*_):
        raise ValueError("synthetic integrity check failure")

    monkeypatch.setattr(RestoreValidationService, "verify_materialized", fail)
    with pytest.raises(StorageError, match="Recovery is required"):
        upgrade.upgrade_database(previous)
    assert upgrade._schema(previous) == "0011"
    assert marker(previous).exists()
    with pytest.raises(ConflictError):
        upgrade.upgrade_database(previous)


def test_newer_schema_refuses_to_start(previous):
    with closing(sqlite3.connect(previous.database)) as db, db:
        db.execute("UPDATE alembic_version SET version_num='9999'")
    with pytest.raises(ConflictError, match="downgrade"):
        upgrade.upgrade_database(previous)
    assert not marker(previous).exists()
    assert not list(previous.backups.glob("backup-*.zip"))


def test_fresh_database_does_not_require_backup(tmp_path):
    paths = ensure_app_paths(tmp_path / "isolated")
    upgrade.upgrade_database(paths)
    assert upgrade._schema(paths) == "0011"
    assert not marker(paths).exists()
    assert not list(paths.backups.glob("backup-*.zip"))
