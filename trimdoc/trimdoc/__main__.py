"""Start TrimDoc and open it in the browser."""

import argparse
import json
import socket
import threading
import urllib.request
import webbrowser

from .app import app


def _free_port(preferred: int) -> int:
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _already_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/info", timeout=1) as r:
            return "trim_sizes" in json.load(r)
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(description="TrimDoc - local document converter")
    parser.add_argument("--port", type=int, default=5170)
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser window")
    args = parser.parse_args()

    # Opening TrimDoc twice just brings up the copy that's already running.
    if _already_running(args.port):
        webbrowser.open(f"http://127.0.0.1:{args.port}")
        return

    port = _free_port(args.port)
    url = f"http://127.0.0.1:{port}"
    print(f"TrimDoc is running at {url}  (press Ctrl+C to quit)")
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    app.run(host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()
