"""Workbench layout: rail on the left, collapse/resize chrome, quieter printout, chips run.

Scratch markup checks only. Nothing touches worlds/.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from world_studio.web_server import STATIC


class LayoutMarkupTests(unittest.TestCase):
    def test_index_puts_the_rail_on_the_left_with_collapse_and_resize(self) -> None:
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        rail = page.find('id="rail"')
        stage = page.find('id="stage"')
        card = page.find('id="card2"')
        self.assertGreater(rail, 0)
        self.assertGreater(stage, rail)
        self.assertGreater(card, stage)
        self.assertIn('id="rail-toggle"', page)
        self.assertIn('id="card-toggle"', page)
        self.assertIn('id="rail-handle"', page)
        self.assertIn('id="card-handle"', page)
        self.assertIn('id="rail-body"', page)
        self.assertIn('id="card-body"', page)
        self.assertIn('role="separator"', page)
        self.assertIn("?v=2.1.4-bloomloop", page)
        self.assertNotIn("?v=2.1.2-layout", page)

    def test_suggest_chip_runs_the_mira_line(self) -> None:
        js = (STATIC / "app.js").read_text(encoding="utf-8")
        start = js.find("function paintSuggest(")
        end = js.find("function enterSession(")
        chunk = js[start:end]
        self.assertGreater(start, 0)
        self.assertIn("send(line);", chunk)
        self.assertNotIn("input.value = line;", chunk)
        self.assertIn("function quietPrintout(", js)
        self.assertIn("function peelLookChrome(", js)
        self.assertIn('class="look-deep"', js)
        self.assertIn("look-kicker", js)
        self.assertIn("look-tag", js)
        self.assertIn('className = "look-kicker"', js)
        self.assertIn('className = "look-tag"', js)
        self.assertNotIn('class="look-context"', js)
        self.assertIn("wbs.layout", js)
        self.assertIn("localStorage.setItem(LS", js)
        self.assertIn("ArrowLeft", js)

    def test_card_tucks_ven_details_into_a_disclosure(self) -> None:
        js = (STATIC / "v2.js").read_text(encoding="utf-8")
        self.assertIn('class: "card-deep"', js)
        self.assertIn('$("card-body")', js)
        self.assertIn('class: "look-kicker"', js)
        self.assertIn('class: "look-tag"', js)
        self.assertIn('class: "look-prime"', js)
        # kind lives in the tiny tag now, not a second title or the old kchip
        start = js.find("function renderCard()")
        chunk = js[start:start + 1800]
        self.assertIn('class: "look-kicker"', chunk)
        self.assertNotIn('class: "kchip"', chunk)
        self.assertNotIn('el("h3"', chunk)

    def test_new_styles_use_variables_not_raw_hex(self) -> None:
        css = (STATIC / "app.css").read_text(encoding="utf-8") + "\n" + (STATIC / "v2.css").read_text(encoding="utf-8")
        # only check the new pane / printout rules we added, not the pre-existing home :root
        start = css.find("/* ── workbench panes")
        if start < 0:
            start = css.find("#work {\n  display: grid;\n  --rail-w:")
        self.assertGreater(start, 0)
        added = css[start:]
        self.assertIn(".pane-handle", added)
        self.assertIn(".pane-toggle", added)
        self.assertIn("#work.rail-collapsed", added)
        self.assertIn("#work.card-collapsed", added)
        self.assertIn(".look-deep", added)
        self.assertIn(".card-deep", added)
        self.assertIn(".look-kicker", added)
        self.assertIn(".look-tag", added)
        self.assertIn(".look-prime", added)
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b", added))


if __name__ == "__main__":
    unittest.main()
