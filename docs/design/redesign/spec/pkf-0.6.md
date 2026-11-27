---
doc: pkf-0.6
title: "PKF 0.6 · Plainkeep Format specification"
kind: spec
status: superseded
superseded_by: pkf-0.7
supersedes: pkf-0.5
date: 2026-11-27
---
# PKF 0.6 · Plainkeep Format specification

**Status:** superseded by [PKF 0.7](pkf-0.7.md) · **Date:** 27 Nov 2026 · **Supersedes:** [PKF 0.5](pkf-0.5.md)

**See also:** [Core r6](../engine/core-r6.md) · [Page 15 · Response to the second review](../pages/15-review-response.md) · [Page 16 · Format 0.6](https://claude.ai/artifact/TuLTHonQGEGttdrZmke68i)

0.6 answers the [second independent review](../pages/15-codex-review.md). Every change was tested
in `proto/review2/` before it was written here; the decisions and test results are in the
[response](../pages/15-review-response.md). In short:
- **one sync owner per encoding**: a file-sync service owns Markdown, plainkeep owns rows (§18);
- **a shared deletion ledger** and a known-revision rule, so restores never resurrect deleted
  records (§18);
- **conflicts resolved on purpose**, with linked fields merged as units (§18);
- **Unicode names** that are safe on every file system, and **qualified names** where a type opts
  in (§10);
- **pinned citations** and revision-bound verification (§12, §15);
- **a write fence** for format versions, **migration plans**, an **unmanaged scope** and three
  defined **exports** (§3, §19, §21).

The layout of 0.5 stands: `Home.md`, `types/`, the collections and `attachments/` at the root, and
the format's own files in `plainkeep/` (shared) and `.plainkeep/` (this device). §22 lists every
change. MUST, SHOULD and MAY follow RFC 2119.

Reference implementation and tests:
- `proto/kernel/`: codec, both encodings, commit protocol, replication;
- `proto/rust/`: the Rust codec and kernel;
- `proto/obsidian/`: the Obsidian oracle;
- `proto/sync2/`: two-machine replication;
- `proto/extract/`;
- `proto/media/`, `proto/storage/`, `proto/pk2/`.

## How this document is built

PKF has one required part and optional profiles.

- **Core (Part I)**, required of every implementation: the record model, its two encodings
  (Markdown files and database rows), the canonical form and hashes, types, identity, links and
  files. A vault that only uses Core is a typed, linked, Obsidian-readable collection of records.
- **Profiles (Part II)** add meaning for one kind of use, and a vault lists the ones it uses:
  `knowledge` (notes, evidence, reports, freshness, hubs), `media` (seals, derived data, captured
  files), `work` (tasks, projects, workflows, journal), `replication` (copies of a vault and how
  they converge). Profiles version separately from Core.

**What belongs in the format.** The format defines data, its meaning, and the **deterministic
functions** every implementation must compute identically: parsing, the canonical form, hashes,
link resolution, validation, seals, and how replicas' values combine. Each of these is specified
by rules **and** by the shared test vectors (§20), and the vectors are normative. A person can follow
every rule with a text editor; the vectors make "follow" checkable. Anything that depends on time,
state or policy (scheduling, indexing, ranking, gates, the sync protocol on the wire, retries) is
the engine's ([Core r6](../engine/core-r6.md)).

---

# Part I — Core

## 1. Scope

PKF is an open format for personal and agent-maintained knowledge, work and records: notes,
research, tasks, people, sources, media, drawings, prompts, skills, workflows and data. Records
are kept as Markdown files with a flat header, or as rows in one SQLite file, collection by
collection, organised by type and connected by links.

Goals: readable without tools; parseable without a bespoke SDK; diffable; navigable in Obsidian and
any Markdown editor; operable by an agent with shell tools alone; stored as files or rows without
loss; copies that converge.

Non-goals: a fixed taxonomy; a query language of its own; an execution runtime.

## 2. Terms

| Term | Meaning |
|---|---|
| Vault | A directory tree that conforms to this format |
| Record | One thing: id, type, header and body (§5), stored in one encoding (§6, §8) |
| Encoding | How records of a type are stored: `files` (one Markdown file each) or `table` (one row each) |
| Type | The contract that records of one kind follow; itself a record in `types/` |
| Collection | All records of one type |
| Asset | A non-Markdown file in the vault (§11) |
| Twin | An asset a record owns, stored beside it under the record's name |
| Slug | A record's name: its file name without `.md`, or its row's `slug` |
| Profile | An optional part of the format (Part II) |

## 3. Vault layout

```
Home.md           the top hub; the only file at the root                always a file
types/            one contract per type (§9)                           always files
<collection>/     records of a type stored as files, and every type's twins
attachments/      assets no record owns (§11)
plainkeep/        the format's shared files: every copy has the same ones (§3.1)
.plainkeep/       this device's files: never synced as files (§3.2)
```

### 3.1 `plainkeep/`: shared by every copy

```
plainkeep/
  vault.md        the manifest (§4)                                    always a file
  modules/        one record per module the vault requests (§12)
  ledger/         the deletion ledger: one append-only file per replica (§18)
  sync/           the exchange folder of the replication profile (§18), if used
  open/           per-device editing copies of table records (§8); not records
```

- **Rule: every file that the format or an engine produces or uses for the vault, and that every
  copy of the vault must have, lives under `plainkeep/`.** Later versions and engines add
  subfolders here; nothing of theirs is placed at the root.
- `plainkeep/` is an ordinary, visible folder, so every file-sync service carries it, Obsidian Sync
  included. Obsidian Sync never syncs a folder whose name starts with a dot (except Obsidian's own
  configuration folder), which is why shared files cannot be hidden.
- **Under `plainkeep/`, exactly these are records:** `vault.md` and `modules/*.md`. Nothing else
  there is a record or an asset. `ledger/` and `sync/` hold JSON lines. `open/<device-id>/` holds
  editing copies of table records: each device writes only its own folder and ignores the
  others, so a file-sync service that copies them shares nothing that matters.
- An Obsidian plugin MAY hide `plainkeep/` from the file explorer. Without one, Obsidian lists it
  among the other folders by name.

### 3.2 `.plainkeep/`: this device only

```
.plainkeep/
  vault.sqlite    records of every type stored as table (§8), if any, with its -wal, -shm,
                  -journal and .next companions
  engine/         engine state: index, change log, locks, caches
```

- **Rule: every file that the format or an engine produces or uses only on this device lives under
  `.plainkeep/`.** It is never synced as files.
- **It is not a cache.** On a device with table collections, `.plainkeep/vault.sqlite` holds those
  records. A copy builds it from the other copies' changes (§18), never by copying the file. A
  backup of the vault folder includes it; git and file-sync services exclude it.
- Obsidian neither shows nor indexes dot-folders, and Obsidian Sync never syncs them. iCloud,
  Dropbox and Syncthing do sync dot-folders, so an engine MUST exclude `.plainkeep/` there where
  the service allows it (Syncthing's `.stignore`, a `.gitignore` entry) and MUST tolerate a copy
  arriving where it cannot. An engine records its device id inside `.plainkeep/engine/`; when it
  finds a `.plainkeep/` made by another device, it does not open it: it rebuilds from the other
  copies through replication (§18), because reusing another device's change counters loses data
  silently.

### 3.3 Names

- **Reserved at the root:** the file `Home.md` and the folders `types/`, `attachments/`,
  `plainkeep/` and `.plainkeep/`. None of these folders is ever a collection. The name `plainkeep`
  is reserved only as a root folder: a record MAY have the slug `plainkeep`, because no link
  targets a folder.
- Every name starting with a dot is reserved. Such files and folders are never records, assets
  or slugs.
- File and folder names are compared after Unicode NFC normalisation, and writers MUST write NFC
  names. macOS file systems treat an NFD name and its NFC form as one file. Treating them as two
  deleted a record's own file in the two-machine test.
- Every `.md` file outside dot-folders, outside `plainkeep/` and outside the manifest's
  `unmanaged` globs (§4) is a record or an error. Under `plainkeep/`, only `vault.md` and
  `modules/*.md` are records. Markdown in an unmanaged scope (a repository's `README.md`, an
  existing `docs/` tree) is left alone: it is not validated, indexed as records or rewritten, and
  links from it into the vault are reported, not rewritten, unless the user opts in. A collection folder MAY be divided into subfolders only as its type's `path`
  template says (§9.3).
- A reader MUST be able to find every type and every hub before opening `.plainkeep/vault.sqlite`.
  That is why the manifest, Home, types and hubs are always files.
- **Finding a vault:** a folder is a PKF vault when `plainkeep/vault.md` exists and its header has
  `type: vault`.

## 4. The manifest: `plainkeep/vault.md`

```yaml
---
type: vault
id: pk_9f2c41aa07d3e5b1c2d4
title: Tamas's vault
format: "0.6"
profiles: [knowledge@0.6, media@0.6, work@0.6, replication@0.6]
files_sync: carrier
unmanaged: [README.md]
owner: human:tamas
timezone: Europe/Budapest
language: en
---
What this vault is for, in a few sentences, for any reader or agent.
```

It is a record, so it is parsed, hashed, synced and merged like any other: two copies that change
different keys both keep their change (§18). It is Markdown rather than JSON or YAML for that
reason, and because Obsidian Sync carries Markdown by default while other file types need its
"Sync all other types" option.

What every copy needs from it: `format` (which rules apply), `id` (copies confirm they belong to
the same vault before they exchange changes), `profiles`, and `timezone` (what "today" means for
journal entries, due dates, freshness and schedules).

`format` and `id` are REQUIRED. The other keys:
- `profiles`: each profile the vault uses, with its version (`knowledge@0.6`). A bare name means the
  version of `format`.
- `files_sync`: who carries file records between copies (§18). `carrier` when a file-sync service
  (Obsidian Sync, iCloud, Syncthing, Dropbox, git) carries the vault; `plainkeep` when only the
  engine does. Default `carrier`.
- `unmanaged`: globs of Markdown that is not part of the vault's records (§3.3).
- `retire_after`: days after which a replica that has not been heard from may be retired (§18).
  Default 90.

**Write fence.** An implementation MUST NOT write to a vault whose `format` or profile versions it
does not support; it opens such a vault read-only and says why. During a migration `format` is
`migrating`, which every implementation treats as unsupported for writing (§21). `profiles` lists the profiles the vault uses; a reader that does not
implement a listed profile MUST still read the vault as Core and SHOULD say which profiles it ignores.

## 5. The record model

A record is an **id**, a **type**, a **header** and a **body**.

- **Header**: an ordered map from keys to values. Keys match `[A-Za-z_][A-Za-z0-9_-]*`, are
  case-sensitive, and appear once.
- **Values**: string, number, boolean, null, or a list of strings, numbers and booleans (no
  nulls, no nested lists, no maps).
- **Numbers** are exact decimals: `-?(0|[1-9][0-9]*)(\.[0-9]+)?`, any number of digits. An
  implementation MUST NOT pass a number through binary floating point. `1290.50` and `1290.5` are
  the same number; `9007199254740992` and `9007199254740993` are different numbers.
- **Portable numbers.** A number is *portable* when its integer part is at most 2^53 − 1 in absolute
  value and it has at most 15 significant digits. Writers MUST write a non-portable numeric value as
  a quoted string (`n: "12345678901234567890"`); a `number` property accepts such a string (§9.2).
  The reason was observed in Obsidian 1.14:
  - every Obsidian write passes the whole header through JavaScript numbers, including a Properties
    edit, a Bases edit, and renaming a file that the record links to;
  - `12345678901234567890` became `12345678901234567000` in records the user never opened;
  - Bases also sorts such numbers wrongly.
- **Dates and datetimes are strings** whose text has the form `YYYY-MM-DD` or RFC 3339
  `YYYY-MM-DDTHH:MM[:SS[.fff]][Z|±HH:MM]`. A contract's `date` and `datetime` datatypes validate
  the form; the value stays a string.
- **Body**: Markdown text (CommonMark plus wikilinks, embeds and block anchors, §10).

Core properties, valid on every record:

| Key | Required | Meaning |
|---|---|---|
| `type` | yes | Names a contract in `types/` |
| `id` | yes | Stable identifier, unique across every copy, never reused, never changed. Recommended form `pk_` + 20 lowercase hex or base32 characters |
| `title` | no | Display name; defaults to the first `# ` heading, then the slug |
| `kind` | no | A subtype the contract allows |
| `status` | no | A lifecycle state the contract allows |
| `created`, `updated` | recommended / no | Dates |
| `aliases` | no | Former slugs and other names (§10.3) |
| `tags` | no | Free facets |
| `description` | no | One sentence |
| `author` | no | An actor (§12) |
| `sensitivity` | no | `private`: no module may send this record to a provider outside the machine (§12) |
| `external_ids` | no | `system:id` strings identifying this record in other systems (§13) |

Unknown keys MUST be preserved by every writer and MUST NOT make a record invalid.

## 6. The Markdown encoding

A record stored as a file is UTF-8 text: a header between two lines that are exactly `---`, then
the body.

### 6.1 Header grammar

The header is a strict subset of YAML. A reader reads it as the YAML 1.2 core schema does, with
the restrictions below. Other writers may legally write strings bare that a YAML 1.1 reader would
type differently. Obsidian, for example, writes the string "yes" as `yes: yes`. So `yes`, `no`,
`on`, `off`, `y` and `n` written bare are **strings**:

| Line | Meaning |
|---|---|
| `key: value` | A scalar |
| `key: [a, b, c]` | A flow list of scalars |
| `key:` followed by lines `  - item` | A block list of scalars |
| `key:` with no items | null |
| a blank line, or a line starting with `#` | Ignored; header comments are not part of the record |

A scalar is one of:

| Written as | Value |
|---|---|
| `"..."` | A string, with JSON escapes only (RFC 8259) |
| `'...'` | A string; `''` is a quote |
| empty, `~`, `null`, `Null`, `NULL` | null |
| `true`, `True`, `TRUE`, `false`, `False`, `FALSE` | boolean |
| text matching the number grammar (§5) | number |
| `[[...]]` with no comma | the string `[[...]]` (a bare wikilink; YAML would misread it) |
| anything else, with a trailing ` #comment` removed | a string |

Bare text that YAML reads as a number but PKF's grammar does not (`1e3`, `0x1F`, `+5`, `.5`,
`01234`) is a **string** in PKF. The canonical form quotes it, so YAML readers agree with PKF on
canonical files.

**Headers written by Obsidian.** On every write, Obsidian rewrites the whole header:
- flow lists become block lists;
- quotes are dropped or changed;
- `12.50` becomes `12.5`;
- comments are dropped.

Every header Obsidian 1.14 wrote in the test parsed under this grammar. Formatting-only rewrites
leave the content hash unchanged (§7).

**Characters.** No result may depend on a Unicode version or on a programming language's regex
flavour:
- whitespace is space and tab only, and trimming removes only these;
- digits are `0`–`9`;
- case-insensitive comparisons are ASCII-only;
- one byte-order mark at the start of the file is removed; anywhere else it is an ordinary
  character.

The Python and JavaScript codecs disagreed on 9,137 of 146,885 random documents until these rules
were fixed. The causes were Unicode whitespace, `\d` matching Arabic-Indic digits, `re.I` folding
`ſ` to `s`, and lone carriage returns. With the rules applied they disagree on none.

These are **errors**:
- no header, or an unclosed header;
- a duplicate key, or a key outside the key grammar;
- an indented line that is not a list item (a nested map);
- a nested list, or a null list item;
- a double-quoted string with non-JSON escapes, or one whose escapes produce a lone surrogate;
- a value starting with `{ & * ! | > % @` or a backtick;
- **a raw control character** (U+0000–U+0008, U+000A–U+001F, U+007F) in a header line, which
  includes a lone carriage return.

A reader MUST NOT guess at an erroneous record. It reports it and leaves it untouched.

### 6.2 Body

Everything after the closing `---` line. A byte-order mark and CRLF line endings are accepted.

**Fenced code blocks are opaque.** A fence opens with three or more backticks or tildes, indented by
at most three spaces, and closes with at least as many of the same character. Inside it, nothing
counts:
- headings do not start sections;
- ` ^id` endings are not anchors;
- `[[...]]` is not a link;
- `## Name` does not end a sealed section.

Extracted text goes inside a fence (§16), so OCR text that contains `# ` or `^t0001` cannot create
phantom headings or anchors. Three readers in the prototype had this bug; it was found by the
extraction test.

## 7. Canonical form, content hash, revision

Every implementation produces the same bytes for the same record. The canonical form depends only
on the record, **never on its type contract**, so editing a contract never changes a hash.

1. UTF-8, no byte-order mark, LF line endings.
2. `---`, then one line per key, then `---`.
3. **Key order**: `type`, `id`, `title`, `kind`, `status` (those present), then every other key in
   ascending code-point order.
4. **Values**:
   - null is written as `key:` with nothing after the colon;
   - booleans as `true` and `false`;
   - numbers in shortest exact form: no exponent, no leading `+`, no trailing fractional zeros, no
     `.` without digits, `0` for negative zero;
   - lists as flow lists `[a, b]`, with an empty list written `[]`;
   - a string is written bare when all of these hold, and otherwise in JSON double quotes with
     minimal escaping (`\"`, `\\`, `\b \f \n \r \t`, `\u00XX` lowercase for other control
     characters, including `\u007f`):
     - it is non-empty, without leading or trailing whitespace, and has no control characters;
     - either it matches the date or datetime form, or it contains none of `` : # [ ] { } , & * ! | > ' " % @ ` ``, does not start with `-` or `?`, and is not something a YAML 1.1 or 1.2 reader would type: numbers in any YAML form, `true false yes no on off y n null ~` in any case, `.inf`, `.nan`.
5. If the body is non-empty after normalising: one blank line, then the body with leading blank
   lines removed, trailing newlines reduced to exactly one, and everything else **byte for byte**.
   There is no Unicode normalisation: `é` and `e` + combining accent stay different.

- **Content hash**: lowercase hex SHA-256 of the canonical form.
- **Revision**: SHA-256 of `slug + "\n" + content hash`. It changes when the content or the name
  changes, and it is what the engine's concurrency checks compare.

Writers MUST write canonical form. Readers MUST accept any valid form (§6.1).

Other writers produce non-canonical bytes; Obsidian does on every save. An engine MUST treat "same
content hash, different bytes" as no change. It MUST NOT rewrite a file only to restore canonical
bytes, because that fights the user's editor and Obsidian, and creates sync churn.

## 8. The table encoding

Records of a type whose contract says `storage: table` are rows in `.plainkeep/vault.sqlite`, a
SQLite 3 database that each copy keeps for itself (§3.2).

```sql
CREATE TABLE pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);   -- format, encoding version
CREATE TABLE records(
  id     TEXT PRIMARY KEY,
  slug   TEXT NOT NULL,                 -- unique, case-insensitive
  path   TEXT NOT NULL,                 -- the path the record would have as a file (§9.3)
  header TEXT NOT NULL CHECK (json_valid(header)),
  body   TEXT NOT NULL,                 -- the canonical body (§7 step 5)
  rev    TEXT NOT NULL,                 -- the revision (§7), written by the engine
  dirty  INTEGER NOT NULL DEFAULT 1,    -- 1 = changed outside the engine
  seq    INTEGER NOT NULL DEFAULT 0,    -- engine write counter, bumped by every engine write
  type   TEXT GENERATED ALWAYS AS (json_extract(header, '$.type'))   VIRTUAL,
  title  TEXT GENERATED ALWAYS AS (json_extract(header, '$.title'))  VIRTUAL,
  kind   TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind'))   VIRTUAL,
  status TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL);
CREATE UNIQUE INDEX records_slug ON records(slug COLLATE NOCASE);
CREATE TRIGGER records_external AFTER UPDATE OF header, body, slug, path ON records
  WHEN NEW.seq = OLD.seq BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END;
```

- `header` is a JSON object with keys in canonical order and values as in §5: numbers are JSON
  numbers holding the exact decimal text, and dates are strings.
- A record read from a row and written as a file yields the canonical form; a file written as a
  row and read back yields the same canonical form. **The content hash is the same in both
  encodings.** This is tested on every vector and on 20,000 records both ways.
- Columns derived from the header are **generated**, so they cannot go stale. Links are not
  stored: the engine derives them (one truth).
- **A row's `path` is derived.** It MUST equal the path its type's contract computes (§9.3). A
  mismatch is reported and repaired by an explicit move, never silently.
- **Which encoding a type uses is recorded in `pkf_meta`** as `storage:<type>`, together with a
  storage generation. That entry is the authority. The contract's `storage` key mirrors it; a hand
  edit to the contract is a request to relocate, not a change of authority. A reader without SQLite
  follows the contract.
- **Edits from other tools are allowed and are checked like a hand-edited file.** Any change to
  `header`, `body`, `slug` or `path` that does not bump `seq` sets `dirty`. A row inserted or
  updated without the engine has `dirty = 1` (the default, or the trigger), or a `rev` that does not
  match its content. The engine re-validates it, re-indexes it, and refuses any change planned
  against the old revision.
- Implementations MAY create read-only typed views (one per type, one column per declared
  property). Views are derived.
- Owned files stay files at the record's `path` (§11). Moving a type between encodings never
  touches them.

## 9. Types

A type is a record at `types/<name>.md` with `type: type`, in two halves: a **syntactic contract**
(the header, which programs check) and a **semantic contract** (the body, which explains to people
and agents what the type means). The body's `## Template` section is the starting body for a new
record.

### 9.1 Syntactic contract

```yaml
---
type: type
id: pk_2b7e1f0c9a4d3e6f8a1b
name: source
collection: sources
path: "{kind}/{created:yyyy}/{slug}"
storage: files                     # files | table
statuses: []
kinds: [article, post, image, video, pdf, product, recording, bookmark]
required: [title, kind, captured]
properties: ["origin: url", "captured: date", "file: file", "price: number @product", "projects: links(project)"]
append_only: [Highlights]
suffixes: []
---
```

| Key | Meaning |
|---|---|
| `name`, `collection` | The type's name and its collection folder |
| `path` | Where a record goes inside the collection (§9.3) |
| `storage` | `files` (default) or `table`. Not allowed for `type`, `vault` and `hub` |
| `statuses`, `kinds` | Allowed `status` and `kind` values; a kind shares the whole contract |
| `required` | Properties every record MUST have; `name@kind` requires it only for that kind |
| `properties` | `"name: datatype"`, optionally `@kind1,kind2` to allow it only for those kinds |
| `append_only` | Body sections whose lines are only ever added (§18) |
| `suffixes` | Dotted suffixes allowed in slugs, for files that plugins name (`excalidraw`) |

Profiles add contract keys of their own (`sealed`, `derived`, `max_words`, `volatility`).

### 9.2 Datatypes

`text`, `number`, `boolean`, `date`, `datetime`, `url`, `enum(a, b, …)`, `link(type)`,
`links(type)`, `file` (a link to an asset), `list` (of text). `type` MAY be `any`. Datatypes
**validate**: they never change how a value is stored or hashed. A `text` property accepts any
scalar.
- A `number` property accepts a number, or a quoted string whose text matches the number grammar
  and is not portable (§5).
- Any other quoted string in a `number` property is a validation error, and the string is kept.
- A `datetime` with a zone is compared as text by Obsidian's Bases, which also shifts it to local
  time for display. Contracts that need time ordering SHOULD use `date`, or a `datetime` in UTC
  with `Z`.

### 9.3 Paths

A record's path is `<collection>/<path>.md`, with placeholders filled from the record: `{slug}`,
`{kind}`, `{created:yyyy}`, `{created:mm}`, `{created:date}`, and `{<property>}` for a
single-valued property that never changes. A package type's path ends in its fixed main file, e.g.
`{slug}/SKILL`; its slug is the folder name. Rows keep the path they would have as files.

### 9.4 When a new type is justified

A new type is justified only when its records need a different lifecycle, storage or treatment.
Different fields alone are a kind with kind-scoped properties.

## 10. Identity and links

### 10.1 Slugs

A slug is a record's name. It is 1 to 200 UTF-8 bytes in NFC, made of:
- letters, combining marks and decimal digits of any script (Unicode general categories L, Mn, Mc
  and Nd);
- hyphens, never two in a row and never at the start or end;
- the joiners U+200C and U+200D, which Persian and Indic writing need, and the separators U+00B7
  and U+30FB (`メモ・ノート`);
- optionally one dotted suffix that its type lists (`system-sketch.excalidraw`).

The character table is pinned to **Unicode 15.0**, so validity never depends on the platform.
Writers SHOULD lowercase letters in scripts that have case. The following are invalid on every
platform, because some file system rejects them:
- the Windows device names `con`, `prn`, `aux`, `nul`, `com1`–`com9` and `lpt1`–`lpt9`, in any
  case and with or without a suffix;
- a trailing dot or space;
- the characters `< > : " / \ | ? *` and control characters.

**Uniqueness.** Slugs are compared under NFC and Unicode full case folding with the 15.0 tables, so
`Äpfel` and `äpfel` are one name, as they are on a macOS disk, and `ß` and `ss` are one name.
Implementations SHOULD also warn when two names are confusable under the Unicode security
skeleton (UTS #39), such as a Cyrillic `а` for a Latin `a`.

- Slugs are unique across the whole vault, in both encodings, unless their type declares
  `qualified_names: true`. A qualified type's slugs are unique within their folder, and every
  link to one MUST carry its path (`[[docs/api/index]]`, `[[docs/infra/index]]`). A bare link to a
  qualified record that happens to be unique is reported as a warning.
- **An alias reserves its slug** while any link uses it. The engine releases an alias on request
  once no link uses it.
- A slug MUST NOT equal a type name or a collection name, except that type's own contract and that
  collection's hub, and MUST NOT start with a dot. The slug `vault` belongs to the manifest.
- Conflict copies are named `<slug>--conflict-<id>` (§18). The double hyphen keeps them outside
  the slug grammar, so no record can take such a name.

### 10.2 Links

| Form | Target |
|---|---|
| `[[slug]]`, `[[slug\|label]]` | A record |
| `[[slug#Heading]]` | A heading in it |
| `[[slug#^id]]` | The line or block ending in ` ^id` (an Obsidian block reference) |
| `[[folder/MAIN]]` | The main file of a package |
| `[[folder/slug]]` | A record by its qualified path |
| `[[name.ext]]`, `![[name.ext]]` | An asset (§11), linked or embedded |
| `[text](note.md)`, `[text](../dir/note.md)` | A record, by relative path (Markdown link) |

- **Resolution follows Obsidian's**, and the conformance fixtures are produced by running the
  Obsidian CLI over them (§20). The suite also carries the expected results as data, so an
  implementation can be judged without the app.
  - A link matches a file by name, and a qualified path selects among same-named files.
  - In a vault where every name is unique, every link has exactly one target.
  - Package main files, which share a name, are always written with their folder.
  - A record stored as a row resolves exactly as its file would.
- **A link with more than one candidate resolves to `ambiguous`**, with the candidates. An
  implementation MUST NOT pick one. Obsidian picks the same-named file in the linking record's own
  folder; the engine reports which file Obsidian will show, as information.
- **What counts as a link,** as Obsidian counts it:
  - wikilinks and embeds in the body;
  - Markdown links to `.md` files and to assets;
  - header values that are exactly a wikilink (`source: "[[x]]"`, `related: ["[[a]]", "[[b]]"]`).

  A link to a missing heading or block still links the record. It is reported as `broken-heading`
  or `broken-anchor`.
- Text in code spans and fenced code is not a link (§6.2). A link in the body is a mention; a
  link-valued property is a typed relation, stored on one side only (the side with a single
  natural owner). Inverses are derived.

### 10.3 Renames, deletion and ambiguity

- A rename keeps `id`, adds the former slug to `aliases`, moves the record's twins with it (§11),
  and **rewrites every link to it**: in bodies, in header values, in canvas file nodes and text
  nodes, in Excalidraw `## Text Elements`, and in `.base` files and `base` blocks.
  - Obsidian rewrites all of these except `.base` files. The engine fixes those, including after a
    rename made in Obsidian.
  - Aliases are a fallback for links from outside the vault (agents, imports, other apps). The
    engine resolves `[[old-slug]]` through an alias and reports it as `stale-link`. Obsidian shows
    such a link as unresolved, which is why rewriting is the rule.
- **Renaming a heading rewrites links to it**, including evidence lines in other records (§15). A
  heading that disappears is reported as `broken-heading`, never as drift.
- **A record that other records cite in evidence, or link by relation, is not deleted.** It is
  superseded or archived (status), so no link ever comes to point at a different record.
- When two copies of a vault each created a record with the same slug (§18), links to that slug
  are `ambiguous` until one record is renamed.

## 11. Assets

An asset is a non-Markdown file inside the vault. Assets are not records.

- **Names are unique** across the vault, like slugs. A link with a file extension other than
  `.md` resolves to an asset by name.
- **Twins.** An asset a record owns sits next to the record's path, named `<slug>.<ext>` or
  `<slug>-<n>.<ext>`. It stays there whichever encoding the record uses. Renaming the record
  renames its twins and rewrites every link to them. Unowned assets live in `attachments/`.
- **Properties**: `file` (datatype `file`, the record's main asset), `media_type` (IANA),
  `bytes`.
- **Parts.** An asset in a format whose links the vault understands contributes links to its
  record. Core names one: **JSON Canvas 1.0** (`.canvas`).
  - Its file nodes and the wikilinks in its text nodes are links of the record that owns the
    canvas. Obsidian counts them as backlinks too (tested).
  - A canvas is compared, hashed for change detection and merged as **parsed JSON**, with nodes and
    edges keyed by `id`, never as bytes. Obsidian reformats the file and reorders nodes on every
    save. It keeps unknown keys, at node level and at the top level, so `pk`-prefixed keys may
    carry engine data.
  - Other formats (tldraw, Excalidraw JSON, SQLite schemas, EPUB) MAY be read by engine modules;
    their links are then reported the same way.

## 12. Provenance and sensitivity

An actor is `human:<id>`, `agent:<name>` (e.g. `agent:claude-fable-5.2`) or `process:<id>`.
`author` names who wrote a record; `verified_by` (list) and `verified_at` record checks. Trust is
derived: no verifier means unverified; only `agent:` or `process:` verifiers mean machine-checked;
any `human:` verifier means human-reviewed.

**`verified_rev`** records the revision that was verified, computed over the record **without its
append-only sections**, so adding an evidence line does not undo a review. When the record changes
after that, it shows as "verified an earlier revision".

**Sensitivity.** `sensitivity: private` on a record, or on a type contract (which then applies to
all its records), means no program may send the record's content to a service outside the machine.
- **It propagates.** Everything derived from a private record is private: extracted text,
  summaries, embeddings, search snippets, exports and segments. A derived artifact whose source is
  unknown is treated as private.
- **What can be enforced.** An implementation controls what it sends to providers and what it
  exports. It does not control a file-sync service that carries the vault folder: a private record
  in a carrier-synced vault is as private as that carrier.

**Module requests.** `plainkeep/modules/<name>.md` records what the vault asks a module to be
allowed: the module, a version range, the artifact's SHA-256 and the capabilities. Requests from
different copies combine with **deny on conflict**, and a removal is a revocation. A request
**grants nothing by itself**: each device decides.

## 13. External identity

`external_ids: ["gmail:18c2f…", "x:1795…"]`. Within one vault, a `system:id` pair belongs to at most
one record. Connectors use it to update a record instead of creating a duplicate.

## 14. Conformance

| Level | A vault conforms when |
|---|---|
| **Core** | The manifest `plainkeep/vault.md` exists with `format` and `id`. Every record parses (§6, §8), has `type` and a unique `id`, and has a unique, valid slug. No record exists in both encodings |
| **Typed** | Core, plus: every type has a contract; required properties are present; statuses, kinds, datatypes and kind scopes match; records sit at their computed paths and in their declared encoding; every link resolves, and none is ambiguous; every twin and `file` link resolves; every number is portable (§5); every name is a valid NFC slug (§10.1) |
| **Profile** | Typed, plus the rules of each profile the manifest lists |

Each level has two classes. **Files** covers vaults and implementations that use only the Markdown
encoding; **Tables** adds the table encoding (§8). An implementation states which it supports,
so a reader can conform to Core Files without SQLite.

Bootstrap: `plainkeep/vault.md`, `Home.md` and the contracts are exempt from the computed-path rule. Contracts
themselves are checked against the built-in `type` contract.

A reader MUST NOT reject a vault for unknown properties, unknown types or broken links; it reports
them. A reader without SQLite reads every file-encoded collection and reports table-encoded ones as
unavailable, not invalid.

---

# Part II — Profiles

## 15. Profile `knowledge`

**Notes.** A note holds one idea, and its title states the idea as a sentence. Its body has three
parts:
1. **Current text**: everything before the first `## `. It is rewritten in place and MUST NOT
   exceed the contract's `max_words`.
2. **`## Evidence`**: append-only, one line per source:
   `- YYYY-MM-DD · [[slug#Heading]] · what it shows · pin:3f2a9c1e5b7d0a42 ^e7k2m9`.
   The link MUST name a heading or block (`#^id`) that exists. A writer MUST NOT edit or remove an
   evidence line. A note SHOULD have at least one.
   - **The pin** is the first 16 hex characters of the SHA-256 of the cited section's own text at
     the time it was cited: the lines under its heading up to the next heading of any level, in
     NFC, with CRLF as LF, trailing whitespace removed from each line and trailing blank lines
     removed. Cite the narrowest heading. An exact quote in double quotes is optional.
   - When the cited text no longer matches its pin, the engine reports `citation-drift`, saying
     whether the quote is still present.
   - The trailing ` ^id` is the line's identity (§18).
3. **`## Related`**: links in sentences.

Note kinds are `concept`, `fact`, `trend`, `howto` and `question`.

**Reports** are long documents kept whole, with status `snapshot` once they are no longer
maintained. **Supersession**: `status: superseded` plus `superseded_by: "[[slug]]"`. The record is
kept.

**Freshness.** `checked` (date) and `volatility`. The profile's default windows are `stable` (never
due), `slow` 365 days, `medium` 180, `fast` 90 and `live` 30. A contract MAY override them. A record
is due when `checked` plus its window is on or before today; `snapshot` and `superseded` records are
never due.

**Hubs** (`type: hub`, collection `hubs/`). Records whose job is to link: what Obsidian users call
a map of content, and what link analysis calls a hub, a page valued for what it points to. Kinds:
- `home`: `Home.md`, the one hub at the vault root, where a reader starts;
- `collection`: introduces a collection;
- `topic`: links a subject's records in sentences;
- `space`: a saved view, a ` ```base ` block in Obsidian's Bases syntax. Implementations evaluate
  the subset listed in the conformance suite and report filters outside it. The portable subset is
  limited to these values:
  - strings;
  - portable numbers;
  - booleans;
  - bare dates;
  - lists of these.

  The subset also has these limits:
  - It excludes `plainkeep/` (`!file.inFolder("plainkeep")`), so checked-out copies of table
    records are never listed twice.
  - Datetimes compare as text.
  - Bases rows are files only (the plugin API's rows carry a `TFile`). So a saved view over a table
    collection is evaluated by the engine and shown by the plainkeep plugin, never by Bases.

A note SHOULD be linked from at least one topic hub.

**Tags** SHOULD NOT encode what the format already encodes: type, status, kind or project. Tags
written by plugins are exempt.

## 16. Profile `media`

**Sealed sections.** A record that keeps something captured has `sealed: [Content]` (the sections
it seals, in order) and `sha256`, the **seal**:

```
for each name in `sealed`:  part = name + "\n" + text
  text = the section's text (lines after its "## name" heading up to the next level-1 or level-2 heading, trimmed),
         or the marker "\0absent" if the section is missing,
         with every link to an asset inside it ([[x.ext]], ![[x.ext]]) replaced by [[sha256:<file hash>]]
         when the asset resolves
seal = sha256( parts joined by "\n\0\n" )
```

Renaming a file keeps the seal. Replacing the file's bytes, editing the text, or deleting a sealed
section breaks it. Sections not named (`Notes`, `Highlights`) are free. Fenced blocks inside a
sealed section belong to it, including any `## ` lines inside them (§6.2).

**Seal only what was captured or accepted, never what a program extracted.** A seal pins exact
bytes, and extraction output depends on the engine, the model and the version:
- Every extractor tested gave identical bytes when rerun (134 of 134 pairs).
- Different engines, models or versions gave different bytes. Vision and tesseract agreed on 0 of
  15 inputs, and whisper turbo and small on 4 of 16.

So a sealed machine transcript stops verifying the first time it is re-extracted. Sealable sections
are text captured as it was (an article snapshot, a platform's own captions) and a transcript a
person has accepted.

**Captured and working files.** `file_sha256` (the SHA-256 of the bytes) seals a captured
original, such as a photo, PDF or recording. A working file (canvas, drawing, database) has none,
because it is meant to change.

**Derived data.** A contract's `derived: [colors, duration, "## Text", "## Transcript"]` names
properties and sections that a process writes from the record's files and may rewrite. Derived text
is written inside a fenced `text` block, with a longer fence if the text contains one.

**Provenance of derived text**, as flat header keys:

| Key | Meaning |
|---|---|
| `extracted_by` | Extractor name and version; for Apple frameworks, the OS version |
| `extractor_model` | Model name |
| `extractor_digest` | The model file's SHA-256, or the ollama digest, or the tesseract data hashes |
| `extractor_params` | Temperature, seed, `route=text-layer\|ocr`, language mode |
| `extracted_at` | Datetime |
| `text_language` | BCP 47 language of the derived text |
| `text_confidence` | Optional, 0 to 1 |
| `extracted_sha256` | SHA-256 of the derived section as written |

**Re-extraction.** If the section still hashes to `extracted_sha256`, a new extraction may replace
it and its provenance keys. If it does not, a person has edited it: the new text is written beside
it as `## Transcript (<extractor>)`, and the edited section is kept.

**Kinds of source**: `bookmark`, `article`, `post`, `image`, `video`, `pdf`, `product`,
`recording`.

**Transcripts.** Transcript lines carry their time and an anchor: `- [00:01:12] **Anna:** … ^t0072`.
- The anchor is `t` plus the start second, at least 4 digits, with more allowed past 2.8 hours.
- A second line starting in the same second takes a letter suffix (`^t0072b`).
- One line is one recogniser segment: whisper's segments averaged 11.5 s on a 10-minute talk.
- Speaker labels are optional. None of the tested engines produced them reliably.
- Word timings are engine data in `.plainkeep/engine/`, not vault content.

**PDF pages** are `### Page N` headings, linked as `[[doc#Page 2]]`.

**Excalidraw drawings** are records named `<slug>.excalidraw.md` (suffix `excalidraw`, §10.1). The
record's own header and sections come first, then the plugin's sections. Saving through Excalidraw
2.29.4 behaves as follows (tested):
- The header stays byte-identical, and the record's own sections, anchors and seal survive.
- The plugin adds a level-1 `# Excalidraw Data` heading, which ends any section before it.
- It may compress the scene and drop the final newline.
- Links on the drawing are written as plain wikilinks under `## Text Elements`, so a reader needs
  no Excalidraw parser to see them.

## 17. Profile `work`

**Tasks**: statuses `inbox active waiting done dropped`; properties `projects: links(project)`,
`parent: link(task)`, `due: date`, `priority: enum(low, normal, high)`, and `repeat` (RFC 5545
RRULE). `## Log` is append-only.

**Projects** have kinds `project` and `area`.

**Workflows** declare `schedule` (`hourly`, `daily HH:MM`, `weekly <day> HH:MM`) and `steps`;
which steps exist is the engine's business.

**The journal**: `journal/` holds `entry` records of kinds `day` and `week`. A program that changes
the vault SHOULD append `- HH:MM <operation> | [[slug]] | detail ^id` to the day's entry. A
deletion's line includes the record's id (`… | id=pk_…`) for people to read; the machine record of
deletions is the ledger (§18), which does not depend on this profile.

## 18. Profile `replication`

Copies of a vault (two machines, a phone, a server) converge on the same records. This profile
fixes **what** copies agree on. How they exchange changes is the engine's.

**Identity.** Records are identified by `id` across copies. A path or slug change with the same id
is a rename.

### 18.1 Who carries what

The manifest's `files_sync` names one owner for file records, and nothing else carries them:

| | `files_sync: carrier` | `files_sync: plainkeep` |
|---|---|---|
| Markdown records and assets | The file-sync service | The engine, through segments; each device writes its own files |
| Table records | The engine, through segments | The engine, through segments |
| Deletions | The ledger (§18.4), carried with the vault | The ledger, and segments |

Carrying the same file records both ways turns one edit into two decisions: a merged file arrives
as a new write while the original changes arrive as segments. In the test, 497 of 900 random
histories under that arrangement broke an invariant.

In both modes:
- **Echo detection.** A file whose content hash equals a revision already known for that record is
  not a new change.
- **Carrier conflict files.** Files named the way file-sync services name their conflict copies
  (Syncthing `*.sync-conflict-*`, Dropbox `* (… conflicted copy …)`, iCloud `* 2.md`, and the
  others the conformance suite lists) that carry the id of an existing record become conflict
  siblings of that record (§18.3), never duplicate records.
- **The engine scans before each exchange**, and records as a deletion every record whose file it
  finds missing, so deletes made while it was not running still reach the ledger.

### 18.2 Changes, dots and values

Every change to a record carries a **dot**, `(session, counter)`, and **deletions are changes**.
- A session id is drawn from a random source on every engine start, never from anything a backup
  could restore. Counters start at 1 in each session.
- A reused dot that meets a different value is detected and refused (`dot-reused`).

Each record behaves as a set of registers. Two changes are *concurrent* when neither copy had seen
the other. Combining is order-independent.

| Part | Combines as |
|---|---|
| A header key | Keeps every concurrent value; a later write that saw them replaces them all |
| A **coupled unit** | One register: `kind` with the properties scoped to kinds; each sealed section with `sha256`; `file` with `file_sha256`, `media_type` and `bytes`. A concurrent change to any part of a unit conflicts on the whole unit |
| The body | Concurrent bodies are all kept |
| An `append_only` section | The union of its lines, each identified by its trailing ` ^id`, ordered by leading date or time, then id. The section keeps its place in the body; if the shown body lacks it, it goes at the end |
| A canvas | Nodes and edges by `id`, each its own register. The node order (z-order) is one more register, written only by a reorder |
| Existence | An edit wins over a concurrent deletion, **except** an edit whose content equals a revision already known for that record (§18.4) |
| An owned file | Its bytes behave like a body |

After combining, the record is **validated**. A combined record that would be invalid is shown as a
record-level conflict instead.

### 18.3 What a copy shows, and how conflicts end

What a copy shows is a pure function of the combined values, identical on every copy.
- A key with several values shows the greatest by canonical rendering (§7); the rest are a conflict
  on that key.
- **A body with several values** shows, at the record's path, the value that superseded the
  previously shown one. If several or none did, it shows the one whose SHA-256 is greatest. So a
  person who fixes a typo in the shown version keeps seeing their own edit.
- Every other value is a **sibling**, shown as a conflict copy at `<slug>--conflict-<sid>` with
  `conflict_of: "[[slug]]"` and the id `<id>--<sid>`. A sibling id `sid` is the first 16 hex
  characters of the value's SHA-256, extended by 4 at a time while it collides with another sibling
  of the same record. Ids are valid for the set of siblings they were read from. A record-level
  conflict with no sibling body is identified by the hash of the combined view.
- **Saving resolves nothing.** A save supersedes only the value it was made from; other siblings
  stay. A conflict ends only through **resolve**, which names the siblings the person saw and is
  refused if a sibling exists that they did not see. Deleting a conflict copy is a resolve that
  keeps the main.
- A file with several versions shows the same way: `<name>--conflict-<sid>.<ext>`.

### 18.4 Deletions, restores and reverts

- **The ledger.** `plainkeep/ledger/<replica-id>.jsonl` is append-only and written by one replica
  only, so a file-sync service never has a conflict to resolve. Each line is
  `{"id", "dot", "hashes", "at"}`: the record id, the delete's dot, the content hashes the deleting
  replica knew for that record, and the time. It travels with the vault in every mode, including
  through git and backups.
- **A file whose id is in the ledger:**
  - if its content hash is one the ledger lists, it is old bytes coming back (a restored backup, a
    git checkout). It is **not resurrected**: it moves to the device's trash and a review item says
    so;
  - otherwise it was edited after the delete. It is kept and flagged `edited-after-delete`.
- **Known revisions are reverts, not edits.** A file whose content equals an earlier known revision
  of a live record (a file-sync service putting back older bytes, a checkout) does not silently
  replace the newer one: the newer value is kept as a sibling and a review item is raised. Going
  back on purpose is the explicit **revert** operation.
- **restore, fork, reconnect and import are explicit operations.** A restored copy starts a new
  session, treats scanned content as restored rather than as user intent, and compares with the
  others before it emits changes.
- **Retirement.** A replica not heard from for `retire_after` days may be retired by an explicit
  operation. A retired replica must bootstrap again before it writes. Acknowledgements are awaited
  only from replicas that are not retired.

### 18.5 Agreement and the exchange folder

**Agreement check.** After any exchange, two copies compare a digest of their state for the records
exchanged, and exchange full state for any that differ. Version vectors are kept per session as
**sets of counter ranges**, not as a maximum.

**The exchange folder** `plainkeep/sync/` lets copies converge through any file-sync service and
through a phone that cannot run the engine.
- Each copy writes only to `plainkeep/sync/<replica-id>/`. A change batch is a new, immutable
  **segment**, `<counter-start>-<counter-end>-<hash8>.pkj`: JSON lines of changes (record id, dot,
  part, value and the vault id), ending in a trailer `{"count": n, "sha256": "..."}`.
- A segment is written as `<name>.part`, flushed to disk, then renamed. A segment without a valid
  trailer is ignored until it is whole. Written in place, 2 of 155 kill points left replicas
  diverged in the test; written aside, none did.
- A **snapshot** records the version vector it covers. Older segments are removed only when every
  replica that is not retired has acknowledged the snapshot in `plainkeep/sync/<id>/ack.json`. The
  newest verified snapshot is always kept, and the previous one is kept until the next is verified.

**Files and services.**
- `.plainkeep/vault.sqlite` is never synced as a file. Every file-sync service tested or researched
  treats it as an opaque file: the last modified copy wins. In `.plainkeep/`, Obsidian Sync skips
  it without any setting.
- Obsidian Sync carries `plainkeep/ledger/` and `plainkeep/sync/` only with its "Sync all other
  types" option on, because they are not Markdown.
- The `-wal` and `-shm` companions must never be separated from their database. An engine using
  `.plainkeep/vault.sqlite` inside a file-synced folder keeps it in rollback-journal mode.

---

# Part III — Around the format

## 19. Mappings

- **To OKF**:
  - `type` maps to `type`;
  - `verified_by` and `verified_at` map to `verified`;
  - evidence lines map to `sources`;
  - wikilinks become bundle-absolute Markdown links;
  - `checked` + `volatility` map to `stale_after`.
- **JSONL**: one record per line, `{"header": {...}, "body": "...", "path": "..."}`, with the header
  as in §8 and lines sorted by `id`. This is the form for exports, backups and version history.
- **Bundles**: a zip or SQLite Archive holding records as files plus their assets.
- **Three exports**, each defined with a restore test in the suite:
  - **portable**: the records as a plain Markdown tree, with wikilinks rewritten as relative
    Markdown links if asked, which opens in any editor and renders on GitHub or MkDocs;
  - **backup**: the vault plus its causal state (ledger, segments, and a consistent copy of
    `.plainkeep/vault.sqlite` taken with SQLite's online backup), with a checksummed inventory in
    the manner of BagIt (RFC 8493);
  - **publish**: a chosen subset with links rewritten to what is included, private records and
    everything derived from them left out, and checksums.

## 20. The conformance suite

Shipped with the format and normative:
- `vectors/codec.json`: header inputs with their canonical form, content hash and row JSON, plus
  inputs that MUST be rejected (34 cases, 11 of them rejections). Python, JavaScript and Rust (native,
  WebAssembly and the Python binding) agree on all of them.
- **A generated differential corpus**: 160,000 documents and 30,000 row forms from a seeded
  generator, judged by the reference implementation. Conformance means 0 disagreements on accept or
  reject, error kind, canonical bytes, hash, revision and row JSON. The hand-written vectors alone
  missed the character-rule differences (§6.1); the corpus found them.
- **Link-resolution fixtures produced by the Obsidian oracle**: a fixture vault opened in the
  Obsidian app, with `obsidian-cli` reporting `links`, `backlinks`, `unresolved` and `base:query`
  results as JSON. An implementation must report the same graph (`proto/obsidian/`).
- **Obsidian write fixtures**: headers as Obsidian re-serialises them on Properties, Bases and
  rename edits. Each must parse, and keep its content hash when only formatting changed.
- Seal vectors, the Bases subset, and replication histories with their expected materialisation,
  including the two-machine scenarios (`proto/sync2/`).
- Example vaults with their expected findings.
- Added in 0.6, from `proto/review2/`:
  - **name vectors**: valid, invalid and colliding slugs across scripts (`names_vectors.json`);
  - **carrier histories**: Obsidian-Sync-style merges, Syncthing and iCloud conflict files, with
    the expected siblings and no duplicate ids;
  - **restore histories**: restores, checkouts and edits after a delete, with the expected
    ledger outcome;
  - **conflict histories**: concurrent saves, resolves (accepted and refused), coupled units and
    canvas reorders;
  - **segment kill points**: the files a reader must accept or ignore;
  - **migration fixtures**: a type rename with every link form, before and after, and its
    rollback;
  - **export restore tests** for portable, backup and publish.

## 21. Versioning

`<major>.<minor>` for Core and separately for each profile. From 1.0, minor versions only add.
Before 1.0 a minor version MAY move or rename, and lists how to migrate (§22).

**Migrations** are plans:
1. **Scan** every reference the change touches: path-qualified and bare links, Markdown links,
   header values, contracts that name a type, `.base` files and blocks, table rows, Excalidraw text
   elements, `plainkeep/modules/`, segments and the ledger.
2. **Fence**: set `format: migrating`, so no implementation writes during the move.
3. **Snapshot** every file and row the plan touches, for rollback.
4. **Apply** as one causal event (one dot), then **verify** that every link resolves.
5. Set the new `format` last.

A migration resumes after an interruption and rolls back byte for byte from any point. Renamed
names are rewritten, never kept as aliases, so the old names become free. A reader that does
not know a minor version reads best-effort. `pkf_meta` in `.plainkeep/vault.sqlite` records the
encoding version (`table/1`).

## 22. Changes from 0.5

All of these answer the [second review](../pages/15-codex-review.md); the tests are in
`proto/review2/`.

| Change | Evidence |
|---|---|
| `files_sync: carrier \| plainkeep`: one owner for file records; rows and the ledger always travel as segments; echo detection; carrier conflict files become siblings | Carrying files both ways broke an invariant in 497 of 900 random histories; with one owner, 0 of 2,400 |
| Deletion ledger in `plainkeep/ledger/`; files equal to a known revision are not resurrected and do not beat a delete; explicit restore, revert and retirement; a scan before each exchange | Without a ledger a restored note came back on all 3 replicas; with it, none did. Deletes made while the engine was off were missed until the scan was added |
| Saving resolves nothing; explicit resolve with the siblings seen; 16-hex sibling ids extended on collision; the shown body is the one that superseded the previous; coupled units; validation after merge; canvas order as a register | Two real bodies share the 8-hex prefix `997eec9e`. Per-field merge paired a body with another editor's seal in 200 of 200 trials. 2,400 random histories passed |
| Segments written aside and renamed; snapshots keep the previous generation; dead replicas can be retired | Written in place, 2 of 155 kill points diverged. With a dead replica, compaction never finished |
| Unicode slugs (L, Mn, Mc, Nd, two joiners, two separators) pinned to Unicode 15.0; full case folding; Windows device names and unsafe characters invalid; confusable warnings; `qualified_names`; `ambiguous` as a result; releasable aliases; no double hyphen | 20 valid and 36 invalid vectors across 9 scripts. `Äpfel`/`äpfel` and `ß`/`ss` collide, as they do on disk |
| Evidence pins and `citation-drift`; `verified_rev` without append-only sections; ids on append-only lines; heading renames rewrite evidence | A set merge dropped one of two identical lines. Without excluding evidence, every new line voided a review |
| Synced module requests grant nothing; sensitivity propagates to everything derived | A 480-row truth table |
| Table authority in `pkf_meta` with a generation; a `seq` column; the trigger also watches `slug` and `path`; derived row paths | A path-only SQL edit left `dirty = 0`; relocation was tested over 1,240 crash and edit cases |
| Profile versions, the write fence, `format: migrating`, migration plans, `unmanaged` globs, three exports | A naive type rename left 10 unresolved links; the plan left 0 and rolled back byte for byte |
| Conformance classes Files and Tables | A reader without SQLite can conform |

**Migrating a 0.5 vault**: set `format: "0.6"` and the profile versions, and add `files_sync`.
Nothing moves, and no record's content hash changes. Conflict copies named with 8 hex characters are
renamed with 16.

## Changes from 0.4 (in 0.5)

| Change | Why |
|---|---|
| All of the format's own files move into two root folders: `plainkeep/` (shared by every copy) and `.plainkeep/` (this device only). New files follow the same rule | The root of the vault, which Obsidian's file explorer shows, held up to five system items beside the user's folders |
| The manifest moves from `vault.md` to `plainkeep/vault.md` | It must reach every copy, and Obsidian Sync never syncs dot-folders, so it cannot be hidden; it does not need to be at the root |
| `_sync/` becomes `plainkeep/sync/`; `_open/` becomes `plainkeep/open/` | Both must be visible to Obsidian and carried by Obsidian Sync. A name starting with `_` sorted above every other folder in Obsidian's explorer, which compares names with Unicode collation (punctuation and symbols first) |
| `vault.sqlite` moves to `.plainkeep/vault.sqlite`; the engine's `.pk/` becomes `.plainkeep/engine/` | Both belong to one device. Obsidian Sync now skips the database without any setting |
| Only the root folder name `plainkeep` is reserved; slugs may use it | Users keep every ordinary name for their own folders and records |
| The linking type `map` (folder `maps/`) is renamed `hub` (`hubs/`); its kinds are unchanged | "Map" also means a geographic map, and a format-owned `map` type would block that word from every vault. "Hub" is the network-science and link-analysis term for a node valued for its outgoing links, and Zettelkasten's "hub note". `map` and `maps/` are now free |
| `Home.md` is the only file at the root | Obsidian lists folders before files, so no file name can put Home at the top; the plugin opens it instead (engine r5) |
| A vault is found by `plainkeep/vault.md` | The manifest moved |
| Before 1.0 a minor version may move things | 0.5 does |

**Migrating a 0.4 vault**: move `vault.md` to `plainkeep/vault.md` and set `format: "0.5"`; move
`maps/` to `hubs/` and change `type: map` to `type: hub` there, in `Home.md`, and in `types/map.md`
(renamed `types/hub.md`); move `_sync/` to `plainkeep/sync/`; delete `_open/` after committing any
open checkouts; move `vault.sqlite` and its companions into `.plainkeep/`, and `.pk/` to
`.plainkeep/engine/`. Links do not change; hubs' hashes change with their `type` line.

## Changes from 0.3 (in 0.4)

All of these come from the [verification run](../pages/11-verification-run.md).

| Change | Evidence |
|---|---|
| Character rules: ASCII whitespace, digits and case; raw control characters and lone surrogates in a header are errors; DEL escaped | Python and JavaScript codecs disagreed on 9,137 of 146,885 random documents; 0 after the rules |
| Non-portable numbers (beyond 2^53, or more than 15 significant digits) MUST be quoted strings; `number` accepts them | Obsidian corrupted `12345678901234567890` on a rename in records nobody opened |
| Bare `yes`/`no`/`on`/`off` are strings; Obsidian's header rewrites are expected and are not changes | Obsidian writes `yes: yes`; all 6 rewritten headers parsed, with hashes unchanged |
| Engines never rewrite a file only to restore canonical bytes | It fights the editor and Obsidian |
| Fenced blocks are opaque | OCR text with `# ` and `^t0001` created phantom headings and anchors in three readers |
| Markdown links and header wikilinks count as links | Obsidian counts both; the prototype did not (51 against 50 edges) |
| Renames rewrite links everywhere, including `.base` files; aliases are a fallback that reports `stale-link` | Obsidian leaves `[[old-slug]]` unresolved and does not update `.base` files |
| Canvases compared and merged as parsed JSON keyed by node id | Obsidian reformats and reorders on save, keeping unknown keys |
| Excalidraw behaviour specified | The plugin keeps the header and our sections, and adds `# Excalidraw Data` |
| Portable Bases subset; `_open/` (now `plainkeep/open/`) excluded; table collections never in Bases | Bases sorts big integers wrongly, shifts `Z` datetimes, lists `_open/` files, and has file rows only |
| Never seal derived text; provenance keys; re-extraction rule; transcript anchors | Different extractors differ in their bytes; reruns of the same one are identical |
| Deletions take dots; random sessions; version vectors as ranges; digest check after exchange | Two-machine test: invisible deletes, silent loss with a reused session |
| Values ordered by canonical rendering; conflict copies get `<id>--<hash8>` | List values and mixed types crashed the prototype |
| NFC names | An NFD name deleted a record's own file on APFS |
| The exchange folder `_sync/` (now `plainkeep/sync/`) with immutable per-copy segments; `vault.sqlite` never synced as a file | Obsidian Sync and iCloud keep the last modified copy, and iOS cannot rewrite a file atomically |

## Changes from 0.2 (in 0.3)

| Change | Why |
|---|---|
| Core and profiles | Rules 1-17 mixed serialization fixes with media and replication choices (review) |
| A precise header grammar, errors listed | "YAML restricted to flat keys" left ambiguous inputs (review) |
| Canonical form independent of contracts; key order fixed then alphabetical | A contract edit changed every hash (review) |
| Exact decimal numbers; date-like strings; quoting rule covers YAML number and boolean forms | Distinct integers collided through floats (review, reproduced) |
| Revision = slug + content hash | A rename kept the content hash (review) |
| The table encoding, generated columns, dirty flag, links derived | Database storage as a first-class encoding; stale denormalised columns (review) |
| `storage` per type; manifest, Home, types and maps always files | Bootstrap without the database |
| Assets, twins, `file` datatype, unique asset names, JSON Canvas part links | Media fit test |
| Kind-scoped properties, slug suffixes, block anchors | Media fit test |
| Seals name their sections in the record; file links inside them hashed by content; a missing section breaks the seal | Rename broke seals; deleting a section evaded them (review, reproduced) |
| Aliases reserve slugs; cited records are never deleted; slug collisions after merge are reported | Links could silently retarget (review) |
| Link resolution is Obsidian's; packages linked as `folder/MAIN` | Package links did not match Obsidian (review) |
| Replication: register semantics, deterministic conflict copies, deletions in the journal | "Each copy keeps its own version" let copies diverge (review) |
| Evidence must name a heading or block | Anchorless citations were accepted (review, reproduced) |
| `sensitivity`, `external_ids` | Module data grants; connectors (review) |
| Manifest example says `0.3`; Core conformance requires `id` | 0.2 contradicted itself (review) |
| Tag rule is SHOULD NOT | Plugins write tags |

## Appendix: the standard type library

Shipped as profiles, optional to adopt:

| Profile | Types |
|---|---|
| `knowledge` | `note`, `report`, `hub`, `source`, `capture`, `person`, `company`, `book`, `tool` |
| `media` | `drawing`, `canvas`, `dataset`, `meeting` |
| `work` | `task`, `project`, `entry`, `workflow`, `prompt`, `skill`, `agent`, `instruction` |

A vault MAY add, rename or drop types; the format is the contract mechanism, not the list.
