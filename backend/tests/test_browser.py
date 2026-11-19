from unittest.mock import patch

from app.browser import open_when_ready


def test_browser_is_not_opened_when_health_check_fails() -> None:
    with (
        patch("app.browser.wait_until_ready", return_value=False),
        patch("app.browser.webbrowser.open") as browser_open,
    ):
        assert open_when_ready("http://127.0.0.1:8000") is False
        browser_open.assert_not_called()


def test_browser_opens_after_health_check() -> None:
    with (
        patch("app.browser.wait_until_ready", return_value=True),
        patch("app.browser.webbrowser.open", return_value=True) as browser_open,
    ):
        assert open_when_ready("http://127.0.0.1:8000") is True
        browser_open.assert_called_once_with("http://127.0.0.1:8000")


def test_browser_uses_custom_port_for_health_and_ui() -> None:
    browser_url = "http://127.0.0.1:43127/#session=test-token"
    with (
        patch("app.browser.wait_until_ready", return_value=True) as wait_ready,
        patch("app.browser.webbrowser.open", return_value=True) as browser_open,
    ):
        assert open_when_ready(browser_url) is True
        wait_ready.assert_called_once_with("http://127.0.0.1:43127/health", 15.0)
        browser_open.assert_called_once_with(browser_url)
