from __future__ import annotations

import sys
from hashlib import sha256
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope


class FrontendFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


def frontend_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "frontend"
    return Path(__file__).resolve().parents[2] / "frontend"


def mount_frontend(app: FastAPI) -> None:
    root = frontend_root()
    index = (root / "index.html").read_text(encoding="utf-8")
    for filename in ("app.css", "app.js"):
        version = sha256((root / filename).read_bytes()).hexdigest()[:16]
        index = index.replace(f"/static/{filename}", f"/static/{filename}?v={version}")
    app.state.frontend_version = sha256(index.encode("utf-8")).hexdigest()[:16]
    app.mount("/static", FrontendFiles(directory=root), name="static")

    @app.get("/", include_in_schema=False)
    def frontend_index() -> HTMLResponse:
        return HTMLResponse(index, headers={"Cache-Control": "no-cache"})
