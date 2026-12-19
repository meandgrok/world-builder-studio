# Office

Tickets, roadmap import, and the SELF layout. The verbs also run in studio. Play does not include them.

## The office face

```text
python -m world_studio --face office --textual --seed office
python -m world_studio --face office --textual --reseed --seed empty
```

The screen is a log plus a SELF pane, about 60/40. Inventory stays visible. A folio opens in that pane, not in a modal. Help prints into the log instead of a studio help rail.

`--face office` without `--textual` is still the line REPL. The rail is the textual layout.

Office and empty seeds set office face codes and a world named Digital Office or Empty Suite. The story seed does not.

## Print a ticket

One shared ticket prime. Each slip is an instance with a `TDF-########` code in its state. Slips are takeable.

```text
print ticket -t date -k due -n Ship Window -d 2026-03-01
print ticket -t date -k range -n Global Release -d Jan 20 - Feb 15 2026
print ticket -t note -n Sticky -d remember milk
print ticket -t label -n Project Alpha -d ALPHA
print ass -n Sprint Owner -d Operator -k lead
print assignment -t assignment -n Sprint Owner -d Operator -k lead
```

| Flag | Meaning |
|------|---------|
| `-t` / `--subtype` | `date`, `assignment`, `label`, `note`, `tag` |
| `-k` / `--kind` | Date shape (`due`, `range`, …) or, on an assignment, the staff role (`lead`) |
| `-n` / `--name` | Slip title |
| `-d` / `--desc` | Date text, note body, label brick, or the person being assigned |

`print ass` requires `-d` to name a person prime (the office seed has Operator). A thing is refused.

Look sorts tickets by subtype: date (earlier first), then label, then note. Date rows can lead with `ACTIVE`, `OVER`, or `NEXT`. Assignment rows lead with the role. The row order is phase or role, title, brick, `TDF-` id.

```text
examine TDF-12345678
take Ship Window
destroy ticket Ship Window
destroy ticket TDF-12345678
shred ticket <slip>
```

`destroy` hard-deletes that slip. `undo` restores it from a snapshot. It refuses anything that is not a TDF. Use `despawn` to shelve ordinary things.

```text
nuke <prime>
purge <prime>
```

Deletes a prime and its instances. No undo. Some primes are blocked (the command says why). This is the sharp tool. Despawn is the soft one.

## Roadmap import

A Confluence-style date list becomes a product bin on the floor, with a dates bin of ticket slips.

```text
import roadmap <<studio
roadmap import <<studio
import roadmap from <folio> [leaf n]
```

The editor title is the product name (`27BG-111 - The Castaway`). The buffer is the date lines (`Nov 17, 2025 - Dec 15, 2025: Design Phase`). Importing from a folio leaf uses that leaf's title and body the same way.
