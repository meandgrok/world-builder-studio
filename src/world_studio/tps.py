"""
TPS shelves — event-unix time dossiers (membrane-side Gregorian UTC).

Doctrine (locked):
  - Key = event_unix (ingest if no -e). Not CYC.
  - Facets = residual digit blocks + clock + machine_pulse + block.
  - Century/decade are residual (1923 → century 9 of millennium 1), not year//100.
  - machine_pulse = Swatch-style B beat 0–999 (UTC day pulse).
  - Append-only crate rows {crate_uid, kind, cyc, seq}; never delete shelves.
  - crate ms = wall/ingest subsecond at store; ms_mythic if event was -e
    (crossover overlay — may sort oddly within a second; face marks ms*).
  - unix_mod_9 stored for later research; no mod-9 face required at entry.

Paper model: world meta JSON map (not filesystem folders).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from .db import get_meta, set_meta

if TYPE_CHECKING:
    from .world import World

META_TPS = "herenow_tps"


@dataclass
class TpsAttachment:
    """One crate hung on this event-second shelf (cyc + ms are crate-local)."""

    crate_uid: str
    kind: str = "consideration"
    cyc: str = ""
    seq: int = 0
    ms: int = 0  # crate micro-moment 0–999 (wall at store)
    ms_mythic: bool = False  # -e crossover: ms not co-native with event second

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> TpsAttachment:
        return cls(
            crate_uid=str(d.get("crate_uid") or ""),
            kind=str(d.get("kind") or "consideration"),
            cyc=str(d.get("cyc") or ""),
            seq=int(d.get("seq") or 0),
            ms=max(0, min(999, int(d.get("ms") or 0))),
            ms_mythic=bool(d.get("ms_mythic")),
        )


@dataclass
class TpsShelf:
    """Long-store time shelf for one event_unix (second-resolution)."""

    tps_uid: str
    event_unix: int
    facets: dict[str, Any] = field(default_factory=dict)
    crates: list[TpsAttachment] = field(default_factory=list)
    tps_version: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "tps_uid": self.tps_uid,
            "event_unix": self.event_unix,
            "facets": dict(self.facets),
            "crates": [c.to_dict() for c in self.crates],
            "tps_version": self.tps_version,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> TpsShelf:
        crates_raw = d.get("crates") or []
        crates = [
            TpsAttachment.from_dict(x) if isinstance(x, dict) else TpsAttachment(str(x))
            for x in crates_raw
        ]
        # Drop legacy shelf-level ms if present in old JSON
        facets = dict(d.get("facets") or {})
        facets.pop("ms", None)
        facets.pop("ms_mythic", None)
        return cls(
            tps_uid=str(d.get("tps_uid") or ""),
            event_unix=int(d.get("event_unix") or 0),
            facets=facets,
            crates=crates,
            tps_version=int(d.get("tps_version") or 1),
        )


def tps_uid_for(event_unix: int) -> str:
    """Face/id body for a TPS shelf (same as chronicle)."""
    if event_unix < 0:
        return f"N{abs(event_unix)}"
    return str(event_unix)


def unix_mod_9(event_unix: int) -> int:
    """Non-negative residue of event_unix mod 9."""
    return int(event_unix) % 9


def machine_pulse_from_utc(dt: datetime, *, ms: int = 0) -> int:
    """
    Swatch-style day pulse 0–999 (PHP date 'B').

    1000 beats per UTC day; each beat = 86.4s.
    """
    sec = (
        dt.hour * 3600
        + dt.minute * 60
        + dt.second
        + max(0, min(999, int(ms))) / 1000.0
    )
    beat = int(sec / 86.4)
    if beat >= 1000:
        beat = 999
    if beat < 0:
        beat = 0
    return beat


def facets_from_event_unix(event_unix: int) -> dict[str, Any]:
    """
    Explode event unix into residual + calendar + clock digit keys.

    Second-resolution only. Micro-moments (ms / ms_mythic) live on *crates*
    and attachment rows — not on the TPS shelf.
    machine_pulse uses second-precision beat (ms=0 in the pulse calc).
    """
    u = int(event_unix)
    try:
        dt = datetime.fromtimestamp(u, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        # Extreme values — minimal shelf so store never dies
        return {
            "event_unix": u,
            "block": u // 10000,
            "unix_mod_9": unix_mod_9(u),
            "machine_pulse": 0,
            "millennium": 0,
            "century": 0,
            "decade": 0,
            "year_digit": 0,
            "year": 0,
            "leap": 0,
            "month": 0,
            "day": 0,
            "day_of_month": 0,
            "doy": 0,
            "day_of_year": 0,
            "week_of_year": 0,
            "week_of_month": 0,
            "dow": 0,
            "day_of_week": 0,
            "hour": 0,
            "minute": 0,
            "second": 0,
        }

    y = dt.year
    # Residual blocks (not compound year//100)
    millennium = y // 1000
    century = (y % 1000) // 100
    decade = (y % 100) // 10
    year_digit = y % 10

    day = dt.day
    # Sunday = 0 … Saturday = 6 (classic machine)
    dow = (dt.weekday() + 1) % 7
    # ISO week of year (Monday weeks)
    week_of_year = int(dt.isocalendar()[1])
    week_of_month = (day - 1) // 7 + 1
    doy = int(dt.timetuple().tm_yday)  # 1–366
    leap = 1 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 0
    pulse = machine_pulse_from_utc(dt, ms=0)

    return {
        "event_unix": u,
        "block": u // 10000,
        "unix_mod_9": unix_mod_9(u),
        "machine_pulse": pulse,
        "millennium": millennium,
        "century": century,
        "decade": decade,
        "year_digit": year_digit,
        "year": y,
        "leap": leap,
        "month": dt.month,
        "day": day,
        "day_of_month": day,
        "doy": doy,
        "day_of_year": doy,
        "week_of_year": week_of_year,
        "week_of_month": week_of_month,
        "dow": dow,
        "day_of_week": dow,
        "hour": dt.hour,
        "minute": dt.minute,
        "second": dt.second,
    }


def load_tps_map(world: World) -> dict[str, TpsShelf]:
    raw = get_meta(world.conn, META_TPS, "") or ""
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, TpsShelf] = {}
    for k, v in data.items():
        if isinstance(v, dict):
            shelf = TpsShelf.from_dict(v)
            if not shelf.tps_uid:
                shelf.tps_uid = str(k)
            out[shelf.tps_uid] = shelf
    return out


def save_tps_map(world: World, shelves: dict[str, TpsShelf]) -> None:
    payload = {uid: s.to_dict() for uid, s in shelves.items()}
    set_meta(
        world.conn,
        META_TPS,
        json.dumps(payload, ensure_ascii=False),
    )


def get_tps_from_ledger(token: str) -> TpsShelf | None:
    """Build a TPS shelf view from master-ledger crates (tool=miwbs)."""
    raw = (token or "").strip()
    if not raw:
        return None
    # allow N100000000 for negative
    event: int | None = None
    if raw.upper().startswith("N") and raw[1:].isdigit():
        event = -int(raw[1:])
    elif raw.lstrip("-").isdigit():
        event = int(raw)
    if event is None:
        return None
    try:
        from . import ledger_bridge as lb

        rows = lb.list_miwbs_considerations(limit=2000)
    except Exception:  # noqa: BLE001
        return None
    hits = [r for r in rows if int(r.get("event_unix") or 0) == event]
    if not hits:
        return None
    tps_uid = str(hits[0].get("t_uid") or tps_uid_for_event(event))
    atts: list[TpsAttachment] = []
    for r in hits:
        meta = {}
        try:
            import json

            meta = json.loads(r.get("meta_json") or "{}")
        except Exception:  # noqa: BLE001
            meta = {}
        atts.append(
            TpsAttachment(
                crate_uid=str(r.get("c_uid") or ""),
                kind=str(r.get("kind") or "consideration"),
                cyc=str(meta.get("cyc") or ""),
                seq=int(meta.get("seq") or 0),
                ms=0,
                ms_mythic=False,
            )
        )
    return TpsShelf(
        tps_uid=tps_uid,
        event_unix=event,
        facets=facets_from_event_unix(event),
        crates=atts,
    )


def tps_uid_for_event(event_unix: int) -> str:
    if event_unix < 0:
        return f"N{abs(event_unix)}"
    return str(event_unix)


def get_tps(world: World, token: str) -> TpsShelf | None:
    """Resolve soft TPS id (N100… / 1784… / with tps- prefix).

    World meta shelves first. Ledger lookup is optional and unused here.
    """
    from .chronicle import normalize_code_token

    want = normalize_code_token(token)
    if not want:
        return None
    shelves = load_tps_map(world)
    for uid, shelf in shelves.items():
        if normalize_code_token(uid) == want or uid.upper() == want:
            return shelf
        if str(shelf.event_unix) == want or (
            shelf.event_unix < 0 and f"N{abs(shelf.event_unix)}" == want
        ):
            return shelf
    return None


def ensure_tps_attach(
    world: World,
    *,
    event_unix: int,
    crate_uid: str,
    kind: str = "consideration",
    cyc: str = "",
    seq: int = 0,
    ms: int = 0,
    ms_mythic: bool = False,
) -> TpsShelf:
    """
    Create or update TPS shelf for *event_unix*; append crate row if new.

    *ms* is wall/ingest subsecond; *ms_mythic* marks -e crossover overlay.
    """
    u = int(event_unix)
    uid = tps_uid_for(u)
    shelves = load_tps_map(world)
    ms_i = max(0, min(999, int(ms)))

    if uid not in shelves:
        facets = facets_from_event_unix(u)
        shelves[uid] = TpsShelf(
            tps_uid=uid,
            event_unix=u,
            facets=facets,
            crates=[],
            tps_version=1,
        )
    shelf = shelves[uid]

    # idempotent attach
    for row in shelf.crates:
        if row.crate_uid == crate_uid:
            save_tps_map(world, shelves)
            return shelf
    shelf.crates.append(
        TpsAttachment(
            crate_uid=crate_uid,
            kind=kind or "consideration",
            cyc=cyc or "",
            seq=int(seq or 0),
            ms=ms_i,
            ms_mythic=bool(ms_mythic),
        )
    )
    save_tps_map(world, shelves)
    return shelf


def crate_rows_face(shelf: TpsShelf) -> str:
    """Plain multi-line crate list; ms* when crossover overlay (-e)."""
    if not shelf.crates:
        return "(no crates)"
    lines = []
    for row in shelf.crates:
        seq = f"{row.seq:02d}" if row.seq < 100 else str(row.seq)
        cyc = row.cyc or "—"
        ms_s = f"{row.ms:03d}*" if row.ms_mythic else f"{row.ms:03d}"
        lines.append(
            f"{row.crate_uid}  ·  {row.kind}  ·  {cyc}  ·  "
            f"ms {ms_s}  ·  [{seq}]"
        )
    return "\n".join(lines)


def tps_face_kwargs(shelf: TpsShelf) -> dict[str, str]:
    """All digit/slug injects for research-tps-report (no shelf-level ms)."""
    f = shelf.facets or {}
    out: dict[str, str] = {
        "tps_uid": shelf.tps_uid,
        "tps_id": shelf.tps_uid,
        "tps": shelf.tps_uid,
        "event_unix": str(shelf.event_unix),
        "event_u": f"u{shelf.event_unix}",
        "event": f"u{shelf.event_unix}",
        "crate_count": str(len(shelf.crates)),
        "crate_rows": crate_rows_face(shelf),
    }
    # facet digits as strings
    for key, val in f.items():
        out[str(key)] = str(val)
    # aliases
    if "machine_pulse" in f:
        out["pulse"] = str(f["machine_pulse"])
        out["machine_pulse"] = str(f["machine_pulse"])
    if "doy" in f:
        out["day_of_year"] = str(f["doy"])
    return out


def format_tps_report(shelf: TpsShelf, world=None) -> str:
    from . import zero_face as face

    return face.research_tps_report(world=world, **tps_face_kwargs(shelf))


def format_tps_missing(token: str, world=None) -> str:
    from . import zero_face as face

    return face.research_tps_missing(token, world=world)
