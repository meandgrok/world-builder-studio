"""Studio text → HTML for the browser face.

Paint classes are viz slots (``c1``–``c8``). Hex lives in the bank, not here.
"""

from __future__ import annotations

import re
from html import escape

from .colorbank import author_slot, normalize_code
from .studio_text import (
    _BARE_URL_RE,
    _BOLD_RE,
    _CODE_RE,
    _COLOR_SPAN_RE,
    _FENCE_CLOSE_RE,
    _FENCE_OPEN_RE,
    _HEADING_RE,
    _ITALIC_RE,
    italic_gap,
    italic_inner,
    _MD_LINK_RE,
    _RULE_RE,
    _WIKI_RE,
    _field_row_match,
    _split_bare_url,
    _split_frontmatter,
    detect_format,
    is_openable_url,
)

_EMPTY = '<p class="muted">(no description)</p>'


def body_html(text: str | None, world=None) -> str:
    """Render a stored description or leaf. Unknown color names stay literal text."""
    if text is None or not str(text).strip():
        return _EMPTY
    mode, body = detect_format(text)
    if mode != "studio":
        return _plain_html(str(text))
    if not body.strip():
        return _EMPTY
    return _studio_html(body, world)


def _plain_html(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return _EMPTY
    parts = re.split(r"\n\s*\n", text)
    chunks = []
    for part in parts:
        lines = "<br>\n".join(escape(ln) for ln in part.split("\n"))
        chunks.append(f"<p>{lines}</p>")
    return "\n".join(chunks)


def _studio_html(source: str, world) -> str:
    text = source.replace("\r\n", "\n").replace("\r", "\n")
    meta, body = _split_frontmatter(text)
    parts: list[str] = []
    if meta:
        parts.append(_fields_html(list(meta.items()), world, term=True))
    lines = body.split("\n")
    i = 0
    n = len(lines)
    para: list[str] = []

    def flush() -> None:
        nonlocal para
        if para:
            parts.append("<p>" + "<br>\n".join(para) + "</p>")
            para = []

    while i < n:
        line = lines[i]
        fence = _FENCE_OPEN_RE.match(line)
        if fence:
            flush()
            buf: list[str] = []
            i += 1
            while i < n and not _FENCE_CLOSE_RE.match(lines[i]):
                buf.append(lines[i])
                i += 1
            if i < n:
                i += 1
            kind = fence.group(1) or "seed"
            parts.append(
                "<figure class=\"fence\">"
                f"<figcaption>{escape(kind)}</figcaption>"
                f"<pre>{escape(chr(10).join(buf))}</pre></figure>"
            )
            continue
        if _RULE_RE.match(line) and line.strip():
            flush()
            parts.append("<hr>")
            i += 1
            continue
        heading = _HEADING_RE.match(line)
        if heading:
            flush()
            level = min(len(heading.group(1)), 3)
            title = _inline(heading.group(2).strip(), world)
            parts.append(f"<h{level}>{title}</h{level}>")
            i += 1
            continue
        if line.startswith("> "):
            flush()
            parts.append(f"<blockquote>{_inline(line[2:], world)}</blockquote>")
            i += 1
            continue
        if _field_row_match(line) is not None:
            flush()
            rows: list[tuple[str, str]] = []
            while i < n:
                got = _field_row_match(lines[i])
                if got is None:
                    break
                rows.append(got)
                i += 1
            parts.append(_fields_html(rows, world))
            continue
        if not line.strip():
            flush()
            i += 1
            continue
        para.append(_inline(line, world))
        i += 1
    flush()
    return "\n".join(parts) if parts else '<p class="muted">(empty)</p>'


def _fields_html(
    rows: list[tuple[str, str]],
    world,
    *,
    term: bool = False,
) -> str:
    bits = ['<dl class="fields">']
    for lab, val in rows:
        bits.append(f"<dt>{escape(str(lab))}</dt>")
        value = escape(str(val)) if term else _inline(str(val), world)
        bits.append(f"<dd>{value}</dd>")
    bits.append("</dl>")
    return "".join(bits)


def _inline(text: str, world, depth: int = 0) -> str:
    if not text:
        return ""
    found: tuple[re.Match[str], str] | None = None
    for kind, rx in (
        ("code", _CODE_RE),
        ("color", _COLOR_SPAN_RE),
        ("wiki", _WIKI_RE),
        ("md", _MD_LINK_RE),
        ("url", _BARE_URL_RE),
        ("bold", _BOLD_RE),
        ("italic", _ITALIC_RE),
    ):
        match = rx.search(text)
        if match is None:
            continue
        if found is None or match.start() < found[0].start():
            found = (match, kind)
    if found is None:
        return escape(text)
    match, kind = found
    head = escape(text[: match.start()])
    mid, end_at = _span(match, kind, world, depth)
    if mid is None:
        # Unknown color or unsafe URL: keep the source as text and move past it.
        return head + escape(match.group(0)) + _inline(text[match.end() :], world, depth)
    return head + mid + _inline(text[end_at:], world, depth)


def _span(match: re.Match[str], kind: str, world, depth: int) -> tuple[str | None, int]:
    if kind == "code":
        return f"<code>{escape(match.group(1))}</code>", match.end()
    if kind == "bold":
        return f"<strong>{escape(match.group(1))}</strong>", match.end()
    if kind == "italic":
        return f"<em>{escape(italic_inner(match))}</em>{escape(italic_gap(match))}", match.end()
    if kind == "wiki":
        name = match.group(1).strip()
        if "|" in name:
            # v2 explicit link: [[these words|REF]] or [[these words|-]].
            # The words show; the ref rides along for wordmatch.link_html.
            words, ref = (bit.strip() for bit in name.split("|", 1))
            inner = _inline(words, world, depth + 1) if depth < 4 else escape(words)
            return (
                f'<span class="pmark" data-ref="{escape(ref, quote=True)}">{inner}</span>'
            ), match.end()
        cmd = escape(f"wiki {name}", quote=True)
        return (
            f'<button type="button" class="textlink" data-line="{cmd}">'
            f"⟦{escape(name)}⟧</button>"
        ), match.end()
    if kind == "md":
        label, url = match.group(1), match.group(2)
        if not is_openable_url(url):
            return None, match.end()
        inner = _inline(label, world, depth + 1) if depth < 4 else escape(label)
        href = escape(url, quote=True)
        return (
            f'<a href="{href}" target="_blank" rel="noopener noreferrer">{inner}</a>'
        ), match.end()
    if kind == "url":
        url, trail = _split_bare_url(match.group(1))
        if not is_openable_url(url):
            return None, match.end()
        href = escape(url, quote=True)
        return (
            f'<a href="{href}" target="_blank" rel="noopener noreferrer">{escape(url)}</a>'
            + escape(trail)
        ), match.end()
    if kind == "color":
        name = match.group(1)
        slot = normalize_code(name) or author_slot(name)
        low = name.strip().lower()
        inner_src = match.group(2)
        inner = _inline(inner_src, world, depth + 1) if depth < 4 else escape(inner_src)
        if slot:
            return f'<span class="paint {slot.lower()}">{inner}</span>', match.end()
        if low == "dim":
            return f'<span class="muted">{inner}</span>', match.end()
        if low == "bright":
            return f"<strong>{inner}</strong>", match.end()
        return None, match.end()
    return None, match.end()
