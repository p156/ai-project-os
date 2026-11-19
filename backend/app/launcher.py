from __future__ import annotations

import argparse
import threading

from app.application.project_deletion import resume_project_deletions
from app.application.restore import check_restore_startup
from app.application.upgrade import upgrade_database
from app.browser import open_when_ready
from app.logging_config import configure_logging
from app.paths import ensure_app_paths, get_data_root
from app.server import LocalServer
from app.single_instance import SingleInstance
from app.tray import TrayController


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-tray", action="store_true")
    return parser.parse_args()


def acquire_or_focus(instance: SingleInstance) -> bool:
    """Acquire the app mutex or focus the already-running local UI.

    Returns True only for the primary instance. A secondary invocation opens
    the existing UI and must exit without starting another backend.
    """
    if instance.acquire():
        return True
    try:
        if not instance.request_reopen():
            raise SystemExit("Could not reopen the running AI Project OS.")
    finally:
        instance.release()
    return False


def main() -> None:
    args = parse_args()
    if args.host not in {"127.0.0.1", "localhost"}:
        raise SystemExit("Refusing non-loopback bind in the local MVP.")

    instance = SingleInstance()

    if not acquire_or_focus(instance):
        return

    try:
        check_restore_startup(get_data_root())
        paths = ensure_app_paths()
        configure_logging(paths.logs)
        upgrade_database(paths)
        resume_project_deletions(paths)
        server = LocalServer("127.0.0.1", args.port)
        instance.listen_for_reopen(lambda: open_when_ready(server.browser_url))
        if not args.no_browser:
            threading.Thread(
                target=open_when_ready,
                args=(server.browser_url,),
                daemon=True,
            ).start()
        if not args.no_tray:
            TrayController(server.browser_url, server.stop).run_detached()
        server.run()
    finally:
        instance.release()


if __name__ == "__main__":
    main()
