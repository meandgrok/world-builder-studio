---
crate: crate.BD35A4F4C1A66975
---

# Start

## Install

From `wbs/`:

```text
pip install -e .
python -m world_studio --help
```

Console scripts, after install: `world-studio` and `world-studio-help`.

The default world file is `wbs/worlds/seed.world.db` (two parents up from the package, under `wbs/worlds/`). Pass `--world path\to\file.world.db` to use another file.

## Launch

```text
python -m world_studio
python -m world_studio --textual
python -m world_studio --face office --textual
python -m world_studio --play -w worlds\seed.world.db
python -m world_studio --play --continue -w worlds\seed.world.db
python -m world_studio -c "look" -c "inv"
```

| Flag | Meaning |
|------|---------|
| `--world` / `-w` | SQLite world file |
| `--reseed` | Delete that file and seed it again. Refused together with `--play`. |
| `--seed` | Flavor used when the file is created or reseeded. Default `story`. |
| `--face studio\|office` | Layout. Default `studio`. |
| `--textual` | Textual screen. Without it, you get the line REPL. |
| `--play` | Copy-on-play under `~/.aidm/saves/`. Author world stays put. |
| `--continue` | With `--play`, reopen the last play save instead of a new game. |
| `-c` / `--command` | Run a verb and exit. Repeatable. |

In the REPL, `quit` (also `exit`, `q`) leaves. `clear` wipes the log. `help` opens the in-game cheat sheet. `world-studio-help` is the same catalog in a second terminal, with no world open.

The ROM launcher opens a console first. That screen is the game door:

| Choice | What it opens |
|--------|----------------|
| Create file | A `worlds/*.world.db` you are building, in the studio. You can also type a path. |
| Play → saved game | The play copy under `~/.aidm/saves/` for that create file. |
| Play → new game | A new play copy of a create file. The create file stays as you left it. |
| New file | A new file in `worlds/`. `empty` is a blank world. The other names are seeds. |

Quitting the studio returns to that door.

## Seeds

`--seed` only applies when the world is first created or you pass `--reseed`.

| Seed | You arrive in |
|------|----------------|
| `story` (default) | The Hearth of Unfinished Maps. A short story spine, realms Woven and Story-Deep, timelines Told-Time, Echo, and Shattered off to the side. |
| `classic` | The older Seed Multiverse tour. |
| `void` | One unformed place, a builder, one book. No exits. |
| `tavern` | Wick & Whisper. |
| `bootstrap` | Base / Start / a place called Herenow, and a Builder. No props, no paths. |
| `office` | Digital Office on the Wire, timeline Workday. Lobby and rooms, operator, office face codes (`com-7f3a2c` style). |
| `empty` | Empty Suite on the same wire. One room, you, no paths. Office codes. This is not an alias of `void`. |

`void` and `blank` are the story void. `office` and `company` are the furnished office. Story worlds keep legacy codes (`RLM-001`). Office and empty set `ven_code_style=office` before the first prime is minted.

Reseed eats the file, including face overrides and TPS crates, unless you exported vox and viz first. See [Mouth, skin, and memory](10-god-and-tps.md).

## A first loop

Studio, story seed, textual:

```text
python -m world_studio --textual --reseed --seed story
```

Then, in the prompt:

```text
look
paths
go <a label you see>
inv
locate
```

Office, empty suite, to build a company from a bare room:

```text
python -m world_studio --face office --textual --reseed --seed empty
```

Play, without touching the author file:

```text
python -m world_studio --play --textual -w worlds\seed.world.db
```

`dig` in that session answers that you are not in the builder. `start` there can show the entry place; setting it is a studio verb.
