from __future__ import annotations
import argparse
import threading
from app.browser import open_when_ready
from app.paths import ensure_app_paths
from app.server import LocalServer
from app.single_instance import SingleInstance
from app.tray import TrayController

def parse_args() -> argparse.Namespace:
    parser=argparse.ArgumentParser()
    parser.add_argument("--host",default="127.0.0.1")
    parser.add_argument("--port",default=8000,type=int)
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--no-tray",action="store_true")
    return parser.parse_args()

def main() -> None:
    args=parse_args()
    if args.host not in {"127.0.0.1","localhost"}:
        raise SystemExit("Refusing non-loopback bind in the local MVP.")
    ensure_app_paths()
    base_url=f"http://127.0.0.1:{args.port}"
    server=LocalServer("127.0.0.1",args.port)
    with SingleInstance():
        if not args.no-browser:
            threading.Thread(target=open_when_ready,args=(base_url,),daemon=True).start()
        if not args.no_tray:
            TrayController(base_url,server.stop).run_detached()
        server.run()

if __name__=="__main__":
    main()
