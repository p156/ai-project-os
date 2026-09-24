import sys

import pytest

from app.single_instance import SingleInstance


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
