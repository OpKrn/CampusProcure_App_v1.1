"""Standalone desktop launcher for CampusProcure.

Starts the Flask app on a local port and opens it in a native pywebview window.
All persistent data is stored in the OS user data directory configured by app.py.
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from werkzeug.serving import make_server


def _find_free_port(host: str = "127.0.0.1") -> int:
    env_port = os.environ.get("PORT", "").strip()
    if env_port.isdigit():
        return int(env_port)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


def _wait_for_server(url: str, timeout: float = 15.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if 200 <= resp.status < 500:
                    return True
        except (urllib.error.URLError, OSError):
            time.sleep(0.2)
    return False


class ServerThread(threading.Thread):
    def __init__(self, flask_app, host: str, port: int):
        super().__init__(daemon=True)
        self.server = make_server(host, port, flask_app, threaded=True)
        self.ctx = flask_app.app_context()
        self.ctx.push()

    def run(self):
        self.server.serve_forever()

    def shutdown(self):
        self.server.shutdown()


def main():
    # Import after env/defaults are in place so app picks correct data dir.
    from app import app, APP_NAME, DATA_DIR

    host = os.environ.get("HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = _find_free_port(host)
    url = f"http://{host}:{port}/"

    server = ServerThread(app, host, port)
    server.start()

    if not _wait_for_server(url):
        server.shutdown()
        raise RuntimeError(f"CampusProcure server did not start at {url}")

    try:
        import webview  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on local install
        server.shutdown()
        raise SystemExit(
            "pywebview is required for standalone mode. Install dependencies with:\n"
            "  pip install -r requirements.txt\n"
            f"Original import error: {exc}"
        )

    icons_dir = Path(__file__).resolve().parent / "static" / "icons"
    if sys.platform.startswith("win"):
        # Pywebview's Windows backend loads this with System.Drawing.Icon,
        # which needs a real .ico file (a PNG raises there).
        icon_candidates = [icons_dir / "icon.ico"]
    else:
        icon_candidates = [
            icons_dir / "icon-512.png",
            Path(__file__).resolve().parent / "packaging" / "linux" / "campusprocure.png",
        ]
    icon = next((str(p) for p in icon_candidates if p.exists()), None)

    window_kwargs = {
        "title": APP_NAME,
        "url": url,
        "width": 1280,
        "height": 820,
        "min_size": (1024, 700),
        "background_color": "#FFFFFF",
        "text_select": True,
    }
    try:
        window = webview.create_window(**window_kwargs)
    except TypeError:
        window_kwargs.pop("background_color", None)
        window_kwargs.pop("text_select", None)
        window = webview.create_window(**window_kwargs)

    def on_closed():
        server.shutdown()

    try:
        window.events.closed += on_closed
    except Exception:
        pass

    # pywebview icon support varies by backend; pass where supported.
    start_kwargs = {"debug": False}
    if icon:
        start_kwargs["icon"] = icon

    try:
        webview.start(**start_kwargs)
    except TypeError:
        start_kwargs.pop("icon", None)
        webview.start(**start_kwargs)
    finally:
        server.shutdown()
        # Small grace period for server thread cleanup.
        time.sleep(0.2)
        print(f"CampusProcure stopped. Data directory: {DATA_DIR}")


if __name__ == "__main__":
    main()