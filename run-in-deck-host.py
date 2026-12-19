#!/usr/bin/env python3
"""WORLD BUILDER STUDIO (mira.wbs) in The Deck Host: the web face in a desk window.
The old text console (Textual build / play chooser) is prod/run-wbs.bat."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Maker_MIRA/WORLD-BUILDER-STUDIO -> !POCKET_ROMS
ROM_HOME = ROOT.parents[1]
DECK = ROM_HOME / "Maker_CC" / "ROM_DECK" / "shell" / "deck_host.py"
FALLBACK = ROM_HOME.parent / "the-deck-host" / "shell" / "deck_host.py"
PORT = os.environ.get("WBS_PORT", "43360")
URL = f"http://127.0.0.1:{PORT}/"
HEALTH = f"http://127.0.0.1:{PORT}/api/health"


def main() -> int:
    deck = DECK if DECK.is_file() else FALLBACK
    if not deck.is_file():
        print(f"Deck Host missing: {DECK}", file=sys.stderr)
        return 1
    width = os.environ.get("WBS_WIDTH", "1280")
    height = os.environ.get("WBS_HEIGHT", "800")
    cmd = [
        sys.executable, str(deck),
        "--title", "WORLD BUILDER STUDIO",
        "--profile", "desk",
        "--width", str(width),
        "--height", str(height),
        "--url", URL,
        "--health", HEALTH,
        "--health-timeout", "20",
        "--spawn", f"{sys.executable} -m world_studio --web --no-browser --port {PORT}",
        "--spawn-cwd", str(ROOT),
    ]
    print(f"WORLD BUILDER STUDIO \u00b7 mira.wbs \u00b7 Deck Host {width}x{height}")
    print(f"host {deck}")
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
