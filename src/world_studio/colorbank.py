"""
Viz colorbank — fixed 9 slots (C1–C9; C9 People added in WBS v2), name + hex, world-local overrides.

Studio markup uses **codes** only: ``{c1}text{/}`` / ``{C3}text{/}``.
Slot **names** are labels for humans (godmode view); they do not paint.

Godmode is the only door::

    @godmode view colorbank
    @godmode edit colorbank C1 -> f3f3f3
    @godmode edit colorbank BG -> 0a0a0c
    @godmode edit colorbank LOG -> 121218
    @godmode edit colorbank BAR -> 1a1020
    @godmode edit colorbank CMD -> 000000
    @godmode edit colorbank RAIL -> 101018
    @godmode reset colorbank
    @godmode reset colorbank C2
    @godmode reset colorbank BG

Chrome codes are not studio tokens. ``{bg}`` does not paint.
BG washes the whole TUI. LOG, BAR, CMD, and RAIL override one part.
Unset BG keeps each face color (studio near-black, office blue).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from .db import get_meta, set_meta

META_KEY = "viz_colorbank"

# Studio paint codes (canonical)
CODES: tuple[str, ...] = tuple(f"C{i}" for i in range(1, 10))  # C1..C9

# Factory viz — name is label only; hex is what paints
# Order: White, Gray, Red, Blue, Green, Yellow, Purple, Orange, Rose.
# C9 (People) is new in v2: the web face paints people from it, so they no
# longer share Yellow (C6) with things. A world saved before v2 has no C9
# and simply gets the factory Rose until the author recolors it.
_FACTORY: tuple[tuple[str, str, str], ...] = (
    ("C1", "White", "#f3f3f3"),
    ("C2", "Gray", "#9a9aa3"),
    ("C3", "Red", "#e85d5d"),
    ("C4", "Blue", "#6aa6e8"),
    ("C5", "Green", "#6bcb8a"),
    ("C6", "Yellow", "#e8c84a"),
    ("C7", "Purple", "#b07ce8"),
    ("C8", "Orange", "#e89a4a"),
    ("C9", "Rose", "#e889b5"),
)

# Non-palette style tokens (still allowed in studio; not colorbank slots)
_STYLE_TOKENS: dict[str, str] = {
    "dim": "dim",
    "bright": "bold",  # emphasis, not a bank color
}

# Spoken names in studio text are aliases of bank slots. No private hex.
# ``@god edit colorbank C6`` recolors yellow / gold / warn together.
AUTHOR_COLOR_SLOTS: dict[str, str] = {
    "yellow": "C6",
    "y": "C6",
    "gold": "C6",
    "warn": "C6",
    "red": "C3",
    "r": "C3",
    "err": "C3",
    "green": "C5",
    "g": "C5",
    "ok": "C5",
    "blue": "C4",
    "b": "C4",
    "cyan": "C4",
    "c": "C4",
    "accent": "C4",
    "a": "C4",
    "magenta": "C7",
    "m": "C7",
    "purple": "C7",
    "white": "C1",
    "w": "C1",
    "black": "C2",
    "orange": "C8",
}


def author_slot(name: str) -> str | None:
    """Bank code for a studio color name, or None if *name* is not an alias."""
    return AUTHOR_COLOR_SLOTS.get((name or "").strip().lower())


@dataclass
class ColorSlot:
    code: str  # C1
    name: str  # White
    hex: str  # #f3f3f3

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "name": self.name, "hex": self.hex}

    @staticmethod
    def from_dict(d: dict[str, Any], fallback: "ColorSlot") -> "ColorSlot":
        code = normalize_code(str(d.get("code") or fallback.code)) or fallback.code
        name = str(d.get("name") or fallback.name).strip() or fallback.name
        hx = normalize_hex(str(d.get("hex") or fallback.hex)) or fallback.hex
        return ColorSlot(code=code, name=name, hex=hx)


def factory_bank() -> dict[str, ColorSlot]:
    return {
        code: ColorSlot(code=code, name=name, hex=hx)
        for code, name, hx in _FACTORY
    }


def normalize_code(raw: str) -> str | None:
    """
    Accept C1, c1, 1, 01, C01 → C1 … C9.
    """
    s = (raw or "").strip().upper().replace(" ", "")
    if not s:
        return None
    m = re.fullmatch(r"C0*([1-9])", s)
    if m:
        return f"C{m.group(1)}"
    m2 = re.fullmatch(r"0*([1-9])", s)
    if m2:
        return f"C{m2.group(1)}"
    return None


def normalize_hex(raw: str) -> str | None:
    """
    Accept f3f3f3, #f3f3f3, #abc → #f3f3f3 / #aabbcc.
    """
    s = (raw or "").strip().lower()
    if s.startswith("#"):
        s = s[1:]
    if re.fullmatch(r"[0-9a-f]{3}", s):
        s = "".join(ch * 2 for ch in s)
    if re.fullmatch(r"[0-9a-f]{6}", s):
        return f"#{s}"
    return None


def load_bank(world: Any | None = None) -> dict[str, ColorSlot]:
    bank = factory_bank()
    if world is None:
        return bank
    raw = get_meta(world.conn, META_KEY, "") or ""
    if not raw.strip():
        return bank
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return bank
    if not isinstance(data, dict):
        return bank
    slots = data.get("slots") if "slots" in data else data
    if not isinstance(slots, dict):
        return bank
    for key, val in slots.items():
        code = normalize_code(str(key))
        if not code or code not in bank:
            continue
        if isinstance(val, dict):
            bank[code] = ColorSlot.from_dict(val, bank[code])
        elif isinstance(val, str):
            hx = normalize_hex(val)
            if hx:
                bank[code] = ColorSlot(code=code, name=bank[code].name, hex=hx)
    return bank


def save_bank(world: Any, bank: dict[str, ColorSlot]) -> None:
    slots = {code: bank[code].to_dict() for code in CODES if code in bank}
    slots.update(_chrome_payload(world))
    payload = {"slots": slots}
    set_meta(world.conn, META_KEY, json.dumps(payload, ensure_ascii=False, indent=2))


# TUI chrome. Not studio paint codes — {bg} / {log} do not resolve.
# BG washes every region. LOG, BAR, CMD, and RAIL override one part.
BG_CODE = "BG"
CHROME: tuple[tuple[str, str, str], ...] = (
    ("BG", "Background", "whole screen"),
    ("LOG", "Print-out", "world log"),
    ("BAR", "Top bar", "header"),
    ("CMD", "Command", "input line"),
    ("RAIL", "Side rail", "help or self"),
)
CHROME_CODES: tuple[str, ...] = tuple(code for code, _name, _role in CHROME)
_CHROME_NAMES = {code: name for code, name, _role in CHROME}
_CHROME_ROLES = {code: role for code, _name, role in CHROME}
_CHROME_ALIASES = {
    "BG": "BG",
    "BACKGROUND": "BG",
    "LOG": "LOG",
    "PRINT": "LOG",
    "OUTPUT": "LOG",
    "BAR": "BAR",
    "HEADER": "BAR",
    "TOP": "BAR",
    "CMD": "CMD",
    "COMMAND": "CMD",
    "INPUT": "CMD",
    "PROMPT": "CMD",
    "RAIL": "RAIL",
    "HELP": "RAIL",
    "SIDE": "RAIL",
    "PANE": "RAIL",
}


def normalize_edit_code(raw: str) -> str | None:
    """C1–C9, or a chrome code. Paint tokens stay on normalize_code."""
    s = (raw or "").strip().upper().replace(" ", "")
    if s in _CHROME_ALIASES:
        return _CHROME_ALIASES[s]
    return normalize_code(raw)


def _raw_slots(world: Any | None) -> dict[str, Any]:
    if world is None:
        return {}
    raw = get_meta(world.conn, META_KEY, "") or ""
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    slots = data.get("slots") if "slots" in data else data
    return slots if isinstance(slots, dict) else {}


def load_chrome(world: Any | None, code: str) -> ColorSlot | None:
    """One overridden chrome color, or None to keep the face (or the BG wash)."""
    key = normalize_edit_code(code)
    if key not in CHROME_CODES:
        return None
    val = _raw_slots(world).get(key)
    default_name = _CHROME_NAMES[key]
    if isinstance(val, str):
        hx = normalize_hex(val)
        if hx:
            return ColorSlot(code=key, name=default_name, hex=hx)
        return None
    if not isinstance(val, dict):
        return None
    hx = normalize_hex(str(val.get("hex") or ""))
    if not hx:
        return None
    name = str(val.get("name") or default_name).strip() or default_name
    return ColorSlot(code=key, name=name, hex=hx)


def load_background(world: Any | None) -> ColorSlot | None:
    """Overridden screen wash, or None to keep the face default."""
    return load_chrome(world, BG_CODE)


def _chrome_payload(world: Any | None) -> dict[str, dict[str, str]]:
    payload: dict[str, dict[str, str]] = {}
    for code in CHROME_CODES:
        slot = load_chrome(world, code)
        if slot is not None:
            payload[code] = slot.to_dict()
    return payload


def screen_background(world: Any | None, *, default: str) -> str:
    """Hex for the TUI wash. *default* is the face color when BG is unset."""
    slot = load_background(world)
    return slot.hex if slot is not None else default


def resolve_chrome(
    world: Any | None,
    *,
    field: str,
    log: str,
    bar: str,
    cmd: str,
    rail: str,
) -> dict[str, str]:
    """Hex for each region.

    A set BG washes every region that does not have its own slot.
    Unset BG leaves each region on its face color.
    """
    wash = load_background(world)
    field_hx = wash.hex if wash is not None else field
    inherit = wash.hex if wash is not None else None

    def pick(code: str, face: str) -> str:
        slot = load_chrome(world, code)
        if slot is not None:
            return slot.hex
        return inherit if inherit is not None else face

    return {
        "BG": field_hx,
        "LOG": pick("LOG", log),
        "BAR": pick("BAR", bar),
        "CMD": pick("CMD", cmd),
        "RAIL": pick("RAIL", rail),
    }


_CHROME_WIDGETS: dict[str, tuple[str, ...]] = {
    "BG": ("#body", "Footer"),
    "LOG": ("#log",),
    "BAR": ("#studio-header", "#header-left", "#header-center", "#header-right"),
    "CMD": (
        "#cmd",
        "#self-studio-page-title",
        "#self-studio-body",
        "#self-studio-preview-scroll",
        "#self-studio-preview",
    ),
    "RAIL": (
        "#help-pane",
        "#help-pane-title",
        "#help-pane-scroll",
        "#help-pane-body",
        "#self-pane",
        "#self-title",
        "#self-scroll",
        "#self-body",
        "#self-read",
        "#self-studio",
        "#self-studio-hint",
        "#self-studio-title-row",
    ),
}
_SCROLL_WIDGETS = ("#log", "#help-pane", "#self-scroll", "#help-pane-scroll")


def paint_tui_background(
    app: Any,
    world: Any | None,
    *,
    default: str,
    log: str | None = None,
    bar: str | None = None,
    cmd: str | None = None,
    rail: str | None = None,
) -> str:
    """Paint chrome. *default* is the face field color. Other args are face colors.

    When those are omitted, a set BG still washes the log, bar, command, and rail.
    """
    colors = resolve_chrome(
        world,
        field=default,
        log=log or default,
        bar=bar or default,
        cmd=cmd or default,
        rail=rail or default,
    )
    field_hx = colors["BG"]
    try:
        app.screen.styles.background = field_hx
    except Exception:
        pass
    for code, selectors in _CHROME_WIDGETS.items():
        hx = colors[code]
        for sel in selectors:
            try:
                app.query_one(sel).styles.background = hx
            except Exception:
                pass
    for sel in _SCROLL_WIDGETS:
        try:
            app.query_one(sel).styles.scrollbar_background = field_hx
        except Exception:
            pass
    return field_hx


def set_chrome(
    world: Any,
    code: str,
    *,
    name: str | None = None,
    hex_raw: str | None = None,
) -> ColorSlot:
    key = normalize_edit_code(code)
    if key not in CHROME_CODES:
        raise ValueError(f"bad chrome code {code!r} (use BG, LOG, BAR, CMD, RAIL)")
    current = load_chrome(world, key)
    nm = current.name if current else _CHROME_NAMES[key]
    hx = current.hex if current else ""
    if name is not None:
        nm = name.strip()
        if not nm:
            raise ValueError("name cannot be empty")
        if len(nm) > 32:
            raise ValueError("name too long (max 32)")
    if hex_raw is not None:
        got = normalize_hex(hex_raw)
        if not got:
            raise ValueError(f"bad hex {hex_raw!r} (use f3f3f3 or #f3f3f3)")
        hx = got
    if not hx:
        raise ValueError(
            "set a hex:\n"
            "  @godmode edit colorbank BG -> 0a0a0c\n"
            "  @godmode edit colorbank LOG -> 121218"
        )
    slot = ColorSlot(code=key, name=nm, hex=hx)
    slots = _raw_slots(world)
    slots[key] = slot.to_dict()
    set_meta(
        world.conn,
        META_KEY,
        json.dumps({"slots": slots}, ensure_ascii=False, indent=2),
    )
    return slot


def set_background(
    world: Any, *, name: str | None = None, hex_raw: str | None = None
) -> ColorSlot:
    return set_chrome(world, BG_CODE, name=name, hex_raw=hex_raw)


def clear_chrome(world: Any, code: str) -> None:
    key = normalize_edit_code(code)
    if key not in CHROME_CODES:
        return
    slots = _raw_slots(world)
    slots.pop(key, None)
    slots.pop(key.lower(), None)
    set_meta(
        world.conn,
        META_KEY,
        json.dumps({"slots": slots}, ensure_ascii=False, indent=2),
    )


def clear_background(world: Any) -> None:
    clear_chrome(world, BG_CODE)


def reset_bank(world: Any, code: str | None = None) -> None:
    """Reset one slot, the screen field, or the entire bank to factory."""
    if code is None:
        set_meta(world.conn, META_KEY, json.dumps({"slots": {}}, ensure_ascii=False))
        return
    c = normalize_edit_code(code)
    if c in CHROME_CODES:
        clear_chrome(world, c)
        return
    if not c:
        return
    bank = load_bank(world)
    fac = factory_bank()
    bank[c] = fac[c]
    if all(
        bank[k].name == fac[k].name and bank[k].hex == fac[k].hex for k in CODES
    ):
        chrome = _chrome_payload(world)
        set_meta(
            world.conn,
            META_KEY,
            json.dumps({"slots": chrome}, ensure_ascii=False, indent=2),
        )
    else:
        save_bank(world, bank)


def set_slot_hex(world: Any, code: str, hex_raw: str) -> ColorSlot:
    c = normalize_code(code)
    if not c:
        raise ValueError(f"bad color code {code!r} (use C1–C9)")
    hx = normalize_hex(hex_raw)
    if not hx:
        raise ValueError(f"bad hex {hex_raw!r} (use f3f3f3 or #f3f3f3)")
    bank = load_bank(world)
    bank[c] = ColorSlot(code=c, name=bank[c].name, hex=hx)
    save_bank(world, bank)
    return bank[c]


def set_slot_name(world: Any, code: str, name: str) -> ColorSlot:
    c = normalize_code(code)
    if not c:
        raise ValueError(f"bad color code {code!r} (use C1–C9)")
    nm = (name or "").strip()
    if not nm:
        raise ValueError("name cannot be empty")
    if len(nm) > 32:
        raise ValueError("name too long (max 32)")
    bank = load_bank(world)
    bank[c] = ColorSlot(code=c, name=nm, hex=bank[c].hex)
    save_bank(world, bank)
    return bank[c]


def set_slot(world: Any, code: str, *, name: str | None = None, hex_raw: str | None = None) -> ColorSlot:
    c = normalize_edit_code(code)
    if c in CHROME_CODES:
        return set_chrome(world, c, name=name, hex_raw=hex_raw)
    if not c:
        raise ValueError(f"bad color code {code!r} (use C1–C9, BG, LOG, BAR, CMD, RAIL)")
    bank = load_bank(world)
    nm = bank[c].name
    hx = bank[c].hex
    if name is not None:
        nm = name.strip()
        if not nm:
            raise ValueError("name cannot be empty")
        if len(nm) > 32:
            raise ValueError("name too long (max 32)")
    if hex_raw is not None:
        got = normalize_hex(hex_raw)
        if not got:
            raise ValueError(f"bad hex {hex_raw!r}")
        hx = got
    bank[c] = ColorSlot(code=c, name=nm, hex=hx)
    save_bank(world, bank)
    return bank[c]


def resolve_token(name: str, world: Any | None = None) -> str | None:
    """
    Map studio color token → Rich color string.

    Bank codes: c1, C1, C01 → slot hex.
    Style tokens: dim, bright.
    Names are NOT paint keys (labels only).
    """
    raw = (name or "").strip()
    if not raw:
        return None
    low = raw.lower()
    if low in _STYLE_TOKENS:
        return _STYLE_TOKENS[low]
    code = normalize_code(raw)
    if code:
        bank = load_bank(world)
        slot = bank.get(code)
        if slot:
            return slot.hex
    return None


def paint_rich(name: str, world: Any | None = None) -> str | None:
    """Rich token for a studio paint name.

    ``dim`` and ``bright`` stay style words. A code (``C1``) or a spoken
    name (``yellow``) resolves to that slot's hex on *world*'s bank.
    """
    raw = (name or "").strip()
    if not raw:
        return None
    low = raw.lower()
    if low in _STYLE_TOKENS:
        return _STYLE_TOKENS[low]
    code = normalize_code(raw) or author_slot(raw)
    if not code:
        return None
    slot = load_bank(world).get(code)
    return slot.hex if slot else None


def view_face(world: Any | None = None) -> str:
    """Player-facing colorbank table."""
    bank = load_bank(world)
    fac = factory_bank()
    lines = [
        "COLORBANK  (viz)  — studio uses codes: {c1}…{/} … {c8}…{/}",
        "",
        f"  {'CODE':<6} {'NAME':<16} {'HEX':<10}  note",
        f"  {'----':<6} {'----':<16} {'---':<10}",
    ]
    for code in CODES:
        s = bank[code]
        f = fac[code]
        note = ""
        if s.hex != f.hex or s.name != f.name:
            note = "*"
        # show swatch as rich if possible
        lines.append(
            f"  {code:<6} {s.name:<16} {s.hex:<10}  {note}"
            f"  [{s.hex}]████[/{s.hex}]"
        )
    lines.append("")
    lines.append("  * = changed from factory")
    lines.append("")
    lines.append("  CHROME  (not a {token} — TUI backgrounds)")
    lines.append("  BG washes the whole screen. The others override one part.")
    for code, label, role in CHROME:
        slot = load_chrome(world, code)
        if slot is None:
            shown = "(face / BG)" if code != BG_CODE else "(face default)"
            lines.append(f"  {code:<6} {label:<16} {'—':<10}  {shown}  {role}")
        else:
            lines.append(
                f"  {code:<6} {slot.name:<16} {slot.hex:<10}  *"
                f"  [{slot.hex}]████[/{slot.hex}]  {role}"
            )
    lines.append("  @godmode edit colorbank BG -> 0a0a0c")
    lines.append("  @godmode edit colorbank LOG -> 121218")
    lines.append("  @godmode edit colorbank BAR -> 1a1020")
    lines.append("  @godmode edit colorbank CMD -> 000000")
    lines.append("  @godmode edit colorbank RAIL -> 101018")
    lines.append("  @godmode edit colorbank C1 -> f3f3f3")
    lines.append("  @godmode edit colorbank C1 name Soft White")
    lines.append("  @godmode edit colorbank C3 Orange Crush -> ff8800")
    lines.append("  @godmode reset colorbank")
    return "\n".join(lines)


def parse_edit_args(rest: str) -> tuple[str, str | None, str | None]:
    """
    Parse after ``edit colorbank``:

      C1 -> f3f3f3
      C1 name Soft White
      C1 Soft White -> f3f3f3
      C1 as Soft White

    Returns (code, name|None, hex|None).
    """
    s = (rest or "").strip()
    if not s:
        raise ValueError("edit colorbank needs a code (C1–C9, BG, LOG, BAR, CMD, RAIL)")

    # C1 -> hex   or  C1 name -> hex
    arrow = re.split(r"\s*->\s*", s, maxsplit=1)
    if len(arrow) == 2:
        left, hx = arrow[0].strip(), arrow[1].strip()
        parts = left.split(None, 1)
        code = parts[0]
        name = None
        if len(parts) > 1:
            tail = parts[1].strip()
            low = tail.lower()
            if low.startswith("name "):
                name = tail[5:].strip()
            elif low.startswith("as "):
                name = tail[3:].strip()
            else:
                name = tail
        return code, name or None, hx

    parts = s.split(None, 2)
    code = parts[0]
    if len(parts) == 1:
        raise ValueError(
            "set hex and/or name:\n"
            "  @godmode edit colorbank C1 -> f3f3f3\n"
            "  @godmode edit colorbank C1 name Soft White"
        )
    if parts[1].lower() in ("name", "as"):
        if len(parts) < 3:
            raise ValueError("name cannot be empty")
        return code, parts[2], None
    # C1 Soft White (name only, no arrow)
    return code, " ".join(parts[1:]), None
