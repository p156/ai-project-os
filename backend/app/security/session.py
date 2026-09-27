from __future__ import annotations

import hmac
import os
import secrets
from urllib.parse import urlsplit

SESSION_TOKEN = secrets.token_urlsafe(32)
MAX_JSON_BODY_BYTES = 1 * 1024 * 1024


def token_matches(candidate: str | None) -> bool:
    if not candidate or not candidate.startswith("Bearer "):
        return False
    value = candidate[7:]
    return bool(value) and hmac.compare_digest(value, SESSION_TOKEN)


def allowed_hosts(port: int) -> set[str]:
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    if os.environ.get("PYTEST_CURRENT_TEST"):
        hosts.update({"testserver", f"testserver:{port}", "testclient"})
    return hosts


def valid_origin(origin: str | None, port: int) -> bool:
    if origin is None:
        return True
    parsed = urlsplit(origin)
    return (
        origin
        in {
            f"http://127.0.0.1:{port}",
            f"http://localhost:{port}",
        }
        and parsed.scheme == "http"
    )
