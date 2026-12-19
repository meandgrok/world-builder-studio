# Walk

These verbs exist in studio, office, and play.

## Where you are

```text
look
look --deep
look at <thing>
look in <bin>
l
```

`look` prints the place line, the description, the paths, then presence. Loose items sit under **Here**. Each bin is its own bucket, one level deep. `--deep` (or a trailing `deep`) opens bins one layer further and prints full place lore.

`look at`, `look in`, `look on`, and `look inside` are examine. Prepositions the parser accepts: at, in, into, inside, on, onto, under, within, through.

```text
paths
exits
x
map
```

`paths` lists exits from here. `map` is the local path tree. `go` travels one label:

```text
go through the mirror
g east
```

`go` clears the log after a move in the textual studio.

## Locate

```text
locate
locate self
status
sit
where
whereami
```

These are one command. The title on screen is **Locate · self**: who you are, place, place prime, realm, timeline, coords, path count, inventory. The REPL can echo a one-line strip of the same facts above the prompt.

`locate <code>` as a search across the multiverse is not built. The help page still says "later."

## Portals

A portal is a thing bound to a place. Binding is a builder verb. Using it is allowed in play.

```text
portal <token> -> <place>
portal clear <token>
lock <door>
lock <door> with <key>
unlock <door>
unlock <door> with <key>
```

Travel:

```text
run <app>
run <app> from <device>
enter <door>
open <door>
use <token>
activate <token>
```

A locked door wants `unlock` first. A floor door may need to be dropped in the room before it opens. An app wants to be installed in a bin or device, then `run <app> from <device>`.

```text
logout
```

Leaves a run session and returns you to the place you entered from. It is not `quit`.

## Story entry

```text
start
start here
start set <place>
start clear
```

`start here` marks the place a new play copy begins. Object layout is whatever is in the author world at copy time. In play, `start` only shows that place.
