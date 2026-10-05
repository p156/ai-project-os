"""Step 4 orchestration. No HTTP/MCP entry point and no automatic restart."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from app.application.backup import _create_backup, _sha256
from app.application.restore_validation import RestoreValidationService
from app.domain.common import ConflictError
from app.infrastructure import restore_files as files
from app.infrastructure.backup_archive import InvalidBackup, require
from app.infrastructure.db import dispose_current_engines
from app.infrastructure.migrations import migrate_working_database
from app.infrastructure.restore_gate import (
    STATE_FILE,
    admission,
    drain,
    durable_json,
    operation_lock,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RestoreResult:
    status: str
    code: str | None = None
    restart_required: bool = False
    manual_recovery_required: bool = False
    emergency_backup_ids: tuple[str, ...] = ()


class RestoreService:
    def __init__(self, paths, validator=None, *, drain_timeout=10):
        self.paths = paths
        self.validator = validator or RestoreValidationService(paths.temp / "validation")
        self.drain_timeout = drain_timeout

    def restore(
        self, package: Path, *, expected_package_sha256: str | None = None
    ) -> RestoreResult:
        try:
            with operation_lock(self.paths.backups):
                require(not self.marker.exists(), "RESTART_OR_MANUAL_RECOVERY_REQUIRED")
                return self._restore(package, expected_package_sha256)
        except ConflictError:
            return RestoreResult("FAILED", "OPERATION_BUSY")
        except InvalidBackup as exc:
            return RestoreResult("FAILED", str(exc))
        except Exception:
            return RestoreResult(
                "FAILED",
                "RESTORE_FAILED",
                restart_required=self.marker.exists(),
                manual_recovery_required=self.marker.exists(),
            )

    @property
    def marker(self):
        return self.paths.runtime / STATE_FILE

    def _emergency(self):
        result = _create_backup(
            self.paths.database, self.paths.artifacts, self.paths.backups / "emergency"
        )
        require(
            self.validator.validate(result.package_path).status == "VALID",
            "EMERGENCY_BACKUP_INVALID",
        )
        return result.backup_id

    def _restore(self, package, expected_package_sha256=None):
        work, moved, backups = None, [], []
        critical = False
        operation_id = uuid4().hex
        phase = "VALIDATION_FAILED"
        state = {"operation_id": operation_id, "state": "DRAINING"}
        logger.info("RESTORE_STARTED %s", operation_id)

        def mark(name):
            state.update(state=name, emergency_backup_ids=backups)
            durable_json(self.marker, state)

        try:
            files.check_layout(self.paths)
            result = self.validator.validate(package)
            require(result.status in {"VALID", "VALID_REQUIRES_MIGRATION"}, "VALIDATION_FAILED")
            phase = "DISK_SPACE_FAILED"
            files.disk_gate(self.paths, result.restore_space_required, package.stat().st_size)
            phase = "EMERGENCY_BACKUP_FAILED"
            backups.append(self._emergency())
            phase = "MATERIALIZATION_FAILED"
            work = files.new_working(self.paths)
            state["working_name"] = work.name
            frozen = work / "source.zip"
            files.freeze_package(
                package,
                frozen,
                self.validator.limits.total_size + self.validator.limits.central_directory_size,
            )
            # Bind execution to the exact package reviewed by the owner, not its filename.
            if expected_package_sha256 is not None:
                require(_sha256(frozen) == expected_package_sha256, "BACKUP_CHANGED")
            checked = self.validator.validate(frozen)
            require(checked.status in {"VALID", "VALID_REQUIRES_MIGRATION"}, "VALIDATION_FAILED")
            files.disk_gate(self.paths, checked.restore_space_required, 0)
            files.materialize(frozen, work, self.validator)
            if checked.requires_migration:
                phase = "MIGRATION_FAILED"
                migrate_working_database(work / "data" / "project-os.sqlite3")
            phase = "FINAL_VERIFICATION_FAILED"
            self.validator.verify_materialized(
                work / "data" / "project-os.sqlite3", work / "artifacts"
            )
            phase = "MAINTENANCE_BUSY"
            with admission(self.paths.root):
                require(not self.marker.exists(), "RESTART_OR_MANUAL_RECOVERY_REQUIRED")
                mark("DRAINING")
                critical = True
            drain(self.paths.root, self.drain_timeout)
            phase = "DISK_SPACE_FAILED"
            files.disk_gate(self.paths, 0, 0, critical=True)
            phase = "EMERGENCY_BACKUP_FAILED"
            # Capture writes made while the large target was being prepared.
            backups.append(self._emergency())
            dispose_current_engines(self.paths.database)
            before = files.fingerprint(self.paths)
            phase = "SWITCH_FAILED"
            transitions = [
                (self.paths.data, work / "rollback" / "data", "OLD_DATABASE"),
                (self.paths.artifacts, work / "rollback" / "artifacts", "OLD_ARTIFACTS"),
                (work / "data", self.paths.data, "NEW_DATABASE"),
                (work / "artifacts", self.paths.artifacts, "NEW_ARTIFACTS"),
            ]
            for source, destination, name in transitions:
                mark(name)
                files.rename(source, destination)
                moved.append((source, destination))
            phase = "POST_SWITCH_VERIFICATION_FAILED"
            mark("VERIFYING")
            self.validator.verify_materialized(self.paths.database, self.paths.artifacts)
            durable_json(self.paths.runtime / "data-generation", {"generation": operation_id})
            mark("COMPLETED_RESTART_REQUIRED")
            logger.info("RESTORE_COMPLETED %s", operation_id)
            return RestoreResult(
                "COMPLETED", restart_required=True, emergency_backup_ids=tuple(backups)
            )
        except Exception as exc:
            code = str(exc) if isinstance(exc, InvalidBackup) else phase
            recovery_failed = False
            if moved:
                try:
                    try:
                        mark("ROLLING_BACK")
                    except OSError:
                        # An existing switch marker still blocks startup. Recover data first.
                        pass
                    for source, destination in reversed(moved):
                        files.rename(destination, source)
                    require(files.fingerprint(self.paths) == before, "ROLLBACK_VERIFICATION_FAILED")
                    mark("ROLLED_BACK_RESTART_REQUIRED")
                except Exception:
                    recovery_failed = True
                    code = "RECOVERY_FAILED"
                    # Existing durable marker is enough to refuse startup if this write fails.
                    try:
                        mark("RECOVERY_FAILED")
                    except OSError:
                        pass
            elif critical:
                try:
                    with admission(self.paths.root):
                        self.marker.unlink(missing_ok=True)
                except Exception:
                    recovery_failed = True
                    code = "RECOVERY_FAILED"
            if not moved and not recovery_failed and work is not None:
                try:
                    files.cleanup_working(self.paths, work)
                except OSError:
                    code = "WORKING_CLEANUP_FAILED"
            logger.warning("RESTORE_FAILED %s %s", operation_id, code)
            return RestoreResult(
                "FAILED",
                code,
                restart_required=bool(moved) or recovery_failed,
                manual_recovery_required=recovery_failed,
                emergency_backup_ids=tuple(backups),
            )


def check_restore_startup(root: Path):
    """Safe refusal for incomplete switches; never automatically replay renames."""
    marker = root / "runtime" / STATE_FILE
    if not marker.exists():
        if (root / "backups" / ".backup.lock").exists() or any(
            (p / "rollback" / name).exists()
            for p in (root / "temp").glob("restore-*")
            for name in ("data", "artifacts")
        ):
            raise ConflictError(
                "Incomplete data operation. Manual recovery required; startup refused."
            )
        return
    from app.paths import AppPaths

    paths = AppPaths(
        root, *(root / name for name in ("data", "artifacts", "backups", "logs", "temp", "runtime"))
    )
    try:
        with operation_lock(paths.backups), admission(root):
            state = json.loads(marker.read_text(encoding="utf-8"))
            require(
                state["state"] in {"COMPLETED_RESTART_REQUIRED", "ROLLED_BACK_RESTART_REQUIRED"},
                "MANUAL_RECOVERY_REQUIRED",
            )
            validator = RestoreValidationService(paths.temp / "validation")
            validator.verify_materialized(
                paths.database,
                paths.artifacts,
                allow_orphans=state["state"] == "ROLLED_BACK_RESTART_REQUIRED",
            )
            working_name = state["working_name"]
            files.cleanup_working(paths, paths.temp / working_name)
            durable_json(root / "runtime" / "restore-last.json", state)
            marker.unlink()
    except Exception:
        raise ConflictError(
            "Restore incomplete. Manual recovery required; startup refused."
        ) from None
