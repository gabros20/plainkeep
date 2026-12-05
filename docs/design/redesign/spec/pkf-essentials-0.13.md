---
doc: pkf-essentials-0.13
title: "PKF Essentials 0.13 · The Plainkeep Format on one page"
kind: spec
status: superseded
superseded_by: pkf-essentials-0.14
date: 2026-12-05
---
# PKF Essentials 0.13 · The Plainkeep Format on one page

**Status:** superseded by [PKF Essentials 0.14](pkf-essentials-0.14.md) · **Date:** 5 Dec 2026

**See also:** [PKF 0.13](pkf-0.13.md) (the full specification) · [Core r13](../engine/core-r13.md) (the engine)

PKF is a pattern for knowledge, notes, documents and work records that people read and navigate, and that agents
use as memory, a knowledge base or an LLM wiki. A PKF vault is a folder of Markdown files as Obsidian keeps
them, and it opens in any Markdown editor. These rules are what a vault follows. The full specification
defines each one exactly and adds the optional features.

## The rules

1. **A vault is a folder of Markdown notes.** Organise folders however you like. A folder never decides what a
   note is, and nothing is moved because of its type.
2. **A note's title is its file name.** Write names as you would write titles (`Kitchen renovation.md`). New notes
   start with `# Title`, so editors that show the first heading agree.
3. **Properties go in a YAML header.** Plain keys and values between `---` lines. Keep every key you do not
   know. Keys that start with `_` belong to the editor that wrote them.
4. **Links are wikilinks.** `[[Kitchen renovation]]` in the body is a mention. A link in a property is a
   **relation**: `up: "[[Kitchen renovation]]"`. Store a relation on one side only; its inverse is computed.
5. **`type` says what a note is.** Each type is a note in `plainkeep/types/<name>.type.md`. Its header lists
   the properties, statuses, folder and template. Its body says what the type means (`## Meaning`) and which
   neighbouring type to use instead (`## Not this`). Agents read these before they create anything.
6. **Templates are ordinary templates.** One per type, named `<Name> template.md`, with `{{title}}` and
   `{{date}}`. A template gives a value only to `type` and leaves every other key empty. It never has an `id`.
7. **`id` is for references that must survive renames.** `pk_` plus 20 characters, added when something needs to
   point at a note durably. It is never copied from another note. Two notes with one id are a problem to report,
   not to fix silently.
8. **`status` drives lifecycles only when it is written.** A missing status shows as the type's first one, but
   nothing that has an effect (locks, recurrence, transitions) runs on a status that isn't written.
9. **Some records are folders, some are lists.** A type may declare a **bundle** (a folder whose main file, like
   `SKILL.md`, makes it one record) or a **collection** (a hand-ordered `items:` list of links).
10. **`plainkeep/` is shared; `.plainkeep/` is this device's.** Shared settings and types sync with the vault.
    Indexes, caches and device state never do, and every one of them can be rebuilt from the files.

## What a tool or agent must never do

- Write to a vault it was only asked to open. Opening writes nothing.
- Rename, move or rewrite a note because of its type, its name or a link.
- Act on a bare `[[Name]]` that matches more than one note. Use the path (`[[/Projects/Kitchen renovation]]`) or
  the id.
- Overwrite a note it did not just read. Every edit is computed from the exact bytes on disk, and is
  refused if they changed.
- Delete a note because it is missing somewhere. Only an explicit delete deletes.

## Where to go next

| You want | Read |
|---|---|
| The exact rules, the value model, conflicts and sync | [PKF 0.13](pkf-0.13.md), Part I and Part IV |
| Types, datatypes, templates, bundles, collections | PKF 0.13 Part II (§§16–22) |
| Knowledge, tasks, evidence and media conventions | PKF 0.13 Part III (§§23–26) |
| Using it in Obsidian, Tolaria or another editor | PKF 0.13 §27 and the host profiles (§27.1–27.2) |
| An engine that does this safely, across devices, with agents | [Core r13](../engine/core-r13.md) |
