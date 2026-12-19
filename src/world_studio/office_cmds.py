"""Office verbs ported from DOS: print ticket, import roadmap, destroy/nuke."""

from __future__ import annotations

from .commands import _resolve_book_here, _resolve_instance_target, _resolve_one
from . import format as fmt
from .argflags import parse_named_flags
from .ids import display_name, parse_tdf_code
from .world import InstanceView, World, format_kind_label

_PRINT_TICKET_FLAG_ALIASES: dict[str, str] = {
    "t": "subtype",
    "subtype": "subtype",
    "type": "subtype",
    "k": "kind",
    "kind": "kind",
    "n": "name",
    "name": "name",
    "title": "name",
    "d": "desc",
    "desc": "desc",
    "description": "desc",
    "body": "desc",
    "b": "desc",
}

def _import_usage() -> str:
    return (
        "Import a Confluence date list as a product on the floor:\n"
        "  import roadmap <<studio\n"
        "    Title  = product code + name   e.g. 27BG-111 - The Castaway\n"
        "    Body   = date lines            e.g. Nov 17, 2025 - Dec 15, 2025: Design Phase\n"
        "  import roadmap from <folio> [leaf n]\n"
        "    Use that leaf's title + body (same meaning as studio fields)\n"
        "Spawns: product bin → Production Dates → tickets.  "
        "Put into quarter/month yourself.\n"
        "Alias: roadmap import <<studio"
    )


def _import_cmd(world: World, arg: str) -> str:
    """import roadmap … — Confluence date list → floor product + tickets."""
    raw = (arg or "").strip()
    low = raw.lower()
    # `import roadmap …`  → arg is "roadmap …"
    # `roadmap import …`  → dispatch rewrites to "roadmap import …"
    if low.startswith("roadmap "):
        after = raw[len("roadmap ") :].strip()
        alow = after.lower()
        if alow.startswith("import"):
            # roadmap import [from …]
            return _import_roadmap(world, after[len("import") :].strip())
        # import roadmap [from …]
        return _import_roadmap(world, after)
    if low == "roadmap":
        return fmt.hint(_import_usage())
    if not raw or low in ("help", "?"):
        return fmt.hint(_import_usage())
    return fmt.err("Unknown import target.\n" + _import_usage())


def _import_roadmap(world: World, arg: str) -> str:
    from .roadmap_import import materialize_roadmap_on_floor
    from .studio_text import strip_studio_header

    rest = (arg or "").strip()
    low = rest.lower()
    if not rest or low in ("help", "?"):
        return fmt.hint(_import_usage())

    # import roadmap from <folio> [n]
    if low.startswith("from "):
        spec = rest[5:].strip()
        if not spec:
            return fmt.err("import roadmap from <folio> [leaf n]")
        page_n = 1
        parts = spec.rsplit(None, 1)
        if len(parts) == 2 and parts[1].isdigit():
            folio_q, page_n = parts[0], int(parts[1])
        else:
            folio_q = spec
        book, err = _resolve_book_here(world, folio_q)
        if err or book is None:
            return err or fmt.err(f"No folio matching {folio_q!r}.")
        pages = list(world.list_book_pages(book.id))
        if not pages:
            return fmt.err("That folio has no leaves.")
        if page_n < 1 or page_n > len(pages):
            return fmt.err(f"Leaf {page_n} out of range (1–{len(pages)}).")
        page = pages[page_n - 1]
        title = (page["title"] or "").strip()
        body = strip_studio_header(page["body"] or "")
        msg, _meta = materialize_roadmap_on_floor(world, title=title, body=body)
        return msg

    return fmt.hint(
        "Open the importer with a title field:\n"
        "  import roadmap <<studio\n"
        "Or from a folio leaf:\n"
        "  import roadmap from <folio> [leaf n]\n"
        + _import_usage()
    )


def _print_usage() -> str:
    return (
        "Usage:\n"
        "  print ticket -t date -k range -n Global Release Date "
        "-d Jan 20 - Feb 15 2026\n"
        "  print ass -n Sprint Owner -d Joshua -k lead\n"
        "  print assignment -n On-call -d Game Designer -k oncall\n"
        "  destroy ticket <name|TDF-…>   hard-delete a slip (undo restores)\n"
        "\n"
        "Prints a Temporary Data Fragment (TDF) — a movable ticket slip.\n"
        "  -t / --subtype   date | assignment | label | note | tag\n"
        "  -k / --kind      date: range|due|… · assignment: free staffer role\n"
        "  -n / --name      title on the slip\n"
        "  -d / --desc      date body / range · assignment: person instance or prime\n"
        "\n"
        "Shortcuts: print ass …  ·  print assignment …  (staff assignment slips)\n"
        "Remove: destroy ticket / shred ticket / destroy tdf <slip>\n"
        "Slips land in the current place; take / put / look work like other things.\n"
        "Id shape: TDF-######## (not a full VEN prime per slip)."
    )


def _destroy_cmd(world: World, arg: str) -> str:
    """
    destroy ticket <name|TDF-…>  ·  shred ticket …
    Hard-delete a TDF slip from the world. undo restores the slip.
    """
    raw = (arg or "").strip()
    if not raw:
        return fmt.hint(
            "Usage: destroy ticket <name|TDF-…>  ·  shred ticket <slip>\n"
            "  Hard-deletes a Temporary Data Fragment.  undo brings it back."
        )
    parts = raw.split(maxsplit=1)
    what = parts[0].lower()
    rest = parts[1].strip() if len(parts) > 1 else ""
    if what not in (
        "ticket",
        "tdf",
        "slip",
        "ass",
        "assignment",
        "tag",
    ):
        # bare: destroy TDF-… / destroy Global Release
        rest = raw
        what = "ticket"
    if not rest:
        return fmt.hint(
            f"Usage: destroy {what} <name|TDF-…>\n"
            "  Example: destroy ticket Global Release  ·  shred tdf TDF-48291037"
        )
    return _destroy_ticket(world, rest)


def _peel_confirmed(raw: str) -> tuple[str, bool]:
    """Split a trailing safety word: ``kit-e42431 confirmed`` -> (``kit-e42431``, True)."""
    words = (raw or "").split()
    if words and words[-1].lower().strip(".!") == "confirmed":
        return " ".join(words[:-1]).strip(), True
    return " ".join(words).strip(), False


def _nuke_cmd(world: World, arg: str) -> str:
    """
    nuke <prime> confirmed  ·  purge ven <prime> confirmed

    Formal hard-delete of a whole VEN prime and every instance. No undo.
    """
    raw = (arg or "").strip()
    if not raw:
        return fmt.hint(
            "Usage: nuke <prime> confirmed\n"
            "  purge ven <prime> confirmed  ·  nuke prime <slug|code|name> confirmed\n"
            "  Erases the prime VEN and ALL of its instances.  Not undoable.\n"
            "  You must type the word confirmed (safety)."
        )

    target, confirmed = _peel_confirmed(raw)
    # Optional leading "ven" / "prime" / "ven prime"
    tlow = target.lower()
    for prefix in ("ven prime ", "prime ", "ven "):
        if tlow.startswith(prefix):
            target = target[len(prefix) :].strip()
            tlow = target.lower()
            break

    if not target:
        return fmt.hint(
            "Nuke which prime?  nuke <name|slug|code> confirmed"
        )

    target = target.lstrip("#").strip()
    ven = world.find_ven(target)
    if ven is None:
        # the copy ref the app shows (#PLC-003-0001) or an instance id names its template
        inst = world.get_instance(target)
        if inst is None:
            for row in world.conn.execute("SELECT id FROM instances").fetchall():
                if world.short_ref_matches(row["id"], target):
                    inst = world.get_instance(row["id"])
                    break
        if inst is not None:
            ven = world.get_ven(inst.ven_id)
    if ven is None:
        return fmt.err(
            f"No prime matching {target!r}.  "
            f"Try: vens  ·  nuke uses prime name / slug / face code."
        )

    insts = world.list_instances_of_ven(ven.id)
    n = len(insts)
    kind_bit = format_kind_label(ven.kind, ven.subtype)
    code_bit = ven.code or "—"
    name = display_name(ven.name)

    blocked = world.prime_nuke_blocked_reason(ven.id)
    if blocked:
        return fmt.err(blocked)

    if not confirmed:
        # Formal brief — make them mean it
        sample = ", ".join(
            display_name(i.name) for i in insts[:5]
        )
        more = f"  ·  +{n - 5} more" if n > 5 else ""
        inst_line = (
            f"  Instances ({n}): {sample}{more}"
            if n
            else "  Instances: none (prime only)"
        )
        return fmt.join_blocks(
            fmt.err(f"NUKE ARMED · {name}"),
            fmt.hint(
                f"  {kind_bit}  ·  {code_bit}  ·  {ven.slug}  ·  {ven.id}"
            ),
            fmt.hint(inst_line),
            fmt.hint(
                "This erases the prime and every instance — no undo, "
                "not Lost Dept, not Off Duty."
            ),
            fmt.hint(
                f"To proceed, type exactly:\n"
                f"  nuke {ven.slug} confirmed"
            ),
            gap=0,
        )

    try:
        summary = world.nuke_ven_prime(ven.id)
    except ValueError as e:
        return fmt.err(str(e))

    return fmt.join_blocks(
        fmt.ok(
            f"Nuked prime · {display_name(summary['name'])}  ·  "
            f"{summary.get('instances', 0)} instance(s) erased"
        ),
        fmt.hint(
            f"  was {summary.get('kind')}  ·  {summary.get('code') or '—'}  ·  "
            f"{summary.get('slug')}"
        ),
        fmt.hint("Gone from the catalog  ·  no undo"),
        gap=0,
    )


def _destroy_ticket(world: World, arg: str) -> str:
    """Hard-delete one reachable TDF instance; undo restores from snapshot."""
    q = (arg or "").strip()
    if not q:
        return fmt.hint("Destroy which ticket?  destroy ticket <name|TDF-…>")

    # Prefer TDF code, then reachable name
    thing = world.find_instance_by_tdf_code(q)
    if thing is None:
        thing, err = _resolve_instance_target(world, q)
        if thing is None:
            thing2, err2 = _resolve_one(world, q)
            thing = thing2
            err = err or err2
        if thing is None:
            return err or fmt.err(f"No ticket matching {q!r}.")
    if not world.is_tdf(thing.id):
        return fmt.err(
            f"{display_name(thing.name)} is not a ticket slip.  "
            f"Only TDF prints can be destroyed this way  "
            f"(use despawn for soft-shelve)."
        )
    if not world.is_reachable(thing.id):
        # Still allow destroy if we found by code globally? Prefer reachable.
        # TDF codes are unique — allow destroy even if nested deep / lost
        pass

    payload = world.tdf_payload(thing.id) or {}
    code = (payload.get("code") or "").strip() or "TDF"
    name = display_name(thing.name)

    try:
        snap = world.destroy_tdf(thing.id)
    except ValueError as e:
        return fmt.err(str(e))

    def undo_destroy(w: World, snapshot: dict = snap) -> None:
        w.restore_instance_snapshot(snapshot)

    world.undo_stack.push(f"destroy ticket {code}", undo_destroy)
    return fmt.join_blocks(
        fmt.ok(f"Destroyed ticket · {name}  ·  {code}"),
        fmt.hint("Hard-deleted  ·  undo restores the slip  ·  not in Lost Dept"),
        gap=0,
    )


def _print_cmd(world: World, arg: str) -> str:
    """print ticket | ass | assignment … — receipt-style TDF slips."""
    raw = (arg or "").strip()
    if not raw:
        return fmt.hint(_print_usage())
    parts = raw.split(maxsplit=1)
    what = parts[0].lower()
    rest = parts[1] if len(parts) > 1 else ""
    if what in ("ticket", "tdf", "slip", "tag"):
        return _print_ticket(world, rest)
    if what in ("ass", "assignment", "assign", "staff"):
        # Force assignment subtype; allow extra -t to be overridden
        forced = f"-t assignment {rest}".strip()
        return _print_ticket(world, forced)
    return fmt.hint(
        f"Unknown print target {what!r}.\n" + _print_usage()
    )


def _resolve_assignment_assignee(
    world: World, query: str
) -> tuple[tuple[InstanceView | None, object] | None, str | None]:
    """
    Resolve -d for assignment slips: person **instance** first, else person prime.

    Returns ((instance|None, ven), error_message).
    Instance preferred so ``spawn Game Designer as Joshua`` can be assigned as Joshua.
    """
    q = (query or "").strip()
    if not q:
        return None, fmt.err("Assignment -d needs a person name.")

    # 1) Reachable instance (here / inv / nested)
    inst, _err = _resolve_one(world, q, kind="person")
    if inst is not None and (inst.ven_kind or "").lower() == "person":
        ven = world.get_ven(inst.ven_id)
        if ven is not None:
            return (inst, ven), None

    # 2) Any resolve-here match that is a person (kind filter miss)
    inst2, _e2 = _resolve_one(world, q)
    if inst2 is not None and (inst2.ven_kind or "").lower() == "person":
        ven = world.get_ven(inst2.ven_id)
        if ven is not None:
            return (inst2, ven), None

    # 3) Global instance title / prime name (Off Duty, other rooms, …)
    hits = world.find_instances_by_name(q, kind="person")
    if len(hits) == 1:
        ven = world.get_ven(hits[0].ven_id)
        if ven is not None:
            return (hits[0], ven), None
    if len(hits) > 1:
        return None, _format_ambiguous(world, q, hits)

    # 4) Person prime VEN (no specific instance — role on the idea of them)
    ven = world.find_ven(q)
    if ven is not None:
        if (ven.kind or "").lower() != "person":
            return None, fmt.err(
                f"{display_name(ven.name)} is a {ven.kind}, not a person.  "
                f"Assignment -d must be a person instance or person prime."
            )
        return (None, ven), None

    return None, fmt.err(
        f"No person matching {q!r}.  "
        f"Spawn someone: create person Game Designer · spawn as Joshua\n"
        f"  then: print ass -n … -d Joshua -k lead"
    )


def _print_ticket(world: World, arg: str) -> str:
    from .argflags import parse_named_flags
    from .tdf import (
        TICKET_KINDS,
        TICKET_SUBTYPES,
        canonical_ticket_subtype,
        is_assignment_subtype,
        ticket_data_display,
    )

    arg = (arg or "").strip()
    if not arg:
        return fmt.hint(_print_usage())

    parsed = parse_named_flags(arg, aliases=_PRINT_TICKET_FLAG_ALIASES)
    if parsed.error:
        return fmt.err(parsed.error)

    subtype = parsed.get("subtype") or "date"
    kind = parsed.get("kind")  # may be empty — default depends on subtype
    name = parsed.get("name")
    desc = parsed.get("desc")
    subtype_l = canonical_ticket_subtype(subtype) or subtype.lower().strip()
    is_ass = is_assignment_subtype(subtype_l)

    # Recover range text after bare "-" tokens (shlex splits them out of -d).
    # Assignment: never append strays to -d (avoids "Joshua ass" person queries).
    if parsed.positionals:
        extra = " ".join(parsed.positionals)
        if is_ass:
            if not name and extra:
                name = extra
            # leftover positionals ignored for assignment person field
        elif desc:
            desc = f"{desc} {extra}".strip()
        elif not name and len(parsed.positionals) >= 1:
            name = extra
        else:
            desc = (desc + " " + extra).strip() if desc else extra

    if not name:
        return fmt.hint(
            "print ticket needs -n / --name\n" + _print_usage()
        )

    kind_raw = (kind or "").strip()
    kind_l = kind_raw.lower()
    extra_data: dict | None = None

    if is_ass:
        subtype_l = "assignment"
        # -d: person *instance* (Joshua) or person prime (Game Designer)
        person_q = (desc or "").strip()
        if not person_q:
            return fmt.err(
                "print ass needs -d <person>  "
                "(lived instance or person prime).\n"
                + fmt.hint(
                    "Example: print ass -n Sprint Owner -d Joshua -k lead\n"
                    "  or: print ass -n Role -d Game Designer -k designer"
                )
            )
        if not kind_raw:
            return fmt.err(
                "print ass needs -k <staffer type>  "
                "(free text: lead, oncall, reviewer, …).  "
                "That role is col1 on look rows."
            )
        assignee, aerr = _resolve_assignment_assignee(world, person_q)
        if aerr or assignee is None:
            return aerr or fmt.err(f"No person matching {person_q!r}.")
        person_inst, person_ven = assignee
        # Brick shows lived title when instance-bound, else prime name
        face_name = (
            display_name(person_inst.name)
            if person_inst is not None
            else display_name(person_ven.name)
        )
        kind_l = kind_raw
        extra_data = {
            "person_ven_id": person_ven.id,
            "person_name": face_name,
            "person_slug": person_ven.slug,
            "person_prime": person_ven.name,
            "staff_kind": kind_raw,
            "raw": person_q,
        }
        if person_inst is not None:
            extra_data["person_instance_id"] = person_inst.id
            extra_data["person_ref"] = world.short_ref_of(person_inst.id)
        desc = face_name
    else:
        # Defaults: dates → range; notes/labels → no kind column noise
        if not kind_l:
            kind_l = "range" if subtype_l in ("date", "") else ""
        # Soft allow unknown subtypes/kinds (office vocabulary will grow)
        if subtype_l not in TICKET_SUBTYPES and subtype_l:
            pass  # allow custom
        if kind_l not in TICKET_KINDS and kind_l:
            pass

    try:
        inst_id, code = world.print_ticket(
            name=name,
            subtype=subtype_l,
            kind=kind_l,
            description=desc or "",
            data=extra_data,
        )
    except ValueError as e:
        return fmt.err(str(e))

    inst = world.get_instance(inst_id)
    assert inst is not None
    payload = world.tdf_payload(inst_id) or {}
    data = payload.get("data") or {}
    start = (data.get("start") or "").strip()
    end = (data.get("end") or "").strip()
    range_bit = ""
    if is_assignment_subtype(subtype_l):
        range_bit = ticket_data_display(data)
        if data.get("staff_kind"):
            range_bit = f"{data.get('staff_kind')}  ·  {range_bit}".strip(
                " ·"
            )
    elif start and end:
        range_bit = f"{start} → {end}"
    elif start:
        range_bit = start
    elif data.get("raw"):
        range_bit = str(data.get("raw"))

    world.undo_stack.push(
        f"print ticket {code}",
        lambda w, iid=inst_id: w.delete_instance(iid),
    )

    lines = [
        fmt.ok(f"Printed ticket · {inst.name}"),
        fmt.hint(
            f"  {code}  ·  type ticket  ·  subtype {subtype_l}  ·  kind {kind_l}"
        ),
    ]
    if range_bit:
        lines.append(fmt.hint(f"  data  {range_bit}"))
    lines.append(
        fmt.hint(
            f"  TDF slip in place — take / put / examine {code}  ·  examine {inst.name}"
        )
    )
    return fmt.join_blocks(*lines, gap=0)


