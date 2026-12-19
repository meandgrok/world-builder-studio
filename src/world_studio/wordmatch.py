"""Which words in a room's prose name a real thing in that room.

One matcher on the server, so the Build page, the Play page (glowing words),
the TUI and any later "Words in this room" list can never disagree.

Keys per thing, in tiers (a lower tier wins a shared key):
  0. its own name                      (Simple Guest Bed, single flower)
  1. its prime's name                  (Bed, prime flower)
  2. its subtype and its prime's tags  (rose, bloom)
     plus any name word of 4+ letters that no other thing in the room shares
     and that is not a word of the place's own name (Mirelle)

A key matches whole words, case-insensitive, with an optional plural on the
last word (flower → flowers, berry → berries). Longest key wins. A matched
run grows over neighbouring words of the same thing's name, so "guest ledger"
glows as one link. A key two things share at the same tier is ambiguous and
glows for neither.

Explicit markers in the stored text (rendered by ``web_html``):
  [[these words|REF]]   these words open REF (short ref or a thing's name)
  [[these words|-]]     never glow these words
  [[Name]]              unchanged: a wiki link

``link_html`` applies all of it to rendered prose HTML at render time; the
stored description is never rewritten.
"""

from __future__ import annotations

import html as _html
import re
from dataclasses import dataclass, field

_MARKUP = re.compile(r"\{/?c?\d?\}|\{/?[a-z]+\}|\*\*|__|^#{1,3}\s+", re.MULTILINE)
_WIKI = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]*)?\]\]")
_WORD = re.compile(r"[A-Za-z0-9']+")
_SKIP = frozenset(
    "the and for you are was not but its his her our with from this that into onto "
    "over under room place thing some a an of or to in on at by as it is".split()
)
# Everyday words that never glow on their own via the unique-word rule (they
# still match as part of a full name, prime, subtype or tag).
_COMMON = frozenset(
    "last first small large little great good prime copy simple here there what when "
    "where just very much more most long high open back side front main next other "
    "only same each every upon inner outer left right part plain basic new old one two "
    "three single double half full empty".split()
)


@dataclass(frozen=True)
class Candidate:
    ref: str
    name: str
    prime_name: str = ""
    subtype: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)
    id: str = ""
    slot: str = "c6"
    kind: str = ""


def plain_prose(text: str | None) -> str:
    """Studio or plain description → readable words only."""
    from .studio_text import strip_studio_header

    body = strip_studio_header(text or "")
    body = _WIKI.sub(lambda m: m.group(1), body)
    body = _MARKUP.sub(" ", body)
    return body


def _words(text: str) -> list[str]:
    return [w.casefold() for w in _WORD.findall(text or "")]


def _phrase(text: str) -> str:
    words = _words(text)
    if not words or (len(words) == 1 and (words[0] in _SKIP or len(words[0]) < 3)):
        return ""
    return " ".join(words)


def keys_for(things: list[Candidate], place_name: str = "") -> dict[str, list[str]]:
    """Match keys (lowercase phrases) for each ref, longest first. Ambiguous keys dropped."""
    place_words = set(_words(place_name))
    tiers: dict[str, dict[str, int]] = {}  # ref -> key -> best tier

    def add(ref: str, key: str, tier: int) -> None:
        if not key:
            return
        got = tiers.setdefault(ref, {})
        if key not in got or tier < got[key]:
            got[key] = tier

    for c in things:
        tiers.setdefault(c.ref, {})
        add(c.ref, _phrase(c.name), 0)
        add(c.ref, _phrase(c.prime_name), 1)
        add(c.ref, _phrase(c.subtype), 2)
        for t in c.tags or ():
            add(c.ref, _phrase(str(t).replace("-", " ").replace("_", " ")), 2)
    word_owner: dict[str, set[str]] = {}
    for c in things:
        for w in set(_words(c.name)) | set(_words(c.prime_name)):
            word_owner.setdefault(w, set()).add(c.ref)
    for w, owners in word_owner.items():
        if (
            len(owners) == 1
            and len(w) >= 4
            and w not in _SKIP
            and w not in _COMMON
            and w not in place_words
        ):
            add(next(iter(owners)), w, 2)
    # who owns each key at its best tier
    best: dict[str, tuple[int, set[str]]] = {}
    for ref, keys in tiers.items():
        for k, tier in keys.items():
            cur = best.get(k)
            if cur is None or tier < cur[0]:
                best[k] = (tier, {ref})
            elif tier == cur[0]:
                cur[1].add(ref)
    out: dict[str, list[str]] = {}
    for ref, keys in tiers.items():
        mine = [k for k, t in keys.items() if best[k][0] == t and best[k][1] == {ref}]
        out[ref] = sorted(mine, key=lambda k: (-len(k), k))
    return out


def ambiguous_keys(things: list[Candidate], place_name: str = "") -> list[str]:
    """Keys more than one thing shares at the same tier (Build can show them)."""
    owned = {k for ks in keys_for(things, place_name).values() for k in ks}
    seen: dict[str, int] = {}
    for c in things:
        for k in {_phrase(c.name), _phrase(c.prime_name), _phrase(c.subtype)}:
            if k:
                seen[k] = seen.get(k, 0) + 1
    return sorted(k for k, n in seen.items() if n > 1 and k not in owned)


def _plural_tail(word: str) -> str:
    w = re.escape(word)
    if len(word) >= 3 and word.endswith("y") and word[-2] not in "aeiou":
        return re.escape(word[:-1]) + r"(?:y|ies)"
    if word.endswith(("s", "x", "z", "ch", "sh")):
        return w + r"(?:es)?"
    return w + r"s?"


def _key_pattern(key: str) -> re.Pattern[str]:
    parts = key.split()
    body = [re.escape(p) for p in parts[:-1]] + [_plural_tail(parts[-1])]
    return re.compile(r"(?<![A-Za-z0-9'])" + r"[^A-Za-z0-9']+".join(body) + r"(?![A-Za-z0-9'])")


def _grow(low: str, a: int, b: int, name_words: set[str], taken) -> tuple[int, int]:
    """Stretch [a, b) over neighbouring words that are also in the thing's name."""
    while True:
        m = re.search(r"([A-Za-z0-9']+)[ \t]+$", low[:a])
        if not m or m.group(1) not in name_words or m.group(1) in _SKIP:
            break
        na = m.start(1)
        if any(na < y and x < b for x, y in taken):
            break
        a = na
    while True:
        m = re.match(r"[ \t]+([A-Za-z0-9']+)", low[b:])
        if not m or m.group(1) not in name_words or m.group(1) in _SKIP:
            break
        nb = b + m.end(1)
        if any(a < y and x < nb for x, y in taken):
            break
        b = nb
    return a, b


def find_spans(
    prose: str,
    things: list[Candidate],
    place_name: str = "",
    *,
    keys: dict[str, list[str]] | None = None,
) -> list[dict]:
    """Non-overlapping spans ``{start, end, ref, how}`` over *prose* (plain text)."""
    keys = keys if keys is not None else keys_for(things, place_name)
    names = {c.ref: set(_words(c.name)) for c in things}
    pairs = [(k, ref) for ref, ks in keys.items() for k in ks]
    pairs.sort(key=lambda kr: (-len(kr[0]), kr[0]))
    taken: list[tuple[int, int]] = []
    spans: list[dict] = []
    low = prose.casefold() if len(prose.casefold()) == len(prose) else prose.lower()
    for key, ref in pairs:
        for m in _key_pattern(key).finditer(low):
            a, b = m.start(), m.end()
            if any(a < y and x < b for x, y in taken):
                continue
            a, b = _grow(low, a, b, names.get(ref, set()), taken)
            taken.append((a, b))
            spans.append({"start": a, "end": b, "ref": ref, "how": "auto", "key": key})
    spans.sort(key=lambda s: s["start"])
    return spans


def mentioned_refs(prose_source: str | None, things: list[Candidate], place_name: str = "") -> set[str]:
    return {s["ref"] for s in find_spans(plain_prose(prose_source), things, place_name)}


# ── render-time linking over prose HTML ────────────────────────────────────

_TAG = re.compile(r"(<[^>]*>)")
_TAG_NAME = re.compile(r"^<\s*(/?)\s*([a-zA-Z0-9]+)")
_VOID = frozenset("br hr img input meta link wbr".split())
# Never auto-link inside these (links, code, field labels, fence captions).
_NO_AUTO = frozenset("a button code pre figcaption dt".split())
_MARK = re.compile(r'class="pmark"\s+data-ref="([^"]*)"')


def resolve_ref(ref: str, things: list[Candidate]) -> Candidate | None:
    """A marker ref → one thing in the room: short ref, then name, then prime name."""
    want = " ".join(_words(ref))
    raw = (ref or "").strip().casefold()
    if not raw:
        return None
    for c in things:
        if c.ref.casefold() == raw or (c.id and c.id.casefold() == raw):
            return c
    for attr in ("name", "prime_name"):
        hits = [c for c in things if " ".join(_words(getattr(c, attr))) == want]
        if len(hits) == 1:
            return hits[0]
    return None


def _open_link(c: Candidate, how: str) -> str:
    q = lambda s: _html.escape(str(s), quote=True)  # noqa: E731
    person = " person" if (c.kind or "").lower() == "person" else ""
    return (
        f'<button type="button" class="plink paint {q(c.slot or "c6")}{person}" '
        f'data-line="{q("examine " + c.ref)}" data-card="{q(c.id)}" data-ref="{q(c.ref)}" '
        f'data-how="{how}" title="Look at {q(c.name)}">'
    )


def link_html(
    rendered: str, things: list[Candidate], place_name: str = ""
) -> tuple[str, set[str]]:
    """Wrap words in *rendered* prose HTML that name things in the room.

    Returns the new HTML and the refs that got a link (auto or marker).
    Text inside links, buttons, code and ``[[words|-]]`` is left alone.
    """
    if not rendered or not things:
        # markers still have to lose their wrapper even with nothing to link
        if "pmark" not in (rendered or ""):
            return rendered, set()
    by_ref = {c.ref: c for c in things}
    keys = keys_for(things, place_name)
    hit: set[str] = set()
    out: list[str] = []
    stack: list[tuple[str, bool, str]] = []  # (tag, blocks auto, close html)

    def blocked() -> bool:
        return any(b for _, b, _ in stack)

    for part in _TAG.split(rendered):
        if not part:
            continue
        if part.startswith("<"):
            m = _TAG_NAME.match(part)
            if not m:
                out.append(part)
                continue
            closing, name = m.group(1) == "/", m.group(2).lower()
            if name in _VOID or part.endswith("/>"):
                out.append(part)
                continue
            if closing:
                for i in range(len(stack) - 1, -1, -1):
                    if stack[i][0] == name:
                        close = stack[i][2]
                        del stack[i:]
                        out.append(close)
                        break
                else:
                    out.append(part)
                continue
            mark = _MARK.search(part) if name == "span" else None
            if mark:
                ref = _html.unescape(mark.group(1))
                if ref.strip() == "-":
                    out.append('<span class="nolink">')
                    stack.append((name, True, "</span>"))
                    continue
                c = resolve_ref(ref, things)
                if c is not None:
                    hit.add(c.ref)
                    out.append(_open_link(c, "marker"))
                    stack.append((name, True, "</button>"))
                    continue
                line = _html.escape("look at " + ref, quote=True)
                out.append(f'<button type="button" class="textlink" data-line="{line}">')
                stack.append((name, True, "</button>"))
                continue
            stack.append((name, name in _NO_AUTO, f"</{name}>"))
            out.append(part)
            continue
        if blocked() or not things:
            out.append(part)
            continue
        text = _html.unescape(part)
        spans = find_spans(text, things, place_name, keys=keys)
        if not spans:
            out.append(part)
            continue
        at = 0
        for s in spans:
            c = by_ref[s["ref"]]
            hit.add(c.ref)
            out.append(_html.escape(text[at : s["start"]], quote=False))
            out.append(_open_link(c, "auto") + _html.escape(text[s["start"] : s["end"]], quote=False) + "</button>")
            at = s["end"]
        out.append(_html.escape(text[at:], quote=False))
    return "".join(out), hit
