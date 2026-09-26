from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from app.paths import AppPaths, ensure_app_paths


@dataclass(frozen=True, slots=True)
class Settings:
    paths: AppPaths
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "INFO"
    browser_auto_open: bool = True

    @classmethod
    def load(cls, root: Path | None = None) -> Settings:
        paths = ensure_app_paths(root)
        return cls(
            paths=paths,
            port=int(os.environ.get("AI_PROJECT_OS_PORT", "8000")),
            log_level=os.environ.get("AI_PROJECT_OS_LOG_LEVEL", "INFO").upper(),
            browser_auto_open=os.environ.get("AI_PROJECT_OS_BROWSER", "1")
            not in {"0", "false", "False"},
        )
