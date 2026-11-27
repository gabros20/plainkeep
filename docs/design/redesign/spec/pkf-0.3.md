---
doc: pkf-0.3
title: "PKF 0.3 · Plainkeep Format specification"
kind: spec
status: superseded
superseded_by: pkf-0.4
supersedes: pkf-0.2
date: 2026-11-26
---
# PKF 0.3 · Plainkeep Format specification

**Status:** superseded by [PKF 0.4](pkf-0.4.md) · **Date:** 26 Nov 2026 · **Supersedes:** [PKF 0.2](pkf-0.2.md)

**See also:** [Core r3](../engine/core-r3.md) · [Page 08 · Media fit test](https://claude.ai/artifact/WQEtTTuzh53CMrhWsskQR6) · [Page 09 · Storage encodings](https://claude.ai/artifact/UkMqE3eQB35EmQmQGSVacD) · [Page 10 · Response to the first review](https://claude.ai/artifact/7JgvCDCmSnib5sGHkGMdES)

0.3 folds
in the [media fit test](../pages/08-media-fit-test.md) and [storage encodings](../pages/09-storage-encodings.md)
proposals, corrected by the [independent review](../pages/10-codex-review.md) as recorded in the
[review response](../pages/10-review-response.md). Every change and its reason is in §22. MUST, SHOULD
and MAY follow RFC 2119.

Reference implementation and tests: `proto/kernel/` (codec, both encodings, commit protocol,
replication), `proto/media/`, `proto/storage/`, `proto/pk2/`.

## How this document is built

PKF has one required part and optional profiles.

- **Core (Part I)**, required of every implementation: the record model, its two encodings
  (Markdown files and database rows), the canonical form and hashes, types, identity, links and
  files. A vault that only uses Core is a typed, linked, Obsidian-readable collection of records.
- **Profiles (Part II)** add meaning for one kind of use, and a vault lists the ones it uses:
  `knowledge` (notes, evidence, reports, freshness, maps), `media` (seals, derived data, captured
  files), `work` (tasks, projects, workflows, journal), `replication` (copies of a vault and how
  they converge). Profiles version separately from Core.

**What belongs in the format.** The format defines data, its meaning, and the **deterministic
functions** every implementation must compute identically: parsing, the canonical form, hashes,
link resolution, validation, seals, and how replicas' values combine. Each of these is specified
by rules **and** by the shared test vectors (§20), and the vectors are normative. A person can follow
every rule with a text editor; the vectors make "follow" checkable. Anything that depends on time,
state or policy (scheduling, indexing, ranking, gates, the sync protocol on the wire, retries) is
the engine's ([Core r3](../engine/core-r3.md)).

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
vault.md          the manifest (§4)                                   always a file
Home.md           the top map                                          always a file
types/            one contract per type (§9)                           always files
<collection>/     records of a type stored as files, and every type's twins
attachments/      assets no record owns (§11)
vault.sqlite      records of every type stored as table (§8), if any
.pk/              engine state: never part of the format, never synced as files
_open/            temporary editing views of table records (§8); not records
```

- Reserved names: `vault.md`, `Home.md`, `types/`, `attachments/`, `_open/`, `vault.sqlite` and its
  `-wal`, `-shm` and `-journal` companions, and every name starting with a dot. They are never
  assets and never slugs.
- Every `.md` file outside dot-folders and `_open/` is a record or an error. A file in `_open/` is a
  checked-out copy of a table record, written and removed by the engine. A collection folder MAY be divided
  into subfolders only as its type's `path` template says (§9.3).
- A reader MUST be able to find every type and every map before opening `vault.sqlite`. That is
  why the manifest, Home, types and maps are always files.

## 4. The manifest: `vault.md`

```yaml
---
type: vault
id: pk_9f2c41aa07d3e5b1c2d4
title: Tamas's vault
format: "0.3"
profiles: [knowledge, media, work, replication]
owner: human:tamas
timezone: Europe/Budapest
language: en
---
What this vault is for, in a few sentences, for any reader or agent.
```

`format` and `id` are REQUIRED. `profiles` lists the profiles the vault uses; a reader that does not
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

The header is a strict subset of YAML that every YAML reader reads the same way:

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
`01234`) is a **string** in PKF. The canonical form quotes it, so every other YAML reader agrees.

These are **errors**: no header, an unclosed header, a duplicate key, a key outside the key
grammar, an indented line that is not a list item (a nested map), a nested list, a null list item,
a double-quoted string with non-JSON escapes, and a value starting with `{ & * ! | > % @` or a
backtick. A reader MUST NOT guess at an erroneous record. It reports it and leaves it untouched.

### 6.2 Body

Everything after the closing `---` line. A byte-order mark and CRLF line endings are accepted.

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
     characters):
     - it is non-empty, without leading or trailing whitespace, and has no control characters;
     - either it matches the date or datetime form, or it contains none of `` : # [ ] { } , & * ! | > ' " % @ ` ``, does not start with `-` or `?`, and is not something a YAML 1.1 or 1.2 reader would type: numbers in any YAML form, `true false yes no on off y n null ~` in any case, `.inf`, `.nan`.
5. If the body is non-empty after normalising: one blank line, then the body with leading blank
   lines removed, trailing newlines reduced to exactly one, and everything else **byte for byte**.
   There is no Unicode normalisation: `é` and `e` + combining accent stay different.

- **Content hash**: lowercase hex SHA-256 of the canonical form.
- **Revision**: SHA-256 of `slug + "\n" + content hash`. It changes when the content or the name
  changes, and it is what the engine's concurrency checks compare.

Writers MUST write canonical form. Readers MUST accept any valid form (§6.1).

## 8. The table encoding

Records of a type whose contract says `storage: table` are rows in `vault.sqlite`, a SQLite 3
database at the vault root.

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
  type   TEXT GENERATED ALWAYS AS (json_extract(header, '$.type'))   VIRTUAL,
  title  TEXT GENERATED ALWAYS AS (json_extract(header, '$.title'))  VIRTUAL,
  kind   TEXT GENERATED ALWAYS AS (json_extract(header, '$.kind'))   VIRTUAL,
  status TEXT GENERATED ALWAYS AS (json_extract(header, '$.status')) VIRTUAL);
CREATE UNIQUE INDEX records_slug ON records(slug COLLATE NOCASE);
CREATE TRIGGER records_external AFTER UPDATE OF header, body ON records
  WHEN NEW.rev = OLD.rev BEGIN UPDATE records SET dirty = 1 WHERE id = NEW.id; END;
```

- `header` is a JSON object with keys in canonical order and values as in §5: numbers are JSON
  numbers holding the exact decimal text, and dates are strings.
- A record read from a row and written as a file yields the canonical form; a file written as a
  row and read back yields the same canonical form. **The content hash is the same in both
  encodings.** This is tested on every vector and on 20,000 records both ways.
- Columns derived from the header are **generated**, so they cannot go stale. Links are not
  stored: the engine derives them (one truth).
- **Edits from other tools are allowed and are checked like a hand-edited file.** A row inserted or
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
| `storage` | `files` (default) or `table`. Not allowed for `type`, `vault` and `map` |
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
scalar. A `number` property holding a quoted string is a validation error, and the string is kept.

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

A slug is lowercase ASCII letters, digits and hyphens, 1 to 80 characters, optionally followed by
one dotted suffix that its type lists (`system-sketch.excalidraw`).

- Slugs are unique across the whole vault, in both encodings, compared case-insensitively.
- **An alias reserves its slug.** No other record may take a slug that is any record's alias.
- A slug MUST NOT equal a reserved name, a type name or a collection name, except that type's own
  contract and that collection's map.

### 10.2 Links

| Form | Target |
|---|---|
| `[[slug]]`, `[[slug\|label]]` | A record |
| `[[slug#Heading]]` | A heading in it |
| `[[slug#^id]]` | The line or block ending in ` ^id` (an Obsidian block reference) |
| `[[folder/MAIN]]` | The main file of a package |
| `[[name.ext]]`, `![[name.ext]]` | An asset (§11), linked or embedded |

- **Resolution is Obsidian's**: a link matches a file by name, and a qualified path selects among
  same-named files. Because slugs and asset names are unique, every link to a record or a twin has
  exactly one target; package main files, which share a name, are always written with their folder.
  A record stored as a row resolves exactly as its file would.
- Text in code spans and fenced code is not a link. A link in the body is a mention; a
  link-valued property is a typed relation, stored on one side only (the side with a single
  natural owner). Inverses are derived.
- Relative Markdown links (`](../x.md)`) MAY appear and are not resolved by this format.

### 10.3 Renames, deletion and ambiguity

- A rename keeps `id`, adds the former slug to `aliases`, and moves the record's twins with it
  (§11). Old links keep resolving through the alias, and the alias is never reused (§10.1).
- **A record that other records cite in evidence, or link by relation, is not deleted.** It is
  superseded or archived (status), so no link ever comes to point at a different record.
- When two copies of a vault each created a record with the same slug (§18), neither copy guesses.
  Links to that slug are **ambiguous**: they are reported with both candidates until one record is
  renamed.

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
  record. Core names one: **JSON Canvas 1.0** (`.canvas`). Its file nodes and the wikilinks in its
  text nodes are links of the record that owns the canvas. Other formats (tldraw, Excalidraw JSON,
  SQLite schemas, EPUB) MAY be read by engine modules; their links are then reported the same way.

## 12. Provenance and sensitivity

An actor is `human:<id>`, `agent:<name>` (e.g. `agent:claude-fable-5.2`) or `process:<id>`.
`author` names who wrote a record; `verified_by` (list) and `verified_at` record checks. Trust is
derived: no verifier means unverified; only `agent:` or `process:` verifiers mean machine-checked;
any `human:` verifier means human-reviewed.

`sensitivity: private` on a record, or on a type contract (which then applies to all its records),
means no program may send the record's content to a service outside the machine.

## 13. External identity

`external_ids: ["gmail:18c2f…", "x:1795…"]`. Within one vault, a `system:id` pair belongs to at most
one record. Connectors use it to update a record instead of creating a duplicate.

## 14. Conformance

| Level | A vault conforms when |
|---|---|
| **Core** | The manifest exists with `format` and `id`. Every record parses (§6, §8), has `type` and a unique `id`, and has a unique, valid slug. No record exists in both encodings |
| **Typed** | Core, plus: every type has a contract; required properties are present; statuses, kinds, datatypes and kind scopes match; records sit at their computed paths and in their declared encoding; every link resolves unambiguously; every twin and `file` link resolves |
| **Profile** | Typed, plus the rules of each profile the manifest lists |

Bootstrap: `vault.md`, `Home.md` and the contracts are exempt from the computed-path rule. Contracts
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
2. **`## Evidence`**: append-only, one line per source: `- YYYY-MM-DD · [[slug#Heading]] · what it
   shows`. The link MUST name a heading or block (`#^id`) that exists. A writer MUST NOT edit or
   remove an evidence line. A note SHOULD have at least one.
3. **`## Related`**: links in sentences.

Note kinds are `concept`, `fact`, `trend`, `howto` and `question`.

**Reports** are long documents kept whole, with status `snapshot` once they are no longer
maintained. **Supersession**: `status: superseded` plus `superseded_by: "[[slug]]"`. The record is
kept.

**Freshness.** `checked` (date) and `volatility`. The profile's default windows are `stable` (never
due), `slow` 365 days, `medium` 180, `fast` 90 and `live` 30. A contract MAY override them. A record
is due when `checked` plus its window is on or before today; `snapshot` and `superseded` records are
never due.

**Maps.** Records whose job is to link, of these kinds:
- `home`: `Home.md`;
- `collection`: introduces a collection;
- `topic`: links a subject's records in sentences;
- `space`: a saved view, a ` ```base ` block in Obsidian's Bases syntax. Implementations evaluate
  the subset listed in the conformance suite and report filters outside it.

A note SHOULD be linked from at least one topic map.

**Tags** SHOULD NOT encode what the format already encodes: type, status, kind or project. Tags
written by plugins are exempt.

## 16. Profile `media`

**Sealed sections.** A record that keeps something captured has `sealed: [Content, Transcript]`
(the sections it seals, in order) and `sha256`, the **seal**:

```
for each name in `sealed`:  part = name + "\n" + text
  text = the section's text (lines after its "## name" heading up to the next level-1 or level-2 heading, trimmed),
         or the marker "\0absent" if the section is missing,
         with every link to an asset inside it ([[x.ext]], ![[x.ext]]) replaced by [[sha256:<file hash>]]
         when the asset resolves
seal = sha256( parts joined by "\n\0\n" )
```

Renaming a file keeps the seal. Replacing the file's bytes, editing the text, or deleting a sealed
section breaks it. Sections not named (`Notes`, `Highlights`) are free.

**Captured and working files.** `file_sha256` (the SHA-256 of the bytes) seals a captured
original, such as a photo, PDF or recording. A working file (canvas, drawing, database) has none,
because it is meant to change.

**Derived data.** A contract's `derived: [colors, duration, "## Summary"]` names properties and
sections that a process writes from the record's files and may rewrite.

**Kinds of source**: `bookmark`, `article`, `post`, `image`, `video`, `pdf`, `product`,
`recording`. Transcript lines carry their time and an anchor: `- [00:01:12] **Anna:** … ^t0112`.

## 17. Profile `work`

**Tasks**: statuses `inbox active waiting done dropped`; properties `projects: links(project)`,
`parent: link(task)`, `due: date`, `priority: enum(low, normal, high)`, and `repeat` (RFC 5545
RRULE). `## Log` is append-only.

**Projects** have kinds `project` and `area`.

**Workflows** declare `schedule` (`hourly`, `daily HH:MM`, `weekly <day> HH:MM`) and `steps`;
which steps exist is the engine's business.

**The journal**: `journal/` holds `entry` records of kinds `day` and `week`. A program that changes
the vault SHOULD append `- HH:MM <operation> | [[slug]] | detail` to the day's entry. A deletion's
line MUST include the record's id (`… | id=pk_…`), so deletions survive in the vault itself (§18).

## 18. Profile `replication`

Copies of a vault (two machines, a phone, a server) converge on the same records. This profile
fixes **what** copies agree on. How they exchange changes is the engine's.

**Identity.** Records are identified by `id` across copies. A path or slug change with the same id
is a rename.

**How concurrent values combine.** Each record behaves as a set of registers. Two changes are
*concurrent* when neither copy had seen the other. Combining is order-independent: any copies that
have seen the same changes show the same records.

| Part | Combines as |
|---|---|
| Each header key | Keeps every concurrent value; a later write that saw them replaces them all |
| The body | The same: concurrent bodies are all kept |
| Each `append_only` section | The union of lines, ordered by their leading date or time, then text |
| Existence | An edit wins over a concurrent deletion |
| An owned file | Its bytes behave like a body: concurrent versions are all kept |

**What a copy shows**, a pure function of those values, identical on every copy:
- A key with several values shows the greatest (by canonical rendering, then code point). The
  others are reported as a conflict on that key; nothing extra is written to the file.
- A body with several values shows the one whose SHA-256 is greatest at the record's path. Each
  other value appears as a **conflict copy**: a record at `<slug>--conflict-<first 8 hex of its
  SHA-256>` (the slug part cut to fit 80 characters) with `conflict_of: "[[slug]]"` and a derived
  id. Saving the main record or any copy resolves the conflict with that text; deleting a copy
  keeps the main.
- A file with several versions shows the same way: `<name>--conflict-<hash8>.<ext>`.

**Deletions** are recorded in the journal (§17). A copy holding a record whose id was deleted,
without a later edit, removes it.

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

## 20. The conformance suite

Shipped with the format and normative:
- `vectors/codec.json`: header inputs with their canonical form, content hash and row JSON, plus
  inputs that MUST be rejected (24 cases today). Two independent implementations (Python and
  JavaScript) agree on all of them.
- Seal vectors, link-resolution fixtures, the Bases subset, and replication histories with their
  expected materialisation (to be extracted from the prototype's tests).
- Example vaults with their expected findings.

## 21. Versioning

`<major>.<minor>` for Core and separately for each profile. Minor versions only add. A reader that
does not know a minor version reads best-effort. `pkf_meta` in `vault.sqlite` records the encoding
version (`table/1`).

## 22. Changes from 0.2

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
| `knowledge` | `note`, `report`, `map`, `source`, `capture`, `person`, `company`, `book`, `tool` |
| `media` | `drawing`, `canvas`, `dataset`, `meeting` |
| `work` | `task`, `project`, `entry`, `workflow`, `prompt`, `skill`, `agent`, `instruction` |

A vault MAY add, rename or drop types; the format is the contract mechanism, not the list.
