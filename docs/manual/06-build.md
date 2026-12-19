# Build the stage

Studio and office. Play refuses these.

## Dig

```text
dig Quiet Gallery
dig place/app Mailroom
dig bin Table | Oak.
dig thing Pink Button | A button she found.
dig box/calendar Q3 2026
```

A bare name, or `place` / `place/<subtype>`, makes a free-standing place. You link it afterward. It does not automatically become the room you are standing in.

A leading kind (`bin`, `thing`, `folio`, …) creates a prime if needed and an instance on the floor here. `box` and `crate` mean `bin`. `dig bin Table` is furniture you can take. `dig Table` is a place named Table.

Optional realm and timeline clauses follow the same command when you pass them the way `dig` usage prints them (`dig` with no argument).

## Link

```text
link <label> -> <place>
link <label> -> <place> both
unlink <label>
unlink <label> both
delink <label>
link rename <old> as <new>
```

`both` writes the reverse path with the same label. `undo` restores an unlink or a rename.

The rename command checks for an exit that already uses the new label from this room. That check does not catch every collision yet: renaming `path-a` to an existing `path-b` can still report success. After a rename, run `paths` and look.

Link types default to spatial. The stored types are spatial, dimensional, temporal, narrative, and conditional.

## Description

```text
@desc
@desc <text>
@desc on <thing> <text>
@desc <<studio
@desc on <thing> <<studio
```

Sets the description of the current place, or of a named instance. `<<studio` opens the editor. Stored studio text is painted on look and examine.

```text
text log
text show
text restore
```

The editor keeps a revision log. `text` with no argument prints its own usage.

## Studio markup

Opt-in. A body saved from `<<studio`, or one that carries the studio header, is painted. Plain descriptions stay plain.

| Write | Effect |
|-------|--------|
| `**bold**` | bold |
| `_italic_` | italic |
| `` `code` `` | code-ish |
| `# heading` | heading |
| `> quote` | dim quote |
| `{c1}text{/}` | color C1 from this world's bank |
| `{c1}text{/c1}` | same, closed by name |
| `{dim}…{/}` | dim, not a bank slot |
| `:Label: value` | a field row |

`{c1}` uses the viz bank, not a fixed palette. See [Mouth, skin, and memory](10-god-and-tps.md).

## Where play begins

```text
start here
start set <place>
start clear
```

Only the entry room. Publishing a play copy freezes the author layout into `~/.aidm/saves/`. Building further in studio does not rewrite an existing play save until you start a new game (omit `--continue`).
