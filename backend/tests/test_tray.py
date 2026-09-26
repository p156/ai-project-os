from unittest.mock import patch

from app.tray import TrayController


def test_tray_open_uses_local_url():
    controller = TrayController("http://127.0.0.1:8000", lambda: None)
    with patch("app.tray.webbrowser.open") as open_browser:
        controller._open()
        open_browser.assert_called_once_with("http://127.0.0.1:8000")


def test_tray_exit_requests_shutdown():
    called = []
    controller = TrayController("http://127.0.0.1:8000", lambda: called.append(True))
    with patch.object(controller.icon, "stop"):
        controller._exit()
    assert called == [True]
