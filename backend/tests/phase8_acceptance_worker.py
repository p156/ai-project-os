"""Subprocess-only harness. No production hooks or endpoints."""

from __future__ import annotations

import ctypes
import json
import os
import sqlite3
import sys
import time
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

from pytest import MonkeyPatch
from test_restore_core import current_data, rows
from test_restore_validation import recovery

from app.application.backup import _sha256, create_backup
from app.application.restore import RestoreService
from app.infrastructure import restore_files


def peak_memory():
    if sys.platform != "win32":
        import resource

        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (name, ctypes.c_size_t)
            for name in (
                "PeakWorkingSetSize",
                "WorkingSetSize",
                "QuotaPeakPagedPoolUsage",
                "QuotaPagedPoolUsage",
                "QuotaPeakNonPagedPoolUsage",
                "QuotaNonPagedPoolUsage",
                "PagefileUsage",
                "PeakPagefileUsage",
            )
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD)
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    if not psapi.GetProcessMemoryInfo(
        kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters.PeakWorkingSetSize


def large(directory):
    patch = MonkeyPatch()
    fixture = recovery.__wrapped__(directory, patch)
    from app.paths import ensure_app_paths

    paths = ensure_app_paths(fixture[0])
    baseline = peak_memory()
    binary = paths.artifacts / "a1/2/hello.txt"
    block = bytes(range(256)) * 4096  # exactly 1 MiB, repeated 250 times
    with binary.open("wb") as stream:
        for _ in range(250):
            stream.write(block)
    size = 250 * 1024**2
    assert binary.stat().st_size == size
    digest = _sha256(binary)
    with closing(sqlite3.connect(paths.database)) as connection:
        connection.execute(
            "UPDATE artifact_versions SET size_bytes=?, sha256=? WHERE id='av2'", (size, digest)
        )
        connection.commit()
    before = current_data(paths)
    before_rows = rows(paths.database)
    started = time.perf_counter()
    backup = create_backup(paths.database, paths.artifacts, paths.backups)
    backup_seconds = time.perf_counter() - started
    assert current_data(paths) == before and rows(paths.database) == before_rows
    with ZipFile(backup.package_path) as archive:
        assert all(info.compress_type == ZIP_STORED for info in archive.infolist())
        entry = archive.getinfo("artifacts/a1/2/hello.txt")
        assert entry.file_size == entry.compress_size == size
        import hashlib

        archived = hashlib.sha256()
        with archive.open(entry) as stream:
            while chunk := stream.read(1024**2):
                archived.update(chunk)
        assert archived.hexdigest() == digest
        raw_manifest = archive.read("manifest.json")
        manifest = json.loads(raw_manifest)
        assert manifest["format_version"] == 1
        assert manifest["artifacts"][1]["sha256"] == digest
        assert manifest["artifact_count"] == 2
        assert manifest["artifact_total_size"] == size + 7
        manifest_hash = hashlib.sha256(raw_manifest).hexdigest()
    service = RestoreService(paths)
    started = time.perf_counter()
    validated = service.validator.validate(backup.package_path)
    validation_seconds = time.perf_counter() - started
    assert validated.status == "VALID"
    assert validated.artifact_count == 2 and validated.artifact_total_size == size + 7
    assert validated.database_valid and validated.artifacts_valid
    assert current_data(paths) == before and rows(paths.database) == before_rows
    with binary.open("r+b") as stream:
        stream.write(b"changed-current")
    current_hash = _sha256(binary)
    with closing(sqlite3.connect(paths.database)) as connection:
        connection.execute("UPDATE projects SET name='current-large'")
        connection.execute("UPDATE artifact_versions SET sha256=? WHERE id='av2'", (current_hash,))
        connection.commit()
    started = time.perf_counter()
    result = service.restore(backup.package_path)
    restore_seconds = time.perf_counter() - started
    assert result.status == "COMPLETED", result.code
    assert result.restart_required and len(result.emergency_backup_ids) == 2
    after = _sha256(binary)
    assert binary.stat().st_size == size and after == digest
    for backup_id in result.emergency_backup_ids:
        emergency = paths.backups / "emergency" / (backup_id + ".zip")
        assert service.validator.validate(emergency).status == "VALID"
        with ZipFile(emergency) as archive:
            data = json.loads(archive.read("manifest.json"))
            assert data["artifacts"][1]["sha256"] == current_hash
    peak = peak_memory()
    assert peak - baseline < size // 2, "Peak growth suggests non-streaming artifact buffering"
    return {
        "bytes": size,
        "sha256_before": digest,
        "sha256_after": after,
        "manifest_sha256": manifest_hash,
        "manifest_bytes": len(raw_manifest),
        "package_bytes": backup.package_path.stat().st_size,
        "backup_seconds": backup_seconds,
        "validation_seconds": validation_seconds,
        "restore_seconds": restore_seconds,
        "peak_baseline_bytes": baseline,
        "peak_final_bytes": peak,
        "peak_growth_bytes": peak - baseline,
        "validation": asdict(validated),
        "emergency_count": len(result.emergency_backup_ids),
        "emergencies_valid": True,
        "zip64_enabled": True,
        "zip_method": "STORE",
        "restart_required": result.restart_required,
    }


def crash(root, package, point):
    from app.application import restore as core
    from app.paths import AppPaths

    paths = AppPaths(
        root, *(root / name for name in ("data", "artifacts", "backups", "logs", "temp", "runtime"))
    )
    rename = restore_files.rename
    durable = core.durable_json
    count = 0

    def pause():
        print("CRASH_READY", flush=True)
        sys.stdin.read()  # parent kills externally: no exceptions/finally/rollback
        raise AssertionError("Parent must forcibly terminate this process")

    def injected(source, destination):
        nonlocal count
        if point == 0 and count == 0:
            pause()
        rename(source, destination)
        count += 1
        if point == count:
            pause()

    def injecting_generation(path, payload):
        if point == 5 and path.name == "data-generation":
            pause()
        durable(path, payload)

    restore_files.rename = injected
    core.durable_json = injecting_generation
    RestoreService(paths).restore(package)
    raise AssertionError("Crash hook was not reached")


def startup(root):
    from app import launcher
    from app.domain.common import ConflictError
    from app.single_instance import SingleInstance

    os.environ["AI_PROJECT_OS_DATA_DIR"] = str(root)
    launcher.SingleInstance = lambda: SingleInstance("AIProjectOS-test-" + str(os.getpid()))
    launcher.upgrade_database = lambda: (_ for _ in ()).throw(AssertionError("Unsafe migration"))
    launcher.LocalServer = lambda *args: (_ for _ in ()).throw(AssertionError("Unsafe server"))
    sys.argv = ["launcher", "--no-browser", "--no-tray"]
    try:
        launcher.main()
    except ConflictError:
        return {"startup_refused": True, "migration_not_run": True, "server_not_started": True}
    raise AssertionError("Incomplete restore was not refused")


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "large":
        result = large(Path(sys.argv[2]))
    elif action == "crash":
        crash(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))
    else:
        result = startup(Path(sys.argv[2]))
    print(json.dumps(result), flush=True)
