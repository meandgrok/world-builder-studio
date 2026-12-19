"""Look / card header: one small-caps kicker row, kind tag, no repeated title.

Scratch worlds only. Nothing touches worlds/.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from world_studio.commands import dispatch
from world_studio.db import connect
from world_studio.format import plain
from world_studio.seed import seed_world_void
from world_studio.web_api import item_card
from world_studio.web_server import STATIC
from world_studio.world import World


def _void() -> World:
    tmp = tempfile.NamedTemporaryFile(suffix=".world.db", delete=False)
    tmp.close()
    conn = connect(Path(tmp.name))
    seed_world_void(conn)
    return World(conn)


class CardHeadMarkupTests(unittest.TestCase):
    def test_look_and_card_share_the_one_row_header(self) -> None:
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        v2 = (STATIC / "v2.js").read_text(encoding="utf-8")
        css = (STATIC / "v2.css").read_text(encoding="utf-8")
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertIn("function peelLookChrome(", app)
        self.assertIn("function appendLookMeta(", app)
        self.assertIn("function lookHeadHtml(", app)
        self.assertIn('className = "look-kicker"', app)
        self.assertIn('className = "look-tag"', app)
        self.assertIn('className = "look-prime"', app)
        self.assertNotIn('class="look-context"', app)
        self.assertIn("appendLookMeta(head, info, title)", app)
        self.assertIn("lookHeadHtml(", app)
        self.assertIn('class: "look-kicker"', v2)
        self.assertIn('class: "look-tag"', v2)
        self.assertIn(".look-kicker", css)
        self.assertIn(".look-tag", css)
        self.assertIn("?v=2.1.4-bloomloop", page)


class ExamineContextTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world = _void()

    def test_examine_drops_empty_realm_and_timeline_placeholders(self) -> None:
        self.assertTrue(dispatch(self.world, "create sense Almost Last Call | A last call hanging in the air.").ok)
        self.assertTrue(dispatch(self.world, "spawn almost-last-call").ok)
        text = plain(dispatch(self.world, "examine almost-last-call").message)
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        self.assertEqual(lines[0], "Almost Last Call")
        self.assertTrue(lines[1].startswith("sense"), lines[1])
        self.assertNotIn("|", lines[1])
        self.assertNotIn("—", lines[1])
        self.assertNotIn("–", lines[1])

    def test_item_card_exposes_optional_layers_and_prime_name(self) -> None:
        self.assertTrue(dispatch(self.world, "create thing Single Flower | A rose.").ok)
        self.assertTrue(dispatch(self.world, "spawn single-flower").ok)
        inst = next(i for i in self.world.list_instances_of_kind("thing") if "flower" in (i.name or "").lower())
        card = item_card(self.world, inst.id)
        self.assertEqual(card["name"], "Single Flower")
        self.assertEqual(card["kind"], "thing")
        self.assertIn("realm", card)
        self.assertIn("timeline", card)
        self.assertIsInstance(card["realm"], str)
        self.assertIsInstance(card["timeline"], str)
        self.assertTrue(card["prime"])
        self.assertEqual(card["prime"]["name"], "Single Flower")
        self.world.set_name_override(inst.id, "Night Bloom")
        renamed = item_card(self.world, inst.id)
        self.assertEqual(renamed["name"], "Night Bloom")
        self.assertTrue(renamed["name_override"])
        self.assertEqual(renamed["prime"]["name"], "Single Flower")


if __name__ == "__main__":
    unittest.main()
