import pytest


@pytest.fixture(autouse=True)
def isolated_application_root(tmp_path, monkeypatch):
    """HTTP maintenance probes and subprocesses must never touch the owner's real data."""
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(tmp_path / "application-root"))
