#!/usr/bin/env python3
"""World Builder Studio → ROM Launcher.

WBS is a Textual TUI, not a glass ROM. The launcher spawns this script with
no console (CREATE_NO_WINDOW), so we open a real console, then the opening
screen (create file, saved game, new game, or a new file), then
`python -m world_studio --textual`.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PROD = Path(__file__).resolve().parent
WBS = PROD.parent
SRC = WBS / "src"
SCRIPT = Path(__file__).resolve()
TITLE = "World Builder Studio"


def _env() -> dict[str, str]:
    env = os.environ.copy()
    src = str(SRC)
    prior = env.get("PYTHONPATH", "").strip()
    env["PYTHONPATH"] = src if not prior else src + os.pathsep + prior
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env["WBS_IN_CONSOLE"] = "1"
    return env


def _attached_tty() -> bool:
    out = getattr(sys, "stdout", None)
    if out is None:
        return False
    try:
        return bool(out.isatty())
    except Exception:
        return False


def _in_console_requested(argv: list[str]) -> bool:
    if os.environ.get("WBS_IN_CONSOLE", "").strip() in ("1", "true", "yes"):
        return True
    return "--in-console" in argv


WORLDS = WBS / "worlds"

# empty is the unfurnished file. The rest are named seeds.
SEEDS: tuple[tuple[str, str], ...] = (
    ("empty", "blank world"),
    ("story", "story spine"),
    ("classic", "classic rooms"),
    ("void", "void"),
    ("tavern", "tavern"),
    ("bootstrap", "bare"),
    ("office", "office"),
)


def save_stem(path: Path) -> str:
    """Folder name under ~/.aidm/saves for an author world file."""
    stem = path.stem
    if stem.endswith(".world"):
        stem = stem[: -len(".world")]
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in stem) or "world"
    return safe


def list_create_files(worlds: Path) -> list[Path]:
    if not worlds.is_dir():
        return []
    return sorted(p for p in worlds.glob("*.world.db") if p.is_file())


def list_saved_games(saves: Path, worlds: Path) -> list[tuple[Path, Path | None]]:
    """(play db, matching create file). The create file is required to continue."""
    if not saves.is_dir():
        return []
    authors = {save_stem(p): p for p in list_create_files(worlds)}
    found: list[tuple[Path, Path | None]] = []
    for folder in sorted(p for p in saves.iterdir() if p.is_dir()):
        play = folder / "current.play.db"
        if play.is_file():
            found.append((play, authors.get(folder.name)))
    return found


def new_world_path(worlds: Path, name: str) -> Path | None:
    raw = (name or "").strip().strip('"')
    if not raw:
        return None
    path = Path(raw)
    if path.suffix == "":
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in raw).strip("_")
        if not safe:
            return None
        return worlds / f"{safe}.world.db"
    if not path.is_absolute():
        path = worlds / path
    return path


def launch_argv(action: str, world: Path, seed: str | None = None) -> list[str]:
    """Arguments after the interpreter for one opening-screen choice."""
    cmd = ["-m", "world_studio", "--textual", "--world", str(world)]
    if action == "play":
        cmd.append("--play")
    elif action == "continue":
        cmd.extend(["--play", "--continue"])
    elif action == "new":
        cmd.extend(["--seed", seed or "empty"])
    return cmd


def _saves_dir() -> Path:
    return Path.home() / ".aidm" / "saves"


def _ask(prompt: str = "› ") -> str | None:
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def _banner() -> None:
    print()
    print(TITLE)
    print("CO.WBS-001-STUDIO")
    print()


def _pick_listed(
    rows: list[str],
    *,
    title: str,
    extra: list[tuple[str, str]] | None = None,
    show_back: bool = True,
) -> str | None:
    """Numbered rows. Returns the token (a number, or an extra key), 'b', or None (quit)."""
    while True:
        _banner()
        print(title)
        print()
        if not rows and not extra:
            print("  (none yet)")
        for i, label in enumerate(rows, start=1):
            print(f"  {i:<2} {label}")
        for key, label in extra or []:
            print(f"  {key:<2} {label}")
        if show_back:
            print("  b  back")
        print("  q  quit")
        print()
        raw = _ask()
        if raw is None or raw.lower() in ("q", "quit", "exit"):
            return None
        if raw.lower() in ("b", "back"):
            return "b"
        token = raw.lower()
        if token.isdigit() and 1 <= int(token) <= len(rows):
            return token
        extras = {k.lower() for k, _ in (extra or [])}
        if token in extras:
            return token
        print(f"unknown: {raw}")


def _pick_create_file() -> Path | None | str:
    """A create file, 'b' for back, or None to quit."""
    files = list_create_files(WORLDS)
    while True:
        choice = _pick_listed(
            [p.name for p in files],
            title="Game create files",
            extra=[("p", "type a path")],
        )
        if choice is None or choice == "b":
            return choice
        if choice == "p":
            typed = _ask("path › ")
            if typed is None:
                return None
            if not typed or typed.lower() in ("b", "back"):
                continue
            path = Path(typed.strip().strip('"'))
            if not path.is_absolute():
                path = WORLDS / path
            if not path.is_file():
                print(f"not a file: {path}")
                continue
            return path
        return files[int(choice) - 1]


def _screen_create() -> dict | None | str:
    picked = _pick_create_file()
    if picked is None or picked == "b":
        return picked
    return {"action": "studio", "world": picked}


def _screen_saved() -> dict | None | str:
    rows = list_saved_games(_saves_dir(), WORLDS)
    labels = []
    for play, author in rows:
        if author is None:
            labels.append(f"{play.parent.name}  (no create file in worlds/)")
        else:
            labels.append(f"{author.name}  ·  {play.parent.name}")
    while True:
        choice = _pick_listed(labels, title="Saved games")
        if choice is None or choice == "b":
            return choice
        play, author = rows[int(choice) - 1]
        if author is None:
            print("That save has no matching create file in worlds/.")
            continue
        return {"action": "continue", "world": author}


def _screen_play() -> dict | None | str:
    while True:
        choice = _pick_listed(
            [],
            title="Play",
            extra=[
                ("1", "saved game"),
                ("2", "new game from a create file"),
            ],
        )
        # _pick_listed treats digit as a row index. Play has no rows, so 1 and 2
        # must be extra keys. Digits that are also extras are checked after rows.
        if choice is None or choice == "b":
            return choice
        if choice == "1":
            nxt = _screen_saved()
            if nxt == "b":
                continue
            return nxt
        if choice == "2":
            picked = _pick_create_file()
            if picked == "b":
                continue
            if picked is None:
                return None
            return {"action": "play", "world": picked}
        print(f"unknown: {choice}")


def _screen_new() -> dict | None | str:
    labels = [f"{key:<10} {blurb}" for key, blurb in SEEDS]
    choice = _pick_listed(labels, title="New file")
    if choice is None or choice == "b":
        return choice
    seed = SEEDS[int(choice) - 1][0]
    name = _ask("file name › ")
    if name is None:
        return None
    if not name or name.lower() in ("b", "back"):
        return "b"
    path = new_world_path(WORLDS, name)
    if path is None:
        print("Need a file name.")
        return _screen_new()
    if path.exists():
        yn = _ask(f"{path.name} exists. Open it as a create file? [y/n] ")
        if yn is None:
            return None
        if (yn or "").strip().lower() in ("y", "yes"):
            return {"action": "studio", "world": path}
        return "b"
    return {"action": "new", "world": path, "seed": seed}


def opening_choice() -> dict | None:
    """Top door. None quits. dict is action, world, optional seed."""
    while True:
        choice = _pick_listed(
            [],
            title="Open",
            show_back=False,
            extra=[
                ("1", "create file     open a game you are building"),
                ("2", "play            saved game, or new game from a create file"),
                ("3", "new file        blank world, or a seed"),
            ],
        )
        if choice is None:
            return None
        if choice == "b":
            continue
        if choice == "1":
            nxt = _screen_create()
        elif choice == "2":
            nxt = _screen_play()
        elif choice == "3":
            nxt = _screen_new()
        else:
            print(f"unknown: {choice}")
            continue
        if nxt is None:
            return None
        if nxt == "b":
            continue
        return nxt


def _mode_from(argv: list[str]) -> str | None:
    env_mode = os.environ.get("WBS_MODE", "").strip().lower()
    if env_mode in ("studio", "build", "play", "continue"):
        return "studio" if env_mode == "build" else env_mode
    if "--continue" in argv:
        return "continue"
    if "--play" in argv:
        return "play"
    if "--studio" in argv or "--build" in argv:
        return "studio"
    return None


def _world_from(argv: list[str]) -> Path | None:
    for flag in ("--world", "-w"):
        if flag in argv:
            i = argv.index(flag)
            if i + 1 < len(argv):
                return Path(argv[i + 1])
    return None


def _tui_argv(mode: str, world: Path | None = None) -> list[str]:
    action = {"studio": "studio", "play": "play", "continue": "continue"}[mode]
    path = world if world is not None else (WORLDS / "seed.world.db")
    return [sys.executable, *launch_argv(action, path)]


def _set_console_title() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.kernel32.SetConsoleTitleW(TITLE)
    except Exception:
        pass


def run_console(argv: list[str]) -> int:
    _set_console_title()
    if not SRC.is_dir():
        print(f"world_studio src missing: {SRC}", file=sys.stderr)
        return 1
    mode = _mode_from(argv)
    if mode is not None:
        cmd = _tui_argv(mode, _world_from(argv))
        return _call_studio(cmd)
    while True:
        choice = opening_choice()
        if choice is None:
            return 0
        cmd = [
            sys.executable,
            *launch_argv(
                choice["action"],
                choice["world"],
                choice.get("seed"),
            ),
        ]
        code = _call_studio(cmd)
        if code != 0:
            return code
    return 0


def _call_studio(cmd: list[str]) -> int:
    code = subprocess.call(cmd, cwd=str(WBS), env=_env())
    if code != 0:
        try:
            input(f"exit {code} · enter to close ")
        except (EOFError, KeyboardInterrupt):
            pass
    return code


def _console_python() -> str:
    """ROM Launcher is often pythonw. pythonw never shows the chooser."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        sibling = exe.with_name("python.exe")
        if sibling.is_file():
            return str(sibling)
    return str(exe)


def spawn_console(argv: list[str]) -> int:
    """Open a visible console from a windowless ROM Launcher spawn.

    The launcher starts this script with CREATE_NO_WINDOW and stdout pointed
    at launch.log. A child created with CREATE_NEW_CONSOLE still inherits
    those handles, so the build/play prompt has no window and ``input`` ends
    immediately.

    ShellExecute on python.exe opens a real console (SW_SHOWNORMAL) whose
    stdin is the keyboard. An empty ``start`` title is not used: cmd quoting
    from CreateProcess turned ``""`` into a stuck ``cmd /c``.
    """
    import ctypes

    extra = [a for a in argv if a not in ("--in-console",)]
    py = _console_python()
    os.environ.update(_env())
    params = f'"{SCRIPT}" --in-console'
    if extra:
        params += " " + " ".join(str(a) for a in extra)
    # >32 means the window was opened. 1 is SW_SHOWNORMAL.
    rc = int(ctypes.windll.shell32.ShellExecuteW(None, "open", py, params, str(WBS), 1))
    if rc <= 32:
        print(f"could not open the studio console ({rc})", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if _in_console_requested(argv) or _attached_tty():
        return run_console(argv)
    if sys.platform == "win32":
        return spawn_console(argv)
    return run_console(argv)


if __name__ == "__main__":
    raise SystemExit(main())
