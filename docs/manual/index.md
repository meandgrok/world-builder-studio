---
crate: crate.F91FA4AD1C1650A3
---

# Mega WBS manual

This is the manual for the current World Builder Studio: one kernel in `wbs/`, package `world_studio`, three faces.

The in-game `help` pages are a second catalog. They lagged the verbs. When a page and this manual disagree, trust this manual, then the command itself. The live list is the dispatch in `wbs/src/world_studio/commands.py`.

## How to read it

| Chapter | What it covers |
| --- | --- |
| [What it is](01-what-it-is.md) | Kernel, faces, the words VEN and instance |
| [Start](02-start.md) | Install, world files, seeds, studio / play / office |
| [Walk](03-walk.md) | Look, go, map, locate, portals |
| [Things and people](04-things-and-people.md) | Inventory, take, put, examine, talk |
| [Read](05-read.md) | Lore, folio, wiki |
| [Build the stage](06-build.md) | Dig, link, descriptions, studio markup, start place |
| [Mint](07-mint.md) | Create, spawn, lineage, compose, elevate, kinds |
| [Layers and history](08-layers-and-history.md) | Realm, timeline, story-when @N |
| [Office](09-office.md) | SELF rail, tickets, roadmap import |
| [Mouth, skin, and memory](10-god-and-tps.md) | @god, colorbank, consider, TPS |
| [Packs, undo, laws](11-packs-undo-laws.md) | VEN packs, undo, checkout, what is not built |
| [Command index](12-command-index.md) | Every verb, and which face accepts it |

## Where the screen and the old help still disagree

These are current gaps, not future ideas:

- `examine` of a person lists inner contents under **Here**. Help still says that bucket should be titled **Inner life**. `who` still summarizes those contents.
- `link rename` has a collision check. In one case (`path-a` renamed to an existing `path-b`) the rename still succeeds.
- Several help pages still say `Status`, `Full room view`, or `same command`. The screen says `Locate · self`.

## What this manual does not cover

`dos/` and `miwbs/` are old trees. Do not install them beside `world_studio`. Dreaming is a paper in `adm/dreaming.md` and is not a command. There is no mentor workshop and no Chester ledger. Cycle ʞ is only a stamp on a crate. It is not a fourth face and it does not replace story-when `@N`.
