# Command index

The first token is the verb. Aliases share a row. **Play** means the allowlist in play mode. Studio and office accept every row. Play-only stubs are marked.

| Verb | Aliases | Play | Role |
|------|---------|------|------|
| look | l | yes | Place, paths, presence |
| go | g | yes | Travel a path label |
| paths | exits, x, ways, path, waypoints, way | yes | List exits |
| map | graph | yes | Local path tree |
| locate | status, sit, situation, where, whereami | yes | Avatar where-now |
| run | enter, open, use, activate | yes | Portal travel. `open` also opens folios |
| lock | | yes | Lock a door, optional key |
| unlock | | yes | Unlock a door, optional key |
| logout | logoff, log-out | yes | Leave a run, return to entry |
| inv | inventory, i | yes | What you carry |
| take | get | yes | Pick up, from a bin, or take all |
| drop | | yes | Put back on the floor |
| put | install | yes | Into a bin, person, device, or nearby room |
| examine | exam, inspect, in | yes | Detail |
| who | | yes | People here |
| talk | | yes | Studio: write until /fin. Play: choose the reply |
| dialogs | dialog | yes | Transcripts |
| lore | | yes | Revisions |
| folio | book | yes | Leaves |
| read | | yes | Open folio text |
| wiki | | yes | Dossier |
| help | ? | yes | In-game cheat sheet |
| clear | clr | yes | Blank the log |
| quit | exit, q | yes | Leave |
| start | | show | In play, show only. In studio, set the entry place |
| consider | wonder | stub | Studio: write a crate. Play: reserved, no write |
| remember | | stub | Studio: list or open a crate. Play: reserved |
| think | | stub | Play only. Reserved. Not a studio verb |
| feel | | stub | Play only. Reserved. Not a studio verb |
| portal | | | Bind a token to a place |
| dig | | | Place, or a thing on the floor |
| link | | | Connect, or `link rename` |
| unlink | delink | | Remove a path |
| @desc | | | Description |
| text | | | Editor revision log |
| create | /c | | New prime |
| spawn | /s | | New instance |
| rename | call | | Retitle instance or `rename here` |
| instances | inst | | Copies of a prime |
| history | | | Story-when life of an item |
| retime | retimes, when-set | | Fix `@N` on a history event |
| despawn | lose | | Shelve in Lost Dept |
| reclaim | | | Bring back from Lost Dept |
| lost | | | List Lost Dept |
| elevate | | | Instance becomes a new prime |
| vens | | | List or export primes |
| ven | | | Load a pack |
| lineage | | | Parent and children |
| compose | | | Prime-level parts |
| kinds | | | Roots |
| timeline | timelines, tl | | List, create, assign |
| realm | realms | | List, create, assign |
| undo | u | | Last snapshot |
| print | | | Ticket slip |
| destroy | shred | | Delete one TDF slip |
| nuke | purge | | Delete a prime |
| import | | | `import roadmap` or `import vox` / `import viz` |
| roadmap | | | Alias into roadmap import |
| export | | | `export vox` / `export viz` |
| @god | godmode, @godmode | | Vox slots and colorbank |
| research | | | Crate report or TPS shelf |

`/fin` is not a world verb. During studio `talk`, every line is dialog until `/fin`. During play `talk`, `/fin` leaves the scene unfinished, and a number chooses the reply.

`help <verb>` still opens a page when that topic exists. Pages for `print`, `roadmap`, `@god`, and `consider` match this manual. Older pages can use retired titles. Prefer this index when you are learning the surface, and the verb's own usage line when you are learning its flags (`dig`, `lore`, `print`, and `dialogs` with no argument each print theirs).
