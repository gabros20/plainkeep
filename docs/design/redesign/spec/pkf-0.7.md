---
doc: pkf-0.7
title: "PKF 0.7 · Plainkeep Format specification"
kind: spec
status: superseded
superseded_by: pkf-0.8
supersedes: pkf-0.6
date: 2026-11-27
---
# PKF 0.7 · Plainkeep Format specification

**Status:** superseded by [PKF 0.8](pkf-0.8.md) · **Date:** 27 Nov 2026 · **Supersedes:** [PKF 0.6](pkf-0.6.md)

**See also:** [Core r7](../engine/core-r7.md) · [Page 17 · Response to the third review](../pages/17-review-response.md) · [Page 18 · Format 0.7](https://claude.ai/artifact/NPR3XW77pBWQhmSK2Z9wuo)

0.7 answers the [third independent review](../pages/17-codex-review.md). The review showed that
0.6 had patched five mechanisms instead of fixing them. 0.7 redesigns them, and removes several 0.6
mechanisms on the way. Every change was tested in `proto/review3/` after the reviewer's failure was
reproduced; the decisions, the tests and what each test changed are in the
[response](../pages/17-review-response.md). In short:
- **one operation log** carries every intent: deletes, restores, moves, resolves and transitions are
  operations with causal context, and **a missing file is an observation, never a delete** (§16);
- **one transition mechanism** for relocation, type renames, format upgrades and backups, with
  epochs, inventories and acknowledged retirement (§21);
- **rows are written only by the engine**; other tools write through an inbox, and identity and
  names are enforced by the schema (§15);
- **names, links and citations resolve to ids**, with name scopes per type and per package (§9,
  §11, §17);
- **reviews are attestations** over a fixed projection; **privacy is enforced where data leaves**
  (§12, §22);
- the standard is reorganised: **PKF Files** is the small normative core, and everything else is a
  profile, including **Obsidian compatibility** (§20).

The layout of 0.5 stands: `Home.md`, `types/`, the collections and `attachments/` at the root, and
the format's own files in `plainkeep/` (shared) and `.plainkeep/` (this device). §24 lists every
change. MUST, SHOULD and MAY follow RFC 2119.

Reference implementation and tests:
- `proto/kernel/`: codec, both encodings, commit protocol;
- `proto/rust/`: the Rust codec and kernel;
- `proto/obsidian/`: the Obsidian oracle;
- `proto/review3/`: the operation log and phone (`causal/`), custody writes (`mutation/`),
  transitions (`transitions/`), tables and names (`tables/`), citations, reviews and egress
  (`evidence/`);
- `proto/review2/`, `proto/sync2/`, `proto/extract/`, `proto/media/`, `proto/storage/`,
  `proto/pk2/`.

## How this document is built

PKF has one small required part and optional profiles.

- **PKF Files (Part I)**, required of every implementation: the vault layout, the record model, the
  Markdown encoding and its header grammar, the canonical form and hashes, types, names, links,
  sections, assets and provenance. A vault that uses only Part I is a typed, linked collection of
  Markdown files that any editor can read and any program can check. Part I needs no database and no
  network.
- **Profiles (Part II)** add one capability each, and a vault lists the ones it uses:
  - `tables`: records as rows in a database (§15);
  - `replication`: copies of a vault that converge, through an operation log (§16);
  - `knowledge`: notes, evidence, freshness and hubs (§17);
  - `media`: seals, derived data, captured files (§18);
  - `work`: tasks, projects, workflows, the journal (§19);
  - `obsidian`: what an Obsidian vault needs and where Obsidian differs, versioned against an
    Obsidian release (§20).
  Profiles version separately from Files.
- **Part III** covers versions and transitions, mappings and exports, and the conformance suite.

**What belongs in the format.** The format defines data, its meaning, and the **deterministic
functions** every implementation must compute identically: parsing, the canonical form, hashes,
name keys, link resolution, section text and selectors, the review projection, validation, seals,
and how replicas' operations combine. Each is specified by rules **and** by shared test vectors
(§23), and the vectors are normative. Anything that depends on time, state or policy (scheduling,
indexing, ranking, gates, the wire protocol, retries) is the engine's
([Core r7](../engine/core-r7.md)).

---

# Part I — PKF Files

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
| Record | One thing: id, type, header and body (§5), stored in one encoding |
| Encoding | How records of a type are stored: `files` (one Markdown file each, Part I) or `table` (one row each, §15) |
| Type | The contract that records of one kind follow; itself a record in `types/` |
| Collection | All records of one type, and the folder that holds them |
| Package | A record whose file is the fixed main file of its own folder; it may own member records (§8.4) |
| Asset | A non-Markdown file in the vault (§10) |
| Twin | An asset a record owns, stored beside it under the record's name |
| Slug | A record's name: its file name without `.md`, or its row's `slug` |
| Name scope | Where a name must be unique: the vault, or one folder (§9.2) |
| Section | A heading and its own text, up to the next heading of any level (§11) |
| Member | One copy of the vault that takes part in replication: a device, or a server (§16) |
| Operation | One recorded intent: a put, create, move, delete, restore, resolve, revert or transition (§16) |
| Epoch | The vault's transition counter; every operation is made under one (§21) |
| Context | Where a copy of the vault lives: its worktree folder and, in a git repository, its branch (§3.2) |
| Profile | An optional part of the format (Part II) |

## 3. Vault layout

```
Home.md           the top hub; the only file at the root                always a file
types/            one contract per type (§8)                           always files
<collection>/     records of a type stored as files, and every type's twins
attachments/      assets no record owns (§10)
plainkeep/        the format's shared files: every copy has the same ones (§3.1)
.plainkeep/       this device's files: never synced as files (§3.2)
```

### 3.1 `plainkeep/`: shared by every copy

```
plainkeep/
  vault.md          the manifest (§4)                                  always a file
  modules/          one record per module the vault requests (§12.5)
  members/          one record per member of the vault (§16.1)
  transitions/      one record per transition, active or finished (§21)
  log/<member-id>/  each member's operation log (§16.2)
```

- **Rule: every file that the format or an engine produces or uses for the vault, and that every
  copy of the vault must have, lives under `plainkeep/`.** Later versions add subfolders here;
  nothing of theirs is placed at the root.
- `plainkeep/` is an ordinary, visible folder, so every file-sync service carries it, Obsidian Sync
  included. Obsidian Sync never syncs a folder whose name starts with a dot (except Obsidian's own
  configuration folder), which is why shared files cannot be hidden in a dot-folder.
- **Under `plainkeep/`, exactly these are records:** `vault.md`, `modules/*.md`, `members/*.md` and
  `transitions/*.md`. `log/` holds operation segments, which are not records. Nothing else may be
  placed under `plainkeep/` by a module: module state that every copy needs is records in a
  collection of the module's own type, or operations in the log.
- 0.6's `ledger/`, `sync/` and `open/` folders are gone: deletions and row changes are operations
  in the log (§16), and rows are no longer checked out as files (§15).
- An Obsidian plugin MAY hide `plainkeep/` from the file explorer, as a reversible preference.
  Without one, Obsidian lists it among the other folders by name.

### 3.2 `.plainkeep/`: this device only

```
.plainkeep/
  vault.sqlite      records of every type stored as table (§15), if any
  engine/           engine state, one folder per context: index, journals, custody, caches
```

- **Rule: every file that the format or an engine produces or uses only on this device lives under
  `.plainkeep/`.** It is never synced as files.
- **It is not a cache.** On a device with table collections, `.plainkeep/vault.sqlite` holds those
  records. A copy builds it from the other copies' operations (§16), never by copying the file. A
  backup of the vault folder includes it; git and file-sync services exclude it.
- **State is keyed by context.** The context of a copy is its worktree folder and, when the vault is
  a git repository, its branch. Engine state lives under `.plainkeep/engine/<context>/`. Switching
  branch switches context: the engine never reads one branch's state as another's, and a branch
  switch is never a batch of deletions (§16.4).
- Obsidian neither shows nor indexes dot-folders, and Obsidian Sync never syncs them. iCloud,
  Dropbox and Syncthing do sync dot-folders, so an engine MUST exclude `.plainkeep/` there where
  the service allows it (Syncthing's `.stignore`, a `.gitignore` entry) and MUST tolerate a copy
  arriving where it cannot. An engine records its member id inside `.plainkeep/engine/`; when it
  finds a `.plainkeep/` made by another member, it does not open it: it joins as a new member
  (§16.1), because reusing another member's counters loses data silently.

### 3.3 What the tree contains

- **Reserved at the root:** the file `Home.md` and the folders `types/`, `attachments/`,
  `plainkeep/` and `.plainkeep/`. None of these folders is ever a collection. The name `plainkeep`
  is reserved only as a root folder: a record MAY have the slug `plainkeep`.
- **Dot names are reserved.** Files and folders whose names start with a dot are never records,
  assets or slugs. This covers the `._<name>` companions macOS writes on FAT and exFAT volumes, which
  every reader and every inventory MUST ignore.
- File and folder names are compared after Unicode NFC normalisation, and writers MUST write NFC
  names. macOS file systems treat an NFD name and its NFC form as one file.
- **Three kinds of Markdown.** Every `.md` file outside dot-folders and outside `plainkeep/` is one
  of:
  - **a managed record**: placed, named and moved by its type's rules (§8.3);
  - **an adopted record**: under one of the manifest's `adopted` globs. It is read as a record
    (typed when its header has `type`), validated, indexed and linked, but never moved or renamed by
    placement rules. Its name is its file name; names in an adopted folder are scoped to that folder
    (§9.2). A name that breaks the slug rules is a warning, never a refusal;
  - **unmanaged**: under one of the manifest's `unmanaged` globs (a repository's `README.md`, an
    existing `docs/` tree). It is not validated, indexed as records or rewritten, and links from it
    into the vault are reported, not rewritten, unless the user opts in.
- A collection folder MAY be divided into subfolders only as its type's `path` template says (§8.3).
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
format: "0.7"
epoch: 3
profiles: [tables@0.7, replication@0.7, knowledge@0.7, media@0.7, work@0.7, obsidian@0.7]
files_sync: carrier
adopted: ["projects/legacy-wiki/**"]
unmanaged: [README.md]
owner: human:tamas
timezone: Europe/Budapest
language: en
---
What this vault is for, in a few sentences, for any reader or agent.
```

It is a record, so it is parsed, hashed and merged like any other. It is Markdown rather than JSON or
YAML for that reason, and because Obsidian Sync carries Markdown by default.

`format`, `id` and `epoch` are REQUIRED. The other keys:
- `profiles`: each profile the vault uses, with its version (`knowledge@0.7`). A bare name means the
  version of `format`.
- `epoch`: the vault's transition counter (§21). A new vault starts at 1.
- `files_sync`: who carries file records between copies (§16.3): `carrier` when a file-sync service
  (Obsidian Sync, iCloud, Syncthing, Dropbox, git) carries the vault, `plainkeep` when only the
  engine does. Default `carrier`.
- `adopted` and `unmanaged`: globs (§3.3).
- `retire_after`: days after which a member that has not been heard from may be retired (§16.1).
  Default 90.
- `owner`, `timezone` (what "today" means for journal entries, due dates, freshness and schedules),
  `language`.

**Write fence.** An implementation MUST NOT write to a vault whose `format` or profile versions it
does not support; it opens such a vault read-only and says why. During a transition that changes the
format, `format` is `migrating`, which every implementation treats as unsupported for writing
(§21). A reader that does not implement a listed profile MUST still read the vault under Part I and
SHOULD say which profiles it ignores.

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
  a quoted string (`n: "12345678901234567890"`); a `number` property accepts such a string (§8.2).
  The reason was observed in Obsidian 1.14:
  - every Obsidian write passes the whole header through JavaScript numbers, including a Properties
    edit, a Bases edit, and renaming a file that the record links to;
  - `12345678901234567890` became `12345678901234567000` in records the user never opened;
  - Bases also sorts such numbers wrongly.
- **Dates and datetimes are strings** whose text has the form `YYYY-MM-DD` or RFC 3339
  `YYYY-MM-DDTHH:MM[:SS[.fff]][Z|±HH:MM]`. A contract's `date` and `datetime` datatypes validate
  the form; the value stays a string.
- **Body**: Markdown text (CommonMark plus wikilinks, embeds and block anchors, §9).

Core properties, valid on every record:

| Key | Required | Meaning |
|---|---|---|
| `type` | yes | Names a contract in `types/` |
| `id` | yes | Stable identifier, unique across every copy, never reused, never changed. Recommended form `pk_` + 20 lowercase hex or base32 characters |
| `title` | no | Display name; defaults to the first `# ` heading, then the slug |
| `kind` | no | A subtype the contract allows |
| `status` | no | A lifecycle state the contract allows |
| `created`, `updated` | recommended / no | Dates |
| `aliases` | no | Former slugs and other names (§9.4) |
| `tags` | no | Free facets |
| `description` | no | One sentence |
| `author` | no | An actor (§12) |
| `sensitivity` | no | `private`: no module may send this record to a provider outside the machine (§12) |
| `external_ids` | no | `system:id` strings identifying this record in other systems (§13) |
| `package` | no | The id of the package a row member belongs to (§8.4) |
| `derived_from`, `generated_by` | written by the kernel | Provenance of a generated record (§12.1) |

Unknown keys MUST be preserved by every writer and MUST NOT make a record invalid.

## 6. The Markdown encoding

A record stored as a file is UTF-8 text: a header between two lines that are exactly `---`, then
the body.

### 6.1 Header grammar

The header grammar is **PKF's own**, closed and listed here. It reads like YAML and canonical output
is valid YAML 1.2, but it is not "a subset of YAML": a bare wikilink is not YAML. A reader reads it as
the YAML 1.2 core schema would, with the rules below. Other writers may legally write strings bare that a YAML 1.1 reader would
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

Everything after the closing `---` line: CommonMark 0.31.2, plus wikilinks, embeds and block
anchors (§9.3, §11). A byte-order mark and CRLF line endings are accepted.

**Fenced code blocks are opaque.** A fence opens with three or more backticks or tildes, indented by
at most three spaces, and closes with at least as many of the same character. Inside it, nothing
counts:
- headings do not start sections;
- ` ^id` endings are not anchors;
- `[[...]]` is not a link;
- `## Name` does not end a sealed section.

Extracted text goes inside a fence (§18), so OCR text that contains `# ` or `^t0001` cannot create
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

## 8. Types

A type is a record at `types/<name>.md` with `type: type`, in two halves: a **syntactic contract**
(the header, which programs check) and a **semantic contract** (the body, which explains to people
and agents what the type means). The body's `## Template` section is the starting body for a new
record.

### 8.1 Syntactic contract

```yaml
---
type: type
id: pk_2b7e1f0c9a4d3e6f8a1b
name: source
collection: sources
path: "{kind}/{created:yyyy}/{slug}"
kind_fixed: true                   # an article stays an article
names: vault                       # vault | folder
storage: files                     # files | table (profile tables)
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
| `path` | Where a record goes inside the collection (§8.3) |
| `names` | The name scope of its records: `vault` (default) or `folder` (§9.2) |
| `storage` | `files` (default) or `table` (§15). Not allowed for `type`, `vault`, `hub`, `member` and `transition` |
| `statuses`, `kinds` | Allowed `status` and `kind` values; a kind shares the whole contract |
| `kind_fixed` | `true` when a record's kind never changes after creation; only then may `path` use `{kind}` |
| `required` | Properties every record MUST have; `name@kind` requires it only for that kind |
| `properties` | `"name: datatype"`, optionally `@kind1,kind2` to allow it only for those kinds |
| `append_only` | Body sections whose lines are only ever added (§16.5) |
| `suffixes` | Dotted suffixes allowed in slugs, for files that plugins name (`excalidraw`) |
| `members` | For a package type: the types of the records it may own (§8.4) |

Profiles add contract keys of their own (`sealed`, `derived`, `max_words`, `volatility`).

### 8.2 Datatypes

`text`, `number`, `boolean`, `date`, `datetime`, `url`, `enum(a, b, …)`, `link(type)`,
`links(type)`, `file` (a link to an asset), `list` (of text). `type` MAY be `any`. Datatypes
**validate**: they never change how a value is stored or hashed. A `text` property accepts any
scalar.
- A `number` property accepts a number, or a quoted string whose text matches the number grammar
  and is not portable (§5).
- Any other quoted string in a `number` property is a validation error, and the string is kept.
- A `datetime` with a zone is compared as text by Obsidian's Bases (§20). Contracts that need time
  ordering SHOULD use `date`, or a `datetime` in UTC with `Z`.

### 8.3 Paths

A managed record's path is `<collection>/<path>.md`, with placeholders filled from the record:
`{slug}`, `{created:yyyy}`, `{created:mm}`, `{created:date}`, `{kind}` (only with `kind_fixed`), and
`{<property>}` for a single-valued property the contract marks as never changing. **A path uses only
stable values**, so editing a status, a title or a tag never moves a file.

Every expanded path is checked:
- each component is a valid name (§9.1), at most 255 UTF-8 bytes and at most 255 UTF-16 code units;
- a value containing `/` or `\`, or equal to `.` or `..`, is refused (it would invent or climb a
  folder level);
- the vault-relative path is at most 1023 UTF-8 bytes. Implementations warn above 200 UTF-16 code
  units (the Windows path limit with a typical root) and when the NFD form of a component exceeds
  255 UTF-16 units (HFS+);
- every folder component is name-keyed (§9.2), so two records cannot create `Acme/` and `acme/`.

A package type's path ends in its fixed main file, e.g. `{slug}/SKILL`; its slug is the folder name.
Rows keep the path they would have as files.

### 8.4 Packages and members

A package type MAY list `members: [chapter, scene]`. A **member** record belongs to one package:
- **where it goes**: `<package folder>/<member collection>/<member path>.md`, with its twins beside
  it. A manuscript keeps its chapters, scenes and figures together, and every record is still typed;
- **its name scope is the package folder**, whatever its type declares, so two books can both have a
  chapter named `introduction`;
- **how it records its package**: by the folder for a file, and by `package: <id>` in the header for
  a row (a row has no folder to infer it from);
- **links to a member carry the package**: `[[book-a/chapters/introduction]]`. Links to the package
  itself are written `[[book-a/MAIN]]`, the form Obsidian also resolves.

Moving a package moves its members with it, in one plan (Core r7 §4.4).

### 8.5 When a new type is justified

A new type is justified only when its records need a different lifecycle, storage or treatment.
Different fields alone are a kind with kind-scoped properties.

## 9. Names and links

### 9.1 Slugs

A slug is a record's name. It is 1 to 200 UTF-8 bytes in NFC, made of:
- letters, combining marks and decimal digits of any script (Unicode general categories L, Mn, Mc
  and Nd), the first character a letter or a digit;
- hyphens, never two in a row and never at the start or end;
- the joiners U+200C and U+200D, only between two letters or marks, which Persian and Indic writing
  need; and the separators U+00B7 and U+30FB (`メモ・ノート`);
- optionally one dotted suffix that its type lists (`system-sketch.excalidraw`).

**Every character rule and the case folding come from one pinned table, Unicode 15.0**, shipped in
the conformance suite. Validity never depends on the platform's Unicode version: a runtime with
Unicode 16.0 tables would otherwise accept letters that 15.0 does not have. Writers SHOULD lowercase
letters in scripts that have case.

These are invalid on every platform, because some file system rejects them:
- the Windows device names `con`, `prn`, `aux`, `nul`, `com0`–`com9`, `lpt0`–`lpt9`, and `com¹`,
  `com²`, `com³`, `lpt¹`, `lpt²`, `lpt³`, in any case and with or without a suffix;
- a trailing dot or space;
- the characters `< > : " / \ | ? *` and control characters.

Conflict copies are named `<slug>--conflict-<sid>` (§16.6). The double hyphen keeps them outside the
slug grammar.

### 9.2 Name scopes and the name registry

**A name key** is the NFC form of a name under Unicode full case folding with the pinned 15.0 table.
`Äpfel` and `äpfel` have one key, as they are one file on a macOS disk; so do `straße` and `strasse`.
Implementations SHOULD also warn when two names are confusable under the Unicode security skeleton
(UTS #39).

**A name scope** is where a key must be unique:
- `names: vault` (the default): unique across the whole vault, in both encodings;
- `names: folder`: unique within the record's folder. The scope key is the folder path with every
  component name-keyed;
- members of a package are scoped to the package folder (§8.4); adopted records to their folder
  (§3.3).

**One registry holds every name**: record slugs in both encodings, aliases, and assets (§10). A name
is taken when its key is taken in its scope, by any of them. The full path is unique too: two scopes
can never both claim `docs/api/index.md`.

- A slug MUST NOT equal a type name or a collection name, except that type's own contract and that
  collection's hub. The slug `vault` belongs to the manifest.
- **An alias reserves its key** while any link uses it. In a replicated vault an alias is released
  only after every member has acknowledged that no link uses it (§16.7).
- Two adopted files whose names share a key (`notes.md` and `Notes.md`, brought from a
  case-sensitive disk) are reported for review, and links to that name are `ambiguous`. The engine
  never renames an adopted file.

### 9.3 Links

| Form | Target |
|---|---|
| `[[slug]]`, `[[slug\|label]]` | A vault-scoped record |
| `[[folder/slug]]` | A record by its path: required for folder-scoped records and package members |
| `[[slug#Heading]]`, `[[slug#^id]]` | A section (§11) or a block in it |
| `[[folder/MAIN]]` | The main file of a package |
| `[[name.ext]]`, `![[folder/name.ext]]` | An asset (§10), linked or embedded |
| `[text](note.md)`, `[text](../dir/note.md)` | A record, by relative path (Markdown link) |

**Resolution** gives exactly one of three results, defined by these rules and by the fixtures in the
conformance suite:
- **a target**, when the link names exactly one record or asset;
- **`ambiguous`**, with the candidates, when it names more than one. An implementation MUST NOT pick
  one;
- **`missing`**, with a reason, when it names none. A bare link whose only candidates are
  folder-scoped records is `missing` with the reason `needs-path`, and the candidates as hints. It
  never resolves to one of them, because a vault-scoped record with that name could appear later and
  silently take the link.

When a vault-scoped record and folder-scoped records share a name, a bare link resolves to the
vault-scoped record, with the warning `shadows-folder-scoped`. Writers write path-form links in that
case, so every reader agrees. Where Obsidian would show a different file, the `obsidian` profile
(§20) reports it; the PKF result is what conformance is judged on.

**What counts as a link:** wikilinks and embeds in the body; Markdown links to `.md` files and to
assets; header values that are exactly a wikilink (`source: "[[x]]"`, `related: ["[[a]]", "[[b]]"]`).
Text in code spans and fenced code is not a link (§6.2). A link to a missing section or block still
links the record, reported as `broken-heading` or `broken-anchor`. A link in the body is a mention; a
link-valued property is a typed relation, stored on one side only. Inverses are derived.

### 9.4 Renames, deletion and ambiguity

- A rename keeps `id`, adds the former name to `aliases`, moves the record's twins with it (§10),
  and **rewrites every link to it**: in bodies, header values, canvas nodes, Excalidraw text
  elements, and `.base` files and blocks. **A rewrite is held by id**: it means "every link that
  reaches this id names it", and it is rendered when it is applied, in the shortest form that is not
  ambiguous. A rewrite that cannot be applied is reported, never left pointing elsewhere.
- Aliases are a fallback for links from outside the vault. The engine resolves `[[old-slug]]`
  through an alias and reports it as `stale-link`.
- **Renaming a heading rewrites links to it**, including citations (§17). A heading that disappears
  is reported as `broken-heading`.
- **A record that other records cite, or link by relation, is not deleted.** It is superseded or
  archived, so no link ever comes to point at a different record.
- When two copies each created a record with the same name in the same scope (§16), links to that
  name are `ambiguous` until one is renamed.

## 10. Assets

An asset is a non-Markdown file inside the vault. Assets are not records.

- **Asset names are in the name registry** (§9.2). A twin shares its owner's scope: twins of a
  folder-scoped record or of a package member are scoped to that folder, so `api/index.png` and
  `infra/index.png` coexist, and links to them carry the path. Twins of a vault-scoped record share
  the vault scope with unowned assets, so `notes/index.png` and `attachments/index.png` collide.
- **Twins.** An asset a record owns sits next to the record's path, named `<slug>.<ext>` or
  `<slug>-<n>.<ext>`. It stays there whichever encoding the record uses. Renaming the record renames
  its twins and rewrites every link to them. Unowned assets live in `attachments/`.
- **Properties**: `file` (datatype `file`, the record's main asset), `media_type` (IANA), `bytes`.
- **Parts.** An asset in a format whose links the vault understands contributes links to its
  record. Part I names one: **JSON Canvas 1.0** (`.canvas`).
  - Its file nodes, its node backgrounds and the wikilinks in its text nodes are links of the record
    that owns the canvas.
  - A canvas is compared, hashed for change detection and merged as **parsed JSON**, with nodes and
    edges keyed by `id`, never as bytes. Obsidian reformats the file and reorders nodes on every
    save, and keeps unknown keys, so `pk`-prefixed keys may carry engine data.
  - Other formats (tldraw, Excalidraw JSON, SQLite schemas, EPUB) MAY be read by engine modules;
    their links are then reported the same way.

## 11. Sections, anchors and selectors

Citations, reviews, seals and heading links all depend on "the text of a section". 0.6 defined it in
one sentence, and the prototype and the spec computed different hashes for the same section. 0.7
defines it as a function, with vectors (`owntext_vectors.json`), and two independent implementations
agree on 6,000 random documents.

**Headings.** A heading is an ATX heading (`#` to `######`, a space, the text, an optional closing
run of `#`), indented by at most three spaces, outside fenced code (fences as in CommonMark 0.31.2
§4.5, including longer closers and unclosed fences). Setext headings, lines in block quotes or list
items, and lines indented by four spaces or a tab are **not** headings. Writers of PKF records write
ATX headings.

**Own text.** The own text of a section is the lines after its heading up to the next heading of any
level, so a parent's own text excludes its children. Then:
1. block anchors are removed: a trailing ` ^id` outside fences is dropped, and a line that is only
   `^id` is dropped. **Anchors are identity, not text**: without this, Obsidian adding a block link
   to a line changed every citation of its section;
2. NFC; CRLF and lone CR as LF; trailing spaces and tabs removed from each line (so two trailing
   spaces, a CommonMark hard break, do not count; a backslash break is text and does);
3. runs of empty lines outside fences collapse to one; leading and trailing empty lines are removed.

**Selector.** The first 16 hex characters of the SHA-256 of the own text. An optional **quote** is
matched with all whitespace, newlines included, collapsed to single spaces, so reflowed text still
matches.

**Heading matching** for `[[slug#Heading]]` and nested paths (`[[slug#A#B]]`): NFC, runs of spaces
collapsed, case folded with the pinned table, and `#` inside heading text compared as a space (it is
also the path separator). Two headings that match one link are resolved by selector when the link
carries one, and are `ambiguous` otherwise.

## 12. Provenance, reviews and sensitivity

### 12.1 Actors and provenance

An actor is `human:<id>`, `agent:<name>` (e.g. `agent:claude-fable-5.2`) or `process:<id>`. `author`
names who wrote a record. An actor is **attribution, not authentication**: until membership carries
authenticated keys (§16.1), anyone who can write the vault can write any actor's name.

**Generated records carry their provenance.** A record written by a module carries
`generated_by: <module>@<version>` and `derived_from: [<id>, …]`, the records the module read to
produce it. These keys are written by the kernel, never by the module, and a module's own values are
overwritten. A generated record without `derived_from` is treated as derived from something private.

### 12.2 Reviews are attestations

A review is a line in the record's `## Reviews` section, which is append-only:

```
- 2026-11-27 · human:tamas · reviewed · vp1:3f2a9c1e5b7d0a42 ^r1a2b3
- 2026-11-28 · agent:claude-fable-5.2 · checked · vp1:3f2a9c1e5b7d0a42 · ev1:0c1d2e3f4a5b6c7d ^r9x8y7
```

- The verbs are `reviewed`, `checked` and `disputed`.
- **`vp1` is the verification projection, version 1**: the canonical form (§7) of the record without
  its `## Evidence`, `## Log` and `## Reviews` sections and without the keys `verified_rev`,
  `verified_by`, `verified_at`, `checked` and `updated`, hashed with SHA-256, first 16 hex characters.
  **The exclusions are fixed by the version, never read from a type contract**: a contract that could
  declare a section append-only could hide an edit from every review. A later `vp2` may exclude more,
  and an attestation names the version it used.
- **Trust is derived**: among the attestations whose digest equals the record's current projection,
  any human `reviewed` makes the record *human-reviewed*, unless a `disputed` exists at the same or a
  later date; only agent or process attestations make it *machine-checked*; none matching makes it
  *reviewed-earlier-version*. Adding an attestation never changes the projection it attests.
- **`ev1`**, optional, is a digest of the selectors of every live citation in the record, by target
  id. When it no longer matches, the record shows `evidence-changed-since-review`, without losing its
  review.
- `verified_rev`, `verified_by` and `verified_at` from 0.6 are read as one legacy attestation and are
  no longer written.

Sixteen hex characters detect accidental change. An adversary who controls both versions needs about
2^32 work to collide one; attestations relied on between people SHOULD use 32.

### 12.3 Sensitivity

`sensitivity: private` on a record, or on a type contract, means no program may send the record's
content to a service outside the machine.
- **It propagates.** Everything derived from a private record is private: extracted text, summaries,
  embeddings, search snippets, exports, generated records and module state. Propagation is recorded by
  the kernel (§12.1), not claimed by modules.
- **Declassifying** is a recorded decision by a person, made on the value itself, because a summary
  can paraphrase what it was meant to hide.
- **What can be enforced.** An implementation controls what it sends to providers and what it
  publishes (§22). It does not control a file-sync service that carries the vault folder: a private
  record in a carrier-synced vault is as private as that carrier.

### 12.4 Where grants are checked

A grant lets a module send data to a provider. It is checked **when the call runs**, not when the
work is queued, and it is bound to the module's artifact hash, the capability, and the provider's
local configuration (endpoint, model, whether it is remote). Revocations are operations in the log
(§16); a grant's epoch is computed from the revocations a member has applied, never stored where a
restored file could roll it back. A queued call made under an older epoch fails closed. A revocation
made on another member takes effect when it arrives, so the gap is the carrier's delay; a vault can
opt in to a lease that closes it (Core r7 §6.2).

### 12.5 Module requests

`plainkeep/modules/<name>.md` records what the vault asks a module to be allowed: the module, a
version range, the artifact's SHA-256 and the capabilities. Requests from different copies combine
with **deny on conflict**, and a removal is a revocation. A request **grants nothing by itself**:
each member decides.

## 13. External identity

`external_ids: ["gmail:18c2f…", "x:1795…"]`. Within one vault, a `system:id` pair belongs to at most
one record.

**A record created from an external object has a deterministic id**: `pk_` followed by the first 20
base32 characters of SHA-256 over the vault id, a newline, and the **claiming pair**. The claiming
pair is the smallest of the record's pairs after canonicalising each (system ASCII-lowercased, id
byte-exact). Two offline members that import the same email therefore create the same record, which
then merges like any concurrent edit, instead of two records that each satisfy local uniqueness.

- An external id outlives its record as a tombstone, so a re-import does not resurrect a record that
  was deliberately deleted.
- The same object imported through two different systems still gets two ids. When records with
  overlapping `external_ids` meet, both are kept and reported for review.

## 14. Conformance

| Level | A vault conforms when |
|---|---|
| **Files** | The manifest exists with `format`, `id` and `epoch`. Every record parses (§6), has `type` and a unique `id`, and has a valid name, unique in its scope (§9) |
| **Typed** | Files, plus: every type has a contract; required properties are present; statuses, kinds, datatypes and kind scopes match; managed records sit at their computed paths; every link resolves; none is ambiguous; every twin and `file` link resolves; every number is portable (§5) |
| **Profile** | Typed, plus the rules of each profile the manifest lists |

An implementation states the level and the profiles it supports. A reader with Files support only
reads every file-encoded collection and reports table-encoded ones as unavailable, not invalid.

Bootstrap: `plainkeep/vault.md`, `Home.md`, the contracts, members and transitions are exempt from
the computed-path rule. Contracts themselves are checked against the built-in `type` contract.

A reader MUST NOT reject a vault for unknown properties, unknown types or broken links; it reports
them.

---

# Part II — Profiles

## 15. Profile `tables`

Records of a type whose contract says `storage: table` are rows in `.plainkeep/vault.sqlite`, a
SQLite 3 database that each copy keeps for itself (§3.2). A reader without this profile reads every
file collection and reports table collections as unavailable.

### 15.1 Schema

```sql
CREATE TABLE pkf_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);  -- format, epoch, storage:<type>, schema fingerprint
CREATE TABLE records(
  id        TEXT PRIMARY KEY,
  slug      TEXT NOT NULL,
  path      TEXT NOT NULL,                 -- the path the record would have as a file (§8.3)
  name_key  TEXT NOT NULL,                 -- §9.2, computed by the engine
  scope_key TEXT NOT NULL,                 -- '' for vault scope, else the name-keyed folder
  header    TEXT NOT NULL CHECK (json_valid(header)),
  body      TEXT NOT NULL,                 -- the canonical body (§7 step 5)
  rev       TEXT NOT NULL,                 -- the revision (§7)
  type      TEXT GENERATED ALWAYS AS (json_extract(header, '$.type'))   VIRTUAL,
  title     TEXT GENERATED ALWAYS AS (json_extract(header, '$.title'))  VIRTUAL,
  kind      TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind'))   VIRTUAL,
  status    TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL,
  CHECK (json_type(header, '$.id') IS 'text' AND json_extract(header, '$.id') IS id));
CREATE UNIQUE INDEX records_name ON records(scope_key, name_key);
CREATE TABLE pk_names(scope_key TEXT, name_key TEXT, kind TEXT, owner TEXT, path_key TEXT,
  PRIMARY KEY (scope_key, name_key));                                -- record | alias | asset
CREATE UNIQUE INDEX pk_names_path ON pk_names(path_key) WHERE kind <> 'alias';
CREATE TABLE pk_inbox(n INTEGER PRIMARY KEY, principal TEXT, op TEXT NOT NULL, request TEXT NOT NULL,
  token TEXT, idempotency_key TEXT, state TEXT NOT NULL DEFAULT 'pending', result TEXT);
-- for each engine table: BEFORE INSERT, UPDATE and DELETE triggers that call write_through_pk_inbox()
```

- **Identity is enforced by the schema**: the id in the header is text and equals the row's id. The
  check as first written (`json_extract(header,'$.id') = id`) let a header with no id through, since
  NULL passes a CHECK; the form above does not. SQL cannot see duplicate JSON keys, so the engine writes
  only canonical JSON.
- **Names are keyed by the engine**, not by a SQLite collation. 0.6's `COLLATE NOCASE` index refused
  `docs/api/index` beside `docs/infra/index` and accepted `straße` beside `strasse`. `pk_names` is
  the registry of §9.2 for both encodings, with assets and aliases; the unique index on `records` is
  defence in depth.
- `header` is a JSON object with keys in canonical order and values as in §5. **The content hash is
  the same in both encodings.** Columns derived from the header are generated, so they cannot go
  stale. Links are not stored.
- **A row's `path` is derived** from its contract (§8.3). Which encoding a type uses is recorded in
  `pkf_meta` as `storage:<type>`; the contract's `storage` key mirrors it, and changing it is a
  request for a transition (§21), not a change of authority.

### 15.2 Only the engine writes

Every engine-owned table (`records`, `pk_names`, `pkf_meta`, and updates and deletes of `pk_inbox`)
has triggers that call the function `write_through_pk_inbox()`. Only the engine's own connection
registers it (as an innocuous function, or with `trusted_schema` on). Any other connection can read
every table, but any statement that would write one fails before it runs, with SQLite's message
`no such function: write_through_pk_inbox`. Measured: the guard costs 0.9 s per 100,000 inserts,
almost nothing on updates, and nothing on reads.

**Other tools write through `pk_inbox`.** A tool inserts a request (`put`, `create`, `delete`,
`move`) with the token it read (§15.3) and, optionally, an idempotency key. The engine validates it
like any changeset, applies it, and writes the result and the current token back to the same row in
the same transaction. A rejected request says why (7 codes in the suite). Inserting into the inbox
forces `state = 'pending'`.

**What the guard is for.** It stops accidents, not tampering: a tool can drop a trigger or register
the function itself. So the engine records the schema fingerprint in `pkf_meta`, checks it on open
and whenever `PRAGMA schema_version` changes, and refuses to write after a mismatch until a full
verification (rev and name keys recomputed, 1.3 s per 100,000 rows) passes. A tool that both
impersonates the engine and recomputes every revision is indistinguishable from it.

0.6's `dirty` flag, `seq` counter and external-edit trigger are removed: there is nothing left to
detect.

### 15.3 Tokens

Every read returns, and every write takes, an opaque **token**: the record's id, its revision, its
placement (storage and path) and the vault's epoch. A write whose token is stale is refused with the
current token. A path-only change (a move, a relocation) makes a token stale even when the revision
did not change.

- Through the inbox, a stale token is a rejection with the current token: the tool decides again.
- An operation that arrives through replication (§16) is never rejected for its epoch: it is
  imported as a late edit (§21).
- The inbox is per device, so an idempotency key dedupes on one device; across devices, duplicates
  are prevented by deterministic ids (§13). `principal` is attribution, not authentication.

### 15.4 Storage

- Owned files stay files at the record's path (§10). Moving a type between encodings never touches
  them.
- Implementations MAY create read-only typed views (one per type, one column per declared property).
- `.plainkeep/vault.sqlite` is never synced as a file and never committed to git. Every file-sync
  service keeps the last modified copy of a whole file, and separating it from its `-wal` corrupts
  it. Copies are kept in step by replication (§16). Journal mode is WAL on a local disk, and a
  rollback journal when the vault sits in a folder a file-sync service watches.

## 16. Profile `replication`

Copies of a vault (two machines, a phone, a server) converge on the same records. This profile fixes
**what** copies record and agree on. How they move it is the engine's.

0.6 kept three structures (row segments, a deletion ledger, files carried by a service) and inferred
intent twice: a missing file was a delete, and old bytes were a revert. Both inferences failed under
review: a git branch switch logged real deletions, and a deliberate restore of old bytes was blocked.
0.7 records every intent as an operation, and treats what it sees on disk as observations.

### 16.1 Members

Each copy that replicates is a **member**, recorded in `plainkeep/members/<member-id>.md` (a record,
`type: member`) with its kind (device, server), its context (§3.2) and its state: `active` or
`retired`.
- A member id is drawn from a random source when the copy joins, never from anything a backup could
  restore.
- **Retirement is an operation.** A member not heard from for `retire_after` days may be retired. A
  member retires a former member as soon as it learns of it.
- **A retired member that comes back joins as a new member.** Its operations past the retirement are
  imported as candidates, never applied as its own.
- **A member whose own log went backwards** (a torn own segment, or an acknowledgement from a peer
  beyond its own head, after a power loss before a flush) also continues as a new member. Reusing its
  counters made a peer stop on its chain in the test.

### 16.2 The operation log

Every change is an **operation** in its author's log, `plainkeep/log/<member-id>/`:

| Operation | Meaning |
|---|---|
| `create` | A record comes into existence (with its id; in carrier mode without its bytes) |
| `put` | New values for parts of a record (§16.5) |
| `move` | A new path or name for the same id |
| `delete` | The record is deleted; it names the values it deletes |
| `restore` | A deleted record comes back; it names the delete it undoes, and carries the bytes |
| `resolve` | A conflict ends; it names the values the person saw (§16.6) |
| `revert` | A record goes back to an earlier value on purpose |
| `transition` | A step of a transition (§21) |
| `retire` | A member is retired (§16.1) |

- **Every operation carries a dot** `(member, counter)`, **the epoch** it was made under (§21), and
  its **causal context**: the dots of the values it supersedes. Two operations are concurrent when
  neither's context covers the other.
- **Segments.** A batch of operations is an immutable segment,
  `<counter-start>-<counter-end>-<hash8>.pkj`: JSON lines, each with the vault id and the context,
  ending in a trailer with the count, the SHA-256 and **the hash of the member's previous segment**.
  A segment is written as `<name>.part`, flushed where the host can flush, and renamed. A segment
  without a valid trailer is ignored until it is whole.
- **The chain is verifiable.** A member that finds a gap or a rewound chain (a carrier putting back
  an older folder) requests the missing segment. **Any member that applied a verified segment may
  republish it verbatim** into the author's folder: the bytes are identical, so the carrier has no
  conflict to resolve. Without peer repair, 35 of 1,000 random histories diverged.
- **Segments carry their context.** In a git repository the log lives in the tree, so each branch
  carries its own log; only segments of the current context are applied.

### 16.3 Who carries what

| | `files_sync: carrier` | `files_sync: plainkeep` |
|---|---|---|
| Markdown records and assets: bytes | The file-sync service | Operations in the log |
| Markdown records: intent (`create`, `move`, `delete`, `restore`, `resolve`, `revert`) | Operations in the log | Operations in the log |
| Table records | Operations in the log | Operations in the log |

Carrying the same bytes both ways turns one edit into two decisions (497 of 900 histories broke under
that arrangement in 0.6's test). The rule of 0.6 stands for bytes; 0.7 adds that **intent always
travels as operations**, in both modes.

- **Echo detection.** Bytes whose content hash equals a value already known for that record are not
  a new change.
- **Carrier conflict files** (Syncthing `*.sync-conflict-*`, Dropbox `* (… conflicted copy …)`,
  iCloud `* 2.md`, and the others the suite lists) that carry the id of an existing record become
  values of that record, never duplicate records.
- **A carrier that keeps only the last version** loses concurrent edits whatever the format does;
  the suite's carrier histories name which services keep concurrent versions.

### 16.4 Absence is an observation

A file that is gone is **missing**. It becomes a `delete` operation only when all of these hold:
1. **The context is stable**: the same worktree and branch, the volume mounted, and the record's file
   not a placeholder (`unavailable`: a dataless file, an iCloud stub, an unmounted folder).
2. **The id is missing from a complete inventory** of the vault, not only its path, so a move
   delivered late is a move.
3. **It has settled**: in `plainkeep` mode, across two scans; **in `carrier` mode, only once every
   other active member has scanned after this member's probe and acknowledged it.** A member that
   moves a record logs the move before it renames, and every member scans before it acknowledges,
   so the move is always known first. Waiting a fixed time was not enough: a rename delivered before
   its new file lost 3 of 3 notes in the test.
4. **It is not a scope change**: when a whole folder is gone (a selective-sync exclusion), the
   absences are one review item, never deletes.
5. **It is not a mass absence**: more than min(20, max(3, 2% of the records)) unsettled absences at
   once become one review item.

Otherwise the record shows as missing and nothing replicates. **Old bytes coming back** (a backup, a
checkout) that a live tombstone lists are held as *suspect* under the same condition, so a restore
whose operation arrives after its file is honoured. A delete that no running engine ever observed
(a file removed while every engine was off, then the evidence lost) leaves no tombstone; that is the
honest limit of observing a folder.

### 16.5 How values combine

Each record behaves as a set of registers, combined per part:

| Part | Combines as |
|---|---|
| A header key | Keeps every concurrent value; a value whose context covers them replaces them all |
| A **coupled unit** | One register: `kind` with the properties scoped to kinds; each sealed section with `sha256`; `file` with `file_sha256`, `media_type` and `bytes` |
| The body | Concurrent bodies are all kept |
| An `append_only` section | The union of its lines, each identified by its trailing ` ^id`, ordered by leading date or time, then id |
| A canvas | Nodes and edges by `id`, each its own register; the node order is one more register, written only by a reorder |
| Existence | `create`, `put` and `move` keep a record alive; a `delete` removes the values it names; a value it did not see survives it; a `restore` supersedes the delete it names |
| An owned file | Its bytes behave like a body |

After combining, the record is **validated**. A combined record that would be invalid is shown as a
record-level conflict.

### 16.6 What a copy shows, and how conflicts end

What a copy shows is a pure function of the combined values, identical on every copy.
- **Each value has a depth**: one more than the deepest value it supersedes. Where a part has several
  concurrent values, a copy shows **the deepest**, and among equals the greatest by canonical
  rendering (header keys) or by SHA-256 (bodies). A person who fixes a typo in the shown version made
  a value one deeper than the one they saw, so they keep seeing their edit: in 0.6 the fix went to a
  conflict copy in 67 of 200 trials, in 0.7 in none.
- Every other value is a **sibling**, shown as a conflict copy at `<slug>--conflict-<sid>` with
  `conflict_of: "[[slug]]"` and the id `<id>--<sid>`. `sid` is the first 16 hex characters of the
  value's SHA-256, extended by 4 at a time while it collides with another sibling of the record.
- **Saving resolves nothing.** A save supersedes only the value it was made from. A conflict ends
  only through `resolve`, which names the siblings the person saw and is refused if a sibling exists
  that they did not see. Deleting a conflict copy is a resolve that keeps the main.
- A file with several versions shows the same way: `<name>--conflict-<sid>.<ext>`.

### 16.7 Snapshots, coverage and agreement

- A **snapshot** is a set of chunks of at most 4 MB and a manifest listing each chunk's hash and its
  **coverage**: the set of dots it contains, as counter ranges per member. Chunks keep a phone from
  writing one large file (Android's large writes hang) and stay under carriers' file-size limits.
- **The loaded image** of a copy is the union of the newest verified snapshot of each member, plus
  **every retained operation outside its coverage**. 0.6 replayed only the device's own
  unacknowledged segments, and a phone that loaded an older image after a peer's acknowledgement
  missed edits in 200 of 200 runs.
- A snapshot fills a gap at any time, not only at startup.
- **A save has four states**: *written* (renamed into place), *durable* (flushed, where the host can
  flush), *received* (a peer has it), *covered* (inside a snapshot every active member acknowledged).
  A host without a flush promises *written*, and says so.
- Segments are removed only when a snapshot every active member acknowledged covers them; the newest
  verified snapshot is always kept, and the previous one until the next is verified. **An alias is
  released, and a retired member's segments removed, under the same acknowledgement.**
- **Agreement check.** After an exchange, two copies compare a digest of the records exchanged and
  exchange full state for any that differ.

## 17. Profile `knowledge`

**Notes.** A note holds one idea, and its title states the idea as a sentence. Its body has these
parts:
1. **Current text**: everything before the first `## `. It is rewritten in place and MUST NOT
   exceed the contract's `max_words`.
2. **`## Evidence`**: append-only, one line per source.
3. **`## Related`**: links in sentences.
4. **`## Reviews`**: attestations (§12.2).

**Citations.** An evidence line names its target three ways:

```
- 2026-11-27 · [[ai-report#Results]] · revenue grew 12% · cite:pk_7d2e91c04ab35f6e8d21/3f2a9c1e5b7d0a42 · "grew 12% year on year" ^e7k2m9
```

- the **wikilink**, readable and rewritten on rename. It MUST name a section or block that exists;
- **`cite:<target id>/<selector>`**: the target's id, which survives anything the wikilink does not,
  and the selector of the cited section's own text at the time it was cited (§11);
- an optional exact **quote**, in double quotes;
- the trailing ` ^id`, the line's identity (§16.5).

A writer MUST NOT edit or remove an evidence line. **Corrections are new lines**: a line ending in
`corrects:^e7k2m9` replaces the display of the line it names (chains are followed to their end;
concurrent corrections of one line are a `correction-conflict`, all shown). A line with
`redacts:^e7k2m9` removes the named line's bytes when lines combine, in every copy; a redaction of a
redaction is refused, because it would bring removed bytes back. History outside the vault (git, a
carrier's versions) still holds redacted text; purging it is a separate operation.

**Drift.** For each citation the engine reports one of: `ok`; `moved` (the selector was found in
another section or block of the target, so the wikilink is updated, not flagged); `text-changed`,
with `quote-present`, `quote-moved`, `quote-gone` or `no-quote`; `section-gone`; `target-deleted`;
`target-missing`. Renames, title edits, child sections and block anchors do not drift: 0.6 flagged
four such cases wrongly in the researcher scenario; 0.7 flags none and catches every real change.

Note kinds are `concept`, `fact`, `trend`, `howto` and `question`.

**Reports** are long documents kept whole, with status `snapshot` once they are no longer
maintained. **Supersession**: `status: superseded` plus `superseded_by: "[[slug]]"`. The record is
kept.

**Freshness.** `checked` (date) and `volatility`. The profile's default windows are `stable` (never
due), `slow` 365 days, `medium` 180, `fast` 90 and `live` 30. A contract MAY override them. A record
is due when `checked` plus its window is on or before today; `snapshot` and `superseded` records are
never due.

**Hubs** (`type: hub`, collection `hubs/`). Records whose job is to link: what Obsidian users call
a map of content, and what link analysis calls a hub. Kinds:
- `home`: `Home.md`, the one hub at the vault root, where a reader starts;
- `collection`: introduces a collection;
- `topic`: links a subject's records in sentences;
- `space`: a saved view, a ` ```base ` block in Obsidian's Bases syntax, evaluated in the portable
  subset of §20.

A note SHOULD be linked from at least one topic hub.

**Tags** SHOULD NOT encode what the format already encodes: type, status, kind or project. Tags
written by plugins are exempt.

## 18. Profile `media`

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

**Excalidraw drawings** are records named `<slug>.excalidraw.md` (suffix `excalidraw`, §9.1). The
record's own header and sections come first, then the plugin's sections. Saving through Excalidraw
2.29.4 behaves as follows (tested):
- The header stays byte-identical, and the record's own sections, anchors and seal survive.
- The plugin adds a level-1 `# Excalidraw Data` heading, which ends any section before it.
- It may compress the scene and drop the final newline.
- Links on the drawing are written as plain wikilinks under `## Text Elements`, so a reader needs
  no Excalidraw parser to see them.

## 19. Profile `work`

**Tasks**: statuses `inbox active waiting done dropped`; properties `projects: links(project)`,
`parent: link(task)`, `due: date`, `priority: enum(low, normal, high)`, and `repeat` (RFC 5545
RRULE). `## Log` is append-only.

**Projects** have kinds `project` and `area`.

**Workflows** declare `schedule` (`hourly`, `daily HH:MM`, `weekly <day> HH:MM`) and `steps`;
which steps exist is the engine's business.

**The journal**: `journal/` holds `entry` records of kinds `day` and `week`. A program that changes
the vault SHOULD append `- HH:MM <operation> | [[slug]] | detail ^id` to the day's entry. A
deletion's line includes the record's id (`… | id=pk_…`) for people to read; the machine record of
deletions is the operation log (§16), which does not depend on this profile.

## 20. Profile `obsidian`

What a vault needs to work in Obsidian, and every place where Obsidian behaves differently from PKF.
The profile is versioned against an Obsidian release (`obsidian@0.7` was checked against Obsidian
1.14.4 and 1.15.1), and every rule here comes from the Obsidian oracle (`proto/obsidian/`).

**Writes Obsidian makes.**
- Every Obsidian write re-serialises the whole header: flow lists become block lists, quotes change,
  `12.50` becomes `12.5`, comments are dropped. Formatting-only rewrites keep the content hash (§7),
  and an engine MUST NOT rewrite a file only to restore canonical bytes.
- A rename in Obsidian re-serialises every record that links to the renamed file.
- Non-portable numbers are corrupted (§5), which is why Part I forbids them.

**Resolution differences.**
- Where PKF says `ambiguous`, Obsidian shows one file: the one in the linking record's own folder
  when there is one. The suite's fixtures record Obsidian's choice; the engine reports it as
  information, and writers write path-form links where the two would differ (§9.3).
- Obsidian does not resolve `[[alias]]`, and does not update `.base` files on a rename. The engine
  rewrites those.
- Obsidian counts header wikilinks, Markdown links and canvas links as backlinks, as PKF does.
- Obsidian matches names with JavaScript's `toLowerCase`, not full case folding: of 24 collision
  pairs in the suite, it differs from PKF on 6 (`ß`/`ss` among them). PKF's rule is the one the disk
  follows.

**Bases.** A space hub's ` ```base ` block is evaluated by implementations in a portable subset:
strings, portable numbers, booleans, bare dates and lists of these; datetimes compare as text.
Bases rows are files only, so a saved view over a table collection is evaluated by the engine and
shown by the plainkeep plugin. Bases sorts large integers wrongly and shifts `Z` datetimes to local
time.

**Plugins.**
- Excalidraw 2.29.4 keeps a PKF header byte-identical along with the record's own sections, and adds
  a level-1 `# Excalidraw Data` heading (§18).
- Canvas reformats the file and reorders nodes on save, and keeps unknown keys (§10).

**The vault root in Obsidian.** Obsidian lists folders before files and sorts names with Unicode
collation, so `Home.md` is always below the folders; the plainkeep plugin opens Home on start and
MAY hide `plainkeep/`. Obsidian never shows or syncs dot-folders.

---

# Part III — Around the format

## 21. Versions and transitions

`<major>.<minor>` for Files and separately for each profile. From 1.0, minor versions only add.
Before 1.0 a minor version MAY move or rename, and lists how to migrate (§24).

### 21.1 Transitions

Anything that changes many records' location or meaning at once is a **transition**: moving a
collection between files and rows, renaming a type, upgrading the format or a profile, and taking a
backup. 0.6 coordinated each of these differently and none across copies: an occupied destination
was overwritten, a carrier delivered a file's removal before the rows that replaced it, and an
offline old device kept writing through a migration. 0.7 has one mechanism.

A transition is a record in `plainkeep/transitions/<id>.md` (`type: transition`) plus `transition`
operations in the log (§16). It carries:
- **the new epoch** of the vault;
- **the inventory**: every object the transition creates, with its hash, and every path it retires
  (the old projection);
- **the preconditions**: every source with the revision expected, and every destination with its
  expected absence;
- **the mapping** from old ids, paths and forms (a type name, a link form) to new ones;
- **the coordinator**: the one member that decides both retirement and abort, so the two never race.

### 21.2 Phases

1. **Plan.** Scan every reference the change touches: path-qualified and bare links, Markdown links,
   header values, contracts that name a type, `.base` files and blocks, table rows, Excalidraw text
   elements, module requests and the log. Check every precondition. **A destination that exists is a
   refusal, before anything moves.**
2. **Stage.** Write the new objects. Files are created with no-replace (Core r7 §4.4); nothing staged
   is visible as live. A format upgrade sets `format: migrating` here.
3. **Activate**, on each member independently, only when every object in the inventory is
   **satisfied** there: its hash is present, or a file of the same id is in the new projection, or
   its value was tombstoned, or a delete of that id under the new epoch is logged. Requiring the exact
   hash deadlocked 48 of 300 carrier histories, because a carrier delivers only the newest bytes. In
   the same durable step, the member starts observing the new projection for absences (§16.4). Late
   values are imported into the new projection *before* the member flips to it. Which projection a
   member serves is its own durable state.
4. **Retire the old projection** only after every active member has acknowledged activation. Until
   then the old files stay on disk; the PKF resolver ignores the inventory's retired paths, so links
   resolve once. Retiring without every acknowledgement broke 18 of 300 histories; it is the rule the
   mechanism rests on. A member that never acknowledges (an old app, a lost phone) holds retirement
   until it is retired from membership (§16.1).
5. For a format upgrade, **set the new `format` last**.

### 21.3 Late edits

Every operation carries the epoch it was made under. An edit made under an older epoch that arrives
after activation is a **late edit**:
- **arriving as an operation** (a row edit, an engine write): mapped, and imported against the base
  it names;
- **arriving as file bytes** through a carrier: bytes carry no epoch, so the epoch is inferred from
  where they are and what they contain (a file at a retired path, or content the mapping still
  transforms, such as an old type name or an old link form). They are mapped and imported as a
  **sibling that supersedes nothing**: a file's base cannot be known. Taking it from the path lost
  edits in 7 of 300 histories, because the carrier had already moved that value to a conflict copy.

A late edit never overwrites, and the transition never deletes anything: retired paths are
projection removals, which members recognise from the inventory (§16.4).

### 21.4 Abort and rollback

- Before anything was written under the new epoch, **rollback restores every source from custody and
  removes only what the transition created**: byte-identical, tested at every one of 27 points and in
  60 double-crash cases.
- After something was written under the new epoch, an abort is itself a transition: one decision by
  the coordinator, acknowledgements from every member, new-epoch values imported back into the old
  projection *before* any member flips back, and created objects removed only after every member
  acknowledged.
- Schema changes keep the table's triggers' SQL in the transition record, drop the triggers before a
  table rename (SQLite re-parses triggers on rename, and 0.6's trigger made the rename fail), and keep
  a copy of the database from before activation for byte-identical rollback.

### 21.5 Backups

A backup is a transition with no mapping: it pins one epoch and one inventory covering the files
(by signature), the rows, the log and the device state, and holds custody release (Core r7 §4.4)
while the pin exists. A restore recovers one consistent generation. A plain file copy plus SQLite's
online backup, taken at different instants, restored inconsistently in 25 of 25 trials; the pinned
backup in none. The writer lock is held for about 4 ms.

### 21.6 Transitions in carrier mode

Relocating a collection while a file-sync service carries the vault is safe in the model (2,640
random histories and 300 aborts, with reordering, duplication, drops, offline members and crashes at
every phase: nothing lost, nothing deleted, never a record visible twice) under three conditions:
the carrier keeps concurrent versions; every member runs an engine that implements transitions, or is
retired; and people resolve the siblings that offline edits during the window create. Until a test
on a real carrier passes, engines offer it only as an explicit conversion.

## 22. Mappings and exports

- **To OKF** (v0.3):
  - `type` maps to `type`;
  - review attestations (§12.2) map to verification events, with the projection digest, so a copied
    review is never presented as current for a changed record;
  - citations map to `sources`, with the target id;
  - wikilinks become bundle-absolute Markdown links;
  - `checked` + `volatility` map to `stale_after`.
- **JSONL**: one record per line, `{"header": {...}, "body": "...", "path": "..."}`, with the header
  as in §15 and lines sorted by `id`. This is the form for exports and version history.
- **Bundles**: a zip or SQLite Archive holding records as files plus their assets.
- **Three exports**, each with a restore test in the suite:
  - **portable**: the records as a plain Markdown tree, with wikilinks rewritten as relative
    Markdown links if asked, which opens in any editor and renders on GitHub or MkDocs;
  - **backup**: a transition-pinned generation (§21.5) with a checksummed inventory in the manner of
    BagIt (RFC 8493);
  - **publish**: a chosen subset. **Publishing computes the dependency closure** of the subset:
    embeds, assets, canvas nodes and backgrounds, transclusions, query results, header values and
    cached summaries. **By default it is all or nothing**: anything private in the closure refuses the
    whole publish, with the path that reached it. An `omit` mode instead rewrites every container to
    drop what is excluded, then scans the output for the names and titles of everything excluded; a
    plain link to a private record is a refusal too, because it publishes a name. The closure alone
    was not enough in the test: an allowed canvas still named a refused background file.

## 23. The conformance suite

Shipped with the format and normative:
- `vectors/codec.json`: header inputs with their canonical form, content hash and row JSON, plus
  inputs that MUST be rejected. Python, JavaScript and Rust (native, WebAssembly and the Python
  binding) agree on all of them.
- **A generated differential corpus**: 160,000 documents and 30,000 row forms from a seeded
  generator, judged by the reference implementation. Conformance means 0 disagreements on accept or
  reject, error kind, canonical bytes, hash, revision and row JSON.
- **Link-resolution fixtures**: the expected PKF results as data (target, `ambiguous`, `missing`
  with its reason), and, for the `obsidian` profile, Obsidian's own results produced by the Obsidian
  CLI over the same fixture vault (`proto/obsidian/`).
- **Obsidian write fixtures**: headers as Obsidian re-serialises them on Properties, Bases and rename
  edits. Each must parse, and keep its content hash when only formatting changed.
- Seal vectors and the Bases subset.
- Example vaults with their expected findings.
- From 0.6, still normative: carrier histories, restore histories, conflict histories, segment kill
  points and migration fixtures, restated for the operation log.
- **Added in 0.7**, from `proto/review3/`:
  - **the pinned Unicode 15.0 table** for slug characters and full case folding
    (`casefold_pinned.json`), and **name vectors** across scripts, including 24 collision pairs
    (Turkish dotted and dotless i, `ß`, Greek final sigma, Hangul, Devanagari and Persian joiners);
  - **own-text vectors** (`owntext_vectors.json`): nested headings, fences, anchors, CRLF, NFD and
    hard breaks, with their selectors;
  - **review projection vectors** (`vp1`) and **drift cases** (17 researcher scenarios);
  - **operation-log histories**: branch switches, late renames, restores of old bytes, placeholders,
    folder exclusions, rewinds and peer repair, retire and rejoin, with the expected state
    (3,000 histories, half in carrier mode);
  - **transition histories**: type renames, relocations both ways in both sync modes, aborts and
    backups, with crashes at every phase (2,640 histories and 300 aborts);
  - **table fixtures**: the schema, foreign writes that must fail, and inbox requests with their
    expected results;
  - **publish closures**: subsets whose closure reaches private records, with the expected refusals.

## 24. Changes from 0.6

All of these answer the [third review](../pages/17-codex-review.md); the decisions and tests are in
the [response](../pages/17-review-response.md) and `proto/review3/`.

| Change | Evidence |
|---|---|
| **One operation log** per member in `plainkeep/log/`, with dots, epochs, causal context and hash-chained segments; the deletion ledger and row segments are folded into it; delete names what it deletes, restore names the delete it undoes; peer repair of segments | A git branch switch logged 100 tombstones in 0.6, 0 in 0.7; a deliberate restore was blocked 50 of 50 times in 0.6, honoured in 0.7; 3,000 random histories with 0 violations |
| **Absence is an observation**: deletes need a stable context, a complete inventory, every member's acknowledgement in carrier mode, and no folder or mass absence | A late rename lost 50 of 50 notes in 0.6; with a fixed settle time, still 3 of 3; with acknowledgement, 0 |
| **Depth** decides what a copy shows | A typo fix went to a conflict copy in 67 of 200 trials in 0.6, in 0 of 200 now |
| **Members** as records, retirement as an operation, rejoin as a new member; chunked snapshots with coverage; four save states | A phone that loaded an older image missed edits in 200 of 200 runs in 0.6, in 0 now |
| **One transition mechanism** in `plainkeep/transitions/`: epochs, inventories, preconditions, mappings, per-member activation, acknowledged retirement, late edits as siblings, abort as a transition; backups as pinned generations | 0.6 overwrote an occupied destination, failed its own schema upgrade, and broke an invariant in 300 of 300 random histories; 0.7 broke none in 2,640, and backups restore consistently in 25 of 25 |
| **Tables**: identity CHECK, engine name keys and one name registry, engine-only writes with an inbox for other tools, tokens with placement and epoch; `dirty`, `seq` and the external-edit trigger removed | 0.6's index refused allowed names and accepted colliding ones; a key change went unnoticed; two imports of one email made two records |
| **Name scopes** (`names: vault \| folder`), packages with members, adopted folders, assets in their owner's scope, `needs-path`, stable path values, path limits, Unicode 15.0 pinned for characters too | 24 collision pairs agree with the Mac's disk; two books can each have an `introduction` |
| **Deterministic ids** for records from other systems | Two offline imports of one email make one record |
| **Sections defined as a function**; citations carry the target id and a selector; corrections and redactions as new lines; drift classes | The prototype and the spec disagreed on one section in 0.6; two implementations agree on 6,000 documents now |
| **Reviews as attestations** over a fixed projection `vp1`; `verified_rev`, `verified_by` and `verified_at` retired | In 0.6 a record went stale the moment it was verified |
| **Provenance written by the kernel**; grants checked at dispatch with epochs; publish all-or-nothing over the dependency closure | A queued call ran after a revocation, and publishing leaked three private items in 0.6 |
| **PKF Files** as the small core; `tables`, `replication` and `obsidian` as profiles; PKF's own header grammar; CommonMark 0.31.2 | The review: a smaller standard an independent reader can implement |
| `plainkeep/ledger/`, `plainkeep/sync/` and `plainkeep/open/` removed; `members/`, `transitions/` and `log/` added; device state keyed by context | One log, explicit members and transitions; no row drafts in the shared tree |

**Migrating a 0.6 vault** is itself a transition (§21):
1. Set `format: migrating`; add `epoch: 1` and the 0.7 profile versions.
2. Write one member record per replica id found in `plainkeep/sync/` and `plainkeep/ledger/`.
3. Convert each ledger line into a `delete` operation and each sync segment into log operations,
   re-chained per member; then remove `plainkeep/ledger/` and `plainkeep/sync/`. Commit any open
   checkout in `plainkeep/open/` and remove the folder.
4. Rebuild each table with the 0.7 schema: drop 0.6's trigger before the rebuild, compute `name_key`
   and `scope_key`, create `pk_names` and `pk_inbox`, and install the guard.
5. Contracts: `qualified_names: true` becomes `names: folder`; a `path` that uses `{kind}` needs
   `kind_fixed: true` or a path change, which is part of the same transition.
6. Evidence: each `pin:` is checked with 0.6's function; where it still matches, the line is rewritten
   as `cite:<target id>/<selector>` with 0.7's function; where it does not, it is kept and reported
   as drift. `verified_*` keys are read as one legacy attestation until the next review.
7. Set `format: "0.7"`.

Content hashes change only for the manifest, contracts that change, and records whose evidence lines
are rewritten.

## Changes from 0.5 (in 0.6)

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

Built into Part I: `vault`, `type`, `hub`, `member` and `transition`.

A vault MAY add, rename or drop types; the format is the contract mechanism, not the list.
