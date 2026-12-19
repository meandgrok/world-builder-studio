"""Room prose links (Nov 12): placed things glow in the room's prose, and a look
prints in the room. Matching is render-time; the stored description is untouched.

Every world here is a temp seed. Nothing touches worlds/.
"""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from world_studio import web_api
from world_studio.db import connect
from world_studio.seed import seed_world_classic
from world_studio.web_face import scene, turn
from world_studio.web_html import body_html
from world_studio.web_server import STATIC
from world_studio.web_shelf import open_author
from world_studio.wordmatch import Candidate, find_spans, keys_for, link_html, resolve_ref


def _hits(prose: str, things: list[Candidate], place: str = "") -> dict[str, str]:
    """matched text → ref"""
    return {prose[s["start"] : s["end"]]: s["ref"] for s in find_spans(prose, things, place)}


FLOWER = Candidate("THG-1", "single flower", "prime flower", "rose", ("bloom",), id="i-1")


class MatchTests(unittest.TestCase):
    def test_own_name_case_insensitive_whole_words(self) -> None:
        got = _hits("A yard with a Single Flower blooming.", [FLOWER])
        self.assertEqual(got, {"Single Flower": "THG-1"})
        self.assertEqual(_hits("sunflowers and singleflower", [FLOWER]), {})

    def test_prime_subtype_and_tags(self) -> None:
        self.assertEqual(_hits("A prime flower.", [FLOWER]), {"prime flower": "THG-1"})
        self.assertEqual(_hits("One rose.", [FLOWER]), {"rose": "THG-1"})
        self.assertEqual(_hits("In bloom.", [FLOWER]), {"bloom": "THG-1"})
        self.assertEqual(_hits("Just a flower.", [FLOWER]), {"flower": "THG-1"})

    def test_plurals_optional(self) -> None:
        self.assertEqual(_hits("Roses everywhere.", [FLOWER]), {"Roses": "THG-1"})
        berry = Candidate("B", "berry", "Fruit")
        box = Candidate("X", "box", "Crate")
        self.assertEqual(_hits("berries in boxes", [berry, box]), {"berries": "B", "boxes": "X"})

    def test_longest_match_first_and_grows_over_name_words(self) -> None:
        got = _hits("with a single flower", [FLOWER])
        self.assertEqual(got, {"single flower": "THG-1"})
        ledger = Candidate("L", "Guest Ledger of the Wick", "Ledger")
        bed = Candidate("B", "Simple Guest Bed", "Bed")
        got = _hits("The guest ledger waits by the bed.", [ledger, bed])
        self.assertEqual(got, {"guest ledger": "L", "bed": "B"})

    def test_shared_key_is_ambiguous_but_names_still_win(self) -> None:
        a = Candidate("A", "red door", "Door")
        b = Candidate("B", "blue door", "Door")
        got = _hits("A red door and a door.", [a, b])
        self.assertEqual(got, {"red door": "A"})
        # a thing's own name beats another thing's tag
        lamp = Candidate("L", "lantern", "Lamp")
        tagged = Candidate("T", "hook", "Hook", tags=("lantern",))
        self.assertEqual(_hits("a lantern", [lamp, tagged]), {"lantern": "L"})

    def test_place_words_and_common_words_do_not_glow(self) -> None:
        exit_ = Candidate("E", "Exit Room 1A-100", "Threshold")
        mug = Candidate("M", "Last Mug", "Cup")
        got = _hits("A small room. At last it ends.", [exit_, mug], "Simple Starter Room")
        self.assertEqual(got, {})

    def test_keys_listed_longest_first(self) -> None:
        keys = keys_for([FLOWER])["THG-1"]
        self.assertEqual(keys[0], "single flower")
        self.assertEqual(keys, sorted(keys, key=lambda k: (-len(k), k)))


class LinkHtmlTests(unittest.TestCase):
    def test_wraps_text_but_not_inside_code_or_links(self) -> None:
        src = '<p>a single flower <code>flower</code> <a href="x">flower</a></p>'
        out, hit = link_html(src, [FLOWER])
        self.assertEqual(hit, {"THG-1"})
        self.assertEqual(out.count('class="plink'), 1)
        self.assertIn("<code>flower</code>", out)
        self.assertIn('data-line="examine THG-1"', out)
        self.assertIn('data-card="i-1"', out)
        self.assertIn("paint c6", out)

    def test_people_use_c9(self) -> None:
        p = Candidate("P", "Mirelle", "Innkeep", kind="person", slot="c9", id="p")
        out, _ = link_html("<p>Mirelle pours.</p>", [p])
        self.assertIn("paint c9 person", out)

    def test_entities_survive(self) -> None:
        out, _ = link_html("<p>Tom &amp; Jerry&#x27;s single flower &lt;3</p>", [FLOWER])
        self.assertIn("Tom &amp; Jerry's", out)
        self.assertIn("&lt;3", out)

    def test_markers_pipe_ref_and_never(self) -> None:
        html = body_html(".format: studio\n\n[[the red thing|THG-1]] and [[flower|-]] and [[ghost words|NOPE-9]].")
        self.assertIn('class="pmark"', html)
        out, hit = link_html(html, [FLOWER])
        self.assertEqual(hit, {"THG-1"})
        self.assertIn('data-how="marker"', out)
        self.assertIn(">the red thing</button>", out)
        self.assertIn('<span class="nolink">flower</span>', out)
        self.assertNotIn("|", re.sub(r"<[^>]+>", "", out))
        self.assertIn('data-line="look at NOPE-9"', out)

    def test_resolve_ref_by_short_ref_or_name(self) -> None:
        self.assertIs(resolve_ref("thg-1", [FLOWER]), FLOWER)
        self.assertIs(resolve_ref("Single Flower", [FLOWER]), FLOWER)
        self.assertIsNone(resolve_ref("other", [FLOWER]))


class SceneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lib = Path(tempfile.mkdtemp(prefix="wbs-plinks-"))
        path = self.lib / "scratch.world.db"
        conn = connect(path)
        seed_world_classic(conn)
        conn.close()
        self.world = open_author(path)

    def tearDown(self) -> None:
        try:
            self.world.conn.close()
        except Exception:
            pass

    def test_room_prose_links_placed_thing_and_stays_stored_plain(self) -> None:
        w = self.world
        web_api.add_prime(w, kind="thing", name="single flower", subtype="rose", place_here=True)
        web_api.add_prime(w, kind="thing", name="tin whistle", place_here=True)
        loc = w.player_location()
        text = "A quiet yard with a single flower blooming."
        w.set_description(loc.id, text)
        w.conn.commit()
        sc = scene(w)
        self.assertIn('class="plink paint c6"', sc["place"]["html"])
        self.assertIn(">single flower</button>", sc["place"]["html"])
        flags = {c["name"]: c["mentioned"] for c in sc["here"]}
        self.assertTrue(flags["single flower"])
        self.assertFalse(flags["tin whistle"])
        self.assertEqual(w.get_description_override(loc.id), text)
        card = next(c for c in sc["here"] if c["name"] == "single flower")
        self.assertEqual(card["subtype"], "rose")
        reply = turn(w, "examine " + card["ref"])
        self.assertTrue(reply["ok"])
        self.assertTrue(reply["html"].strip())
        reply = turn(w, "look at single flower")
        self.assertTrue(reply["ok"])


class PageTests(unittest.TestCase):
    def test_page_has_room_look_area_and_bumped_cache(self) -> None:
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="roomlook"', page)
        self.assertNotIn("v=2.1.0", page)
        js = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("function noteRoomLook", js)
        self.assertIn("chip.dataset.line", js)
        css = (STATIC / "v2.css").read_text(encoding="utf-8")
        self.assertIn("button.plink", css)
        self.assertNotRegex(css, r"(?<![\w-])#[0-9a-fA-F]{6}\b")


if __name__ == "__main__":
    unittest.main()
