"""Filesystem mechanics for a controlled, recoverable (not atomic) restore."""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from zipfile import ZipFile

from app.application.backup import _safe_artifact_path, _sha256
from app.infrastructure.backup_archive import copy_and_hash, inspect_entries, require, safe_name

WORK_NAME = re.compile(r"restore-[a-z0-9_]{8,}")
SAFETY_MARGIN = 256 * 1024**2


def check_layout(paths):
    root = paths.root.resolve()
    devices = set()
    for name in ("data", "artifacts", "backups", "temp", "runtime"):
        path = getattr(paths, name)
        require(not path.is_symlink() and path.resolve() == root / name, "UNSUPPORTED_LAYOUT")
        devices.add(path.stat().st_dev)
    require(
        len(devices) == 1 and paths.database.is_file() and not paths.database.is_symlink(),
        "UNSUPPORTED_LAYOUT",
    )


def current_size(paths) -> int:
    return sum(
        p.stat().st_size
        for root in (paths.data, paths.artifacts)
        for p in root.rglob("*")
        if p.is_file()
    )


def disk_gate(paths, target_size: int, package_size: int, *, critical=False):
    source_size = current_size(paths)
    # Store emergency packages plus their transient working copy; renames allocate no copy.
    required = (2 if critical else 4) * source_size
    if not critical:
        required += target_size + package_size
    required += SAFETY_MARGIN + required // 20
    require(shutil.disk_usage(paths.root).free >= required, "INSUFFICIENT_DISK_SPACE")
    return required


def new_working(paths) -> Path:
    work = Path(tempfile.mkdtemp(prefix="restore-", dir=paths.temp))
    try:
        (work / "data").mkdir()
        (work / "artifacts").mkdir()
        (work / "rollback").mkdir()
    except Exception:
        cleanup_working(paths, work)
        raise
    return work


def cleanup_working(paths, work: Path):
    require(
        WORK_NAME.fullmatch(work.name) is not None
        and not work.is_symlink()
        and work.resolve().parent == paths.temp.resolve(),
        "UNSAFE_WORKING_AREA",
    )
    if work.exists():
        shutil.rmtree(work)


def freeze_package(source: Path, destination: Path, maximum: int):
    size = 0
    with source.open("rb") as original, destination.open("xb") as output:
        while chunk := original.read(1024 * 1024):
            size += len(chunk)
            require(size <= maximum, "TOTAL_SIZE_LIMIT")
            output.write(chunk)
        output.flush()
        os.fsync(output.fileno())


def materialize(package: Path, work: Path, validator):
    # Source is a private frozen copy already fully validated. Recheck ZIP entry structure.
    with ZipFile(package) as archive:
        entries = inspect_entries(archive, validator.limits)
        manifest = json.loads(archive.read("manifest.json"))
        database = work / "data" / "project-os.sqlite3"
        with database.open("xb") as output:
            size, digest = copy_and_hash(
                archive, entries["database.sqlite3"], validator.limits.entry_size, output
            )
            output.flush()
            os.fsync(output.fileno())
        require(digest == manifest["database_sha256"], "DATABASE_HASH_MISMATCH")
        if "database_size" in manifest:
            require(size == manifest["database_size"], "DATABASE_SIZE_MISMATCH")
        rows = validator._database(database, manifest["schema_version"])
        destinations = set()
        for _, artifact_id, version, filename, storage_path, expected_size, expected_hash in rows:
            key = safe_name(storage_path)
            require(key not in destinations, "CASE_COLLISION")
            destinations.add(key)
            destination = _safe_artifact_path(work / "artifacts", storage_path)
            destination.parent.mkdir(parents=True, exist_ok=True)
            name = f"artifacts/{artifact_id}/{version}/{filename}"
            with destination.open("xb") as output:
                size, digest = copy_and_hash(
                    archive, entries[name], validator.limits.artifact_size, output
                )
                output.flush()
                os.fsync(output.fileno())
            require(size == expected_size, "ARTIFACT_SIZE_MISMATCH")
            require(digest == expected_hash, "ARTIFACT_HASH_MISMATCH")


def rename(source: Path, destination: Path):
    require(not destination.exists(), "SWITCH_DESTINATION_EXISTS")
    source.rename(destination)


def fingerprint(paths) -> dict:
    return {
        (root.name, str(p.relative_to(root))): (p.stat().st_size, _sha256(p))
        for root in (paths.data, paths.artifacts)
        for p in root.rglob("*")
        if p.is_file()
    }
