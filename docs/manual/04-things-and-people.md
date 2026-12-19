# Things and people

Allowed in studio, office, and play, except where noted.

## Carry

```text
inv
inventory
i
inv --deep
```

With no bins, one inventory grid: prime, name, code. With bins, loose items under **Carrying** and each bin as a bucket. `--deep` opens nested bins one more layer.

```text
take <thing>
take <thing> from <box>
take all from <box>
get <thing>
drop <thing>
```

`take all` pockets every direct takeable content. A bin is taken as a unit; what is inside it stays inside it.

Takeable kinds: thing, folio, bin, sense, symbol, ticket, and a few legacy names. Places, realms, and timelines are not picked up.

You can name a ticket by its `TDF-########` code. `take all from <bin>` is the bulk form. `from <box>` resolves a reachable container in the room or in inventory.

```text
put <thing> in <bin>
put <thing> in <person>
install <thing> in <device>
put <thing> in <nearby place>
```

`install` is `put`. Putting a sense (or a person-archetype) into a person uses an inner slot. Examine still lists those contents under **Here**, with the slot word as a trailer (`feeling`, `archetype`). `who` prints a one-line inner summary under the person.

## Examine

```text
examine <thing>
exam <thing>
inspect <thing>
in <thing>
examine --deep <thing>
```

Detail, then placement inside that instance, then ids in the footer (`#ref`, instance id, prime). `--deep` adds lore bodies. A folio adds a leaf count. A ticket adds a `TDF …` line. A portal adds where it leads and whether it is locked.

Names match the whole token. `silver` can hit `Silver Thread`. A fragment inside a longer token does not. If several copies match, the reply lists them and asks you to qualify: `here`, `inv`, `from <box>`, or `#CODE`.

## People

```text
who
talk <person>
/fin
dialogs
dialogs all
dialogs show <n|slug|title>
```

`who` lists people in the room. In studio, `talk` opens a dialog until you type `/fin`. An empty `/fin` cancels and stores nothing. A finished transcript can show up as a teaser on `who` and on examine. `dialogs` is this room; `dialogs all` is every place. You can stamp, rename, and reopen a transcript from that command's own usage line (`dialogs` with no extra argument prints it).

In play, `talk` does not record a new scene. It replays finished talks with that person in the order they were written. Partner lines play on their own. Each of your lines is a numbered choice, even when there is only one: type `1` to say it. Enter does not skip ahead. `/fin` leaves the scene unfinished. The next bare `talk` continues at the earliest scene you have not finished. `talk <person> | <slug|title|n>` opens that scene, including one you have already heard. A reply does not give you an object yet.

`talk` refuses things that are not people.
