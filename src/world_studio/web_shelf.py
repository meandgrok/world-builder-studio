"""File screen for the browser face.

The page chooses the world. The terminal no longer has to.
"""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

from .db import connect, get_meta, init_schema, migrate_schema
from .play_mode import open_play_world, world_save_dir
from .seed import SEED_FLAVORS, seed_world
from .world import World

# Same door as the deck-host opening screen. Blank is the unfurnished file.
SEEDS: tuple[tuple[str, str], ...] = (
    ("empty", "blank world"),
    ("bootstrap", "bare"),
    ("void", "void"),
    ("story", "story spine"),
    ("classic", "classic rooms"),
    ("tavern", "tavern"),
    ("office", "office"),
)


def file_name(raw: str) -> str:
    """``lane`` or ``lane.world.db`` → ``lane.world.db``. No paths."""
    name = (raw or "").strip().strip('"').strip("'")
    if not name:
        raise ValueError("Type a name for the new world file.")
    if any(c in name for c in "\\/:"):
        raise ValueError("Use a file name, not a path.")
    if name.endswith(".world.db"):
        stem = name[: -len(".world.db")]
    else:
        stem = name
    safe = "".join(c if c.isalnum() or c in "-_ " else "_" for c in stem)
    safe = "_".join(part for part in safe.replace(" ", "_").split("_") if part)
    if not safe or safe in (".", ".."):
        raise ValueError("Name the file with letters, numbers, or dashes.")
    return f"{safe}.world.db"


_SQLITE_MAGIC = b"SQLite format 3\x00"
_SIDE_FILES = ("-journal", "-wal", "-shm")


def is_world_file(path: Path) -> bool:
    """A world is any SQLite file with a vens table, whatever its name ends in.

    Bloom and BSG_Offices have no ``.world.db`` suffix. The shelf reads the
    header bytes instead of the suffix, so they show up without renaming.
    """
    if not path.is_file() or path.name.startswith("."):
        return False
    if path.name.endswith(_SIDE_FILES):
        return False
    try:
        with path.open("rb") as fh:
            if fh.read(16) != _SQLITE_MAGIC:
                return False
    except OSError:
        return False
    try:
        conn = _read_only(path)
        try:
            row = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='vens'"
            ).fetchone()
        finally:
            conn.close()
    except sqlite3.Error:
        return False
    return row is not None


def _read_only(path: Path) -> sqlite3.Connection:
    """Open without any chance of writing (no schema migrate, no journal)."""
    uri = path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


_PEOPLE = ("person",)
_THINGS = ("thing", "bin", "container", "folio", "book", "symbol")


def file_counts(path: Path) -> dict:
    """Title and counts for one file card. Read-only; never migrates."""
    out = {"title": "", "places": 0, "people": 0, "things": 0, "primes": 0,
           "copies": 0, "paths": 0, "lore": 0, "leaves": 0}
    try:
        conn = _read_only(path)
    except sqlite3.Error:
        return out
    try:
        def one(sql: str, args: tuple = ()) -> int:
            try:
                row = conn.execute(sql, args).fetchone()
                return int(row[0] or 0) if row else 0
            except sqlite3.Error:
                return 0

        try:
            out["title"] = str(get_meta(conn, "world_name", "") or "").strip()
        except sqlite3.Error:
            out["title"] = ""
        try:
            player = get_meta(conn, "player_instance_id", "") or ""
        except sqlite3.Error:
            player = ""
        by_kind = "SELECT COUNT(*) FROM instances i JOIN vens v ON v.id = i.ven_id WHERE v.kind IN ({}) AND i.id != ?"
        out["places"] = one(by_kind.format("'place'"), (player,))
        out["people"] = one(by_kind.format(",".join(f"'{k}'" for k in _PEOPLE)), (player,))
        out["things"] = one(by_kind.format(",".join(f"'{k}'" for k in _THINGS)), (player,))
        out["primes"] = one("SELECT COUNT(*) FROM vens")
        out["copies"] = one("SELECT COUNT(*) FROM instances WHERE id != ?", (player,))
        out["paths"] = one("SELECT COUNT(*) FROM links")
        out["lore"] = one("SELECT COUNT(*) FROM lore_revisions")
        out["leaves"] = one("SELECT COUNT(*) FROM book_pages")
    finally:
        conn.close()
    return out


def _last_saved(path: Path) -> float:
    stamps = [path.stat().st_mtime]
    for side in ("-wal", "-journal"):
        extra = path.with_name(path.name + side)
        if extra.is_file():
            stamps.append(extra.stat().st_mtime)
    return max(stamps)


def list_files(library: Path) -> list[dict]:
    """Every world file in *library*: title, file name, counts, last saved."""
    library.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in sorted(library.iterdir(), key=lambda p: p.name.casefold()):
        if not is_world_file(path):
            continue
        info = file_counts(path)
        save = world_save_dir(path, create=False) / "current.play.db"
        rows.append(
            {
                "name": path.name,
                "title": info.pop("title"),
                "save": save.is_file(),
                "saved_at": _last_saved(path),
                "counts": info,
                "suffix": path.name.endswith(".world.db"),
            }
        )
    seen: dict[str, int] = {}
    for row in rows:
        key = (row["title"] or "").casefold()
        seen[key] = seen.get(key, 0) + 1
    for row in rows:
        row["same_title"] = bool(row["title"]) and seen[(row["title"] or "").casefold()] > 1
    return rows


def shelf_payload(library: Path, *, open_file: str = "") -> dict:
    return {
        "folder": library.name or str(library),
        "seeds": [{"id": sid, "label": label} for sid, label in SEEDS],
        "files": list_files(library),
        "open": bool(open_file),
        "file": open_file,
    }


def create_file(
    library: Path,
    raw_name: str,
    *,
    seed: str = "empty",
    template: str = "",
) -> Path:
    """New author file in *library*. A template is a copy of another file there."""
    library.mkdir(parents=True, exist_ok=True)
    dest = library / file_name(raw_name)
    if dest.exists():
        raise ValueError(f"{dest.name} is already in {library.name}.")
    src_name = (template or "").strip()
    title = world_title(raw_name)
    if src_name:
        src = _file_in_library(library, src_name)
        shutil.copy2(src, dest)
        _set_title(dest, title)
        return dest
    flavor = (seed or "empty").strip().lower()
    if flavor not in SEED_FLAVORS:
        raise ValueError(f"Unknown seed {flavor!r}.")
    conn = connect(dest)
    try:
        seed_world(conn, flavor=flavor)
    except Exception:
        conn.close()
        dest.unlink(missing_ok=True)
        raise
    conn.close()
    _set_title(dest, title)
    return dest


def world_title(raw_name: str) -> str:
    """The name the user typed, as the world's title (``stranger-test`` stays ``stranger-test``)."""
    name = " ".join((raw_name or "").strip().strip('"').strip("'").split())
    if name.endswith(".world.db"):
        name = name[: -len(".world.db")]
    return name or "Untitled World"


def _set_title(path: Path, title: str) -> None:
    from .db import set_meta

    conn = connect(path)
    try:
        set_meta(conn, "world_name", title)
        conn.commit()
    finally:
        conn.close()


def open_author(path: Path) -> World:
    conn = connect(path)
    init_schema(conn)
    migrate_schema(conn)
    world = World(conn)
    world.mode = "studio"
    return world


def open_session(
    library: Path,
    raw_name: str,
    mode: str,
    *,
    continue_play: bool = False,
) -> tuple[World, Path, Path]:
    """
    Open one library file.

    Returns ``(world, db_path, author_path)``. Play's db_path is the copy
    under the save folder. The author file is what the load screen names.
    """
    author = _file_in_library(library, raw_name)
    kind = (mode or "studio").strip().lower()
    if kind == "play":
        world, play_path = open_play_world(author, new_game=not continue_play)
        return world, play_path, author
    if kind in ("studio", "builder"):
        return open_author(author), author, author
    raise ValueError("Open as builder or play.")


def _file_in_library(library: Path, raw_name: str) -> Path:
    raw = (raw_name or "").strip()
    exact = raw and not any(c in raw for c in "\\/:") and (library / raw).is_file()
    if exact:
        # Files on the shelf by their real name, like Bloom (no .world.db).
        name = raw
    else:
        name = file_name(raw) if not raw.endswith(".world.db") else Path(raw).name
    if name != Path(name).name or name in ("", ".", ".."):
        raise ValueError("Use a file in this folder.")
    path = (library / name).resolve()
    library_root = library.resolve()
    if path.parent != library_root:
        raise ValueError("Use a file in this folder.")
    if not path.is_file():
        raise ValueError(f"No file {name}.")
    if exact and not is_world_file(path):
        raise ValueError(f"{name} is not a world file.")
    return path
