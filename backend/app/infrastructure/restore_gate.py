"""Cross-process admission and crash markers for the local restore boundary."""

from __future__ import annotations

import json
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from uuid import uuid4

from app.domain.common import ConflictError

_generations: dict[Path, str] = {}
_generation_lock = Lock()
STATE_FILE = "restore-state.json"


class FileLock:
    """An OS lock; a crashed process releases it automatically."""

    def __init__(self, path: Path):
        self.path = path
        self.stream = None

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        stream = self.path.open("a+b")
        try:
            if stream.seek(0, 2) == 0:
                stream.write(b"\0")
                stream.flush()
            stream.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.stream = stream
        except BaseException:
            stream.close()
            raise
        return self

    def close(self):
        if self.stream is not None:
            # Closing the descriptor also releases the kernel lock.
            self.stream.close()
            self.stream = None


@contextmanager
def admission(root: Path, timeout: float = 5):
    mutex = FileLock(root / "runtime" / "restore-admission.lock")
    deadline = time.monotonic() + timeout
    while True:
        try:
            mutex.acquire()
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise ConflictError("Restore admission is busy.") from None
            time.sleep(0.01)
    try:
        yield
    finally:
        mutex.close()


def generation(root: Path) -> str:
    path = root / "runtime" / "data-generation"
    return path.read_text(encoding="ascii") if path.exists() else "initial"


def process_generation(root: Path) -> str:
    root = root.resolve()
    with _generation_lock:
        return _generations.setdefault(root, generation(root))


def refresh_process_generation(root: Path) -> None:
    """Adopt the new generation in the Launcher after its verified startup upgrade."""
    root = root.resolve()
    with _generation_lock:
        _generations[root] = generation(root)


class DataLease:
    def __init__(self, lock: FileLock):
        self.lock = lock

    def close(self):
        self.lock.close()
        try:
            self.lock.path.unlink(missing_ok=True)
        except PermissionError:
            # The drainer may briefly have opened this now-unlocked file on Windows.
            # It removes stale leases after its probe closes; the database handle is gone.
            pass


def acquire_data_lease(root: Path) -> DataLease:
    root = root.resolve()
    expected = process_generation(root)
    with admission(root):
        if (root / "runtime" / STATE_FILE).exists() or generation(root) != expected:
            raise ConflictError("Restore maintenance or application restart required.")
        lock = FileLock(root / "runtime" / "data-leases" / uuid4().hex).acquire()
    return DataLease(lock)


def drain(root: Path, timeout: float = 10):
    deadline = time.monotonic() + timeout
    while True:
        active = False
        for path in (root / "runtime" / "data-leases").glob("*"):
            probe = FileLock(path)
            try:
                probe.acquire()
            except OSError:
                active = True
            else:
                probe.close()
                path.unlink(missing_ok=True)
        if not active:
            return
        if time.monotonic() >= deadline:
            raise ConflictError("Active data requests did not finish in time.")
        time.sleep(0.02)


def durable_json(path: Path, value: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(value, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def project_files_lock(root: Path):
    """Prevent a backup snapshot from racing removal of its managed files."""
    lock = FileLock(root / "runtime" / "project-files.lock")
    try:
        lock.acquire()
    except OSError:
        raise ConflictError("Project files are being backed up or deleted.") from None
    try:
        yield
    finally:
        lock.close()


@contextmanager
def operation_lock(backup_root: Path):
    """Keep Step 1's lock location for both Backup and Restore."""
    backup_root.mkdir(parents=True, exist_ok=True)
    path = backup_root / ".backup.lock"
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise ConflictError("Another backup or restore operation is already running.") from None
    try:
        try:
            os.write(descriptor, b"backup-or-restore\n")
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        yield
    finally:
        path.unlink(missing_ok=True)
