"""Ticket presence rows for look (ported from DOS)."""

from __future__ import annotations

from . import format as fmt
from .ids import display_name
from .world import InstanceView, World

def _ticket_presence_fields(
    world: World, inst: InstanceView
) -> tuple[str, str, str, str, str, str]:
    """
    Plain ticket fields (no markup)::

      brick · code · name · data · subtype · kind

    Presence *row* order is separate (phase · name · brick · id).
    Brick face = due-date / person name. Assignment -k is lead col, not brick.
    """
    from .tdf import (
        is_assignment_subtype,
        ticket_brick_plain,
        ticket_data_display,
        ticket_staff_kind,
    )

    payload = world.tdf_payload(inst.id) or {}
    sub = (payload.get("subtype") or "").strip().lower()
    # Preserve case for free staffer roles; lower only for non-assignment
    kind_raw = (payload.get("kind") or "").strip()
    kind = (
        kind_raw
        if is_assignment_subtype(sub)
        else kind_raw.lower()
    )
    raw_data = (
        payload.get("data") if isinstance(payload.get("data"), dict) else {}
    )
    data = ticket_data_display(raw_data, subtype=sub)
    name = display_name(inst.name or "")
    from .commands import _presence_code

    code = (payload.get("code") or _presence_code(world, inst) or "").strip()
    brick = ticket_brick_plain(
        sub, raw_data, data_display=data
    )
    # For assignment, surface staff role on the kind field for lead width
    if is_assignment_subtype(sub):
        role = ticket_staff_kind(raw_data, kind_raw)
        if role:
            kind = role
    return brick, code, name, data, sub, kind


def _ticket_lead_labels(
    world: World, items: list[InstanceView]
) -> dict[str, str]:
    """
    instance_id → lead column text for tickets in *items*.

    Date: ACTIVE | OVER | NEXT (NEXT = soonest future start among peers).
    Assignment: free staffer role from -k (lead, oncall, …).
    """
    from datetime import date

    from .tdf import (
        is_assignment_subtype,
        next_upcoming_starts,
        ticket_calendar_phase,
        ticket_staff_kind,
    )

    today = date.today()
    date_rows: list[tuple[str, dict]] = []
    datas: list[dict | None] = []
    out: dict[str, str] = {}
    for it in items:
        if not world.is_tdf(it.id):
            continue
        payload = world.tdf_payload(it.id) or {}
        sub = (payload.get("subtype") or "").strip().lower()
        data = (
            payload.get("data")
            if isinstance(payload.get("data"), dict)
            else {}
        )
        if is_assignment_subtype(sub):
            lead = ticket_staff_kind(data, payload.get("kind"))
            # Always mark assignment rows so col1 shows the -k role
            out[it.id] = lead or "—"
            continue
        if sub != "date":
            continue
        date_rows.append((it.id, data))
        datas.append(data)
    if date_rows:
        next_starts = next_upcoming_starts(datas, today=today)
        for iid, data in date_rows:
            phase = ticket_calendar_phase(
                data, today=today, next_starts=next_starts
            )
            if phase:
                out[iid] = phase
    return out


def _format_ticket_presence_line(
    inst: InstanceView,
    *,
    world: World,
    w_brick: int,
    w_code: int,
    w_name: int,
    w_data: int,
    w_sub: int,
    w_kind: int,
    w_phase: int = 0,
    phase: str | None = None,
    indent: int = 2,
) -> str:
    """
    Ticket presence row (floor or in a bin)::

      ACTIVE  Global Release  [Jan 20 → Feb 15]  TDF-…
      NEXT    Next Gate       [2026-08-15]       TDF-…
              Sticky          [remember milk]    TDF-…

    Order: phase/role · name · data brick · tick id.
    Assignment: col1 = -k staffer role, brick = person name only (never ass).
    """
    from .tdf import is_assignment_subtype, ticket_brick_markup, ticket_phase_markup

    gap = "  "
    brick_plain, code, name, data, sub, _kind = _ticket_presence_fields(
        world, inst
    )
    # Assignment bricks tint by subtype (amber), not by role word as "phase"
    brick_phase = None if is_assignment_subtype(sub) else phase
    brick_mk = ticket_brick_markup(
        sub,
        data_display=data,
        phase=brick_phase,
    )
    brick_pad = max(0, w_brick - len(brick_plain))
    # col1 phase · col2 name · col3 date brick · col4 tick id
    line = f"{' ' * indent}"
    if w_phase > 0:
        plain_ph = phase or ""
        pad = max(0, w_phase - len(plain_ph))
        if plain_ph:
            line += f"{ticket_phase_markup(plain_ph)}{' ' * pad}{gap}"
        else:
            line += f"{' ' * w_phase}{gap}"
    shown = fmt.show_name(name)
    pad = max(0, w_name - len(shown))
    tcol = fmt.kind_color("ticket")
    ticket_title = (
        f"[{tcol} underline]{fmt.safe(shown)}[/{tcol} underline]" + (" " * pad)
    )
    ticket_title = fmt.click_look(code if code and code != "—" else name, ticket_title)
    line += (
        f"{ticket_title}{gap}"
        f"{brick_mk}{' ' * brick_pad}{gap}"
        f"[dim]{fmt.safe(fmt.pad_visible(code, w_code))}[/dim]"
    )
    # Optional legacy data col (normally 0)
    if w_data > 0 and data:
        line += (
            f"{gap}[bright_white]"
            f"{fmt.safe(fmt.pad_visible(data or '', w_data))}"
            f"[/bright_white]"
        )
    # subtype/kind intentionally not printed (w_sub / w_kind stay 0)
    _ = (w_sub, w_kind)
    if world is not None:
        slot_row = world.container_of(inst.id)
        slot = (slot_row[1] if slot_row else "") or ""
        if slot and slot not in ("interior", "inventory"):
            line += f"{gap}[dim]{fmt.safe(slot)}[/dim]"
    return line


