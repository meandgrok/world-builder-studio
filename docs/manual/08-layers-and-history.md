# Layers and history

Studio and office for authoring. Play can read the coords on `locate` and can `go`. Changing a layer is a builder verb.

## Realm and timeline

Every instance sits in a realm instance and a timeline instance. Coords on `locate` read `Realm / Timeline`.

```text
realm
realms
realm set <name>
timeline
timelines
tl
timeline set <name>
timeline here
```

`realm` and `timeline` with no argument list them. `set` assigns the current place (and the usage line on a bare `timeline` / `realm` shows create as well). Seeds ship a pair already: story uses Woven and Told-Time; office uses Wire and Workday; void uses Unformed and First Breath; bootstrap uses Base and Start.

## Story-when

Movement and many builder acts record a history event. The stamp is `@N` or `@unknown`.

```text
history <thing>
take <thing> when @2
take <thing> --when 0
retime <event> @3
```

`history` is the life of an item. `retime` fixes the stamp on a history event, including its other legs (the room that gave, the person who received). `@0` and `@unknown` are the unset stamp.

This clock is not TPS. A consideration crate can carry a `cyc` stamp of ʞ. That stamp does not move story-when, and `@N` does not file a crate.

## History versus lore

History is the event log of actions (take, put, go-related records). Lore is prose revisions you append with `lore add`. A finished dialog can also land as a lore-shaped entry authored `dialog`, so examine-deep can point back at `dialogs show`.
