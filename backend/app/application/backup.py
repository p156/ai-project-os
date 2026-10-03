"""Phase 8 backup core.

The package is finalized only after every component has been verified.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import uuid
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

FORMAT_VERSION = 1


class BackupError(RuntimeError):
    """Raised when a backup cannot be safely completed."""


@dataclass(frozen=True, slots=True)
class BackupResult:
    backup_id: str
    package_path: Path
    manifest: dict[str, object]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_artifact_path(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    if candidate != root.resolve() and root.resolve() not in candidate.parents:
        raise BackupError(f"artifact path is outside storage root: {relative}")
    return candidate


def create_backup(database: Path, artifacts_root: Path, backup_root: Path) -> BackupResult:
    """Create a verified ZIP64/Store package from a consistent DB snapshot."""
    database = database.resolve()
    artifacts_root = artifacts_root.resolve()
    backup_root = backup_root.resolve()
    backup_id = f"backup-{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:12]}"
    working = backup_root / f".working-{backup_id}"
    lock_path = backup_root / ".backup.lock"
    snapshot = working / "database.sqlite3"
    artifact_dir = working / "artifacts"
    backup_root.mkdir(parents=True, exist_ok=True)
    try:
        lock_fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise BackupError("another backup operation is already running") from exc
    os.close(lock_fd)
    working.mkdir(parents=True)
    artifact_dir.mkdir()
    try:
        source = sqlite3.connect(database)
        destination = sqlite3.connect(snapshot)
        try:
            source.backup(destination)
            destination.execute("PRAGMA integrity_check")
            if destination.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupError("database integrity check failed")
            rows = destination.execute(
                """SELECT av.id, av.artifact_id, av.version, av.file_name,
                          av.storage_path, av.size_bytes, av.sha256
                   FROM artifact_versions av
                   JOIN artifacts a ON a.id = av.artifact_id
                   WHERE av.version = a.current_version
                   ORDER BY av.id"""
            ).fetchall()
            schema_version = destination.execute(
                "SELECT version_num FROM alembic_version LIMIT 1"
            ).fetchone()
        finally:
            destination.close()
            source.close()

        artifacts: list[dict[str, object]] = []
        for artifact_id, parent_id, version, file_name, storage_path, size, expected_hash in rows:
            original = _safe_artifact_path(artifacts_root, storage_path)
            if not original.is_file():
                raise BackupError(f"artifact file does not exist: {storage_path}")
            actual_size = original.stat().st_size
            actual_hash = _sha256(original)
            if actual_size != size or actual_hash != expected_hash:
                raise BackupError(f"artifact verification failed: {storage_path}")
            relative = Path("artifacts") / str(parent_id) / str(version) / Path(file_name).name
            target = working / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, target)
            if target.stat().st_size != actual_size or _sha256(target) != actual_hash:
                raise BackupError(f"artifact copy verification failed: {storage_path}")
            artifacts.append({
                "artifact_version_id": artifact_id,
                "artifact_id": parent_id,
                "version": version,
                "file_name": file_name,
                "storage_path": storage_path,
                "size_bytes": actual_size,
                "sha256": actual_hash,
            })

        manifest = {
            "format_version": FORMAT_VERSION,
            "backup_id": backup_id,
            "created_at": datetime.now(UTC).isoformat(),
            "database_file": "database.sqlite3",
            "database_sha256": _sha256(snapshot),
            "artifact_count": len(artifacts),
            "artifacts": artifacts,
            "schema_version": schema_version[0] if schema_version else None,
            "recovery": {"compressed": False, "restore_supported": False},
        }
        (working / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        package = backup_root / f"{backup_id}.zip"
        with zipfile.ZipFile(
            package, "w", compression=zipfile.ZIP_STORED, allowZip64=True
        ) as archive:
            for path in sorted(working.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(working).as_posix())
        with zipfile.ZipFile(package) as archive:
            names = set(archive.namelist())
            if "manifest.json" not in names or "database.sqlite3" not in names:
                raise BackupError("final package is incomplete")
            json.loads(archive.read("manifest.json"))
        return BackupResult(backup_id, package, manifest)
    except Exception:
        package = backup_root / f"{backup_id}.zip"
        if package.exists():
            package.unlink()
        raise
    finally:
        shutil.rmtree(working, ignore_errors=True)
        lock_path.unlink(missing_ok=True)
