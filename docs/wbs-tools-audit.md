# WBS (mira.wbs) — tools / autocomplete / help audit
Read-only audit, Sun Oct 18 2026 (EDT). Source: `WORLD-BUILDER-STUDIO\src\world_studio` + `docs\manual`. No files changed.

## TL;DR
There are **four** separate lists of commands, and nothing ties them together:

| Surface | Where it lives | Size |
|---|---|---|
| Engine (the truth) | `commands.py` `_dispatch()`: one long `if cmd == …` chain (~60 verbs + aliases); `play_mode.PLAY_COMMANDS` allowlist | ~60 verbs |
| Build-tools bar | hardcoded in `web_static/index.html` `<nav id="tools">` + `TOOLS` object in `app.js` | **5** (Dig, Link, Unlink, Describe, Start) |
| Autocomplete strip | `offersFor()` in `app.js`, built from the current room's data | **5 kinds**: look, go-exits, inv, look at <thing>, undo |
| Terminal `help` | `help_topics._HELP_INDEX_CATEGORIES` (cheat sheet) + `_TOPICS` (pages) | 46 index entries, 49 topic pages |
| Help pop-up | `help.html`/`help.js` → `/api/manual` → `web_manual.py` → renders `docs/manual/*.md` | 13 prose chapters; ch.12 = full command table |

So the pop-up isn't a "fork" of the terminal help at all. It shows the **written manual** (markdown book), a different text from a different source.

## 1+2. Command inventory and coverage
Legend: **Bar** = build-tools header · **Auto** = autocomplete strip · **Pop** = help pop-up (manual; ✓ = in the ch.12 command index) · **Term** = terminal `help` cheat sheet (✓) / topic page only (p) · **Play** = allowed in play mode.

### Movement & place
| Verb (aliases) | Purpose | Bar | Auto | Pop | Term | Play |
|---|---|---|---|---|---|---|
| look (l) | Describe the room; `look at/in/on X` = examine | | ✓ (+look at X) | ✓ | ✓ | ✓ |
| go (g) | Travel a path by label | | ✓ (exit lines) | ✓ | ✓ | ✓ |
| paths (exits, x, ways, path, waypoints, way) | List exits | | | ✓ | ✓ | ✓ |
| map (graph) | Local path tree | | | ✓ | ✓ | ✓ |
| locate (status, sit, situation, where, whereami) | Where your avatar is | | | ✓ | ✓ | ✓ |
| run (activate, use, enter) | Portal travel | | | ✓ | ✓ | ✓ |
| open | Open a door/portal or a folio (smart) | | | ✓ (under run) | | ✓ |
| lock / unlock | Lock/unlock portal doors, optional key | | | ✓ | ✓ (lock only) | ✓ |
| logout (logoff, log-out) | Leave a run session | | | ✓ | ✓ | ✓ |
| start [here/set/clear] | Show/set new-game entry place | ✓ | | ✓ | ✓ | show only |

### Things & inventory
| Verb | Purpose | Bar | Auto | Pop | Term | Play |
|---|---|---|---|---|---|---|
| inv (inventory, i) | What you carry | | ✓ | ✓ | ✓ | ✓ |
| take (get) | Pick up / take from bin / take all | | | ✓ | ✓ | ✓ |
| drop | Put on floor | | | ✓ | ✓ | ✓ |
| put (install) | Into bin, person, device, nearby room | | | ✓ | ✓ | ✓ |
| examine (exam, inspect, in) | Detail a thing | | (via look at) | ✓ | ✓ | ✓ |
| portal | Bind a thing to a place-world for run | | | ✓ | ✓ | |

### People & lore
| Verb | Purpose | Bar | Auto | Pop | Term | Play |
|---|---|---|---|---|---|---|
| who | People present | | | ✓ | ✓ | ✓ |
| talk | Dialog until /fin (play: pick reply) | | | ✓ | ✓ | ✓ |
| dialogs (dialog) | Transcripts here / all | | | ✓ | ✓ | ✓ |
| wiki | VEN/instance dossier | | | ✓ | ✓ | ✓ |
| folio (book) | Folio open/read/leaves | | | ✓ | ✓ | ✓ |
| read | Shorthand for `folio open` | | | ✓ | | ✓ |
| lore | Place lore / `lore ven …` | | | ✓ | ✓ | ✓ |

### Building places
| Verb | Purpose | Bar | Auto | Pop | Term | Play |
|---|---|---|---|---|---|---|
| dig | Make a place (or thing on floor) [realm/timeline] | ✓ | | ✓ | ✓ | |
| link (+ `link rename`) | Connect/rename paths | ✓ | | ✓ | ✓ | |
| unlink (delink) | Remove a path | ✓ | | ✓ | (inside link) | |
| @desc | Place/instance description | ✓ (Describe) | | ✓ | ✓ | |
| text | Editor save history (log/show/restore) | | | ✓ | ✓ | |
| studio-text | Markup help topic (not a verb) | | | | ✓ | |

### Creator (VEN primes & instances)
| Verb | Purpose | Bar | Auto | Pop | Term | Play |
|---|---|---|---|---|---|---|
| create (/c) | New prime VEN | | | ✓ | ✓ | |
| spawn (/s) | Instance a VEN (`spawn x as Title`) | | | ✓ | ✓ | |
| rename (call) | Retitle thing/place | | | ✓ | ✓ | |
| instances (inst) | Copies of a prime | | | ✓ | ✓ | |
| history | Story-when life of an item | | | ✓ | ✓ | |
| retime (retimes, when-set) | Fix @N on a history event | | | ✓ | ✓ | |
| despawn (lose) | Shelve in Lost Dept | | | ✓ | ✓ | |
| reclaim (unlose, findlost) | Bring back from Lost Dept | | | ✓ | | |
| lost | List Lost Dept | | | ✓ | | |
| elevate | Instance → new prime | | | ✓ | ✓ | |

### Management / office
| Verb | Purpose | Bar | Auto | Pop | Term | Play |
|---|---|---|---|---|---|---|
| vens | List/export primes | | | ✓ | ✓ | |
| ven | Load a pack | | | ✓ | | |
| lineage | Parent/children path | | | ✓ | ✓ | |
| compose | Prime-level parts | | | ✓ | ✓ | |
| kinds | List root kinds | | | ✓ | ✓ | |
| concepts | VEN model explainer (topic only) | | | | ✓ | |
| print | Print a TDF ticket slip | | | ✓ | ✓ | |
| destroy (shred) | Delete one TDF slip | | | ✓ | | |
| nuke (purge) | Delete a prime | | | ✓ | | |
| import (roadmap / vox / viz / face / colorbank) | Import roadmap or packs | | | ✓ | | |
| roadmap | Alias → import roadmap | | | ✓ | ✓ | |
| export (vox / viz) | Export packs | | | ✓ | | |

### Layers
| Verb | Purpose | Bar | Auto | Pop | Term | Play |
|---|---|---|---|---|---|---|
| timeline (timelines, tl) | List/create/assign | | | ✓ | ✓ | |
| realm (realms) | List/create/assign | | | ✓ | ✓ | |

### God / TPS / cognitive
| Verb | Purpose | Bar | Auto | Pop | Term | Play |
|---|---|---|---|---|---|---|
| @god (godmode, @godmode) | Vox slots + colorbank | | | ✓ | ✓ | |
| ↳ view / colorbank / viz | Show colorbank | | | (prose ch.10) | (p) | |
| ↳ voxlist / vox / faces / list / ls / slots | List vox slots | | | (ch.10) | (p) | |
| ↳ show / get / cat <slot\|code> | Show one slot | | | (ch.10) | (p) | |
| ↳ reset / clear / default / factory | Reset slot or colorbank (one/all) | | | (ch.10) | (p) | |
| ↳ edit <slot> … / edit colorbank Cn -> hex | Edit slot / color | | | (ch.10) | (p) | |
| consider (wonder) | Studio: store a crate on TPS shelf; play: stub | | | ✓ | ✓ | stub |
| remember | List/open a crate; play: stub | | | ✓ | | stub |
| research | Crate report / TPS shelf | | | ✓ | | |
| think, feel | Reserved play-only stubs (no studio verb) | | | ✓ | | stub |

### Session
| Verb | Purpose | Bar | Auto | Pop | Term | Play |
|---|---|---|---|---|---|---|
| undo (u) | Undo last builder action | | ✓ (studio) | ✓ | ✓ | |
| clear (clr) | Blank the log | | | ✓ | ✓ | ✓ |
| help (?) [term / code / section] | Cheat sheet / topic page | | | ✓ | ✓ | ✓ |
| quit (exit, q) | Leave | | | ✓ | ✓ | ✓ |
| /fin | Ends a studio talk session (not a world verb) | | | ✓ | (in talk) | ✓ |

**Coverage counts (≈62 verbs):** Bar 5 · Autocomplete 5 kinds (all play/nav) · Pop-up manual ≈ all verbs (but subcommands only as prose) · Terminal cheat sheet 46 entries. Missing from terminal help: open, read, unlock (folded), unlink (folded), reclaim, lost, ven, destroy, nuke, import, export, remember, research, think/feel.

## 3. Help pop-up vs terminal help — why they diverge
- **Terminal `help`** (TUI and the web log when you type `help`): `commands._help` → `help_topics.render_help_index` → `help_ui.render_cheat_sheet`, fed by the hardcoded `_HELP_INDEX_CATEGORIES` (9 coded sections: 11, 12 …) and per-verb Rich-markup pages in `_TOPICS`. Play mode filters sections via `play_mode.PLAY_HELP_CATEGORIES`.
- **Pop-up** (`help-open` button → `help.html` window): `help.js` fetches `/api/manual` → `web_manual.py` reads `docs/manual/*.md` (13 chapters, last edited Sep 30–Oct 3) and renders markdown to HTML. Its docstring says it deliberately reads the manual "and does not copy them into another book".
- So they are **two independently hand-written texts**: one a coded cheat sheet with usage pages, the other a prose book plus a command table. Neither reads the dispatcher. They differ in grouping (cheat-sheet sections vs book chapters), coverage (the manual table has ~15 verbs the cheat sheet lacks), wording, and freshness. The manual even admits "older pages can use retired titles". Play mode also isn't applied in the pop-up: it always shows the full studio manual.

## 4. Where autocomplete gets its words
`app.js` `offersFor(scene)` / `paintSuggest()`. No verb list at all: it builds up to 5 full lines from the live scene JSON. Those are `look`, each exit's `line` (go commands), `inv`, `look at <name>` for visible/held items, and `undo` outside play. It then prefix-filters on what's typed, and Tab takes the first one. Typing `dig`, `spawn`, `@god`, etc. gets **no** suggestions, because those words aren't anywhere in the client.

## 5. Cleanest fix: one command registry
1. Add `world_studio/registry.py` with one `Command` record per verb: `name, aliases, group, summary, usage, play (yes/show/stub/no), subcommands[], arg_kind (exit/item/place/ven/slot/none), handler, tool_form (optional fields for the bar), topic_page (optional)`.
2. **Dispatch** becomes an alias→record lookup that calls `handler` (replacing the if-chain and `PLAY_COMMANDS`/`_CREATOR_SHORTHAND`).
3. **Terminal help**: generate the cheat sheet from `group` + `summary`, so codes stay stable by order. `_TOPICS` stays as long pages keyed by `name`, and a test fails if a registry verb has no summary.
4. **Web**: serve it at `GET /api/commands?mode=play|studio`.
   - **Autocomplete**: complete the first word from names and aliases. After the verb, use `arg_kind` to pull candidates from the scene (exits, items, people) and subcommands for `@god`, `timeline`, etc.
   - **Build bar**: render buttons for every record with `tool_form` (or a grouped dropdown per `group`) instead of hardcoded HTML.
   - **Help pop-up**: add a "Commands" tab rendered from the same JSON (group → summary → usage → topic page), and keep the manual chapters as the "Guide" tab. Then generate `12-command-index.md` from the registry, or drop it.
5. Add a CI/unit test so every token handled by dispatch must exist in the registry, and vice versa, so they can't drift.
