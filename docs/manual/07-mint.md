# Mint

Studio and office. Play refuses these.

## Kinds

Roots, as `kinds` prints them:

`person`, `place`, `bin`, `thing`, `folio`, `symbol`, `sense`, `event`, `ticket`, `realm`, `timeline`.

Older words still parse and fold:

| You type | Stored as |
|----------|-----------|
| object, material, other | thing |
| book | folio |
| concept | symbol |
| feeling, goal, desire, purpose | sense |
| archetype | person (subtype archetype) |
| container, box, crate | bin |

Subtypes are welcome on the adventure roots (person through event). Ticket is the shared prime for printed slips; you usually `print` those rather than `create` one per slip.

## Create and spawn

```text
create person Mira | Cartographer.
create thing Silver Thread of Ritual
create folio Field Notes of Ritual
create sense/feeling Patient Longing
create bin of Cabinet Drawer | Oak.
spawn Silver Thread as The Thread in Hand
spawn Field Notes
instances Silver Thread
rename here as Hearth
rename <thing> as <title>
```

`create` makes a prime. `spawn` makes an instance of an existing prime, here. `spawn <prime> as <title>` is the form to prefer when the lived name should differ from the prime. `/c` is `create`. `/s` is `spawn`.

`instances` lists every copy of a prime. `rename` retitles an instance or the current place (`rename here`). Renaming a prime's formal name is `vens rename`.

## Lineage, composition, elevate

```text
lineage <prime>
create thing Secret Document of File
elevate <instance>
compose + <prime> <part>
compose - <prime> <part>
compose <prime>
```

Lineage is the specialization tree: parent prime, then children. `of <parent>` on create sets the parent. Composition is parts of a prime (a person composed of a symbol). It is not inventory. Elevate takes one lived instance, mints a new prime under its current prime, and rebinds that instance to the new prime.

## Lost Dept

```text
despawn <thing>
lose <thing>
lost
reclaim <thing>
```

Despawn shelves an instance in Lost Dept. The row remains. Lore and books stay. `lost` lists the shelf. `reclaim` brings one back. This is not `destroy`. Destroy is for ticket slips only.

## Codes you will see

Story worlds mint `RLM-001` style prime codes and instance refs like `FIELD-NOTES-0002` or `THG-001-0001`.

Office and empty seeds mint face codes: a short slug, a hyphen, and hex (`com-7f3a2c`). The first copy is the bare code. Copy 2 and after use a dot suffix (`com-7f3a2c.2`).

Tickets use `TDF-########`, separate from the prime code. One ticket prime, many slips.
