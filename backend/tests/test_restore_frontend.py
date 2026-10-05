"""Execute DOM/event tests, not just source-string checks. Run npm ci in frontend first."""

import shutil
import subprocess
from pathlib import Path


def test_restore_frontend_dom_contracts():
    frontend = Path(__file__).resolve().parents[2] / "frontend"
    node = shutil.which("node")
    assert node, "Node.js is required for the frontend regression tests"
    result = subprocess.run(
        [node, "--test", "tests/restore.test.cjs"],
        cwd=frontend,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
