"""WBS steps 1-3 (QA tickets A, D, E, F, G, H, J, K): first-five-minutes fixes,
clickable Play, build in place."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from world_studio.commands import dispatch
from world_studio.db import connect, get_meta
from world_studio.format import plain
from world_studio.seed import seed_world
from world_studio.web_api import unfinished
from world_studio.web_server import make_server
from world_studio.web_shelf import create_file, file_name
from world_studio.world import World

STATIC = Path(__file__).resolve().parents[1] / "src" / "world_studio" / "web_static"


def _blank() -> World:
    tmp = tempfile.NamedTemporaryFile(suffix=".world.db", delete=False)
    tmp.close()
    conn = connect(Path(tmp.name))
    seed_world(conn, flavor="empty")
    return World(conn)


def run(w: World, line: str):
    r = dispatch(w, line)
    return r, plain(r.message or "")


class NukeTests(unittest.TestCase):  # WBS·A
    def test_nuke_arms_then_erases_without_crashing(self) -> None:
        w = _blank()
        run(w, "dig Kitchen")
        run(w, "dig Kitchen")
        code = w.find_instances_by_name("Kitchen", kind="place")[1].ven_code
        r, msg = run(w, f"nuke {code}")
        self.assertNotIn("not defined", msg)
        self.assertIn("NUKE ARMED", msg)
        r, msg = run(w, f"purge ven {code} confirmed")
        self.assertNotIn("not defined", msg)
        self.assertEqual(len(w.find_instances_by_name("Kitchen", kind="place")), 1)


class DuplicatePlaceTests(unittest.TestCase):  # WBS·D
    def test_second_dig_warns_and_link_lists_choices(self) -> None:
        w = _blank()
        run(w, "dig Kitchen")
        _, msg = run(w, "dig Kitchen")
        self.assertIn("2 places are now called Kitchen", msg)
        _, msg = run(w, "link north -> Kitchen")
        self.assertIn("2 places are called 'Kitchen'", msg)
        refs = [w.short_ref_of(k.id) for k in w.find_instances_by_name("Kitchen", kind="place")]
        for ref in refs:
            self.assertIn(ref, msg)

    def test_link_accepts_instance_id(self) -> None:
        w = _blank()
        run(w, "dig Kitchen")
        run(w, "dig Kitchen")
        second = w.find_instances_by_name("Kitchen", kind="place")[1]
        _, msg = run(w, f"link north -> {second.id}")
        self.assertIn("Linked", msg)
        loc = w.player_location()
        self.assertEqual(w.exits(loc.id)[0]["to_instance_id"], second.id)


class BlankWorldTitleTests(unittest.TestCase):  # WBS·E, F
    def test_new_file_is_titled_with_the_typed_name(self) -> None:
        lib = Path(tempfile.mkdtemp())
        path = create_file(lib, "stranger-test", seed="empty")
        conn = connect(path)
        self.assertEqual(get_meta(conn, "world_name"), "stranger-test")
        conn.close()

    def test_empty_file_name_has_a_plain_message(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            file_name("   ")
        self.assertIn("Type a name", str(ctx.exception))

    def test_dialog_keeps_open_and_says_so(self) -> None:
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("function newError(", app)
        self.assertIn('newError("Type a name for the new world file.")', app)


class DigTests(unittest.TestCase):  # WBS·G
    def test_dig_place_keeps_description(self) -> None:
        w = _blank()
        _, msg = run(w, "dig Garden | Roses everywhere.")
        g = w.find_instances_by_name("Garden", kind="place")[0]
        self.assertIn("Roses everywhere.", g.description)
        self.assertIn("You are still in", msg)

    def test_unfinished_lists_a_new_place_once(self) -> None:
        w = _blank()
        run(w, "dig Garden")
        rows = [r for r in unfinished(w) if r["name"] == "Garden"]
        self.assertEqual(len(rows), 1)
        self.assertIn("no description", rows[0]["why"])
        self.assertIn("no paths", rows[0]["why"])

    def test_dig_form_sends_place_description(self) -> None:
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertNotIn('label: "Description", type: "textarea", show: (v) => v.kind !== "place"', app)
        self.assertIn('if (pdesc) line += " | " + pdesc;', app)


class EveryCommandAnswersTests(unittest.TestCase):  # WBS·H
    def test_typo_unknown_save_and_direction_all_answer(self) -> None:
        w = _blank()
        for line in ("lok", "save", "n", "zzzz"):
            _, msg = run(w, line)
            self.assertTrue(msg.strip(), line)
        self.assertIn("Did you mean look", run(w, "lok")[1])
        run(w, "dig Garden")
        run(w, "link north -> Garden both")
        _, msg = run(w, "n")
        self.assertEqual(w.player_location().name, "Garden")

    def test_describe_is_an_alias_in_build(self) -> None:
        w = _blank()
        run(w, "describe A quiet first room.")
        self.assertIn("A quiet first room.", w.player_location().description or "")

    def test_page_never_drops_a_one_line_reply(self) -> None:
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("function quietPrintout(html, peel)", app)
        self.assertIn("let sendChain = Promise.resolve();", app)


class PlayTests(unittest.TestCase):  # WBS·J
    def test_play_page_shows_lit_chips_and_scrubs_ids(self) -> None:
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("function addPlayScene(", app)
        self.assertNotIn("const listed = (item) =>", app)
        self.assertIn("function playScrub(", app)
        self.assertIn("function playIntro(", app)
        css = (STATIC / "v2.css").read_text(encoding="utf-8")
        self.assertIn(".play-chip", css)

    def test_play_from_here_and_new_game_start(self) -> None:
        lib = Path(tempfile.mkdtemp())
        home = Path(tempfile.mkdtemp())
        import os

        old = os.environ.get("HOME")
        os.environ["HOME"] = str(home)
        try:
            path = create_file(lib, "lane", seed="empty")
            w = World(connect(path))
            run(w, "dig Garden")
            run(w, "link north -> Garden both")
            run(w, "n")  # builder now stands in Garden
            garden = w.player_location().id
            w.conn.close()
            httpd = make_server(None, None, "127.0.0.1", 0, library=lib)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{httpd.server_address[1]}"

            def post(p, body):
                req = urllib.request.Request(base + p, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req) as res:
                    return json.loads(res.read())

            fresh = post("/api/open", {"name": "lane", "mode": "play"})
            self.assertEqual(fresh["scene"]["place"]["name"], "First Place")  # start, not the builder's spot
            here = post("/api/open", {"name": "lane", "mode": "play", "from": garden})
            self.assertEqual(here["scene"]["place"]["name"], "Garden")
            self.assertEqual(here["scene"]["title"], "lane")
            httpd.shutdown()
        finally:
            if old is not None:
                os.environ["HOME"] = old


class BuildInPlaceTests(unittest.TestCase):  # WBS·K
    def test_page_has_quick_bar_undo_autosave_play_here(self) -> None:
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        for bit in ('data-quick="place"', 'data-quick="exit"', 'data-quick="thing"', 'data-quick="person"',
                    'id="undo-btn"', 'id="autosave"', 'id="play-here"', ">Templates</button>", ">Copy here</button>"):
            self.assertIn(bit, page)
        self.assertNotIn(">VEN Table<", page)

    def test_inspector_and_pickers(self) -> None:
        v2 = (STATIC / "v2.js").read_text(encoding="utf-8")
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("async function openInspector(", v2)
        self.assertIn("function openExitInspector(", v2)
        self.assertIn('pickOrText("place", "To", pickLists.places', app)
        self.assertIn('pickOrText("ven", "Template", pickLists.primes', app)
        self.assertIn('pickOrText("name", "Folio", pickLists.folios', app)
        self.assertIn('String(event.key).toLowerCase() !== "b"', app)

    def test_new_css_uses_skin_variables_only(self) -> None:
        css = (STATIC / "v2.css").read_text(encoding="utf-8")
        tail = css[css.index("steps 1-3"):]
        import re

        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b", tail))


# ── QA leftovers on 8946bf3 (WBS·A, D, H, J, K) ──────────────────────────


def _turn(w: World, line: str) -> str:
    from world_studio.web_face import turn

    return turn(w, line)["message"]


def _scrub(html_lines: list[str]) -> list[str]:
    """Run app.js's own playScrub in node on each html reply; returns plain text."""
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node not installed")
    script = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[1], 'utf8');
function grab(name) {
  const i = src.indexOf('function ' + name + '(');
  let d = 0;
  for (let k = src.indexOf('{', i); k < src.length; k++) {
    if (src[k] === '{') d++;
    if (src[k] === '}' && --d === 0) return src.slice(i, k + 1);
  }
}
const re = src.match(/const PLAY_ID_RE = .*;/)[0];
const fn = new Function(re + grab('htmlPlain') + grab('playScrub') + ' return [playScrub, htmlPlain];');
const [playScrub, htmlPlain] = fn();
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(input.map((h) => htmlPlain(playScrub(h)))));
"""
    out = subprocess.run(
        [node, "-e", script, str(STATIC / "app.js")],
        input=json.dumps(html_lines),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(out.stdout)


class QANukeRefTests(unittest.TestCase):  # WBS·A, D
    def test_help_nuke_and_purge_exist(self) -> None:
        w = _blank()
        for line in ("help nuke", "help purge"):
            _, text = run(w, line)
            self.assertNotIn("Unknown help term", text)
            self.assertIn("confirmed", text)

    def test_nuke_takes_the_ref_the_app_shows(self) -> None:
        w = _blank()
        run(w, "dig Kitchen")
        _, warn = run(w, "dig Kitchen")
        self.assertIn("#PLC-003-0001", warn)
        _, armed = run(w, "nuke #PLC-003-0001")
        self.assertIn("NUKE ARMED", armed)
        _, gone = run(w, "nuke #PLC-003-0001 confirmed")
        self.assertIn("Nuked", gone)
        self.assertEqual(len([v for v in w.list_vens() if v.name == "Kitchen"]), 1)

    def test_purge_takes_a_ref_without_hash(self) -> None:
        w = _blank()
        run(w, "dig Pantry")
        run(w, "dig Pantry")
        _, gone = run(w, "purge ven PLC-003-0001 confirmed")
        self.assertIn("Nuked", gone)
        self.assertEqual(len([v for v in w.list_vens() if v.name == "Pantry"]), 1)


class QAPlayTextTests(unittest.TestCase):  # WBS·H, J
    def _play_world(self) -> World:
        w = _blank()
        run(w, "dig Kitchen")
        run(w, "link north -> Kitchen both")
        run(w, "dig thing Spoon | A dented tin spoon.")
        w.mode = "play"
        return w

    def test_x_thing_examines_and_bare_x_lists_paths(self) -> None:
        w = self._play_world()
        _, text = run(w, "x Spoon")
        self.assertIn("A dented tin spoon.", text)
        self.assertNotIn("Paths", text)
        _, bare = run(w, "x")
        self.assertIn("Paths", bare)

    def test_play_scrub_keeps_player_words_and_hides_builder_words(self) -> None:
        from world_studio.web_face import turn

        w = self._play_world()
        lines = ["take", "look", "take Spoon", "inv", "drop Spoon", "locate", "paths"]
        html = [turn(w, line)["html"] for line in lines]
        shown = dict(zip(lines, _scrub(html)))
        self.assertIn("Take what?", shown["take"])
        self.assertNotIn("[when", shown["take"])
        for line, text in shown.items():
            self.assertNotIn("sp \u00b7", text, line)
            self.assertNotIn("story @", text, line)
            self.assertNotIn("Spoon  Spoon", text, line)
            self.assertNotIn("Spoon Spoon", text, line)
        self.assertIn("north", shown["paths"])
        self.assertIn("Dropped \u00b7 Spoon", shown["drop Spoon"])
        self.assertNotIn("(KITCHEN)", shown["locate"])
        self.assertNotIn("FIRST-PLACE", shown["locate"])

    def test_carried_chips_offer_drop(self) -> None:
        js = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("itemPlayChips(scene.inventory || [], true)", js)
        self.assertIn('actionOf(item, "Drop")', js)


class QABuildTests(unittest.TestCase):  # WBS·K
    def test_link_both_names_the_way_back_opposite(self) -> None:
        from world_studio.commands import opposite_exit

        pairs = {"north": "south", "east": "west", "up": "down", "in": "out", "n": "s",
                 "e": "w", "ne": "sw", "nw": "se", "u": "d", "North Door": "South Door"}
        for way, back in pairs.items():
            self.assertEqual(opposite_exit(way), back)
            self.assertEqual(opposite_exit(back), way)
        self.assertEqual(opposite_exit("garden gate"), "garden gate")

    def test_link_both_walks_back_by_the_opposite_way(self) -> None:
        w = _blank()
        start = w.player_location().name
        run(w, "dig Kitchen")
        _, linked = run(w, "link north -> Kitchen both")
        self.assertIn("way back: south", linked)
        run(w, "n")
        self.assertEqual(w.player_location().name, "Kitchen")
        run(w, "s")
        self.assertEqual(w.player_location().name, start)
        _, gone = run(w, "unlink north both")
        self.assertIn("reverse 'south'", gone)

    def test_typed_create_places_a_copy_here(self) -> None:
        w = _blank()
        text = _turn(w, "create person Mira | A traveler.")
        self.assertIn("is here", text)
        here = [i.name for i in w.contents(w.player_location().id)]
        self.assertIn("Mira", here)
        _turn(w, "create place Attic")
        self.assertNotIn("Attic", [i.name for i in w.contents(w.player_location().id)])

    def test_reclaim_by_copy_id(self) -> None:
        w = _blank()
        run(w, "dig thing Spoon")
        spoon = [i for i in w.contents(w.player_location().id) if i.name == "Spoon"][0]
        run(w, "despawn Spoon")
        _, back = run(w, "reclaim " + spoon.id)
        self.assertIn("Reclaimed", back)

    def test_put_away_title_and_pickers(self) -> None:
        js = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertNotIn('title: "Despawn"', js)
        self.assertIn('title: "Put away"', js)
        self.assertIn('pickOrText("name", "Thing", pickLists.lost', js)
        self.assertIn('pickOrText("name", "Name", pickLists.primes.concat(pickLists.copies)', js)


if __name__ == "__main__":
    unittest.main()
