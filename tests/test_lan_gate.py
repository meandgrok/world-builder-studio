"""LAN passphrase gate for the WBS web face.

Uses a throwaway passphrase file and a temp library only. Nothing touches
worlds/ or the real Surface lan.local.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from world_studio.web_server import make_server


# The shared Surface passphrase lock is not part of this repository.
# Point WBS_SURFACE_GATE at a lan_gate.py to run the gate tests; otherwise they skip.
SURFACE_GATE = Path(os.environ.get("WBS_SURFACE_GATE") or Path(__file__).resolve().parents[1] / "lan_gate.py")
TEST_PASS = "wbs-test-gate-not-real"


def _library() -> Path:
    return Path(tempfile.mkdtemp(prefix="wbs-lan-"))


def _lan_dir() -> Path:
    folder = Path(tempfile.mkdtemp(prefix="wbs-lanfile-"))
    if not SURFACE_GATE.is_file():
        shutil.rmtree(folder, ignore_errors=True)
        raise unittest.SkipTest("shared Surface lan_gate.py not available")
    shutil.copy(SURFACE_GATE, folder / "lan_gate.py")
    (folder / "lan.local").write_text(
        "SURFACE_LAN_PASS=" + TEST_PASS + "\n",
        encoding="utf-8",
    )
    return folder


def _lan_ip() -> str | None:
    for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
        ip = info[4][0]
        if ip and not ip.startswith("127."):
            return ip
    return None


class LanBindTests(unittest.TestCase):
    def test_refuses_lan_bind_without_lock(self) -> None:
        lib = _library()
        try:
            with self.assertRaises(SystemExit):
                make_server(None, None, "0.0.0.0", 0, library=lib)
        finally:
            shutil.rmtree(lib, ignore_errors=True)

    def test_loopback_bind_still_works_without_lock(self) -> None:
        lib = _library()
        httpd = None
        try:
            ready = threading.Event()
            holder: dict = {}

            def serve() -> None:
                holder["httpd"] = make_server(None, None, "127.0.0.1", 0, library=lib)
                ready.set()
                holder["httpd"].serve_forever()

            threading.Thread(target=serve, daemon=True).start()
            self.assertTrue(ready.wait(5))
            httpd = holder["httpd"]
            port = httpd.server_address[1]
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health") as res:
                payload = json.loads(res.read().decode("utf-8"))
            self.assertTrue(payload.get("ok"))
            self.assertEqual(payload.get("sku"), "mira.wbs")
        finally:
            if httpd is not None:
                httpd.shutdown()
                httpd.server_close()
            shutil.rmtree(lib, ignore_errors=True)


class LanGateHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lib = _library()
        self.lan = _lan_dir()
        self._prev = os.environ.get("WBS_LAN_FILE")
        os.environ["WBS_LAN_FILE"] = str(self.lan / "lan.local")
        ready = threading.Event()
        self.holder: dict = {}

        def serve() -> None:
            self.holder["httpd"] = make_server(None, None, "0.0.0.0", 0, library=self.lib)
            ready.set()
            self.holder["httpd"].serve_forever()

        threading.Thread(target=serve, daemon=True).start()
        self.assertTrue(ready.wait(5))
        self.port = self.holder["httpd"].server_address[1]
        self.loop = f"http://127.0.0.1:{self.port}"
        ip = _lan_ip()
        self.remote = f"http://{ip}:{self.port}" if ip else None

    def tearDown(self) -> None:
        self.holder["httpd"].shutdown()
        self.holder["httpd"].server_close()
        if self._prev is None:
            os.environ.pop("WBS_LAN_FILE", None)
        else:
            os.environ["WBS_LAN_FILE"] = self._prev
        shutil.rmtree(self.lib, ignore_errors=True)
        shutil.rmtree(self.lan, ignore_errors=True)

    def test_loopback_is_unlocked(self) -> None:
        with urllib.request.urlopen(self.loop + "/") as res:
            page = res.read()
        self.assertNotIn(b"passphrase", page.lower())
        with urllib.request.urlopen(self.loop + "/api/health") as res:
            payload = json.loads(res.read().decode("utf-8"))
        self.assertTrue(payload["ok"])
        with urllib.request.urlopen(self.loop + "/api/shelf") as res:
            shelf = json.loads(res.read().decode("utf-8"))
        self.assertIn("files", shelf)

    def test_lan_requires_passphrase_then_lets_the_shelf_through(self) -> None:
        if not self.remote:
            self.skipTest("no LAN IP on this machine")
        with urllib.request.urlopen(self.remote + "/") as res:
            page = res.read()
            code = res.status
        self.assertEqual(code, 200)
        self.assertIn(b"passphrase", page.lower())
        self.assertIn(b"Come in", page)
        self.assertNotIn(b"data-rom", page)

        for path in ("/api/health", "/api/shelf"):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(self.remote + path)
            err = caught.exception
            self.assertEqual(err.code, 401)
            body = err.read().decode("utf-8")
            self.assertIn("passphrase needed", body)

        data = urllib.parse.urlencode(
            {"name": "tester", "pass": TEST_PASS, "next": "/"}
        ).encode("utf-8")
        req = urllib.request.Request(
            self.remote + "/__lan/login",
            data=data,
            method="POST",
        )
        opener = urllib.request.build_opener(urllib.request.HTTPRedirectHandler)
        # Don't follow the 303; we want the cookie.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        opener = urllib.request.build_opener(NoRedirect)
        try:
            opener.open(req)
            self.fail("expected a redirect after a good passphrase")
        except urllib.error.HTTPError as err:
            self.assertIn(err.code, (303, 302))
            cookie = err.headers.get("Set-Cookie", "")
            self.assertTrue(cookie.startswith("wbs_lan="), cookie.split("=", 1)[0])

        # Replay with cookie
        jar_req = urllib.request.Request(
            self.remote + "/api/shelf",
            headers={"Cookie": cookie.split(";", 1)[0]},
        )
        with urllib.request.urlopen(jar_req) as res:
            shelf = json.loads(res.read().decode("utf-8"))
        self.assertIn("files", shelf)

        page_req = urllib.request.Request(
            self.remote + "/",
            headers={"Cookie": cookie.split(";", 1)[0]},
        )
        with urllib.request.urlopen(page_req) as res:
            home = res.read()
        self.assertNotIn(b"passphrase", home.lower())
        self.assertIn(b"data-rom", home)


if __name__ == "__main__":
    unittest.main()