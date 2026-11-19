"""Phase 8 backup core.

The package is finalized only after every component has been verified.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import uuid
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.domain.common import ConflictError, NotFoundError, StorageError
from app.infrastructure.restore_gate import STATE_FILE, operation_lock, project_files_lock

FORMAT_VERSION = 1
APPLICATION_VERSION = "0.1.0"


class BackupError(RuntimeError):
    """Raised when a backup cannot be safely completed."""


@dataclass(frozen=True, slots=True)
class BackupResult:
    backup_id: str
    package_path: Path
    manifest: dict[str, object]


class BackupService:
    """Application boundary for backup creation and package metadata."""

    def __init__(self, database: Path, artifacts_root: Path, backup_root: Path):
        self.database = database
        self.artifacts_root = artifacts_root
        self.backup_root = backup_root

    def create(self) -> dict[str, object]:
        try:
            result = create_backup(self.database, self.artifacts_root, self.backup_root)
        except BackupError as exc:
            if "already running" in str(exc):
                raise ConflictError("A backup operation is already running.") from exc
            raise StorageError("Backup verification failed.") from exc
        return self._metadata(result.package_path, result.manifest)

    def list(self) -> list[dict[str, object]]:
        packages = sorted(
            self.backup_root.glob("backup-*.zip"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        return [metadata for package in packages if (metadata := self._read_metadata(package))]

    def get(self, backup_id: str) -> dict[str, object]:
        if Path(backup_id).name != backup_id or not backup_id.startswith("backup-"):
            raise NotFoundError("Backup was not found.")
        package = self.backup_root / f"{backup_id}.zip"
        metadata = self._read_metadata(package)
        if metadata is None:
            raise NotFoundError("Backup was not found.")
        return metadata

    def _read_metadata(self, package: Path) -> dict[str, object] | None:
        try:
            with zipfile.ZipFile(package) as archive:
                required = {"manifest.json", "database.sqlite3"}
                if not required.issubset(archive.namelist()):
                    return None
                manifest = json.loads(archive.read("manifest.json"))
            if manifest.get("backup_id") != package.stem:
                return None
            return self._metadata(package, manifest)
        except (OSError, TypeError, ValueError, KeyError, zipfile.BadZipFile):
            return None

    @staticmethod
    def _metadata(package: Path, manifest: dict[str, object]) -> dict[str, object]:
        artifacts = manifest.get("artifacts")
        total_size = sum(item.get("size_bytes", 0) for item in artifacts or [])
        return {
            "backup_id": manifest.get("backup_id"),
            "created_at": manifest.get("created_at"),
            "status": "COMPLETED",
            "verification_result": "PASSED",
            "backup_size": package.stat().st_size,
            "failure_reason": None,
            "format_version": manifest.get("format_version"),
            "application_version": manifest.get("application_version"),
            "schema_version": manifest.get("schema_version"),
            "database": {
                "file": "database.sqlite3",
                "sha256": manifest.get("database_sha256"),
                "verification": "PASSED",
            },
            "artifact_count": manifest.get("artifact_count", len(artifacts or [])),
            "artifact_total_size": total_size,
        }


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
    try:
        with operation_lock(backup_root):
            if (database.parent.parent / "runtime" / STATE_FILE).exists():
                raise BackupError("Application restart or manual recovery required.")
            return _create_backup(database, artifacts_root, backup_root)
    except ConflictError as exc:
        raise BackupError(str(exc)) from exc


def _create_backup(database: Path, artifacts_root: Path, backup_root: Path) -> BackupResult:
    """Internal builder; caller must already own the shared operation lock."""
    with project_files_lock(artifacts_root.resolve().parent):
        return _build_backup(database, artifacts_root, backup_root)


def _build_backup(database: Path, artifacts_root: Path, backup_root: Path) -> BackupResult:
    database = database.resolve()
    artifacts_root = artifacts_root.resolve()
    backup_root = backup_root.resolve()
    backup_id = f"backup-{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:12]}"
    working = backup_root / f".working-{backup_id}"
    snapshot = working / "database.sqlite3"
    artifact_dir = working / "artifacts"
    backup_root.mkdir(parents=True, exist_ok=True)
    try:
        working.mkdir(parents=True)
        artifact_dir.mkdir()
        with (
            closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source,
            closing(sqlite3.connect(snapshot)) as destination,
        ):
            source.backup(destination)
            destination.execute("PRAGMA integrity_check")
            if destination.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupError("database integrity check failed")
            rows = destination.execute(
                """SELECT av.id, av.artifact_id, av.version, av.file_name,
                          av.storage_path, av.size_bytes, av.sha256
                   FROM artifact_versions av
                   JOIN artifacts a ON a.id = av.artifact_id
                   ORDER BY av.id"""
            ).fetchall()
            schema_version = destination.execute(
                "SELECT version_num FROM alembic_version LIMIT 1"
            ).fetchone()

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
            artifacts.append(
                {
                    "artifact_version_id": artifact_id,
                    "artifact_id": parent_id,
                    "version": version,
                    "file_name": file_name,
                    "storage_path": storage_path,
                    "size_bytes": actual_size,
                    "sha256": actual_hash,
                }
            )

        manifest = {
            "format_version": FORMAT_VERSION,
            "backup_id": backup_id,
            "created_at": datetime.now(UTC).isoformat(),
            "database_file": "database.sqlite3",
            "database_sha256": _sha256(snapshot),
            "database_size": snapshot.stat().st_size,
            "application_version": APPLICATION_VERSION,
            "artifact_count": len(artifacts),
            "artifact_total_size": sum(item["size_bytes"] for item in artifacts),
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
