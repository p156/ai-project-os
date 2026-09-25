import sys
from unittest.mock import Mock, patch

import pytest

from app.launcher import acquire_or_focus, base_url_for_port
from app.single_instance import SingleInstance


def test_base_url_uses_selected_port() -> None:
    assert base_url_for_port(43127) == "http://127.0.0.1:43127"


def test_primary_instance_does_not_open_existing_ui() -> None:
    instance = Mock()
    instance.acquire.return_value = True
    with patch("app.launcher.webbrowser.open") as browser_open:
        assert acquire_or_focus(instance, "http://127.0.0.1:8000") is True
        browser_open.assert_not_called()
        instance.release.assert_not_called()


def test_secondary_instance_opens_existing_ui_and_exits() -> None:
    instance = Mock()
    instance.acquire.return_value = False
    with patch("app.launcher.webbrowser.open", return_value=True) as browser_open:
        assert acquire_or_focus(instance, "http://127.0.0.1:43127") is False
        browser_open.assert_called_once_with("http://127.0.0.1:43127")
        instance.release.assert_called_once()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows mutex test")
def test_second_windows_mutex_is_rejected() -> None:
    first = SingleInstance("Local\\AIProjectOS-Test")
    second = SingleInstance("Local\\AIProjectOS-Test")
    try:
        assert first.acquire() is True
        assert second.acquire() is False
    finally:
        second.release()
        first.release()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows mutex test")
def test_windows_mutex_can_be_reacquired_after_release() -> None:
    name = "Local\\AIProjectOS-Stale-Test"
    first = SingleInstance(name)
    replacement = SingleInstance(name)
    assert first.acquire() is True
    first.release()
    try:
        assert replacement.acquire() is True
    finally:
        replacement.release()
