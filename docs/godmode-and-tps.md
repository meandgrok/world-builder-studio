# @god and TPS

Builder tools on the studio and office faces. Play reads the mouth and the skin. Play refuses `@god`, and its `consider` does not write a crate.

## Vox

Face-slot copy lives in world meta `face_overrides`. `@god` (also `godmode` / `@godmode`) lists, shows, edits, and resets a slot.

```text
@god list
@god show live-echo
@god edit live-echo <<studio
@god reset live-echo
```

Known placeholders in slot text include `{guy}`, `{body}`, `{crate_uid}`, `{tps}`, `{event_u}`, `{cyc}`, `{poster}`, `{room}`. Studio colors `{c1}…{/}` are paint, not format fields.

## Viz

Eight paint slots, C1–C8. Each is a name plus a hex. Markup uses the code.

```text
@god view colorbank
@god edit colorbank C1 -> e8e8ec
@god edit colorbank C1 name Soft White
@god reset colorbank
@god reset colorbank C1
```

`{c1}text{/}` paints from this world's bank.

## Packs

```text
export vox
export vox --full
export viz
import vox
import viz
```

A reseed does not have to eat the mouth and the skin. Overrides stick to that world file.

## Consider and TPS

`consider` writes. It does not list. Bare `consider` is a usage error.

```text
consider I am somewhere.
consider -d the sky holds
consider I am somewhere -e -100000000
consider <<studio
wonder …
```

Each store appends a crate `{crate_uid, kind, cyc, seq, ms}` and hangs it on a TPS shelf. A shelf is one event-unix. Rows are append-only. Both live in world meta (`herenow_crates`, `herenow_tps`), not a new table, and not a replacement for story-when `@N`.

Cycle ʞ is only the `cyc` stamp those crates already carry.

```text
remember considerations
remember consideration 01
research crate <id>
research tps <unix>
```
