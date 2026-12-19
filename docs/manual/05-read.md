# Read

Allowed in studio, office, and play.

## Lore

Lore is an append-only revision list on a place instance, on some other instance, or on a prime.

```text
lore
lore add <title> | <body>
lore add when <stamp> | <title> | <body>
lore add <<studio
lore on <thing> add <title> | <body>
lore on <thing>#0002 add <title> | <body>
lore ven <prime> 
lore ven <prime> add <title> | <body>
lore search <words>
```

`<<studio` opens the multiline editor. The buffer is the body. A leading `studio |` in a one-line body marks studio markup (see [Build the stage](06-build.md)).

Place lore shows on `look --deep` and `examine --deep`. A count hint shows on a plain examine when revisions exist.

## Folio

A folio is an ordered set of leaves. Legacy kind `book` is a folio.

```text
folio open <name>
folio open <name> from <box>
book open <name>
folio pages <name>
folio incomplete <name>
folio complete <name>
read <name>
```

In studio `--textual`, opening a folio uses the soft modal reader. In office, the folio opens inside the SELF rail. Play reads; it does not get the builder's page editor unless the verb is on the allowlist (`folio`, `book`, `read` are allowed; page-edit subcommands are still the folio editor and are builder-shaped).

Authoring leaves (studio and office):

```text
book page add <book> <title> | <body>
book page add <book> <<studio
book page insert <book> <position> <title> | <body>
book page edit <book> <n> | <body>
book page edit <book> <n> <<studio
book line add <book> <page> <text>
book line insert <book> <page> <line> <text>
book line remove <book> <page> <line>
book line move <book> <page> <from> <to>
```

`<<studio` on a page edit opens the writer. The office rail asks for a title in the editor chrome. Studio can show numbered lines; the SELF folio view does not.

## Wiki

```text
wiki <name>
wiki <name> deep
wiki link <from> <to>
wiki unlink <from> <to>
```

A dossier for a real prime or instance. Notes are lore. Sub-links are wiki links between VENs, not inventory. `deep` expands nested composition. In the textual studio, wiki opens the same soft reader frame as a folio. The REPL still prints the dossier.
