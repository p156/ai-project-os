from __future__ import annotations

import uvicorn

from app.main import app
from app.security.session import SESSION_TOKEN


class LocalServer:
    def __init__(self, host: str, port: int) -> None:
        if host not in {"127.0.0.1", "localhost"}:
            raise ValueError("LocalServer only accepts loopback hosts.")
        self.host = host
        self.port = port
        self.session_token = SESSION_TOKEN
        app.state.local_http_port = port
        # Pass the ASGI application object directly. A string import path works
        # in the source tree but can fail in a frozen PyInstaller executable.
        config = uvicorn.Config(
            app,
            host=host,
            port=port,
            log_level="info",
        )
        self.server = uvicorn.Server(config)

    @property
    def browser_url(self) -> str:
        version = app.state.frontend_version
        return f"http://127.0.0.1:{self.port}/?v={version}#session={self.session_token}"

    def run(self) -> None:
        self.server.run()

    def stop(self) -> None:
        self.server.should_exit = True
