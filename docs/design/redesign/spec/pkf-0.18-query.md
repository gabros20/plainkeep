---
doc: pkf-0.18-query
title: "PKF 0.18 · Query"
kind: spec
status: current
supersedes: pkf-0.17-query
date: 2026-12-13
---
# PKF 0.18 · Query

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **Replaces:** [Query 0.17](pkf-0.17-query.md)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Files](pkf-0.18-files.md) · [Records](pkf-0.18-records.md) · [Types](pkf-0.18-types.md) · [Operations](pkf-0.18-operations.md) · [Inventory](pkf-0.18-inventory.md) · [Storage](pkf-0.18-storage.md) · [Store-SQL](pkf-0.18-store-sql.md) · [Hosts](pkf-0.18-hosts.md) · [Conformance](pkf-0.18-conformance.md)

This part defines how to select and order the records of a vault so that every surface gets the same answer: the
CLI, the MCP server, the node, the hosted service running SQL against its database, an A1 script in a repository,
and an Obsidian Base generated from the same filter. It is the one owner of **how a selection is evaluated**.

**Level 1** is a structured filter written as JSON (no expression language), typed comparisons that use the
datatypes of [Types](pkf-0.18-types.md), defined missing and null behaviour, a total order with a final path
tiebreak, cursor pagination bound to one revision, one captured instant and time zone per query, and an explicit
**read mode**. Level 1 compiles to SQL over the public read views of [Storage](pkf-0.18-storage.md), to an Obsidian
Bases filter and to CEL. **Saved views** (§7) make a query, its order, its projection and presentation hints a
portable artifact that travels with the vault and compiles into a `.base` file. **Level 2** (CEL expressions,
grouping, body predicates) is reserved. The part carries two claims, `query-1` and `views` (§9). It depends on
[Files](pkf-0.18-files.md) and [Records](pkf-0.18-records.md), and on [Types](pkf-0.18-types.md) for typed
comparisons. The key words MUST, SHOULD and MAY follow RFC 2119. Member names, operator names and enumerated values
in this part are case-sensitive.

## 1. Scope

**What a query is.** A query is a JSON object (§3.1) that selects **candidates** from one revision of one vault,
read in one read mode (§2), keeps those for which its filter is true (§3), orders them totally (§4) and returns them
in pages (§5). A query reads; it never writes and never authorises a write (§5.4).

**What it is for.** The filter is the one selection language of PKF's surfaces: the `query` operation of the
operation catalog ([Operations §8](pkf-0.18-operations.md)), the reference `pkf` script, a hosted service's SQL,
saved views (§7) and the views generated from them for hosts, dynamic collections
([Records §9](pkf-0.18-records.md)), and the selection step of a plan, a job or a predicate precondition
([Operations §7](pkf-0.18-operations.md)). It is what mdbase calls `match.where` (structured predicates), with
mdbase's total order, path tiebreak and captured clock, adapted to PKF's value model.

**What it is not.**

- Not full-text or semantic search. Ranking, stemming, embeddings and chunk retrieval are separate providers
  ([Runtime §7](../engine/runtime-1.md)). Level 1 has no predicate on body text.
- Not an expression language. Level 1 has no arithmetic, no functions and no regular expressions. Those are level 2
  (§8).
- Not an evaluator of `.base` files. A `.base` file is the host's native format ([Hosts §2](pkf-0.18-hosts.md)).
  Level 1 and saved views compile **to** Bases (§§6.2, 7.6); reading a Base back into a query is not defined.
- Not a writer. A selection that drives a change is re-evaluated by Operations at commit (§5.4).

**Terms used in this part.**

| Term | Meaning |
|---|---|
| Revision | One published state of a vault, identified by Storage's revision fields `store_id`, `generation`, `sequence` and content `vault_tree` ([Storage §2](pkf-0.18-storage.md)); for a folder without a store, the inventory a reader observed (§2.1) |
| Snapshot | The revision a query reads, with its bytes, pinned for the query and its pages (§2.1) |
| Read mode | Which revision a query reads: `at-revision`, `current`, `eventual` or `live` (§2.2) |
| Candidate | A record (or, on request, a file that is not a note) of the snapshot that the filter is evaluated on (§2.6) |
| Subject | What a predicate reads: a property's value or a file attribute (§3.3) |
| Operand | The constant a predicate compares the subject with (§3.4) |
| Query kind | The kind a value is compared as: boolean, number, date, datetime, text, link, list (§3.5) |
| Missing, null | A property that is absent from the header; a property that is present with the null value |
| Captured instant | The one current time a query uses, taken once (§2.3) |
| Query zone, vault zone | The IANA time zone for "today" and "now"; the vault's manifest `timezone`, used for stored floating values (§2.4) |
| Position | Where a page ends: the ordering values of its last row and that row's path (§5.1) |
| Evaluator | The program that runs a query: Core, the `pkf` script, a hosted service |
| Saved view | A portable artifact holding a query, its order, a projection and presentation hints (§7) |

## 2. Snapshot and execution context

### 2.1 The snapshot

Every query is evaluated against **one snapshot**, and every candidate, every link target and every type note is
read from it. Nothing that changes during evaluation can change the result.

| Level | The snapshot is | Its identifier |
|---|---|---|
| A0–A1 (the `pkf` script) | The files as the script read them, once | The `pkf-tree/2` hash ([Inventory §3](pkf-0.18-inventory.md)) of the entries read, as `tree:<hex>` |
| A2–A4, folder store | A Core snapshot ([Core r18 §5](../engine/core-r18.md)): an observed inventory with the raw hash of every entry ([Inventory §6](pkf-0.18-inventory.md) says what a folder capture can promise) | Its token and its tree hash |
| Any database store (A2–A5) | One published revision ([Storage §2](pkf-0.18-storage.md)) | `rev:<store_id>/<generation>/<sequence>` |

A query MAY name a snapshot in `snapshot`; otherwise the evaluator takes one by the read mode (§2.2). An evaluator
that runs the query against an index (the SQL target, §6.1, or any other projection) MUST evaluate against index rows
equal to those a full rebuild from that snapshot would give ([Storage §7](pkf-0.18-storage.md): a projection declares
its source revision and interpretation digest).

The **interpretation digest** of a query is the digest of the codec, resolver, schema and binding versions under
which the snapshot's records were read ([Records §4](pkf-0.18-records.md)). It is part of the result (§5.2) and of
every cursor (§5.1), because the same bytes read under another codec or another vocabulary can type differently.

### 2.2 Read modes

A query states, in `read_mode`, which revision it reads. The four modes are Storage's projection read modes
([Storage §7](pkf-0.18-storage.md)); this table says what each means for a query.

| `read_mode` | The query reads | When the evaluator cannot | Use |
|---|---|---|---|
| `at-revision` | Exactly the revision named in `snapshot` | `query-snapshot-unavailable`; nothing is returned | Reproducible reads, tests, continuation pages (every cursor continues `at-revision`, §5.1) |
| `current` (default) | The current verified published revision. An evaluator whose index lags the head waits for it to catch up, up to the request's deadline | Storage's `index-stale` (refuse), never a partial or older answer | Anything a person or an agent will act on |
| `eventual` | The most recently indexed revision, which may be older than the head | — (always answerable while any indexed revision exists) | Search boxes, dashboards, previews that tolerate lag |
| `live` | A named collaborative working state ([Collaboration §2](pkf-0.18-collaboration.md)) | `query-read-mode-unsupported` | Not supported by `query-1`: live text is not indexed. Read one live record with Operations `read` |

- The result always names the revision actually read (`meta.revision`, §5.2), so an `eventual` answer says how old
  it is. `meta.behind` gives how many sequences the read revision is behind the head, when the evaluator knows.
- A folder store has no older revisions to read: there `at-revision` is answerable only for the snapshot a cursor
  pinned while the evaluator keeps it, and `current` and `eventual` both read the evaluator's latest settled
  inventory.
- At A0 and A1 the only mode is `current`: the files as read. `at-revision` with the tree hash of those same files
  is accepted.
- **A destructive operation, an authorisation decision and an agent's action recheck current inputs**: a result read
  in any mode is evidence for a plan, never authority (§5.4, [Operations §7](pkf-0.18-operations.md)).

### 2.3 The captured instant

The evaluator **captures the current instant once**, before evaluating any candidate, as a UTC instant with
millisecond precision. `today`, `now` and every relative operand (§3.4) use that instant, for every candidate and
every page of the query (§5.1). A caller cannot supply the instant in the query object. (The kit's runner supplies it
through its runner protocol, so vectors are reproducible; [Conformance §5](pkf-0.18-conformance.md).)

### 2.4 Time zones

Two zones take part, and they are kept apart on purpose: the stored meaning of a note must not depend on who asks,
while "today" must.

**The query zone** decides what `today` and `now`-relative calendar operands mean. It is resolved in this order:

1. the query's `timezone`;
2. the vault manifest's `timezone` ([Files §4](pkf-0.18-files.md));
3. `UTC`.

The value MUST be an IANA time zone identifier (`Europe/Budapest`, `America/New_York`, `UTC`). Numeric offsets
(`+01:00`) and ambient names (`local`) are invalid, because they cannot model daylight-saving changes. An invalid
or unknown identifier is `query-timezone-invalid` and the query is refused; an evaluator MUST NOT substitute
another zone. An evaluator never falls back to its machine's zone: the same query on a laptop and on a hosted
service gives the same answer. Interactive callers SHOULD send their current zone with every query that uses
`today` or `now`.

**The vault zone** is the manifest's `timezone`, or none. It resolves stored **floating** datetimes
([Types §4](pkf-0.18-types.md): a `datetime` without a zone) to instants, and fixes the instant at which a `date`
begins for ordering (§4). The query's `timezone` never changes it. When a floating local time occurs twice (a
daylight-saving overlap), the earlier instant is used; when it does not occur (a gap), the clock time is moved
forward by the length of the gap (RFC 5545; Temporal's `compatible`). A vault with no `timezone` has no vault zone:
floating datetimes are compared as text (§3.5) and reported `query-floating-time`, and dates begin at 00:00 UTC for
ordering.

The evaluator reports the zones it used and its time-zone database version (`tzdata`, such as `2026a`) in the
result (§5.2), because rule changes in that database can move a future instant.

**Example.** Vault zone `Europe/Budapest`. A caller in New York sends `"timezone": "America/New_York"` at
2026-12-10T03:00:00Z. The query zone's `today` is 2026-12-09. A stored floating `start: 2026-12-09T22:30` is the
instant 2026-12-09T21:30:00Z (Budapest is UTC+1 in December), whoever asks.

### 2.5 Authorisation before evaluation

A query runs for a **principal** ([Operations §9](pkf-0.18-operations.md)). Authorisation applies **before**
evaluation, never to the finished rows: an entry the principal's scope withholds is not a candidate, is not a link
target, and contributes nothing to `meta.total`, to an aggregated diagnostic's `count` or to its sample paths. A
`links_to` or `linked_from` target that is withheld is reported exactly as a target that does not exist
(`query-target-missing`), so a query cannot probe for a withheld record. A field the principal may not read
([Policy §3](../engine/policy-1.md)) is missing for that principal.

### 2.6 Candidates

The candidates are the snapshot's notes ([Files §5](pkf-0.18-files.md)) and bundles, except:

| Excluded unless `include` lists | What |
|---|---|
| `config` | Notes under `plainkeep/` (type notes, the manifest, proposals, view notes kept there) |
| `templates` | Notes in the templates folder ([Files §4](pkf-0.18-files.md)), which carry a `type` and would otherwise match type filters |
| `bundle-members` | Member files of a bundle that are notes ([Records §6](pkf-0.18-records.md)) |
| `assets` | Files that are not notes ([Files §10](pkf-0.18-files.md)); every property of such a file is missing |

- Files that are never notes (dot-folders, `ignore` globs, `.plainkeep/`) are never candidates.
- A **bundle** ([Records §6](pkf-0.18-records.md)), whatever recognised it (a PKF declaration, a portable
  descriptor, or a native layout such as an Agent Skill folder), is one candidate, at its main document's path,
  whose title is the bundle folder's name and whose properties are its main document's.
- An **asset record** (representation `asset-record`, [Records §5](pkf-0.18-records.md)) is a note and a candidate
  like any note. Its asset file is a candidate only with `include: ["assets"]`. The transient asset record that a
  reader derives for an asset without a materialised record is not a candidate at level 1.
- **Dataset rows** ([Records §7](pkf-0.18-records.md)) are not candidates of `query-1`; the dataset's descriptor note
  is. The `include` value `dataset-rows` is reserved and refused with `query-level-unsupported`.
- A note whose header Files reads as unreadable has no properties: every property is missing. A note whose header is
  disputed (`fence-disputed`) has the properties Files' rule reads.
- The scope filter of §2.5 applies after these rules.

### 2.7 Which values a query reads

A predicate reads **persisted** values ([Types §5](pkf-0.18-types.md)) unless it says `"effective": true`. An
effective subject reads the effective value: in 0.18, that differs from the persisted value only for `status`,
whose display default fills an absent or null status. Computed inverses are not subjects; a query names the forward
property with `links_to` (§3.7). A value computed through a contract binding ([Contracts §3](pkf-0.18-contracts.md))
is not a subject at level 1: a query reads the record's own properties. A result computed with any effective subject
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
  "timezone": "Europe/Budapest",
  "read_mode": "current"
}
```

| Member | Required | Meaning |
|---|---|---|
| `pkf_query` | yes | The query format version, `1` |
| `where` | no | The filter (§3.2). Absent means every candidate |
| `order_by` | no | Ordering terms (§4). Absent means path order only |
| `select` | no | Property names whose values each row returns (§5.2); at most 64 |
| `effective_values` | no | `true` to return the effective values of the selected keys as well. Default `false` |
| `include` | no | Any of `config`, `templates`, `bundle-members`, `assets` (§2.6) |
| `page` | no | `{"size": n, "cursor": c}`; `size` 1–1000, default 50; `cursor` from a previous page (§5.1) |
| `timezone` | no | The query zone (§2.4) |
| `read_mode` | no | `at-revision`, `current` (default), `eventual` or `live` (§2.2) |
| `snapshot` | with `at-revision` | A snapshot identifier (§2.1). Given without `read_mode`, it means `at-revision` |

A member not in this table is `query-invalid` (reason `unknown-member`), except members whose name starts with
`x-`, which carry a tool's own data and MUST NOT change the result. The names `where_cel`, `projections`,
`group_by`, `summaries` and `views` are reserved for level 2 (§8) and are `query-level-unsupported` at level 1.
`read_mode: "at-revision"` without `snapshot` is `query-invalid` (reason `bad-read-mode`).

**The query digest** is the lowercase hex SHA-256 of the query object without `page` (both `size` and `cursor`),
serialised as the canonical JSON of [Files App. C](pkf-0.18-files.md) (keys sorted by UTF-16 code units, no
whitespace, numbers in their source spelling). Cursors (§5.1) and results (§5.2) carry it. Leaving out `page` lets
a caller change the page size between pages without losing its position.

### 3.2 Filter grammar

A filter is one of these JSON objects:

```
filter      = all-of / any-of / none-of / predicate
all-of      = {"and": [filter, ...]}         ; true when every filter is true; [] is true
any-of      = {"or":  [filter, ...]}         ; true when some filter is true;  [] is false
none-of     = {"not": filter}                ; true when the filter is false
predicate   = subject-predicate / whole-note-predicate
subject-predicate    = {subject, ["effective": true,] operator: operand}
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
| `"field": "<key>"` | The header property `<key>` (case matters, as in [Files §6](pkf-0.18-files.md)): persisted, or effective with `"effective": true` |
| `"file": "path"` | The vault-relative path, `/`-separated |
| `"file": "name"` | The last path component, with its extension |
| `"file": "title"` | The note's title ([Files §5](pkf-0.18-files.md)): the file name without `.md`; a bundle's folder name |
| `"file": "folder"` | The path of the containing folder; `""` at the vault root |
| `"file": "ext"` | The extension after the last `.` of the name, without the dot; `""` if none |

File attributes are text. For comparison (not for the ordering tiebreak, §4) a file attribute and its operand are
both normalised to NFC first, because some file systems store decomposed names that a person cannot tell from
composed ones. Comparison is then exact and case-sensitive.

An inverse name ([Types §5](pkf-0.18-types.md)) is not a property: `{"field": "children", …}` reads a stored key
called `children`, if one exists (`inverse-shadowed` in Types), never the computed inverse. Query the forward
property with `links_to`.

### 3.4 Operands

| Operand | JSON | Query kind |
|---|---|---|
| Text | a JSON string | text |
| Number | a JSON number, read **exactly** from its text as a decimal (never through a binary float); or `{"number": "<decimal>"}` with any number spelling of the Files value model ([Files §6](pkf-0.18-files.md)) | number |
| Boolean | `true`, `false` | boolean |
| Date | `{"date": "2026-12-10"}`, the `date` form of [Types §4](pkf-0.18-types.md) | date |
| Datetime | `{"datetime": "2026-12-10T09:00:00Z"}`, the `datetime` form of Types §4. A floating literal is resolved in the vault zone; with no vault zone it is `query-invalid` (reason `floating-operand`) | datetime |
| Today | `{"today": n}` with an integer *n*: the query zone's current date plus *n* days. Or `{"today": {"years": y, "months": m, "days": d}}`: add *y* years, then *m* months, then *d* days, each an integer, any of them omitted as 0. A month step that lands past a month's end clamps to its last day; February 29 plus one year is February 28 | date |
| Now | `{"now": "<duration>"}`: the captured instant plus a signed duration `[+-]P[nD][T[nH][nM][nS]]` with integers, at least one part, a day being exactly 86,400 seconds. `{"now": "P0D"}` is the captured instant | datetime |
| List | a JSON array of the scalar operands above (for `eq`, `ne`, `in`, `contains_all`, `contains_any`) | list |
| Target | `{"path": "<vault-relative path>"}` or `{"id": "<record id>"}` (for `links_to`, `linked_from`) | — |

`null` is never an operand (`query-invalid`, reason `null-operand`): use `exists` or `empty`. A target is resolved
once, against the snapshot, before any candidate is evaluated: a path MUST name an existing entry exactly (after NFC
normalisation of both sides); an id MUST name exactly one record ([Records §4](pkf-0.18-records.md)). A target that
names nothing, that the principal may not see (§2.5), or an id that is contested, is `query-target-missing` and the
query is refused. A path to a bundle's main document, or a bundle's id, names the bundle.

### 3.5 Query kinds: how a value is typed

Each subject value has one **query kind**, decided per candidate:

1. Absent → **missing**. Null → **null**. A value outside the Files value model (`unsupported-value`) →
   **unsupported**.
2. If the property has a **datatype for this record** ([Types §4.4](pkf-0.18-types.md): the datatype the record's own
   active type declares for the name, else the datatype every declaring type agrees on; never a contract's semantics)
   and the value is valid for that datatype, the datatype decides. The kind is therefore decided per record: a compiled
   query reads it from `pkf_query1_values.qkind` (§6), never from the property name alone:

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
4. Without a physical datatype (no `types`, an undeclared property, or a `vocabulary-conflict`), the value-model kind
   decides: boolean, number, text or list. A text that looks like a date stays text (the Files value model reads
   dates as text). Core keys: `created` and `updated` are a date or a datetime when their text is a valid literal
   of that form, otherwise text; `tags` and `aliases` are lists (a single text value is a one-item list); every
   other core key is text.

Type-local vocabularies (two types giving `status` different allowed values) never change a query kind: `status` is
text in both. A link value's text is its stored spelling (`[[Kitchen renovation]]`). Which note it reaches is read
only by `links_to` and `linked_from`, through `target` ([Files §9](pkf-0.18-files.md)).

### 3.6 Comparison rules

Two values are **comparable** when they have the same query kind, or after the literal rule below. Then:

| Kind | Equal when | Ordered by |
|---|---|---|
| boolean | same value | `false` < `true` (ordering operators do not apply; §3.7) |
| number | same exact decimal: `2` = `2.0` = `+2`, `017` = `17`, `1e3` = `1000`, `0x1F` = `31` | numeric value, exactly, at any number of digits |
| date | same calendar date | chronologically |
| datetime | same instant (zones resolved; precision to the nanosecond) | by instant |
| text | same code points, exactly: no case folding, no normalisation, no trimming | Unicode code point order (the same as UTF-8 byte order; not UTF-16 unit order) |
| link | same stored spelling, as text | as text |
| list | same length and pairwise equal items in order; for a `set`, the same items in any order | not ordered (§3.7) |

**The literal rule.** When one side is a date (datetime) and the other is text that is a valid literal of that form
([Types §4](pkf-0.18-types.md)), the text is read as a date (datetime). It applies to subjects and operands alike, so
`{"field": "due", "lte": "2026-12-10"}` works on a typed `date` property, and `{"field": "due", "lte": {"today": 0}}`
works in a vault without types on `due: 2026-12-10`. A floating datetime literal in text is read in the vault zone;
with no vault zone the rule does not apply. No other coercion exists: `"3"` and `3` are incomparable, and a date and a
datetime are incomparable. The literal rule applies to predicates only, never to ordering: in `order_by` a text
value is text (rank 4, §4) whatever it looks like.

**Incomparable values** make every operator false except `exists` and `empty`, which do not compare. The evaluator
reports `query-kind-mismatch` (info) once per predicate, aggregated over candidates (§5.3), so a person can see that a
filter skipped notes whose values had another kind.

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
| `empty` | any | `true` / `false` | `true`: missing, null, `""` or `[]`. `false`: anything else (as [Types §4](pkf-0.18-types.md)'s `required`) |
| `links_to` | link, list of links (`field`) | target | some link occurrence in the property's value has a resolved `target` equal to the target |
| `links_to` | (whole note) | target | some link occurrence anywhere in the note (header or body, any occurrence kind of [Files §9](pkf-0.18-files.md)) has a resolved `target` equal to the target |
| `linked_from` | (whole note) | `{"from": target, "field": name}` | the candidate is the resolved `target` of some link occurrence in `from` (in its property `field`, or anywhere in it when `field` is absent) |
| `has_tag` | (whole note) | text | the header's `tags` has an item whose tag key equals the operand's, or starts with the operand's tag key followed by `/` (`work` matches `work` and `work/clients`) |
| `in_folder` | (whole note) | text: `""`, or a folder path without leading or trailing `/` | `""`: **every candidate**. Otherwise: the candidate's path, in NFC, starts with the operand, in NFC, followed by `/` (any depth). `Work` does not match `Workshop/x.md` |

- `links_to` and `linked_from` use `target` ([Files §9](pkf-0.18-files.md)), never `navigate`: an ambiguous or
  missing link matches nothing. A link to a bundle's main document reaches the bundle. They read stored links, so
  they work in a vault without `types` and are unaffected by inverse holds ([Types §5](pkf-0.18-types.md)).
- A **tag key** is the tag text with one leading `#` removed, normalised to NFC, then mapped by Unicode 16.0 full
  default case folding (`Straße`, `STRASSE` and `strasse` have one key). Only text items count. Inline body tags are
  not read at level 1.
- An `in_folder` operand with a leading or trailing `/`, or an empty component, is `query-invalid` (reason
  `bad-operand`).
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

An evaluator MUST accept every query within these limits and MAY accept larger ones, stating its limits in its claim
(§9.1). A query beyond the evaluator's limits is `query-limit`.

| Limit | Minimum supported |
|---|---|
| Filter nesting depth | 32 |
| Predicates in one query | 256 |
| Elements in one list operand | 1,000 |
| Ordering terms | 8 |
| `select` keys | 64 |
| Page size | 1,000 |
| Digits of an exact number (operand or value) | 1,000 significant digits; adjusted exponent within ±999,999,999 |

### 3.10 Examples

**Tasks of one project**, in a vault whose task type declares `"project: link(project)"`:

```json
{"pkf_query": 1,
 "where": {"and": [{"field": "type", "eq": "task"},
                   {"field": "project", "links_to": {"path": "Projects/Kitchen renovation.md"}}]},
 "order_by": [{"field": "status", "direction": "asc"}]}
```

**An organisation's runbooks for one client**, in a Git repository wiki:

```json
{"pkf_query": 1,
 "where": {"and": [{"field": "type", "eq": "note"},
                   {"field": "kind", "eq": "runbook"},
                   {"in_folder": "Clients/Acme"},
                   {"not": {"has_tag": "archive"}}]},
 "order_by": [{"field": "updated", "direction": "desc"}]}
```

**The members of a reading list** (a manual collection, [Records §9](pkf-0.18-records.md)), in path order, not list
order:

```json
{"pkf_query": 1,
 "where": {"linked_from": {"from": {"path": "Lists/Reading list.md"}, "field": "items"}}}
```

**Changed in the last two days**, by a stored `updated` datetime, tolerating index lag:

```json
{"pkf_query": 1, "where": {"field": "updated", "gte": {"now": "-P2D"}},
 "timezone": "Europe/Budapest", "read_mode": "eventual"}
```

**Five-star typography posters** in a design collection (asset records, [Conventions §5](pkf-0.18-conventions.md)):

```json
{"pkf_query": 1,
 "where": {"and": [{"field": "rating", "gte": 5}, {"has_tag": "typography"},
                   {"field": "kind", "eq": "poster"}]},
 "order_by": [{"field": "captured", "direction": "desc"}]}
```

## 4. Ordering

`order_by` is a list of terms, each `{"field": "<key>" | "file": "<attribute>", "direction": "asc" | "desc"}`,
optionally with `"effective": true` (with `field`) and `"nulls": "first" | "last"`. Terms are applied in order; the
first term that tells two candidates apart decides.

**Every pair of values has a defined order**, so a result's order never depends on the tool, the platform or a
locale. A value's **rank** is its query kind's row below. In ascending order, values sort first by rank; two values
of the same rank then compare **only by that rank's comparison**, and nothing else about them (their spelling, their
other columns) takes part:

| Rank | Query kind | Order within the rank |
|---|---|---|
| 1 | boolean | `false` before `true` |
| 2 | number | by exact decimal value, at any number of digits; `2` and `2.0` are equal |
| 3 | date and datetime | by instant. A date is the instant its day begins in the vault zone (at 00:00 UTC with no vault zone). A date and a datetime at the same instant are **equal**, and so are two datetimes spelled differently for one instant (`2026-12-10T00:00:00Z`, `2026-12-10T01:00:00+01:00`) |
| 4 | text and link | by code point (link: its stored spelling) |
| 5 | list | by number of items; lists of equal length are equal |
| 6 | unsupported | all equal |
| 7 | null and missing | all equal |

- Values are typed per candidate by §3.5. A file attribute is text, in NFC (§3.3). The literal rule of §3.6 does not
  apply to ordering: a text `2026-12-10` in an untyped property is rank 4 and orders by its code points.
- `"direction": "desc"` reverses the whole order for its term, ranks included, so null and missing come last in
  ascending order and first in descending order.
- `"nulls": "last"` or `"nulls": "first"` places rank 7 at that end for that term, whatever the direction. Its
  **rank key** is therefore, for rank 7: with `nulls: "first"`, 0 in ascending and 8 in descending order; with
  `nulls: "last"`, 8 in ascending and 0 in descending order; otherwise 7. Other ranks keep their number.
- **Equal values tie**, and ties pass to the next term. **The final tiebreak** is the candidate's path, ascending,
  by code point of the stored path, whatever the terms' directions. Paths are unique, so the order is total, and a
  page boundary always falls between the same two candidates for the same snapshot, instant and zones.

Code point order is not the order of a JavaScript `<` on strings (UTF-16 units) nor of a locale collation. An
evaluator MUST compare by code point (or by UTF-8 bytes, which is the same order).

## 5. Pagination and results

### 5.1 Pages and cursors

The full result is the filtered candidates in the order of §4. A **page** is the next `page.size` rows of it. The
first page has no cursor; each page returns `next`, a cursor for the page after it, or `null` at the end. Pages
concatenated in order are exactly the full result.

**The position** after a page is, for each ordering term, the last row's rank key (§4) and its value within that
rank (none for ranks 6 and 7), then the last row's stored path. A row is **after** a position when, comparing term by
term in the order of §4 (rank key first, then the rank's value, each in the term's direction), the first term that
differs puts the row later; when every term is equal, when its path is greater by code point. Rows equal to the
position in every term and in path are the position's own row, never repeated.

**A cursor** is an opaque string issued by the evaluator. It MUST bind:

| Bound | Why |
|---|---|
| The query digest (§3.1) | A cursor never continues another query |
| The vault (store id, or the vault id at A0–A1) and the principal's authorisation scope digest | Cursors are vault-scoped ([Storage §10](pkf-0.18-storage.md)); another principal's scope would see other rows (§2.5) |
| The snapshot actually read: its revision (`store_id`, `generation`, `sequence`) or its tree hash | Every continuation reads **at-revision**, whatever read mode the first page used |
| The interpretation digest (§2.1) | The same bytes under another codec or vocabulary can type and order differently |
| The captured instant, the query zone, the vault zone and the `tzdata` version | `today`, `now` and floating values mean the same on every page |
| The position | The page boundary |

A continuation evaluates the same query against **the same snapshot with the same instant, zones and
interpretation**, and returns the rows after the position. So a page boundary never repeats or skips a row, even if
the vault changed in between, and `meta.total`, `meta.revision` and `meta.result_digest` are the same on every page.
A continuation MAY use a different page size. An evaluator MUST NOT continue a cursor on another revision, on an
index rebuilt under another interpretation digest, or by `OFFSET`.

An evaluator SHOULD protect cursors against tampering (for example with a MAC over the bound members); a cursor it
did not issue, one used with a different query digest, or one presented for another vault or principal is
`query-cursor-mismatch`. When the snapshot a cursor names can no longer be read at that revision and interpretation,
the continuation is `query-cursor-expired`, and the caller starts again from the first page. How long a snapshot
stays readable is the evaluator's policy ([Core r18 §5](../engine/core-r18.md)); an evaluator SHOULD keep it for at
least 10 minutes after the last page it issued for it.

### 5.2 The result

A query returns the result envelope of [Operations §10](pkf-0.18-operations.md) without `outcome`, which belongs to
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
      "snapshot": "rev:st_8k2q/3/4821",
      "revision": {"store_id": "st_8k2q", "generation": 3, "sequence": 4821, "vault_tree": "sha256:9b1e…"},
      "read_mode": "current",
      "behind": 0,
      "interpretation": "sha256:c41a…",
      "result_digest": "sha256:0e7d…",
      "instant": "2026-12-10T08:15:02.418Z",
      "timezone": "Europe/Budapest",
      "vault_timezone": "Europe/Budapest",
      "tzdata": "2026a",
      "effective": false,
      "route": "sql"
    }
  },
  "diagnostics": []
}
```

| Member | Meaning |
|---|---|
| `rows[].path` | The candidate's path (a bundle's main document path) |
| `rows[].title` | Its title (§3.3) |
| `rows[].id` | Its persisted record id when it is a recognised PKF id ([Records §4](pkf-0.18-records.md)), else `null` |
| `rows[].type` | Its persisted `type` when it is text, else `null` |
| `rows[].raw_hash` | The raw hash of the row's bytes in the snapshot ([Files §7](pkf-0.18-files.md)); returned when `select` or the caller asks for it, and always used for `result_digest` |
| `rows[].bundle` | The bundle folder's path, only for a bundle |
| `rows[].values` | Each selected key's persisted value in the JSON shape of [Files App. R](pkf-0.18-files.md) (numbers as `{"n": "12.5"}`, unsupported values as `{"$unsupported": …}`); a missing key is omitted, a null value is `null` |
| `rows[].effective` | With `effective_values`: each selected key's effective value ([Types §5](pkf-0.18-types.md)) |
| `page.next` | The cursor for the next page, or `null` |
| `meta.total` | The number of rows of the full result |
| `meta.query`, `meta.snapshot` | The query digest and the snapshot identifier |
| `meta.revision` | The revision read: `store_id`, `generation`, `sequence`, `vault_tree`; at A0–A1 and on a folder store `{"vault_tree": …}` only |
| `meta.read_mode` | The read mode the first page was answered in (continuations report the first page's) |
| `meta.behind` | How many sequences the read revision is behind the head, when known; `0` for `current` and `at-revision` reads of the head |
| `meta.interpretation` | The interpretation digest (§2.1) |
| `meta.result_digest` | `sha256:` of the canonical JSON ([Files App. C](pkf-0.18-files.md)) of the array `[[path, raw_hash], …]` of the **full** result in order. Operations uses it as a predicate precondition (§5.4) |
| `meta.instant` | The captured instant, UTC, milliseconds |
| `meta.timezone`, `meta.vault_timezone`, `meta.tzdata` | The query zone, the vault zone (or `null`) and the time-zone database version |
| `meta.effective` | `true` when any predicate or ordering term read an effective value |
| `meta.route` | How the evaluator answered: `engine`, `sql` or `sql+residual` (§6.1). Informational; every route gives the same rows and order |
| `meta.view` | When the query came from a saved view: the view digest (§7.3) |

`valid` is `false` when the query was refused; `result` is then `null` and `diagnostics` holds the reason.

### 5.3 Diagnostics in results

A refusal (`query-invalid`, `query-timezone-invalid`, `query-target-missing`, `query-limit`,
`query-level-unsupported`, `query-read-mode-unsupported`, `query-snapshot-unavailable`, `query-cursor-*`) aborts
before any candidate is evaluated. Its diagnostic names the offending member with a JSON Pointer (RFC 6901) into the
query (`/where/and/2/lte`).

Per-candidate reports (`query-kind-mismatch`, `query-floating-time`) never exclude more than the predicate already
did and never abort. They are aggregated: one diagnostic per code and query location, with `count` and up to 10
sample paths in path order, counted over permitted candidates only (§2.5). A distinct code or location is never
merged away.

### 5.4 Queries and effects

A query result is a read. It authorises nothing: a write derived from it goes through Operations' checks, with every
target re-resolved at commit ([Operations §5](pkf-0.18-operations.md)); a snapshot cannot authorise a mutation by
itself.

**A selection that drives a plan is a precondition.** When a plan, a batch edit or a job takes its targets from a
query, the plan records the query digest, the revision read and `meta.result_digest` in its read set as a
**predicate precondition**; a plan that depends on "no record matches" (an external id not yet imported, a name not
yet taken) records a **uniqueness precondition**, the query with an expected `meta.total` of 0. Operations
re-evaluates the query `current` at commit and compares, so a concurrent insert or change cannot slip between the
read and the write ([Operations §7](pkf-0.18-operations.md)). A result read `eventual` is acceptable as such evidence
only because it is rechecked.

**A displayed default never activates behaviour** ([Types §5](pkf-0.18-types.md)). A result whose `meta.effective`
is `true` MUST NOT be used as the selection of an operation with effects: a plan, a batch edit, a job, a notification
or a provider call. An evaluator or Operations implementation that receives such a selection refuses it with
`query-effective-in-effect`. Effective queries are for display.

## 6. Compilation targets

A level-1 query can be compiled into another system's query language. Each compiler returns the compiled text and a
**fidelity report**: for the query as a whole and for each predicate and ordering term (by JSON Pointer), one of:

| Fidelity | Meaning |
|---|---|
| `exact` | The target returns the same rows in the same order as level-1 evaluation on the same snapshot, instant and zones |
| `exact+residual` | The target returns a superset or a coarser order, and the evaluator finishes with the residual step the report names (a re-check of named rows, or an engine sort of the full result) |
| `approximate` | The target may return other rows or another order; the report says how |
| `none` | The target has no equivalent. The compiler refuses (`query-compile-unsupported`), or, when the caller allows dropping, omits the predicate and reports it |

The query's fidelity is the weakest of its parts. Any compiled result used where exactness matters (a plan's
selection, a test, a hosted service answering an API call) MUST be `exact` or `exact+residual`. A compiler reports
`query-compile-approximate` when the result is weaker than `exact+residual`.

### 6.1 SQL

The SQL target is what a database-backed evaluator runs. It reads only the **public read views** `pkf_v1_*` that
[Storage §8](pkf-0.18-storage.md) defines and [Store-SQL §5](pkf-0.18-store-sql.md) publishes for `pkf-store/3`,
never the physical tables, and a small derived projection this part defines. Because it reads only public views, the
same compilation runs against any store that publishes them, including a self-contained SQLite snapshot export
([Transfer §4](pkf-0.18-transfer.md)).

**What this target reads from the public views.**

| View | Columns used |
|---|---|
| `pkf_v1_state` | `store_id`, `generation`, `sequence`, `vault_tree`, `index_generation`, `index_sequence` (the revision the decoded rows reflect), `interpretation_digest`, `vault_timezone` (the manifest's IANA zone at the index revision, or `NULL`), `freshness` (`current`, `stale`, `unindexed`) |
| `pkf_v1_files` | `path` (stored spelling), `parent`, `name`, `kind`, `role` (`dir`, `note`, `asset`, `config`, `ignored`), `raw_hash`, `decode_status`, `freshness` |
| `pkf_v1_notes` | `path`, `title`, `id`, `type`, `header_state`, `freshness` |
| `pkf_v1_properties` | `path`, `prop`, `kind` (`null`, `bool`, `number`, `text`, `list`, `unsupported`), `value_state` (`null`, `unsupported`, `empty`, `value`), `v_text`, `v_bool`, `v_exact`, `v_num_key`, `items`, `freshness`. A missing property has no row; a null value has `kind = 'null'` |
| `pkf_v1_items` | `path`, `prop`, `item_pos`, `kind`, `v_text`, `v_bool`, `v_exact`, `v_num_key`, `freshness` |
| `pkf_v1_links` | `source`, `occ`, `form`, `prop` and `item_pos` (the header property and list item of a header occurrence; both `NULL` for body links), `target_status`, `target_path`, `target_id`, `freshness` |

Row `freshness` in every view but `pkf_v1_state` is `current`, `stale-path` or `stale-index`
([Store-SQL §5](pkf-0.18-store-sql.md) gives every column).

`v_exact` is the exact decimal text of a number; `v_num_key` is Store-SQL's order-preserving text key, whose byte
order is the exact numeric order, `NULL` beyond 40 significant digits or an adjusted exponent beyond ±999,999,999
([Store-SQL App. S](pkf-0.18-store-sql.md)). A binary float column, where one exists, is never used.

**Freshness.** Before answering, the evaluator reads `pkf_v1_state` once in the same read transaction as the query.
For `current` it requires `freshness = 'current'`, which compares the index's generation as well as its sequence with
the head's (a restore starts a new generation whose sequences restart), else it waits or refuses with Storage's
`index-stale`; for `at-revision` it requires the named revision and the cursor's interpretation digest; for `eventual`
it reports `index_generation` and `index_sequence` as the revision read. Rows whose own `freshness` is not `current`
are not read for a `current` or `at-revision` answer. The whole query, the probe for residual numbers and every page run in read
transactions that see that one revision (a single SQLite read transaction, or a PostgreSQL `REPEATABLE READ`
snapshot, or a store that keeps the revision's index rows).

**The helper projection `pkf_query1_*`.** The public views do not hold what only Query defines: candidate roles and
NFC file attributes, query kinds (which need the physical datatypes and the vault zone), the effective view, tag keys
and rank-specific ordering columns. An evaluator builds them as a **rebuildable projection** in the reserved
namespace `pkf_query1_`, which [Store-SQL §2](pkf-0.18-store-sql.md) reserves (`pkf_query<N>_`: rebuildable, never
authority, ignored by schema verification) (never in `pkf_v1_`, never under a bare `query_` name), either as persistent tables beside the
store, registered with Storage's projection protocol ([Storage §7](pkf-0.18-storage.md)) as state class
`rebuildable`, or as temporary tables (`CREATE TEMP TABLE`) built for one revision on one connection. Dropping them
and rebuilding from the public views, the vocabulary ([Types §4](pkf-0.18-types.md)), the active type notes, the
bundles ([Records §6](pkf-0.18-records.md)) and the vault zone MUST give the same rows, and a change to any of those
inputs MUST rebuild the rows that depend on it.

```sql
CREATE TABLE pkf_query1_state (
  store_id              TEXT    NOT NULL,
  generation            INTEGER NOT NULL,
  sequence              INTEGER NOT NULL,     -- the revision these rows were built from
  interpretation_digest TEXT    NOT NULL,     -- pkf_v1_state's, plus the vocabulary digest
  vault_timezone        TEXT,                 -- pkf_v1_state.vault_timezone; NULL when the vault has none
  tzdata                TEXT    NOT NULL,
  PRIMARY KEY (store_id, generation, sequence)
);

CREATE TABLE pkf_query1_files (
  path       TEXT NOT NULL PRIMARY KEY,   -- pkf_v1_files.path, stored spelling
  nfc_path   TEXT NOT NULL,               -- NFC of path
  name       TEXT NOT NULL,               -- NFC of name
  title      TEXT NOT NULL,               -- NFC; pkf_v1_notes.title, or a bundle's folder name
  folder     TEXT NOT NULL,               -- NFC of parent; '' at the root
  ext        TEXT NOT NULL,               -- NFC
  role       TEXT NOT NULL CHECK (role IN ('note', 'config', 'template', 'bundle', 'bundle-member', 'asset')),
                                          -- from pkf_v1_files.role ('note', 'asset', 'config'), refined: 'template'
                                          -- by the templates folder, 'bundle' and 'bundle-member' by Records' bundle
                                          -- recognition; 'dir' and 'ignored' rows are not copied
  bundle     TEXT,                        -- the bundle folder, for 'bundle' (the main document) and 'bundle-member'
  raw_hash   TEXT NOT NULL                -- for meta.result_digest
);

CREATE TABLE pkf_query1_values (
  path       TEXT    NOT NULL,            -- pkf_query1_files.path
  view       TEXT    NOT NULL CHECK (view IN ('persisted', 'effective')),
  prop       TEXT    NOT NULL,
  item_pos   INTEGER NOT NULL,            -- -1: the value itself; 0, 1, ...: list items
  qkind      TEXT    NOT NULL CHECK (qkind IN
               ('null', 'bool', 'number', 'date', 'datetime', 'text', 'link', 'list', 'unsupported')),
  rank       INTEGER NOT NULL CHECK (rank BETWEEN 1 AND 7),   -- §4: bool 1, number 2, date/datetime 3,
                                          -- text/link 4, list 5, unsupported 6, null 7
  v_bool     INTEGER,                     -- bool: 0 or 1
  v_exact    TEXT,                        -- number: exact decimal text
  v_num_key  TEXT,                        -- number: Store-SQL's key, NULL beyond its range
  v_text     TEXT,                        -- text, link spelling, or the text of a date or datetime
  d          TEXT,                        -- 'YYYY-MM-DD' when qkind is date, or text that is a valid date literal
  dt         TEXT,                        -- 'YYYY-MM-DDTHH:MM:SS.fffffffffZ' when qkind is datetime, or text that
                                          -- is a valid datetime literal resolvable in the vault zone
  sort_at    TEXT,                        -- ONLY when qkind is date or datetime: dt, or the start of day d in the
                                          -- vault zone (UTC if none), in the same fixed-width form
  items      INTEGER,                     -- list: the number of items
  tag_key    TEXT,                        -- prop 'tags', a text value or item: the tag key of §3.7
  PRIMARY KEY (path, view, prop, item_pos)
);

```

Rows with `view = 'persisted'` mirror `pkf_v1_properties` (`item_pos = -1`) and `pkf_v1_items` one for one, with
the query kind of §3.5 in `qkind`, its rank in `rank`, and the typed columns filled. A missing property has no row.
`d` and `dt` serve the literal rule of predicates (§3.6) and are filled for text that is a valid literal; `sort_at`
is filled **only** for qkind `date` and `datetime`, because ordering never applies the literal rule (§4). Rows with
`view = 'effective'` exist only where the effective value differs from the persisted one. The fixed-width instant
text sorts lexicographically in chronological order for years 0001–9999, so no SQL date function is needed. An
evaluator answers only when `pkf_query1_state` names the revision being read; otherwise it rebuilds (or, for a
cursor, reports `query-cursor-expired`).

**Candidates** are `pkf_query1_files` rows with `role IN ('note', 'bundle')`, plus the roles `include` adds
(`config`, `template`, `bundle-member`, `asset`), minus the entries the principal's scope withholds (§2.5; a hosted
service applies its authorisation predicate here, inside the SQL, before counting).

**Compilation rules.** `f` is the candidate's `pkf_query1_files` row. `v` is the `pkf_query1_values` row for
`f.path`, the subject's property and `item_pos = -1`, in the persisted view; an effective subject reads the effective
row when one exists, else the persisted row. Each predicate is an `EXISTS` (or `NOT EXISTS`) subquery on
`pkf_query1_values`, so a missing row gives `FALSE`, never `NULL`. `:x` is a bound parameter; the compiler binds NFC
text only where §3.3 says so, and the number key of a number operand as `:k` (`NULL` when the operand has none).

| Predicate | Condition on `v` (SQLite dialect) | Fidelity |
|---|---|---|
| `eq` text | `v.qkind = 'text' AND v.v_text = :s` | exact |
| `eq`, `lt`… number | `v.qkind = 'number' AND v.v_num_key IS NOT NULL AND :k IS NOT NULL AND v.v_num_key <op> :k`, `OR` (`v.v_num_key IS NULL OR :k IS NULL`) `AND pkf_dec_cmp(v.v_exact, :n) <op> 0` | exact with `pkf_dec_cmp`; without it `exact+residual`: the unkeyed rows are kept as candidates and re-checked in the engine |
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
| `links_to` (field) | `EXISTS (SELECT 1 FROM pkf_v1_links l WHERE l.source = f.path AND l.prop = :prop AND l.target_status = 'resolved' AND l.target_path = :target)` | exact |
| `links_to` (note) | `EXISTS (SELECT 1 FROM pkf_v1_links l WHERE l.source = f.path AND l.target_status = 'resolved' AND l.target_path = :target)` | exact |
| `linked_from` | `f.path IN (SELECT l.target_path FROM pkf_v1_links l WHERE l.source = :from AND l.target_status = 'resolved' [AND l.prop = :prop])` | exact |
| `has_tag` | `EXISTS (SELECT 1 FROM pkf_query1_values t WHERE t.path = f.path AND t.view = 'persisted' AND t.prop = 'tags' AND (t.tag_key = :t OR substr(t.tag_key, 1, length(:t) + 1) = :t \|\| '/'))` | exact |
| `in_folder` `""` | `1` (TRUE): the compiler emits no condition | exact |
| `in_folder` other | `substr(f.nfc_path, 1, length(:p) + 1) = :p \|\| '/'` | exact |
| `file` subjects | the text forms on `f.nfc_path`, `f.name`, `f.title`, `f.folder`, `f.ext` | exact |
| `and`, `or`, `not` | `AND`, `OR`, `NOT (…)`; exact because every compiled predicate is `TRUE` or `FALSE` | exact |

A `links_to` target given as an id is resolved to its path before compiling (§3.4), so the SQL compares
`target_path`; a bundle target compares the main document's path. A text operand is compiled by its kind, text, but
when it is a valid date (datetime) literal the compiler also emits the date (datetime) form restricted to
`v.qkind = 'date'` (`'datetime'`), joined by `OR`: the literal rule of §3.6. A date or datetime operand against a
subject of the other kind compiles to `FALSE`. With a residual predicate, the evaluator fetches rows in result order
until a page holds `size` rows that pass the re-check (or the result ends), and counts `meta.total` after the
re-check.

**Ordering** compiles each term to its **rank key** and then one **rank-specific value expression per rank**, each
non-null only inside its own rank, then the path. For a term on property `p` (`o` is a `LEFT JOIN` of
`pkf_query1_values` for `p` at `item_pos = -1`, effective or persisted as the term says), in ascending order:

```sql
-- rank key: COALESCE(o.rank, 7), with rank 7 replaced per §4 when "nulls" is given
CASE WHEN COALESCE(o.rank, 7) = 7 THEN <7 | 0 | 8> ELSE o.rank END ASC,
CASE WHEN o.rank = 1 THEN o.v_bool    END ASC,
CASE WHEN o.rank = 2 THEN o.v_exact   END COLLATE pkf_decimal ASC,   -- or v_num_key: see below
CASE WHEN o.rank = 3 THEN o.sort_at   END ASC,
CASE WHEN o.rank = 4 THEN o.v_text    END ASC,
CASE WHEN o.rank = 5 THEN o.items     END ASC,
-- ... further terms ...
f.path ASC
```

- `desc` reverses every expression of the term except the final path. The `nulls` replacement of the rank-7
  constant is the rank key of §4 (0 or 8 as the direction requires).
- Because each value expression is `NULL` outside its rank, two values of one rank compare only by that rank's
  value: two datetimes at one instant tie and fall through to the next term or the path, whatever their spellings;
  a date-literal text is ordered as text. (0.17 listed the raw columns, so a tie on `sort_at` was broken by
  `v_text`, and a text with a filled `sort_at` sorted among text by its instant; both are reproduced in the test
  evidence below.)
- **Exact numbers.** The evaluator registers an exact decimal comparison: in SQLite a collation `pkf_decimal` over
  exact decimal text and a function `pkf_dec_cmp(a, b)` returning −1, 0 or 1 (application-defined collations and
  functions, [SQLite: Define New Collating Sequences](https://sqlite.org/c3ref/create_collation.html)); in PostgreSQL
  `CASE WHEN o.rank = 2 THEN o.v_exact::numeric END`, exact for every value `numeric` holds (up to 131,072 digits
  before the decimal point and 16,383 after, [PostgreSQL 17 §8.1](https://www.postgresql.org/docs/17/datatype-numeric.html)).
  The route is then `sql` and fidelity `exact`.
- **The residual route.** Without an exact comparison, or when a value lies outside `numeric`'s range, the rank-2
  expression is `CASE WHEN o.rank = 2 THEN o.v_num_key END`. That is exact only when no number in the term has a
  `NULL` key, because an unkeyed number (more than 40 significant digits) can lie between two keyed ones. The
  evaluator therefore first runs, at the same revision, a **probe**: does any candidate that passes the filter have
  `o.rank = 2 AND o.v_num_key IS NULL` for some ordering term? If not, SQL ordering and keyset paging are exact. If
  so, the evaluator MUST NOT page in SQL: it fetches the whole filtered result with its ordering values, sorts it in
  the engine by §4, and pages from that (route `sql+residual`, fidelity `exact+residual`). The probe's answer is a
  property of the revision, so every page of one cursor takes the same route.

**Pagination** compiles to a keyset condition on the same expressions, never to `OFFSET` and never to a row-value
comparison over nullable columns (`(a, b, path) > (?, ?, ?)` drops every row whose `b` is `NULL`; reproduced below).
For a position with, per term *i*, rank key `c_i`, the value `w_i` of rank `r_i` (none for ranks 6 and 7) and path
`c_path`, let `K_i` be term *i*'s rank-key expression, `V_i` its value expression for rank `r_i`, and `≻` be `>` for
an ascending term and `<` for a descending one. The condition is the disjunction, for *i* = 1 … *n*, of

```
E_1 AND … AND E_{i-1} AND ( K_i ≻ c_i  OR  (K_i = c_i AND V_i ≻ w_i) )
```

and finally `E_1 AND … AND E_n AND f.path > :c_path`, where `E_j` is `K_j = c_j AND V_j = w_j` (or `K_j = c_j`
alone for ranks 6 and 7). Within an equal rank key both sides' `V` are non-null, so no comparison meets a `NULL`.
`=` here is ordinary equality on the rank's value; the exact-number route compares rank 2 with `pkf_decimal` (or
`numeric`). The cursor stores `c_i`, `r_i`, `w_i` and `c_path` typed, so the compiler picks `V_i` from the cursor.

**Dialects.** The SQL is written in the SQLite 3.35+ spelling, whose default `BINARY` collation compares UTF-8 bytes,
which is code point order. PostgreSQL MUST run in a database with the `C` collation, as
[Store-SQL §6](pkf-0.18-store-sql.md) requires, so bytes are code points; there, `instr(a, b)` becomes
`strpos(a, b)`, `substr(x, -n)` becomes `right(x, n)`, and the collation clause on rank 2 is replaced by the
`numeric` cast. Any other dialect MUST give code point order and exact decimals to claim `exact`.

**Example.** The query of §3.1 compiles to (SQLite, parameters inlined for reading):

```sql
SELECT f.path
FROM pkf_query1_files f
LEFT JOIN pkf_query1_values o1
  ON o1.path = f.path AND o1.view = 'persisted' AND o1.prop = 'due' AND o1.item_pos = -1
WHERE f.role IN ('note', 'bundle')
  AND EXISTS (SELECT 1 FROM pkf_query1_values v WHERE v.path = f.path AND v.view = 'persisted'
              AND v.prop = 'type' AND v.item_pos = -1 AND v.qkind = 'text' AND v.v_text = 'task')
  AND EXISTS (SELECT 1 FROM pkf_query1_values v WHERE v.path = f.path AND v.view = 'persisted'
              AND v.prop = 'status' AND v.item_pos = -1 AND v.qkind = 'text'
              AND (v.v_text = 'inbox' OR v.v_text = 'active' OR v.v_text = 'waiting'))
  AND EXISTS (SELECT 1 FROM pkf_query1_values v WHERE v.path = f.path AND v.view = 'persisted'
              AND v.prop = 'due' AND v.item_pos = -1 AND v.qkind IN ('date', 'text')
              AND v.d IS NOT NULL AND v.d <= '2026-12-17')
ORDER BY
  COALESCE(o1.rank, 7),
  CASE WHEN o1.rank = 1 THEN o1.v_bool END,
  CASE WHEN o1.rank = 2 THEN o1.v_exact END COLLATE pkf_decimal,
  CASE WHEN o1.rank = 3 THEN o1.sort_at END,
  CASE WHEN o1.rank = 4 THEN o1.v_text END,
  CASE WHEN o1.rank = 5 THEN o1.items END,
  f.title,
  f.path
LIMIT 20;
```

(`{"today": 7}` became `'2026-12-17'` from the captured instant 2026-12-10 in `Europe/Budapest`; the second term
orders by title, a file attribute, which is always text and never missing; fidelity `exact`.)

**Test evidence** (SQLite 3.42.0, Python 3.12, `staged` until the kit's vectors run on a real store; script and
output in the round-13 scratch area, `w3/query_repro.py`):

| Defect in 0.17 §6.1 | 0.17 SQL | 0.18 SQL |
|---|---|---|
| `in_folder: ""` over 36 candidates | 0 matched | 36 matched |
| Equal instant: a date `2026-12-10`, `2026-12-10T00:00:00Z` and `2026-12-10T01:00:00+01:00` | ordered by spelling | tie, ordered by path, as the engine |
| A text `2026-12-10` and a text `Apple` in an untyped property | `Apple` first (`sort_at` leaked into rank 4) | `2026-12-10` first (code point order) |
| `1` < `1.0000000000000000000000000000000000000001` (41 digits, unkeyed) < `2` | unkeyed number first | exact with `pkf_decimal`; by `v_num_key` alone 6 of 6 orderings wrong, so the residual route is required and the probe finds it |
| Keyset paging, page sizes 1, 2, 3, 5, 50, `asc`/`desc` × `nulls` none/first/last | — | every concatenation equals the engine's order |
| Random differential: 300 random vaults × 6 orderings × random page sizes | — | 0 mismatches |
| Row-value keyset `(rank, v_text, path) > (…)` | 24 of 34 rows returned | not used |

PostgreSQL was not run in this round; its rows are `staged`.

### 6.2 Obsidian Bases

The Bases target writes the `filters` of a `.base` file (or a ` ```base ` block) so that a person sees in Obsidian
roughly what a level-1 query selects. Saved views (§7.6) use it, and so does any tool that offers "open this query in
Obsidian". It is written only with the person's consent, like every mirror. PKF never reads a Base back. The syntax is
Obsidian's ([Obsidian Help: Bases syntax](https://help.obsidian.md/bases/syntax),
[Functions](https://help.obsidian.md/bases/functions), [Views](https://help.obsidian.md/bases/views), read on
13 Dec 2026): a filter is a string statement or an object with one of `and`, `or`, `not`, each a list.

**No compiled Base is exact as a whole.** Bases evaluates on the device, in the device's time zone, at render time,
with JavaScript numbers, Obsidian's link resolution (PKF's `navigate`, not `target`), and its own handling of empty
values. Every row below is `staged`: the intended fidelity, to be confirmed by an oracle run in Obsidian before a
claim lists `bases` ([Hosts §2](pkf-0.18-hosts.md)).

| Level 1 | Bases statement | Fidelity and why |
|---|---|---|
| `and`, `or` | `and:`, `or:` lists | exact |
| `not` | `not:` with one item | exact (with one item, "none of" and "not all of" agree) |
| candidates (§2.6) | `file.ext == "md"`, `!file.path.startsWith("plainkeep/")`, `!file.path.startsWith("<templates>/")` | exact; bundle members and bundles as one candidate: approximate |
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
| `in_folder` `""` | no statement | exact |
| `in_folder` other | `file.path.startsWith("Clients/Acme/")` | exact for paths stored in NFC |
| `file` subjects | `file.path`, `file.name`, `file.basename` (title), `file.folder`, `file.ext` | exact for notes; a bundle's title: approximate |
| `"effective": true` | — | **none**: Bases has no display default |
| `order_by` | the view's `sort` list (`property`, `direction`), then `file.path` | approximate: Bases does not use PKF's ranks or code point order |
| `page.size` | the view's `limit` | approximate: no cursor |

**Operators with no Bases equivalent:** `linked_from` and effective subjects. **Operators whose Bases form is always
approximate:** date and datetime comparisons and relative dates (time zone and clock), `ne`, `exists` and `empty`
(empty-value handling), `links_to` (resolution), `has_tag` (inline tags), and ordering.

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

The CEL target writes an expression of mdbase's CEL profile in its query context (mdbase 0.3.0, chapter 10), for the
mdbase mirror ([Hosts §5](pkf-0.18-hosts.md)) and for level 2 (§8). Persisted subjects read `raw.<key>` (mdbase's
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
| `links_to`, `linked_from` | `file.hasLink(link("Projects/Kitchen renovation.md"))`; `asFile()` traversal | approximate: mdbase breaks ambiguous bare links by its own tiebreak ([Hosts §5](pkf-0.18-hosts.md)) |
| `has_tag` | `has(raw.tags) && raw.tags.exists(t, type(t) == string && (t.lower() == "sop" \|\| t.lower().startsWith("sop/")))` | approximate: `lower()` is case mapping, not case folding, and a leading `#` is not stripped |
| `in_folder` `""` | `true` | exact |
| `in_folder` other, `file` subjects | `file.path.startsWith("Clients/Acme/")` | exact for NFC paths |
| `"effective": true` (status) | `record.status` | approximate: the mirror's `read_defaults.status` is the first status, without kind scopes |
| `order_by` | the view's `order_by` | exact for the ranks both define; mdbase also ends with the path tiebreak |

## 7. Saved views

A **saved view** is a query made portable together with how to show it: a level-1 filter, its order, a projection
(which columns, in which order, with which labels) and **presentation hints** (table, cards, gallery, list, board,
calendar, timeline, graph). A saved view is portable semantic state ([Records §11](pkf-0.18-records.md)): it travels
with the vault, survives take-out, and any implementation that claims `views` (§9.2) can evaluate it without the
program that made it. A `.base` file stays a native host format; a saved view compiles into one (§7.6), and nothing
reads a `.base` back. A **dynamic collection** ([Records §9](pkf-0.18-records.md)) is a saved view whose rows are
the collection's members.

### 7.1 Where a saved view lives

A saved view has one of two forms, and both hold the same JSON object (§7.2).

| Form | What it is | Where |
|---|---|---|
| **View artifact** | A UTF-8 JSON file whose name ends in `.view.json`, holding exactly the view object | Conventionally `plainkeep/views/` ([Files §3](pkf-0.18-files.md)), shared and synced; anywhere in the vault is allowed. Referenced from notes, collections or dashboards by an ordinary link to the file |
| **View note** | A Markdown note containing exactly one fenced code block whose info string is `json pkf-view`, holding the view object as pretty-printed JSON (two-space indentation, members in canonical order) | Anywhere. The header and every other byte of the note are the person's: a title, an explanation, an embedded ` ```base ` block generated from the view (§7.6) |

- **Only the view object is authoritative.** A view note with no `json pkf-view` block is not a view note; one with
  more than one, or whose block does not parse, is `view-invalid`: kept as found, reported, never evaluated. A
  ` ```base ` block or a `.base` file generated from a view is a rendering, regenerated, never read.
- A view note is an ordinary note for every other purpose (it is a candidate of queries, it can be linked and
  tagged). Under `plainkeep/` it is a `config` candidate (§2.6).
- Writers edit a view artifact or a view note through Operations like any file. A writer that rewrites a view
  object MUST keep members it does not understand (`x-` members, unknown presentation keys) with their values
  ([Files §13](pkf-0.18-files.md)'s rule that unknown extensions keep their bytes, applied to the JSON value).
- The kit's view schema (`schemas/view-1.json`) validates the object; it is generated from §7.2.

### 7.2 The view object

```json
{
  "pkf_view": 1,
  "title": "Posters to print",
  "description": "Five-star typography posters, newest first.",
  "query": {
    "pkf_query": 1,
    "where": {"and": [{"field": "rating", "gte": 5}, {"has_tag": "typography"},
                      {"field": "kind", "eq": "poster"}]},
    "order_by": [{"field": "captured", "direction": "desc"}]
  },
  "projection": [
    {"file": "title", "label": "Poster"},
    {"field": "rating"},
    {"field": "captured", "label": "Captured"},
    {"field": "source"}
  ],
  "presentation": {
    "kind": "gallery",
    "cover": {"field": "file"},
    "size": "medium",
    "fallback": ["cards", "list"]
  },
  "page_size": 60
}
```

| Member | Required | Meaning |
|---|---|---|
| `pkf_view` | yes | The view format version, `1` |
| `title` | no | A name for people, at most 200 characters |
| `description` | no | Longer text for people |
| `query` | yes | A level-1 query object (§3.1) **without** `select`, `page`, `snapshot`, `read_mode` and `timezone`: the evaluating caller supplies those. Its `where`, `order_by`, `include` and `effective_values` are the view's. A level-2 member is `query-level-unsupported` |
| `projection` | no | The columns, in display order: each `{"field": "<key>"}` or `{"file": "<attribute>"}`, with an optional `label` (at most 100 characters) and optional `"effective": true`. Default: the title only. At most 64 entries. The evaluator derives the query's `select` from the `field` entries |
| `presentation` | no | Presentation hints (§7.4). Default `{"kind": "table"}` |
| `page_size` | no | The preferred page size, 1–1000 |
| `x-…` | no | A tool's own data. MUST NOT change rows, order or projection |

A member not in this table is `view-invalid` (reason `unknown-member`). The view object is at most 1 MiB in canonical
form.

### 7.3 Evaluating a view

A view is evaluated by building the query of §3.1 from it: the view's `query`, plus `select` derived from
`projection`, plus the caller's `page`, `timezone` and `read_mode`. Its rows and order are exactly that query's,
every rule of §§2–5 applying. Presentation never changes which rows are returned or their order (§7.4).

**The view digest** is `sha256:` of the canonical JSON ([Files App. C](pkf-0.18-files.md)) of the view object
without `title`, `description` and `x-` members. A result evaluated from a view carries it in `meta.view`, and a
cursor issued for it binds it with the query digest.

### 7.4 Presentation hints

Presentation hints say how a person would like the rows shown. They are **hints**: a surface that cannot show a kind
uses the view's `fallback` list in order, then `table`, then `list`, and reports `view-presentation-fallback`
(info). A terminal shows a gallery as a list. An unknown `kind` or an unknown hint member is ignored the same way
(the smallest safe scope: an unknown presentation hint never fences anything).

| `kind` | Hint members | Meaning | Default fallback |
|---|---|---|---|
| `table` | `widths` (map of column index to a relative width) | One row per record, one column per projection entry | — |
| `list` | `primary` (a projection entry, default the title), `secondary` (one or more entries), `marker` (`bullet`, `number`) | One line per record | `table` |
| `cards` | `cover` (`{"field": k}`: a link, an image path or an asset; `{"file": "path"}` for an asset row itself), `title`, `subtitle` | A grid of cards | `list` |
| `gallery` | `cover` (as cards, expected), `size` (`small`, `medium`, `large`), `fit` (`cover`, `contain`) | A grid dominated by images | `cards` |
| `board` | `group_by` (`{"field": k}`, a scalar property), `group_order` (list of values; `null` for records without a value), `hide_empty` | Columns of cards by the property's value | `list` |
| `calendar` | `date` (`{"field": k}` of kind date or datetime), `end` (optional field), `zone` (`query` or `vault`) | Records placed on days | `list` |
| `timeline` | `start`, `end` (fields of kind date or datetime), `lane` (optional field) | Records as spans along time | `list` |
| `graph` | `edges` (`"links"` for every link occurrence, or a list of `{"field": k}` link properties), `include_external` (boolean) | Records as nodes, links among the rows as edges | `list` |

- **Grouping is presentation.** A `board` partitions the rows by `group_by`'s value for display; within a column the
  rows keep the query's order; a row whose value is a list appears in one column per item. A `calendar` or
  `timeline` places rows by their values; rows without a valid value are shown in an "undated" group. None of them
  changes `meta.total` or the rows of a page. Level-2 grouping and summaries (§8) are query semantics; these hints
  are not.
- A hint that names a field not in the projection reads it anyway (the evaluator adds it to `select`); one that
  names a field of the wrong kind (a `calendar.date` on text) is ignored with `view-presentation-fallback`.
- `graph` edges are read from `links_to` semantics (`target`, never `navigate`), among the returned rows only unless
  `include_external` is true.

### 7.5 Saved views and authority

Evaluating a view is a `query` with the evaluating principal's authority (§2.5): a shared view never widens what a
person can see, and two people evaluating one view can see different rows. A view that is part of a sharing closure
([Policy §6](../engine/policy-1.md)) is shared as its object; the rows it would return are not part of it. A view
causes no effect: a "run this view as a batch" action is a plan with a predicate precondition (§5.4).

### 7.6 Compiling a view to `.base`

A view compiles to an Obsidian `.base` file (or a ` ```base ` block in its view note): the query's filter by §6.2,
`order_by` to the view's `sort`, the projection to `order` with `properties.<key>.displayName` from labels,
`page_size` to `limit`, and the presentation kind to a Bases layout. It is written only with the person's consent,
regenerated from the view, and never read back. The compiler returns an **approximation report**: the query's
fidelity report (§6) plus one entry per presentation member.

| View `kind` | Bases view `type` ([Bases views](https://help.obsidian.md/bases/views), read 13 Dec 2026) | Fidelity |
|---|---|---|
| `table` | `table` (Obsidian 1.9) | exact presentation |
| `list` | `list` (1.10) | exact presentation |
| `cards` | `cards` (1.9); `cover` to the cards view's image property | approximate: the image property's key is unmeasured (`staged`) |
| `gallery` | `cards` with the image property | approximate: no gallery size or fit |
| `board` | `kanban` (1.14) with `groupBy: {property: <key>, direction: ASC}` and `groupOrder` from `group_order` | approximate: Bases groups list-valued properties by its own rule (unmeasured) |
| `calendar` | no core layout: `table` with the date column first | approximate, reported |
| `timeline` | no core layout: `table` sorted by `start` | approximate, reported |
| `graph` | no core layout: `table` | approximate, reported |

A presentation entry weaker than exact is reported with `view-compile-approximate` (info); the filter's own
approximations with `query-compile-approximate` (§6). A view whose filter has a part of fidelity `none`
(`linked_from`, an effective subject) is refused with `query-compile-unsupported` unless the caller allows dropping.

**Example.** The view of §7.2 compiles to:

```yaml
filters:
  and:
    - 'file.ext == "md"'
    - '!file.path.startsWith("plainkeep/")'
    - 'rating >= 5'
    - 'file.hasTag("typography")'
    - 'kind == "poster"'
properties:
  file.name:
    displayName: Poster
  captured:
    displayName: Captured
views:
  - type: cards
    name: Posters to print
    order:
      - file.name
      - rating
      - captured
      - source
    sort:
      - property: captured
        direction: DESC
    limit: 60
```

Approximation report: `has_tag` approximate (inline tags), ordering approximate, presentation `gallery` → `cards`
approximate (no size or fit; image property `staged`).

## 8. Level 2 (reserved)

Level 2 is reserved in 0.18. It will adopt mdbase's query profile where that costs PKF nothing:

- **CEL filters and projections** (`where_cel`, `projections`), the mdbase CEL profile unchanged, including its regex
  profile for `matches`;
- **selection expressions, grouping and summaries** (`select` objects, `group_by`, `summaries`), as query
  semantics: they change the rows returned, unlike the presentation grouping of §7.4;
- **body text predicates**;
- **dataset rows** as candidates ([Records §7](pkf-0.18-records.md)), once datasets have a stable row identity and an
  indexing definition;
- **saved views holding level-2 queries**, in the same view object with `pkf_view: 2`.

The query-object members `where_cel`, `projections`, `group_by`, `summaries` and `views` are reserved; a level-1
evaluator refuses them with `query-level-unsupported`. The claim `query-2` is reserved and is not in the claim set of
0.18. Entry conditions: a named consumer (a saved view in an application, or the mdbase mirror), an oracle corpus run
against a CEL implementation, and a rule for which level-2 expressions compile to SQL over the public views. Until
then no PKF implementation needs a Bases or CEL evaluator.

## 9. Claims and diagnostics

### 9.1 The claim `query-1`

An implementation that claims `query-1` (part "query 0.18") MUST evaluate every level-1 query of the vectors with the
same rows, the same order, the same `meta.total`, the same `meta.result_digest` and the same diagnostics: the grammar
(§3.2), the typing and comparison rules (§§3.5–3.6, using the physical datatypes when it also claims `types`, and the
value-model kinds otherwise), missing and null (§3.8), the order with its rank-specific comparison (§4), cursors bound
to a revision and continued at-revision (§5.1), the read modes it states (§2.2; `current` is required, `eventual` and
`at-revision` are profiles), authorisation before evaluation where it serves more than one principal (§2.5), and the
captured instant and zones (§2.3–2.4).

A claim states what it offers beyond that core with **profiles** and **limits**, in the grammar of
[Conformance §2](pkf-0.18-conformance.md) (profile ids `<kind>:<name>`, limits `{id, value}` objects whose ids this part
defines):

| Profile | Adds |
|---|---|
| `read-mode:eventual`, `read-mode:at-revision` | The read modes beyond `current` (§2.2) |
| `target:sql-sqlite`, `target:sql-postgresql` | The SQL compilation of §6.1 against the `pkf_v1_*` views in that dialect |
| `target:bases` | The Bases compilation of §6.2 (`staged` until the Obsidian oracle run) |
| `target:cel` | The CEL compilation of §6.3 |

| Limit id | Value |
|---|---|
| `fidelity` | Per target profile, the best fidelity it reaches: `exact`, `exact+residual` or `approximate` (§6) |
| `max_depth`, `max_predicates`, `max_list`, `max_order_terms`, `max_select`, `max_page`, `max_digits` | Values above the minimums of §3.9 |

```yaml
  - claim: query-1
    part: "query 0.18"
    profiles: [read-mode:eventual, read-mode:at-revision, target:sql-sqlite, target:sql-postgresql, target:bases]
    limits:
      - {id: fidelity, value: {target:sql-sqlite: exact, target:sql-postgresql: exact+residual, target:bases: approximate}}
      - {id: max_page, value: 1000}
```

The kit's `pkf` script MAY implement `query-1` (Python's standard `zoneinfo` needs the system's IANA database; where
it is missing, the script accepts only `UTC` and reports `query-timezone-invalid` for any other zone).

### 9.2 The claim `views`

An implementation that claims `views` (part "query 0.18") also claims `query-1` and MUST: find and parse both forms
of §7.1 and refuse invalid ones with `view-invalid`; evaluate a view exactly as its query (§7.3), including the view
digest; apply presentation fallbacks and report them (§7.4); keep unknown members when it rewrites a view object
(§7.1). With the profile `target:bases` it also compiles views to `.base` with the approximation report of §7.6; that
profile is `staged` until the Obsidian oracle run confirms §§6.2 and 7.6. The kit's runner evaluates queries and
views through the function `query.evaluate` ([Conformance §5](pkf-0.18-conformance.md)).

### 9.3 Vectors

Vectors go to the kit's `vectors/query/` and `vectors/views/`: a fixture vault (`vectors/query/vault/`, in both link
styles, with a manifest naming `Europe/Budapest`), queries, the captured instant each runs at (supplied by the
runner), the principal and its scope where relevant, and the expected rows, order, totals, result digests, pages and
diagnostics. All are `staged` until an implementation runs them. They cover:

- each operator on each query kind, and on missing, null, `""`, `[]` and unsupported values (§3.8's table);
- exact decimals: `017`, `0x1F`, `1e3`, `12.50`, a quoted `12345678901234567890` in a `number` property, a
  non-portable unquoted number, and numbers of 41, 42 and 1,000 significant digits interleaving keyed ones, in
  predicates and in ordering, each on the exact and the residual route;
- dates and datetimes: invalid dates in a `date` property, the literal rule in a vault without types, floating
  datetimes across the Budapest daylight-saving gap (2026-03-29 02:30) and overlap (2026-10-25 02:30), zoned values,
  and a vault without `timezone`;
- **equal instants**: a date and two differently spelled datetimes at one instant, tied and ordered by path in both
  directions and across a page boundary;
- **rank isolation**: a date-literal text among other texts in an untyped property, ordered by code point;
- `today` at the date line: the same instant with `Pacific/Kiritimati` and `Pacific/Pago_Pago`; month clamping
  (`{"today": {"months": 1}}` on 31 January) and February 29;
- text order by code point: `Z` < `a` < `é` < `𝔸`, a decomposed `é`, and a JavaScript UTF-16 trap (U+FF5E against
  U+1F600);
- `has_tag` with `Straße`/`STRASSE`, `#work` and `work/clients`; `in_folder` with `""` (every candidate), `Work` and
  `Workshop`;
- `links_to` and `linked_from` with an ambiguous bare link (no match), a path link, an id, a bundle main document, a
  target that does not exist (refused) and a target the principal may not see (refused identically);
- candidates with and without each `include` value, a native-layout bundle (an Agent Skill folder), an asset record
  and its asset;
- the path tiebreak under `asc` and `desc`, `nulls` overrides, and three pages whose concatenation equals the full
  result, then the same cursor after an edit (same pages, same total, same result digest), after the snapshot expired
  (`query-cursor-expired`), with another principal (`query-cursor-mismatch`) and with a changed page size (same
  continuation);
- read modes: `current` behind the index (wait, then `index-stale`), `eventual` with `meta.behind`, `at-revision` of
  a retained and of a collected revision, `live` (refused);
- an effective `status` query (marked, and refused as a plan's selection); a predicate precondition re-evaluated after
  a concurrent insert;
- the SQL compilation of every vector, run on SQLite and PostgreSQL against the `pkf_v1_*` views, giving identical
  rows, order and digests to the evaluator; the Bases and CEL compilations with their expected fidelity reports;
- views: both forms, an invalid block, two blocks, unknown members kept on rewrite, each presentation kind with its
  fallback, and each `.base` compilation with its approximation report.

### 9.4 Diagnostics

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `query-invalid` | error | refuse | The query object breaks §3: `reason` is `unknown-member`, `bad-predicate`, `bad-operand`, `null-operand`, `floating-operand`, `bad-order`, `bad-page` or `bad-read-mode` |
| `query-level-unsupported` | error | refuse | A level-2 member (§8), or the reserved `include` value `dataset-rows`, in a level-1 query |
| `query-limit` | error | refuse | The query exceeds the evaluator's limits (§3.9) |
| `query-timezone-invalid` | error | refuse | `timezone` is not a known IANA identifier |
| `query-target-missing` | error | refuse | A `links_to` or `linked_from` target names nothing, names something the principal may not see, or names a contested id |
| `query-read-mode-unsupported` | error | refuse | The evaluator does not offer the requested read mode (`live` always, at `query-1`) |
| `query-snapshot-unavailable` | error | refuse | `at-revision` names a revision the evaluator cannot read (never existed, collected, or another interpretation) |
| `query-cursor-mismatch` | error | refuse | A cursor the evaluator did not issue, or one used with another query, vault or principal |
| `query-cursor-expired` | error | refuse | The cursor's revision can no longer be read at its interpretation |
| `query-effective-in-effect` | error | refuse | An effective result used as the selection of an operation with effects (§5.4) |
| `query-kind-mismatch` | info | report | A predicate met incomparable values on some candidates (aggregated) |
| `query-floating-time` | warning | report | A floating datetime in a vault with no `timezone` was compared as text |
| `query-compile-approximate` | info | report | A compiled query is weaker than `exact+residual`; the fidelity report says where |
| `query-compile-unsupported` | warning | refuse | A predicate has no equivalent in the target (§6) |
| `view-invalid` | error | refuse | A view note with several `json pkf-view` blocks or one that does not parse, or a view object that breaks §7.2 (`reason`: `unknown-member`, `bad-projection`, `bad-presentation`, `query-member`, `too-large`) |
| `view-presentation-fallback` | info | report | A surface showed the view with a fallback kind, or ignored an unknown or unusable hint (§7.4) |
| `view-compile-approximate` | info | report | A view's presentation compiled to `.base` weaker than exact (§7.6) |

Storage's `index-stale` (refuse) is reported, not owned, when a `current` read cannot catch up (§2.2).

## 10. Changes from 0.17

Relative to [Query 0.17](pkf-0.17-query.md), answering the decisions of 13 Dec 2026 ([Page 39](../pages/39-review-response.md)).

### Changed

- **The SQL target reads the public read views** `pkf_v1_state`, `pkf_v1_files`, `pkf_v1_notes`,
  `pkf_v1_properties`, `pkf_v1_items`, `pkf_v1_links` instead of `pkf-store/2`'s physical tables, so it runs on any
  store or SQLite snapshot export that publishes them (§6.1) (R202).
- **Helper tables renamed and namespaced**: `query_files` and `query_values` become the rebuildable projection
  `pkf_query1_files` and `pkf_query1_values`, with a `pkf_query1_state` row naming
  the revision and interpretation they were built from; they may be temporary tables (§6.1) (R241, R212).
- **`in_folder: ""` compiles to TRUE** in SQL, to no statement in Bases and to `true` in CEL; it matches every
  candidate as §3.7 always said (§§3.7, 6) (R241).
- **Ordering is rank-specific**: two values of one rank compare only by that rank's value; equal date and datetime
  instants tie and fall to the path; `sort_at` is filled only for dates and datetimes; the literal rule does not apply
  to ordering; the SQL uses one value expression per rank, null outside it (§§4, 6.1) (R241).
- **Exact-number ordering** uses a registered `pkf_decimal` collation (SQLite) or `numeric` (PostgreSQL); without
  them a probe decides between SQL paging and a residual engine sort of the whole filtered result, the same for
  every page of a cursor; residual predicates page by re-check (§6.1) (R241).
- **Cursors** continue at-revision, bind the vault, the principal's scope, the interpretation digest and `tzdata`
  besides 0.17's members, define "after a position" exactly, compile to a null-safe keyset disjunction, allow a
  changed page size, and keep `meta.total` and `meta.result_digest` fixed across pages (§§3.1, 5.1, 6.1) (R241, R206).
- **The query digest** leaves out the whole `page` member, not only `page.cursor` (§3.1) (R241).
- **The snapshot** at a database store is a published revision (`store_id`, `generation`, `sequence`) rather than a
  head's manifest; the result reports it in `meta.revision` (§§2.1, 5.2) (R192).
- **Query kinds** come from the vault-wide physical datatype of a property, separate from type-local vocabularies and
  contract semantics (§3.5) (R181).
- **Candidates** follow Records: bundles recognised by any route (including native Agent Skill layouts), asset
  records, and dataset rows excluded (§2.6) (R171, R173, R174, R186).
- **Queries and effects**: a selection that drives a plan is recorded as a predicate or uniqueness precondition and
  re-evaluated at commit (§5.4) (R211).
- **Part references** follow the 0.18 document set: Inventory for tree hashes, Storage for revisions and projections,
  Store-SQL for the views and the number key, Records for ids, bundles, assets and collections (R191, R240).

### New

- **Read modes** `at-revision`, `current`, `eventual`, `live` for query results, the member `read_mode`, and the
  result members `meta.revision`, `meta.read_mode`, `meta.behind`, `meta.interpretation`, `meta.result_digest`,
  `meta.route`, `meta.view` (§§2.2, 5.2) (R212).
- **Authorisation before evaluation**: withheld entries are not candidates, targets or counts (§2.5) (R206).
- **§7 Saved views**: the view object, the view artifact (`*.view.json`, conventionally in `plainkeep/views/`) and
  the view note (`json pkf-view` block), the view digest, presentation hints (table, cards, gallery, list, board,
  calendar, timeline, graph) with fallbacks, authority, and compilation to `.base` with an approximation report
  (R179, R176, R237).
- **The claim `views`**, and the profiles `read-mode:*` and `target:*` with the limit `fidelity` for both claims (§§9.1–9.2) (R167, R179).
- **Diagnostics** `query-read-mode-unsupported`, `query-snapshot-unavailable`, `view-invalid`,
  `view-presentation-fallback`, `view-compile-approximate`; `query-invalid` gains reason `bad-read-mode` (§9.4).
- **Test evidence** for each round-13 SQL defect and its fix on SQLite (§6.1) (R241).

### Removed

- **Saved views belonging only to each host**, and "view records" as a level-2 item: saved views are level-1 portable
  artifacts now (§7); `.base` files remain the host's native format (R179).
- **The direct dependency on `pkf-store/2` tables** (`entries`, `notes`, `note_props`, `note_items`, `links`) (R202).
- **The unqualified helper names** `query_files`, `query_values` (R241), and the helper `query_link_props`, because
  `pkf_v1_links` carries `prop` and `item_pos` (R202).
