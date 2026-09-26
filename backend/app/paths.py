from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AppPaths:
    root: Path
    data: Path
    artifacts: Path
    backups: Path
    logs: Path
    temp: Path
    runtime: Path

    @property
    def database(self) -> Path:
        return self.data / "project-os.sqlite3"


def get_data_root() -> Path:
    override = os.environ.get("AI_PROJECT_OS_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "AIProjectOS"

    # Non-Windows fallback is intentionally only for development/tests.
    return Path.home() / ".local" / "share" / "AIProjectOS"


def ensure_app_paths(root: Path | None = None) -> AppPaths:
    base = (root or get_data_root()).resolve()
    paths = AppPaths(
        root=base,
        data=base / "data",
        artifacts=base / "artifacts",
        backups=base / "backups",
        logs=base / "logs",
        temp=base / "temp",
        runtime=base / "runtime",
    )
    for path in (
        paths.root,
        paths.data,
        paths.artifacts,
        paths.backups,
        paths.logs,
        paths.temp,
        paths.runtime,
    ):
        path.mkdir(parents=True, exist_ok=True)
    return paths
