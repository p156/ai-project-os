from __future__ import annotations

import uvicorn

from app.main import app


class LocalServer:
    def __init__(self, host: str, port: int) -> None:
        # Pass the ASGI application object directly. A string import path works
        # in the source tree but can fail in a frozen PyInstaller executable.
        config = uvicorn.Config(
            app,
            host=host,
            port=port,
            log_level="info",
        )
        self.server = uvicorn.Server(config)

    def run(self) -> None:
        self.server.run()

    def stop(self) -> None:
        self.server.should_exit = True
