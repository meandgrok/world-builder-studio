"""The help window reads the manual chapters that already exist."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request

from world_studio.db import connect
from world_studio.seed import seed_world_classic as seed_world
from world_studio.web_manual import chapter_html, list_chapters, render_markdown
from world_studio.web_server import make_server
from world_studio.world import World
from pathlib import Path
import tempfile


class ManualRenderTests(unittest.TestCase):
    def test_contents_link_opens_a_chapter(self) -> None:
        html = render_markdown("[Walk](03-walk.md)\n")
        self.assertIn('href="#03-walk"', html)
        self.assertIn("Walk", html)

    def test_every_shipped_chapter_renders(self) -> None:
        chapters = list_chapters()
        ids = [row["id"] for row in chapters]
        self.assertIn("index", ids)
        self.assertIn("06-build", ids)
        self.assertIn("12-command-index", ids)
        build = chapter_html("06-build")
        self.assertIn("Dig", build["html"])
        self.assertIn("<pre>", build["html"])
        index = chapter_html("index")
        self.assertIn('href="#01-what-it-is"', index["html"])

    def test_unknown_chapter_is_refused(self) -> None:
        with self.assertRaises(KeyError):
            chapter_html("../secrets")


class ManualHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.NamedTemporaryFile(suffix=".world.db", delete=False)
        tmp.close()
        self.path = Path(tmp.name)
        ready = threading.Event()
        holder: dict = {}

        def serve() -> None:
            conn = connect(self.path)
            seed_world(conn)
            world = World(conn)
            httpd = make_server(world, self.path, "127.0.0.1", 0)
            holder["httpd"] = httpd
            ready.set()
            httpd.serve_forever()

        self.thread = threading.Thread(target=serve, daemon=True)
        self.thread.start()
        self.assertTrue(ready.wait(5))
        self.httpd = holder["httpd"]
        self.port = self.httpd.server_address[1]

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.thread.join(timeout=3)
        try:
            self.path.unlink(missing_ok=True)
        except PermissionError:
            pass

    def test_help_page_and_chapter(self) -> None:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/help.html") as res:
            page = res.read().decode("utf-8")
        self.assertIn("help.js", page)
        self.assertIn("Manual", page)
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/manual") as res:
            listed = json.loads(res.read().decode("utf-8"))
        self.assertTrue(listed["chapters"])
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/manual/03-walk") as res:
            chapter = json.loads(res.read().decode("utf-8"))
        self.assertIn("look", chapter["html"])
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/manual/not-a-chapter")
