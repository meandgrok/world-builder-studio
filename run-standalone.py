#!/usr/bin/env python3
"""World Builder Studio standalone launcher: starts the browser face and opens it.

    python run-standalone.py            # start and open http://127.0.0.1:43360/
    python run-standalone.py --no-open  # start without opening a browser

The server listens on 127.0.0.1 only. Set WBS_PORT to use another port.
World files are kept in the repository's own worlds/ folder, which is
created on first use. Press Ctrl+C, or send SIGTERM, to stop.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
PORT = os.environ.get("WBS_PORT", "43360")
URL = f"http://127.0.0.1:{PORT}/"
HEALTH = f"http://127.0.0.1:{PORT}/api/health"

STOP = threading.Event()


def healthy() -> bool:
    try:
        with urllib.request.urlopen(HEALTH, timeout=1.0) as resp:
            return resp.status == 200
    except Exception:
        return False


def stop(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def main() -> int:
    try:
        import rich, textual, prompt_toolkit  # noqa: F401
    except ImportError as exc:
        print(f"Missing dependency ({exc.name}). Run: python -m pip install -r requirements.txt", file=sys.stderr)
        return 1
    open_browser = "--no-open" not in sys.argv[1:]
    if healthy():
        print(f"World Builder Studio is already running at {URL}")
        if open_browser:
            webbrowser.open(URL)
        return 0
    env = os.environ.copy()
    prior = env.get("PYTHONPATH", "").strip()
    env["PYTHONPATH"] = str(SRC) if not prior else str(SRC) + os.pathsep + prior
    env.setdefault("PYTHONUTF8", "1")
    proc = subprocess.Popen(
        [sys.executable, "-m", "world_studio", "--web", "--no-browser", "--port", str(PORT)],
        cwd=str(ROOT),
        env=env,
    )

    def on_term(signum, frame) -> None:  # noqa: ARG001
        STOP.set()

    signal.signal(signal.SIGTERM, on_term)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, on_term)

    print(f"World Builder Studio on {URL} (loopback only). Press Ctrl+C to stop.", flush=True)
    if open_browser:
        def opener() -> None:
            for _ in range(100):
                if healthy():
                    webbrowser.open(URL)
                    return
                if proc.poll() is not None or STOP.is_set():
                    return
                time.sleep(0.2)
        threading.Thread(target=opener, daemon=True).start()
    try:
        while True:
            code = proc.poll()
            if code is not None:
                return 0 if STOP.is_set() else code
            if STOP.is_set():
                stop(proc)
                print("bye", flush=True)
                return 0
            time.sleep(0.1)
    except KeyboardInterrupt:
        stop(proc)
        print("\nbye", flush=True)
        return 0
    finally:
        stop(proc)


if __name__ == "__main__":
    raise SystemExit(main())
