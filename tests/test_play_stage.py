"""Parser, scene nesting, and folio-drawer GUI for a playable room loop."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from world_studio.commands import dispatch
from world_studio.db import connect
from world_studio.format import plain
from world_studio.ids import peel_leading_article
from world_studio.seed import seed_world_classic as seed_world
from world_studio.web_face import scene, turn
from world_studio.web_server import STATIC
from world_studio.world import World


def _world() -> World:
    tmp = tempfile.NamedTemporaryFile(suffix=".world.db", delete=False)
    tmp.close()
    conn = connect(Path(tmp.name))
    seed_world(conn)
    w = World(conn)
    assert dispatch(w, "create bin Simple Dresser").ok
    assert dispatch(w, "spawn simple-dresser").ok
    assert dispatch(w, "create bin Dresser Drawer").ok
    assert dispatch(w, "spawn dresser-drawer").ok
    assert dispatch(w, "put Dresser Drawer in Simple Dresser").ok
    assert dispatch(w, "create thing KCD: Pocket Detective").ok
    assert dispatch(w, "spawn kcd-pocket-detective").ok
    rom = w.resolve_here_named("KCD: Pocket Detective")
    assert rom is not None
    w.set_ven_subtype(rom.ven_id, "rom")
    st = w.instance_state(rom.id)
    st["aliases"] = ["KDE", "KDE ROM"]
    w.set_instance_state(rom.id, st)
    assert dispatch(w, "put KCD: Pocket Detective in Dresser Drawer").ok
    assert dispatch(w, "create thing Simple Guest Bed").ok
    assert dispatch(w, "spawn simple-guest-bed").ok
    assert dispatch(w, "create bin Pile of Pillows").ok
    assert dispatch(w, "spawn pile-of-pillows").ok
    assert dispatch(w, "put Pile of Pillows in Simple Guest Bed").ok
    assert dispatch(w, "create thing Strange Cube").ok
    assert dispatch(w, "spawn strange-cube").ok
    cube = w.resolve_here_named("Strange Cube")
    assert cube is not None
    st = w.instance_state(cube.id)
    st["aliases"] = ["black box", "box"]
    w.set_instance_state(cube.id, st)
    assert dispatch(w, "put Strange Cube in Pile of Pillows").ok
    w.mode = "play"
    return w


def _by_name(cards, name):
    for c in cards or []:
        if c.get("name") == name:
            return c
        hit = _by_name(c.get("items") or [], name)
        if hit is not None:
            return hit
    return None


class PeelArticleTests(unittest.TestCase):
    def test_peels_the_a_an_my(self) -> None:
        self.assertEqual(peel_leading_article("the drawer"), "drawer")
        self.assertEqual(peel_leading_article("The Drawer"), "Drawer")
        self.assertEqual(peel_leading_article("a rom"), "rom")
        self.assertEqual(peel_leading_article("an apple"), "apple")
        self.assertEqual(peel_leading_article("my key"), "key")
        self.assertEqual(peel_leading_article("drawer"), "drawer")


class PlayStageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world = _world()

    def test_open_bin_looks_inside(self) -> None:
        r = dispatch(self.world, "open drawer")
        self.assertTrue(r.ok, r.message)
        msg = plain(r.message)
        self.assertIn("Dresser Drawer", msg)
        self.assertIn("KCD: Pocket Detective", msg)
        self.assertNotIn("No folio matching", msg)

    def test_open_dresser_prefers_furniture(self) -> None:
        r = dispatch(self.world, "examine dresser")
        self.assertTrue(r.ok, r.message)
        msg = plain(r.message)
        self.assertIn("Simple Dresser", msg)
        self.assertNotIn("Ambiguous", msg)
        # looking at the furniture still lists the drawer inside
        self.assertIn("Dresser Drawer", msg)

    def test_take_rom_aliases_and_articles(self) -> None:
        for line in (
            "take rom from the drawer",
            "take the KDE ROM from Dresser Drawer",
            "take KDE from drawer",
            "take game from the Dresser Drawer",
        ):
            w = _world()
            r = dispatch(w, line)
            self.assertTrue(r.ok, f"{line}: {r.message}")
            self.assertIn("Taken", plain(r.message), msg=f"{line}: {r.message}")
            inv = plain(dispatch(w, "inv").message)
            self.assertIn("KCD: Pocket Detective", inv)

    def test_black_box_alias_and_put_in_cube(self) -> None:
        w = self.world
        r = dispatch(w, "take rom from drawer")
        self.assertIn("Taken", plain(r.message), r.message)
        r = dispatch(w, "put the rom in the black box")
        self.assertTrue(r.ok, r.message)
        self.assertIn("Strange Cube", plain(r.message))
        cube = w.resolve_here_named("cube")
        self.assertIsNotNone(cube)
        names = [c.name for c in w.contents(cube.id)]
        self.assertTrue(any("Pocket Detective" in n for n in names), names)

    def test_scene_nests_rom_and_cube_with_real_take(self) -> None:
        snap = scene(self.world)
        dresser = _by_name(snap["bins"], "Simple Dresser")
        self.assertIsNotNone(dresser)
        drawer = _by_name([dresser], "Dresser Drawer")
        self.assertIsNotNone(drawer)
        rom = _by_name([drawer], "KCD: Pocket Detective")
        self.assertIsNotNone(rom)
        take = next(a for a in rom["actions"] if a["label"] == "Take")
        self.assertEqual(take["line"], f"take {rom['ref']} from {drawer['ref']}")
        self.assertTrue(any(a["label"] == "Open" for a in drawer["actions"]))
        bed = _by_name(snap["here"], "Simple Guest Bed")
        self.assertIsNotNone(bed, snap["here"])
        cube = _by_name([bed], "Strange Cube")
        self.assertIsNotNone(cube)
        pillows = _by_name([bed], "Pile of Pillows")
        self.assertIsNotNone(pillows)
        take_c = next(a for a in cube["actions"] if a["label"] == "Take")
        self.assertEqual(take_c["line"], f"take {cube['ref']} from {pillows['ref']}")

    def test_drop_appears_on_the_scene(self) -> None:
        dispatch(self.world, "take rom from drawer")
        r = turn(self.world, "drop the rom")
        self.assertTrue(r["ok"], r["message"])
        self.assertIn("Dropped", r.get("message") or "")
        names = [c["name"] for c in r["scene"]["here"]]
        self.assertIn("KCD: Pocket Detective", names)

    def test_folio_is_a_side_drawer_in_css(self) -> None:
        css = (STATIC / "app.css").read_text(encoding="utf-8")
        self.assertIn("width: min(28rem, 92vw)", css)
        self.assertIn("body.folio-open", css)
        self.assertIn("padding-right: min(28rem, 92vw)", css)
        start = css.find("width: min(28rem, 92vw)")
        block = css[max(0, start - 200) : start + 200]
        self.assertIn("right: 0", block)
        self.assertNotIn("inset: 0", block)


if __name__ == "__main__":
    unittest.main()
