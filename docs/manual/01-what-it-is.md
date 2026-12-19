---
crate: crate.80722CD35CF7C6AF
---

# What it is

World Builder Studio is a terminal world you inhabit. Places, people, things, books, and feelings are records in one SQLite file (`*.world.db`). You walk them with verbs. You author them with the same verbs.

The installable package is `world_studio`, run as `python -m world_studio`. The folder is `wbs/`.

## Three faces, one kernel

| Face | Launch | What changes |
|------|--------|----------------|
| Studio | `python -m world_studio` | Full builder. Soft folio reader. Help can sit in a side rail when you use `--textual`. |
| Play | `python -m world_studio --play` | A copy of the author world. A short verb list. The author file is not written. |
| Office | `python -m world_studio --face office --textual` | Same builder verbs as studio. The screen is a log plus an always-on inventory pane (SELF). |

`--play` and `--face office` do not combine into a fourth shell. Play ignores the office layout and uses the play allowlist.

## Two nouns

**VEN** (prime). The idea: a person, a place, a kind of thread, a realm. Created with `create`. Listed with `vens`.

**Instance.** One situated copy of that idea: this desk, this person in this room, this copy of the book. Created with `spawn` or `dig`. You look at instances. You walk into place instances.

A prime can have many instances. `instances <name>` lists them. `elevate` turns one lived instance into a new prime under the old one.

## What holds what

Anything can contain anything. A room holds people and bins. A bin holds things. A person can hold a sense. Look shows **placement**, not a kind taxonomy: loose items under **Here**, each bin as its own bucket.

Paths between places are **links**. Types: `spatial`, `dimensional`, `temporal`, `narrative`, `conditional`. You travel with `go <label>`.

## Two clocks

**Story-when** (`@N`, `@unknown`) is the history of an item moving through the story. `history` and `retime` use it.

**TPS** is a shelf of consideration crates, one shelf per event-unix. `consider` writes there. It does not replace `@N`.

## Mouth and skin

**Vox** is the copy the world speaks: face slots stored on that world file. **Viz** is eight colors, C1–C8. `@god` edits both. Play reads them and refuses `@god`. Studio markup `{c1}text{/}` paints from the bank on that file.
