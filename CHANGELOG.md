# Changelog

Short record of **shipped** work. Newest first.  
Ideas and doctrine live in [IDEAS.md](IDEAS.md) and [docs/product-map.md](docs/product-map.md).

Format: dated bullets, one line each — what landed, not a full story.

---

## 2026-11-12

- **Look header:** one row — small-caps name kicker, kind as a tiny muted tag, realm/timeline only when named; no repeated title, no empty dash placeholders; a copy with its own name keeps the prime name in small muted text; close and VEN disclosure stay
- **Workbench panes:** terminal rail moved to the left, with a thin collapse bar; editor card also collapsible; both resizable (drag or arrow keys), widths and collapse remembered; object look printout mutes duplicate timeline context and tucks VEN/id details into a closed disclosure; a suggestion chip now runs the command, not just fills the MIRA line
- **LAN desk:** `run-lan.bat` serves port 43360 on the home network, gated by the Surface `lan.local` passphrase; loopback stays unlocked
- **Room prose links:** words in a room's prose that name a placed thing (its name, prime, subtype or tags; whole words, any case, plurals) glow in the thing's VIZ slot (things C6, people C9) and are clickable; render-time only, stored text untouched; `[[words|REF]]` links words to a thing, `[[words|-]]` never glows (`wordmatch.link_html`)
- **In-room look:** clicking a glowing word or an "In this room" chip, or typing `look at X` / `examine X`, prints the look under the prose (newest open, last 3 kept, × to close) and still in the log; Build also opens the card

## 2026-08-10

- **Play mode:** `--play` shell (IF allowlist); builder verbs refuse with “Not in play.”; help filtered; cognitive verbs reserved as stubs (`consider` / `think` / `feel` / `remember`)
- **Copy-on-play:** play opens `~/.aidm/saves/<world>/current.play.db` (author world safe); `--continue` reopens save without re-applying start
- **Start place:** `start` / `start here` / `start set` / `start clear`; seeds stamp entry; new-game `apply_start_position` moves PC only (objects = whole-world snapshot)
- **Ship chrome:** play banner / TUI title `WBS - {title}`

## 2026-07-16

- **locate self:** avatar where-now readout (replaces status as the preferred verb); bare `locate` same; `locate <code>` reserved/planned; temporary aliases status/sit/whereami/where
- **retime:** `retime HST-NNN when @N` (or `--when` / bare `@N` / `unknown`) rewrites story when on every leg of that event; undo restores prior stamps
- **History where:** each row stores place + realm + timeline ids and snapshotted names; list lines show `Place · Realm / Timeline`
- **Rename history:** `rename` / `call` writes a `rename` life-of-item row on the instance (`Old → New`, optional `when @N` / `--when`, shared `HST-…`)
- **History event codes:** shared `HST-NNN` on all legs of one act; `history HST-001` / `history event …` lists every subject; lines show the code
- **Movement legs expanded:** take/drop also record place + player; spawn onto floor records place `receive`; put/take-from keep vessel; `history me` / `history here`
- **Movement history:** `take` / `drop` / `put` write life-of-item rows; put and take-from also record the vessel (`receive` / `give`); optional `when @N` / `--when N` (default `@unknown`, own craft time per act)
- **Create/spawn flags:** free-order `--type/--name/--desc/--when` (and short `-t -n -d -w`); legacy `|` / `when @N` still work
- **History backbone:** timeline nodes + life-of-item `history_entries`; `create`/`spawn`/`lore` take `when @N` or `when @unknown`; `history nodes|here|on|ven` (extended bag/visit/fold ideas kept in product-map, not built)
- Add [docs/product-map.md](docs/product-map.md) — ADM / Silo / AIDM / Forestry / history doctrine in-repo
- Link product map from [IDEAS.md](IDEAS.md)
- Add this changelog

## 2026-07-16 — initial public tree

- Initial commit: World Studio core (`world_studio`) — lean VEN kinds, folio reader, wiki soft reader, bootstrap Herenow seed, paths vocabulary, tests
- Package name `world-studio` / module `world_studio`; product name AIDM World Studio
