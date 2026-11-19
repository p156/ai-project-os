import sys
import threading
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.launcher import acquire_or_focus
from app.single_instance import SingleInstance


def test_primary_instance_does_not_open_existing_ui() -> None:
    instance = Mock()
    instance.acquire.return_value = True
    assert acquire_or_focus(instance) is True
    instance.request_reopen.assert_not_called()
    instance.release.assert_not_called()


def test_secondary_instance_opens_existing_ui_and_exits() -> None:
    instance = Mock()
    instance.acquire.return_value = False
    instance.request_reopen.return_value = True
    assert acquire_or_focus(instance) is False
    instance.request_reopen.assert_called_once_with()
    instance.release.assert_called_once()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows event test")
def test_secondary_signals_primary_to_reopen() -> None:
    name = "Local\\AIProjectOS-Test-" + str(uuid4())
    reopened = threading.Event()
    with SingleInstance(name) as primary:
        primary.listen_for_reopen(reopened.set)
        assert acquire_or_focus(SingleInstance(name)) is False
        assert reopened.wait(2)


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
