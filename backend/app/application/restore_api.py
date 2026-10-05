"""Owner-only REST application boundary. No arbitrary paths and no Approval entity."""

from dataclasses import asdict, dataclass
from secrets import token_hex
from threading import Lock
from time import monotonic

from app.application.restore import RestoreResult, RestoreService
from app.application.restore_validation import BACKUP_ID
from app.domain.common import AppError, NotFoundError
from app.infrastructure.restore_review import inspect_review, invalid_review

REVIEW_SECONDS = 600
MAX_REVIEWS = 128
VERIFICATION_CODES = {
    "DATABASE_SCHEMA",
    "DATABASE_INTEGRITY",
    "SCHEMA_MISMATCH",
    "DATABASE_ARTIFACT_MISMATCH",
    "ARTIFACT_HASH_MISMATCH",
    "ARTIFACT_SIZE_MISMATCH",
    "MISSING_ENTRY",
    "UNEXPECTED_ENTRY",
    "CASE_COLLISION",
    "SPECIAL_ENTRY",
}

# Public, fixed codes/messages only; raw exceptions/Core codes never enter responses.
ERRORS = {
    "CONFIRMATION_REQUIRED": (422, "Review and explicit confirmation are required."),
    "REVIEW_EXPIRED": (409, "Review expired or already used. Validate the backup again."),
    "INVALID_BACKUP": (422, "The backup cannot be restored."),
    "BACKUP_CHANGED": (409, "The backup changed after review. Validate it again."),
    "RESTORE_BUSY": (409, "Another data operation is running. Try again after it finishes."),
    "INSUFFICIENT_SPACE": (409, "There is not enough free space for a safe restore."),
    "EMERGENCY_BACKUP_FAILED": (500, "Emergency backup failed. Restore was stopped."),
    "MIGRATION_FAILED": (500, "Working database migration failed. Restore was stopped."),
    "FINAL_VERIFICATION_FAILED": (500, "Working data verification failed. Restore was stopped."),
    "SWITCH_FAILED": (500, "The data switch failed. Check the recovery and restart status."),
    "RECOVERY_REQUIRED": (
        409,
        "Manual recovery is required. Do not continue using the application.",
    ),
    "RESTART_REQUIRED": (409, "Application restart is required."),
    "RESTORE_FAILED": (500, "Restore failed. Check the recovery and restart status."),
}
CORE_CODES = {
    "OPERATION_BUSY": "RESTORE_BUSY",
    "MAINTENANCE_BUSY": "RESTORE_BUSY",
    "VALIDATION_FAILED": "INVALID_BACKUP",
    "BACKUP_CHANGED": "BACKUP_CHANGED",
    "INSUFFICIENT_DISK_SPACE": "INSUFFICIENT_SPACE",
    "DISK_SPACE_FAILED": "INSUFFICIENT_SPACE",
    "EMERGENCY_BACKUP_FAILED": "EMERGENCY_BACKUP_FAILED",
    "EMERGENCY_BACKUP_INVALID": "EMERGENCY_BACKUP_FAILED",
    "MIGRATION_FAILED": "MIGRATION_FAILED",
    "FINAL_VERIFICATION_FAILED": "FINAL_VERIFICATION_FAILED",
    "SWITCH_FAILED": "SWITCH_FAILED",
    "POST_SWITCH_VERIFICATION_FAILED": "SWITCH_FAILED",
    "RECOVERY_FAILED": "RECOVERY_REQUIRED",
    "ROLLBACK_VERIFICATION_FAILED": "RECOVERY_REQUIRED",
    "RESTART_OR_MANUAL_RECOVERY_REQUIRED": "RECOVERY_REQUIRED",
}


def result_metadata(result):
    return {
        "status": "COMPLETED" if result.status == "COMPLETED" else "FAILED",
        "restart_required": bool(result.restart_required),
        "manual_recovery_required": bool(result.manual_recovery_required),
        "emergency_backup_ids": [
            i for i in result.emergency_backup_ids if isinstance(i, str) and BACKUP_ID.fullmatch(i)
        ],
    }


class RestoreAPIError(AppError):
    def __init__(self, code, result=None):
        self.code = code if code in ERRORS else "RESTORE_FAILED"
        self.http_status, message = ERRORS[self.code]
        self.metadata = result_metadata(result or RestoreResult("FAILED"))
        super().__init__(message)


@dataclass(frozen=True)
class Review:
    backup_id: str
    sha256: str
    expires: float


class RestoreAPIService:
    def __init__(self, paths, core=None, *, clock=monotonic):
        self.paths = paths
        self.core = core or RestoreService(paths)
        self.clock = clock
        self.reviews = {}
        self.lock = Lock()

    def _package(self, backup_id):
        if not isinstance(backup_id, str) or not BACKUP_ID.fullmatch(backup_id):
            raise NotFoundError("Backup was not found.")
        package = self.paths.backups / (backup_id + ".zip")
        if (
            not package.is_file()
            or package.is_symlink()
            or package.resolve().parent != self.paths.backups.resolve()
        ):
            raise NotFoundError("Backup was not found.")
        return package

    def _prune(self):
        now = self.clock()
        self.reviews = {key: value for key, value in self.reviews.items() if value.expires > now}

    def validate(self, backup_id):
        package = self._package(backup_id)
        try:
            result, digest, metadata = inspect_review(
                package, self.core.validator, self.paths.temp / "restore-review"
            )
        except Exception:
            result, digest, metadata = invalid_review()
        if digest and result.backup_id != backup_id:
            result, digest, metadata = invalid_review()
        payload = {
            **asdict(result),
            **metadata,
            "backup_id": backup_id,
            "review_token": None,
            "review_expires_in": None,
        }
        if digest:
            with self.lock:
                self._prune()
                if len(self.reviews) >= MAX_REVIEWS:
                    self.reviews.pop(next(iter(self.reviews)))
                token = token_hex(32)
                self.reviews[token] = Review(backup_id, digest, self.clock() + REVIEW_SECONDS)
            payload.update(review_token=token, review_expires_in=REVIEW_SECONDS)
        return payload

    def restore(self, backup_id, *, confirmed, review_token, release_request):
        if confirmed is not True:
            raise RestoreAPIError("CONFIRMATION_REQUIRED")
        package = self._package(backup_id)
        with self.lock:
            self._prune()
            review = self.reviews.get(review_token)
            if review is None or review.backup_id != backup_id:
                raise RestoreAPIError("REVIEW_EXPIRED")
            del self.reviews[review_token]  # one attempt, including Busy/failure
        # Only this fully checked, authenticated Restore request relinquishes its own HTTP lease.
        # Normal requests and SQLAlchemy connections remain subject to the existing Drain.
        try:
            release_request()
            result = self.core.restore(package, expected_package_sha256=review.sha256)
        except Exception:
            try:
                unsafe = self.core.marker.exists()
            except OSError:
                unsafe = True
            raise RestoreAPIError(
                "RECOVERY_REQUIRED" if unsafe else "RESTORE_FAILED",
                RestoreResult("FAILED", restart_required=unsafe, manual_recovery_required=unsafe),
            ) from None
        if result.status != "COMPLETED":
            code = (
                "RECOVERY_REQUIRED"
                if result.manual_recovery_required
                else CORE_CODES.get(result.code, "RESTORE_FAILED")
            )
            if not result.manual_recovery_required and result.code in VERIFICATION_CODES:
                code = "SWITCH_FAILED" if result.restart_required else "FINAL_VERIFICATION_FAILED"
            raise RestoreAPIError(code, result)
        return {"backup_id": backup_id, **result_metadata(result)}
