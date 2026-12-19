# Mouth, skin, and memory

Studio and office. Play reads the result and refuses the editor.

A longer cheat-sheet lives in [../godmode-and-tps.md](../godmode-and-tps.md). This chapter is the working set.

## Vox

Face-slot text is stored on the world as `face_overrides`. Aliases: `@god`, `godmode`, `@godmode`.

```text
@god list
@god show live-echo
@god edit live-echo <<studio
@god reset live-echo
@god reset
```

`list` shows slots and a type column (live, usage, error, and so on). `edit … <<studio` opens the writer. `reset` on one slot restores factory text. There is no mentor workshop behind `@god`. `mint` and `equip` are not commands.

Slots can contain placeholders such as `{guy}`, `{body}`, `{crate_uid}`, `{tps}`, `{event_u}`, `{cyc}`, `{poster}`, `{room}`. `{c1}` is paint, not a format field.

## Viz

Eight slots, C1–C8. Each is a name plus a hex. Markup uses the code.

```text
@god view colorbank
@god edit colorbank C1 -> e8e8ec
@god edit colorbank C1 name Soft White
@god reset colorbank
@god reset colorbank C1
```

`{c1}text{/}` in a studio body paints from this file's bank. Another world file has another bank.

Chrome slots paint the TUI itself. They are not markup tokens. `{bg}` does not paint.

```text
@god edit colorbank BG -> 1a1020
@god edit colorbank LOG -> 121218
@god edit colorbank BAR -> 1a1020
@god edit colorbank CMD -> 000000
@god edit colorbank RAIL -> 101018
@god reset colorbank LOG
```

`BG` washes the whole screen: the field, the print-out, the top bar, the command line, and the side rail. `LOG` is the print-out, `BAR` is the top bar, `CMD` is the command line, and `RAIL` is the help rail in studio or the self rail in office. Set one of those to keep that part its own color. Reset it and the part follows `BG` again.

Until you set `BG`, studio stays near-black and office stays blue, each part on its own face color. A change applies on the next command in a running TUI, and on the next launch.

## Packs for the mouth and skin

```text
export vox
export vox --full
export viz
import vox
import viz
export vox path\to\mine.vox.json
import viz path\to\mine.viz.json
```

Default files sit beside the world: `face.vox.json`, `colorbank.viz.json`. `--full` writes every slot, not only overrides. Ritual: export, reseed, import. Reseed otherwise eats them.

`import` without `vox` or `viz` is the roadmap importer, not this. `export` without `vox` or `viz` is not a VEN pack; VEN packs are `vens export`.

## Consider and TPS

`consider` writes. It does not list. A bare `consider` is a usage error.

```text
consider I am somewhere.
consider -d the sky holds
consider I am somewhere -e -100000000
consider <<studio
wonder I am somewhere.
```

Each store appends a crate and hangs it on a TPS shelf. One shelf is one event-unix. If you omit `-e`, the shelf is the ingest time. Negative unix is allowed (`-e -100000000`). The reply prints the echo and a small instrument block: crate id, TPS id, event, room, `cyc`.

Storage is world meta: `herenow_crates`, `herenow_tps`. Not a new table. Not story-when.

```text
remember considerations
remember consideration 01
remember 01
research crate <id>
research tps <unix>
research consideration 01
```

`research consideration` is an alias of `remember`. `research tps` shows that shelf.

In play, `consider`, `wonder`, `remember`, `think`, and `feel` are reserved stubs. They do not write a crate. `think` and `feel` are not builder commands at all; only play recognizes them, and only to say they are reserved.

Cycle ʞ is the default `cyc` stamp on a crate. It is not a shell.
