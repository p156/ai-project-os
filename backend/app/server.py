from __future__ import annotations

import uvicorn


class LocalServer:
    def __init__(self, host: str, port: int) -> None:
        config = uvicorn.Config(
            "app.main:app",
            host=host,
            port=port,
            log_level="info",
        )
        self.server = uvicorn.Server(config)

    def run(self) -> None:
        self.server.run()

    def stop(self) -> None:
        self.server.should_exit = True
