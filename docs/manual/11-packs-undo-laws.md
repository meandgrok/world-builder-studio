# Packs, undo, laws

## Undo

```text
undo
u
```

Undoes the last builder action that pushed a snapshot: take and put, link rename, unlink, destroy ticket, and other acts that say they support undo. `nuke` does not. Play has `undo` only if you typed a play verb that recorded one; most play motion is still history, and history is not the undo stack.

`clear` wipes the screen log. It does not undo the world.

## VEN packs

```text
vens
vens place
vens tree
vens types
vens export <prime>
vens export inst <thing>
ven load
ven load <pack-name>
```

Export writes a collector pack under the AIDM home (`~/.aidm/ven-collector`). A prime export takes description, lore, wiki links, and folio text. Instances stay behind unless you force an instance pack (`vens export inst …`). `ven load` imports into the current place and ensures the prime.

Tree packs (a root instance plus nested contents) import with the same loader when the file is a tree pack. The lived title is stamped with the origin world, so a kit from `ven-minter` arrives as `Desk Kit · ven-minter`. That suffix is the importer's rule.

`lineage` and `compose` describe structure already in the world. They are not the pack format.

## Checkout and spawn laws

`world_studio.laws` stores capacity on an instance: how many seats, whether the seat is exclusive, how many are taken, and whether the seat `can_dwell`. A required pack is a list of prime ids that must already exist before a rule-based spawn. Spawn either pins a new instance to a specific seat or finds a free dwell seat.

There is no player verb for this yet. It is kernel API. The note is [../laws.md](../laws.md).

## Not built

Dreaming is not a command and not a background sim. Idle primes stay as written until you write them. The paper is `adm/dreaming.md`.

Also absent, on purpose: a zero-only shell that hides dig and folio, a mentor workshop, a Chester ledger, and a second clock that replaces `@N`.
