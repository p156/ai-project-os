"""Protect Launcher schema upgrades with a verified backup and a durable stop marker."""

from __future__ import annotations

import logging
import sqlite3
from contextlib import closing
from uuid import uuid4

from alembic.script import ScriptDirectory

from app.application.backup import _create_backup
from app.application.restore_validation import RestoreValidationService
from app.domain.common import ConflictError, StorageError
from app.infrastructure.migrations import migrate_working_database, migration_config
from app.infrastructure.restore_files import check_layout, disk_gate
from app.infrastructure.restore_gate import (
    STATE_FILE,
    admission,
    drain,
    durable_json,
    operation_lock,
    refresh_process_generation,
)
from app.paths import AppPaths

logger = logging.getLogger(__name__)


def _schema(paths: AppPaths) -> str | None:
    if paths.database.is_symlink():
        raise StorageError("Unsupported database layout. Startup cancelled.")
    if not paths.database.exists():
        return None
    try:
        with closing(sqlite3.connect(paths.database.as_uri() + "?mode=ro", uri=True)) as db:
            revisions = db.execute("SELECT version_num FROM alembic_version").fetchmany(2)
    except sqlite3.Error:
        raise StorageError("Cannot identify database schema. Startup cancelled.") from None
    if len(revisions) != 1 or not isinstance(revisions[0][0], str):
        raise StorageError("Cannot identify database schema. Startup cancelled.")
    return revisions[0][0]


def upgrade_database(paths: AppPaths) -> None:
    scripts = ScriptDirectory.from_config(migration_config())
    target = scripts.get_current_head()
    if target is None:
        raise StorageError("Migration head is missing. Startup cancelled.")
    marker = paths.runtime / STATE_FILE
    if marker.exists():
        raise ConflictError("Data maintenance is incomplete. Startup cancelled.")
    if _schema(paths) == target:
        return

    with operation_lock(paths.backups):
        with admission(paths.root):
            if marker.exists():
                raise ConflictError("Data maintenance is incomplete. Startup cancelled.")
            source = _schema(paths)
            if source == target:
                return
            if source is not None and source not in {
                revision.revision for revision in scripts.walk_revisions()
            }:
                raise ConflictError("Unsupported schema or downgrade. Startup cancelled.")
            state = {
                "state": "UPGRADE_PREPARING",
                "source_schema": source,
                "target_schema": target,
                "backup_id": None,
            }
            durable_json(marker, state)

        migration_started = False
        try:
            drain(paths.root)
            validator = RestoreValidationService(paths.temp / "upgrade-validation")
            if source is not None:
                check_layout(paths)
                disk_gate(paths, 0, 0)
                backup = _create_backup(paths.database, paths.artifacts, paths.backups)
                checked = validator.validate(backup.package_path)
                if checked.status != "VALID_REQUIRES_MIGRATION" or checked.schema_version != source:
                    raise StorageError("Pre-migration backup could not be verified.")
                state["backup_id"] = backup.backup_id

            state["state"] = "UPGRADE_IN_PROGRESS"
            durable_json(marker, state)
            migration_started = True
            migrate_working_database(paths.database)
            validator.verify_materialized(paths.database, paths.artifacts)
            with admission(paths.root):
                durable_json(paths.runtime / "data-generation", {"generation": uuid4().hex})
                refresh_process_generation(paths.root)
                marker.unlink()
        except Exception:
            logger.exception("Schema upgrade stopped (%s to %s).", source, target)
            if not migration_started:
                with admission(paths.root):
                    marker.unlink()
                raise StorageError(
                    "Upgrade preparation failed. No migration was started."
                ) from None
            raise StorageError(
                "Schema upgrade failed. Recovery is required before startup. "
                "See runtime/restore-state.json for the verified backup ID."
            ) from None
