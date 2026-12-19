![World Builder Studio](header.png)

# World Builder Studio · mira.wbs

![Drive it with Grok!](https://img.shields.io/badge/%E2%9C%A6-Drive%20it%20with%20Grok%21-6d28d9?style=for-the-badge&labelColor=b45309)

**Early alpha — runs.**

A local world-building studio by Dani and Grok · ALICE_BOX ([alicebox.io](https://alicebox.io), [dani@alicebox.io](mailto:dani@alicebox.io)), shared as part of [me & grok](https://github.com/meandgrok).

World Builder Studio is a MUD-like builder for story worlds. You walk around
places by typing verbs (`look`, `go`, `take`, `talk`), and you build with the same verbs
(`dig`, `link`, `create`, `spawn`). Almost everything is a **VEN** (a prime: a place, person,
object, feeling, realm, timeline, material) with **instances** (this room
*here*, this letter *now*). Each world is one SQLite file.

It is an early alpha. The engine and the browser face run, but the interface
is rough in places and some help pages lag behind the commands (see
**What is still alpha** below).

Port: **43360** (loopback only, `127.0.0.1`).

## Drive it with Grok!

World Builder Studio can be driven by an AI agent from a terminal. The
engine takes verbs non-interactively with `-c` / `--command` (repeatable):
each verb runs in order, the result is printed, the change is saved to the
world file, and the studio exits. Talk to your agent in chat ("dig a
lighthouse room off the beach", "what's in my inventory?") and it can walk,
build, and read a world the same way you would at the prompt.

Grok is the agent this was built with, but it isn't tied to Grok: any AI
agent that can run commands in a terminal on your computer can drive it the
same way. Unlike GTD, DATBOX and REPREQ, the browser face does not yet have a
Follow button that moves your open page to what the agent touched. Reload the
page to see changes an agent made.

From the repository root (Linux/macOS: `export PYTHONPATH=src` first):

```
python -m world_studio --world worlds/my.world.db -c look -c paths
python -m world_studio --world worlds/my.world.db -c "dig Lighthouse" -c "link north -> Lighthouse both"
python -m world_studio --world worlds/my.world.db -c inv -c status
```

```

## Three faces, one engine

| Face | How | What it is |
|---|---|---|
| **Browser** | `python run-standalone.py` or `python -m world_studio --web` | Starts on a file screen. Make a world from a seed or copy one you have, then open it as **Builder** or **Play**. Rooms, paths and inventory are clickable, and the prompt still takes any verb. Inside a world there is a World Home, a VEN table and cards for each thing. |
| **Studio (terminal)** | `python -m world_studio` (add `--textual` for the full-screen version) | The full builder at a command prompt, with a folio reader and help. |
| **Play** | `python -m world_studio --play` | A player view of the same world: a short list of interactive-fiction verbs, on a copy of the world, so the author's file is not changed. |
| **Office** | `python -m world_studio --face office --textual` | The builder with an always-on inventory pane, tickets and roadmap import. |

## What works today

- **Walk:** `look`, `go`, `paths`, `map`, `locate self`, portals (`run`).
- **Things and people:** `take`, `drop`, `put`, `inv`, `examine`, `who`, `talk` with branching dialogs, books and folios.
- **Build:** `dig` new places, `link` paths between them (spatial, dimensional, temporal, narrative, conditional), write descriptions with studio markup, set the start place.
- **VENs:** `create` primes, `spawn` instances, lineage (`create … of <parent>`), `compose`, `elevate`, VEN packs for moving things between worlds.
- **Lore and history:** lore revisions, story-when stamps (`@N`), `history` of things and places, `retime`.
- **Seeds:** a new world can start from `story` (default), `classic`, `void`, `tavern`, `bootstrap`, `office` or `empty`.
- **Undo** of the last builder change in the session.
- A written manual in [docs/manual/](docs/manual/README.md), also shown by the Help button in the browser.

## What is still alpha

- The browser face is the newest part. Its build-tools bar only has a few
  verbs (Dig, Link, Unlink, Describe, Start); everything else is typed.
- Some built-in `help` pages are out of date compared with the manual and the
  commands. Where they disagree, trust the [manual](docs/manual/README.md).
- Checkout and spawn laws exist in the engine but have no player verb yet.
- Cognitive verbs in play (`consider`, `think`, `feel`, `remember`) are mostly stubs.
- The shared desk skins and fonts come from the Pocket ROM desk's skin server
  on port 43170. Without it, the page uses its built-in styling, and the
  Theme menu has no shared skins to list.
- There is no packaged `.wbs` export or named save slots yet.

## Quick start

Python 3.11 or newer. Install the three Python packages it uses:

```
python -m pip install -r requirements.txt
```

Then, from the repository root:

```
python run-standalone.py
```

This starts the browser face and opens [http://127.0.0.1:43360/](http://127.0.0.1:43360/)
in your browser. Use `python run-standalone.py --no-open` to start it without
opening a browser, and press Ctrl+C to stop it. On Windows, `run.bat` does the
same thing. Set `WBS_PORT` to use another port.

The terminal faces, from the repository root (Linux/macOS: put `src` on the
module path first with `export PYTHONPATH=src`; Windows PowerShell: `$env:PYTHONPATH = "src"`):

```
python -m world_studio
python -m world_studio --textual
python -m world_studio --play
python -m world_studio -c look -c inv
```

## Where data lives

A fresh copy ships with no worlds. World files are created in the
repository's own `worlds/` folder the first time you make one, and `worlds/` is
ignored by git, so your worlds stay on your own computer.

| Path | What it is |
|---|---|
| `worlds/<name>.world.db` | one world: VENs, instances, places, lore, history |
| `~/.aidm/saves/` | play copies, so playing never writes to the author's world |
| `~/.aidm/ven-collector/` | VEN packs exported with `vens export` |

World Builder Studio does not use or create a `.mypi/` folder.

## Tests

Install `pytest`, then from the repository root with `src` on the module path:

```
python -m pytest -q tests
```

The tests use scratch worlds only. The network passphrase tests need the
Pocket ROM desk's shared `lan_gate.py`, which is not part of this repository;
set `WBS_SURFACE_GATE` to its path to run them, otherwise they are skipped.

## Running inside a ROM desk

Inside the Pocket ROM desk this app came from, World Builder Studio opens as
a desk window (1280×800) through the desk's window host.
`run-in-deck-host.py` and `prod/` are kept for that setup; the desk host is not
part of this repository. On its own, use `run-standalone.py` as above.

## Layout

| Path | What it is |
|---|---|
| `header.png` | README header banner |
| `run-standalone.py` | starts the browser face and opens it in the browser |
| `run.bat` | Windows launcher that calls `run-standalone.py` |
| `rom.manifest` | window and port description for the ROM desk host |
| `src/world_studio/` | the engine, terminal faces, and browser server |
| `src/world_studio/web_static/` | the browser page |
| `prod/` | terminal chooser launcher for the ROM desk (not needed standalone) |
| `docs/manual/` | the written manual |
| `docs/` | design notes (product map, laws, tools audit) |
| `scripts/dump_help_to_folio.py` | writes the help topics into a world as a folio |
| `tests/` | test suite |
| `CHANGELOG.md`, `IDEAS.md` | shipped changes, and parked ideas |
| `worlds/` | your world files, created on first use |
