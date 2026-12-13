---
doc: pkf-0.16-query
title: "PKF 0.16 · Query"
kind: spec
status: superseded
superseded_by: pkf-0.17-query
supersedes: pkf-0.15
date: 2026-12-10
---
# PKF 0.16 · Query

**Status:** superseded by [Query 0.17](pkf-0.17-query.md) · **Date:** 10 Dec 2026 · **Part of:** [PKF 0.16](pkf-0.16.md) · **Replaces:** [PKF 0.15](pkf-0.15.md) §1's non-goal "a query language of its own"; gives Core r15 §11.1 `query(filter, page)` its grammar

**See also:** [PKF Essentials 0.16](pkf-essentials-0.16.md) · [Core r16](../engine/core-r16.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Files](pkf-0.16-files.md) · [Types](pkf-0.16-types.md) · [Operations](pkf-0.16-operations.md) · [Storage](pkf-0.16-storage.md) · [Hosts](pkf-0.16-hosts.md)

This part defines how to select and order the notes of a vault so that every surface gets the same answer: the
CLI, the MCP server, the node, the hosted web app running SQL against its database, an A1 script in a repository,
and an Obsidian Base generated from the same filter. **Level 1** is a structured filter written as JSON (no
expression language), typed comparisons that use the datatypes of [Types](pkf-0.16-types.md), defined missing and
null behaviour, a total order with a final path tiebreak, cursor pagination bound to a snapshot, and one captured
instant and time zone per query. Level 1 compiles to SQL, to an Obsidian Bases filter and to CEL. **Level 2**
(CEL expressions, view records) is reserved. The part carries one claim, `query-1` (§8). It depends on
[Files](pkf-0.16-files.md), and on [Types](pkf-0.16-types.md) for typed comparisons. The key words MUST, SHOULD and
MAY follow RFC 2119.

## 1. Scope

**What a query is.** A query is a JSON object (§3.1) that selects **candidates** from one snapshot of one vault
(§2), keeps those for which its filter is true (§3), orders them totally (§4) and returns them in pages (§5). A
query reads; it never writes and never authorizes a write (§5.4).

**What it is for.** The filter is the one selection language of PKF's surfaces: Core's `query(filter, page)` (Core
r16 §11.1), the reference `pkf` script (Suite §4), the A5 service's SQL, saved views generated for hosts, and the
selection step of a plan or a job ([Operations](pkf-0.16-operations.md)). It is what mdbase calls `match.where`
(structured predicates), with mdbase's total order, path tiebreak and captured clock, adapted to PKF's value model.

**What it is not.**

- Not full-text search. Ranking, stemming and chunk retrieval are Core's `search` and `context` (Core r16 §§4.7,
  11.1). Level 1 has no predicate on body text.
- Not an expression language. Level 1 has no arithmetic, no functions and no regular expressions. Those are level 2
  (§7).
- Not an evaluator of `.base` files. A `.base` file is the host's ([Hosts §2](pkf-0.16-hosts.md)). Level 1
  compiles **to** a Bases filter (§6.2); reading a Base back into a query is not defined.

**Terms used in this part.**

| Term | Meaning |
|---|---|
| Snapshot | A fixed set of entries and their bytes that a query reads (§2.1) |
| Candidate | A note (or, on request, an asset) of the snapshot that the filter is evaluated on (§2.4) |
| Subject | What a predicate reads: a property's value or a file attribute (§3.3) |
| Operand | The constant a predicate compares the subject with (§3.4) |
| Query kind | The kind a value is compared as: boolean, number, date, datetime, text, link, list (§3.5) |
| Missing, null | A property that is absent from the header; a property that is present with the null value |
| Captured instant | The one current time a query uses, taken once (§2.2) |
| Query zone, vault zone | The IANA time zone for "today" and "now"; the vault's manifest `timezone`, used for stored floating values (§2.3) |
| Evaluator | The program that runs a query: Core, the `pkf` script, the A5 service |

## 2. Snapshot and execution context

### 2.1 The snapshot

Every query is evaluated against **one snapshot**, and every candidate, every link target and every type note is
read from it. Nothing that changes during evaluation can change the result.

| Level | The snapshot is | Its identifier |
|---|---|---|
| A1 (`pkf` script) | The files as the script read them, once | The `pkf-tree/2` hash ([Storage §3](pkf-0.16-storage.md)) of the entries read |
| A2–A4 (Core) | A Core snapshot (Core r16 §§4.7, 11.1) | Its token and watermark |
| A5 (objects form) | One head ([Storage §5.3](pkf-0.16-storage.md)) | The manifest's tree hash |

A query MAY name a snapshot in `snapshot`; otherwise the evaluator takes one at the start. An evaluator that runs
the query against an index (SQL, §6.1) MUST evaluate against index rows equal to those a rebuild from that snapshot
would give: Core's freshness watermark (Core r16 §4.7) or Storage's rebuild rule ([Storage §5.8](pkf-0.16-storage.md)).

### 2.2 The captured instant

The evaluator **captures the current instant once**, before evaluating any candidate, as a UTC instant with
millisecond precision. `today`, `now` and every relative operand (§3.4) use that instant, for every candidate and
every page of the query (§5.1). A caller cannot supply the instant in the query object. (The kit's runner supplies it
through its runner protocol, so vectors are reproducible; §8.2.)

### 2.3 Time zones

Two zones take part, and they are kept apart on purpose: the stored meaning of a note must not depend on who asks,
while "today" must.

**The query zone** decides what `today` and `now`-relative calendar operands mean. It is resolved in this order:

1. the query's `timezone`;
2. the vault manifest's `timezone` ([Files §4](pkf-0.16-files.md));
3. `UTC`.

The value MUST be an IANA time zone identifier (`Europe/Budapest`, `America/New_York`, `UTC`). Numeric offsets
(`+01:00`) and ambient names (`local`) are invalid, because they cannot model daylight-saving changes. An invalid
or unknown identifier is `query-timezone-invalid` and the query is refused; an evaluator MUST NOT substitute
another zone. An evaluator never falls back to its machine's zone: the same query on a laptop and on the A5 service
gives the same answer. Interactive callers SHOULD send their current zone with every query that uses `today` or
`now`.

**The vault zone** is the manifest's `timezone`, or none. It resolves stored **floating** datetimes ([Types
§4.3](pkf-0.16-types.md): a `datetime` without a zone) to instants, and fixes the instant at which a `date` begins
for ordering (§4). The query's `timezone` never changes it. When a floating local time occurs twice (a
daylight-saving overlap), the earlier instant is used; when it does not occur (a gap), the clock time is moved
forward by the length of the gap (RFC 5545; Temporal's `compatible`). A vault with no `timezone` has no vault
zone: floating datetimes are compared as text (§3.5) and reported `query-floating-time`, and dates begin at
00:00 UTC for ordering.

The evaluator reports the zones it used and its time-zone database version (`tzdata`, such as `2026a`) in the
result (§5.2), because rule changes in that database can move a future instant.

**Example.** Vault zone `Europe/Budapest`. A caller in New York sends `"timezone": "America/New_York"` at
2026-12-10T03:00:00Z. The query zone's `today` is 2026-12-09. A stored floating `start: 2026-12-09T22:30` is the
instant 2026-12-09T21:30:00Z (Budapest is UTC+1 in December), whoever asks.

### 2.4 Candidates

The candidates are the snapshot's notes ([Files §5](pkf-0.16-files.md)), except:

| Excluded unless `include` lists | What |
|---|---|
| `config` | Notes under `plainkeep/` (type notes, the manifest, proposals) |
| `templates` | Notes in the templates folder ([Files §4](pkf-0.16-files.md)), which carry a `type` and would otherwise match type filters |
| `bundle-members` | Member notes of a bundle ([Types §8.1](pkf-0.16-types.md)) |
| `assets` | Files that are not notes ([Files §10](pkf-0.16-files.md)); every property of an asset is missing |

Files that are never notes (dot-folders, `ignore` globs, `.plainkeep/`) are never candidates. A **bundle** is one
candidate, at its main file's path, whose title is the bundle folder's name. A note whose header Files reads as
unreadable has no properties: every property is missing. A note whose header is disputed (`fence-disputed`) has the
properties Files' rule reads.

### 2.5 Which values a query reads

A predicate reads **persisted** values ([Types §5.1](pkf-0.16-types.md)) unless it says `"effective": true`. An
effective subject reads the effective value: in 0.16, that differs from the persisted value only for `status`,
whose display default ([Types §5.2](pkf-0.16-types.md)) fills an absent or null status. Computed inverses are not
subjects; a query names the forward property with `links_to` (§3.7). A result computed with any effective subject
is marked (§5.2), and §5.4 limits what it may drive.

## 3. The level-1 filter

### 3.1 The query object

```json
{
  "pkf_query": 1,
  "where": {"and": [
    {"field": "type", "eq": "task"},
    {"field": "status", "in": ["inbox", "active", "waiting"]},
    {"field": "due", "lte": {"today": 7}}
  ]},
  "order_by": [
    {"field": "due", "direction": "asc"},
    {"file": "title", "direction": "asc"}
  ],
  "select": ["status", "due"],
  "page": {"size": 20},
  "timezone": "Europe/Budapest"
}
```

| Member | Required | Meaning |
|---|---|---|
| `pkf_query` | yes | The query format version, `1` |
| `where` | no | The filter (§3.2). Absent means every candidate |
| `order_by` | no | Ordering terms (§4). Absent means path order only |
| `select` | no | Property names whose values each row returns (§5.2); at most 64 |
| `effective_values` | no | `true` to return the effective values of the selected keys as well. Default `false` |
| `include` | no | Any of `config`, `templates`, `bundle-members`, `assets` (§2.4) |
| `page` | no | `{"size": n, "cursor": c}`; `size` 1–1000, default 50; `cursor` from a previous page (§5.1) |
| `timezone` | no | The query zone (§2.3) |
| `snapshot` | no | A snapshot identifier (§2.1) |

A member not in this table is `query-invalid` (reason `unknown-member`), except members whose name starts with
`x-`, which carry a tool's own data and MUST NOT change the result. The names `where_cel`, `projections`,
`group_by`, `summaries` and `views` are reserved for level 2 (§7) and are `query-level-unsupported` at level 1.

**The query digest** is the lowercase hex SHA-256 of the query object without `page.cursor`, serialised as
canonical JSON ([Files App. C1](pkf-0.16-files.md): keys sorted by UTF-16 code units, no whitespace, numbers in
their source spelling). Cursors (§5.1) and results (§5.2) carry it.

### 3.2 Filter grammar

A filter is one of these JSON objects:

```
filter      = all-of / any-of / none-of / predicate
all-of      = {"and": [filter, ...]}         ; true when every filter is true; [] is true
any-of      = {"or":  [filter, ...]}         ; true when some filter is true;  [] is false
none-of     = {"not": filter}                ; true when the filter is false
predicate   = subject-predicate / whole-note-predicate
subject-predicate   = {subject, ["effective": true,] operator: operand}
whole-note-predicate = {"has_tag": text} / {"in_folder": text}
                     / {"links_to": target} / {"linked_from": {"from": target [, "field": name]}}
subject     = "field": property-name / "file": file-attribute
```

A predicate object has exactly one subject member (`field` or `file`) and exactly one operator member, or exactly
one whole-note member; `effective` is allowed only with `field`. Anything else is `query-invalid` (reason
`bad-predicate`). Logic is two-valued: every predicate is true or false for every candidate (§3.8), so `not` is
plain negation and `and`/`or` are plain conjunction and disjunction. Evaluation order has no effect on the result.

### 3.3 Subjects

| Subject | Reads |
|---|---|
| `"field": "<key>"` | The header property `<key>` (case matters, as in [Files §6.1](pkf-0.16-files.md)): persisted, or effective with `"effective": true` |
| `"file": "path"` | The vault-relative path, `/`-separated |
| `"file": "name"` | The last path component, with its extension |
| `"file": "title"` | The note's title ([Files §5](pkf-0.16-files.md)): the file name without `.md`; a bundle's folder name |
| `"file": "folder"` | The path of the containing folder; `""` at the vault root |
| `"file": "ext"` | The extension after the last `.` of the name, without the dot; `""` if none |

File attributes are text. For comparison (not for the ordering tiebreak, §4) a file attribute and its operand are
both normalised to NFC first, because some file systems store decomposed names that a person cannot tell from
composed ones. Comparison is then exact and case-sensitive.

An inverse name ([Types §5.4](pkf-0.16-types.md)) is not a property: `{"field": "children", …}` reads a stored key
called `children`, if one exists (`inverse-shadowed` in Types), never the computed inverse. Query the forward
property with `links_to`.

### 3.4 Operands

| Operand | JSON | Query kind |
|---|---|---|
| Text | a JSON string | text |
| Number | a JSON number, read **exactly** from its text as a decimal (never through a binary float); or `{"number": "<decimal>"}` with any number spelling of the Files value model ([Files §6.1](pkf-0.16-files.md)) | number |
| Boolean | `true`, `false` | boolean |
| Date | `{"date": "2026-12-10"}`, the `date` form of [Types §4.3](pkf-0.16-types.md) | date |
| Datetime | `{"datetime": "2026-12-10T09:00:00Z"}`, the `datetime` form of Types §4.3. A floating literal is resolved in the vault zone; with no vault zone it is `query-invalid` (reason `floating-operand`) | datetime |
| Today | `{"today": n}` with an integer *n*: the query zone's current date plus *n* days. Or `{"today": {"years": y, "months": m, "days": d}}`: add *y* years, then *m* months, then *d* days, each an integer, any of them omitted as 0. A month step that lands past a month's end clamps to its last day; February 29 plus one year is February 28 | date |
| Now | `{"now": "<duration>"}`: the captured instant plus a signed duration `[+-]P[nD][T[nH][nM][nS]]` with integers, at least one part, a day being exactly 86,400 seconds. `{"now": "P0D"}` is the captured instant | datetime |
| List | a JSON array of the scalar operands above (for `eq`, `ne`, `in`, `contains_all`, `contains_any`) | list |
| Target | `{"path": "<vault-relative path>"}` or `{"id": "pk_…"}` (for `links_to`, `linked_from`) | — |

`null` is never an operand (`query-invalid`, reason `null-operand`): use `exists` or `empty`. A target is resolved
once, against the snapshot, before any candidate is evaluated: a path MUST name an existing entry exactly (after
NFC normalisation of both sides); an id MUST name exactly one record ([Files §12](pkf-0.16-files.md)). A target
that names nothing, or an id that is contested, is `query-target-missing` and the query is refused. A path to a
bundle's main file, or a bundle's id, names the bundle.

### 3.5 Query kinds: how a value is typed

Each subject value has one **query kind**, decided per candidate:

1. Absent → **missing**. Null → **null**. A value outside the Files value model (`unsupported-value`) →
   **unsupported**.
2. If the property name has an entry in the vault's vocabulary ([Types §4.4](pkf-0.16-types.md)) and the value is
   valid for that datatype, the datatype decides:

   | Datatype | Query kind |
   |---|---|
   | `number` | number (a quoted non-portable number is a number, read exactly) |
   | `boolean` | boolean |
   | `date` | date |
   | `datetime` | datetime; a floating value with no vault zone is text (`query-floating-time`) |
   | `text`, `url`, `email`, `enum` | the value-model kind (text, or the number or boolean a `text` property holds) |
   | `link`, `file` | link |
   | `list`, `set`, `links` | list; items are text (`list`, `set`) or links (`links`); a `set` compares as a set |

3. A value that fails its declared datatype keeps its value-model kind (text stays text, a number stays a number),
   so a `2026-02-30` in a `date` property is text.
4. Without a vocabulary entry (no `types`, an undeclared property, or a `vocabulary-conflict`), the value-model kind
   decides: boolean, number, text or list. A text that looks like a date stays text (the Files value model reads
   dates as text). Core keys: `created` and `updated` are a date or a datetime when their text is a valid literal
   of that form, otherwise text; `tags` and `aliases` are lists (a single text value is a one-item list); every
   other core key is text.

A link value's text is its stored spelling (`[[Kitchen renovation]]`). Which note it reaches is read only by
`links_to` and `linked_from`, through `target` ([Files §9.3](pkf-0.16-files.md)).

### 3.6 Comparison rules

Two values are **comparable** when they have the same query kind, or after the literal rule below. Then:

| Kind | Equal when | Ordered by |
|---|---|---|
| boolean | same value | `false` < `true` (ordering operators do not apply; §3.7) |
| number | same exact decimal: `2` = `2.0` = `+2`, `017` = `17`, `1e3` = `1000`, `0x1F` = `31` | numeric value, exactly |
| date | same calendar date | chronologically |
| datetime | same instant (zones resolved; precision to the nanosecond) | by instant |
| text | same code points, exactly: no case folding, no normalisation, no trimming | Unicode code point order (the same as UTF-8 byte order; not UTF-16 unit order) |
| link | same stored spelling, as text | as text |
| list | same length and pairwise equal items in order; for a `set`, the same items in any order | not ordered (§3.7) |

**The literal rule.** When one side is a date (datetime) and the other is text that is a valid literal of that form
([Types §4.3](pkf-0.16-types.md)), the text is read as a date (datetime). It applies to subjects and operands
alike, so `{"field": "due", "lte": "2026-12-10"}` works on a typed `date` property, and
`{"field": "due", "lte": {"today": 0}}` works in a vault without types on `due: 2026-12-10`. A floating datetime
literal in text is read in the vault zone; with no vault zone the rule does not apply. No other coercion exists:
`"3"` and `3` are incomparable, and a date and a datetime are incomparable.

**Incomparable values** make every operator false except `exists` and `empty`, which do not compare. The evaluator
reports `query-kind-mismatch` (info) once per predicate, aggregated over candidates (§5.3), so a person can see that
a filter skipped notes whose values had another kind.

### 3.7 Operators

| Operator | Subject kinds | Operand | True when |
|---|---|---|---|
| `eq` | any but missing, null, unsupported | scalar or list | the values are comparable and equal |
| `ne` | any but missing, null, unsupported | scalar or list | the values are comparable and not equal |
| `lt`, `lte`, `gt`, `gte` | number, date, datetime, text, link | scalar | comparable and ordered as named |
| `in` | a scalar kind | non-empty list of scalars | `eq` holds for some element |
| `contains` | text | text | the operand is a substring (code points, case-sensitive) |
| `contains` | list | scalar | `eq` holds for some item |
| `contains_all` | text, list | non-empty list | `contains` holds for every element |
| `contains_any` | text, list | non-empty list | `contains` holds for some element |
| `starts_with`, `ends_with` | text, link | text | prefix, suffix (code points, case-sensitive) |
| `exists` | any | `true` / `false` | `true`: the key is present, null included. `false`: the key is absent |
| `empty` | any | `true` / `false` | `true`: missing, null, `""` or `[]`. `false`: anything else (as [Types §4.5](pkf-0.16-types.md)'s `required`) |
| `links_to` | link, list of links (`field`) | target | some link occurrence in the property's value has a resolved `target` equal to the target |
| `links_to` | (whole note) | target | some link occurrence anywhere in the note (header or body, any occurrence kind of [Files §9.1](pkf-0.16-files.md)) has a resolved `target` equal to the target |
| `linked_from` | (whole note) | `{"from": target, "field": name}` | the candidate is the resolved `target` of some link occurrence in `from` (in its property `field`, or anywhere in it when `field` is absent) |
| `has_tag` | (whole note) | text | the header's `tags` has an item whose tag key equals the operand's, or starts with the operand's tag key followed by `/` (`work` matches `work` and `work/clients`) |
| `in_folder` | (whole note) | text, a folder path without leading or trailing `/` | the candidate's path, in NFC, starts with the operand, in NFC, followed by `/` (any depth). `""` matches every candidate |

- `links_to` and `linked_from` use `target` ([Files §9.3](pkf-0.16-files.md)), never `navigate`: an ambiguous or
  missing link matches nothing. A link to a bundle's main file reaches the bundle. They read stored links, so they
  work in a vault without `types` and are unaffected by inverse holds ([Types §5.5](pkf-0.16-types.md)).
- A **tag key** is the tag text with one leading `#` removed, normalised to NFC, then mapped by Unicode 16.0 full
  default case folding (`Straße`, `STRASSE` and `strasse` have one key). Only text items count. Inline body tags are
  not read at level 1.
- An operator applied to a kind its row does not list is false (incomparable, §3.6).

### 3.8 Missing and null

Every operator except `exists` and `empty` is **false** when its subject is missing or null. In particular `ne` is
false for a missing or null value, so `{"not": {"field": "status", "eq": "done"}}` and
`{"field": "status", "ne": "done"}` differ.

Four notes and six predicates:

| Note | Header | `eq: "done"` | `ne: "done"` | `not eq "done"` | `exists: true` | `empty: true` | `empty: false` |
|---|---|---|---|---|---|---|---|
| `a.md` | `status: done` | ✓ | | | ✓ | | ✓ |
| `b.md` | `status:` (null) | | | ✓ | ✓ | ✓ | |
| `c.md` | no `status` | | | ✓ | | ✓ | |
| `d.md` | `status: ""` | | ✓ | ✓ | ✓ | ✓ | |

With `"effective": true` and a type whose first applicable status is `draft`, `b.md` and `c.md` read `draft`
(display default), so `{"field": "status", "effective": true, "eq": "draft"}` selects them; the result is marked
effective (§5.4).

### 3.9 Limits

An evaluator MUST accept every query within these limits and MAY accept larger ones, stating its limits in its
claim (§8.1). A query beyond the evaluator's limits is `query-limit`.

| Limit | Minimum supported |
|---|---|
| Filter nesting depth | 32 |
| Predicates in one query | 256 |
| Elements in one list operand | 1,000 |
| Ordering terms | 8 |
| `select` keys | 64 |
| Page size | 1,000 |

### 3.10 Examples

**Tasks of one project**, in a vault whose task type declares `"project: link(project)"`:

```json
{"pkf_query": 1,
 "where": {"and": [{"field": "type", "eq": "task"},
                   {"field": "project", "links_to": {"path": "Projects/Kitchen renovation.md"}}]},
 "order_by": [{"field": "status", "direction": "asc"}]}
```

**An organisation's runbooks for one client**, in a Git repository wiki ([Types §10.3](pkf-0.16-types.md)):

```json
{"pkf_query": 1,
 "where": {"and": [{"field": "type", "eq": "note"},
                   {"field": "kind", "eq": "runbook"},
                   {"in_folder": "Clients/Acme"},
                   {"not": {"has_tag": "archive"}}]},
 "order_by": [{"field": "updated", "direction": "desc"}]}
```

**The members of a reading list** (a collection, [Types §8.2](pkf-0.16-types.md)), in path order, not list order:

```json
{"pkf_query": 1,
 "where": {"linked_from": {"from": {"path": "Lists/Reading list.md"}, "field": "items"}}}
```

**Changed in the last two days**, by a stored `updated` datetime:

```json
{"pkf_query": 1, "where": {"field": "updated", "gte": {"now": "-P2D"}}, "timezone": "Europe/Budapest"}
```

## 4. Ordering

`order_by` is a list of terms, each `{"field": "<key>" | "file": "<attribute>", "direction": "asc" | "desc"}`,
optionally with `"effective": true` (with `field`) and `"nulls": "first" | "last"`. Terms are applied in order; the
first term that tells two candidates apart decides.

**Every pair of values has a defined order**, so a result's order never depends on the tool, the platform or a
locale. In ascending order, values sort first by rank, then within the rank:

| Rank | Query kind | Order within the rank |
|---|---|---|
| 1 | boolean | `false` before `true` |
| 2 | number | by exact decimal value; `2` and `2.0` are equal |
| 3 | date and datetime | by instant. A date is the instant its day begins in the vault zone (at 00:00 UTC with no vault zone). A date and a datetime at the same instant are equal |
| 4 | text and link | by code point (link: its stored spelling) |
| 5 | list | by number of items; lists of equal length are equal |
| 6 | unsupported | all equal |
| 7 | null and missing | all equal |

- `"direction": "desc"` reverses the whole order for its term, ranks included, so null and missing come last in
  ascending order and first in descending order.
- `"nulls": "last"` or `"nulls": "first"` places rank 7 at that end for that term, whatever the direction.
- Values are typed per candidate by §3.5. A file attribute is text, in NFC (§3.3).
- **The final tiebreak** is the candidate's path, ascending, by code point of the stored path, whatever the terms'
  directions. Paths are unique, so the order is total, and a page boundary always falls between the same two
  candidates for the same snapshot, instant and zones.

Code point order is not the order of a JavaScript `<` on strings (UTF-16 units) nor of a locale collation. An
evaluator MUST compare by code point (or by UTF-8 bytes, which is the same order).

## 5. Pagination and results

### 5.1 Pages and cursors

The full result is the filtered candidates in the order of §4. A **page** is the next `page.size` rows of it. The
first page has no cursor; each page returns `next`, a cursor for the page after it, or `null` at the end. Pages
concatenated in order are exactly the full result.

A **cursor** is an opaque string issued by the evaluator. It MUST bind the query digest (§3.1), the snapshot
identifier, the captured instant, the query zone, the vault zone and the position after the last row returned (its
ordering values and path). A continuation evaluates the same query against **the same snapshot with the same
instant and zones** and returns the rows after that position, so a page boundary never repeats or skips a row,
even if the vault changed in between. An evaluator SHOULD protect cursors against tampering (for example with a
MAC); a cursor it did not issue, or used with a different query digest, is `query-cursor-mismatch`.

When the snapshot a cursor names can no longer be read, the continuation is `query-cursor-expired`, and the caller
starts again from the first page. How long a snapshot stays readable is the evaluator's policy (Core r16 §4.7); an
evaluator SHOULD keep it for at least 10 minutes after the last page it issued for it.

### 5.2 The result

A query returns the result envelope of [Operations §9](pkf-0.16-operations.md) without `outcome`, which belongs to
writes:

```json
{
  "valid": true,
  "result": {
    "rows": [
      {"path": "Tasks/Call plumber.md", "title": "Call plumber", "id": "pk_7kq2m4xa3bcd5efg6hij",
       "type": "task", "values": {"status": "active", "due": "2026-12-12"}},
      {"path": "Tasks/Order tiles.md", "title": "Order tiles", "id": null,
       "type": "task", "values": {"status": "inbox", "due": "2026-12-15"}}
    ],
    "page": {"size": 20, "next": null},
    "meta": {
      "total": 2,
      "query": "3f6c…",
      "snapshot": "tree:9b1e…",
      "instant": "2026-12-10T08:15:02.418Z",
      "timezone": "Europe/Budapest",
      "vault_timezone": "Europe/Budapest",
      "tzdata": "2026a",
      "effective": false
    }
  },
  "diagnostics": []
}
```

| Member | Meaning |
|---|---|
| `rows[].path` | The candidate's path (a bundle's main file path) |
| `rows[].title` | Its title (§3.3) |
| `rows[].id` | Its persisted `id` when it is a recognised PKF id ([Files §12](pkf-0.16-files.md)), else `null` |
| `rows[].type` | Its persisted `type` when it is text, else `null` |
| `rows[].bundle` | The bundle folder's path, only for a bundle |
| `rows[].values` | Each selected key's persisted value in the JSON shape of [Files App. R](pkf-0.16-files.md) (numbers as `{"n": "12.5"}`, unsupported values as `{"$unsupported": …}`); a missing key is omitted, a null value is `null` |
| `rows[].effective` | With `effective_values`: each selected key's effective value ([Types §5.1](pkf-0.16-types.md)) |
| `page.next` | The cursor for the next page, or `null` |
| `meta.total` | The number of rows of the full result |
| `meta.query`, `meta.snapshot` | The query digest and the snapshot identifier |
| `meta.instant` | The captured instant, UTC, milliseconds |
| `meta.timezone`, `meta.vault_timezone`, `meta.tzdata` | The query zone, the vault zone (or `null`) and the time-zone database version |
| `meta.effective` | `true` when any predicate or ordering term read an effective value |

`valid` is `false` when the query was refused; `result` is then `null` and `diagnostics` holds the reason.

### 5.3 Diagnostics in results

A refusal (`query-invalid`, `query-timezone-invalid`, `query-target-missing`, `query-limit`,
`query-level-unsupported`, `query-cursor-*`) aborts before any candidate is evaluated. Its diagnostic names the
offending member with a JSON Pointer (RFC 6901) into the query (`/where/and/2/lte`).

Per-candidate reports (`query-kind-mismatch`, `query-floating-time`) never exclude more than the predicate
already did and never abort. They are aggregated: one diagnostic per code and query location, with `count` and up
to 10 sample paths in path order. A distinct code or location is never merged away.

### 5.4 Queries and effects

A query result is a read. It authorizes nothing: a write derived from it goes through Operations' three checks,
with every target re-resolved at commit ([Operations §5](pkf-0.16-operations.md)); a snapshot cannot authorize a
mutation by itself (Core r16 §4.7).

**A displayed default never activates behaviour** ([Types §5.1](pkf-0.16-types.md)). A result whose
`meta.effective` is `true` MUST NOT be used as the selection of an operation with effects: a plan, a batch edit, a
job, a notification or a provider call. An evaluator or Operations implementation that receives such a selection
refuses it with `query-effective-in-effect`. Effective queries are for display.

## 6. Compilation targets

A level-1 query can be compiled into another system's query language. Each compiler returns the compiled text and
a **fidelity report**: for the query as a whole and for each predicate and ordering term (by JSON Pointer), one of:

| Fidelity | Meaning |
|---|---|
| `exact` | The target returns the same rows in the same order as level-1 evaluation on the same snapshot, instant and zones |
| `exact+residual` | The target returns a superset or a coarser order, and the evaluator finishes with the residual check the report names |
| `approximate` | The target may return other rows or another order; the report says how |
| `none` | The target has no equivalent. The compiler refuses (`query-compile-unsupported`), or, when the caller allows dropping, omits the predicate and reports it |

The query's fidelity is the weakest of its parts. Any compiled result used where exactness matters (a plan's
selection, a test, the A5 service answering an API call) MUST be `exact` or `exact+residual`. A compiler reports
`query-compile-approximate` when the result is weaker than `exact+residual`.

### 6.1 SQL

The SQL target is what the A5 service and any database-backed evaluator run. It reads Storage's published database
schema `pkf-store/1` ([Storage App. S](pkf-0.16-storage.md)) and three derived tables this part defines.

**What this target reads from `pkf-store/1`.**

| Table | Columns used |
|---|---|
| `entries` | `path`, `kind`, `parent`, `name`, `role` (`dir`, `note`, `asset`, `config`, `ignored`) |
| `notes` | `path`, `title`, `id`, `type`, `header_state` |
| `note_props` | `path`, `prop`, `kind` (`null`, `bool`, `number`, `text`, `list`, `unsupported`), `v_text`, `v_bool`, `v_exact`, `v_num_key`, `items`. A missing property has no row; a null value has `kind = 'null'` |
| `note_items` | `path`, `prop`, `item_pos`, `kind`, `v_text`, `v_bool`, `v_exact`, `v_num_key` |
| `links` | `source`, `occ`, `form`, `target_status`, `target_path`, `target_id` |

Numbers are compared and ordered by `v_num_key` (Storage App. S.3), a 51-digit text key whose byte order is the
exact numeric order. `v_num` is a binary64 value that may round and is never used. `v_num_key` is `NULL` beyond 40
significant digits (or an adjusted exponent beyond ±999,999,999); for those values the evaluator compares
`v_exact` with an exact decimal function `pkf_dec_cmp(a, b)` (−1, 0, 1) that it registers (SQLite: an
application-defined function; PostgreSQL: `a::numeric` where the exponent fits), or reports `exact+residual` and
re-checks those rows in the engine.

**The derived tables `pkf-query/1`.** An evaluator creates these beside `pkf-store/1`, in the same database. They are
an index: dropping them and rebuilding from `pkf-store/1`, the vocabulary ([Types §4.4](pkf-0.16-types.md)), the
active type notes, the bundles ([Types §8.1](pkf-0.16-types.md)) and the vault zone MUST give the same rows, and a
change to any of those inputs MUST rebuild the rows that depend on it. They add only what `pkf-store/1` does not
hold: candidate roles and NFC file attributes, query kinds (which need the vocabulary and the vault zone), the
effective view, tag keys, and the header property each header link occurrence belongs to.

```sql
CREATE TABLE query_files (
  path       TEXT NOT NULL PRIMARY KEY,   -- entries.path, stored spelling
  nfc_path   TEXT NOT NULL,               -- NFC of path
  name       TEXT NOT NULL,               -- NFC of entries.name
  title      TEXT NOT NULL,               -- NFC; notes.title, or a bundle's folder name
  folder     TEXT NOT NULL,               -- NFC of entries.parent; '' at the root
  ext        TEXT NOT NULL,               -- NFC
  role       TEXT NOT NULL CHECK (role IN ('note', 'config', 'template', 'bundle', 'bundle-member', 'asset')),
  bundle     TEXT                         -- the bundle folder, for 'bundle' (the main file) and 'bundle-member'
);

CREATE TABLE query_values (
  path       TEXT    NOT NULL,            -- query_files.path
  view       TEXT    NOT NULL CHECK (view IN ('persisted', 'effective')),
  prop       TEXT    NOT NULL,            -- note_props.prop
  item_pos   INTEGER NOT NULL,            -- -1: the value itself; 0, 1, ...: list items (note_items.item_pos)
  qkind      TEXT    NOT NULL CHECK (qkind IN
               ('null', 'bool', 'number', 'date', 'datetime', 'text', 'link', 'list', 'unsupported')),
  v_bool     INTEGER,                     -- bool: 0 or 1
  v_exact    TEXT,                        -- number: exact decimal text (copied from pkf-store/1)
  v_num_key  TEXT,                        -- number: Storage App. S.3 key, NULL beyond 40 digits
  v_text     TEXT,                        -- text, link spelling, or the text of a date or datetime
  d          TEXT,                        -- 'YYYY-MM-DD' when qkind is date, or text that is a valid date literal
  dt         TEXT,                        -- 'YYYY-MM-DDTHH:MM:SS.fffffffffZ' when qkind is datetime, or text that
                                          -- is a valid datetime literal resolvable in the vault zone
  sort_at    TEXT,                        -- rank-3 ordering instant: dt, or the start of day d in the vault zone (UTC if none)
  items      INTEGER,                     -- list: the number of items
  tag_key    TEXT,                        -- prop 'tags', a text value or item: the tag key of §3.7
  PRIMARY KEY (path, view, prop, item_pos)
);

CREATE TABLE query_link_props (
  source     TEXT    NOT NULL,            -- links.source
  occ        INTEGER NOT NULL,            -- links.occ, for form = 'header'
  prop       TEXT    NOT NULL,            -- the header property whose value holds the occurrence
  item_pos   INTEGER NOT NULL,            -- -1 for a whole value, else the list item
  PRIMARY KEY (source, occ)
);
```

Rows with `view = 'persisted'` mirror `note_props` (`item_pos = -1`) and `note_items` one for one, with the query
kind of §3.5 in `qkind` and the typed columns filled. A missing property has no row. Rows with `view = 'effective'`
exist only where the effective value differs from the persisted one (in 0.16, an absent or null `status` with a
display default). `query_link_props` maps each header link occurrence (Files' whole-value rule) to its property,
because `links` records the occurrence but not the key. The fixed-width instant text sorts lexicographically in
chronological order for years 0001–9999, so no SQL date function is needed.

**Candidates** are `query_files` rows with `role IN ('note', 'bundle')`, plus the roles `include` adds (`config`,
`template`, `bundle-member`, `asset`). `query_files` has no row for an `entries` row with role `dir` or `ignored`.

**Compilation rules.** `f` is the candidate's `query_files` row. `v` is the `query_values` row for `f.path`, the
subject's property and `item_pos = -1`, in the persisted view; an effective subject reads the effective row when one
exists, else the persisted row. Each predicate is an `EXISTS` (or `NOT EXISTS`) subquery on `query_values`, so a
missing row gives `FALSE`, never `NULL`. `:x` is a bound parameter; the compiler binds NFC text only where §3.3 says
so, and the S.3 key of a number operand as `:k`.

| Predicate | Condition on `v` (SQLite dialect) | Fidelity |
|---|---|---|
| `eq` text | `v.qkind = 'text' AND v.v_text = :s` | exact |
| `eq`, `lt`… number | `v.qkind = 'number' AND v.v_num_key <op> :k` (both keys non-null; otherwise `pkf_dec_cmp(v.v_exact, :n) <op> 0`) | exact (`exact+residual` without `pkf_dec_cmp`) |
| `eq` boolean | `v.qkind = 'bool' AND v.v_bool = :b` | exact |
| `eq`, `lt`… date | `v.qkind IN ('date', 'text') AND v.d IS NOT NULL AND v.d <op> :d` | exact |
| `eq`, `lt`… datetime | `v.qkind IN ('datetime', 'text') AND v.dt IS NOT NULL AND v.dt <op> :dt` | exact |
| `lt`… text | `v.qkind IN ('text', 'link') AND v.v_text <op> :s` | exact |
| `ne` | the `eq` form with `=` replaced by `<>`, keeping the kind test | exact |
| `in` | the `eq` form for each element, joined by `OR` | exact |
| `contains` text | `v.qkind = 'text' AND instr(v.v_text, :s) > 0` | exact |
| `contains` list | `v.qkind = 'list'` and `EXISTS` an item row (`item_pos >= 0`) of the same property meeting the `eq` form | exact |
| `starts_with` | `v.qkind IN ('text', 'link') AND substr(v.v_text, 1, length(:s)) = :s` | exact |
| `ends_with` | `v.qkind IN ('text', 'link') AND substr(v.v_text, -length(:s)) = :s` | exact |
| `exists` | `EXISTS` the row | exact |
| `empty: true` | `NOT EXISTS` the row, or `v.qkind = 'null'`, or `v.qkind = 'text' AND v.v_text = ''`, or `v.qkind = 'list' AND v.items = 0` | exact |
| `links_to` (field) | `EXISTS (SELECT 1 FROM links l JOIN query_link_props p ON p.source = l.source AND p.occ = l.occ WHERE l.source = f.path AND p.prop = :prop AND l.target_status = 'resolved' AND l.target_path = :target)` | exact |
| `links_to` (note) | `EXISTS (SELECT 1 FROM links l WHERE l.source = f.path AND l.target_status = 'resolved' AND l.target_path = :target)` | exact |
| `linked_from` | `f.path IN (SELECT l.target_path FROM links l [JOIN query_link_props p ON p.source = l.source AND p.occ = l.occ] WHERE l.source = :from AND l.target_status = 'resolved' [AND p.prop = :prop])` | exact |
| `has_tag` | `EXISTS (SELECT 1 FROM query_values t WHERE t.path = f.path AND t.view = 'persisted' AND t.prop = 'tags' AND (t.tag_key = :t OR substr(t.tag_key, 1, length(:t) + 1) = :t \|\| '/'))` | exact |
| `in_folder` | `substr(f.nfc_path, 1, length(:p) + 1) = :p \|\| '/'` | exact |
| `file` subjects | the text forms on `f.nfc_path`, `f.name`, `f.title`, `f.folder`, `f.ext` | exact |
| `and`, `or`, `not` | `AND`, `OR`, `NOT (…)`; exact because every compiled predicate is `TRUE` or `FALSE` | exact |

A `links_to` target given as an id is resolved to its path before compiling (§3.4), so the SQL compares
`target_path`; a bundle target compares the main file's path. A text operand is compiled by its kind, text, but
when it is a valid date (datetime) literal the compiler also emits the date (datetime) form restricted to
`v.qkind = 'date'` (`'datetime'`), joined by `OR`: the literal rule of §3.6. A date or datetime operand against a
subject of the other kind compiles to `FALSE`.

**Ordering** compiles each term to a rank expression and the value columns, then the path:

```sql
ORDER BY
  CASE o1.qkind WHEN 'bool' THEN 1 WHEN 'number' THEN 2 WHEN 'date' THEN 3 WHEN 'datetime' THEN 3
                WHEN 'text' THEN 4 WHEN 'link' THEN 4 WHEN 'list' THEN 5 WHEN 'unsupported' THEN 6
                ELSE 7 END ASC,          -- a missing row (NULL qkind) and 'null' are rank 7
  o1.v_bool ASC, o1.v_num_key ASC, o1.sort_at ASC, o1.v_text ASC, o1.items ASC,
  f.path ASC
```

where `o1` is a `LEFT JOIN` of `query_values` for the term's property at `item_pos = -1`. Within one rank only one
value column is non-null, so the column list orders each rank correctly; `v_text` is `NULL` for unsupported values,
which rank 6 treats as equal. `desc` reverses every expression of the term; `nulls` replaces the rank 7 constant
with 0 (`first`) or 8 (`last`) after the direction is applied. A term over numbers whose `v_num_key` is `NULL` is
ordered by `pkf_dec_cmp` in the engine (`exact+residual`). Pagination compiles to a keyset condition on the same
expressions (rows strictly after the cursor's position), never to `OFFSET`, so a page is stable for a snapshot.

**Dialects.** The SQL is the portable subset `pkf-store/1` itself uses, written here in the SQLite 3.35+ spelling,
whose default `BINARY` collation compares UTF-8 bytes, which is code point order. PostgreSQL MUST run in a database
with the `C` collation, as [Storage App. S.1](pkf-0.16-storage.md) requires, so bytes are code points; there,
`instr(a, b)` becomes `strpos(a, b)` and `substr(x, -n)` becomes `right(x, n)`. Any other dialect MUST give code
point order and exact decimals to claim `exact`.

**Example.** The query of §3.1 compiles to (SQLite, parameters inlined for reading):

```sql
SELECT f.path
FROM query_files f
LEFT JOIN query_values o1
  ON o1.path = f.path AND o1.view = 'persisted' AND o1.prop = 'due' AND o1.item_pos = -1
WHERE f.role IN ('note', 'bundle')
  AND EXISTS (SELECT 1 FROM query_values v WHERE v.path = f.path AND v.view = 'persisted'
              AND v.prop = 'type' AND v.item_pos = -1 AND v.qkind = 'text' AND v.v_text = 'task')
  AND EXISTS (SELECT 1 FROM query_values v WHERE v.path = f.path AND v.view = 'persisted'
              AND v.prop = 'status' AND v.item_pos = -1 AND v.qkind = 'text'
              AND (v.v_text = 'inbox' OR v.v_text = 'active' OR v.v_text = 'waiting'))
  AND EXISTS (SELECT 1 FROM query_values v WHERE v.path = f.path AND v.view = 'persisted'
              AND v.prop = 'due' AND v.item_pos = -1 AND v.qkind IN ('date', 'text')
              AND v.d IS NOT NULL AND v.d <= '2026-12-17')
ORDER BY
  CASE o1.qkind WHEN 'bool' THEN 1 WHEN 'number' THEN 2 WHEN 'date' THEN 3 WHEN 'datetime' THEN 3
                WHEN 'text' THEN 4 WHEN 'link' THEN 4 WHEN 'list' THEN 5 WHEN 'unsupported' THEN 6
                ELSE 7 END,
  o1.v_bool, o1.v_num_key, o1.sort_at, o1.v_text, o1.items,
  f.title,
  f.path
LIMIT 20;
```

(`{"today": 7}` became `'2026-12-17'` from the captured instant 2026-12-10 in `Europe/Budapest`; the second term
orders by title, a file attribute, which is always text; fidelity `exact`.)

### 6.2 Obsidian Bases

The Bases target writes the `filters` of a `.base` file (or a ` ```base ` block) so that a person sees in
Obsidian roughly what a level-1 query selects. It is used by the `interop` module (Core r16 §6.6) to generate a Base
per type, and by any tool that offers "open this query in Obsidian". It is written only with the person's consent,
like every mirror. PKF never reads a Base back. The syntax is Obsidian's ([Obsidian Help: Bases
syntax](https://help.obsidian.md/bases/syntax), [Functions](https://help.obsidian.md/bases/functions), read on 10
Dec 2026): a filter is a string statement or an object with one of `and`, `or`, `not`, each a list.

**No compiled Base is exact.** Bases evaluates on the device, in the device's time zone, at render time, with
JavaScript numbers, Obsidian's link resolution (PKF's `navigate`, not `target`), and its own handling of empty
values. Every row below is `staged`: the intended fidelity, to be confirmed by an oracle run in Obsidian before a
claim lists `bases` ([Hosts §2](pkf-0.16-hosts.md)).

| Level 1 | Bases statement | Fidelity and why |
|---|---|---|
| `and`, `or` | `and:`, `or:` lists | exact |
| `not` | `not:` with one item | exact (with one item, "none of" and "not all of" agree) |
| candidates (§2.4) | `file.ext == "md"`, `!file.path.startsWith("plainkeep/")`, `!file.path.startsWith("<templates>/")` | exact; bundle members and bundles as one candidate: approximate |
| `eq` text, boolean | `status == "done"`, `flag == true` | exact |
| `eq`, `lt`… number | `priority == 3`, `priority > 2` | exact for portable numbers; approximate otherwise (JavaScript numbers) |
| `eq`, `lt`… date | `due <= date("2026-12-17")` | approximate: Bases converts in the device's time zone |
| `eq`, `lt`… datetime | `start >= date("2026-12-10 09:00:00")` | approximate: floating values read in the device's zone, not the vault zone |
| `{"today": n}` | `today() + "7d"` | approximate: the device's clock and zone at render time, not the captured instant |
| `{"now": d}` | `now() - "2d"` | approximate, as above |
| `ne` | `file.hasProperty("status") && !status.isEmpty() && status != "done"` | approximate: Bases' `!=` is true for an empty value; the guard is unmeasured for null |
| `in` | `["inbox", "active"].contains(status)` | exact for text |
| `contains` (text, list) | `title.contains("x")`, `tags.contains("x")` | exact |
| `contains_all`, `contains_any` | `.containsAll(…)`, `.containsAny(…)` | exact |
| `starts_with`, `ends_with` | `.startsWith(…)`, `.endsWith(…)` | exact |
| `exists` | `file.hasProperty("k")` | approximate: unmeasured for a key whose value is null |
| `empty` | `k.isEmpty()` (`!k.isEmpty()` for `false`) | approximate: unmeasured for missing keys |
| `links_to` (field) | `project == link("Projects/Kitchen renovation")`, or `projects.contains(link("…"))` for a list | approximate: Bases resolves like `navigate`, so an ambiguous bare link can match in Bases and never in PKF |
| `links_to` (note) | `file.hasLink("Projects/Kitchen renovation.md")` | approximate, as above |
| `linked_from` | — | **none**: no portable way to read another note's property list as resolved files |
| `has_tag` | `file.hasTag("sop")` | approximate: Bases also reads inline body tags (a superset) and matches nested tags as level 1 does |
| `in_folder` | `file.path.startsWith("Clients/Acme/")` | exact for paths stored in NFC |
| `file` subjects | `file.path`, `file.name`, `file.basename` (title), `file.folder`, `file.ext` | exact for notes; a bundle's title: approximate |
| `"effective": true` | — | **none**: Bases has no display default |
| `order_by` | the view's `sort` list (`property`, `direction`), then `file.path` | approximate: Bases does not use PKF's ranks or code point order |
| `page.size` | the view's `limit` | approximate: no cursor |

**Operators with no Bases equivalent:** `linked_from` and effective subjects. **Operators whose Bases form is
always approximate:** date and datetime comparisons and relative dates (time zone and clock), `ne`, `exists` and
`empty` (empty-value handling), `links_to` (resolution), `has_tag` (inline tags), and ordering.

**Example.** The query of §3.1, for a vault whose templates folder is `templates`:

```yaml
filters:
  and:
    - 'file.ext == "md"'
    - '!file.path.startsWith("plainkeep/")'
    - '!file.path.startsWith("templates/")'
    - 'type == "task"'
    - '["inbox", "active", "waiting"].contains(status)'
    - 'due <= today() + "7d"'
views:
  - type: table
    name: Due this week
    order:
      - file.name
      - status
      - due
    sort:
      - property: due
        direction: ASC
      - property: file.name
        direction: ASC
    limit: 20
```

Fidelity: `approximate` (`due` against `today()`: device clock and zone; ordering).

### 6.3 CEL

The CEL target writes an expression of mdbase's CEL profile in its query context (mdbase 0.3.0, chapter 10), for
the mdbase mirror ([Hosts §5](pkf-0.16-hosts.md)) and for level 2 (§7). Persisted subjects read `raw.<key>` (mdbase's
persisted namespace), guarded with `has()`, because selecting a missing key is a CEL error. mdbase captures the
instant once per query and resolves `today()` in the invocation time zone, as level 1 does.

| Level 1 | CEL | Fidelity |
|---|---|---|
| `and`, `or`, `not` | `&&`, `\|\|`, `!` | exact (every compiled predicate yields `true` or `false`, never an error, so CEL's error absorption does not apply) |
| `eq` text | `has(raw.k) && type(raw.k) == string && raw.k == "done"` | exact |
| `eq`, `lt`… number | `has(raw.k) && (type(raw.k) == int \|\| type(raw.k) == double) && raw.k < 3` | exact for portable numbers |
| `eq`, `lt`… date | `has(raw.k) && type(raw.k) == string && raw.k.matches("^[0-9]{4}-[0-9]{2}-[0-9]{2}$") && date(raw.k) <= today().addDays(7)` | exact (an invalid date is an evaluation error, which excludes the candidate, as level 1's false) |
| `eq`, `lt`… datetime | `timestamp(raw.k) >= now() - duration("48h")` | exact for zoned values; approximate for floating ones unless the mirror's schema gives the location a local date-time format and the collection the vault zone |
| `ne` | `has(raw.k) && raw.k != null && <kind test> && raw.k != "done"` | exact |
| `in` | `<kind test> && raw.k in ["inbox", "active"]` | exact |
| `contains` | `raw.k.contains("x")` (text), `"x" in raw.k` (list), with kind tests | exact |
| `contains_all`, `contains_any` | `["a","b"].all(x, x in raw.k)`, `….exists(…)` | exact |
| `starts_with`, `ends_with` | `raw.k.startsWith(…)`, `raw.k.endsWith(…)` | exact |
| `exists` | `has(raw.k)` | exact |
| `empty` | `!has(raw.k) \|\| raw.k == null \|\| raw.k == "" \|\| raw.k == []` | exact |
| `links_to`, `linked_from` | `file.hasLink(link("Projects/Kitchen renovation.md"))`; `asFile()` traversal | approximate: mdbase breaks ambiguous bare links by its own tiebreak ([Hosts §5](pkf-0.16-hosts.md)) |
| `has_tag` | `has(raw.tags) && raw.tags.exists(t, type(t) == string && (t.lower() == "sop" \|\| t.lower().startsWith("sop/")))` | approximate: `lower()` is case mapping, not case folding, and a leading `#` is not stripped |
| `in_folder`, `file` subjects | `file.path.startsWith("Clients/Acme/")` | exact for NFC paths |
| `"effective": true` (status) | `record.status` | approximate: the mirror's `read_defaults.status` is the first status, without kind scopes |
| `order_by` | the view's `order_by` | exact for the ranks both define; mdbase also ends with the path tiebreak |

## 7. Level 2 (reserved)

Level 2 is reserved for 0.16 and later. It will adopt mdbase's query profile where that costs PKF nothing:

- **CEL filters and projections** (`where_cel`, `projections`), the mdbase CEL profile unchanged, including its
  regex profile for `matches`;
- **selection expressions, grouping and summaries** (`select` objects, `group_by`, `summaries`);
- **body text predicates**;
- **view records**: saved queries as ordinary records (a `view` type whose records hold a level-1 or level-2 query
  and named views), so a saved view travels with the vault and an mdbase tool can read it.

The query-object members `where_cel`, `projections`, `group_by`, `summaries` and `views` are reserved; a level-1
evaluator refuses them with `query-level-unsupported`. The claim `query-2` is reserved. Entry conditions: a named
consumer (a saved view in the app, or the mdbase mirror), an oracle corpus run against a CEL implementation, and a
rule for which level-2 expressions compile to SQL. Until then, saved views belong to each host (Obsidian's `.base`
files, Tolaria's saved views), and no PKF implementation needs a Bases or CEL evaluator.

## 8. Claims and diagnostics

### 8.1 The claim `query-1`

An implementation that claims `query-1` (part "query 0.16") MUST evaluate every level-1 query of the vectors with
the same rows, the same order, the same `meta.total` and the same diagnostics: the grammar (§3.2), the typing and
comparison rules (§§3.5–3.6, using the vocabulary when it also claims `types`, and the value-model kinds otherwise),
missing and null (§3.8), the order (§4), cursors bound to a snapshot (§5.1), and the captured instant and zones
(§2). A claim names its limits above the minimums of §3.9.

Compilers are claimed separately, as limits of the claim, each with its fidelity:

```yaml
  - { claim: query-1, part: "query 0.16",
      limits: ["targets: sql=exact (sqlite, postgresql), bases=approximate, cel=approximate"] }
```

The kit's `pkf` script MAY implement `query-1` (Python's standard `zoneinfo` needs the system's IANA database;
where it is missing, the script accepts only `UTC` and reports `query-timezone-invalid` for any other zone).

### 8.2 Vectors

Vectors go to the kit's `vectors/query/`: a fixture vault (`vectors/query/vault/`, in both link styles, with a
manifest naming `Europe/Budapest`), queries, the captured instant each runs at (supplied by the runner), and the
expected rows, order, totals, pages and diagnostics. All are `staged` until an implementation runs them. They cover:

- each operator on each query kind, and on missing, null, `""`, `[]` and unsupported values (§3.8's table);
- exact decimals: `017`, `0x1F`, `1e3`, `12.50`, a quoted `12345678901234567890` in a `number` property, a
  non-portable unquoted number;
- dates and datetimes: invalid dates in a `date` property, the literal rule in a vault without types, floating
  datetimes across the Budapest daylight-saving gap (2026-03-29 02:30) and overlap (2026-10-25 02:30), zoned
  values, and a vault without `timezone`;
- `today` at the date line: the same instant with `Pacific/Kiritimati` and `Pacific/Pago_Pago`; month clamping
  (`{"today": {"months": 1}}` on 31 January) and February 29;
- text order by code point: `Z` < `a` < `é` < `𝔸`, a decomposed `é`, and a JavaScript UTF-16 trap (U+FF5E against
  U+1F600);
- `has_tag` with `Straße`/`STRASSE`, `#work` and `work/clients`; `in_folder` against `Work` and `Workshop`;
- `links_to` and `linked_from` with an ambiguous bare link (no match), a path link, an id, a bundle main file, and
  a target that does not exist (refused);
- candidates with and without each `include` value;
- the path tiebreak under `asc` and `desc`, `nulls` overrides, and three pages whose concatenation equals the full
  result, then the same cursor after an edit (same pages) and after the snapshot expired
  (`query-cursor-expired`);
- an effective `status` query (marked, and refused as a plan's selection);
- the SQL compilation of every vector, run on SQLite and PostgreSQL, giving identical rows and order to the
  evaluator; the Bases and CEL compilations with their expected fidelity reports.

### 8.3 Diagnostics

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `query-invalid` | error | refuse | The query object breaks §3: `reason` is `unknown-member`, `bad-predicate`, `bad-operand`, `null-operand`, `floating-operand`, `bad-order` or `bad-page` |
| `query-level-unsupported` | error | refuse | A level-2 member (§7) in a level-1 query |
| `query-limit` | error | refuse | The query exceeds the evaluator's limits (§3.9) |
| `query-timezone-invalid` | error | refuse | `timezone` is not a known IANA identifier |
| `query-target-missing` | error | refuse | A `links_to` or `linked_from` target names nothing, or a contested id |
| `query-cursor-mismatch` | error | refuse | A cursor the evaluator did not issue, or one used with another query |
| `query-cursor-expired` | error | refuse | The cursor's snapshot can no longer be read |
| `query-effective-in-effect` | error | refuse | An effective result used as the selection of an operation with effects (§5.4) |
| `query-kind-mismatch` | info | report | A predicate met incomparable values on some candidates (aggregated) |
| `query-floating-time` | warning | report | A floating datetime in a vault with no `timezone` was compared as text |
| `query-compile-approximate` | info | report | A compiled query is weaker than `exact+residual`; the fidelity report says where |
| `query-compile-unsupported` | warning | refuse | A predicate has no equivalent in the target (§6) |

## Changes from 0.15

Decisions are in [Page 34](../pages/34-review-response.md).

**New**

- This part: Query level 1, its structured JSON filter, typed comparisons, missing and null rules, total order with
  a final path tiebreak, cursor pagination bound to a snapshot, the captured instant and the two time zones, and
  compilation to SQL, Bases and CEL with fidelity reports (R112).
- The `pkf-query/1` derived tables `query_files`, `query_values` and `query_link_props` beside `pkf-store/1` (R112, R120).
- `query-1` claim and its diagnostics (R100, R112).

**Changed**

- Core r15 §11.1's `query(filter, page)` now has a grammar, and returns notes only: table rows are retired (R112,
  R131).
- 0.15 §19.2's per-type saved query generated by the `interop` module is now a compilation of
  `{"field": "type", "eq": "<name>"}` to Bases (§6.2) (R112).

**Removed**

- The non-goal "a query language of its own" (0.15 §1). PKF still has no expression language at level 1 (R112).
- Implementations evaluating `.base` files in a portable subset (0.15 §27): a Base is the host's, and Query only
  compiles to it (R112).
