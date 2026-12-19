"""Browser face: scene payload, viz paint, and one HTTP round trip."""

from __future__ import annotations

import json
import re
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from world_studio.cli import TUI_BG, TUI_INPUT_BG, TUI_PANEL, TUI_SURFACE
from world_studio.colorbank import load_bank, paint_rich, save_bank
from world_studio.colorbank import ColorSlot
from world_studio.db import connect
from world_studio.seed import seed_world_classic as seed_world
from world_studio.studio_text import render_studio_text, with_studio_header
from world_studio.web_face import (
    FACE_BAR,
    FACE_BG,
    FACE_CMD,
    FACE_LOG,
    log_html,
    scene,
    turn,
    viz_vars,
)
from world_studio.web_html import body_html as html_body
from world_studio.web_server import STATIC, make_server
from world_studio.web_shelf import file_name
from world_studio.world import World


def _seeded() -> tuple[World, Path]:
    tmp = tempfile.NamedTemporaryFile(suffix=".world.db", delete=False)
    tmp.close()
    path = Path(tmp.name)
    conn = connect(path)
    seed_world(conn)
    return World(conn), path


class WebFaceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world, self.path = _seeded()

    def test_face_fallbacks_match_studio_tui(self) -> None:
        self.assertEqual(FACE_BG, TUI_BG)
        self.assertEqual(FACE_LOG, TUI_SURFACE)
        self.assertEqual(FACE_BAR, TUI_PANEL)
        self.assertEqual(FACE_CMD, TUI_INPUT_BG)

    def test_stylesheet_has_no_hex(self) -> None:
        css = (STATIC / "app.css").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b", css))

    def test_scene_is_the_cathedral(self) -> None:
        snap = scene(self.world)
        self.assertEqual(snap["who"], "Builder")
        self.assertEqual(snap["title"], "Seed Multiverse")
        self.assertEqual(snap["place"]["name"], "The Cathedral of Ordinary Light")
        self.assertTrue(snap["exits"])
        self.assertIn("html", snap["place"])
        # v2: people paint from their own slot (C9) in the web face
        self.assertEqual(snap["who_slot"], "c9")
        self.assertEqual(snap["place"]["slot"], "c1")
        things = [c for c in snap["here"] if c["kind"] == "thing"]
        senses = [c for c in snap["here"] if c["kind"] == "sense"]
        self.assertTrue(things)
        self.assertTrue(senses)
        self.assertEqual(things[0]["slot"], "c6")
        self.assertEqual(senses[0]["slot"], "c7")
        self.assertTrue(snap["exits"][0]["slot"])

    def test_log_paints_kinds_from_the_bank(self) -> None:
        out = turn(self.world, "look")
        html = out["html"]
        self.assertIn("Silver Thread", html)
        self.assertIn('class="paint c6"', html)
        self.assertIn('class="paint c7"', html)
        self.assertNotIn("[#", html)
        self.assertIn('data-line="look at ', html)
        evil = log_html("[red]<script>alert(1)</script>[/red]", self.world)
        self.assertNotIn("<script>", evil)
        self.assertIn("paint c3", evil)

    def test_viz_is_the_bank(self) -> None:
        paint = viz_vars(self.world)
        self.assertEqual(paint["c1"], "#f3f3f3")
        self.assertEqual(paint["bg"], FACE_BG)
        bank = load_bank(self.world)
        bank["C6"] = ColorSlot(code="C6", name="Gold", hex="#112233")
        save_bank(self.world, bank)
        self.assertEqual(viz_vars(self.world)["c6"], "#112233")
        rendered = render_studio_text("{yellow}x{/}", world=self.world)
        self.assertIn("#112233", rendered)
        self.assertNotIn("[yellow]", rendered)

    def test_html_uses_slot_classes_not_private_hex(self) -> None:
        raw = with_studio_header("# Hello\n\n{c3}hot{/} and {yellow}warm{/}")
        html = html_body(raw, self.world)
        self.assertIn("<h1>", html)
        self.assertIn('class="paint c3"', html)
        self.assertIn('class="paint c6"', html)
        self.assertNotIn("#d4a574", html)
        self.assertNotIn("#e85d5d", html)
        evil = html_body("<script>alert(1)</script>", self.world)
        self.assertNotIn("<script>", evil)

    def test_go_updates_the_scene(self) -> None:
        before = scene(self.world)
        line = before["exits"][0]["line"]
        out = turn(self.world, line)
        self.assertTrue(out["ok"])
        self.assertNotEqual(out["scene"]["place"]["name"], before["place"]["name"])
        self.assertIn("message", out)

    def test_http_round_trip(self) -> None:
        ready = threading.Event()
        holder: dict = {}

        def serve() -> None:
            conn = connect(self.path)
            world = World(conn)
            httpd = make_server(world, self.path, "127.0.0.1", 0)
            holder["httpd"] = httpd
            ready.set()
            httpd.serve_forever()

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        self.assertTrue(ready.wait(5))
        httpd = holder["httpd"]
        port = httpd.server_address[1]
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as res:
                page = res.read().decode("utf-8")
            self.assertIn("--c1:", page)
            self.assertIn("app.js", page)
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/state") as res:
                state = json.loads(res.read().decode("utf-8"))
            self.assertEqual(state["scene"]["place"]["name"], "The Cathedral of Ordinary Light")
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/turn",
                data=json.dumps({"line": "look"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as res:
                payload = json.loads(res.read().decode("utf-8"))
            self.assertTrue(payload["ok"])
            self.assertIn("Cathedral", payload["message"])
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_load_screen_makes_blank_or_copy(self) -> None:
        self.assertEqual(file_name("lane"), "lane.world.db")
        with self.assertRaises(ValueError):
            file_name(r"..\outside")
        library = Path(tempfile.mkdtemp())
        ready = threading.Event()
        holder: dict = {}

        def serve() -> None:
            httpd = make_server(None, None, "127.0.0.1", 0, library=library)
            holder["httpd"] = httpd
            ready.set()
            httpd.serve_forever()

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        self.assertTrue(ready.wait(5))
        httpd = holder["httpd"]
        port = httpd.server_address[1]
        base = f"http://127.0.0.1:{port}"

        def post(path: str, body: dict) -> dict:
            req = urllib.request.Request(
                base + path,
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req) as res:
                return json.loads(res.read().decode("utf-8"))

        try:
            with urllib.request.urlopen(base + "/api/shelf") as res:
                shelf = json.loads(res.read().decode("utf-8"))
            self.assertFalse(shelf["open"])
            self.assertEqual(shelf["files"], [])
            self.assertEqual(shelf["seeds"][0]["id"], "empty")

            made = post("/api/files", {"name": "lane", "seed": "empty", "mode": "studio"})
            self.assertEqual(made["scene"]["mode"], "studio")
            self.assertEqual("First Place", made["scene"]["place"]["name"])
            self.assertTrue((library / "lane.world.db").is_file())

            copied = post(
                "/api/files",
                {"name": "lane-copy", "template": "lane.world.db", "mode": "play"},
            )
            self.assertEqual(copied["scene"]["mode"], "play")
            self.assertEqual("First Place", copied["scene"]["place"]["name"])
            self.assertEqual(copied["file"], "lane-copy.world.db")

            back = post("/api/close", {})
            self.assertFalse(back["open"])
            names = {row["name"] for row in back["files"]}
            self.assertEqual(names, {"lane.world.db", "lane-copy.world.db"})

            again = post("/api/open", {"name": "lane.world.db", "mode": "studio"})
            self.assertEqual(again["scene"]["mode"], "studio")
            self.assertEqual(again["file"], "lane.world.db")
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
