"""Audit synthetic acceptance recovery points. No production import endpoint."""

import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_STORED, ZipFile

from app.application.restore_validation import BACKUP_ID, RestoreValidationService
from app.infrastructure.restore_gate import STATE_FILE
from app.paths import AppPaths

root = Path(sys.argv[2])
paths = AppPaths(
    root, *(root / name for name in ("data", "artifacts", "backups", "logs", "temp", "runtime"))
)
assert root.name.startswith("ai-project-os-step6-")
validator = RestoreValidationService(paths.temp / "validation")
if sys.argv[1] == "invalid":
    assert BACKUP_ID.fullmatch(sys.argv[3])
    source = paths.backups / (sys.argv[3] + ".zip")
    with ZipFile(source) as archive:
        # Browser fixture is deliberately small; never use this editor on a large package.
        assert sum(info.file_size for info in archive.infolist()) <= 16 * 1024**2
        assert all(info.file_size <= 1024**2 for info in archive.infolist())
        contents = {info.filename: archive.read(info) for info in archive.infolist()}
    manifest = json.loads(contents["manifest.json"])
    backup_id = manifest["backup_id"][:-12] + uuid4().hex[:12]
    manifest.update(backup_id=backup_id, database_sha256="0" * 64)
    contents["manifest.json"] = json.dumps(manifest).encode()
    with ZipFile(
        paths.backups / (backup_id + ".zip"), "w", compression=ZIP_STORED, allowZip64=True
    ) as archive:
        for name, data in contents.items():
            archive.writestr(name, data)
    result = {"backup_id": backup_id}
else:
    packages = sorted((paths.backups / "emergency").glob("*.zip"))
    items = []
    for package in packages:
        validated = validator.validate(package)
        with tempfile.TemporaryDirectory(dir=paths.temp) as temporary:
            database = Path(temporary) / "snapshot.sqlite3"
            with (
                ZipFile(package) as archive,
                archive.open("database.sqlite3") as source,
                database.open("wb") as target,
            ):
                while chunk := source.read(1024**2):
                    target.write(chunk)
            with closing(sqlite3.connect(database)) as connection:
                title = connection.execute(
                    "SELECT title FROM tasks WHERE id=?", (sys.argv[3],)
                ).fetchone()[0]
        items.append({"status": validated.status, "task_title": title})
    # restore-review is a reusable, empty validation parent, not a retained Working Area.
    working = [p for p in paths.temp.glob("restore-*") if p.name != "restore-review"]
    review = paths.temp / "restore-review"
    result = {
        "emergencies": items,
        "working_clean": not working,
        "review_copy_clean": not review.exists() or not list(review.iterdir()),
        "marker_cleared": not (paths.runtime / STATE_FILE).exists(),
    }
print(json.dumps(result))
