"""The written manual, as HTML for the help window.

The chapters already live in docs/manual. This reads those files.
It does not copy them into another book.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

MANUAL = Path(__file__).resolve().parents[2] / "docs" / "manual"

# Order is the manual's own table of contents. index.md is the front page.
CHAPTERS: tuple[str, ...] = (
    "index",
    "01-what-it-is",
    "02-start",
    "03-walk",
    "04-things-and-people",
    "05-read",
    "06-build",
    "07-mint",
    "08-layers-and-history",
    "09-office",
    "10-god-and-tps",
    "11-packs-undo-laws",
    "12-command-index",
)

_TOKEN = re.compile(
    r"`([^`]+)`"
    r"|\*\*([^*]+)\*\*"
    r"|\[([^\]]+)\]\(([^)]+)\)"
    r"|(?<![\w`])_([^_\n]+)_(?![\w`])"
)
_FENCE = re.compile(r"^```")
_HEAD = re.compile(r"^(#{1,3})\s+(.+)$")
_OL = re.compile(r"^\d+\.\s+")
_RULE = re.compile(r"^-{3,}\s*$")
_SEP = re.compile(r"^:?-{3,}:?$")


def chapter_ids() -> tuple[str, ...]:
    return CHAPTERS


def _path(chapter_id: str) -> Path | None:
    if chapter_id not in CHAPTERS:
        return None
    path = MANUAL / f"{chapter_id}.md"
    if not path.is_file():
        return None
    return path


def _strip_front(text: str) -> str:
    if not text.startswith("---"):
        return text
    end = text.find("\n---", 3)
    if end < 0:
        return text
    return text[end + 4 :].lstrip("\n")


def _read(chapter_id: str) -> str:
    path = _path(chapter_id)
    if path is None:
        raise KeyError(chapter_id)
    return _strip_front(path.read_text(encoding="utf-8"))


def _title(body: str, chapter_id: str) -> str:
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return chapter_id


def _chapter_href(target: str) -> str:
    leaf = target.split("#", 1)[0].strip()
    leaf = leaf.rsplit("/", 1)[-1]
    if leaf.lower() in ("readme.md", "index.md"):
        return "#index"
    if leaf.endswith(".md"):
        stem = leaf[: -len(".md")]
        if stem in CHAPTERS:
            return "#" + stem
    return ""


def _inline(raw: str) -> str:
    out: list[str] = []
    pos = 0
    for match in _TOKEN.finditer(raw):
        out.append(html.escape(raw[pos : match.start()]))
        if match.group(1) is not None:
            out.append("<code>" + html.escape(match.group(1)) + "</code>")
        elif match.group(2) is not None:
            out.append("<strong>" + html.escape(match.group(2)) + "</strong>")
        elif match.group(3) is not None:
            href = _chapter_href(match.group(4))
            label = html.escape(match.group(3))
            if href:
                out.append(f'<a href="{html.escape(href, quote=True)}">{label}</a>')
            else:
                out.append(label)
        else:
            out.append("<em>" + html.escape(match.group(5)) + "</em>")
        pos = match.end()
    out.append(html.escape(raw[pos:]))
    return "".join(out)


def _cells(line: str) -> list[str]:
    raw = line.strip()
    if raw.startswith("|"):
        raw = raw[1:]
    if raw.endswith("|"):
        raw = raw[:-1]
    return [cell.strip() for cell in raw.split("|")]


def _is_rule_row(line: str) -> bool:
    if not line.strip().startswith("|"):
        return False
    return all(_SEP.match(cell) for cell in _cells(line))


def render_markdown(body: str) -> str:
    """The subset the manual uses: headings, lists, tables, fences, links."""
    lines = body.replace("\r\n", "\n").split("\n")
    blocks: list[str] = []
    i = 0
    n = len(lines)

    def paragraph(buf: list[str]) -> None:
        text = " ".join(part.strip() for part in buf if part.strip())
        if text:
            blocks.append("<p>" + _inline(text) + "</p>")

    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if _FENCE.match(line):
            i += 1
            chunk: list[str] = []
            while i < n and not _FENCE.match(lines[i]):
                chunk.append(lines[i])
                i += 1
            if i < n:
                i += 1
            blocks.append("<pre><code>" + html.escape("\n".join(chunk)) + "</code></pre>")
            continue
        head = _HEAD.match(line)
        if head:
            level = len(head.group(1))
            blocks.append(f"<h{level}>" + _inline(head.group(2).strip()) + f"</h{level}>")
            i += 1
            continue
        if _RULE.match(line.strip()):
            blocks.append("<hr>")
            i += 1
            continue
        if line.startswith("|"):
            rows: list[str] = []
            while i < n and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            body_rows = [row for row in rows if not _is_rule_row(row)]
            if body_rows:
                head_cells = _cells(body_rows[0])
                parts = ["<table><thead><tr>"]
                for cell in head_cells:
                    parts.append("<th>" + _inline(cell) + "</th>")
                parts.append("</tr></thead><tbody>")
                for row in body_rows[1:]:
                    parts.append("<tr>")
                    for cell in _cells(row):
                        parts.append("<td>" + _inline(cell) + "</td>")
                    parts.append("</tr>")
                parts.append("</tbody></table>")
                blocks.append("".join(parts))
            continue
        if line.startswith("- ") or line.startswith("* "):
            items: list[str] = []
            while i < n and (lines[i].startswith("- ") or lines[i].startswith("* ")):
                items.append(lines[i][2:].strip())
                i += 1
            blocks.append("<ul>" + "".join("<li>" + _inline(item) + "</li>" for item in items) + "</ul>")
            continue
        if _OL.match(line):
            items = []
            while i < n and _OL.match(lines[i]):
                items.append(_OL.sub("", lines[i], count=1).strip())
                i += 1
            blocks.append("<ol>" + "".join("<li>" + _inline(item) + "</li>" for item in items) + "</ol>")
            continue
        buf = [line]
        i += 1
        while i < n and lines[i].strip() and not (
            _FENCE.match(lines[i])
            or _HEAD.match(lines[i])
            or lines[i].startswith("|")
            or lines[i].startswith("- ")
            or lines[i].startswith("* ")
            or _OL.match(lines[i])
            or _RULE.match(lines[i].strip())
        ):
            buf.append(lines[i])
            i += 1
        paragraph(buf)
    return "\n".join(blocks)


def list_chapters() -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    for chapter_id in CHAPTERS:
        try:
            body = _read(chapter_id)
        except KeyError:
            continue
        found.append({"id": chapter_id, "title": _title(body, chapter_id)})
    return found


def chapter_html(chapter_id: str) -> dict[str, str]:
    body = _read(chapter_id)
    title = _title(body, chapter_id)
    return {"id": chapter_id, "title": title, "html": render_markdown(body)}
