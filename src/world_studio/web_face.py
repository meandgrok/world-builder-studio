"""Browser face payloads: a scene the page lays out, paint from the viz bank.

Verbs still go through ``dispatch``. The page is a skin.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

from . import PRODUCT_NAME
from .colorbank import CODES, author_slot, load_bank, normalize_hex, resolve_chrome
from .studio_text import strip_studio_header
from .db import get_meta
from .commands import dispatch, typed_create
from .format import kind_slot, link_type_slot, plain
from .ids import display_name
from .status import situation
from .web_html import body_html
from .world import BIN_KINDS, World

# Unset chrome keeps this face. These match the studio TUI constants in cli.py.
FACE_BG = "#0a0a0c"
FACE_LOG = "#0e0e12"
FACE_BAR = "#121218"
FACE_CMD = "#0c0c10"
FACE_RAIL = "#121218"

# v2: chrome the world leaves unset follows the DEX skin (dsc-load.js), so
# DeckHost and Surface mindset skins finally show through. Last wins:
# skin tokens → v2 stylesheet → world bank.
DEX_CHROME = {
    "bg": "var(--dex-paper)",
    "log": "var(--dex-well)",
    "bar": "var(--dex-cap-bg)",
    "cmd": "var(--dex-strip)",
    "rail": "var(--dex-panel-hi)",
}
# DEX_DARK paper: what the -ink variants are measured against when the world
# has no BG. The page re-measures against the live skin (light skins).
DEX_DARK_PAPER = "#12151e"
INK_RATIO = 4.5

# People get their own slot in the web face (C9), apart from things on C6.
PERSON_SLOT = "c9"


def web_kind_slot(kind: str | None) -> str:
    """Viz slot class the web face paints a kind with."""
    if (kind or "").strip().lower() == "person":
        return PERSON_SLOT
    return kind_slot(kind or "").lower()


def _rgb(hx: str) -> tuple[int, int, int]:
    h = hx.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _lum(hx: str) -> float:
    def ch(v: int) -> float:
        c = v / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _rgb(hx)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def ink_hex(fg: str, bg: str, ratio: float = INK_RATIO) -> str:
    """*fg* nudged toward white (dark bg) or black (light bg) until it reads on *bg*."""
    fg_n, bg_n = normalize_hex(fg), normalize_hex(bg)
    if not fg_n or not bg_n:
        return fg
    if contrast(fg_n, bg_n) >= ratio:
        return fg_n
    target = (255, 255, 255) if _lum(bg_n) < 0.18 else (0, 0, 0)
    r, g, b = _rgb(fg_n)
    out = fg_n
    for step in range(1, 21):
        t = step / 20
        mix = tuple(round(c + (tc - c) * t) for c, tc in zip((r, g, b), target))
        out = "#{:02x}{:02x}{:02x}".format(*mix)
        if contrast(out, bg_n) >= ratio:
            break
    return out


def viz_css_vars(world: World | None) -> dict[str, str]:
    """Everything the v2 page paints from, as CSS variables (``--key: value``).

    * ``c1``…``c9``: the world bank, exact author hex (swatches, dots, glows).
    * ``c1-ink``…``c9-ink``: the same slot nudged to 4.5:1 for text.
    * ``bg log bar cmd rail``: world chrome when the world sets it, else the DEX skin.
    * ``w-bg`` …: present only when the world sets that region.
    """
    from .colorbank import load_chrome

    bank = load_bank(world)
    out: dict[str, str] = {code.lower(): bank[code].hex for code in CODES if code in bank}
    wash = load_chrome(world, "BG")
    chrome = resolve_chrome(
        world, field=FACE_BG, log=FACE_LOG, bar=FACE_BAR, cmd=FACE_CMD, rail=FACE_RAIL
    )
    for key, code in (("bg", "BG"), ("log", "LOG"), ("bar", "BAR"), ("cmd", "CMD"), ("rail", "RAIL")):
        own = load_chrome(world, code)
        if own is not None or wash is not None:
            out[key] = chrome[code]
            out["w-" + key] = chrome[code]
        else:
            out[key] = DEX_CHROME[key]
    paper = wash.hex if wash is not None else DEX_DARK_PAPER
    for code in CODES:
        if code in bank:
            out[code.lower() + "-ink"] = ink_hex(bank[code].hex, paper)
    out["ink-against"] = paper
    out["world-bg"] = "1" if wash is not None else "0"
    return out


def viz_vars(world: World | None) -> dict[str, str]:
    """CSS variables for the open world. Content colors are C1–C9 only."""
    chrome = resolve_chrome(
        world,
        field=FACE_BG,
        log=FACE_LOG,
        bar=FACE_BAR,
        cmd=FACE_CMD,
        rail=FACE_RAIL,
    )
    bank = load_bank(world)
    out = {code.lower(): bank[code].hex for code in CODES if code in bank}
    out.update(
        {
            "bg": chrome["BG"],
            "log": chrome["LOG"],
            "bar": chrome["BAR"],
            "cmd": chrome["CMD"],
            "rail": chrome["RAIL"],
        }
    )
    return out


def scene(world: World) -> dict:
    """Where the player is, as data. The page renders this; it does not parse the log."""
    sit = situation(world)
    loc = world.player_location()
    inv = []
    if world.player_id():
        for it in world.inventory():
            inv.append(_held(world, it))
    base = {
        "title": (get_meta(world.conn, "world_name", "") or "").strip(),
        "who": sit.who,
        "who_slot": web_kind_slot("person"),
        "mode": (getattr(world, "mode", None) or "studio"),
        "place": None,
        "here": [],
        "bins": [],
        "exits": [],
        "inventory": inv,
    }
    if loc is None:
        return base
    pid = world.player_id()
    kids = [c for c in world.contents(loc.id) if c.id != pid]
    here = []
    bins = []
    for child in kids:
        card = _card_tree(world, child, carrying=False)
        if (child.ven_kind or "").lower() in BIN_KINDS:
            bins.append(card)
        else:
            here.append(card)
    exits = []
    for ex in world.exits(loc.id):
        label = str(ex["label"] or "").strip() or "?"
        dest = world.get_instance(ex["to_instance_id"])
        exits.append(
            {
                "label": label,
                "link_type": str(ex["link_type"] or "spatial"),
                "dest": display_name(dest.name) if dest else "",
                "dest_slot": kind_slot(dest.ven_kind if dest else "place").lower(),
                "slot": link_type_slot(str(ex["link_type"] or "spatial")).lower(),
                "line": f"go {label}",
            }
        )
    room_html = _mark_mentions(world, loc, here, bins)
    base.update(
        {
            "place": {
                "name": sit.place,
                "id": loc.id,
                "slot": kind_slot("place").lower(),
                "realm": sit.realm,
                "timeline": sit.timeline,
                "coords": sit.coords,
                "html": room_html,
                "source": strip_studio_header(loc.description or ""),
                "lore": _lore_pages(world, loc.id),
            },
            "here": here,
            "bins": bins,
            "exits": exits,
        }
    )
    return base


def room_candidates(cards: list[dict]) -> list:
    """Scene cards → wordmatch candidates (name, prime, subtype, tags, paint slot)."""
    from .wordmatch import Candidate

    return [
        Candidate(
            ref=c["ref"],
            name=c["name"],
            prime_name=c.get("prime", ""),
            subtype=c.get("subtype", "") or "",
            tags=tuple(c.get("tags") or ()),
            id=c.get("id", ""),
            slot=c.get("slot", "c6") or "c6",
            kind=c.get("kind", ""),
        )
        for c in cards
    ]


def _mark_mentions(world: World, loc, here: list[dict], bins: list[dict]) -> str:
    """Link the room prose to the things in the room and flag each card it names.

    Linking happens at render time (``wordmatch.link_html``); the stored
    description is never rewritten. Returns the linked room HTML.
    """
    from .wordmatch import link_html

    cards = _flatten_cards(list(here) + list(bins))
    things = room_candidates(cards)
    linked, hit = link_html(body_html(loc.description, world), things, display_name(loc.name))
    for c in cards:
        c["mentioned"] = c["ref"] in hit
    return linked


def book_view(world: World, book_id: str) -> dict | None:
    inst = world.get_instance(book_id)
    if inst is None:
        return None
    pages = []
    for row in world.list_book_pages(book_id):
        pages.append(
            {
                "position": row["position"],
                "title": row["title"] or "",
                "html": body_html(row["body"] or "", world),
            }
        )
    return {
        "name": display_name(inst.name),
        "pages": pages,
    }


_CLICK = re.compile(r"^@click=app\.look_at\('((?:\\.|[^'])*)'\)$")


def _slot_for_token(token: str, hex_to_slot: dict[str, str]) -> str | None:
    """Viz slot for a Rich color token, or None when the token is not a color."""
    low = (token or "").strip().lower()
    if low.startswith("bright_"):
        low = low[len("bright_") :]
    hx = normalize_hex(low)
    if hx:
        return hex_to_slot.get(hx)
    slot = author_slot(low)
    return slot.lower() if slot else None


def _open_markup(tag: str, hex_to_slot: dict[str, str]) -> tuple[str, str]:
    """Opening and closing HTML for one Rich tag. Unknown tags stay transparent."""
    click = _CLICK.match(tag.strip())
    if click:
        ref = click.group(1).replace("\\\\", "\\").replace("\\'", "'")
        line = html.escape(f"look at {ref}", quote=True)
        return (
            f'<button type="button" class="textlink" data-line="{line}">',
            "</button>",
        )
    classes: list[str] = []
    for token in tag.split():
        low = token.lower()
        if low in ("bold", "b"):
            classes.append("bold")
        elif low in ("dim", "italic", "i", "underline", "u"):
            classes.append("italic" if low == "i" else low)
        else:
            slot = _slot_for_token(token, hex_to_slot)
            if slot and "paint" not in classes:
                classes.extend(("paint", slot))
    if not classes:
        return "", ""
    seen: list[str] = []
    for name in classes:
        if name not in seen:
            seen.append(name)
    return f'<span class="{" ".join(seen)}">', "</span>"


def log_html(markup: str, world: World | None) -> str:
    """Rich reply → HTML. Kind hexes become viz slot classes, so the log follows the bank."""
    hex_to_slot = {
        slot.hex.lower(): slot.code.lower() for slot in load_bank(world).values()
    }
    text = markup or ""
    out: list[str] = []
    stack: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "\\" and i + 1 < n:
            out.append(html.escape(text[i + 1]))
            i += 2
            continue
        if text[i] == "[":
            end = text.find("]", i + 1)
            if end < 0:
                out.append(html.escape(text[i:]))
                break
            tag = text[i + 1 : end]
            i = end + 1
            if tag.startswith("/"):
                if stack:
                    out.append(stack.pop())
                continue
            opened, closed = _open_markup(tag, hex_to_slot)
            out.append(opened)
            stack.append(closed)
            continue
        j = i
        while j < n and text[j] not in "\\[":
            j += 1
        out.append(html.escape(text[i:j]))
        i = j
    while stack:
        out.append(stack.pop())
    return "".join(out)


def message_tone(markup: str) -> str:
    """Coarse tone for the log, from the Rich reply the terminal already uses."""
    if "[red]" in markup:
        return "err"
    if "[green]" in markup:
        return "ok"
    return "plain"


def turn(world: World, line: str) -> dict:
    """Run one verb and return the reply plus a fresh scene."""
    result = typed_create(world, line) or dispatch(world, line)
    book = book_view(world, result.open_book_id) if result.open_book_id else None
    return {
        "ok": bool(result.ok),
        "quit": bool(result.quit),
        "clear_log": bool(result.clear_log),
        "line": line,
        "message": plain(result.message or ""),
        "html": log_html(result.message or "", world),
        "tone": message_tone(result.message or ""),
        "book": book,
        "scene": scene(world),
        "viz": viz_css_vars(world),
    }


def state_payload(world: World, world_path: Path | None = None) -> dict:
    return {
        "product": PRODUCT_NAME,
        "file": world_path.name if world_path is not None else "",
        "scene": scene(world),
        "viz": viz_css_vars(world),
    }


def _flatten_cards(cards: list[dict]) -> list[dict]:
    out: list[dict] = []
    for card in cards:
        out.append(card)
        out.extend(_flatten_cards(card.get("items") or []))
    return out


def _held(world: World, inst) -> dict:
    """A carried thing. Nested contents stay on the card."""
    return _card_tree(world, inst, carrying=True)


def _card_tree(world: World, inst, *, carrying: bool, inside=None, _seen: set | None = None) -> dict:
    """Card plus every layer of contents, Take wired to the real holder."""
    seen = set(_seen or ())
    card = _card(world, inst, carrying=carrying, inside=inside)
    if inst.id in seen:
        return card
    seen.add(inst.id)
    kids = [c for c in world.contents(inst.id) if c.id not in seen]
    if kids:
        card["items"] = [
            _card_tree(world, inner, carrying=False, inside=inst, _seen=seen)
            for inner in kids
        ]
    return card


def _is_container_card(world: World, inst, kind: str) -> bool:
    low = (kind or "").lower()
    if low in ("folio", "book", "place", "person", "sense", "realm", "timeline"):
        return False
    if low in BIN_KINDS:
        return True
    return bool(world.contents(inst.id))


def _card(world: World, inst, *, carrying: bool, inside=None) -> dict:
    ref = world.short_ref_of(inst.id)
    name = display_name(inst.name)
    kind = inst.ven_kind or ""
    actions: list[dict[str, str]] = [{"label": "Look", "line": f"examine {ref}"}]
    ven = world.get_ven(inst.ven_id) if getattr(inst, "ven_id", None) else None
    low = kind.lower()
    if low == "person":
        actions.append({"label": "Talk", "line": f"talk {name}"})
    if low in ("folio", "book"):
        actions.append({"label": "Read", "line": f"folio open {ref}"})
    elif _is_container_card(world, inst, kind):
        actions.append({"label": "Open", "line": f"open {ref}"})
    if carrying:
        actions.append({"label": "Drop", "line": f"drop {ref}"})
    elif inside is not None and world.takeable(inst):
        holder = world.short_ref_of(inside.id)
        actions.append({"label": "Take", "line": f"take {ref} from {holder}"})
    elif world.takeable(inst):
        actions.append({"label": "Take", "line": f"take {ref}"})
    return {
        "name": name,
        "ref": ref,
        "kind": kind,
        "slot": web_kind_slot(kind),
        "id": inst.id,
        "ven_code": inst.ven_code or "",
        "prime": display_name(inst.ven_name),
        "subtype": (inst.ven_subtype or (ven.subtype if ven else "") or ""),
        "tags": list(ven.tags) if ven else [],
        "source": strip_studio_header(inst.description or ""),
        "lore": _lore_pages(world, inst.id),
        "actions": actions,
    }


def _lore_pages(world: World, subject_id: str) -> list[dict[str, str]]:
    """Lore already written on one thing, oldest first, as editable source."""
    pages = []
    for row in world.lore_for("instance", subject_id):
        pages.append(
            {
                "id": row["id"],
                "title": row["title"] or "",
                "source": strip_studio_header(row["body"] or ""),
            }
        )
    return pages
