import hashlib
import json
import sqlite3
import zipfile

import pytest

from app.application.backup import BackupError, BackupService, create_backup


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _database(path, storage_path, size, digest):
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL);
        INSERT INTO alembic_version VALUES ('0006');
        CREATE TABLE artifacts (id TEXT PRIMARY KEY, current_version INTEGER NOT NULL);
        CREATE TABLE artifact_versions (
            id TEXT PRIMARY KEY, artifact_id TEXT NOT NULL, version INTEGER NOT NULL,
            file_name TEXT NOT NULL, storage_path TEXT NOT NULL, size_bytes INTEGER NOT NULL,
            sha256 TEXT NOT NULL
        );
        """
    )
    connection.execute("INSERT INTO artifacts VALUES ('a1', 1)")
    connection.execute(
        "INSERT INTO artifact_versions VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("av1", "a1", 1, "hello.txt", storage_path, size, digest),
    )
    connection.commit()
    connection.close()


def test_create_backup_uses_snapshot_and_store_package(tmp_path):
    database = tmp_path / "data" / "project-os.sqlite3"
    database.parent.mkdir()
    artifact = tmp_path / "artifacts" / "a1" / "1" / "hello.txt"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"hello")
    _database(database, "a1/1/hello.txt", artifact.stat().st_size, _sha256(artifact))

    result = create_backup(database, tmp_path / "artifacts", tmp_path / "backups")

    assert result.package_path.exists()
    with zipfile.ZipFile(result.package_path) as archive:
        assert archive.getinfo("database.sqlite3").compress_type == zipfile.ZIP_STORED
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["artifact_count"] == 1
        assert archive.read("artifacts/a1/1/hello.txt") == b"hello"
    assert not list((tmp_path / "backups").glob(".working-*"))
    assert not (tmp_path / "backups" / ".backup.lock").exists()


def test_create_backup_rejects_artifact_hash_mismatch_and_cleans_up(tmp_path):
    database = tmp_path / "db.sqlite3"
    artifact = tmp_path / "artifacts" / "a1" / "1" / "hello.txt"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"hello")
    _database(database, "a1/1/hello.txt", 5, "0" * 64)

    with pytest.raises(BackupError, match="artifact verification failed"):
        create_backup(database, tmp_path / "artifacts", tmp_path / "backups")

    assert not list((tmp_path / "backups").glob(".working-*"))
    assert not (tmp_path / "backups" / ".backup.lock").exists()


def test_create_backup_rejects_concurrent_operation(tmp_path):
    database = tmp_path / "db.sqlite3"
    database.touch()
    backup_root = tmp_path / "backups"
    backup_root.mkdir()
    (backup_root / ".backup.lock").touch()

    with pytest.raises(BackupError, match="already running"):
        create_backup(database, tmp_path / "artifacts", backup_root)


def test_backup_service_ignores_incomplete_package(tmp_path):
    backup_root = tmp_path / "backups"
    backup_root.mkdir()
    with zipfile.ZipFile(backup_root / "backup-incomplete.zip", "w") as archive:
        archive.writestr("manifest.json", "{}")

    service = BackupService(tmp_path / "db.sqlite3", tmp_path / "artifacts", backup_root)

    assert service.list() == []
