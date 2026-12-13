---
doc: pkf-0.16-types
title: "PKF 0.16 · Types"
kind: spec
status: superseded
superseded_by: pkf-0.18-types
supersedes: pkf-0.15
date: 2026-12-10
---
# PKF 0.16 · Types

**Status:** superseded by [Types 0.18](pkf-0.18-types.md) · **Date:** 10 Dec 2026 · **Part of:** [PKF 0.16](pkf-0.16.md) and, unchanged, [PKF 0.17](pkf-0.17.md) · **Replaces:** [PKF 0.15](pkf-0.15.md) §§16–22

**See also:** [PKF Essentials 0.16](pkf-essentials-0.16.md) · [Core r16](../engine/core-r16.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Files](pkf-0.16-files.md) · [Operations](pkf-0.16-operations.md) · [Query](pkf-0.16-query.md) · [Storage](pkf-0.16-storage.md) · [Conventions](pkf-0.16-conventions.md) · [Hosts](pkf-0.16-hosts.md) · [Capabilities](pkf-0.16-capabilities.md)

This part says what a **type** is: a note in `plainkeep/types/` that tells people, agents and programs what records
of one kind hold, how they are created and what they mean. It defines type notes, the datatypes and their value
grammar, the three views of a value (persisted, effective, projected), creation defaults and computed inverses,
the normative projection of a type to JSON Schema 2020-12, templates and generated names, bundles (read-only) and
collections, the behaviour keys, how a type is added and changed, and the library with its lock. It is for anyone
who validates typed notes or builds forms, tool schemas or mirrors from them. It carries one claim, `types`
(§11). It depends on [Files](pkf-0.16-files.md). The key words MUST, SHOULD and MAY follow RFC 2119.

## 1. Scope

**Types is a feature.** A vault turns it on in its manifest (§2). A vault without it is complete: every rule of
Files holds, and a `type` property is an ordinary property.

**A type never moves a file.** It says where plainkeep *creates* new records of the type, which template makes
them, what they must hold, and which parts lock in which status. A record may live in any folder. Moving it, or
changing its `type`, is an edit and nothing else ([Files §13](pkf-0.16-files.md)).

**A type note is data, and it is valid on its own.** Everything a type does is a key in its type note, defined
once here, so another implementation reads the same note and enforces the same things. Conventions give some keys
their meaning (`max_words`, `sealed`, `derived`; [Conventions](pkf-0.16-conventions.md)); a type note that uses
such a key lists the convention in `uses`.

**Type notes stay flat.** A type note is an ordinary note whose header holds only flat values (text, numbers,
booleans, null, lists of these), so Obsidian's Properties view and any Markdown editor can read and edit it. The
shorthand (`"start: datetime"`, `"people: links(person)"`) is the authored form. JSON Schema is a projection
computed from it (§6), never a second authored form.

**Terms used in this part.**

| Term | Meaning |
|---|---|
| Type note | The note `plainkeep/types/<name>.type.md` that defines a type. (0.15 called it a *contract*. 0.16 says *type note*, because *contract* is kept for application contracts, deferred in §10.5) |
| Active type note | A type note in a vault with `types` enabled that passes every error check of §9.3 and is not held (§5.5) |
| Record | A note with an active type or PKF identity ([Files §5](pkf-0.16-files.md)) |
| Vocabulary | The vault-wide map from property name to datatype, the union of the active type notes' declarations (§4.4) |
| Declaration | One entry of `properties`, `required`, `statuses`, `kinds`, `defaults` or `inverses` |
| Persisted, effective, projected value | The three views of a value (§5) |
| Typed validation | Checking a record against its active type note (§4, §9) |

## 2. Turning types on

The manifest's `features` list enables types with `types` (or `types@0.16`; [Files §4](pkf-0.16-files.md)).
Enabling it is an activation: it is previewed and needs the person's consent. The preview lists:

- every type note already in `plainkeep/types/`, with the result of its checks (§9.3);
- every note whose `type` names an active type note, which typed validation will now read, with its diagnostics;
- every note whose `type` names no type note (`type-absent`, a warning; the note keeps its bytes);
- the starter set the person may install (§10.3), each type note and template it would write, and any file
  already at one of those paths (a collision the person resolves; nothing is overwritten);
- every folder that would become a bundle (§8.1).

Confirmation applies to what was previewed. If those inputs change before commit, a new preview is shown. Each
note keeps its bytes; enabling types writes only the files the person approved.

**After activation.** A note's `type` is interpreted when its value is the `name` of an active type note. Until
then it is an ordinary property. A note's `status` is interpreted only by an active type note, for the note's kind
(§3.3, §5.3). An unrecognised status stays in the file and is diagnosed (`status-value`).

**Write fence.** An implementation that does not implement `types` MUST still read the vault under Files and
SHOULD say that it ignores `types`. It MUST NOT create, retype or apply a behaviour key to a record whose type
note is active; other notes it may write under Files and Operations. An implementation that implements `types`
but not a convention a type note lists in `uses` fences only the records of that type.

## 3. Type notes

### 3.1 Where and what

A type is the note `plainkeep/types/<name>.type.md` with `type: type` in its header. The dotted suffix (like
Excalidraw's `.excalidraw.md`) keeps a bare `[[Meeting]]` from ever reaching the type note. A type note has two
halves: a **syntactic part** (the header, which programs check) and a **semantic part** (the body, which explains
to people and agents what the type means).

```yaml
---
type: type
name: meeting
folder: Meetings
template: "[[/templates/Meeting template]]"
name_format: "{date} {title}"
ids: on-reference
statuses:
  - scheduled
  - held
  - cancelled
required:
  - start
properties:
  - "start: datetime"
  - "people: links(person)"
  - "projects: links(project)"
uses:
  - action
library: meeting@2
---
```

A type exists when its file is a valid note whose header is a valid type note. Nothing else registers it.

### 3.2 Header keys

| Key | Meaning |
|---|---|
| `name` | The type's name, the value records carry in `type`. A value of the grammar of §4.2 that is also a portable file name ([Files §8.1](pkf-0.16-files.md)); the file name is `<name>.type.md` |
| `folder` | Where plainkeep creates new records of the type. Several types may share one; nothing is ever moved into or out of it. A portable name |
| `template` | The type's template file, in path form (§7) |
| `name_format` | How plainkeep names a new record (§7.3). Default `{title}` |
| `ids` | `required`: plainkeep gives each record an id when it creates or first acts on it; `on-reference` (default): only when a durable reference needs one ([Files §12](pkf-0.16-files.md)). (Not `id`: a type note is a note, and `id` in its header is its own identity) |
| `statuses`, `kinds` | Allowed `status` and `kind` values (§3.3). A status may be scoped to kinds (`archived @area`) |
| `required` | Properties every record MUST have (§4.5); `name @kind` requires it only for those kinds |
| `properties` | Property declarations, `"name: datatype"`, optionally ` @kind1,kind2` to allow the property only for those kinds (§4) |
| `defaults` | `"<key>: <value>"` creation values for records plainkeep creates (§5.3) |
| `inverses` | `"<property>: <inverse name>"` pairs naming the computed inverse of a link property (§5.4) |
| `append_only` | Body sections whose lines are only ever added (§9.1) |
| `frozen`, `frozen_from` | Sections and keys that a status locks (§9.1) |
| `unique` | Properties whose value is unique among the type's records where present (§9.1) |
| `suffixes` | Dotted suffixes in names that plugins write (`excalidraw`; [Conventions §5](pkf-0.16-conventions.md)) |
| `uses` | The conventions whose keys the type note uses |
| `library` | Where the type came from (`meeting@2`), when it came from the library. The lock (§10.2) records its digests |
| `bundle` | The main file name that makes a folder one record of this type (`SKILL.md`; §8.1) |
| `icon`, `color`, `label`, `order` | Presentation hints for any host: an icon name (Lucide or Phosphor, kebab case), a color name, the plural label for lists and sidebars, a sort position among types |
| `display` | The properties a list or table view of the type shows, in order |

Conventions add keys of their own. A key a reader does not know is kept and ignored, like any unknown key
([Files §5](pkf-0.16-files.md)), except the reserved keys below.

**Reserved keys.**

| Key | Rule |
|---|---|
| `schema` | Never a type-note key: JSON Schema is a projection (§6), not an authored form. Its presence is `type-invalid` (reason `schema-key`) |
| `implements` | Reserved for application contracts (§10.5). Kept, ignored, reported `type-key-reserved` |
| `storage` | Retired with the `tables` capability. Kept, ignored, reported `type-key-reserved` |

**Every value is flat.** Each key above holds a scalar or a list of scalars in the Files value model ([Files
§6.1](pkf-0.16-files.md)). A nested list or map, or any other `unsupported-value`, in a key this part defines makes
the type note `type-invalid` (reason `nested-value`). Lists are block or flow lists; writers keep the style a key
already has ([Files App. H5](pkf-0.16-files.md)).

**Presentation hints describe, never decide.** `icon`, `color`, `label`, `order` and `display` tell a host how the
type may look. They have no effect on validation, identity, placement or the hash of any record, and a host may
ignore them. A host profile ([Hosts](pkf-0.16-hosts.md)) says which of them the host reads, and how plainkeep
mirrors them into the host's own settings when the host keeps them elsewhere.

Editing a hint, a default or an inverse changes the type note's own content hash. It changes no record of the
type. Editing a type note never changes a record's hash ([Files §7](pkf-0.16-files.md)).

### 3.3 Kinds and statuses

**Kinds are metadata.** A kind shares the whole type. A different lifecycle is a different type (§9.2).

- `kinds` lists the allowed values of `kind`. Each is a value of §4.2.
- `statuses` lists the allowed values of `status`, **in order**: the order is the status order used by
  `frozen_from` (§9.1) and by the display default (§5.2). Each entry is a value of §4.2, optionally followed by
  ` @` and a comma-separated list of kinds (`idea @project,goal`), with no space after a comma. A scoped status
  applies only to records of those kinds. An unscoped status applies to every record, including one with no kind.
  A scoped status never applies to a record with no kind.
- The **applicable statuses** of a record are the entries of `statuses` that apply to its kind, in order. The
  **first applicable status** is the first of them. A type with no `statuses`, or a kind with no applicable
  status, has none.

A scope that names a kind the type does not list is `type-invalid` (reason `kind-scope`).

### 3.4 The semantic part

The body has two sections, and a type note without them is refused (`type-invalid`, reason `semantic-missing`):

- `## Meaning`: what a record of this type is;
- `## Not this`: each neighbouring type, and when to use it instead.

These are how a reader, and above all an agent, chooses a type: it reads `plainkeep/types/` and picks by
`## Meaning` and `## Not this`, instead of making a near-copy. Core's `types()` returns them (Core r16 §11.1).

## 4. Datatypes and the value grammar

### 4.1 Property declarations

A property declaration is a YAML string in `properties`:

```
declaration  = prop-name ": " datatype [ " @" kind-list ]
kind-list    = value *( "," value )
datatype     = "text" / "number" / "boolean" / "date" / "datetime" / "url" / "email" / "list" / "file"
             / "enum(" value-list ")" / "set(" value-list ")"
             / "link(" type-ref ")" / "links(" type-ref ")"
value-list   = value *( ", " value )
type-ref     = value / "any"
prop-name    = value, not starting with "_"
```

A `required` entry is `prop-name [ " @" kind-list ]`. Spaces are exactly as shown: one after `:`, one after each
`,` in a value list, none after a `,` in a kind list. Datatype words are lowercase. Anything else is `type-invalid`
(reason `bad-declaration`).

A declaration MUST NOT name a core key ([Files §5](pkf-0.16-files.md): `type`, `id`, `kind`, `status`, `aliases`,
`tags`, `cssclasses`, `created`, `updated`, `description`, `author`, `external_ids`, `derived_from`,
`generated_by`) (`type-invalid`, reason `core-key`) or a key starting with `_` (`reserved-key`).

### 4.2 The value grammar

One grammar governs every name and value a type note declares: type names, property names, kinds, statuses,
`enum` and `set` values, and inverse names. A **value** is:

- 1 to 64 Unicode code points (counted as code points, not bytes or UTF-16 units);
- each code point is a letter (General Category `Lu`, `Ll`, `Lt`, `Lm` or `Lo`), a decimal digit (`Nd`), `-`
  (U+002D), `_` (U+005F), `.` (U+002E) or a space (U+0020), per Unicode 16.0 (the version Files pins);
- with no leading or trailing space.

Nothing else: no `/`, no `,`, no `:`, no `@`, no `(` or `)`, no combining marks. A letter with a diacritic is
written precomposed (NFC): `café` with U+00E9 is a value; `café` spelled `e` + U+0301 is not, because U+0301 is a
mark (`Mn`), and is `type-invalid` (reason `value-grammar`), which tells the author to write it composed.

**Duplicates and empties are refused.** In one type note, a value listed twice in one `enum(…)` or `set(…)`, a
status or kind listed twice, a property declared twice in `properties`, a key named twice in `required`,
`inverses` or `defaults`'s keys (`default-duplicate` for `defaults`), and an empty `enum()` or `set()` are
`type-invalid` (reasons `duplicate-declaration`, `empty-declaration`). Values compare by exact code points.

**Values in records are text.** A record's value for an `enum` or `set` property, a `status` and a `kind`
matches a declared value only when it is text in the Files value model and equal to it by exact code points: no
case folding, no trimming, no normalisation. `status: true` is a boolean and never equals a declared `true`;
writers write such a value quoted (`"true"`), as Files' quoting rules require.

**The vector `set(café, work)`** (kit `vectors/types/value-grammar/`, `staged`):

| Input | Result |
|---|---|
| Declaration `"contexts: set(café, work)"`, `café` precomposed | Valid; two values |
| Same declaration with `café` as `e` + U+0301 | `type-invalid`, reason `value-grammar` |
| `"contexts: set(café, café)"` | `type-invalid`, reason `duplicate-declaration` |
| `"contexts: set(café,work)"` (no space) | `type-invalid`, reason `bad-declaration` |
| Record `contexts: [café, work]` | Valid |
| Record `contexts: [work, café]` | Valid; same set, different bytes and content hash |
| Record `contexts: [Café]` | `set-value` |
| Record `contexts: [café, café]` | `set-duplicate` |
| Record `contexts: [café]` with `café` decomposed | `set-value` (records compare exactly) |

### 4.3 Datatypes

Datatypes **validate**: they never change how a value is stored or hashed. A value that fails its datatype keeps
its bytes and is reported (`datatype-mismatch`, unless a more specific code is named).

| Datatype | Valid persisted value |
|---|---|
| `text` | Any scalar: text, number, boolean |
| `number` | A number; or a quoted string whose text is a number that is not portable ([Files §6.1](pkf-0.16-files.md)). Any other quoted string is `datatype-mismatch`, and the string is kept |
| `boolean` | `true` or `false` |
| `date` | Text of the form `date` below |
| `datetime` | Text of the form `datetime` below |
| `url` | Text: a scheme (an ASCII letter, then ASCII letters, digits, `+`, `-` or `.`), `:`, then one or more code points none of which is white space (Unicode `White_Space`) or a control character (`Cc`) |
| `email` | One string of at most 254 bytes in UTF-8 with exactly one `@`, no white space (`White_Space`) or control characters (`Cc`), a non-empty local part, and a domain part that contains a `.` and does not start or end with one. Nothing else is checked: not deliverability and not internationalized-domain rules |
| `enum(a, …)` | Text equal to one declared value (`enum-value` otherwise) |
| `set(a, …)` | A list whose items are text from the declared values. A repeated item is `set-duplicate`, an undeclared item `set-value`; both keep the bytes. Stored order is kept and is part of the content hash, but validation and queries treat the value as a set |
| `list` | A list of scalars |
| `link(t)` | One link, quoted, in a form of [Files §9.1](pkf-0.16-files.md), whose `target` ([Files §9.3](pkf-0.16-files.md)) is one record of type `t` (any record for `any`) |
| `links(t)` | A list of such links |
| `file` | One reference to an asset: a quoted link whose `target` is an asset, or a declared-root reference `root:<root>/<path>` ([Files §10](pkf-0.16-files.md)) |

Null is the empty value of every datatype: a property that is present and null is valid unless it is required
(§4.5).

**Date and time forms.**

```
date      = year "-" month "-" day          ; 4DIGIT "-" 2DIGIT "-" 2DIGIT
datetime  = date "T" hour ":" minute [ ":" second [ "." 1*9DIGIT ] ] [ zone ]
zone      = "Z" / ( "+" / "-" ) hour ":" minute
```

`year` is 0001–9999, `month` 01–12, `day` a day that exists in that month of the proleptic Gregorian calendar,
`hour` 00–23, `minute` and `second` 00–59 (no leap second). `T` and `Z` are uppercase. A `datetime` without a
zone is **floating**: a clock time whose instant depends on a time zone ([Query §2](pkf-0.16-query.md) resolves
it in the vault's `timezone`). Obsidian's Bases compares a `datetime` with a zone as text
([Hosts §2](pkf-0.16-hosts.md)); types that need time ordering in Bases SHOULD use `date`, or a `datetime` in UTC
with `Z`.

**Links.**

- `link(t)` to a type the vault does not have validates as `link(any)` and is reported `type-absent`. A type
  never fails because another type is missing, so any type installs alone (§10).
- A link whose target is a record of another type is `link-type`.
- A link-valued property is a **typed relation**: stored on one side only, written as a quoted link
  (`up: "[[Kitchen renovation]]"`, or `up: "[Kitchen renovation](../Projects/Kitchen%20renovation.md)"` where the
  vault writes Markdown links; [Files §9.4](pkf-0.16-files.md)), and it MUST have one `target` under typed
  validation. A relation whose bare name became ambiguous, or that reaches nothing, is `relation-unresolved`; its
  repair is the path form or the id form. A link in the body is a **mention**: it may point at a page not yet
  written, and navigates as Obsidian does.
- A typed relation whose target is a bundle member targets the bundle only through the main file's path or the
  bundle's id; a bare main name never targets (`bundle-main`, [Files App. L5](pkf-0.16-files.md)).

### 4.4 The vocabulary: one name, one datatype

A property name has the same datatype in every active type note of the vault that declares it
(`vocabulary-conflict` otherwise, an error on the type note that would introduce the second datatype): `client` is
a link to an organization everywhere, `start` a datetime. This matches Obsidian, whose property types are global
to a vault ([Hosts §2](pkf-0.16-hosts.md)). `link(t)` and `links(t)` with different `t` are different datatypes;
`set` and `enum` declarations are the same datatype only with the same values in the same order.

The **vocabulary** is the map from each declared property name to its datatype. [Query](pkf-0.16-query.md) reads
it to type comparisons. A name in conflict has no vocabulary entry until the conflict is resolved.

### 4.5 Required

A required property is satisfied when the persisted value is present and not null, not the empty text `""`, and
not the empty list `[]` (`required-missing` otherwise). A required property scoped to kinds (`start @meeting`) is
checked only for records of those kinds. A display default (§5.2) never satisfies a requirement: a required
`status` that is absent is `required-missing` even though a status is displayed.

### 4.6 Kind scopes on properties

A property declared with ` @kind1,kind2` is allowed only on records of those kinds. On a record of another kind,
or with no kind, a present non-null value is `property-kind-scope`; the bytes stay.

## 5. Values: persisted, effective, projected; defaults; inverses

### 5.1 Three views of a value

Every API that returns a record's values MUST say which view it returns. Core's surfaces label them (Core r16
§11.1); [Query](pkf-0.16-query.md) reads persisted values unless a predicate asks for effective ones.

| View | What it is | Used for |
|---|---|---|
| **Persisted** | The header's value under the Files value model: absent, null, or a value ([Files §6.1](pkf-0.16-files.md)). Hashed; the only view written | Validation, `required`, `unique`, freezes, lifecycle effects, every action and job, preconditions |
| **Effective** | The persisted values, plus the **display default** of `status` (§5.2), plus the **computed inverses** (§5.4) as members of their own, never under a stored key | Display: lists, Properties panels, a record view for a person or an agent |
| **Projected** | The persisted values converted to the JSON data model for a consumer of the JSON Schema projection (§6.4) | The mdbase mirror, MCP tool schemas, web-app forms, exports to JSON |

**A displayed default never activates behaviour.** Actions, locks, freezes, recurrence, jobs, uniqueness and
required checks read persisted values only. A selection made through effective values MUST NOT drive an effect
([Query §5.4](pkf-0.16-query.md), `query-effective-in-effect`). Creation defaults (§5.3) are not an effective view
at all: they act once, when plainkeep creates a record, and never on a missing key afterwards.

### 5.2 The display default of `status`

When a record's persisted `status` is absent or null, plainkeep **displays** its first applicable status (§3.3),
if one exists. A consumer of file properties (Obsidian's Properties, a Base, a script) still sees absence or null.
A type with no statuses, or a kind with no applicable status, displays none. Lifecycle effects require an explicit
valid persisted status.

### 5.3 Creation defaults and the creation order

`defaults: ["status: active", "area: \"[[/Areas/Work]]\""]`. Each entry is a key, `: `, and a value read by the
Files value model as a YAML flow node. A type note may give each key one default (`default-duplicate` otherwise),
only for a property it declares or a core key that is not reserved (`default-undeclared`). `id`, `type`, `kind`,
`generated_by`, `derived_from`, `author` and `_` keys cannot be defaults (`reserved-default`).

When plainkeep creates a record, its first bytes are computed in this order, and in no other. Files §13.2, §7 here
and every engine API that creates records refer to it:

1. **Template.** The template's header (§7.1), with its empty values: a bare `key:` (null) or `[]`.
2. **Defaults.** Each default whose key the template leaves empty (null or `[]`) or omits.
3. **Caller.** Each value the caller gives replaces steps 1–2 for that key. An explicit null from the caller
   stays null, except for `status`: a null `status` from the caller means "the type's starting status" and goes
   to step 5.
4. **Kind.** `kind` is now final (caller, else template).
5. **Status.** If `status` is still absent or null, the first status applicable to that kind (§3.3), if any.
6. **Scalar validation.** Every value that is not a link is validated (§4): datatypes, `enum` and `set` values,
   the status for the kind (a default status must be allowed for the kind), kind scopes. A fault holds the create.
7. **Final path.** The record's folder and name are allocated from `folder` and `name_format` (§7.3) with the
   values of steps 1–6, so a `{start:date}` supplied by a default names the file, then made portable and free
   ([Files §8.3](pkf-0.16-files.md)).
8. **Links.** Each link value, from a default or the caller, is resolved by `target` from the final path and
   written in the verified form ([Files §9.4](pkf-0.16-files.md)). A refused link holds the create.
9. **Write.** The whole record is validated, including `required`, and written with the canonical serialisation
   ([Files §13.2](pkf-0.16-files.md)): keys in the template's order, then the type's property order, then insertion
   order. A required id is included ([Files §12](pkf-0.16-files.md)).

Links are verified only after the path is final because a relative or shortest-path link written from one folder
can reach a different note from another.

**The example, once.** A type with `statuses: [draft, active]` and `defaults: ["status: active"]`:

| Caller gives | Written status | Why |
|---|---|---|
| no `status` | `active` | Step 2: the default |
| `status: null` | `draft` | Step 3 sends a caller null to step 5: the first applicable status, not the default |
| `status: draft` | `draft` | An explicit valid status wins |
| `status: archived` | nothing; the create is held, `status-value` | Not declared |

An existing note of this type whose `status` is absent **displays** `draft` (§5.2, the first applicable status),
not `active`: the default acts at creation only.

Defaults never apply to an existing note, to a note created by a host's own template insertion (Obsidian's
Templates keeps the template's empty values), or to a missing key on any note: a missing key is never read as its
default.

### 5.4 Inverses

A relation is stored on one side. A type note may name its computed inverse:
`inverses: ["up: children", "member_of: members"]`. The engine shows the inverse on the target (a record's
`children` are the records whose `up` names it) and answers requests for it. It never writes the inverse into a
file. Inverse names form one vault-wide namespace, checked over the set of type notes present whenever a type
note is installed or changed, including type notes installed later:

- the forward property is a `link` or `links` property that the same type note declares (`inverse-undeclared`
  otherwise);
- one forward property has at most one inverse name, and **one inverse name belongs to exactly one forward
  property** (`up → children` and `parent → children` together are `inverse-conflict`);
- an inverse name is a value of §4.2 and is never a property name in the vocabulary, a core key or a `_` key
  (`inverse-conflict`). A later type note that declares a stored property with an existing inverse name is refused
  the same way;
- an inverse applies to every target the forward property may name, including all types for `link(any)`;
- inverse edges come only from links with a verified `target` ([Files §9.3](pkf-0.16-files.md)), never from
  `navigate`. An ambiguous or missing link adds no inverse edge and is reported where the forward property is.

A record that stores a key with an inverse's name (`children:` written by hand) keeps it; the key is reported as
`inverse-shadowed`, and the effective inverse uses the computed edges. A property without a declared inverse is
still found by backlinks and by [Query](pkf-0.16-query.md)'s `links_to`.

Inverse names are not query fields at Query level 1: a query names the forward property
(`{"field": "up", "links_to": {"path": "Projects/Kitchen renovation.md"}}`).

### 5.5 Conflicts hold both type notes, independent of arrival order

The check runs over the set of type notes present, so its result never depends on the order in which they
arrived. When two type notes conflict (`inverse-conflict`, `vocabulary-conflict`), **both are held** until a
person changes one so that the set passes. While a type note is held:

- plainkeep creates no record with it, runs no behaviour key or lifecycle effect on its records, and displays no
  status default for them;
- its records are not typed-validated: each is reported `type-held` (info), and nothing is carried over from an
  earlier validation, so two copies that received the type notes in different orders, or a fresh index, report the
  same thing;
- **actionable inverse requests are suppressed**: no inverse edge is computed for either conflicting inverse
  name, and a request that names one (a record view's inverse member, a check, a plan or a job that reads
  inverses) returns `inverse-held` instead of a result. Forward links stay visible as backlinks and stay queryable
  by `links_to`, because they are stored data.

Vectors (kit `vectors/types/inverses/`, `staged`): two conflicting type notes in both arrival orders and on an
empty rebuild give the same holds, the same `type-held` records and no inverse edges; removing one inverse name
releases both type notes in one step.

## 6. Projection to JSON Schema

### 6.1 What the projection is

Every active type note has one **projection**: a JSON Schema 2020-12 document computed from its header by the
rules below. Two implementations MUST compute the same JSON value; serialised as canonical JSON ([Files App.
C1](pkf-0.16-files.md): keys sorted by UTF-16 code units, no whitespace) its bytes are equal, so it can be hashed
and compared. The kit's vectors (`vectors/types/projection/`, `staged`) give the expected bytes for every library
type.

The projection feeds the mdbase mirror ([Hosts §5](pkf-0.16-hosts.md)), MCP tool schemas and web-app forms
(Core r16 §11.1). It is **a validator hint, not the authority**: where a JSON Schema validator and typed
validation disagree, typed validation is right. Known classes of disagreement are listed in §6.5.

There is no reverse rule: a JSON Schema is never turned into a type note, and a type note never carries one
(§3.2, `schema`).

### 6.2 The document

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "<label, else name>",
  "description": "<the own text of ## Meaning>",
  "type": "object",
  "required": ["type", …required properties without a kind scope…],
  "properties": { "type": {"const": "<name>"}, …one entry per key… },
  "additionalProperties": true,
  "allOf": [ …kind rules… ],
  "x-pkf-type": "<name>",
  "x-pkf-order": [ …declared property names in declaration order… ]
}
```

- `description` is the own text of the `## Meaning` section, by the section projection of
  [Files §11](pkf-0.16-files.md), with leading and trailing white-space lines removed. Omitted when empty.
- `additionalProperties` is always `true`: unknown keys are valid in PKF ([Files §5](pkf-0.16-files.md)).
- `properties` has one entry for `type`, for `kind` when `kinds` is set, for `status` when `statuses` is set, for
  `id` (`{"type": ["string", "null"], "pattern": "^pk_[a-z2-7]{20}$"}`) always, and for each declared property.
  `id` is never in `required`, even with `ids: required`: a record created by another tool has no id until
  plainkeep first acts on it.
- Every property entry carries `"x-pkf-datatype"` with the declaration's datatype text exactly as written
  (`"links(person)"`), so the shorthand can be read back from the projection.
- Annotations with no JSON Schema meaning are carried as `x-pkf-*` members: `x-pkf-inverse` on a forward
  property (its inverse name), `x-pkf-unique: true`, `x-pkf-frozen-from` and `x-pkf-frozen` at the top level,
  `x-pkf-append-only`, `x-pkf-bundle`, `x-pkf-uses`, `x-pkf-folder`, `x-pkf-name-format`, each emitted only when
  the type note has the key, with its value as projected (§6.4). A consumer MUST NOT enforce them as JSON Schema.
  `x-pkf-type` and `x-pkf-order` are always emitted.
- **Defaults.** For each entry of `defaults`, the property entry carries `"default"` with the value as projected
  (§6.4). In PKF a `default` is a creation value: a consumer MAY prefill a form with it and MUST NOT treat a missing
  key as having it. The display default of `status` is never projected as `default`.
- **Patterns** are written in the intersection of ECMA-262 and the mdbase regex profile (ASCII classes, no
  look-around, no back-references, no Unicode classes), so both kinds of validator read them alike.

### 6.3 The mapping

Each property has a **not-required form**, which admits null, and a **required form**, which drops `"null"` from
`type` (and `null` from `enum`) and adds `minLength: 1` (text) or `minItems: 1` (lists), to match §4.5. A property
required with no kind scope appears in the top-level `required` and uses its required form in `properties`. Every
other property uses its not-required form in `properties`; a property required only for some kinds gets its
required form in those kinds' rules. The table shows the not-required form.

| Datatype | JSON Schema (not required) |
|---|---|
| `text` | `{"type": ["string", "number", "boolean", "null"]}` |
| `number` | `{"type": ["number", "string", "null"], "pattern": "^[+-]?(?:[0-9][0-9_]*(?:\\.[0-9]*)?\|\\.[0-9]+)(?:[eE][+-]?[0-9]+)?$"}` (the pattern constrains only strings; PKF accepts a quoted number only when it is not portable) |
| `boolean` | `{"type": ["boolean", "null"]}` |
| `date` | `{"type": ["string", "null"], "format": "date", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"}` |
| `datetime` | `{"type": ["string", "null"], "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\\.[0-9]{1,9})?)?(?:Z\|[+-][0-9]{2}:[0-9]{2})?$"}` (no `format: date-time`, which requires a zone; floating values are valid in PKF) |
| `url` | `{"type": ["string", "null"], "format": "uri", "pattern": "^[A-Za-z][A-Za-z0-9+.-]*:[^\\s]+$"}` |
| `email` | `{"type": ["string", "null"], "pattern": "^[^@\\s]+@[^@\\s.][^@\\s]*\\.[^@\\s]*[^@\\s.]$"}` (the 254-byte limit and non-ASCII white space are checked by PKF only) |
| `enum(a, b)` | `{"enum": ["a", "b", null]}` |
| `set(a, b)` | `{"type": ["array", "null"], "items": {"enum": ["a", "b"]}, "uniqueItems": true}` |
| `list` | `{"type": ["array", "null"], "items": {"type": ["string", "number", "boolean", "null"]}}` |
| `link(t)` | `{"type": ["string", "null"], "pattern": "^(?:\\[\\[.+\\]\\]\|\\[[^\\]]*\\]\\(.+\\))$", "x-pkf-link": ["t"]}` |
| `links(t)` | `{"type": ["array", "null"], "items": <the link(t) schema without "null">, "x-pkf-link": ["t"]}` |
| `file` | `{"type": ["string", "null"], "pattern": "^(?:\\[\\[.+\\]\\]\|\\[[^\\]]*\\]\\(.+\\)\|root:[^/]+/.+)$", "x-pkf-file": true}` |

(`\|` in the table is a literal `|`.) `x-pkf-link` lists the target type, or `["any"]`.

**`type`, `kind`, `status`.** `type` is `{"const": "<name>"}` and always required. `kind` is
`{"enum": [kinds…, null]}`. `status` is `{"enum": [every status…, null]}`; scoped statuses are narrowed per kind by
the kind rules.

**Kind rules.** For each kind *k* the type lists, one `allOf` item (in `kinds` order) whose `if` is
`{"properties": {"kind": {"const": "k"}}, "required": ["kind"]}` and whose `then`:

- requires the properties required for *k* (and gives each its required form);
- for each property scoped away from *k*, allows only null, matching §4.6 (a present null is valid):
  `{"properties": {"p": {"type": "null"}}}`;
- narrows `status` to the statuses applicable to *k* plus `null`.

One further `allOf` item, last, covers records with no kind: its `if` is
`{"anyOf": [{"not": {"required": ["kind"]}}, {"properties": {"kind": {"type": "null"}}, "required": ["kind"]}]}`,
and its `then` allows only null for every kind-scoped property and narrows `status` to the unscoped statuses plus
`null`. The items are emitted only when the type has `kinds`.

**Example.** The `meeting` type note of §3.1, with `## Meaning` reading "A scheduled conversation.", projects to
this value (shown indented; its canonical bytes sort the keys and drop the whitespace):

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "meeting",
  "description": "A scheduled conversation.",
  "type": "object",
  "required": ["type", "start"],
  "additionalProperties": true,
  "properties": {
    "type": {"const": "meeting"},
    "id": {"type": ["string", "null"], "pattern": "^pk_[a-z2-7]{20}$"},
    "status": {"enum": ["scheduled", "held", "cancelled", null]},
    "start": {"type": "string", "minLength": 1, "x-pkf-datatype": "datetime",
              "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\\.[0-9]{1,9})?)?(?:Z|[+-][0-9]{2}:[0-9]{2})?$"},
    "people": {"type": ["array", "null"], "x-pkf-datatype": "links(person)", "x-pkf-link": ["person"],
               "items": {"type": "string", "pattern": "^(?:\\[\\[.+\\]\\]|\\[[^\\]]*\\]\\(.+\\))$", "x-pkf-link": ["person"]}},
    "projects": {"type": ["array", "null"], "x-pkf-datatype": "links(project)", "x-pkf-link": ["project"],
                 "items": {"type": "string", "pattern": "^(?:\\[\\[.+\\]\\]|\\[[^\\]]*\\]\\(.+\\))$", "x-pkf-link": ["project"]}}
  },
  "x-pkf-type": "meeting",
  "x-pkf-order": ["start", "people", "projects"],
  "x-pkf-folder": "Meetings",
  "x-pkf-name-format": "{date} {title}",
  "x-pkf-uses": ["action"]
}
```

### 6.4 Projected values

A record's projected value is its persisted value in the JSON data model:

| Persisted (Files value model) | Projected JSON |
|---|---|
| text (including dates, datetimes and links, which are text) | string |
| number | a JSON number whose text is the exact decimal spelling of [Files App. C](pkf-0.16-files.md) (`12.50` → `12.5`, `0x1F` → `31`) |
| true, false, null | `true`, `false`, `null` |
| list | array, in stored order |
| unsupported value | `{"$unsupported": "<source>"}` as [Files App. R](pkf-0.16-files.md); no PKF projection accepts it |
| absent | no member |

PKF numbers are **exact decimals**. A JSON number with more than 15 significant digits, or outside the portable
range, may change when a consumer parses it into an IEEE double. Such a number is `number-not-portable` in Files,
and writers store it as quoted text, which projects as a string.

### 6.5 Where a JSON Schema validator and PKF disagree

| Case | JSON Schema says | PKF says |
|---|---|---|
| Non-portable numbers | Depends on the validator's number type | Exact decimal (§6.4) |
| A quoted portable number in a `number` property | Valid (string matches the pattern) | `datatype-mismatch` |
| `date`, `datetime` calendar validity (`2026-02-30`) | Valid unless the validator asserts `format` | `datatype-mismatch` |
| `email` over 254 bytes, non-ASCII white space | Valid | `datatype-mismatch` |
| Links: target exists, is one record, has the type | Not checked | `relation-unresolved`, `link-type` |
| `unique`, `frozen`, `append_only`, inverses | Not checked (annotations) | Checked (§5.4, §9.1) |
| `enum`/`set` against a non-text value | `true` ≠ `"true"` as in PKF | Same |

## 7. Templates and generated names

### 7.1 The template

**A type's template is an ordinary Obsidian template file** in the vault's templates folder ([Files
§4](pkf-0.16-files.md)), named `<Name> template.md` (so a bare `[[Meeting]]` never reaches it), in the syntax of
Obsidian's core Templates plugin: `{{title}}`, `{{date}}`, `{{time}}`, `{{date:YYYY-MM-DD}}`, `{{time:HH:mm}}`.

- **Its header gives a value only to `type`** (and `kind` for a journal entry).
- Every other key it lists is present and **empty: a bare `key:` (null) for a scalar, `[]` for a list**, never
  `""`, which Obsidian treats as a value and writes over the note's own.
- It **never carries an `id`**: an id in a template would make every note made from it a duplicate.

Empty values are what make a template safe to insert into a note that already has properties: Obsidian then keeps
the note's values (§7.2). A library template's body SHOULD start with `# {{title}}`, so hosts that take the title
from the first heading ([Hosts §4](pkf-0.16-hosts.md)) agree with the file name at creation.

```markdown
---
type: meeting
status:
start:
people: []
projects: []
---

# {{title}}

## Notes

## Actions
```

So **Obsidian itself creates typed records**: the person names a note and runs *Insert template*, or opens today's
daily note; no plugin is involved. plainkeep's *New record* does the same in one step and also applies the type's
`folder`, `name_format`, `ids` rule and the creation order of §5.3, which gives the status written in the initial
bytes.

### 7.2 What Obsidian does with a template

Measured on Obsidian 1.15.1, core plugins only, real key events (`proto/review6/library/`; migrates to the kit's
`vectors/types/templates/`):

- **A new, empty note** named by the person, then *Insert template*: the filled template is pasted byte for byte
  (`{{title}}`, `{{date}}`, `{{time}}` and `{{date:FMT}}` filled; `{{ title }}` with spaces and unknown
  placeholders stay literal). Obsidian applies neither the type's `folder` nor its `name_format`: that is what
  *New record* adds.
- **A note that already has properties**: Obsidian merges headers. A value in the template **replaces** the note's
  value (an empty string `""` too), an empty value (`key:` or `[]`) leaves the note's value alone, lists are
  combined, new keys go at the end, `id` and unknown keys are kept. With safe templates, inserting the Meeting
  template into a held meeting kept its status, start, people, id and custom keys and only added `type` and
  `projects: []`: a retype, nothing else. Obsidian still rewrites that header (comments dropped, numbers
  re-printed), so a header holding a non-portable number loses precision, and a header Obsidian cannot read is
  replaced by the template's.
- **In Source mode with the cursor at the very start**, the template is pasted before the existing header, which
  then becomes body text. No template can prevent it; plainkeep reports a second header in the body
  (`header-in-body`).
- **Daily notes** creates nothing while its folder is missing ("Folder not found"), so enabling the journal creates
  the folder (a feature-enable write, [Files §4](pkf-0.16-files.md)). For another day's note `{{date}}` is still
  today, so the journal's template carries no date (`template-date-in-journal`, a warning).
- Obsidian leaves type notes and templates byte for byte. Renaming a template rewrites the type note's link to the
  short form (`[[Team meeting template]]`); the checks of §9.3 accept a basename unique among template files.

### 7.3 Status in native insertion

Templates for native insertion leave `status` empty. A note created that way has no persisted status until a
person or plainkeep writes one; it displays its first applicable status (§5.2). New plainkeep records store the
status the creation order of §5.3 gives.

### 7.4 Generated names

`name_format` names a record plainkeep creates (step 7 of §5.3), then [Files §8.3](pkf-0.16-files.md) makes the
result portable:

- `{title}`: the title the person typed;
- `{date}`: the creation date, `YYYY-MM-DD`, in the vault's `timezone`; `{<p>:date}` the date of a required `date`
  or `datetime` property `p` (for a floating `datetime`, its own calendar date; for a zoned one, its calendar date
  in the vault's `timezone`);
- `{period}`: a journal period (`2026-11-29`, `2026-W48`, `2026-11`, `2026-Q4`, `2026`;
  [Conventions §3](pkf-0.16-conventions.md)), never suffixed: there is one entry per period. Only the journal type
  may use it;
- `{<p>}` for a required `text`, `number` or `enum` property `p` (the library's invoice uses `{number}`).

`Weekly sync` on 5 December with `{date} {title}` is `2026-12-05 Weekly sync.md`; the second one that day is
`2026-12-05 Weekly sync 1.md`. A name is a name, not data: later edits to the title or the date do not rename the
record.

## 8. Parts, wholes, bundles and collections

A record that belongs to a larger one names it with a link property: a chapter has
`manuscript: "[[My novel]]"` (required) and an `order`. Where the parts live is the person's choice, like any other
note. Two manuscripts that both have a chapter called `Introduction` hold `Introduction.md` and `Introduction 1.md`
in a shared folder, or each keeps its chapters in a folder of its own; links follow [Files §9](pkf-0.16-files.md)
either way.

### 8.1 Bundles

Some records are folders: an agent skill is `SKILL.md` with `scripts/`, `references/` and `assets/` beside it, and
the agent that runs it needs that shape. A type whose type note has `bundle: SKILL.md` makes such a folder one
record. Bundles are opt-in and part of the `types` feature.

**Bundles are read-only in 0.16.** An implementation recognises bundles, reads them, computes their hashes and
targets them, and **never writes one**: a move, rename, archive or delete of a bundle, and an edit of its main file
or of any member, is submitted as a **proposal** ([Operations §6](pkf-0.16-operations.md)) with reason
`bundle-read-only`, which a person carries out in their own editor or file manager. Writable bundles are a
capability for later ([Capabilities §4](pkf-0.16-capabilities.md)); the round-ten custody rule is its entry
condition.

**What is a bundle.** A folder is a bundle of type *T* when all of these hold:

- it has a direct child file whose name is the main name that *T*'s active type note declares, and that file's
  header has `type: T`;
- it is not the vault root, not under `plainkeep/` or `.plainkeep/`, not the templates folder and not inside an
  `ignore` glob (`bundle-forbidden` otherwise);
- no other active type note's main name also has a qualifying file in it. Two qualifying mains are
  `bundle-competing`, and the folder is no bundle until a person removes one or changes a type note;
- no folder above it is a bundle. The outermost qualifying folder is the bundle; a qualifying main deeper inside is
  a member and is reported (`bundle-nested`).

**Members.** Every other entry inside the folder is a member: an asset of the record, never a record of its own,
whatever its extension. Entries whose name starts with `.` (`.DS_Store`, `.git`) and everything under them are not
members and are outside the bundle's tree hash; a proposal that moves the bundle lists them, because the folder
carries them. These conditions are reported on the bundle and listed in every proposal for it, and each is an entry
condition for writable bundles:

- a symbolic link inside the bundle (`bundle-symlink`);
- an unhydrated placeholder, which makes the inventory incomplete (`bundle-incomplete`);
- a descendant that matches an `ignore` glob, a Windows reparse point or a mount point (`bundle-foreign-entry`);
- an entry name that `pkf-tree/2` cannot encode (`bundle-unrepresentable`).

**Navigation stays physical.** Every Markdown file in a bundle, the main file and member notes alike, stays in the
navigation inventory ([Files §9.2](pkf-0.16-files.md)), because Obsidian still sees and opens it. Bundles change
only what plainkeep may act on ([Files §9.3](pkf-0.16-files.md)):

- a bundle's title is its folder name ([Files §5](pkf-0.16-files.md)), and [Files §8](pkf-0.16-files.md) applies
  to the folder name;
- a link to the main file's path (`[[/Skills/Summarize/SKILL]]`) or the bundle's id targets the bundle. A bare main
  name (`[[SKILL]]`) never targets a bundle, **even when only one exists**: the next bundle would make the same
  link ambiguous (`bundle-main`, [Files App. L5](pkf-0.16-files.md));
- a link to a member note navigates as usual but is not an action target: member changes are changes of the
  bundle, and so are proposals.

**Hashes.** The bundle's **tree hash** is `pkf-tree/2` ([Storage §3](pkf-0.16-storage.md)) over the bundle's
entry set: the main file and every member, with paths relative to the bundle folder. Storage defines the encoding,
the mode evidence and when a tree hash is `unverifiable`. The tree hash is the bundle's byte precondition: a
proposal for the whole bundle carries the tree hash it read, and a proposal for one member carries that member's
raw hash and the tree hash. The bundle's **content hash** is its main file's ([Files §7](pkf-0.16-files.md)), for
change detection only.

**Activation, type change and retype.** Making a folder a bundle changes records, so it is previewed like any
activation (§2). The preview lists each folder that would become a bundle, each member note that stops being a
record, each **id in a member's header** (it stops being a record id and is reported as `bundle-member-id`), each
**inbound durable reference and typed relation** to a member (held until a person points it at the bundle's id or
path, or excludes the folder), and each folder that is forbidden, competing or nested. Confirmation applies only to
the previewed inventory and is checked again at commit. A type-note change that adds, removes or renames `bundle`,
and a retype of a main file, take the same preview. So does the reverse: removing `bundle` from a type note, or a
main file losing its type, previews the member notes that become records again, their ids and any collisions those
ids make. A main file that arrives from another copy or another tool does not make a bundle by itself: the claim is
`bundle-pending`, the folder stays as it was, and actions on its members are held until a person confirms the
preview.

**Exports.** A bundle exports as its folder, unchanged ([Storage §7](pkf-0.16-storage.md)), so a tool that expects
`SKILL.md` folders can read an export or a projection of the vault without a second copy in the vault.

### 8.2 Collections

A **collection** is a record that lists other records by hand, in an order a person chose: a reading list, the
notes for a talk, a project's key documents. It is not a folder (a record may be in many collections, and leaving
one never moves or deletes it) and not a query (its members do not follow from their properties).

- **One property.** `items` has the datatype `links(any)` in every type note that uses it (`type-invalid`, reason
  `items-datatype`, otherwise). A collection type lists `"items: links(any)"` and MAY constrain its members with
  `item_types: [book, source]`, which validates without changing the vocabulary (`item-type` when a member's type is
  outside the list).
- **Order and repeats.** The order of `items` is the collection's order. A target listed twice is
  `collection-duplicate`; the bytes are kept.
- **Missing and ambiguous items** are faults of a typed relation (§4.3, `relation-unresolved`): reported, kept,
  repaired by the path or id form.
- **Concurrent reorders** are concurrent edits of one property: a carrier conflict in carrier mode
  ([Capabilities §2](pkf-0.16-capabilities.md)).

**Collections and queries.** A query selects by properties; a collection lists by hand. [Query](pkf-0.16-query.md)
level 1 finds a collection's members with `linked_from` (in result order, not collection order). A saved query is a
host's (Obsidian's `.base` files, Tolaria's saved views) or, at Query level 2, a view record
([Query §7](pkf-0.16-query.md)). The `interop` module (Core r16 §6.6) MAY generate one `.base` per type by
compiling `{"field": "type", "eq": "<name>"}` with [Query §6.2](pkf-0.16-query.md), with the `display` properties
as columns, and nothing else.

## 9. Behaviour keys; adding and changing a type

### 9.1 Behaviour keys

- **`append_only: [Log, "Evidence @claim"]`**: lines in these sections are only ever added. An edit that changes or
  removes a line keeps the bytes and raises `append-only-changed`. Under managed replication, concurrent additions
  combine as a union ([Capabilities §2](pkf-0.16-capabilities.md)).
- **`frozen` and `frozen_from`**. An explicit valid persisted status at or after `frozen_from` in the status order
  (§3.3) freezes the listed keys and sections. Plainkeep checks edits against the prior explicit state and any
  recorded freeze. Unlisted keys may change. Stepping back or clearing the status leaves an established freeze in
  effect until an explicit, checked unfreeze. Retyping a frozen record is a frozen edit. Report
  `changed-after-<status>` for external edits where there is evidence of the freeze and the prior protected value.
  Keep the incoming bytes and offer repair. A displayed status never freezes (§5.1).
- **`unique: [number]`**: among the vault's records of the type that have a persisted value, each value occurs once;
  a second raises `duplicate-<key>`. Drafts without a value are not counted.
- **`name_format`**: §7.4.

Each is checked by typed validation on the records a plan changes ([Operations §5](pkf-0.16-operations.md)), and
reported, never enforced by rewriting bytes. A note edited in Obsidian that breaks one is reported; nothing reverts
it. A plan is refused only for a fault it introduces ([Operations §5](pkf-0.16-operations.md)).

### 9.2 When a new type is justified, and who adds one

Only when its records need a different lifecycle or treatment. Different fields alone are a kind with kind-scoped
properties, and a different length is not a different type.

Anyone may add a type: a person writing `plainkeep/types/<name>.type.md` in any editor, a command that installs a
library type (§10), an agent's proposal, or a pull request in a Git repository ([Hosts §3](pkf-0.16-hosts.md)).

### 9.3 Checks

**Every new or changed type note is checked** before plainkeep creates records with it (`check_type`, Core r16
§11.1; `proto/review6/library/check11.py` is the 0.11 baseline, which predates `set`, `email`, inverses, defaults,
bundles and `items`; their cases are normative vectors in `vectors/types/`).

**Errors**, which stop the type note being active:

| Check | Code (reason) |
|---|---|
| Every value of §3.2 is flat | `type-invalid` (`nested-value`) |
| No `schema` key | `type-invalid` (`schema-key`) |
| `name` is a value of §4.2, a portable file name, equal to the file's `<name>`, and unique among type notes | `type-invalid` (`name`) |
| Declarations follow §4.1 and §4.2; no duplicates, no empty `enum()`/`set()` | `type-invalid` (`bad-declaration`, `value-grammar`, `duplicate-declaration`, `empty-declaration`) |
| No declared, required or defaulted core key | `type-invalid` (`core-key`) |
| No declared, required or defaulted `_` key | `reserved-key` |
| Each property keeps the vault's datatype for its name | `vocabulary-conflict` (holds both, §5.5) |
| `template` resolves to a file in the templates folder (by path, or by a basename unique among template files) whose header has `type` equal to `name`, no `id`, and no value other than `type` and `kind` | `type-invalid` (`template`) |
| `name_format` uses only the placeholders of §7.4, `{period}` only for the journal, `{<p>}` only for required properties of the allowed datatypes | `type-invalid` (`name-format`) |
| `folder` is a portable name | `type-invalid` (`folder`) |
| `frozen`, `frozen_from` and `unique` name things the type note has | `type-invalid` (`behaviour-key`) |
| Kind scopes name the type's own kinds | `type-invalid` (`kind-scope`) |
| `## Meaning` and `## Not this` are present | `type-invalid` (`semantic-missing`) |
| `defaults`: one per key, declared or an unreserved core key, not reserved | `default-duplicate`, `default-undeclared`, `reserved-default` |
| `inverses` pass §5.4 against every installed type note | `inverse-undeclared`, `inverse-conflict` (holds both, §5.5) |
| A `bundle` main name is a portable file name ending in `.md` | `type-invalid` (`bundle-main-name`) |
| A collection's `items` is `links(any)` | `type-invalid` (`items-datatype`) |

**Warnings**, which never stop it: a link type or a part type the vault lacks (`type-absent`); a neighbour in
`## Not this` the vault lacks (`neighbour-absent`); a **near-duplicate**, whose statuses and properties overlap
another type note's by 80% or more (`near-duplicate`); a reserved key (`type-key-reserved`).

### 9.4 What a change does

- **Adding** a type creates its type note and its template, and changes nothing else. Records that already carry
  that `type` are validated by it from then on; the preview lists them first.
- **A change that only validates** may apply without editing records. A record the type note no longer accepts
  keeps its bytes and gets a diagnostic. Reordering statuses can change the display default: show the affected
  records if changing status order or scope changes a display default or an assigned protection. Type-note edits
  never trigger lifecycle effects by themselves.
- **Renaming a type** rewrites `type:` in its records, in one previewed plan of edits; nothing moves. A change of
  `folder` affects only where new records go.
- **Merging two types**, or removing a kind or status still in use, is one plan of edits, previewed first.
- **Dropping a type** that still has records is refused until a plan retypes them, or the person keeps the records
  as plain notes (their `type` property then stays, `type-absent`).
- **Retyping a record** ([Files §13](pkf-0.16-files.md)) is an ordinary edit of one property, validated against the
  new type; a kind or status the new type does not allow is shown, not dropped silently; nothing moves; a record in
  a frozen status cannot be retyped.

## 10. The library and its lock

### 10.1 The library

The library is a **catalogue of types**, separate from the format and versioned on its own: each type is one
installable item, with its template and the conventions it uses. **Installing** a type writes the vault's own type
note into `plainkeep/types/` and its template into the templates folder, with `library: <name>@<version>`, and
records both in the lock (§10.2).

**Seed semantics: the copies are the vault's.** An installed type note and template belong to the vault from the
moment they are written. A vault may edit, rename or delete them. A newer library version is offered as a
three-way diff (§10.4), never applied by itself. The library never keeps ownership of a file: 0.16 does not adopt
mdbase's `managed` pack mode, in which a pack updates files whose bytes still match what it installed.

**Folders are the person's**, so the library names them as a person would, in Title Case plurals (`Notes`,
`People`, `Journal`, `Meetings`); configuration stays lowercase (`plainkeep/`, `templates/`). Two folders are
shared: `Writing` (manuscript, chapter) and `Agents`. A vault may change any `folder`: it decides only where new
records go.

### 10.2 The lock

The lock is the file **`plainkeep/types/library.lock`**. It records, for every installed library item, the digests
of what was installed and of what the library shipped, so an upgrade can tell the person's edits from the
library's. It is configuration: shared, carried by every transfer, written only by library operations (install,
upgrade, remove) through the write route, after a preview. It is JSON so that the kit's `pkf` script reads it with
a standard library alone.

```json
{
  "items": [
    {
      "name": "meeting",
      "pack": "meetings",
      "template": {
        "baseline": "5d41402abc4b2a76b9719d911017c592ae7f3b1e0f2d5c1b8a7e6f5d4c3b2a19",
        "installed": "8f14e45fceea167a5a36dedd4bea2543c1d1f0e2a3b4c5d6e7f8091a2b3c4d5e",
        "path": "templates/Meeting template.md"
      },
      "type": {
        "baseline": "c9f0f895fb98ab9159f51fd0297e236d0a1b2c3d4e5f60718293a4b5c6d7e8f9",
        "installed": "c9f0f895fb98ab9159f51fd0297e236d0a1b2c3d4e5f60718293a4b5c6d7e8f9",
        "path": "plainkeep/types/meeting.type.md"
      },
      "version": 2
    }
  ],
  "library": "plainkeep-library",
  "pkf_library_lock": 1
}
```

| Member | Meaning |
|---|---|
| `pkf_library_lock` | The lock format version, `1` |
| `library` | The catalogue the items came from |
| `items` | One entry per installed type, sorted by `name` by code point |
| `name`, `version`, `pack` | The library item, its version (an integer), and the pack it came with, or `null` |
| `type`, `template` | Each with `path` (vault-relative, as written), `installed` (the raw hash, [Files §7](pkf-0.16-files.md), of the bytes the install or last upgrade wrote) and `baseline` (the raw hash of the bytes the library shipped for that version). `template` is `null` for a type without one |

`installed` and `baseline` differ when the install adapted the shipped bytes (the vault's templates folder in the
`template` link, a changed `folder` chosen in the preview). **The shipped baseline bytes are kept in the vault**,
next to the lock, at `plainkeep/types/baseline/<name>@<version>.type.baseline` and
`plainkeep/types/baseline/<name>@<version>.template.baseline`. The `.baseline` extension keeps them from being notes,
so they never appear as records, templates or type notes; they are configuration assets that travel with the vault,
so an upgrade needs no network and no catalogue history. A baseline file whose raw hash differs from the lock's
`baseline` is ignored (`library-baseline-missing`).

**Serialisation.** UTF-8, LF line endings, object keys sorted by code point, two-space indentation, one final LF,
as above. Hashes are 64 lowercase hexadecimal digits. Two implementations that install the same items write the
same bytes.

**Reading the lock.** An unreadable lock, or one of an unknown `pkf_library_lock` version, is
`library-lock-invalid`: it is treated as absent and never overwritten without a preview that shows it. A type note
whose `library` key names an item with no lock entry is `library-unlocked` (its upgrade falls back to a two-way
diff). A lock entry whose `path` no longer exists, or whose type note no longer has that `library` value, is
`library-lock-stale`; the next library operation's preview offers to drop it. A type note's `library: meeting@2`
that disagrees with the lock's version is `library-lock-mismatch`.

The lock never makes a file the library's: deleting or editing an installed type note is an ordinary edit, and
the lock only describes what was installed.

### 10.3 The starter set and packs

**The starter set**, offered when the person enables `types`: `note`, `source`, `capture`, `task`, `project`,
`entry`, `person`, plus the built-in `hub`. Other types are added when first used (a command that makes a meeting
installs `meeting`), or as a pack: `people` (person, organization), `meetings` (meeting, decision), `writing`
(manuscript, chapter), `invoicing` (invoice, organization), `agents` (prompt, instruction, skill, agent, workflow),
`media` (drawing, canvas, dataset), `tools` (tool).

The reference is `proto/review6/library/` (`catalog11.py`, `check11.py`, `names11.py`, the rendered
`plainkeep/types/*.type.md` and `templates/* template.md`; migrates to the kit's `vectors/types/library/`): every
type installs alone, every pack alone and 3,000 random subsets pass with no error, and the complete library has no
error and no warning (95 checks); in real Obsidian its templates make typed records with the core plugins alone
(30 checks). The shared vocabulary has 47 property names, one datatype each, also written as Obsidian's
`.obsidian/types.json`, which Obsidian honours ([Hosts §2](pkf-0.16-hosts.md)).

| Type | Folder | Name | Ids | Kinds | Statuses | Uses | Packs |
|---|---|---|---|---|---|---|---|
| `note` | `Notes/` | `{title}` | on-reference | topic · concept · guide · reference · howto · claim · question · answer · research · spec · runbook · policy | draft · active · snapshot · superseded | knowledge | starter |
| `source` | `Sources/` | `{title}` | on-reference | bookmark · article · post · paper · book · image · video · podcast · course · pdf · product · recording · email · chat | queued · reading · read · dropped | knowledge, media | starter |
| `capture` | `Captures/` | `{title}` | on-reference | text · voice · screenshot | inbox · processed | knowledge | starter |
| `person` | `People/` | `{title}` | on-reference | — | — | knowledge | starter, people |
| `organization` | `Organizations/` | `{title}` | on-reference | company · institution · nonprofit · community · government | — | knowledge | people, invoicing |
| `tool` | `Tools/` | `{title}` | on-reference | — | evaluating · using · dropped | knowledge | tools |
| `drawing` | `Drawings/` | `{title}` | on-reference | excalidraw · tldraw | — | media | media |
| `canvas` | `Canvases/` | `{title}` | on-reference | — | — | media | media |
| `dataset` | `Datasets/` | `{title}` | on-reference | — | — | media | media |
| `task` | `Tasks/` | `{title}` | required | — | inbox · active · waiting · done · dropped | action | starter |
| `project` | `Projects/` | `{title}` | required | project · area · goal | idea @project,goal · active · paused · done @project,goal · dropped @project,goal · archived @area | action | starter |
| `entry` | `Journal/` | `{period}` | on-reference | day · week · month · quarter · year | — | journal | starter |
| `meeting` | `Meetings/` | `{date} {title}` | on-reference | — | scheduled · held · cancelled | action | meetings |
| `decision` | `Decisions/` | `{title}` | required | — | proposed · accepted · rejected · superseded | action | meetings |
| `manuscript` | `Writing/` | `{title}` | on-reference | book · paper · article · essay · post · newsletter · talk · proposal · letter | idea · drafting · revising · final · published | action | writing |
| `chapter` | `Writing/` | `{title}` | on-reference | chapter · scene · appendix · front · back | drafting · revising · final | action | writing |
| `invoice` | `Invoices/` | `{number}` | required | invoice · credit-note | draft · issued · paid · void | action | invoicing |
| `workflow` | `Agents/` | `{title}` | required | — | active · paused | action | agents |
| `prompt` | `Agents/` | `{title}` | on-reference | — | — | — | agents |
| `skill` | `Agents/` | `{title}` | on-reference | — | draft · stable | — | agents |
| `agent` | `Agents/` | `{title}` | on-reference | — | draft · stable | — | agents |
| `instruction` | `Agents/` | `{title}` | on-reference | — | — | — | agents |

**An organisation's procedures are notes.** An organisation that keeps its wiki and SOPs in a Git repository
([Hosts §3](pkf-0.16-hosts.md)) needs no new type: a standard operating procedure is a `note` record of kind
`runbook` (steps to carry out a task), `policy` (a rule people follow) or `howto` (how to do something once).
Statuses `draft`, `active`, `snapshot` and `superseded` give them a lifecycle; `superseded_by` and
[Conventions §2](pkf-0.16-conventions.md)'s freshness rules keep them current.

### 10.4 Upgrades: a three-way diff

When the library offers a newer version of an installed item, plainkeep computes, for the type note and the
template separately:

- **base**: the baseline bytes (§10.2) of the installed version;
- **ours**: the vault's current bytes;
- **theirs**: the bytes the library ships for the new version.

| Case | Result offered |
|---|---|
| ours' raw hash equals `installed` and `installed` equals `baseline` | A replacement by theirs |
| ours differs from base | A merge. **Header**: key by key on persisted values (type notes are flat): a key changed only in theirs takes theirs; changed only in ours keeps ours; changed in both to equal values keeps it; changed in both differently is a **conflict**. Keys keep ours' order; keys new in theirs follow in theirs' order. **Body**: a line-based three-way merge of the raw lines; overlapping changes are conflicts |
| ours is missing | Reinstall, or drop the lock entry |
| no usable baseline | A two-way diff of ours and theirs, `library-baseline-missing` |

The preview shows the resulting bytes and every conflict; the person decides each conflict. Nothing is applied by
itself. An applied upgrade is a plan through the write route ([Operations](pkf-0.16-operations.md)), using narrow
writes where the result allows; it writes the new baseline files and updates the lock entry (`version`,
`installed`, `baseline`) in the same plan, and removes the old baseline files. A type change the upgrade makes is
checked (§9.3) and previewed as any change (§9.4).

### 10.5 Application contracts: deferred

An application contract (mdbase's `implements:` with a field map) says that a local type implements a shared
interface, such as a TaskNotes task, so another application understands it without knowing its field names. 0.16
does not define contracts. They first appear in the types the mdbase mirror generates ([Hosts §5](pkf-0.16-hosts.md)),
where a field map exists. The key `implements` is reserved in type notes (§3.2).

## 11. Claims and diagnostics

### 11.1 The claim `types`

An implementation that claims `types` (part "types 0.16") MUST:

- check type notes as §9.3 says, with the same errors, warnings and reasons;
- validate records against their active type notes (§4) and report the codes below;
- compute the vocabulary (§4.4), the display default (§5.2), the creation order (§5.3) and inverses (§5.4),
  including the holds of §5.5;
- compute the JSON Schema projection (§6) byte-identically to the vectors;
- recognise bundles read-only (§8.1) and route every bundle write to a proposal;
- read and write the lock (§10.2) and compute upgrades (§10.4).

A claim MAY list limits (`limits: ["no bundles"]`, `["no library"]`). A vault is **typed-valid** when it is
Files-valid and, with `types` enabled: every `type` names an active type note; required properties are present;
statuses, kinds, datatypes and kind scopes match; the behaviour keys hold; every typed relation and `file` link has
one `target`; every number is portable. Body links that are unresolved, host-dependent or ambiguous are diagnostics,
never faults. A reader MUST NOT reject a vault for unknown properties, unknown types or broken links.

Vectors migrate from `proto/review6/library/`, `proto/review7/library/` and the round-eight and round-nine cases
into the kit's `vectors/types/`: value grammar, datatypes, creation order, inverses in both arrival orders,
projection bytes, bundle eligibility and targeting, templates, the library and the lock. Everything not yet run
against an implementation is `staged`.

### 11.2 Diagnostics

Effects: **refuse** stops the type note (or the create) from being used; **hold** keeps the thing as found and
holds writes or effects that depend on it; **report** only reports.

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `type-invalid` | error | refuse | A type note fails a check of §9.3; `reason` names which (`nested-value`, `schema-key`, `name`, `bad-declaration`, `value-grammar`, `duplicate-declaration`, `empty-declaration`, `core-key`, `template`, `name-format`, `folder`, `behaviour-key`, `kind-scope`, `semantic-missing`, `bundle-main-name`, `items-datatype`) |
| `type-key-reserved` | warning | report | A type note has `implements` or `storage`; kept and ignored |
| `reserved-key` | error | refuse | A type note declares, requires or defaults a `_` key |
| `reserved-default` | error | refuse | A default for `id`, `type`, `kind`, `generated_by`, `derived_from`, `author` or a `_` key |
| `default-duplicate` | error | refuse | Two defaults for one key |
| `default-undeclared` | error | refuse | A default for a key the type does not declare and that is not an unreserved core key |
| `vocabulary-conflict` | error | hold | A property name with two datatypes; both type notes held (§5.5) |
| `inverse-undeclared` | error | refuse | An inverse whose forward property is not a declared `link`/`links` |
| `inverse-conflict` | error | hold | Two forward properties share an inverse name, or an inverse name collides with a property, core key or `_` key; both type notes held (§5.5) |
| `inverse-held` | error | refuse | An actionable request names an inverse of a held type note |
| `type-held` | info | report | A record of a held type note; not typed-validated |
| `type-absent` | warning | report | A note's `type`, or a `link(t)`, names a type with no type note (with `types` enabled) |
| `neighbour-absent` | warning | report | `## Not this` names a type the vault lacks |
| `near-duplicate` | warning | report | Statuses and properties overlap another type note's by 80% or more |
| `required-missing` | error | report | A required property is absent, null, `""` or `[]` |
| `datatype-mismatch` | error | report | A value fails its datatype |
| `enum-value` | error | report | An `enum` value is not declared |
| `set-value` | error | report | A `set` item is not declared |
| `set-duplicate` | error | report | A `set` item repeats |
| `status-value` | error | report | A status not declared, or not applicable to the record's kind |
| `kind-value` | error | report | A kind not declared |
| `property-kind-scope` | error | report | A kind-scoped property has a value on a record of another kind |
| `relation-unresolved` | error | report | A typed relation or `file` value has no single `target` |
| `link-type` | error | report | A typed relation reaches a record of the wrong type |
| `inverse-shadowed` | warning | report | A record stores a key named like an inverse |
| `item-type` | error | report | A collection item's type is outside `item_types` |
| `collection-duplicate` | warning | report | A collection lists one target twice |
| `append-only-changed` | error | report | A line in an `append_only` section changed or was removed |
| `changed-after-<status>` | error | report | A frozen key or section changed, with evidence of the freeze |
| `duplicate-<key>` | error | report | A `unique` property's value occurs twice among the type's records |
| `template-date-in-journal` | warning | report | The journal's template carries `{{date}}` |
| `bundle-forbidden` | warning | report | A qualifying main in the root, `plainkeep/`, `.plainkeep/`, the templates folder or an `ignore` glob |
| `bundle-competing` | warning | hold | Two qualifying mains in one folder; no bundle until resolved |
| `bundle-nested` | warning | report | A qualifying main inside a bundle; it is a member |
| `bundle-pending` | warning | hold | A bundle claim that arrived from outside; actions on its members held until confirmed |
| `bundle-member-id` | warning | hold | An id in a member's header; inbound references to it held |
| `bundle-symlink` | warning | hold | A symbolic link inside a bundle |
| `bundle-incomplete` | warning | hold | An unhydrated placeholder inside a bundle |
| `bundle-foreign-entry` | warning | hold | An ignored descendant, reparse point or mount point inside a bundle |
| `bundle-unrepresentable` | warning | hold | An entry name `pkf-tree/2` cannot encode |
| `library-lock-invalid` | warning | report | The lock is unreadable or of an unknown version; treated as absent |
| `library-lock-stale` | info | report | A lock entry whose file or `library` value is gone |
| `library-lock-mismatch` | warning | report | A type note's `library` version differs from the lock's |
| `library-unlocked` | info | report | A type note with `library` and no lock entry |
| `library-baseline-missing` | warning | report | No baseline bytes matching the lock; upgrades are two-way |

Hold effects in this table hold plainkeep's writes and effects on the things named; they never change bytes.

## 12. Changes from 0.15

Decisions are in [Page 34](../pages/34-review-response.md); round-ten findings in [Page 32](../pages/32-advisor-review.md).

**Changed**

- 0.15 §§16–22 became this part; a *contract* is now a *type note* (R98, R110).
- Type notes stay flat and the shorthand is the authored form; a nested value in a defined key is `type-invalid`
  (R109).
- The value grammar is pinned: Unicode 16.0 letters and decimal digits, `-`, `_`, `.`, space; 1–64 code points;
  precomposed letters; it now governs type names, property names, kinds, statuses and inverse names as well as
  `enum`/`set` values; record values match only as text (R111).
- Duplicate and empty declarations are `type-invalid` (R111).
- Under a conflict, held type notes' records are reported `type-held` instead of keeping their last validation,
  and inverse requests for the held names return `inverse-held` (R111; Page 32 D).
- The creation order now validates scalars, then allocates the final path, then verifies links (Page 32 D, the
  defaults-before-filename finding). The defaults example is printed once in §5.3 (Page 32 D, polish).
- Bundles are recognised read-only; every bundle write is a proposal (`bundle-read-only`). The bundle tree hash is
  `pkf-tree/2` from Storage (R114, R125).
- Collections and saved queries refer to Query (R112).
- `type-absent` is reported only with `types` enabled.

**New**

- §5.1: persisted, effective and projected values; a displayed default never activates behaviour (R109).
- §6: the normative projection to JSON Schema 2020-12 with its mapping table, projected values and the list of
  disagreements (R109).
- §10.2: the lock `plainkeep/types/library.lock`, the baseline files, and §10.4's three-way upgrade (R110).
- §10.3: SOPs as `note` records of kinds `runbook`, `policy`, `howto` (R127).
- §10.5: application contracts deferred; `implements` reserved (R110).
- Precise forms for `date`, `datetime` and `url`; `required` defined on persisted values (null, `""`, `[]` fail).
- Named codes for faults 0.15 described without codes: `required-missing`, `datatype-mismatch`, `enum-value`,
  `status-value`, `kind-value`, `property-kind-scope`, `relation-unresolved`, `link-type`, `neighbour-absent`,
  `near-duplicate`, `type-key-reserved`, `bundle-incomplete`, `bundle-foreign-entry`, `bundle-read-only`, the
  `library-*` codes (R100).

**Removed**

- `/` from the value grammar (R111).
- The code `value-grammar`; it is now a reason of `type-invalid` (R111).
- The `storage` key, `storage: table`, the transition on a storage change and `row-target-in-link` (R131).
- The `pkf-tree/1` encoding text and the inferred-modes rule, now `pkf-tree/2` in Storage §3 (R114, R125).
- Whole-folder bundle writes by plainkeep (R114).
- "A saved query is not part of the format" (R112).
