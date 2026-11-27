---
doc: pkf-0.2
title: "PKF 0.2 · Plainkeep Format specification"
kind: spec
status: superseded
superseded_by: pkf-0.3
supersedes: pkf-0.1
date: 2026-11-25
---
# PKF 0.2 · Plainkeep Format specification

**Status:** superseded by [PKF 0.3](pkf-0.3.md) · **Date:** 25 Nov 2026 · **Supersedes:** [PKF 0.1](pkf-0.1.md)

**See also:** [Core r1](../engine/core-r1.md) · [Core r2](../engine/core-r2.md) · [Page 07 · Modules and sync](https://claude.ai/artifact/GtK3qEEePKtMzkYvCitBoo)

Changes from 0.1 are listed in §20. Normative words (MUST, SHOULD, MAY) follow RFC 2119.
This document defines what a valid vault IS. It contains no algorithms, no commands and no
scheduling: everything here can be followed by a person with a text editor. How a program reads,
changes, searches or maintains a vault is specified separately ([Core r2](../engine/core-r2.md)).

## 1. Scope

PKF is an open file format for personal and agent-maintained knowledge, work and records: notes,
research, tasks, projects, people, sources, maps, prompts, skills and workflows, kept as plain
Markdown files with a flat YAML header, organised by type, connected by links.

Goals: readable without tools; parseable without a bespoke SDK; diffable in git; navigable by a
person in any Markdown editor; operable by an agent with shell tools alone; mappable to and from a
database without loss.

Non-goals: a fixed taxonomy of topics; a storage, sync or query service; an execution runtime.

## 2. Terms

| Term | Meaning |
|---|---|
| Vault | A directory tree that conforms to this format |
| Record | One thing: one Markdown file, or one folder holding a main file and its parts (a package) |
| Type | The contract that records of one kind follow; itself a record in `types/` |
| Collection | All records of one type; one top-level folder |
| Property | A key in a record's header |
| Link | A reference from one record to another |
| Slug | A record's name: its filename without `.md`, or its folder name for a package |

## 3. Vault layout

```
vault.md          the manifest (§4)
Home.md           the top map (§10)
types/            one contract per type (§6)
<collection>/     one folder per type that has records
attachments/      binary files referenced by records (§12)
.pk/              machine-local state; not part of the format; never committed
```

- Every `.md` file inside a collection folder, `types/`, plus `vault.md` and `Home.md`, is a record.
- A collection folder MAY be divided into subfolders only as its type's `path` template says (§6.3).
- Files outside these locations are not records. Dot-folders are ignored.

## 4. The manifest: `vault.md`

```yaml
---
type: vault
format: "0.1"
title: Tamas's vault
owner: human:tamas
timezone: Europe/Budapest
language: en
---
What this vault is for, in a few sentences, for any reader or agent.
```

`format` is REQUIRED. A reader that does not support the declared version SHOULD read best-effort
rather than refuse.

## 5. Records

### 5.1 File

A record is a UTF-8 Markdown file: a header between `---` lines, then a body.

### 5.2 Header

The header is YAML restricted to flat keys. A value MUST be one of: a scalar (string, number,
boolean, ISO 8601 date or datetime), or a list of scalars written as a flow list `[a, b]` or a
block list. Nested maps MUST NOT be used. Link values MUST be quoted: `"[[slug]]"`.

Core properties, valid on every record:

| Key | Required | Meaning |
|---|---|---|
| `type` | yes | The record's type; names a contract in `types/` |
| `id` | yes | Stable identifier, unique across every copy of the vault, never reused, never changed (§18) |
| `title` | no | Display name; defaults to the first `# ` heading, then the slug |
| `created` | recommended | Date the record was made |
| `updated` | no | Date of the last meaningful change |
| `aliases` | no | Other names, including former slugs (§7.3) |
| `tags` | no | Free facets (§11) |
| `description` | no | One sentence saying what the record is |
| `author` | no | Who wrote it, as an actor (§13) |

Types add their own properties (§6). Unknown keys MUST be preserved by every writer and MUST NOT
make a record invalid.

### 5.3 Body

Standard Markdown. Some types give sections a meaning (§9). Headings are addressable by links.

### 5.4 Canonical form

So that every implementation produces the same bytes, and therefore the same content hash, for the
same record:

- UTF-8 without a byte-order mark; LF line endings; the file ends with exactly one newline.
- Header keys in this order: `type`, `id`, `title`, `kind`, `status`, then the type's own
  properties in contract order, then the remaining core properties (`created`, `updated`,
  `aliases`, `tags`, `description`, `author`, `verified_by`, `verified_at`), then unknown keys in
  alphabetical order.
- Lists as flow lists `[a, b]`; an empty list as `[]`; an absent value is an absent key.
- A scalar is quoted, with double quotes and JSON escaping, only when it is empty, contains
  `: # [ ] { } , & * ! | > ' " % @` or a backtick, has leading or trailing spaces, or reads as a
  YAML boolean or null. Dates are written bare.
- One blank line between the closing `---` and the body.

Writers SHOULD write canonical form. Readers MUST accept any valid form. A record's **content
hash** is the SHA-256 of its canonical form.

## 6. Types

A type is a record at `types/<name>.md` with `type: type`. It has two halves:

- **The syntactic contract** (header): what a program can check.
- **The semantic contract** (body): what the type means and how to write one, in prose, for people
  and agents. Its `## Template` section is the starting body for a new record.

### 6.1 Syntactic contract

```yaml
---
type: type
name: task
collection: tasks
path: "{created:yyyy}/{slug}"
statuses: [inbox, active, waiting, done, dropped]
kinds: []
required: [title, status]
properties:
  - "projects: links(project)"
  - "parent: link(task)"
  - "priority: enum(low, normal, high)"
  - "due: date"
  - "repeat: text"          # RFC 5545 RRULE
append_only: [Log]          # sections whose lines are only ever added (§18.3)
max_words: 0                # 0 = no limit on the current text (§9.1)
volatility: ""              # default freshness class (§8)
---
```

| Key | Meaning |
|---|---|
| `name` | The type's name, the value records put in `type` |
| `collection` | The folder holding its records |
| `path` | Where a record goes inside the collection (§6.3) |
| `statuses` | Allowed `status` values, in lifecycle order; empty means the type has no status |
| `kinds` | Allowed `kind` values; a kind is a subtype that shares the whole contract |
| `required` | Properties every record of the type MUST have |
| `properties` | The type's own properties, each `"name: datatype"` |
| `append_only` | Body sections whose lines are only ever added, never edited or removed |
| `max_words`, `volatility` | Defaults used by §8 and §9 |

### 6.2 Datatypes

`text`, `number`, `boolean`, `date`, `datetime`, `url`, `enum(a, b, …)`, `link(type)`,
`links(type)`; `type` MAY be `any`. A property declared as `links` is a list.

### 6.3 Paths

A record's path is `<collection>/<path>.md` with placeholders filled from the record:
`{slug}`, `{kind}`, `{created:yyyy}`, `{created:mm}`, `{created:date}`, and `{<property>}` for a
single-valued property that never changes. A path MUST NOT use a property that can change
(`status`) or hold several values (`projects`, `tags`). A package type's path ends in its main
file, e.g. `{slug}/SKILL`.

Consequence: two writers who agree on a record's type and properties produce the same path.

### 6.4 When a new type is justified

A new type SHOULD be added only when its records need different properties, a different
lifecycle, or different treatment; otherwise it is a `kind` of an existing type.

## 7. Identity and links

### 7.1 Slugs

A slug is lowercase ASCII letters, digits and hyphens, at most 80 characters. Slugs are unique
across the whole vault, compared case-insensitively. A slug MUST NOT equal the name of a type or a
collection, except for that type's own contract and that collection's map.

### 7.2 Links

- `[[slug]]`, `[[slug#Heading]]`, `[[slug|label]]`. The target is the slug, matched
  case-insensitively; a package is matched by its folder name.
- Text inside code spans and fenced code is not a link.
- A link in the body is an untyped mention. A link-valued property is a typed relation (§7.4).
- Relative Markdown links (`](../x.md)`) MAY appear but are not resolved by this format.

### 7.3 Renames

A record MAY be renamed. Its former slug SHOULD be added to `aliases` so existing links still
resolve. `id` never changes.

### 7.4 Relations

A relation is a property declared as `link` or `links`. It is stored on ONE side only: the side
that has a single natural owner points at it (`task.projects → project`, `person.company →
company`, `note.superseded_by → note`). The inverse (a project's tasks) is derived by reading, never
stored.

## 8. Freshness

| Property | Meaning |
|---|---|
| `checked` | Date the record's content was last examined against reality |
| `volatility` | `stable` (never due), `slow` (365 days), `medium` (180), `fast` (90), `live` (30) |

A record is due when `checked` plus its volatility window is on or before today. A record with
status `snapshot` or `superseded` is never due. `checked` is not `updated`: a record can be
re-examined without change, or changed without re-examination.

## 9. Knowledge records

### 9.1 Notes

A note holds one idea; its title states the idea as a sentence. Its body has three parts:

1. **Current text**: everything between the `# ` title and the first `## ` heading. It is the
   current understanding and is rewritten in place. It MUST NOT exceed the type's `max_words`.
2. **`## Evidence`**: append-only. One line per source that supports, changes or re-checks the idea:

   ```
   - YYYY-MM-DD · [[slug#Heading]] · what it shows
   ```

   A writer MUST NOT remove or rewrite an evidence line. A note SHOULD have at least one.
3. **`## Related`**: links in sentences that say how ideas relate.

Kinds: `concept`, `fact`, `trend` (every evidence line is a dated observation), `howto`, `question`.

### 9.2 Reports

A report is a long document written here (research, analysis, runbook, saved answer). It is kept
whole. A report that is no longer maintained has status `snapshot`. Notes cite reports; reports are
not split into notes.

### 9.3 Supersession

A note or report whose claim is no longer true gets `status: superseded` and
`superseded_by: "[[slug]]"`. It is kept, so its links and history remain.

### 9.4 Sources

A source records material made elsewhere: `origin` (URL or description), `captured` (date) and
`sha256` (of the body text with surrounding whitespace trimmed). A source's body MUST NOT change
after capture.

## 10. Maps

A map is a record whose job is to link.

- `kind: home`: `Home.md`, the entry point. It links every collection map and topic map.
- `kind: collection`: `maps/<collection>.md`, introduces a collection and MAY embed a saved view.
- `kind: topic`: introduces a subject and links its records in sentences. A record MAY appear in
  several topic maps. A knowledge note SHOULD be linked from at least one topic map.

## 11. Tags

Tags are free, lowercase facets. They MUST NOT encode what the format already encodes: type,
status, kind, project membership or topic structure.

## 12. Attachments

Binary files are not records. They live in `attachments/` (or outside the vault) and are referenced
by embed (`![[file.png]]`) or by a `source` record of kind `file` that describes them. A record
MUST NOT reference a machine-specific absolute path; locations outside the vault are URLs.

## 13. Provenance

An actor is `human:<id>`, `agent:<name>` (e.g. `agent:claude-fable-5.2`) or `process:<id>`.

| Property | Meaning |
|---|---|
| `author` | The actor that wrote the record |
| `verified_by` | Actors that checked it against its sources (list) |
| `verified_at` | Date of the latest verification |

Trust is derived, not stored: no `verified_by` is unverified; only `process:`/`agent:` verifiers
is machine-checked; any `human:` verifier is human-reviewed.

## 14. Declarations

Some types declare behaviour without performing it. A `workflow` record has `schedule`
(`hourly`, `daily HH:MM`, `weekly <day> HH:MM`) and `steps` (a list of strings). Which step names
exist and what they do is defined by the program that runs workflows, not by this format.

## 15. The journal

`journal/` holds records of type `entry` (kinds `day`, `week`). A program that changes the vault
SHOULD append one line per change to that day's entry:

```
- HH:MM <operation> | [[slug]] | detail
```

## 16. Conformance

| Level | A vault conforms when |
|---|---|
| **Core** | `vault.md` exists; every record has a parseable flat header with `type`; slugs are unique and not reserved |
| **Typed** | Core, plus: every `type` has a contract; required properties are present; statuses, kinds and datatypes match; records sit at their computed path; every link resolves |
| **Knowledge** | Typed, plus: notes respect `max_words` and the Evidence grammar; evidence lines cite existing records and headings; source bodies match their `sha256` |

A reader MUST NOT reject a vault for unknown properties, unknown types, broken links or missing
optional properties; it reports them.

## 17. Mappings

### 17.1 The canonical row form

Every vault maps to and from these tables without loss. A file written from a row and read back
yields the same row; a row written from a file and read back yields the same canonical file.

| Table | Columns |
|---|---|
| `records` | `id`, `type`, `slug`, `path`, `title`, `kind`, `status`, `created`, `updated`, `hash`, `header` (JSON object, keys in canonical order), `body` (text, verbatim) |
| `links` | `from_id`, `to_slug`, `to_id` (null while unresolved), `anchor` (heading or null), `property` (header key, or null for a body link) |
| `types` | one row per contract: `name`, `collection`, `contract` (JSON) |

A database MAY also keep one typed table per type, with a column per declared property, as a view
derived from `records`. The files and `records` are the truth; per-type tables are projections.

### 17.2 Other mappings

- **To OKF**: `type` maps to `type`; `verified_by`/`verified_at` to `verified`; evidence lines to
  `sources` with ids; wikilinks to bundle-absolute Markdown links; `checked` + `volatility` to
  `stale_after`.

## 18. Copies of a vault

A vault may exist as several copies (replicas): two machines, a phone, a database. This section
fixes what every copy must agree on; how copies exchange changes is the engine's business.

### 18.1 Identity

A record is identified across copies by `id`, not by path or slug. A change of path or slug with
the same `id` is a rename, not a deletion and a creation.

### 18.2 What counts as a change

Two copies hold the same version of a record when their content hashes (§5.4) match.

### 18.3 What can be merged automatically

When two copies changed the same record, these parts merge without loss:

| Part | Merge |
|---|---|
| Header properties | Per key: a key changed on one side only takes that change |
| List properties (`tags`, `aliases`, `links(…)`) | Union of additions, minus removals made on either side |
| Sections declared `append_only` (a note's Evidence, a task's Log) | Union of lines, ordered by their leading date or time |
| Any other text | Three-way line merge against the last common version |

### 18.4 Conflicts

When a part cannot be merged (the same key or the same lines changed differently on both sides),
the copy keeps its own version at the record's path and writes the other as a sibling record:

```
<slug>.conflict-<replica>-<YYYYMMDDTHHMM>.md
```

with the same `type`, a new `id`, and `conflict_of: "[[slug]]"`. A conflict record is visible in
every editor and resolved by hand or by an agent: keep one, combine them, delete the sibling.

### 18.5 Deletion

A deleted record is gone from the files. Remembering deletions so other copies remove the record
too is the engine's sync state, not part of the format.

## 19. Versioning

`<major>.<minor>`. Minor versions add optional keys, types or sections. Major versions may rename
required keys or change reserved names.

## 20. Changes from 0.1

- `id` is required (was recommended), because copies identify records by it.
- Canonical form (§5.4) and the content hash, so implementations agree byte for byte.
- `append_only` in type contracts.
- The canonical row form for databases (§17.1).
- Copies of a vault: identity, merge rules, conflict records (§18).

## Appendix: the standard type library

Shipped with the format, optional to adopt: `note`, `report`, `map`, `source`, `entry`, `capture`,
`task`, `project` (kinds project, area), `person`, `company`, `tool`, `book`, `prompt`, `skill`,
`agent`, `instruction`, `workflow`. A vault MAY add, rename or drop types; the format is the
contract mechanism, not the list.
