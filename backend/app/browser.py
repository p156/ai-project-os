from __future__ import annotations

import time
import urllib.error
import urllib.request
import webbrowser
from urllib.parse import urlsplit


def wait_until_ready(url: str, timeout_seconds: float = 15.0) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as response:
                if 200 <= response.status < 300:
                    return True
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.1)
    return False


def open_when_ready(
    base_url: str,
    *,
    health_path: str = "/health",
    timeout_seconds: float = 15.0,
) -> bool:
    browser_url = urlsplit(base_url)
    health_url = browser_url._replace(
        path=f"{browser_url.path.rstrip('/')}{health_path}", query="", fragment=""
    ).geturl()
    if not wait_until_ready(health_url, timeout_seconds):
        return False
    return webbrowser.open(base_url)
