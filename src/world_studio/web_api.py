"""WBS v2 JSON API: read the whole world as data, edit one field at a time.

No schema change. Reads never write (no short-ref minting, no migrate).
Every edit goes through a ``World`` setter or an existing command, and pushes
an undo entry onto the same session stack the ``undo`` verb pops, so the
web card, the command line and the TUI stay one engine.

Phase 2 (text-first play room) reads the same payloads: ``item_card`` is the
look card, ``scene`` already carries ``mentioned`` from ``wordmatch``.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .format import kind_slot
from .ids import digits_from_short_ref, display_name, format_instance_short_ref
from .studio_text import strip_studio_header
from .world import BIN_KINDS, KINDS, World

# State keys the engine owns. Shown on the card, never edited there.
SYSTEM_STATE_PREFIXES = ("short_ref", "portal_", "tdf", "import_", "_")
ART_DIR_SUFFIX = ".art"
COVER_NAMES = ("cover.png", "cover.jpg", "cover.jpeg", "cover.webp")
COVER_SIZE = "960×540"


class ApiError(ValueError):
    """A plain sentence for the page."""


# ── small reads ──────────────────────────────────────────────────────────


def _slot(kind: str | None) -> str:
    from .web_face import web_kind_slot

    return web_kind_slot(kind)


def peek_ref(world: World, inst) -> str:
    """Short ref like ``THG-006-0001`` without minting one (reads never write)."""
    dig = digits_from_short_ref(str((inst.state or {}).get("short_ref") or "").strip())
    if dig is None:
        return ""
    slug = inst.ven_slug or inst.ven_name or "ITEM"
    return format_instance_short_ref(slug, dig, ven_code=inst.ven_code)


def _snippet(text: str | None, n: int = 140) -> str:
    from .wordmatch import plain_prose

    flat = " ".join(plain_prose(text or "").split())
    return flat if len(flat) <= n else flat[: n - 1].rstrip() + "…"


def place_of(world: World, instance_id: str) -> tuple[Any, list[str]]:
    """The place an instance stands in, plus the holders on the way up."""
    pid = world.player_id()
    chain: list[str] = []
    seen: set[str] = set()
    cur = instance_id
    for _ in range(16):
        cont = world.container_of(cur)
        if cont is None:
            return None, chain
        cid, _slot_name = cont
        if cid in seen:
            return None, chain
        seen.add(cid)
        holder = world.get_instance(cid)
        if holder is None:
            return None, chain
        if pid and cid == pid:
            chain.append("carried")
        elif (holder.ven_kind or "") == "place":
            return holder, chain
        else:
            chain.append(display_name(holder.name))
        cur = cid
    return None, chain


def where_text(world: World, inst) -> dict:
    if (inst.ven_kind or "") == "place":
        return {"text": "a place", "place_id": inst.id, "place": display_name(inst.name)}
    place, chain = place_of(world, inst.id)
    bits = [("in " + c if c != "carried" else c) for c in chain]
    if place is not None:
        bits.append(display_name(place.name))
    return {
        "text": " · ".join(bits) if bits else "nowhere",
        "place_id": place.id if place is not None else "",
        "place": display_name(place.name) if place is not None else "",
    }


def _copy_row(world: World, inst) -> dict:
    w = where_text(world, inst)
    return {
        "id": inst.id,
        "ref": peek_ref(world, inst),
        "name": display_name(inst.name),
        "renamed": display_name(inst.name) != display_name(inst.ven_name),
        "where": w["text"],
        "place_id": w["place_id"],
    }


def _ven_brief(world: World, ven_id: str | None) -> dict | None:
    if not ven_id:
        return None
    v = world.get_ven(ven_id)
    if v is None:
        return None
    return {"id": v.id, "code": v.code or "", "name": display_name(v.name), "kind": v.kind,
            "slot": _slot(v.kind)}


def _player_ven_id(world: World) -> str:
    pid = world.player_id()
    if not pid:
        return ""
    inst = world.get_instance(pid)
    return inst.ven_id if inst else ""


# ── VEN table ────────────────────────────────────────────────────────────


def ven_rows(world: World) -> dict:
    """Every prime with its copies nested, for the VEN Table."""
    player = world.player_id()
    player_ven = _player_ven_id(world)
    rows = []
    for v in world.list_vens():
        copies = [c for c in world.list_instances_of_ven(v.id) if c.id != player]
        lore = world.conn.execute(
            "SELECT COUNT(*) FROM lore_revisions WHERE subject_type='ven' AND subject_id=?",
            (v.id,),
        ).fetchone()[0]
        copy_rows = [_copy_row(world, c) for c in copies]
        places = []
        for c in copy_rows:
            label = c["where"].split(" · ")[-1] if c["where"] else ""
            if label and label not in places:
                places.append(label)
        rows.append(
            {
                "id": v.id,
                "code": v.code or "",
                "name": display_name(v.name),
                "kind": v.kind,
                "slot": _slot(v.kind),
                "subtype": v.subtype or "",
                "tags": list(v.tags or []),
                "parent": _ven_brief(world, v.parent_ven_id),
                "desc": _snippet(v.description),
                "copies": copy_rows,
                "where": places,
                "lore": int(lore or 0),
                "you": v.id == player_ven,
            }
        )
    kinds = sorted({r["kind"] for r in rows})
    return {"rows": rows, "kinds": kinds, "all_kinds": list(KINDS)}


# ── detail card ──────────────────────────────────────────────────────────


def _lore_list(world: World, subject_type: str, subject_id: str) -> list[dict]:
    return [
        {"id": r["id"], "title": r["title"] or "Untitled", "when": r["when_label"] or "",
         "snippet": _snippet(r["body"], 90)}
        for r in world.lore_for(subject_type, subject_id)
    ]


def _ven_fields(world: World, v) -> dict:
    parts = [
        {"id": p.part_ven_id, "code": (world.get_ven(p.part_ven_id).code or "") if world.get_ven(p.part_ven_id) else "",
         "name": display_name(p.part_name), "role": p.role, "kind": p.part_kind, "slot": _slot(p.part_kind)}
        for p in world.list_ven_parts(v.id)
    ]
    part_of = world.conn.execute(
        "SELECT DISTINCT whole_ven_id FROM ven_parts WHERE part_ven_id = ?", (v.id,)
    ).fetchall()
    return {
        "id": v.id,
        "code": v.code or "",
        "name": display_name(v.name),
        "kind": v.kind,
        "slot": _slot(v.kind),
        "subtype": v.subtype or "",
        "tags": list(v.tags or []),
        "description": strip_studio_header(v.description or ""),
        "parent": _ven_brief(world, v.parent_ven_id),
        "children": [_ven_brief(world, c.id) for c in world.children_of(v.id)],
        "parts": parts,
        "part_of": [b for b in (_ven_brief(world, r[0]) for r in part_of) if b],
        "lore": _lore_list(world, "ven", v.id),
    }


def item_card(world: World, item_id: str) -> dict:
    """DATBOX-style card for a prime (``ven_…``) or a copy (``inst_…``)."""
    item_id = (item_id or "").strip()
    v = world.get_ven(item_id)
    if v is not None:
        player = world.player_id()
        out = {"type": "ven", **_ven_fields(world, v)}
        out["copies"] = [_copy_row(world, c) for c in world.list_instances_of_ven(v.id) if c.id != player]
        return out
    inst = world.get_instance(item_id)
    if inst is None:
        raise ApiError("That thing is not in this world any more.")
    prime = world.get_ven(inst.ven_id)
    override_name = world.get_name_override(inst.id)
    override_desc = world.get_description_override(inst.id)
    state = []
    for key, value in sorted((inst.state or {}).items()):
        system = key.startswith(SYSTEM_STATE_PREFIXES)
        state.append({"key": key, "value": value if isinstance(value, str) else json.dumps(value, ensure_ascii=False),
                      "json": not isinstance(value, str), "system": system})
    contents = [_copy_row(world, c) | {"kind": c.ven_kind, "slot": _slot(c.ven_kind)} for c in world.contents(inst.id)
                if c.id != world.player_id()]
    w = where_text(world, inst)
    coords = world.coords_of(inst) or {}
    def _layer(raw):
        n = display_name(raw or "").strip()
        if not n or n in {"-", "–", "—", "−"}:
            return ""
        return n
    exits = []
    if (inst.ven_kind or "") == "place":
        for ex in world.exits(inst.id):
            dest = world.get_instance(ex["to_instance_id"])
            exits.append({"label": ex["label"], "type": ex["link_type"], "to": display_name(dest.name) if dest else "",
                          "to_id": dest.id if dest else ""})
    return {
        "type": "instance",
        "id": inst.id,
        "ref": peek_ref(world, inst),
        "name": display_name(inst.name),
        "name_override": override_name is not None and override_name != "",
        "kind": inst.ven_kind,
        "slot": _slot(inst.ven_kind),
        "description": strip_studio_header(inst.description or ""),
        "desc_override": override_desc is not None,
        "where": w["text"],
        "place_id": w["place_id"],
        "realm": _layer(coords.get("realm_name")),
        "timeline": _layer(coords.get("timeline_name")),
        "is_you": inst.id == world.player_id(),
        "state": state,
        "contents": contents,
        "exits": exits,
        "lore": _lore_list(world, "instance", inst.id),
        "prime": {"type": "ven", **_ven_fields(world, prime)} if prime else None,
    }


# ── World Home ───────────────────────────────────────────────────────────


def _count(conn: sqlite3.Connection, sql: str, args: tuple = ()) -> int:
    try:
        row = conn.execute(sql, args).fetchone()
        return int(row[0] or 0) if row else 0
    except sqlite3.Error:
        return 0


def cover_info(author_path: Path | None) -> dict:
    if author_path is None:
        return {"exists": False, "save_as": "", "size": COVER_SIZE}
    art = author_path.with_name(author_path.name + ART_DIR_SUFFIX)
    found = next((art / n for n in COVER_NAMES if (art / n).is_file()), None)
    rel = f"{author_path.parent.name}\\{art.name}\\cover.png"
    return {
        "exists": found is not None,
        "url": "/api/art/cover" if found is not None else "",
        "stamp": int(found.stat().st_mtime) if found is not None else 0,
        "save_as": rel,
        "size": COVER_SIZE,
    }


def cover_file(author_path: Path | None) -> Path | None:
    if author_path is None:
        return None
    art = author_path.with_name(author_path.name + ART_DIR_SUFFIX)
    return next((art / n for n in COVER_NAMES if (art / n).is_file()), None)


def unfinished(world: World, limit: int = 40) -> list[dict]:
    """Gentle to-do list: what has no words, no copies, no paths, no leaves."""
    player = world.player_id()
    player_ven = _player_ven_id(world)
    lost = {world.LOST_DEPT_SLUG}
    out: list[dict] = []

    def add(item_id: str, name: str, kind: str, why: str) -> None:
        out.append({"id": item_id, "name": name, "kind": kind, "slot": _slot(kind), "why": why})

    for v in world.list_vens():
        if v.id == player_ven or v.slug in lost or v.kind in ("realm", "timeline", "ticket"):
            continue
        copies = [c for c in world.list_instances_of_ven(v.id) if c.id != player]
        if not copies:
            add(v.id, display_name(v.name), v.kind, "never placed")
        if not strip_studio_header(v.description or "").strip() and all(
            not strip_studio_header(c.description or "").strip() for c in copies
        ):
            add(v.id, display_name(v.name), v.kind, "no description")
    for row in world.conn.execute(
        "SELECT i.id FROM instances i JOIN vens v ON v.id=i.ven_id WHERE v.kind='place'"
    ).fetchall():
        inst = world.get_instance(row["id"])
        if inst is None or world.is_lost_dept(inst.id):
            continue
        if not world.exits(inst.id) and not world.conn.execute(
            "SELECT 1 FROM links WHERE to_instance_id=? LIMIT 1", (inst.id,)
        ).fetchone():
            add(inst.id, display_name(inst.name), "place", "no paths in or out")
    for row in world.conn.execute(
        "SELECT i.id FROM instances i JOIN vens v ON v.id=i.ven_id WHERE v.kind IN ('folio','book')"
    ).fetchall():
        inst = world.get_instance(row["id"])
        if inst is not None and not world.list_book_pages(inst.id):
            add(inst.id, display_name(inst.name), inst.ven_kind, "no leaves yet")
    order = {"no description": 0, "no paths in or out": 1, "never placed": 2, "no leaves yet": 3}
    # One row per thing: a place prime and its only copy are the same room to a builder.
    merged: dict[str, dict] = {}
    for r in out:
        key = r["id"]
        v = world.get_ven(key)
        if v is not None:
            copies = [c for c in world.list_instances_of_ven(v.id) if c.id != player]
            if len(copies) == 1:
                key = copies[0].id
        row = merged.get(key)
        if row is None:
            merged[key] = dict(r, id=key, whys=[r["why"]])
        elif r["why"] not in row["whys"]:
            row["whys"].append(r["why"])
    rows = list(merged.values())
    for r in rows:
        r["whys"].sort(key=lambda w: order.get(w, 9))
        r["why"] = " · ".join(r["whys"])
        r["_rank"] = order.get(r["whys"][0], 9)
    rows.sort(key=lambda r: (r["_rank"], r["name"].casefold()))
    for r in rows:
        r.pop("_rank", None)
        r.pop("whys", None)
    return rows[:limit]


def world_home(world: World, author_path: Path | None) -> dict:
    from .db import get_meta

    conn = world.conn
    player = world.player_id() or ""
    kinds = {}
    for row in conn.execute(
        "SELECT v.kind, COUNT(*) FROM instances i JOIN vens v ON v.id=i.ven_id WHERE i.id != ? GROUP BY v.kind",
        (player,),
    ).fetchall():
        kinds[row[0]] = int(row[1])
    counts = {
        "primes": _count(conn, "SELECT COUNT(*) FROM vens"),
        "copies": sum(kinds.values()),
        "paths": _count(conn, "SELECT COUNT(*) FROM links"),
        "lore": _count(conn, "SELECT COUNT(*) FROM lore_revisions"),
        "leaves": _count(conn, "SELECT COUNT(*) FROM book_pages"),
        "dialogs": _count(conn, "SELECT COUNT(*) FROM dialogs"),
    }
    by_kind = [{"kind": k, "n": n, "slot": _slot(k)} for k, n in sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0]))]
    loc = world.player_location()
    start = world.resolve_start_place()
    places = []
    for row in conn.execute(
        "SELECT i.id FROM instances i JOIN vens v ON v.id=i.ven_id WHERE v.kind='place' ORDER BY i.created_at"
    ).fetchall():
        inst = world.get_instance(row["id"])
        if inst is None or world.is_lost_dept(inst.id):
            continue
        inside = [c for c in world.contents(inst.id) if c.id != player]
        places.append({
            "id": inst.id, "name": display_name(inst.name), "ref": peek_ref(world, inst),
            "things": len(inside), "paths": len(world.exits(inst.id)),
            "described": bool(strip_studio_header(inst.description or "").strip()),
            "here": bool(loc and loc.id == inst.id),
        })
    recent = []
    try:
        for r in conn.execute(
            "SELECT title, field, note, created_at, subject_id FROM text_revisions ORDER BY created_at DESC LIMIT 6"
        ).fetchall():
            recent.append({"what": r["title"] or r["field"], "note": r["note"] or r["field"], "at": r["created_at"],
                           "id": r["subject_id"]})
    except sqlite3.Error:
        pass
    saved_at = 0.0
    if author_path is not None and author_path.is_file():
        saved_at = author_path.stat().st_mtime
    return {
        "title": (get_meta(conn, "world_name", "") or "").strip() or "World",
        "file": author_path.name if author_path is not None else "",
        "saved_at": saved_at,
        "counts": counts,
        "by_kind": by_kind,
        "here": {"id": loc.id, "name": display_name(loc.name)} if loc else None,
        "start": {"id": start.id, "name": display_name(start.name)} if start else None,
        "places": places,
        "unfinished": unfinished(world),
        "recent": recent,
        "cover": cover_info(author_path),
    }


# ── edits ────────────────────────────────────────────────────────────────


def _tags_from(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value]
    return [t for t in (s.strip() for s in str(value or "").split(",")) if t]


def resolve_prime(world: World, ref: str):
    key = (ref or "").strip()
    if not key:
        return None
    v = world.get_ven(key) or world.find_ven(key)
    if v is None:
        raise ApiError(f"No prime matching {key!r}. Try its code, like THG-006.")
    return v


def _push(world: World, summary: str, fn) -> None:
    world.undo_stack.push(summary, fn)


def edit_item(world: World, item_id: str, field: str, value: Any = None, extra: dict | None = None) -> str:
    """Change one field. Returns a short sentence. ``value=None`` means Remove."""
    if getattr(world, "mode", "studio") == "play":
        raise ApiError("Play is read-only. Open the file in Build to edit.")
    extra = extra or {}
    field = (field or "").strip().lower()
    v = world.get_ven(item_id)
    inst = None if v is not None else world.get_instance(item_id)
    if v is None and inst is None:
        raise ApiError("That thing is not in this world any more.")
    # Prime fields on a copy's card edit its prime (all copies share them).
    prime_fields = {"subtype", "tags", "parent", "part_add", "part_remove", "prime_name", "prime_description"}
    if inst is not None and field in prime_fields:
        v = world.get_ven(inst.ven_id)
        field = {"prime_name": "name", "prime_description": "description"}.get(field, field)
        inst = None
    if v is not None:
        return _edit_ven(world, v, field, value, extra)
    return _edit_instance(world, inst, field, value, extra)


def _edit_ven(world: World, v, field: str, value: Any, extra: dict) -> str:
    name = display_name(v.name)
    if field == "name":
        new = " ".join(str(value or "").split())
        if not new:
            raise ApiError("A prime needs a name.")
        prior = v.name
        world.set_ven_name(v.id, new)
        _push(world, f"card rename {name}", lambda w, vid=v.id, p=prior: w.set_ven_name(vid, p))
        return f"Renamed {name} to {new}."
    if field == "description":
        prior = v.description or ""
        world.set_ven_description(v.id, "" if value is None else str(value))
        _push(world, f"card describe {name}", lambda w, vid=v.id, p=prior: w.set_ven_description(vid, p))
        return f"Cleared the description of {name}." if not value else f"Saved the description of {name}."
    if field == "subtype":
        prior = v.subtype
        now = world.set_ven_subtype(v.id, None if value is None else str(value))
        _push(world, f"card subtype {name}", lambda w, vid=v.id, p=prior: w.set_ven_subtype(vid, p))
        return f"{name} is now {v.kind}/{now}." if now else f"Removed the subtype of {name}."
    if field == "tags":
        prior = list(v.tags or [])
        now = world.set_ven_tags(v.id, [] if value is None else _tags_from(value))
        _push(world, f"card tags {name}", lambda w, vid=v.id, p=prior: w.set_ven_tags(vid, p))
        return f"Tags on {name}: {', '.join(now)}." if now else f"Removed every tag from {name}."
    if field == "parent":
        prior = v.parent_ven_id
        parent = None if value in (None, "") else resolve_prime(world, str(value))
        world.set_parent_ven(v.id, parent.id if parent else None)
        _push(world, f"card parent {name}", lambda w, vid=v.id, p=prior: w.set_parent_ven(vid, p))
        return f"{name} is now a kind of {display_name(parent.name)}." if parent else f"{name} has no parent now."
    if field == "part_add":
        part = resolve_prime(world, str(value or ""))
        role = " ".join(str(extra.get("role") or "part").split()) or "part"
        world.add_ven_part(v.id, part.id, role=role)
        _push(world, f"card part + {part.name}",
              lambda w, a=v.id, b=part.id, r=role: w.remove_ven_part(a, b, role=r))
        return f"{display_name(part.name)} is now a part ({role}) of {name}."
    if field == "part_remove":
        part = resolve_prime(world, str(value or ""))
        role = str(extra.get("role") or "") or None
        had = [p for p in world.list_ven_parts(v.id) if p.part_ven_id == part.id and (role is None or p.role == role)]
        if not had:
            raise ApiError(f"{display_name(part.name)} is not a part of {name}.")
        world.remove_ven_part(v.id, part.id, role=role)

        def undo(w, a=v.id, rows=had):
            for p in rows:
                w.add_ven_part(a, p.part_ven_id, role=p.role, ordinal=p.ordinal, notes=p.notes)

        _push(world, f"card part - {part.name}", undo)
        return f"Removed {display_name(part.name)} from the parts of {name}."
    raise ApiError(f"The card cannot change {field!r} on a prime.")


def _edit_instance(world: World, inst, field: str, value: Any, extra: dict) -> str:
    name = display_name(inst.name)
    if field == "name":
        prior = world.get_name_override(inst.id)
        new = None if value is None else (" ".join(str(value).split()) or None)
        world.set_name_override(inst.id, new)
        _push(world, f"card rename {name}", lambda w, iid=inst.id, p=prior: w.set_name_override(iid, p))
        return f"Renamed {name} to {new}." if new else f"{name} uses its prime's name again ({display_name(inst.ven_name)})."
    if field == "description":
        prior = world.get_description_override(inst.id)
        new = None if value is None else str(value)
        world.set_description(inst.id, new)
        _push(world, f"card describe {name}", lambda w, iid=inst.id, p=prior: w.set_description(iid, p))
        return f"Saved the description of {name}." if new is not None else f"{name} uses its prime's description again."
    if field in ("state_set", "state_remove"):
        key = " ".join(str(extra.get("key") or "").split())
        if not key:
            raise ApiError("Name the state key.")
        if key.startswith(SYSTEM_STATE_PREFIXES):
            raise ApiError(f"{key} belongs to the engine. Use its command instead.")
        prior = dict(inst.state or {})
        state = dict(prior)
        if field == "state_remove" or value is None:
            if key not in state:
                raise ApiError(f"{name} has no {key}.")
            state.pop(key)
            msg = f"Removed {key} from {name}."
        else:
            raw = str(value)
            try:
                parsed = json.loads(raw) if extra.get("json") else raw
            except json.JSONDecodeError:
                parsed = raw
            state[key] = parsed
            msg = f"{name}: {key} = {raw}."
        world.set_instance_state(inst.id, state)
        _push(world, f"card state {key} {name}", lambda w, iid=inst.id, p=prior: w.set_instance_state(iid, p))
        return msg
    raise ApiError(f"The card cannot change {field!r} on a copy.")


def add_prime(
    world: World,
    *,
    kind: str,
    name: str,
    subtype: str = "",
    description: str = "",
    parent: str = "",
    place_here: bool = False,
) -> dict:
    """The VEN Table's add-row line and the Create form. One undo removes it all."""
    from .commands import dispatch

    if getattr(world, "mode", "studio") == "play":
        raise ApiError("Play is read-only. Open the file in Build to add things.")
    nm = " ".join(str(name or "").split())
    if not nm:
        raise ApiError("Give it a name.")
    kd = (kind or "thing").strip().lower() or "thing"
    meta = {"subtype": " ".join(subtype.split()).strip("/")} if (subtype or "").strip() else None
    parent_v = resolve_prime(world, parent) if (parent or "").strip() else None
    ven_id = world.create_ven(nm, kd, description=description or "", meta=meta,
                              parent_ven_id=parent_v.id if parent_v else None)
    v = world.get_ven(ven_id)
    placed = None
    message = f"Made {display_name(v.name)} ({v.code})."
    if place_here:
        before = len(world.undo_stack)
        result = dispatch(world, f"spawn {v.code}")
        copies = world.list_instances_of_ven(ven_id)
        if not copies:
            from .format import plain

            message += " It could not be placed: " + plain(result.message or "").strip()
        else:
            placed = copies[-1]
            # fold spawn's own undo into ours, so one Undo takes back the whole add
            inner = []
            while len(world.undo_stack) > before:
                inner.append(world.undo_stack._items.pop())
            if kd == "place":
                message += " One copy stands free. Link it from a room to reach it."
            else:
                message += " One copy is here."

            def undo_all(w, steps=inner, vid=ven_id):
                for entry in steps:
                    entry.apply(w)
                for c in w.list_instances_of_ven(vid):
                    w.delete_instance(c.id)
                w.delete_ven(vid)

            _push(world, f"add {v.name}", undo_all)
    if placed is None:
        def undo_ven(w, vid=ven_id):
            for c in w.list_instances_of_ven(vid):
                w.delete_instance(c.id)
            w.delete_ven(vid)

        _push(world, f"add {v.name}", undo_ven)
        if not place_here:
            message += " It is in the VEN table; place a copy when you want one in the world."
    return {"id": ven_id, "copy_id": placed.id if placed else "", "message": message}
