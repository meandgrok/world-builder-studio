"""@god vox/viz and consider → TPS shelf."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from world_studio.commands import dispatch
from world_studio.db import connect
from world_studio.format import plain
from world_studio.seed import seed_world_bootstrap
from world_studio.studio_text import render_studio_text
from world_studio.world import World
from world_studio import chronicle as ch
from world_studio import tps as tps_mod


def _world() -> World:
    tmp = tempfile.NamedTemporaryFile(suffix=".world.db", delete=False)
    tmp.close()
    conn = connect(Path(tmp.name))
    seed_world_bootstrap(conn)
    return World(conn)


class ConsiderTpsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world = _world()

    def test_consider_lands_on_tps_shelf(self) -> None:
        r = dispatch(self.world, "consider I am somewhere.")
        self.assertTrue(r.ok, msg=r.message)
        text = plain(r.message)
        self.assertIn("ECHO: I am somewhere.", text)
        self.assertIn("TPS", text)
        crates = ch.load_crates(self.world)
        self.assertEqual(len(crates), 1)
        self.assertEqual(crates[0].body, "I am somewhere.")
        shelf = tps_mod.get_tps(self.world, crates[0].tps_uid)
        self.assertIsNotNone(shelf)
        assert shelf is not None
        self.assertEqual(shelf.crates[0].crate_uid, crates[0].crate_uid)

    def test_consider_event_unix(self) -> None:
        r = dispatch(self.world, "consider I am somewhere -e -100000000")
        self.assertTrue(r.ok, msg=r.message)
        self.assertIn("u-100000000", plain(r.message))
        crate = ch.load_crates(self.world)[0]
        self.assertEqual(crate.event_unix, -100000000)
        shelf = tps_mod.get_tps(self.world, crate.tps_uid)
        self.assertIsNotNone(shelf)
        assert shelf is not None
        self.assertEqual(shelf.event_unix, -100000000)

    def test_body_flag_and_bare_error(self) -> None:
        r = dispatch(self.world, "consider -d the sky holds")
        self.assertEqual(ch.load_crates(self.world)[0].body, "the sky holds")
        bare = dispatch(self.world, "consider")
        self.assertNotIn("[01]", plain(bare.message))
        self.assertIn("consider", plain(bare.message).lower())

    def test_play_consider_does_not_write(self) -> None:
        self.world.mode = "play"
        before = len(ch.load_crates(self.world))
        r = dispatch(self.world, "consider hello")
        self.assertIn("reserved", plain(r.message).lower())
        self.assertEqual(len(ch.load_crates(self.world)), before)
        blocked = dispatch(self.world, "@god list")
        self.assertIn("Not in play", plain(blocked.message))


class GodmodeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world = _world()

    def test_edit_and_reset_face_slot_via_commit(self) -> None:
        from world_studio.god_cmds import commit_face_edit
        from world_studio.text_editor import MultilineSession

        sess = MultilineSession(kind="face_edit", studio=False, face_slot="consider-hint")
        r = commit_face_edit(self.world, sess, "Remember the shelf.")
        self.assertTrue(r.ok, msg=r.message)
        shown = plain(dispatch(self.world, "godmode show consider-hint").message)
        self.assertIn("Remember the shelf.", shown)
        reset = dispatch(self.world, "godmode reset consider-hint")
        self.assertTrue(reset.ok, msg=reset.message)
        shown2 = plain(dispatch(self.world, "godmode show consider-hint").message)
        self.assertNotIn("Remember the shelf.", shown2)

    def test_colorbank_and_paint(self) -> None:
        r = dispatch(self.world, "godmode edit colorbank C1 -> ff00aa")
        self.assertTrue(r.ok, msg=r.message)
        painted = render_studio_text("{c1}hi{/}", world=self.world)
        self.assertIn("#ff00aa", painted.lower())
        bad = dispatch(self.world, "godmode reset colorbank C99")
        self.assertIn("err", plain(bad.message).lower())

    def test_vox_viz_roundtrip(self) -> None:
        dispatch(self.world, "godmode edit colorbank C2 name Soft -> 112233")
        folder = Path(tempfile.mkdtemp())
        vox = folder / "face.vox.json"
        viz = folder / "colorbank.viz.json"
        self.assertTrue(dispatch(self.world, f"export vox {vox}").ok)
        self.assertTrue(dispatch(self.world, f"export viz {viz}").ok)
        dispatch(self.world, "godmode reset colorbank")
        imp = dispatch(self.world, f"import viz {viz}")
        self.assertTrue(imp.ok, msg=imp.message)
        painted = render_studio_text("{c2}x{/}", world=self.world)
        self.assertIn("#112233", painted.lower())

    def test_background_slot_is_not_a_paint_token(self) -> None:
        from world_studio.colorbank import load_background, resolve_token, screen_background

        r = dispatch(self.world, "godmode edit colorbank BG -> 112233")
        self.assertTrue(r.ok, msg=r.message)
        self.assertEqual(screen_background(self.world, default="#0a0a0c"), "#112233")
        slot = load_background(self.world)
        assert slot is not None
        self.assertEqual(slot.name, "Background")
        self.assertIsNone(resolve_token("bg", self.world))
        self.assertIsNone(resolve_token("BG", self.world))
        painted = render_studio_text("{bg}hi{/}", world=self.world)
        self.assertNotIn("#112233", painted.lower())
        named = dispatch(self.world, "godmode edit colorbank BG name Night")
        self.assertTrue(named.ok, msg=named.message)
        self.assertEqual(load_background(self.world).name, "Night")
        self.assertEqual(load_background(self.world).hex, "#112233")
        folder = Path(tempfile.mkdtemp())
        viz = folder / "colorbank.viz.json"
        self.assertTrue(dispatch(self.world, f"export viz {viz}").ok)
        dispatch(self.world, "godmode reset colorbank")
        self.assertIsNone(load_background(self.world))
        imp = dispatch(self.world, f"import viz {viz}")
        self.assertTrue(imp.ok, msg=imp.message)
        self.assertEqual(load_background(self.world).hex, "#112233")
        self.assertEqual(load_background(self.world).name, "Night")
        reset = dispatch(self.world, "godmode reset colorbank BG")
        self.assertTrue(reset.ok, msg=reset.message)
        self.assertIsNone(load_background(self.world))
        self.assertEqual(screen_background(self.world, default="#0000aa"), "#0000aa")

    def test_chrome_slots_wash_then_override(self) -> None:
        from world_studio.colorbank import load_chrome, resolve_chrome, resolve_token

        face = dict(field="#0a0a0c", log="#0e0e12", bar="#121218", cmd="#0c0c10", rail="#121218")
        plain_face = resolve_chrome(self.world, **face)
        self.assertEqual(plain_face["LOG"], "#0e0e12")
        self.assertEqual(plain_face["CMD"], "#0c0c10")

        wash = dispatch(self.world, "godmode edit colorbank BG -> 112233")
        self.assertTrue(wash.ok, msg=wash.message)
        washed = resolve_chrome(self.world, **face)
        self.assertEqual(set(washed.values()), {"#112233"})

        log = dispatch(self.world, "godmode edit colorbank LOG -> aabbcc")
        self.assertTrue(log.ok, msg=log.message)
        self.assertIsNone(resolve_token("log", self.world))
        mixed = resolve_chrome(self.world, **face)
        self.assertEqual(mixed["LOG"], "#aabbcc")
        self.assertEqual(mixed["BAR"], "#112233")
        self.assertEqual(mixed["CMD"], "#112233")
        self.assertEqual(load_chrome(self.world, "LOG").name, "Print-out")

        dispatch(self.world, "godmode reset colorbank LOG")
        self.assertIsNone(load_chrome(self.world, "LOG"))
        self.assertEqual(load_chrome(self.world, "BG").hex, "#112233")
        again = resolve_chrome(self.world, **face)
        self.assertEqual(again["LOG"], "#112233")
