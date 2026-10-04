from __future__ import annotations

import argparse
import threading
import webbrowser

from alembic import command

from app.application.restore import check_restore_startup
from app.browser import open_when_ready
from app.infrastructure.migrations import migration_config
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


def base_url_for_port(port: int) -> str:
    return f"http://127.0.0.1:{port}"


def upgrade_database() -> None:
    """Bring an existing local database to the application's current schema."""
    config = migration_config()
    command.upgrade(config, "head")


def acquire_or_focus(instance: SingleInstance, base_url: str) -> bool:
    """Acquire the app mutex or focus the already-running local UI.

    Returns True only for the primary instance. A secondary invocation opens
    the existing UI and must exit without starting another backend.
    """
    if instance.acquire():
        return True
    webbrowser.open(base_url)
    instance.release()
    return False


def main() -> None:
    args = parse_args()
    if args.host not in {"127.0.0.1", "localhost"}:
        raise SystemExit("Refusing non-loopback bind in the local MVP.")

    base_url = base_url_for_port(args.port)
    instance = SingleInstance()

    if not acquire_or_focus(instance, base_url):
        return

    try:
        check_restore_startup(get_data_root())
        paths = ensure_app_paths()
        configure_logging(paths.logs)
        upgrade_database()
        server = LocalServer("127.0.0.1", args.port)
        if not args.no_browser:
            threading.Thread(
                target=open_when_ready,
                args=(server.browser_url,),
                daemon=True,
            ).start()
        if not args.no_tray:
            TrayController(base_url, server.stop).run_detached()
        server.run()
    finally:
        instance.release()


if __name__ == "__main__":
    main()
