"""Bounded, private copies for owner review; never touches Current Data."""

import tempfile
from pathlib import Path
from zipfile import ZipFile

from app.application.backup import _sha256
from app.application.restore_validation import ValidationResult, _manifest
from app.infrastructure.backup_archive import inspect_entries
from app.infrastructure.restore_files import freeze_package


def inspect_review(package, validator, root):
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="review-", dir=root) as directory:
        frozen = Path(directory) / "package.zip"
        freeze_package(
            package, frozen, validator.limits.total_size + validator.limits.central_directory_size
        )
        result = validator.validate(frozen)
        if result.status not in {"VALID", "VALID_REQUIRES_MIGRATION"}:
            return result, None, {}
        # Only this private, already validated copy supplies metadata and identity.
        with ZipFile(frozen) as archive:
            entries = inspect_entries(archive, validator.limits)
            manifest = _manifest(archive.read(entries["manifest.json"]))
        return (
            result,
            _sha256(frozen),
            {
                "created_at": manifest["created_at"],
                "backup_size": frozen.stat().st_size,
                "backup_status": "COMPLETED",
                "application_version": manifest.get("application_version"),
            },
        )


def invalid_review():
    return ValidationResult(errors=("INVALID_PACKAGE",)), None, {}
