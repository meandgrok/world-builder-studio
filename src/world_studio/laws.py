"""Checkout capacity and rule-based spawn.

Capacity is instance state: how many seats, whether the seat is exclusive,
how many are taken, and whether the seat can dwell a spawn.

Dreaming is not implemented. Idle vens stay unwritten until a later narrative
pass. The paper is ``adm/dreaming.md``.
"""

from __future__ import annotations

from .db import get_meta, set_meta
from .world import World

CAPACITY = "capacity"
OCCUPIED = "occupied"
EXCLUSIVE = "exclusive"
CAN_DWELL = "can_dwell"
HOLDERS = "holders"
REQUIRED_PACK = "required_pack"


class CheckoutError(ValueError):
    """Seat refuses the occupy."""


def configure_seat(
    world: World,
    instance_id: str,
    *,
    slots: int,
    exclusive: bool = False,
    can_dwell: bool = False,
) -> None:
    """Write capacity facts onto an instance. Occupancy is left as-is."""
    if slots < 1:
        raise CheckoutError("A seat needs at least one slot.")
    st = world.instance_state(instance_id)
    st[CAPACITY] = int(slots)
    st[EXCLUSIVE] = bool(exclusive)
    st[CAN_DWELL] = bool(can_dwell)
    st.setdefault(OCCUPIED, 0)
    st.setdefault(HOLDERS, [])
    world.set_instance_state(instance_id, st)


def free_slots(world: World, instance_id: str) -> int:
    st = world.instance_state(instance_id)
    slots = int(st.get(CAPACITY) or 0)
    occ = int(st.get(OCCUPIED) or 0)
    if st.get(EXCLUSIVE) and occ >= 1:
        return 0
    return max(0, slots - occ)


def occupy(world: World, instance_id: str, *, who: str | None = None) -> None:
    """Take one seat. Exclusive seats allow a single holder."""
    st = world.instance_state(instance_id)
    slots = int(st.get(CAPACITY) or 0)
    occ = int(st.get(OCCUPIED) or 0)
    if slots < 1:
        raise CheckoutError("This instance has no checkout capacity.")
    if st.get(EXCLUSIVE) and occ >= 1:
        raise CheckoutError("Exclusive seat is taken.")
    if occ >= slots:
        raise CheckoutError("Capacity is full.")
    holders = list(st.get(HOLDERS) or [])
    if who:
        holders.append(who)
    st[OCCUPIED] = occ + 1
    st[HOLDERS] = holders
    world.set_instance_state(instance_id, st)


def release(world: World, instance_id: str, *, who: str | None = None) -> None:
    st = world.instance_state(instance_id)
    occ = int(st.get(OCCUPIED) or 0)
    if occ < 1:
        raise CheckoutError("Nothing is checked out here.")
    holders = list(st.get(HOLDERS) or [])
    if who and who in holders:
        holders.remove(who)
    elif holders:
        holders.pop()
    st[OCCUPIED] = occ - 1
    st[HOLDERS] = holders
    world.set_instance_state(instance_id, st)


def set_required_pack(world: World, ven_ids: list[str]) -> None:
    """Vens that must already exist before a rule-based spawn."""
    set_meta(world.conn, REQUIRED_PACK, ",".join(ven_ids))


def required_pack(world: World) -> list[str]:
    raw = get_meta(world.conn, REQUIRED_PACK, "") or ""
    return [part for part in raw.split(",") if part]


def pack_ready(world: World) -> bool:
    return all(world.get_ven(ven_id) is not None for ven_id in required_pack(world))


def _free_dwell(world: World) -> str | None:
    rows = world.conn.execute("SELECT id FROM instances").fetchall()
    for row in rows:
        iid = row["id"]
        st = world.instance_state(iid)
        if not st.get(CAN_DWELL):
            continue
        if free_slots(world, iid) > 0:
            return iid
    return None


def spawn_by_rule(
    world: World,
    ven_id: str,
    *,
    pin: str | None = None,
    dwell: bool = False,
    name: str | None = None,
) -> str:
    """
    Place one new instance.

    *pin* is a specific seat. *dwell* finds a free ``can_dwell`` seat.
    A required pack, when set, must already be in the catalog.
    """
    if not pack_ready(world):
        missing = [v for v in required_pack(world) if world.get_ven(v) is None]
        raise CheckoutError(f"Required pack missing: {', '.join(missing)}")
    if pin and dwell:
        raise CheckoutError("Pick a pinned seat or a dwell rule, not both.")
    if pin:
        seat = pin
    elif dwell:
        seat = _free_dwell(world)
        if seat is None:
            raise CheckoutError("No free dwell seat.")
    else:
        raise CheckoutError("Spawn needs a pin or a dwell rule.")
    if free_slots(world, seat) < 1:
        raise CheckoutError("That seat has no free slot.")
    inst_id = world.instantiate(ven_id, name_override=name)
    world.put_in(inst_id, seat, slot="interior")
    occupy(world, seat, who=inst_id)
    return inst_id
