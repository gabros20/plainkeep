---
doc: pkf-essentials-0.15
title: "PKF Essentials 0.15 · The Plainkeep Format on one page"
kind: spec
status: superseded
superseded_by: pkf-essentials-0.16
supersedes: pkf-essentials-0.14
date: 2026-12-05
---
# PKF Essentials 0.15 · The Plainkeep Format on one page

**Status:** superseded by [PKF Essentials 0.16](pkf-essentials-0.16.md) · **Date:** 5 Dec 2026 · **Supersedes:** [PKF Essentials 0.14](pkf-essentials-0.14.md)

**See also:** [PKF 0.15](pkf-0.15.md) (the full specification) · [Core r15](../engine/core-r15.md) (the engine)

PKF is a pattern for knowledge, notes, documents and work records that people read and navigate, and that agents
use as memory, a knowledge base or an LLM wiki. A PKF vault is a folder of Markdown files as Obsidian keeps
them, and it opens in any Markdown editor. These rules are what a vault follows. Where this page and the full
specification differ, the specification is right.

**For a vault, everything beyond rule 1 is optional.** A folder of Markdown with no headers, no ids and no types is
a valid vault. Ids, types and the other features mean something only after the vault turns them on (activation, PKF
§4), and turning them on shows a preview first. **For a tool or agent that writes, the rules at the end are not
optional**, whatever the vault has turned on.

## The rules

1. **A vault is a folder of Markdown notes.** Organise folders however you like. A folder never decides what a
   note is, and nothing is moved because of its type.
2. **A note's title is its file name** (`Kitchen renovation.md`). A type may name new notes by a pattern
   (`2026-12-05 Standup.md`), and a bundle's title is its folder name (rule 9). Library templates start the body
   with `# {{title}}`, so editors that show the first heading agree with the title at creation; a generated file
   name can still differ from that heading.
3. **Properties go in an optional YAML header.** Plain keys and values between `---` lines. Keep every key you do
   not know. Keys that start with `_` belong to the editor that wrote them: keep them, give them no meaning.
4. **Links are wikilinks or Markdown links.** `[[Kitchen renovation]]` in the body is a mention. A link in a
   property that a type declares as a link is a **relation**, quoted: `up: "[[Kitchen renovation]]"`. Store a
   relation on one side only; its inverse is computed. A link in a `_` key is only something to click. A tool that
   writes a relation uses an explicit form it has checked points at the note it means: the path
   (`"[[/Projects/Kitchen renovation]]"`) or the note's id.
5. **`type` says what a note is**, once the types feature is on. Each type is a note in
   `plainkeep/types/<name>.type.md`. Its header lists the properties, statuses, folder and template. Its body says
   what the type means (`## Meaning`) and which neighbouring type to use instead (`## Not this`). Agents read
   these before they create anything.
6. **Templates are ordinary templates.** One per type, named `<Name> template.md`, with `{{title}}` and `{{date}}`.
   A template gives a value only to `type` (a journal template also to `kind`) and leaves every other key empty.
   It never has an `id`.
7. **`id` is for references that must survive renames.** `pk_` plus 20 lowercase base32 characters (`a`–`z`,
   `2`–`7`), added when something needs to point at a note durably. It is never copied from another note. Two
   notes with one id are a problem to report, not to fix silently.
8. **`status` drives lifecycles only when it is written.** An absent or null status shows as the type's first
   applicable one. Notes plainkeep creates get a written status: the type's default, otherwise that first one
   (PKF §16). Nothing that has an effect (locks,
   recurrence, transitions) runs on a status that is only shown.
9. **Some records are folders, some are lists.** A type may declare a **bundle**: a folder whose main file, like
   `SKILL.md`, makes it one record, moved as one. A type may be a **collection**: a hand-ordered
   `items:` list of links.
10. **`plainkeep/` is shared; `.plainkeep/` is this device's.** Shared settings, types and logs sync with the
    vault. `.plainkeep/` must never sync: when a sync service carries the vault folder (iCloud, Syncthing) or Git
    tracks it, keep `.plainkeep/` outside the folder or excluded from it. Indexes and caches in it can be rebuilt
    from the files. Some device state cannot be rebuilt
    (unfinished plans, run receipts, rows not yet synced), so back it up and never delete it to "clean up".

## What a tool or agent must never do

- Write to a vault it was only asked to open. Opening writes nothing.
- Rename, move or rewrite a note because of its type, its name or a link.
- Act on a bare `[[Name]]` that matches more than one note, or on any bare link to a bundle's main file. Use the
  path or the id.
- Write without three checks: the **target** is the note it means, the **bytes** on disk are exactly the ones the
  edit was computed from, and it is the **owner** allowed to write now (while Obsidian has the vault open, that
  is Obsidian's plugin). If any check fails, the edit becomes a proposal.
- Delete a note because it is missing somewhere. Only an explicit delete deletes.

## Where to go next

| You want | Read |
|---|---|
| The exact rules, the value model, conflicts and sync | [PKF 0.15](pkf-0.15.md), Part I and Part IV |
| Types, datatypes, templates, bundles, collections | PKF 0.15 Part II (§§16–22) |
| Knowledge, tasks, evidence and media conventions | PKF 0.15 Part III (§§23–26) |
| Using it in Obsidian, Tolaria or another editor | PKF 0.15 §27 and the host profiles (§§27.1–27.2) |
| An engine that does this safely, across devices, with agents and an always-on node | [Core r15](../engine/core-r15.md) |
