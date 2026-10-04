"""Validate an untrusted recovery point without accepting current data paths."""

from __future__ import annotations

import json
import re
import sqlite3
import struct
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from alembic.config import Config
from alembic.script import ScriptDirectory

from app.application.backup import APPLICATION_VERSION, FORMAT_VERSION, _safe_artifact_path, _sha256
from app.infrastructure.backup_archive import (
    InvalidBackup,
    ValidationLimits,
    copy_and_hash,
    inspect_entries,
    preflight,
    require,
    safe_name,
)

HASH = re.compile(r"[0-9a-f]{64}")
BACKUP_ID = re.compile(r"backup-\d{8}T\d{6}-[0-9a-f]{12}")
REQUIRED = {
    "format_version",
    "backup_id",
    "created_at",
    "database_file",
    "database_sha256",
    "artifact_count",
    "artifacts",
    "schema_version",
    "recovery",
}
OPTIONAL = {"application_version", "database_size", "artifact_total_size"}
ARTIFACT_FIELDS = {
    "artifact_version_id",
    "artifact_id",
    "version",
    "file_name",
    "storage_path",
    "size_bytes",
    "sha256",
}


@dataclass(frozen=True)
class ValidationResult:
    status: str = "INVALID"
    backup_id: str | None = None
    format_version: int | None = None
    schema_version: str | None = None
    requires_migration: bool = False
    database_valid: bool = False
    artifacts_valid: bool = False
    artifact_count: int = 0
    artifact_total_size: int = 0
    total_size: int = 0
    validation_space_required: int = 0
    restore_space_required: int = 0
    errors: tuple[str, ...] = ()


def _integer(value, code: str) -> int:
    require(type(value) is int and value >= 0, code)
    return value


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "INVALID_MANIFEST")
        result[key] = value
    return result


def _manifest(raw: bytes) -> dict:
    manifest = json.loads(raw, object_pairs_hook=_unique_object)
    require(type(manifest) is dict, "INVALID_MANIFEST")
    require(REQUIRED <= manifest.keys() <= REQUIRED | OPTIONAL, "INVALID_MANIFEST")
    require(type(manifest["format_version"]) is int, "INVALID_MANIFEST")
    require(manifest["format_version"] == FORMAT_VERSION, "UNSUPPORTED_FORMAT")
    require(
        isinstance(manifest["backup_id"], str)
        and BACKUP_ID.fullmatch(manifest["backup_id"]) is not None,
        "INVALID_MANIFEST",
    )
    require(isinstance(manifest["created_at"], str), "INVALID_MANIFEST")
    require(datetime.fromisoformat(manifest["created_at"]).tzinfo is not None, "INVALID_MANIFEST")
    require(manifest["database_file"] == "database.sqlite3", "INVALID_MANIFEST")
    require(
        isinstance(manifest["database_sha256"], str)
        and HASH.fullmatch(manifest["database_sha256"]) is not None,
        "INVALID_MANIFEST",
    )
    require(isinstance(manifest["schema_version"], str), "INVALID_MANIFEST")
    require(
        manifest["recovery"] == {"compressed": False, "restore_supported": False},
        "INVALID_MANIFEST",
    )
    require(
        type(manifest["recovery"]["compressed"]) is bool
        and type(manifest["recovery"]["restore_supported"]) is bool,
        "INVALID_MANIFEST",
    )
    if "application_version" in manifest:
        value = manifest["application_version"]
        require(
            isinstance(value, str) and re.fullmatch(r"\d+\.\d+\.\d+", value) is not None,
            "INVALID_MANIFEST",
        )
        require(
            tuple(map(int, value.split("."))) <= tuple(map(int, APPLICATION_VERSION.split("."))),
            "UNSUPPORTED_APPLICATION",
        )
    for field in ("database_size", "artifact_total_size"):
        if field in manifest:
            _integer(manifest[field], "INVALID_MANIFEST")
    _integer(manifest["artifact_count"], "INVALID_MANIFEST")
    require(type(manifest["artifacts"]) is list, "INVALID_MANIFEST")
    require(len(manifest["artifacts"]) == manifest["artifact_count"], "ARTIFACT_COUNT_MISMATCH")
    seen = set()
    for item in manifest["artifacts"]:
        require(type(item) is dict and item.keys() == ARTIFACT_FIELDS, "INVALID_MANIFEST")
        for field in ("artifact_version_id", "artifact_id", "file_name", "storage_path"):
            require(isinstance(item[field], str), "INVALID_MANIFEST")
            safe_name(item[field])
        for field in ("artifact_version_id", "artifact_id", "file_name"):
            require("/" not in item[field], "UNSAFE_PATH")
        require(item["artifact_version_id"] not in seen, "INVALID_MANIFEST")
        seen.add(item["artifact_version_id"])
        require(_integer(item["version"], "INVALID_MANIFEST") > 0, "INVALID_MANIFEST")
        _integer(item["size_bytes"], "INVALID_MANIFEST")
        require(
            isinstance(item["sha256"], str) and HASH.fullmatch(item["sha256"]) is not None,
            "INVALID_MANIFEST",
        )
    return manifest


class RestoreValidationService:
    def __init__(
        self,
        validation_root: Path,
        limits: ValidationLimits | None = None,
        scripts: ScriptDirectory | None = None,
    ):
        self.validation_root = validation_root
        self.limits = limits or ValidationLimits()
        if scripts is None:
            backend = Path(__file__).resolve().parents[2]
            config = Config(str(backend / "alembic.ini"))
            config.set_main_option("script_location", str(backend / "migrations"))
            scripts = ScriptDirectory.from_config(config)
        self.scripts = scripts

    def _compatibility(self, revision: str) -> bool:
        head = self.scripts.get_current_head()
        ancestors = {r.revision for r in self.scripts.iterate_revisions(head, "base")}
        # 0005 is the earliest schema with the canonical relative Artifact metadata.
        supported = {
            r.revision for r in self.scripts.iterate_revisions(head, "0005", inclusive=True)
        }
        known = {r.revision for r in self.scripts.walk_revisions()}
        require(revision in known, "UNKNOWN_SCHEMA")
        require(revision in ancestors, "NEWER_OR_DIVERGENT_SCHEMA")
        require(revision in supported, "UNSUPPORTED_OLDER_SCHEMA")
        return revision != head

    def validate(self, package: Path) -> ValidationResult:
        try:
            return self._validate(package)
        except InvalidBackup as exc:
            return ValidationResult(errors=(str(exc),))
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            BadZipFile,
            sqlite3.Error,
            RuntimeError,
            EOFError,
            OverflowError,
            RecursionError,
            struct.error,
        ):
            return ValidationResult(errors=("INVALID_PACKAGE",))

    def verify_materialized(self, database: Path, artifacts: Path, *, allow_orphans=False) -> None:
        """Full verification reused before and after Controlled Switch; raises fixed codes."""
        require(database.is_file() and not database.is_symlink(), "MISSING_ENTRY")
        require(artifacts.is_dir() and not artifacts.is_symlink(), "SPECIAL_ENTRY")
        revision = self.scripts.get_current_head()
        rows = self._database(database, revision)
        expected, folded = set(), set()
        for _, _, _, _, storage_path, size, digest in rows:
            key = safe_name(storage_path)
            require(key not in folded, "CASE_COLLISION")
            folded.add(key)
            file = _safe_artifact_path(artifacts, storage_path)
            require(file.is_file() and not file.is_symlink(), "MISSING_ENTRY")
            require(file.stat().st_size == size, "ARTIFACT_SIZE_MISMATCH")
            require(_sha256(file) == digest, "ARTIFACT_HASH_MISMATCH")
            expected.add(file)
        actual = {p.resolve() for p in artifacts.rglob("*") if p.is_file()}
        require(expected <= actual if allow_orphans else actual == expected, "UNEXPECTED_ENTRY")
        require(not any(p.is_symlink() for p in artifacts.rglob("*")), "SPECIAL_ENTRY")

    def _validate(self, package: Path) -> ValidationResult:
        with package.open("rb") as stream:
            preflight(stream, self.limits)
            with ZipFile(stream) as archive:
                entries = inspect_entries(archive, self.limits)
                require({"manifest.json", "database.sqlite3"} <= entries.keys(), "MISSING_ENTRY")
                info = entries["manifest.json"]
                require(info.file_size <= self.limits.manifest_size, "MANIFEST_SIZE_LIMIT")
                manifest = _manifest(archive.read(info))
                migration = self._compatibility(manifest["schema_version"])
                expected = {"manifest.json", "database.sqlite3"}
                for item in manifest["artifacts"]:
                    name = f"artifacts/{item['artifact_id']}/{item['version']}/{item['file_name']}"
                    require(name not in expected, "DUPLICATE_ARTIFACT")
                    require(item["size_bytes"] <= self.limits.artifact_size, "ENTRY_SIZE_LIMIT")
                    expected.add(name)
                require(expected <= entries.keys(), "MISSING_ENTRY")
                require(entries.keys() == expected, "UNEXPECTED_ENTRY")
                db_info = entries["database.sqlite3"]
                if "database_size" in manifest:
                    require(
                        db_info.file_size == manifest["database_size"], "DATABASE_SIZE_MISMATCH"
                    )
                self.validation_root.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(
                    prefix="validate-", dir=self.validation_root
                ) as temp:
                    database = Path(temp) / "snapshot.sqlite3"
                    with database.open("xb") as target:
                        _, digest = copy_and_hash(archive, db_info, self.limits.entry_size, target)
                    require(digest == manifest["database_sha256"], "DATABASE_HASH_MISMATCH")
                    rows = self._database(database, manifest["schema_version"])
                fields = (
                    "id",
                    "artifact_id",
                    "version",
                    "file_name",
                    "storage_path",
                    "size_bytes",
                    "sha256",
                )
                db_items = {row[0]: dict(zip(fields, row, strict=True)) for row in rows}
                require(
                    len(db_items) == len(rows) == manifest["artifact_count"],
                    "DATABASE_ARTIFACT_MISMATCH",
                )
                total = 0
                for item in manifest["artifacts"]:
                    row = db_items.get(item["artifact_version_id"])
                    require(
                        row is not None and all(row[f] == item[f] for f in fields[1:]),
                        "DATABASE_ARTIFACT_MISMATCH",
                    )
                    name = f"artifacts/{item['artifact_id']}/{item['version']}/{item['file_name']}"
                    require(
                        entries[name].file_size <= self.limits.artifact_size, "ENTRY_SIZE_LIMIT"
                    )
                    size, digest = copy_and_hash(archive, entries[name], self.limits.artifact_size)
                    require(size == item["size_bytes"], "ARTIFACT_SIZE_MISMATCH")
                    require(digest == item["sha256"], "ARTIFACT_HASH_MISMATCH")
                    total += size
                if "artifact_total_size" in manifest:
                    require(total == manifest["artifact_total_size"], "ARTIFACT_TOTAL_MISMATCH")
                return ValidationResult(
                    status="VALID_REQUIRES_MIGRATION" if migration else "VALID",
                    backup_id=manifest["backup_id"],
                    format_version=manifest["format_version"],
                    schema_version=manifest["schema_version"],
                    requires_migration=migration,
                    database_valid=True,
                    artifacts_valid=True,
                    artifact_count=len(rows),
                    artifact_total_size=total,
                    total_size=db_info.file_size + total,
                    validation_space_required=db_info.file_size,
                    restore_space_required=db_info.file_size + total,
                )

    def _database(self, database: Path, revision: str) -> list:
        connection = sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True)
        deadline = time.monotonic() + self.limits.sqlite_seconds
        try:
            connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, self.limits.manifest_size)
            connection.execute("PRAGMA trusted_schema=OFF")
            connection.execute("PRAGMA query_only=ON")
            connection.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
            if revision == self.scripts.get_current_head():
                from app.infrastructure.models import Base

                for table in Base.metadata.sorted_tables:
                    columns = {
                        r[1] for r in connection.execute(f'PRAGMA table_info("{table.name}")')
                    }
                    require(columns == set(table.columns.keys()), "DATABASE_SCHEMA")
            require(
                connection.execute("PRAGMA integrity_check").fetchmany(2) == [("ok",)],
                "DATABASE_INTEGRITY",
            )
            require(
                connection.execute("PRAGMA foreign_key_check").fetchone() is None,
                "DATABASE_INTEGRITY",
            )
            require(
                connection.execute("SELECT version_num FROM alembic_version").fetchmany(2)
                == [(revision,)],
                "SCHEMA_MISMATCH",
            )
            for table in ("artifact_versions", "artifacts", "alembic_version"):
                require(
                    connection.execute(
                        "SELECT type FROM sqlite_master WHERE name=?", (table,)
                    ).fetchall()
                    == [("table",)],
                    "DATABASE_SCHEMA",
                )
            rows = connection.execute(
                "SELECT id, artifact_id, version, file_name, storage_path, size_bytes, sha256 "
                "FROM artifact_versions"
            ).fetchmany(self.limits.file_count + 1)
            require(len(rows) <= self.limits.file_count, "FILE_COUNT_LIMIT")
            require(
                connection.execute(
                    "SELECT 1 FROM artifacts a WHERE NOT EXISTS (SELECT 1 FROM artifact_versions v "
                    "WHERE v.artifact_id=a.id AND v.version=a.current_version) LIMIT 1"
                ).fetchone()
                is None,
                "DATABASE_ARTIFACT_MISMATCH",
            )
            require(
                connection.execute(
                    "SELECT 1 FROM artifact_versions v LEFT JOIN artifacts a ON a.id=v.artifact_id "
                    "WHERE a.id IS NULL LIMIT 1"
                ).fetchone()
                is None,
                "DATABASE_ARTIFACT_MISMATCH",
            )
            require(time.monotonic() <= deadline, "DATABASE_VALIDATION_TIMEOUT")
            return rows
        finally:
            connection.close()
