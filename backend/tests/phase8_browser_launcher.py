"""Real Launcher with an isolated test mutex and in-memory bootstrap IPC only."""

import json
import os
import sys
import threading

from app import launcher
from app.server import LocalServer
from app.single_instance import SingleInstance


class AcceptanceServer(LocalServer):
    def run(self):
        # Parent consumes this pipe in memory. Never write bootstrap/Session to a file or log.
        print(json.dumps({"browser_url": self.browser_url}), flush=True)
        threading.Thread(target=self.wait_for_stop, daemon=True).start()
        super().run()

    def wait_for_stop(self):
        if sys.stdin.readline().strip() == "stop":
            self.stop()


launcher.LocalServer = AcceptanceServer
launcher.SingleInstance = lambda: SingleInstance("AIProjectOS-acceptance-" + str(os.getpid()))
launcher.main()
