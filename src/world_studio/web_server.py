"""Local browser face. One process, one world, the same verbs as the terminal."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from rich.console import Console

from . import format as fmt
from . import web_api
from .web_face import scene, state_payload, turn, viz_css_vars
from .web_manual import chapter_html, list_chapters
from .web_shelf import create_file, open_session, shelf_payload
from .world import World

_console = Console(highlight=False)

STATIC = Path(__file__).with_name("web_static")
HOST = "127.0.0.1"
_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}
_LOOPBACK_CLIENTS = {"127.0.0.1", "::1", "::ffff:127.0.0.1"}


def _prepare_lan(host: str) -> tuple[str, str, object | None]:
    """Load the shared Surface passphrase lock. Refuse a LAN bind without it."""
    lan_file = os.environ.get("WBS_LAN_FILE", "")
    lan_pass = ""
    lan_mod: object | None = None
    if lan_file:
        try:
            sys.path.insert(0, str(Path(lan_file).parent))
            import lan_gate as _lan_gate
            lan_mod = _lan_gate
            for _ln in Path(lan_file).read_text(encoding="utf-8").splitlines():
                if _ln.strip().startswith("SURFACE_LAN_PASS="):
                    lan_pass = _ln.split("=", 1)[1].strip()
        except (OSError, ImportError):
            lan_pass = ""
            lan_mod = None
    if host not in _LOOPBACK_HOSTS:
        if not lan_file or not lan_pass or lan_mod is None:
            _console.print(fmt.err(
                "WBS will not listen on the LAN without a passphrase lock. "
                "Set WBS_LAN_FILE to the Surface lan.local."
            ))
            raise SystemExit(1)
    return lan_file, lan_pass, lan_mod


_MAX_BODY = 1_000_000

_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

# Served from web_static. v2.* is the World Home / VEN Table / card layer.
_STATIC_FILES = ("app.css", "app.js", "help.js", "v2.css", "v2.js", "dex-default.css")


class WebApp:
    def __init__(
        self,
        world: World | None,
        world_path: Path | None,
        library: Path,
        author_path: Path | None = None,
    ) -> None:
        self.world = world
        self.world_path = world_path
        self.author_path = author_path if author_path is not None else world_path
        self.library = library
        self.lock = threading.Lock()


def close_world(app: WebApp) -> None:
    world = app.world
    app.world = None
    app.world_path = None
    app.author_path = None
    if world is not None:
        try:
            world.conn.close()
        except Exception:
            pass


_RELAUNCH = (
    "import socket,subprocess,sys,time\n"
    "port=int(sys.argv[1]);argv=sys.argv[2:]\n"
    "for _ in range(100):\n"
    "    s=socket.socket()\n"
    "    try:\n"
    "        s.bind(('127.0.0.1',port));s.close();break\n"
    "    except OSError:\n"
    "        s.close();time.sleep(0.1)\n"
    "subprocess.Popen(argv,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))\n"
)


def _restart_later(httpd: HTTPServer) -> None:
    """Start a helper that relaunches this same command once the port is free, then stop serving."""
    port = httpd.server_address[1]
    argv = [sys.executable, "-m", "world_studio", *sys.argv[1:]]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(
        [sys.executable, "-c", _RELAUNCH, str(port), *argv],
        cwd=str(Path.cwd()),
        creationflags=flags,
        close_fds=True,
    )
    threading.Thread(target=httpd.shutdown, daemon=True).start()


def make_server(
    world: World | None,
    world_path: Path | None,
    host: str,
    port: int,
    library: Path | None = None,
) -> HTTPServer:
    if library is None:
        library = world_path.parent if world_path is not None else Path.cwd()
    app = WebApp(world, world_path, library)
    lan_file, lan_pass, lan_mod = _prepare_lan(host)

    class Handler(BaseHTTPRequestHandler):
        # HTTP/1.0 closes after each response. HTTP/1.1 keep-alive on this
        # single-threaded server holds the only worker while the browser
        # waits on a second connection for the stylesheet and script.
        protocol_version = "HTTP/1.0"

        def log_message(self, fmt_s: str, *args) -> None:
            return

        def _locked(self) -> bool:
            if not lan_file or self.client_address[0] in _LOOPBACK_CLIENTS:
                return False
            if not lan_pass or lan_mod is None:
                self._send(403, "text/plain; charset=utf-8", b"LAN lock missing")
                return True
            return not lan_mod.gate(self, lan_pass, "wbs_lan", "WORLD BUILDER STUDIO")

        def do_GET(self) -> None:  # noqa: N802
            if self._locked():
                return
            path = urlparse(self.path).path
            if path == "/api/health":  # deck_host / ROM Surface Desk warm check (mira.wbs)
                self._send_json({"ok": True, "sku": "mira.wbs"})
                return
            if path in ("/", "/index.html"):
                self._send(200, "text/html; charset=utf-8", _index(app))
                return
            if path == "/help.html":
                self._send(200, "text/html; charset=utf-8", _page(app, "help.html"))
                return
            if path == "/api/manual":
                self._send_json({"chapters": list_chapters()})
                return
            if path.startswith("/api/manual/"):
                chapter_id = path[len("/api/manual/") :]
                try:
                    payload = chapter_html(chapter_id)
                except KeyError:
                    self._send(404, "text/plain; charset=utf-8", b"No such chapter")
                    return
                self._send_json(payload)
                return
            if path == "/api/shelf":
                with app.lock:
                    payload = _shelf(app)
                self._send_json(payload)
                return
            if path == "/api/state":
                with app.lock:
                    if app.world is None:
                        self._send_json({"error": "Open a file first.", "shelf": _shelf(app)})
                        return
                    payload = _state(app)
                self._send_json(payload)
                return
            if path in ("/api/world", "/api/vens", "/api/item"):
                self._v2_read(path, urlparse(self.path).query)
                return
            if path == "/api/art/cover":
                with app.lock:
                    file = web_api.cover_file(app.author_path)
                if file is None:
                    self._send(404, "text/plain; charset=utf-8", b"No cover yet")
                    return
                self._send(200, _TYPES.get(file.suffix.lower(), "application/octet-stream"), file.read_bytes())
                return
            rel = path.lstrip("/")
            if rel in _STATIC_FILES:
                file = STATIC / rel
                data = file.read_bytes()
                self._send(200, _TYPES[file.suffix], data)
                return
            self._send(404, "text/plain; charset=utf-8", b"Not found")

        def do_POST(self) -> None:  # noqa: N802
            if self._locked():
                return
            path = urlparse(self.path).path
            data = self._read_json()
            if data is None:
                return
            if path == "/api/files":
                self._make_file(data)
                return
            if path == "/api/open":
                self._open_file(data)
                return
            if path == "/api/close":
                with app.lock:
                    close_world(app)
                    payload = _shelf(app)
                self._send_json(payload)
                return
            if path == "/api/restart":
                # bet menu: restart this server in place (local callers only)
                if self.client_address[0] not in ("127.0.0.1", "::1"):
                    self._send(403, "text/plain; charset=utf-8", b"Local only")
                    return
                with app.lock:
                    close_world(app)
                self._send_json({"ok": True})
                _restart_later(self.server)
                return
            if path in ("/api/edit", "/api/add"):
                self._v2_write(path, data)
                return
            if path != "/api/turn":
                self._send(404, "text/plain; charset=utf-8", b"Not found")
                return
            line = str(data.get("line") or "")
            with app.lock:
                if app.world is None:
                    self._send_json({"error": "Open a file first.", "shelf": _shelf(app)})
                    return
                payload = turn(app.world, line)
                if payload.get("quit"):
                    close_world(app)
                    payload["quit"] = False
                    payload["closed"] = True
            self._send_json(payload)

        def _v2_read(self, path: str, query: str) -> None:
            with app.lock:
                if app.world is None:
                    self._send_json({"error": "Open a file first."})
                    return
                if getattr(app.world, "mode", "studio") == "play":
                    self._send_json({"error": "World Home and the VEN Table are for Build."})
                    return
                try:
                    if path == "/api/world":
                        payload = web_api.world_home(app.world, app.author_path)
                    elif path == "/api/vens":
                        payload = web_api.ven_rows(app.world)
                    else:
                        item = (parse_qs(query).get("id") or [""])[0]
                        payload = web_api.item_card(app.world, item)
                except ValueError as exc:
                    payload = {"error": str(exc)}
            self._send_json(payload)

        def _v2_write(self, path: str, data: dict) -> None:
            with app.lock:
                if app.world is None:
                    self._send_json({"error": "Open a file first."})
                    return
                world = app.world
                try:
                    if path == "/api/edit":
                        item = str(data.get("id") or "")
                        message = web_api.edit_item(
                            world,
                            item,
                            str(data.get("field") or ""),
                            data.get("value"),
                            data.get("extra") if isinstance(data.get("extra"), dict) else None,
                        )
                        payload = {"ok": True, "message": message, "id": item}
                    else:
                        made = web_api.add_prime(
                            world,
                            kind=str(data.get("kind") or "thing"),
                            name=str(data.get("name") or ""),
                            subtype=str(data.get("subtype") or ""),
                            description=str(data.get("description") or ""),
                            parent=str(data.get("parent") or ""),
                            place_here=bool(data.get("place_here")),
                        )
                        payload = {"ok": True, **made}
                except ValueError as exc:
                    payload = {"ok": False, "error": str(exc)}
                payload["undo"] = len(world.undo_stack)
                payload["scene"] = scene(world)
                payload["viz"] = viz_css_vars(world)
            self._send_json(payload)

        def _read_json(self) -> dict | None:
            length = int(self.headers.get("Content-Length") or 0)
            if length < 0 or length > _MAX_BODY:
                self._send(413, "text/plain; charset=utf-8", b"Too large")
                return None
            raw = self.rfile.read(length) if length else b""
            try:
                data = json.loads(raw.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                self._send(400, "text/plain; charset=utf-8", b"Bad JSON")
                return None
            if not isinstance(data, dict):
                self._send(400, "text/plain; charset=utf-8", b"Bad JSON")
                return None
            return data

        def _make_file(self, data: dict) -> None:
            mode = str(data.get("mode") or "studio")
            with app.lock:
                close_world(app)
                try:
                    create_file(
                        app.library,
                        str(data.get("name") or ""),
                        seed=str(data.get("seed") or "empty"),
                        template=str(data.get("template") or ""),
                    )
                    self._enter(
                        str(data.get("name") or ""),
                        mode,
                        continue_play=False,
                    )
                except (ValueError, OSError) as exc:
                    self._send_json({"error": str(exc), "shelf": _shelf(app)})

        def _open_file(self, data: dict) -> None:
            mode = str(data.get("mode") or "studio")
            with app.lock:
                close_world(app)
                try:
                    self._enter(
                        str(data.get("name") or ""),
                        mode,
                        continue_play=bool(data.get("continue")),
                        from_place=str(data.get("from") or ""),
                    )
                except (ValueError, OSError) as exc:
                    self._send_json({"error": str(exc), "shelf": _shelf(app)})

        def _enter(self, name: str, mode: str, *, continue_play: bool, from_place: str = "") -> None:
            world, db_path, author = open_session(
                app.library,
                name,
                mode,
                continue_play=continue_play,
            )
            if from_place and getattr(world, "mode", "") == "play":
                # ▶ Play from here: a fresh play copy, standing where the builder stood
                dest = world.get_instance(from_place)
                if dest is not None and (dest.ven_kind or "") == "place":
                    world.move_player(dest.id)
            app.world = world
            app.world_path = db_path
            app.author_path = author
            self._send_json(_state(app))

        def _send(self, code: int, content_type: str, body: bytes) -> None:
            try:
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                return

        def _send_json(self, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send(200, "application/json; charset=utf-8", body)

    return HTTPServer((host, port), Handler)


def run_web(
    world: World | None = None,
    world_path: Path | None = None,
    *,
    library: Path | None = None,
    host: str = HOST,
    port: int = 8765,
    open_browser: bool = True,
) -> None:
    try:
        httpd = make_server(world, world_path, host, port, library=library)
    except OSError as exc:
        _console.print(fmt.err(f"Web face could not listen on {host}:{port} ({exc})."))
        raise SystemExit(1) from exc
    bound = httpd.server_address[1]
    url = f"http://{host}:{bound}/"
    _console.print(fmt.hint(f"Web face · {url}"))
    _console.print(fmt.hint("File screen first. Ctrl+C stops the face."))
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        httpd.server_close()


def _shelf(app: WebApp) -> dict:
    shown = ""
    if app.author_path is not None:
        shown = app.author_path.name
    return shelf_payload(app.library, open_file=shown)


def _state(app: WebApp) -> dict:
    assert app.world is not None
    shown = app.author_path or app.world_path
    return state_payload(app.world, shown)


def _page(app: WebApp, name: str) -> bytes:
    raw = (STATIC / name).read_text(encoding="utf-8")
    with app.lock:
        variables = viz_css_vars(app.world)
    rules = "".join(f"--{key}:{value};" for key, value in variables.items())
    page = raw.replace("/*VIZ*/", f":root{{{rules}}}")
    return page.encode("utf-8")


def _index(app: WebApp) -> bytes:
    return _page(app, "index.html")
