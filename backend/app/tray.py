from __future__ import annotations

import threading
import webbrowser
from collections.abc import Callable

import pystray
from PIL import Image, ImageDraw


def _icon_image() -> Image.Image:
    image = Image.new("RGB", (64, 64), "#11161d")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 8, 56, 56), radius=12, fill="#edf1f7")
    draw.rectangle((20, 20, 27, 44), fill="#11161d")
    draw.rectangle((37, 20, 44, 44), fill="#11161d")
    draw.rectangle((27, 29, 37, 36), fill="#11161d")
    return image


class TrayController:
    def __init__(self, base_url: str, request_shutdown: Callable[[], None]) -> None:
        self.base_url = base_url
        self.request_shutdown = request_shutdown
        self.icon = pystray.Icon(
            "AIProjectOS",
            _icon_image(),
            "AI Project OS",
            menu=pystray.Menu(
                pystray.MenuItem("Open", self._open, default=True),
                pystray.MenuItem("Exit", self._exit),
            ),
        )

    def _open(self, _icon=None, _item=None) -> None:
        webbrowser.open(self.base_url)

    def _exit(self, _icon=None, _item=None) -> None:
        self.request_shutdown()
        self.icon.stop()

    def run_detached(self) -> threading.Thread:
        thread = threading.Thread(target=self.icon.run, daemon=True, name="ai-project-os-tray")
        thread.start()
        return thread
