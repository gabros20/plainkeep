---
doc: pkf-essentials-0.17
title: "PKF Essentials 0.17 · The Plainkeep Format on one page"
kind: spec
status: superseded
superseded_by: pkf-essentials-0.18
supersedes: pkf-essentials-0.16
date: 2026-12-10
---
# PKF Essentials 0.17 · The Plainkeep Format on one page

**Status:** superseded by [PKF Essentials 0.18](pkf-essentials-0.18.md) · **Date:** 10 Dec 2026 · **Supersedes:** [PKF Essentials 0.16](pkf-essentials-0.16.md)

**See also:** [PKF 0.17](pkf-0.17.md) (the suite) · [Files](pkf-0.17-files.md) · [Operations](pkf-0.17-operations.md) · [Storage](pkf-0.17-storage.md) · [Hosts](pkf-0.17-hosts.md) · [Core r17](../engine/core-r17.md) (the engine)

PKF is a way to keep knowledge, notes, documents, procedures and work records as Markdown files that people read
and agents use as memory, a knowledge base or a wiki. A PKF vault is a folder of Markdown files as Obsidian keeps
them. It opens in any Markdown editor, it can be a Git repository an organisation shares on GitHub, and it can move
into plainkeep's hosted service and back out again without losing anything. These rules are what a vault follows.
Where this page and the [specification](pkf-0.17.md) differ, the specification is right.

**For a vault, everything beyond rule 1 is optional.** A folder of Markdown with no headers, no ids and no types is
a valid vault. Ids, types and the other features mean something only after the vault turns them on, and turning
them on shows a preview first. **For a tool or agent that writes, the rules at the end are not optional**, whatever
the vault has turned on.

## Ways to use it

| Level | You run | You need from plainkeep |
|---|---|---|
| A0 | A folder or a Git repository, Obsidian or any editor, agents that read `AGENTS.md` | Nothing |
| A1 | A0 plus the kit's `pkf` script in the repository and a CI check | The PKF kit |
| A2–A4 | plainkeep's CLI and MCP, its app, an always-on node with sync | plainkeep |
| A5 | plainkeep's hosted web app: notes in a database, binaries in a bucket, several people and agents editing a note at once | The hosted service |

The same vault works at every level, and moves between them in both directions. Take-out from the hosted service
gives you this folder back, with its files, ready for Obsidian or a Git repository.

## The rules

1. **A vault is a folder of Markdown notes.** Organise folders however you like. A folder never decides what a
   note is, and nothing is moved because of its type.
2. **A note's title is its file name** (`Kitchen renovation.md`). A type may name new notes by a pattern
   (`2026-12-05 Standup.md`), and a bundle's title is its folder name (rule 9). Library templates start the body
   with `# {{title}}`, so editors that show the first heading agree with the title at creation; a generated file
   name can still differ from that heading.
3. **Properties go in an optional YAML header** between two lines that are exactly `---`. Plain keys and flat
   values: text, numbers, dates, lists. Keep every key you do not know, and keep a list in the style it was written
   (`[a, b]` or one item per line). Keys that start with `_` belong to the editor that wrote them: keep them, give
   them no meaning. A header that some editor would read differently (for example one that ends with `...`) is
   reported and left alone.
4. **Links are wikilinks or Markdown links.** `[[Kitchen renovation]]` in the body is a mention. A link in a
   property that a type declares as a link is a **relation**, quoted, and a tool that writes one writes a path it
   has checked opens the note it means: `up: "[[/Projects/Kitchen renovation]]"` (the leading `/` anchors it at the vault root). Store a relation on one side
   only; its inverse is computed. A vault may say which form writers use (`links: markdown` for repositories people
   read on GitHub, which does not show wikilinks); an edited link keeps the form it had.
5. **`type` says what a note is**, once the types feature is on. Each type is a note in
   `plainkeep/types/<name>.type.md`. Its header lists the properties, statuses, folder and template. Its body says
   what the type means (`## Meaning`) and which neighbouring type to use instead (`## Not this`). Agents read
   these before they create anything.
6. **Templates are ordinary templates.** One per type, named `<Name> template.md`, with `{{title}}` and `{{date}}`.
   A template gives a value only to `type` (a journal template also to `kind`) and leaves every other key empty.
   It never has an `id`.
7. **`id` is for things that must keep pointing at a note after it is renamed:** a task a job acts on, a citation,
   an agent's saved handle. `pk_` plus 20 lowercase base32 characters (`a`–`z`, `2`–`7`), added only when such a
   reference is made. It is never copied from another note, and moving the vault (to another device, into the
   hosted service, back out to a folder) never adds one. Two notes with one id are a problem to report, not to fix
   silently.
8. **`status` drives lifecycles only when it is written.** An absent or null status shows as the type's first
   applicable one; a type with no statuses has none, and nothing shows. Notes plainkeep creates get a written
   status: the type's default, otherwise that first one. Nothing that has an effect (locks, recurrence, jobs) runs
   on a status that is only shown.
9. **Some records are folders, some are lists.** A type may declare a **bundle**: a folder whose main file, like
   `SKILL.md`, makes it one record, moved as one. A type may be a **collection**: a hand-ordered `items:` list of
   links.
10. **`plainkeep/` is shared; `.plainkeep/` is this device's.** Shared settings, types and proposals travel with
    the vault. `.plainkeep/` never travels: when iCloud carries the vault, put it outside the vault folder; in a Git
    repository, keep it outside the working tree (a `.gitignore` entry alone does not stop other tools copying it).
    Indexes and caches can be rebuilt from the files. Some device state cannot (unfinished plans, receipts), so back
    it up and never delete it to "clean up".
11. **Files can live beside the vault.** Large originals (PDFs, recordings) may sit in a folder the vault's manifest
    declares as a root (`root:files/…`). Moving the vault carries them; a link to an undeclared path or a URL is not
    part of the vault.
12. **Several people and agents can edit one note at once.** In plainkeep's app, on a node, or in the hosted
    service, a note can be **live**: everyone editing it sees the others' changes as they type, and nothing is
    locked. The live copy is saved back to the note as ordinary Markdown every few seconds. A change made to the file
    from outside (Obsidian without the plugin, a Git pull, a script) is merged in, not overwritten. Nothing about
    live editing is stored in the note, so every tool that reads files keeps working.

## What a tool or agent must never do

- Write to a vault it was only asked to open. Opening writes nothing.
- Rename, move or rewrite a note because of its type, its name or a link. Rewrite a list's style, reorder keys or
  touch bytes it was not asked to change.
- Act on a bare `[[Name]]` that matches more than one note, or on any bare link to a bundle's main file. Use the
  checked path or the id.
- Write without three checks: the **target** is the note it means, the **bytes** it computed the edit from are
  still what is on disk (for a single property change, that property still has the value it read), and it is the
  **owner** allowed to write now (while Obsidian has the vault open, that is Obsidian's plugin). If the bytes or the
  target changed, the write comes back **contested**: read again and start over. If the owner is not there to write,
  the edit becomes a **proposal** in `plainkeep/proposals/` (or a pull request in a Git repository) for a person to
  accept.
- Replace a whole note when a narrow edit would do. On a live note, a narrow edit (one property, one item, one
  section) merges cleanly with what people are typing; a whole-body replacement merges coarsely. For a larger
  rewrite, work on a **branch** that a person reviews and merges in whole or in part.
- Edit a note whose header is disputed, or mint ids when importing, exporting or moving a vault.
- Delete a note because it is missing somewhere. Only an explicit delete deletes.

## A worked example for agents

The person asks: "Mark the kitchen task done." The agent:

1. **Finds** candidates (`plainkeep search "kitchen"`, or a text search at A0–A1). Two notes are called
   `Kitchen` in different folders: a bare `[[Kitchen]]` is ambiguous, so the agent uses the path
   `Tasks/Kitchen.md`, which it has opened and read.
2. **Reads the type** `plainkeep/types/task.type.md`: `done` is a valid status.
3. **Previews** the edit: `status: active` → `status: done`, nothing else in the file changes.
4. **Submits** it with the value it read as the precondition. Obsidian autosaved the body meanwhile; the status
   was still `active`, so the edit is re-applied to the fresh bytes and goes through. Had someone already set the
   status to `waiting`, the edit would come back **contested**, and the agent would tell the person instead of
   overwriting. Had Obsidian been open without its plugin, the edit would become a **proposal** for the person.
   Had a colleague had the note open in the web app, the edit would go into the live note, appear in their editor
   at once, and be saved with the next flush.
5. **Checks the receipt**: outcome `applied`, the new hash, and the one line that changed. For a live note the
   receipt says the flush is pending, and `status` later gives the saved hash.

## Where to go next

| You want | Read |
|---|---|
| The exact file rules: header, values, hashes, names, links, ids | [Files](pkf-0.17-files.md) |
| Types, datatypes, templates, bundles, collections, the library | [Types](pkf-0.16-types.md) |
| How to write safely: the checks, proposals, receipts, the `pkf` script, live editing and branches | [Operations](pkf-0.17-operations.md) |
| Filtering and sorting notes the same way everywhere | [Query](pkf-0.17-query.md) |
| Moving a vault: folder, Git, the database form (notes in a database, binaries in a bucket), take-out, backups | [Storage](pkf-0.17-storage.md) |
| Knowledge, tasks, media conventions | [Conventions](pkf-0.17-conventions.md) |
| Obsidian, Git and GitHub, other editors, mdbase tools | [Hosts](pkf-0.17-hosts.md) |
| Sync across devices | [Capabilities](pkf-0.17-capabilities.md) |
| An engine that does all this, with agents, a node and a hosted service | [Core r17](../engine/core-r17.md) |
