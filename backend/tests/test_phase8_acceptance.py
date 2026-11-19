from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from queue import Queue
from threading import Thread
from zipfile import ZipFile

import pytest
from alembic.script import ScriptDirectory
from test_restore_core import restore_case as restore_case
from test_restore_core import rows
from test_restore_validation import recovery as recovery

from app.application.backup import create_backup
from app.application.restore import RestoreService
from app.infrastructure.backup_archive import ValidationLimits
from app.infrastructure.migrations import migrate_working_database, migration_config
from app.infrastructure.restore_gate import STATE_FILE
from app.paths import ensure_app_paths


def test_restore_into_separate_fresh_empty_environment(restore_case, tmp_path):
    source, package, expected, _ = restore_case
    target = ensure_app_paths(tmp_path / "empty-target")
    migrate_working_database(target.database)
    with closing(sqlite3.connect(target.database)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "0011"
    result = RestoreService(target).restore(package)
    assert result.status == "COMPLETED" and result.restart_required
    assert rows(target.database) == expected
    assert sorted(p.read_bytes() for p in target.artifacts.rglob("hello.txt")) == [
        b"hello 1",
        b"hello 2",
    ]
    assert source.database != target.database
    revisions = ScriptDirectory.from_config(migration_config())
    assert [revision.revision for revision in revisions.walk_revisions()] == [
        "0011",
        "0010",
        "0009",
        "0008",
        "0007",
        "0006",
        "0005",
        "0004",
        "0003",
        "0002",
        "0001",
    ]


def test_backup_excludes_runtime_logs_secrets_and_orphan_files(restore_case, monkeypatch):
    paths, _, _, _ = restore_case
    canary = b"synthetic-runtime-secret-not-owner-data"
    monkeypatch.setenv("AI_PROJECT_OS_TEST_SECRET", canary.decode())
    (paths.runtime / "session-test").write_bytes(canary)
    (paths.logs / "secret-test.log").write_bytes(canary)
    (paths.artifacts / "orphan-test.bin").write_bytes(canary)
    backup = create_backup(paths.database, paths.artifacts, paths.backups)
    with ZipFile(backup.package_path) as archive:
        from app.security.session import SESSION_TOKEN

        assert len(archive.infolist()) == 4
        assert all(
            canary not in archive.read(entry) and SESSION_TOKEN.encode() not in archive.read(entry)
            for entry in archive.infolist()
        )
        assert not any(name.startswith(("runtime/", "logs/")) for name in archive.namelist())


def test_final_resource_limits_match_phase8_contract():
    limits = ValidationLimits()
    assert (
        limits.manifest_size,
        limits.file_count,
        limits.total_size,
        limits.entry_size,
        limits.artifact_size,
        limits.compression_ratio,
        limits.central_directory_size,
        limits.sqlite_seconds,
    ) == (8 * 1024**2, 10_000, 20 * 1024**3, 2 * 1024**3, 250 * 1024**2, 2, 16 * 1024**2, 10)


WORKER = Path(__file__).with_name("phase8_acceptance_worker.py")


def report(name, payload):
    destination = os.environ.get("AI_PROJECT_OS_ACCEPTANCE_REPORT_DIR")
    if destination:
        directory = Path(destination)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / (name + ".json")).write_text(json.dumps(payload, indent=2), encoding="utf-8")


def run(*args):
    completed = subprocess.run(
        [sys.executable, str(WORKER), *map(str, args)], capture_output=True, text=True, timeout=180
    )
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout.splitlines()[-1])


def tree(root):
    from app.application.backup import _sha256

    return {
        str(path.relative_to(root)): (path.stat().st_size, _sha256(path))
        for path in root.rglob("*")
        if path.is_file()
    }


def test_250_mib_streaming_backup_validation_restore(tmp_path):
    try:
        result = run("large", tmp_path)
        assert result["bytes"] == 262_144_000
        assert result["sha256_before"] == result["sha256_after"]
        report("250-mib", result)
    finally:
        target = (tmp_path / "current").resolve()
        assert target.parent == tmp_path.resolve()
        if target.exists():
            shutil.rmtree(target)


@pytest.mark.parametrize("point", range(6))
def test_external_kill_at_controlled_switch_refuses_launcher(restore_case, tmp_path, point):
    paths, package, _, service = restore_case
    child = subprocess.Popen(
        [sys.executable, str(WORKER), "crash", str(paths.root), str(package), str(point)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    ready = Queue()
    Thread(target=lambda: ready.put(child.stdout.readline()), daemon=True).start()
    try:
        assert ready.get(timeout=30).strip() == "CRASH_READY"
        child.kill()  # TerminateProcess / SIGKILL: production cleanup does NOT execute.
        child.communicate(timeout=15)
        assert child.returncode != 0
        marker = json.loads(service.marker.read_text())
        work = paths.temp / marker["working_name"]
        expected = [
            "OLD_DATABASE",
            "OLD_DATABASE",
            "OLD_ARTIFACTS",
            "NEW_DATABASE",
            "NEW_ARTIFACTS",
            "VERIFYING",
        ]
        assert marker["state"] == expected[point]
        assert (paths.data / "project-os.sqlite3").exists() == (point not in (1, 2))
        assert paths.artifacts.exists() == (point not in (2, 3))
        assert (work / "rollback/data/project-os.sqlite3").exists() == (point >= 1)
        assert (work / "rollback/artifacts").exists() == (point >= 2)
        assert (work / "data/project-os.sqlite3").exists() == (point < 3)
        assert (work / "artifacts").exists() == (point < 4)
        assert len(marker["emergency_backup_ids"]) == 2
        for backup_id in marker["emergency_backup_ids"]:
            emergency = paths.backups / "emergency" / (backup_id + ".zip")
            assert service.validator.validate(emergency).status == "VALID"
        before = tree(paths.root)
        startup = run("startup", paths.root)
        assert startup["startup_refused"]
        assert tree(paths.root) == before  # Startup must not overwrite/cleanup recovery data.
        payload = {
            "point": point,
            "marker": marker["state"],
            "process_terminated_without_cleanup": True,
            "current_database": (paths.data / "project-os.sqlite3").exists(),
            "current_artifacts": paths.artifacts.exists(),
            "rollback_database": (work / "rollback/data/project-os.sqlite3").exists(),
            "rollback_artifacts": (work / "rollback/artifacts").exists(),
            "working_database": (work / "data/project-os.sqlite3").exists(),
            "working_artifacts": (work / "artifacts").exists(),
            "emergency_count": 2,
            "emergencies_valid": True,
            "startup_unchanged": True,
            "marker_present": (paths.runtime / STATE_FILE).exists(),
            **startup,
        }
        report(f"crash-{point}", payload)
    finally:
        if child.poll() is None:
            child.kill()
        child.communicate(timeout=15)
        for stream in (child.stdin, child.stdout, child.stderr):
            stream.close()
        target = paths.root.resolve()
        assert target.parent == tmp_path.resolve()
        shutil.rmtree(target)
