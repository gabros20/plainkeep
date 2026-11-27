---
doc: page-09
title: "Page 09 · Storage encodings"
kind: test
status: record
folded_into: [pkf-0.3, core-r3]
date: 2026-11-26
page: https://claude.ai/artifact/UkMqE3eQB35EmQmQGSVacD
---
# Page 09 · Storage encodings

**Status:** record, folded into [PKF 0.3](../spec/pkf-0.3.md) and [Core r3](../engine/core-r3.md) · **Date:** 26 Nov 2026

**See also:** [this page as a page](https://claude.ai/artifact/UkMqE3eQB35EmQmQGSVacD) · [PKF 0.2](../spec/pkf-0.2.md) · [Page 08 · Media fit test](https://claude.ai/artifact/WQEtTTuzh53CMrhWsskQR6) · [Core r2](../engine/core-r2.md)

Status: tested proposal, 2026-11-26. **Rules 11-17 are folded into [PKF 0.3](../spec/pkf-0.3.md) §8**; the safe commit protocol, recovery and relocation-as-one-changeset are in [plainkeep-core r3](../engine/core-r3.md) §4.4 and §8, after the [review](10-review-response.md). Prototype: `proto/storage/` (9 tests, all pass; `bench.py`
for the measurements). Builds on [Format 0.2](../spec/pkf-0.2.md), the
[media fit test](08-media-fit-test.md) and the [plainkeep-core design](../engine/core-r4.md).

## 1. Question

Craft stores documents and collections in a database and exports Markdown. Obsidian stores
Markdown files. Can one format and one engine do both: some collections as Markdown files, others
as database rows, mixed in one vault, moved either way without loss, with links, tags, search and
files intact, and with the same editing experience?

## 2. Answer

Yes, and the design is closer to it than it looks. The record model and its content hash are
already independent of storage: 0.2 defines the hash over a canonical Markdown form, and the
canonical row form (§17.1) already claims a lossless mapping. That claim had never been tested;
now it has.

- A whole collection moves from Markdown files to rows in `vault.sqlite` and back with every
  record's hash unchanged. A second round trip is byte-identical. This holds for the media vault
  and for 20,000 generated posts.
- In a mixed vault (sources, captures and meetings as rows; notes, maps and drawings as files),
  every check from the media test gives the same result: links, backlinks, search, saved views,
  file hashes and sealed sections.
- One changeset can change a Markdown note and a database row together; if either changed since
  it was read, nothing is written.
- Any SQL tool sees ordinary columns through generated views. An edit made outside the engine is
  checked exactly like a hand-edited Markdown file.

It needs reshaping, not a redesign: seven format rules (§6), a record-store layer in the kernel
(§7), and an Obsidian plugin that does real work, because Obsidian itself only knows files (§8).

## 3. Why you would want a database, and where each reason is served

These are four different reasons, and only one of them needs the records themselves in a database.

| Reason | Served by | Records move? |
|---|---|---|
| Fast queries, filters, tag search | The engine's index in `.pk/`, which is a database already and covers both encodings | no |
| Semantic search over posts and images | Embeddings in the index: tied to one model, rebuildable, machine-local | no |
| Another app or a server owns the data (Craft-like app, team server) | A database **remote** through the sync or bridge module (Postgres, libSQL) | no, it is a copy |
| Many small records: file count, disk use, load time, a cluttered file tree | **The table encoding**: rows in `vault.sqlite` | yes |

So the table encoding is for high-volume, machine-captured collections such as bookmarks, saved
posts, reading logs, transactions and measurements. Notes, maps and anything you write by hand stay
Markdown.

## 4. Measurements

20,000 saved posts (about a dozen header keys, 40 to 120 words each), Python prototype on this Mac.

| | Size | Read every record |
|---|---|---|
| Markdown files | 18.3 MB of text, **80 MB on disk** (one 4 KB block per file at least) | 1.20 s |
| SQLite rows (`vault.sqlite`) | **28 MB** | 0.10 s |
| JSONL | 20.8 MB | |
| JSONL, gzip -9 | 4.2 MB | |
| JSONL, zstd -19 | **2.9 MB** | |

- Moving to rows took 4.0 s and back 4.6 s, each fully verified. Tag search with SQL over 20,000
  rows took 20 ms with no index.
- The database saves disk by removing per-file overhead, not by compressing. SQLite stores text
  uncompressed. Compression is for backups and exports, where zstd gets about 27× smaller than the
  files on disk.
- Images dominate. One 150 KB image per post is about 3 GB. Next to that the text is 1 %, so
  storage efficiency is a question about files, not about the encoding.

## 5. Which database, and where the files go

**The store in the vault: SQLite.** One file, `vault.sqlite`, next to `vault.md`. It is a single
portable file that the US Library of Congress recommends for archiving. It is readable from every
language and every database tool, and it has JSON functions for headers, transactions, full-text
search, and an official WebAssembly build for the Obsidian plugin. It updates one row without
rewriting the file. It is open-ended: libSQL (Turso) reads the same file and adds replication and
vectors.

| Database | Role |
|---|---|
| SQLite | The table encoding in the vault, and the engine's index in `.pk/` |
| sqlite-vec, or LanceDB at very large scale | Vectors and image embeddings in the index (rebuildable) |
| Postgres, libSQL | Remotes: a server copy, other apps, more than one user |
| DuckDB | Analysis over the SQLite file or Parquet exports; not a store, since it is built for columns, not row edits |
| SQLite with a compression extension | Not recommended: a reader without the extension cannot open the vault |

**Files stay files, outside the database.** An owned file sits at the record's computed path
with its own extension, in both encodings. Moving a collection between encodings never touches a
file, so a record and its file cannot drift apart through a move. Other reasons:

- SQLite's own measurements favour separate files above roughly 100 KB.
- A video is gigabytes.
- The operating system, Obsidian and other apps open files directly.
- Sync moves files by hash and in chunks.
- A damaged database does not take your media with it.

The link between record and file is held three ways: the `file` property, `file_sha256`, and the
path rule. The engine reports a missing file, an orphan, or a changed one. Rename moves both (tested
in the media fit test).

For one portable file holding everything, export a bundle (zip, or a SQLite Archive): a transport
format, not storage.

## 6. Format changes (proposed for 0.3, after the media rules)

| # | Rule | Found by |
|---|---|---|
| 11 | **Record model separate from encoding.** §5 defines the record (id, type, header, body); the Markdown file and the table row are two encodings of it. | design |
| 12 | **`storage: files \| table`** in the type contract; default `files`. A collection has one encoding. `types/`, `vault.md` and maps are always files, so a reader can find everything before opening any database. | relocation refusals |
| 13 | **The table encoding.** SQLite 3 file `vault.sqlite` at the vault root. Table `records(id, type, slug, path, title, kind, status, created, updated, hash, header, body)`; `header` is JSON in canonical key order with declared types (numbers as numbers); `body` is the Markdown text; `hash` is the hash of the canonical Markdown form. Table `pkf_meta` holds the format version. | round-trip test |
| 14 | **Links are derived.** The links table leaves the stored form (it was in 0.2 §17.1) and lives in the index, so a database never holds two truths. Typed per-type views are allowed and are derived. | design |
| 15 | **File paths do not depend on the encoding.** An owned file sits at the record's computed path in both. | relocation keeps every asset hash |
| 16 | **Reserved names:** `vault.sqlite` and its `-wal` and `-shm` companions are not assets. | the database showed up as an orphan file |
| 17 | **Canonical numbers:** a number-typed property is written in its shortest JSON form. | hashes must agree across encodings |

Conformance levels stay as they are. A reader without SQLite reads the file collections and
reports table collections as unavailable, not invalid.

## 7. Engine changes

| Where | Change |
|---|---|
| Kernel: record stores | New layer between the host and the index: `RecordStore` with `list(versions)`, `get(ids)`, `apply(changes)` in one transaction, and `changes_since`. Two built in: Markdown files on the host's `Store`, and SQLite. Everything above it (index, graph, validation, operations, modules) already works on records; the prototype ran the unchanged media checks over a mixed vault. |
| Kernel: host interface | `open_database(path)`. Native: the file. Obsidian desktop: SQLite WebAssembly on the file system. Obsidian mobile: whole-file load and write-back, which is fine to tens of megabytes. |
| Kernel: operations | Changesets carry per-record base hashes in any store. Write order: database transaction, then files, with an intent record in `.pk/` so a crash between the two is finished or undone on the next start. |
| Kernel: `relocate` | Read, check (type, id, slug unique across both encodings), write the target, read it back and compare every hash, switch the declaration, then remove the source. Refuses for types and maps. Tested both ways, including a refusal that leaves the vault untouched. |
| Kernel: events | Changes made to `vault.sqlite` by other programs are noticed through SQLite's data version or the file time, then reconciled like an external file edit. |
| Sync module | Merges records by id, as designed, through record stores. It never copies `vault.sqlite` as a file. A relocation is a change to a type contract, and each copy relocates locally. |
| Interop module | Bundles (zip or SQLite Archive), JSONL, and imports from Craft or Notion exports into either encoding. |
| Index | Full-text and vectors for both encodings; part readers for new file kinds (EPUB metadata and contents, STL size and triangle count, with previews in `.pk/`). |

## 8. Obsidian, honestly

Obsidian's core knows files only. A table collection is invisible to its search, graph, Bases,
quick switcher and backlinks pane, and links to its records show as unresolved. The plainkeep
plugin has to supply all of that from the engine:

- a record view and collection views (grid, table, board) for table collections;
- link handling: clicking or hovering `[[a-post]]` opens it from the engine;
- its own search and switcher, which cover both encodings;
- a backlinks panel from the engine's graph, which sees links in both directions;
- editing with Obsidian's own editor by **checking out** a record: the plugin writes it as a
  temporary Markdown file while it is open, sends each change through the engine, and removes it on
  close.

Rule of thumb: put a collection in the table encoding only if you rarely need Obsidian's core
features on it. Moving it back to files restores them in seconds.

**The editor experience does not depend on the encoding.** The engine hands an editor a record
(header and Markdown body), never a file. A block editor like Craft's works over the Markdown's
blocks, and block identity is the `^id` anchor from the media rules. Craft's collections are PKF
types with typed properties.

## 9. Git and file-sync services

- `vault.sqlite` in git is one opaque file; each commit stores a new copy. Recommended: keep it out
  of git, let the sync module carry it, and commit a JSONL snapshot if you want line-level history.
- iCloud, Dropbox and similar services must not sync a live SQLite file: copying it mid-write
  corrupts it. Table collections are synced by the sync module only.

## 10. Not tested

- A crash in the middle of a relocation or a mixed changeset (the intent record is designed, not
  built).
- The Obsidian plugin's views, checkout editing, and SQLite in WebAssembly on mobile.
- Two machines syncing a table collection.
- Another program writing `vault.sqlite` while the engine runs.
- Speed in Rust: the Python numbers show the ratios, not the targets.
- EPUB and STL readers.

## 11. Decisions

1. One `vault.sqlite` for all table collections (recommended: changes across collections in one
   transaction, one file to back up) or one database per collection.
2. `vault.sqlite` outside git with JSONL snapshots (recommended), or committed as is.
3. Whether notes may use the table encoding at all (recommended: allowed, with a warning).
4. No compression inside the store (recommended, for portability); compress backups and exports.
