"""WBS v2 (Phase 0 + 1): shelf listing, JSON API, color variables, HTTP round trips.

Every world here is a temp seed or a temp copy. Nothing touches worlds/.
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from world_studio import web_api
from world_studio.colorbank import CODES, ColorSlot, load_bank, normalize_code, save_bank, set_chrome
from world_studio.commands import dispatch
from world_studio.db import connect, set_meta
from world_studio.format import kind_slot
from world_studio.seed import seed_world, seed_world_classic
from world_studio.web_face import contrast, ink_hex, scene, viz_css_vars, viz_vars, web_kind_slot
from world_studio.web_server import STATIC, make_server
from world_studio.web_shelf import _file_in_library, is_world_file, list_files, open_author
from world_studio.wordmatch import Candidate, find_spans, mentioned_refs
from world_studio.world import World


def _library() -> Path:
    return Path(tempfile.mkdtemp(prefix="wbs-v2-"))


def _seed(path: Path, flavor: str = "tavern", title: str | None = None) -> None:
    conn = connect(path)
    seed_world(conn, flavor=flavor)
    if title is not None:
        set_meta(conn, "world_name", title)
        conn.commit()
    conn.close()


def _studio(flavor: str = "classic") -> tuple[World, Path]:
    lib = _library()
    path = lib / "t.world.db"
    if flavor == "classic":
        conn = connect(path)
        seed_world_classic(conn)
        conn.close()
    else:
        _seed(path, flavor)
    return open_author(path), path


class ShelfTests(unittest.TestCase):
    def test_lists_files_without_world_db_suffix(self) -> None:
        lib = _library()
        _seed(lib / "Bloom", "tavern", title="Wick & Whisper")
        _seed(lib / "wick.world.db", "tavern", title="Wick & Whisper")
        _seed(lib / "BSG_Offices", "office")
        (lib / "notes.txt").write_text("not a world", encoding="utf-8")
        (lib / "Bloom-journal").write_bytes(b"")
        (lib / "Bloom.art").mkdir()
        before = {p.name: p.read_bytes() for p in lib.iterdir() if p.is_file()}
        rows = {r["name"]: r for r in list_files(lib)}
        self.assertEqual(set(rows), {"Bloom", "BSG_Offices", "wick.world.db"})
        # same title gets flagged so the cards show the file name
        self.assertTrue(rows["Bloom"]["same_title"])
        self.assertTrue(rows["wick.world.db"]["same_title"])
        self.assertFalse(rows["BSG_Offices"]["same_title"])
        self.assertGreater(rows["Bloom"]["counts"]["places"], 0)
        self.assertGreater(rows["Bloom"]["counts"]["primes"], 0)
        self.assertGreater(rows["Bloom"]["saved_at"], 0)
        self.assertFalse(rows["Bloom"]["suffix"])
        # listing never writes a byte
        after = {p.name: p.read_bytes() for p in lib.iterdir() if p.is_file()}
        self.assertEqual(before, after)

    def test_opens_a_file_by_its_real_name(self) -> None:
        lib = _library()
        _seed(lib / "Bloom", "tavern")
        self.assertEqual(_file_in_library(lib, "Bloom").name, "Bloom")
        (lib / "notes").write_text("x", encoding="utf-8")
        with self.assertRaises(ValueError):
            _file_in_library(lib, "notes")
        with self.assertRaises(ValueError):
            _file_in_library(lib, "..\\Bloom")
        self.assertFalse(is_world_file(lib / "notes"))
        self.assertTrue(is_world_file(lib / "Bloom"))


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world, self.path = _studio("tavern")

    def _ven(self, kind: str = "thing"):
        return next(v for v in self.world.list_vens(kind) if self.world.list_instances_of_ven(v.id))

    def test_reads_do_not_write(self) -> None:
        self.world.conn.commit()
        dump = list(self.world.conn.iterdump())
        web_api.world_home(self.world, self.path)
        rows = web_api.ven_rows(self.world)["rows"]
        for r in rows:
            web_api.item_card(self.world, r["id"])
            for c in r["copies"]:
                web_api.item_card(self.world, c["id"])
        self.assertEqual(dump, list(self.world.conn.iterdump()))

    def test_world_home_shape(self) -> None:
        home = web_api.world_home(self.world, self.path)
        self.assertTrue(home["title"])
        self.assertEqual(home["file"], "t.world.db")
        self.assertGreater(home["counts"]["primes"], 0)
        self.assertTrue(home["places"])
        self.assertIsNotNone(home["here"])
        self.assertIn("cover.png", home["cover"]["save_as"])
        self.assertFalse(home["cover"]["exists"])
        for row in home["unfinished"]:
            self.assertIn(row["why"], ("no description", "no paths in or out", "never placed", "no leaves yet"))

    def test_ven_rows_nest_copies(self) -> None:
        data = web_api.ven_rows(self.world)
        self.assertEqual(len(data["rows"]), len(self.world.list_vens()))
        with_copies = [r for r in data["rows"] if r["copies"]]
        self.assertTrue(with_copies)
        self.assertTrue(with_copies[0]["copies"][0]["where"])
        people = [r for r in data["rows"] if r["kind"] == "person"]
        if people:
            self.assertEqual(people[0]["slot"], "c9")

    def test_tags_subtype_parent_edit_and_undo(self) -> None:
        v = self._ven()
        prior_tags = list(v.tags)
        msg = web_api.edit_item(self.world, v.id, "tags", "Ember, glass,  ember ")
        self.assertIn("Ember", msg)
        self.assertEqual(self.world.get_ven(v.id).tags, ["Ember", "glass"])
        web_api.edit_item(self.world, v.id, "tags", None)
        self.assertEqual(self.world.get_ven(v.id).tags, [])
        dispatch(self.world, "undo")
        dispatch(self.world, "undo")
        self.assertEqual(self.world.get_ven(v.id).tags, prior_tags)

        web_api.edit_item(self.world, v.id, "subtype", "lamp")
        self.assertEqual(self.world.get_ven(v.id).subtype, "lamp")
        web_api.edit_item(self.world, v.id, "subtype", None)
        self.assertIsNone(self.world.get_ven(v.id).subtype)

        other = next(o for o in self.world.list_vens() if o.id != v.id)
        web_api.edit_item(self.world, v.id, "parent", other.code)
        self.assertEqual(self.world.get_ven(v.id).parent_ven_id, other.id)
        with self.assertRaises(ValueError):
            web_api.edit_item(self.world, other.id, "parent", v.code)  # cycle
        dispatch(self.world, "undo")
        self.assertIsNone(self.world.get_ven(v.id).parent_ven_id)

    def test_copy_card_edits_name_description_state_and_prime(self) -> None:
        v = self._ven()
        inst = self.world.list_instances_of_ven(v.id)[0]
        web_api.edit_item(self.world, inst.id, "name", "Lucky One")
        self.assertEqual(self.world.get_instance(inst.id).name, "Lucky One")
        web_api.edit_item(self.world, inst.id, "name", None)
        self.assertEqual(self.world.get_instance(inst.id).name, v.name)
        web_api.edit_item(self.world, inst.id, "description", "Only this one glows.")
        self.assertEqual(self.world.get_description_override(inst.id), "Only this one glows.")
        web_api.edit_item(self.world, inst.id, "state_set", "3", {"key": "charges", "json": True})
        self.assertEqual(self.world.instance_state(inst.id)["charges"], 3)
        web_api.edit_item(self.world, inst.id, "state_remove", None, {"key": "charges"})
        self.assertNotIn("charges", self.world.instance_state(inst.id))
        with self.assertRaises(ValueError):
            web_api.edit_item(self.world, inst.id, "state_set", "x", {"key": "short_ref"})
        # prime fields from a copy's card go to the prime
        web_api.edit_item(self.world, inst.id, "tags", ["shared"])
        self.assertEqual(self.world.get_ven(v.id).tags, ["shared"])
        card = web_api.item_card(self.world, inst.id)
        self.assertEqual(card["type"], "instance")
        self.assertEqual(card["prime"]["tags"], ["shared"])
        self.assertTrue(card["desc_override"])

    def test_parts_add_remove_undo(self) -> None:
        a, b = [v for v in self.world.list_vens("thing")][:2]
        web_api.edit_item(self.world, a.id, "part_add", b.code, {"role": "wick"})
        parts = self.world.list_ven_parts(a.id)
        self.assertEqual([(p.part_ven_id, p.role) for p in parts], [(b.id, "wick")])
        web_api.edit_item(self.world, a.id, "part_remove", b.id, {"role": "wick"})
        self.assertEqual(self.world.list_ven_parts(a.id), [])
        dispatch(self.world, "undo")
        self.assertEqual(len(self.world.list_ven_parts(a.id)), 1)

    def test_add_prime_places_a_copy_and_one_undo_takes_it_back(self) -> None:
        loc = self.world.player_location()
        made = web_api.add_prime(self.world, kind="thing", name="Brass Key", subtype="key", place_here=True)
        self.assertIn("One copy is here", made["message"])
        self.assertTrue(made["copy_id"])
        self.assertIn(made["copy_id"], [c.id for c in self.world.contents(loc.id)])
        self.assertEqual(self.world.get_ven(made["id"]).subtype, "key")
        dispatch(self.world, "undo")
        self.assertIsNone(self.world.get_ven(made["id"]))
        self.assertIsNone(self.world.get_instance(made["copy_id"]))

        bare = web_api.add_prime(self.world, kind="thing", name="Loose Idea")
        self.assertFalse(bare["copy_id"])
        self.assertEqual(self.world.list_instances_of_ven(bare["id"]), [])

    def test_play_mode_refuses_edits(self) -> None:
        self.world.mode = "play"
        v = self._ven()
        with self.assertRaises(ValueError):
            web_api.edit_item(self.world, v.id, "tags", "x")
        with self.assertRaises(ValueError):
            web_api.add_prime(self.world, kind="thing", name="Nope")


class FolioTests(unittest.TestCase):
    def test_builder_opens_a_folio_by_part_of_its_name_from_anywhere(self) -> None:
        world, _path = _studio("tavern")
        folios = world.conn.execute(
            "SELECT i.id FROM instances i JOIN vens v ON v.id=i.ven_id WHERE v.kind='folio'"
        ).fetchall()
        if not folios:
            self.skipTest("tavern seed has no folio")
        inst = world.get_instance(folios[0]["id"])
        # move the player somewhere the folio is not
        here = world.player_location()
        other = next(
            (world.get_instance(r["id"]) for r in world.conn.execute(
                "SELECT i.id FROM instances i JOIN vens v ON v.id=i.ven_id WHERE v.kind='place'"
            ).fetchall() if r["id"] != (here.id if here else "")),
            None,
        )
        if other is not None:
            world.move_player(other.id)
        word = max(inst.name.split(), key=len)[:5].lower()
        res = dispatch(world, f"folio open {word}")
        self.assertNotIn("No folio matching", res.message or "")
        world.mode = "play"
        res = dispatch(world, f"folio open {word}")
        msg = res.message or ""
        self.assertTrue("not here" in msg or res.open_book_id, msg)


class ColorTests(unittest.TestCase):
    def test_people_slot_is_c9_and_old_worlds_get_the_default(self) -> None:
        self.assertIn("C9", CODES)
        self.assertEqual(normalize_code("9"), "C9")
        self.assertEqual(web_kind_slot("person"), "c9")
        self.assertEqual(web_kind_slot("thing"), "c6")
        self.assertEqual(kind_slot("person"), "C6")  # the TUI keeps people on C6
        world, _ = _studio("classic")
        # a world saved before v2: bank with only C1..C8
        bank = load_bank(world)
        legacy = {c: bank[c] for c in CODES if c != "C9"}
        save_bank(world, legacy)
        raw = json.loads(world.conn.execute("SELECT value FROM meta WHERE key='viz_colorbank'").fetchone()[0])
        raw["slots"].pop("C9", None)
        set_meta(world.conn, "viz_colorbank", json.dumps(raw))
        self.assertEqual(load_bank(world)["C9"].hex, "#e889b5")
        self.assertEqual(viz_css_vars(world)["c9"], "#e889b5")
        dispatch(world, "@god edit colorbank C9 -> #ff00aa")
        self.assertEqual(viz_css_vars(world)["c9"], "#ff00aa")
        snap = scene(world)
        self.assertEqual(snap["who_slot"], "c9")

    def test_ink_reaches_readable_contrast_and_keeps_exact_slot(self) -> None:
        self.assertEqual(ink_hex("#f3f3f3", "#12151e"), "#f3f3f3")
        nudged = ink_hex("#7f695e", "#200c05")
        self.assertNotEqual(nudged, "#7f695e")
        self.assertGreaterEqual(contrast(nudged, "#200c05"), 4.5)
        dark_on_light = ink_hex("#f3f3f3", "#faf7f0")
        self.assertGreaterEqual(contrast(dark_on_light, "#faf7f0"), 4.5)

    def test_chrome_falls_back_to_dex_skin_until_the_world_sets_bg(self) -> None:
        world, _ = _studio("classic")
        css = viz_css_vars(world)
        self.assertEqual(css["bg"], "var(--dex-paper)")
        self.assertEqual(css["bar"], "var(--dex-cap-bg)")
        self.assertNotIn("w-bg", css)
        self.assertEqual(css["world-bg"], "0")
        for n in range(1, 10):
            self.assertIn(f"c{n}-ink", css)
        # legacy function still answers the old contract
        self.assertTrue(viz_vars(world)["bg"].startswith("#"))
        set_chrome(world, "BG", hex_raw="#200c05")
        bank = load_bank(world)
        bank["C2"] = ColorSlot(code="C2", name="Ash", hex="#7f695e")
        save_bank(world, bank)
        css = viz_css_vars(world)
        self.assertEqual(css["bg"], "#200c05")
        self.assertEqual(css["w-bg"], "#200c05")
        self.assertEqual(css["world-bg"], "1")
        self.assertEqual(css["c2"], "#7f695e")
        self.assertGreaterEqual(contrast(css["c2-ink"], "#200c05"), 4.5)

    def test_v2_stylesheet_has_no_raw_colors_and_uses_slots(self) -> None:
        css = (STATIC / "v2.css").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b", css))
        self.assertIn("--k-person: var(--c9)", css)
        self.assertIn("--k-place: var(--c8)", css)
        self.assertIn("var(--c1-ink", css)
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-rom="mira.wbs"', page)
        self.assertRegex(page, r"/v2\.js\?v=\d")
        self.assertRegex(page, r"/app\.css\?v=\d")


class WordMatchTests(unittest.TestCase):
    def test_prime_names_and_unique_words_match(self) -> None:
        things = [
            Candidate("BED-1", "Simple Guest Bed", "Bed"),
            Candidate("LED-1", "Guest Ledger of the Wick & Whisper", "Ledger"),
            Candidate("PER-1", "Mirelle of the Last Pour", "Innkeep"),
            Candidate("EXIT", "Exit Room 1A-100", "Threshold"),
        ]
        prose = "A small and simple room. There is a bed here. The guest ledger waits. Mirelle smiles."
        hit = {s["ref"] for s in find_spans(prose, things, "Simple Starter Room")}
        self.assertEqual(hit, {"BED-1", "LED-1", "PER-1"})
        self.assertEqual(mentioned_refs("{c6}**Mirelle**{/} pours.", things), {"PER-1"})


class HttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lib = _library()
        _seed(self.lib / "Bloomish", "tavern", title="Wick & Whisper")
        _seed(self.lib / "wick.world.db", "tavern", title="Wick & Whisper")
        ready = threading.Event()
        self.holder: dict = {}

        def serve() -> None:
            httpd = make_server(None, None, "127.0.0.1", 0, library=self.lib)
            self.holder["httpd"] = httpd
            ready.set()
            httpd.serve_forever()

        threading.Thread(target=serve, daemon=True).start()
        self.assertTrue(ready.wait(5))
        self.base = f"http://127.0.0.1:{self.holder['httpd'].server_address[1]}"

    def tearDown(self) -> None:
        self.holder["httpd"].shutdown()
        self.holder["httpd"].server_close()

    def get(self, path: str):
        with urllib.request.urlopen(self.base + path) as res:
            body = res.read()
            return res.headers.get("Content-Type", ""), body

    def post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as res:
            return json.loads(res.read().decode("utf-8"))

    def test_round_trip(self) -> None:
        _ct, raw = self.get("/api/shelf")
        shelf = json.loads(raw)
        names = [f["name"] for f in shelf["files"]]
        self.assertIn("Bloomish", names)
        self.assertTrue(all(f["same_title"] for f in shelf["files"]))
        for static in ("/v2.js?v=2", "/v2.css", "/dex-default.css"):
            ct, body = self.get(static)
            self.assertTrue(body)
            self.assertTrue(ct.startswith(("text/javascript", "text/css")))
        _ct, page = self.get("/")
        self.assertIn(b"--c9:", page)
        self.assertIn(b"var(--dex-paper)", page)

        self.assertIn("error", json.loads(self.get("/api/world")[1]))  # nothing open
        opened = self.post("/api/open", {"name": "Bloomish", "mode": "studio"})
        self.assertEqual(opened["file"], "Bloomish")
        self.assertEqual(opened["viz"]["bg"], "var(--dex-paper)")
        home = json.loads(self.get("/api/world")[1])
        self.assertEqual(home["file"], "Bloomish")
        vens = json.loads(self.get("/api/vens")[1])
        row = next(r for r in vens["rows"] if r["copies"])
        card = json.loads(self.get("/api/item?id=" + row["id"])[1])
        self.assertEqual(card["code"], row["code"])
        out = self.post("/api/edit", {"id": row["id"], "field": "tags", "value": ["v2", "chips"]})
        self.assertTrue(out["ok"], out)
        self.assertIn("scene", out)
        self.assertGreaterEqual(out["undo"], 1)
        card = json.loads(self.get("/api/item?id=" + row["id"])[1])
        self.assertEqual(card["tags"], ["v2", "chips"])
        undo = self.post("/api/turn", {"line": "undo"})
        self.assertTrue(undo["ok"])
        card = json.loads(self.get("/api/item?id=" + row["id"])[1])
        self.assertEqual(card["tags"], row["tags"])
        bad = self.post("/api/edit", {"id": "ven_nope", "field": "tags", "value": "x"})
        self.assertFalse(bad["ok"])
        self.assertIn("error", bad)
        made = self.post("/api/add", {"kind": "thing", "name": "Teacup", "place_here": True})
        self.assertTrue(made["ok"], made)
        self.assertIn("Teacup", [c["name"] for c in made["scene"]["here"]])
        self.assertTrue(all("mentioned" in c for c in made["scene"]["here"]))
        with self.assertRaises(urllib.error.HTTPError):
            self.get("/api/art/cover")
        art = self.lib / "Bloomish.art"
        art.mkdir()
        (art / "cover.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
        ct, body = self.get("/api/art/cover")
        self.assertEqual(ct, "image/png")
        self.assertTrue(json.loads(self.get("/api/world")[1])["cover"]["exists"])

        played = self.post("/api/open", {"name": "Bloomish", "mode": "play"})
        self.assertEqual(played["scene"]["mode"], "play")
        self.assertIn("error", json.loads(self.get("/api/vens")[1]))
        refused = self.post("/api/edit", {"id": row["id"], "field": "tags", "value": "x"})
        self.assertFalse(refused["ok"])


if __name__ == "__main__":
    unittest.main()
