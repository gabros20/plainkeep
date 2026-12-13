---
doc: pkf-0.18-types
title: "PKF 0.18 · Types"
kind: spec
status: current
supersedes: pkf-0.16-types
date: 2026-12-13
---
# PKF 0.18 · Types

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **Replaces:** [Types 0.16](pkf-0.16-types.md) (unchanged in 0.17)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Files](pkf-0.18-files.md) · [Records](pkf-0.18-records.md) · [Contracts](pkf-0.18-contracts.md) · [Query](pkf-0.18-query.md) · [Operations](pkf-0.18-operations.md) · [Conventions](pkf-0.18-conventions.md) · [Hosts](pkf-0.18-hosts.md)

This part says what a **type** is: a note in `plainkeep/types/` that tells people, agents and programs what records
of one kind hold, how they are created and what they mean. It defines type notes, the datatypes and their value
grammar, the vocabulary (which property names may be shared and how), the three views of a value (persisted,
effective, projected), creation defaults and computed inverses, the normative projection of a type to JSON Schema
2020-12, templates and generated names, the behaviour keys, how a type is added and changed, and how a type is
versioned and its records migrated. It is for anyone who validates typed notes or builds forms, tool schemas or
mirrors from them. It carries one claim, `types` (§10).

A type is **local**: it belongs to the vault and its owner may change it. What another application may rely on is a
**contract**, a separate, immutable, versioned interface that a type implements through a binding
([Contracts](pkf-0.18-contracts.md)). Packs, which distribute types, contracts and bindings together, and the lock
that records what a pack installed, are also in Contracts. Bundles and collections, which 0.16 defined here, are
representations and primitives of [Records](pkf-0.18-records.md) (§§6, 9 there).

It depends on [Files](pkf-0.18-files.md) and [Records](pkf-0.18-records.md). The key words MUST, SHOULD and MAY
follow RFC 2119.

## 1. Scope

**Types is a feature.** A vault turns it on in its manifest (§2). A vault without it is complete: every rule of
Files holds, and a `type` property is an ordinary property.

**A type never moves a file.** It says where plainkeep *creates* new records of the type, which template makes
them, what they must hold, and which parts lock in which status. A record may live in any folder. Moving it, or
changing its `type`, is an edit and nothing else ([Files §12](pkf-0.18-files.md)). A folder never decides a type.

**A type note is data, and it is valid on its own.** Everything a type does is a key in its type note, defined
once here (or, for a key another part defines, in that part), so another implementation reads the same note and
enforces the same things. Conventions give some keys their meaning (`max_words`, `sealed`, `derived`, `promote`;
[Conventions](pkf-0.18-conventions.md)); a type note that uses such a key lists the convention in `uses`.

**Type notes stay flat.** A type note is an ordinary note whose header holds only flat values (text, numbers,
booleans, null, lists of these), so Obsidian's Properties view and any Markdown editor can read and edit it. The
shorthand (`"start: datetime"`, `"people: links(person)"`) is the authored form. JSON Schema is a projection
computed from it (§6), never a second authored form.

**No inheritance.** A type does not extend another type. Shared meaning across types is expressed by contracts a
type implements ([Contracts §1](pkf-0.18-contracts.md)); a type may implement any number of them.

**Terms used in this part.**

| Term | Meaning |
|---|---|
| Type note | The note `plainkeep/types/<name>.type.md` that defines a type (§3) |
| Active type note | A type note in a vault with `types` enabled that passes every error check of §8.3 and is not held (§5.5) |
| Record | An independently addressable unit of meaning ([Records §3](pkf-0.18-records.md)); here, mostly a note with an active type |
| Physical class | How a property's value is stored and shown by hosts: `text`, `list`, `number`, `checkbox`, `date` or `datetime` (§4.4) |
| Vocabulary | The vault-wide map from each declared property name to its physical class, with each type's own datatype for it (§4.4) |
| Declaration | One entry of `properties`, `required`, `statuses`, `kinds`, `defaults` or `inverses` |
| Persisted, effective, projected value | The three views of a value (§5) |
| Typed validation | Checking a record against its applicable type definition (§4, §8, §9.3) |
| Type version | The integer `version` of a type note: the version of the local schema (§9.1) |
| Applicable definition | The one type definition a record is read under: the active type note, or a version snapshot (§9.3) |
| Binding | A file that maps a type's properties to a contract ([Contracts §3](pkf-0.18-contracts.md)); a type lists its bindings in `implements` |

## 2. Turning types on

The manifest's `features` list enables types with `types` (or `types@0.18`; [Files §4](pkf-0.18-files.md)).
Enabling it is an activation: it is previewed ([Operations §3](pkf-0.18-operations.md)) and needs the person's
consent. The preview lists:

- every type note already in `plainkeep/types/`, with the result of its checks (§8.3);
- every note whose `type` names an active type note, which typed validation will now read, with its diagnostics;
- every note whose `type` names no type note (`type-absent`, a warning; the note keeps its bytes);
- the starter packs the person may install ([Contracts §7](pkf-0.18-contracts.md)), each type note, template,
  binding and contract they would write, and any file already at one of those paths (a collision the person
  resolves; nothing is overwritten). Installing a pack also enables `contracts`, in the same preview;
- every folder that would become a bundle because a type note declares `bundle` ([Records §6](pkf-0.18-records.md)).

Confirmation applies to what was previewed. If those inputs change before commit, a new preview is shown. Each
note keeps its bytes; enabling types writes only the files the person approved.

**After activation.** A note's `type` is interpreted when its value is the `name` of an active type note. Until
then it is an ordinary property. A note's `status` is interpreted only by an active type note, for the note's kind
(§3.3, §5.2). An unrecognised status stays in the file and is diagnosed (`status-value`). A note's `type_version`
is interpreted only by an active type note (§9.3).

**Write fence.** An implementation that does not implement `types` MUST still read the vault under Files and
SHOULD say that it ignores `types`. It MUST NOT create, retype, migrate or apply a behaviour key to a record whose
type note is active; other notes it may write under Files and Operations. An implementation that implements `types`
but not a convention a type note lists in `uses` fences only the records of that type ([Files §13](pkf-0.18-files.md):
the smallest safe scope).

## 3. Type notes

### 3.1 Where and what

A type is the note `plainkeep/types/<name>.type.md` with `type: type` in its header, directly in `plainkeep/types/`
(not in a subfolder). The dotted suffix (like Excalidraw's `.excalidraw.md`) keeps a bare `[[Meeting]]` from ever
reaching the type note. A type note has two halves: a **syntactic part** (the header, which programs check) and a
**semantic part** (the body, which explains to people and agents what the type means).

```yaml
---
type: type
name: meeting
version: 2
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
implements:
  - meeting-event
uses:
  - action
pack: org.plainkeep.pack.action@1.2.0
---
```

A type exists when its file is a valid note whose header is a valid type note. Nothing else registers it.

### 3.2 Header keys

| Key | Meaning |
|---|---|
| `name` | The type's name, the value records carry in `type`. A value of the grammar of §4.2 that is also a portable file name ([Files §8](pkf-0.18-files.md)); the file name is `<name>.type.md` |
| `version` | The type version: an integer from 1 to 999999 (§9.1). Absent means `1` |
| `folder` | Where plainkeep creates new records of the type. Several types may share one; nothing is ever moved into or out of it. A portable name |
| `template` | The type's template file, in path form (§7) |
| `name_format` | How plainkeep names a new record (§7.4). Default `{title}` |
| `ids` | `required`: plainkeep gives each record an id when it creates or first acts on it; `on-reference` (default): only when a durable reference needs one ([Records §4](pkf-0.18-records.md)). (Not `id`: a type note is a note, and `id` in its header is its own identity) |
| `statuses`, `kinds` | Allowed `status` and `kind` values (§3.3). A status may be scoped to kinds (`archived @area`) |
| `required` | Properties every record MUST have (§4.5); `name @kind` requires it only for those kinds |
| `properties` | Property declarations, `"name: datatype"`, optionally ` @kind1,kind2` to allow the property only for those kinds (§4) |
| `defaults` | `"<key>: <value>"` creation values for records plainkeep creates (§5.3) |
| `inverses` | `"<property>: <inverse name>"` pairs naming the computed inverse of a link property (§5.4) |
| `append_only` | Body sections whose lines are only ever added (§8.1) |
| `frozen`, `frozen_from` | Sections and keys that a status locks (§8.1) |
| `unique` | Properties whose value is unique among the type's records where present (§8.1) |
| `implements` | The names of the bindings through which the type implements contracts (§3.5, [Contracts §3](pkf-0.18-contracts.md)) |
| `record_versions` | `true` to write `type_version` into the records plainkeep creates or migrates (§9.3). Default `false` |
| `suffixes` | Dotted suffixes in names that plugins write (`excalidraw`; [Conventions §5](pkf-0.18-conventions.md)) |
| `uses` | The conventions whose keys the type note uses |
| `max_words`, `sealed`, `derived`, `promote` | Convention keys: a word limit per kind ([Conventions §2](pkf-0.18-conventions.md)); sealed sections, derived sections and index-only derived properties, and derived properties a process may write once when absent ([Conventions §5](pkf-0.18-conventions.md)). Their values follow the flat-value rule below; their meaning is the convention's |
| `representation` | The representation the type's records are expected to have (`asset-record`, `bundle`, `dataset`); its meaning and checks are [Records §3](pkf-0.18-records.md)'s. Absent: no expectation; Records §3 decides from the files |
| `pack` | Where the type came from (`org.plainkeep.pack.action@1.2.0`), when a pack installed it. The pack lock records its digests ([Contracts §7](pkf-0.18-contracts.md)). Descriptive: it never makes the file the pack's |
| `bundle` | The main file name that makes a folder one record of this type (`SKILL.md`). Its meaning, checks and diagnostics are [Records §6](pkf-0.18-records.md)'s |
| `item_types` | The types a collection's `items` may name. Its meaning and diagnostics are [Records §9](pkf-0.18-records.md)'s |
| `icon`, `color`, `label`, `order` | Presentation hints for any host: an icon name (Lucide or Phosphor, kebab case), a color name, the plural label for lists and sidebars, a sort position among types |
| `display` | The properties a list or table view of the type shows, in order |

Conventions add keys of their own. A key a reader does not know is kept and ignored, like any unknown key
([Files §5](pkf-0.18-files.md)), except the reserved keys below.

**Reserved keys.**

| Key | Rule |
|---|---|
| `schema` | Never a type-note key: JSON Schema is a projection (§6), not an authored form. Its presence is `type-invalid` (reason `schema-key`) |
| `storage` | Retired with the `tables` capability in 0.16. Kept, ignored, reported `type-key-reserved` |
| `library` | Replaced by `pack` in 0.18. Kept, ignored, reported `type-key-reserved` |
| `extends`, `inherits` | Reserved: type inheritance is not part of PKF (§1). Kept, ignored, reported `type-key-reserved` |

**Every value is flat.** Each key above holds a scalar or a list of scalars in the Files value model ([Files
§6](pkf-0.18-files.md)). A nested list or map, or any other `unsupported-value`, in a key this part defines makes
the type note `type-invalid` (reason `nested-value`). Lists are block or flow lists; writers keep the style a key
already has ([Files App. H](pkf-0.18-files.md)).

**Presentation hints describe, never decide.** `icon`, `color`, `label`, `order` and `display` tell a host how the
type may look. They have no effect on validation, identity, placement or the hash of any record, and a host may
ignore them. A host profile ([Hosts](pkf-0.18-hosts.md)) says which of them the host reads, and how plainkeep
mirrors them into the host's own settings when the host keeps them elsewhere.

Editing a hint, a default or an inverse changes the type note's own content hash. It changes no record of the
type. Editing a type note never changes a record's hash ([Files §7](pkf-0.18-files.md)); it may change how a record
is interpreted, which the interpretation digest records ([Records §4](pkf-0.18-records.md), §6.1 below).

### 3.3 Kinds and statuses

**Kinds are metadata.** A kind shares the whole type. A different lifecycle is a different type (§8.2).

- `kinds` lists the allowed values of `kind`. Each is a value of §4.2.
- `statuses` lists the allowed values of `status`, **in order**: the order is the status order used by
  `frozen_from` (§8.1) and by the display default (§5.2). Each entry is a value of §4.2, optionally followed by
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
`## Meaning` and `## Not this`, instead of making a near-copy. Core's `schemas` operation returns them
([Application API §2](../engine/application-api-1.md)).

### 3.5 `implements`

`implements` lists binding names ([Contracts §3](pkf-0.18-contracts.md)): each entry is a binding name of
[Contracts §3](pkf-0.18-contracts.md)'s grammar (lowercase ASCII letters, digits, `.`, `_`, `-`; 1 to 64
characters; not starting or ending with `.`, `_` or `-`), and names the file `plainkeep/bindings/<entry>.json`.
A binding is in force only when **both** sides agree: the type note lists it, and the binding's own `type` member
names this type. A binding file that no type note lists stays as found and has no effect.

An entry that does not have the binding-name form is `type-invalid` (reason `implements`). Everything else about a
listed binding (whether its file exists, parses, names this type, resolves to a contract and maps fields
compatibly) is checked by [Contracts §3](pkf-0.18-contracts.md) and reported with Contracts' codes; a faulty
binding never stops the type note being active. Adding, removing or reordering entries of `implements` changes no
record's validity under this part.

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

A declaration MUST NOT name a core key (the list and each key's owner are [Files §5](pkf-0.18-files.md): `type`,
`id`, `kind`, `status`, `type_version` (whose meaning is §9.3), the asset keys, `items` and the others)
(`type-invalid`, reason `core-key`), nor a key starting with `_` (`reserved-key`). `items` belongs to
[Records §9](pkf-0.18-records.md), which fixes its datatype; a type narrows it only with `item_types` (§3.2).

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
`inverses` or `defaults`'s keys (`default-duplicate` for `defaults`), a binding named twice in `implements`, and an
empty `enum()` or `set()` are `type-invalid` (reasons `duplicate-declaration`, `empty-declaration`). Values compare
by exact code points.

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
| `number` | A number; or a quoted string whose text is a number that is not portable ([Files §6](pkf-0.18-files.md)). Any other quoted string is `datatype-mismatch`, and the string is kept |
| `boolean` | `true` or `false` |
| `date` | Text of the form `date` below |
| `datetime` | Text of the form `datetime` below |
| `url` | Text: a scheme (an ASCII letter, then ASCII letters, digits, `+`, `-` or `.`), `:`, then one or more code points none of which is white space (Unicode `White_Space`) or a control character (`Cc`) |
| `email` | One string of at most 254 bytes in UTF-8 with exactly one `@`, no white space (`White_Space`) or control characters (`Cc`), a non-empty local part, and a domain part that contains a `.` and does not start or end with one. Nothing else is checked: not deliverability and not internationalized-domain rules |
| `enum(a, …)` | Text equal to one declared value (`enum-value` otherwise) |
| `set(a, …)` | A list whose items are text from the declared values. A repeated item is `set-duplicate`, an undeclared item `set-value`; both keep the bytes. Stored order is kept and is part of the content hash, but validation and queries treat the value as a set |
| `list` | A list of scalars |
| `link(t)` | One link, quoted, in a form of [Files §9](pkf-0.18-files.md), whose `target` is one record of type `t` (any record for `any`) |
| `links(t)` | A list of such links |
| `file` | One reference to an asset: a quoted link whose `target` is an asset, or a declared-root reference `root:<root>/<path>` ([Files §10](pkf-0.18-files.md)) |

Null is the empty value of every datatype: a property that is present and null is valid unless it is required
(§4.5).

**Date and time forms.**

```
date      = year "-" month "-" day          ; 4DIGIT "-" 2DIGIT "-" 2DIGIT
datetime  = date "T" hour ":" minute [ ":" second [ "." 1*9DIGIT ] ] [ zone ]
zone      = "Z" / ( "+" / "-" ) hour ":" minute
```

`year` is 0001–9999, `month` 01–12, `day` a day that exists in that month of the proleptic Gregorian calendar,
`hour` 00–23, `minute` and `second` 00–59 (no leap second). `T` and `Z` are uppercase (ABNF string literals here are
case-sensitive). A `datetime` without a zone is **floating**: a clock time whose instant depends on a time zone
([Query §2](pkf-0.18-query.md) resolves it in the vault's `timezone`). Obsidian's Bases compares a `datetime` with a
zone as text ([Hosts §2](pkf-0.18-hosts.md)); types that need time ordering in Bases SHOULD use `date`, or a
`datetime` in UTC with `Z`.

**Links.**

- `link(t)` to a type the vault does not have validates as `link(any)` and is reported `type-absent`. A type
  never fails because another type is missing, so any type installs alone ([Contracts §7](pkf-0.18-contracts.md)).
- A link whose target is a record of another type is `link-type`.
- A link-valued property is a **typed relation**: stored on one side only, written as a quoted link
  (`up: "[[Kitchen renovation]]"`, or `up: "[Kitchen renovation](../Projects/Kitchen%20renovation.md)"` where the
  vault writes Markdown links; [Files §9](pkf-0.18-files.md)), and it MUST have one `target` under typed
  validation. A relation whose bare name became ambiguous, or that reaches nothing, is `relation-unresolved`; its
  repair is the path form or the id form. A link in the body is a **mention**: it may point at a page not yet
  written, and navigates as Obsidian does.
- A typed relation to a bundle, or to one of its members, targets as [Records §6](pkf-0.18-records.md) says.

### 4.4 The vocabulary: one physical class per name, local constraints per type

A property name means three different things at three layers, and each layer has its own rule:

| Layer | What it fixes | Rule | Owner |
|---|---|---|---|
| **Physical compatibility** | How the value is stored and how hosts show and edit it | One **physical class** per property name across the vault's active type notes | This section |
| **Type-local constraints** | Which values are valid for records of one type: enum and set values, link targets, required, kind scopes, behaviour keys | Each type decides for its own records. Two types may constrain one name differently | §§4.1–4.6, §8 |
| **Contract semantics** | What an application may rely on | A contract field is reached through a binding, never by a shared property name | [Contracts §6](pkf-0.18-contracts.md) |

**Physical classes.** Every datatype has one physical class. The classes are the property types Obsidian keeps
for a whole vault: "once a property type is assigned to a property name, all properties with that name across your
vault will use the same type" ([Obsidian Help · Properties](https://help.obsidian.md/properties); measured
behaviour in [Hosts §2](pkf-0.18-hosts.md)).

| Physical class | Datatypes | Obsidian property type |
|---|---|---|
| `text` | `text`, `url`, `email`, `enum(…)`, `link(t)`, `file` | Text |
| `list` | `list`, `set(…)`, `links(t)` | List |
| `number` | `number` | Number |
| `checkbox` | `boolean` | Checkbox |
| `date` | `date` | Date |
| `datetime` | `datetime` | Date & time |

**The rule.** A property name has the same physical class in every active type note of the vault that declares it.
A type note that would give a declared name a second physical class is `vocabulary-conflict`, an error on the type
notes involved, which are held (§5.5). Within one physical class, types are free: `priority` may be
`enum(low, high)` in `task` and `enum(p1, p2, p3)` in `issue`; `related` may be `links(source)` in `reference` and
`links(person)` in `meeting`; `status` holds each type's own statuses. Nothing is reinterpreted: a value is always
validated by the definition that applies to its own record (§9.3).

A declaration never names a core key (§4.1), so the vocabulary covers only declared names and
never conflicts with a core key; how a core key is stored is its defining part's ([Files §5](pkf-0.18-files.md)).

**The vocabulary** is, for each declared property name *p*:

- `class(p)`: its physical class (absent while *p* is in conflict);
- `datatype(T, p)`: the datatype each active type note *T* declares for *p*, with its kind scope;
- `common(p)`: the datatype, when every active type note that declares *p* declares the same datatype text;
  otherwise none.

**The datatype of *p* for a record** *r* is `datatype(T, p)` when *r*'s type *T* is active and declares *p* (under
*r*'s applicable definition, §9.3); otherwise `common(p)`; otherwise there is none. This is the one datatype a
reader uses to interpret a value outside its type's own validation, and the "physical datatype" Query's kinds read
([Query §3](pkf-0.18-query.md)). Two types that both declare `due: date` give every record the datatype `date` for
`due`; `priority` declared as two different enums gives each record its own type's enum, and a record of a third type
that does not declare `priority` has none.

[Query](pkf-0.18-query.md) reads the vocabulary to type comparisons (Query §3); host mirrors read `class(p)`
([Hosts §2](pkf-0.18-hosts.md)); contract bindings read `datatype(T, p)` ([Contracts §3](pkf-0.18-contracts.md)).
A name in conflict has no vocabulary entry until the conflict is resolved.

**A pack that needs another class for an existing name** does not install over it: the install preview offers a
local rename and generates the binding for the new name ([Contracts §6](pkf-0.18-contracts.md)).

**Vectors** (kit `vectors/types/vocabulary/`, `staged`):

| Active type notes | Result |
|---|---|
| `task`: `"priority: enum(low, high)"`; `issue`: `"priority: enum(p1, p2, p3)"` | Valid. `class(priority)` = `text`; `common(priority)` none |
| `reference`: `"related: links(source)"`; `meeting`: `"related: list"` | Valid. `class(related)` = `list` |
| `meeting`: `"start: datetime"`; `trip`: `"start: date"` | `vocabulary-conflict` on both; both held; no entry for `start` |
| `invoice`: `"number: number"`; `ticket`: `"number: text"` | `vocabulary-conflict` |
| `a`: `"due: date"`; `b`: `"due: date @x"` | Valid; kind scopes are local |

### 4.5 Required

A required property is satisfied when the persisted value is present and not null, not the empty text `""`, and
not the empty list `[]` (`required-missing` otherwise). A required property scoped to kinds (`start @meeting`) is
checked only for records of those kinds. A display default (§5.2) never satisfies a requirement: a required
`status` that is absent is `required-missing` even though a status is displayed.

### 4.6 Kind scopes on properties

A property declared with ` @kind1,kind2` is allowed only on records of those kinds. On a record of another kind,
or with no kind, a present non-null value is `property-kind-scope`; the bytes stay.

## 5. Values, defaults and inverses

### 5.1 Three views of a value

Every API that returns a record's values MUST say which view it returns. Core's surfaces label them
([Application API §3](../engine/application-api-1.md)); [Query](pkf-0.18-query.md) reads persisted values unless a
predicate asks for effective ones.

| View | What it is | Used for |
|---|---|---|
| **Persisted** | The header's value under the Files value model: absent, null, or a value ([Files §6](pkf-0.18-files.md)). Hashed; the only view written | Validation, `required`, `unique`, freezes, lifecycle effects, every action and job, preconditions |
| **Effective** | The persisted values, plus the **display default** of `status` (§5.2), plus the **computed inverses** (§5.4) as members of their own, never under a stored key | Display: lists, Properties panels, a record view for a person or an agent |
| **Projected** | The persisted values converted to the JSON data model for a consumer of the JSON Schema projection (§6.4) | The mdbase mirror, MCP tool schemas, web-app forms, exports to JSON |

A **contract view** — what an application sees through a contract — is built from projected values by a binding;
it is defined in [Contracts §4](pkf-0.18-contracts.md) and is never a fourth stored form.

**A displayed default never activates behaviour.** Actions, locks, freezes, recurrence, jobs, uniqueness and
required checks read persisted values only. A selection made through effective values MUST NOT drive an effect
([Query §3](pkf-0.18-query.md), `query-effective-in-effect`). Creation defaults (§5.3) are not an effective view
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
`type_version`, `author`, `external_ids`, `derived_from`, `generated_by`, `provenance` (their meaning is [Records §§4, 10](pkf-0.18-records.md)'s) and `_` keys cannot be defaults (`reserved-default`).

When plainkeep creates a record, its first bytes are computed in this order, and in no other. [Files
§12](pkf-0.18-files.md), §7 here, [Contracts §5](pkf-0.18-contracts.md) and every engine API that creates records
refer to it:

1. **Template.** The template's header (§7.1), with its empty values: a bare `key:` (null) or `[]`.
2. **Defaults.** Each default whose key the template leaves empty (null or `[]`) or omits.
3. **Caller.** Each value the caller gives replaces steps 1–2 for that key. An explicit null from the caller
   stays null, except for `status`: a null `status` from the caller means "the type's starting status" and goes
   to step 5. A caller value for `type_version` that differs from the type's `version` holds the create
   (`type-version-value`).
4. **Kind.** `kind` is now final (caller, else template).
5. **Status.** If `status` is still absent or null, the first status applicable to that kind (§3.3), if any.
6. **Scalar validation.** Every value that is not a link is validated (§4): datatypes, `enum` and `set` values,
   the status for the kind (a default status must be allowed for the kind), kind scopes. A fault holds the create.
7. **Final path.** The record's folder and name are allocated from `folder` and `name_format` (§7.4) with the
   values of steps 1–6, so a `{start:date}` supplied by a default names the file, then made portable and free
   ([Files §8](pkf-0.18-files.md)).
8. **Links.** Each link value, from a default or the caller, is resolved by `target` from the final path and
   written in the verified form ([Files §9](pkf-0.18-files.md)). A refused link holds the create.
9. **Write.** If the type note has `record_versions: true`, `type_version` is set to the type's `version`. The
   whole record is validated, including `required`, and written with the canonical serialisation ([Files
   §12](pkf-0.18-files.md)): keys in the template's order, then the type's property order, then insertion order;
   `type_version`, when written and not in the template, directly after `type`. A required id is included
   ([Records §4](pkf-0.18-records.md)).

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
- inverse edges come only from links with a verified `target` ([Files §9](pkf-0.18-files.md)), never from
  `navigate`. An ambiguous or missing link adds no inverse edge and is reported where the forward property is.

A record that stores a key with an inverse's name (`children:` written by hand) keeps it; the key is reported as
`inverse-shadowed`, and the effective inverse uses the computed edges. A property without a declared inverse is
still found by backlinks and by [Query](pkf-0.18-query.md)'s `links_to`.

Inverse names are not query fields at Query level 1: a query names the forward property
(`{"field": "up", "links_to": {"path": "Projects/Kitchen renovation.md"}}`). A binding may expose an inverse to a
contract as a read-only computed field ([Contracts §3](pkf-0.18-contracts.md)).

### 5.5 Conflicts hold both type notes, independent of arrival order

The check runs over the set of type notes present, so its result never depends on the order in which they
arrived. When two type notes conflict (`inverse-conflict`, `vocabulary-conflict`), **both are held** until a
person changes one so that the set passes. While a type note is held:

- plainkeep creates no record with it, runs no behaviour key or lifecycle effect on its records, runs no migration
  of its records, and displays no status default for them;
- its records are not typed-validated: each is reported `type-held` (info), and nothing is carried over from an
  earlier validation, so two copies that received the type notes in different orders, or a fresh index, report the
  same thing;
- its bindings are not in force: its records are members of no contract ([Contracts §4](pkf-0.18-contracts.md));
- **actionable inverse requests are suppressed**: no inverse edge is computed for either conflicting inverse
  name, and a request that names one (a record view's inverse member, a check, a plan or a job that reads
  inverses) returns `inverse-held` instead of a result. Forward links stay visible as backlinks and stay queryable
  by `links_to`, because they are stored data.

Vectors (kit `vectors/types/inverses/` and `vectors/types/vocabulary/`, `staged`): two conflicting type notes in both
arrival orders and on an empty rebuild give the same holds, the same `type-held` records and no inverse edges;
removing one inverse name, or changing one datatype so that the classes agree, releases both type notes in one step.

## 6. Projection to JSON Schema

### 6.1 What the projection is

Every active type note has one **projection**: a JSON Schema 2020-12 document computed from its header by the
rules below. Two implementations MUST compute the same JSON value; serialised as canonical JSON (RFC 8785, the JSON Canonicalization
Scheme; for the values a projection holds, the same bytes as the canonical JSON of [Files App. C](pkf-0.18-files.md):
keys sorted by UTF-16 code units, no whitespace, integers in plain decimal) its bytes are equal, so it can be hashed
and compared. The kit's vectors (`vectors/types/projection/`, `staged`) give the expected bytes for every type in
the plainkeep starter packs.

The **schema digest** of a type note is `sha256:` followed by the lowercase hexadecimal SHA-256 of those canonical
bytes. It identifies the validation meaning of a type independently of its formatting, its hints and its body
outside `## Meaning`. [Records §4](pkf-0.18-records.md) composes it, with binding and contract digests
([Contracts §§2–3](pkf-0.18-contracts.md)), into a record's interpretation digest.

The projection feeds the mdbase mirror ([Hosts §5](pkf-0.18-hosts.md)), MCP tool schemas and web-app forms
([Application API §3](../engine/application-api-1.md)). It is **a validator hint, not the authority**: where a JSON
Schema validator and typed validation disagree, typed validation is right. Known classes of disagreement are listed
in §6.5.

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
  "x-pkf-version": <version>,
  "x-pkf-order": [ …declared property names in declaration order… ]
}
```

- `description` is the own text of the `## Meaning` section, by the section projection of
  [Files §11](pkf-0.18-files.md), with leading and trailing white-space lines removed. Omitted when empty.
- `additionalProperties` is always `true`: unknown keys are valid in PKF ([Files §5](pkf-0.18-files.md)).
- `properties` has one entry for `type`, for `kind` when `kinds` is set, for `status` when `statuses` is set, for
  `type_version` when `record_versions` is `true` (`{"type": ["integer", "null"], "minimum": 1}`), for `id`
  (`{"type": ["string", "null"], "pattern": "^pk_[a-z2-7]{20}$"}`) always, and for each declared property.
  `id` and `type_version` are never in `required`, even with `ids: required` or `record_versions: true`: a record
  created by another tool has neither until plainkeep first acts on it.
- Every property entry carries `"x-pkf-datatype"` with the declaration's datatype text exactly as written
  (`"links(person)"`), so the shorthand can be read back from the projection.
- Annotations with no JSON Schema meaning are carried as `x-pkf-*` members: `x-pkf-inverse` on a forward
  property (its inverse name), `x-pkf-unique: true`, `x-pkf-frozen-from` and `x-pkf-frozen` at the top level,
  `x-pkf-append-only`, `x-pkf-bundle`, `x-pkf-uses`, `x-pkf-folder`, `x-pkf-name-format`, each emitted only when
  the type note has the key, with its value as projected (§6.4). A consumer MUST NOT enforce them as JSON Schema.
  `x-pkf-type`, `x-pkf-version` (the type version, `1` when the key is absent) and `x-pkf-order` are always
  emitted. `implements`, `pack`, `record_versions` and the presentation hints are not projected: bindings are
  digested separately ([Contracts §3](pkf-0.18-contracts.md)).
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
  "x-pkf-version": 2,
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
| number | a JSON number whose text is the exact decimal spelling of [Files App. C](pkf-0.18-files.md) (`12.50` → `12.5`, `0x1F` → `31`) |
| true, false, null | `true`, `false`, `null` |
| list | array, in stored order |
| unsupported value | `{"$unsupported": "<source>"}` as [Files App. R](pkf-0.18-files.md); no PKF projection accepts it |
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
| `unique`, `frozen`, `append_only`, inverses | Not checked (annotations) | Checked (§5.4, §8.1) |
| `enum`/`set` against a non-text value | `true` ≠ `"true"` as in PKF | Same |
| A record with an older `type_version` | Validated against the current projection | Validated against its applicable definition (§9.3) |

## 7. Templates and generated names

### 7.1 The template

**A type's template is an ordinary Obsidian template file** in the vault's templates folder ([Files
§4](pkf-0.18-files.md)), named `<Name> template.md` (so a bare `[[Meeting]]` never reaches it), in the syntax of
Obsidian's core Templates plugin: `{{title}}`, `{{date}}`, `{{time}}`, `{{date:YYYY-MM-DD}}`, `{{time:HH:mm}}`.

- **Its header gives a value only to `type`** (and `kind` for a journal entry).
- Every other key it lists is present and **empty: a bare `key:` (null) for a scalar, `[]` for a list**, never
  `""`, which Obsidian treats as a value and writes over the note's own.
- It **never carries an `id`**: an id in a template would make every note made from it a duplicate. It never
  carries `type_version` either: a record made by native insertion has no persisted version until plainkeep acts
  on it (§9.3).

Empty values are what make a template safe to insert into a note that already has properties: Obsidian then keeps
the note's values (§7.2). A pack template's body SHOULD start with `# {{title}}`, so hosts that take the title
from the first heading ([Hosts §4](pkf-0.18-hosts.md)) agree with the file name at creation.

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
  then becomes body text. No template can prevent it; a second header in the body is Files' `header-in-body`
  ([Files App. H](pkf-0.18-files.md)).
- **Daily notes** creates nothing while its folder is missing ("Folder not found"), so enabling the journal creates
  the folder (a feature-enable write, [Files §4](pkf-0.18-files.md)). For another day's note `{{date}}` is still
  today, so the journal's template carries no date (`template-date-in-journal`, a warning).
- Obsidian leaves type notes and templates byte for byte. Renaming a template rewrites the type note's link to the
  short form (`[[Team meeting template]]`); the checks of §8.3 accept a basename unique among template files.

### 7.3 Status in native insertion

Templates for native insertion leave `status` empty. A note created that way has no persisted status until a
person or plainkeep writes one; it displays its first applicable status (§5.2). New plainkeep records store the
status the creation order of §5.3 gives.

### 7.4 Generated names

`name_format` names a record plainkeep creates (step 7 of §5.3), then [Files §8](pkf-0.18-files.md) makes the
result portable:

- `{title}`: the title the person typed;
- `{date}`: the creation date, `YYYY-MM-DD`, in the vault's `timezone`; `{<p>:date}` the date of a required `date`
  or `datetime` property `p` (for a floating `datetime`, its own calendar date; for a zoned one, its calendar date
  in the vault's `timezone`);
- `{period}`: a journal period (`2026-11-29`, `2026-W48`, `2026-11`, `2026-Q4`, `2026`;
  [Conventions §3](pkf-0.18-conventions.md)), never suffixed: there is one entry per period. Only the journal type
  may use it;
- `{<p>}` for a required `text`, `number` or `enum` property `p` (the starter invoice uses `{number}`).

`Weekly sync` on 5 December with `{date} {title}` is `2026-12-05 Weekly sync.md`; the second one that day is
`2026-12-05 Weekly sync 1.md`. A name is a name, not data: later edits to the title or the date do not rename the
record.

## 8. Behaviour keys; adding and changing a type

### 8.1 Behaviour keys

- **`append_only: [Log, "Evidence @claim"]`**: lines in these sections are only ever added. An edit that changes or
  removes a line keeps the bytes and raises `append-only-changed`. How concurrent additions from two replicas
  combine is [Replication §4](pkf-0.18-replication.md)'s rule.
- **`frozen` and `frozen_from`**. An explicit valid persisted status at or after `frozen_from` in the status order
  (§3.3) freezes the listed keys and sections. Plainkeep checks edits against the prior explicit state and any
  recorded freeze. Unlisted keys may change. Stepping back or clearing the status leaves an established freeze in
  effect until an explicit, checked unfreeze. Retyping or migrating a frozen record is a frozen edit. Report
  `changed-after-<status>` for external edits where there is evidence of the freeze and the prior protected value.
  Keep the incoming bytes and offer repair. A displayed status never freezes (§5.1).
- **`unique: [number]`**: among the vault's records of the type that have a persisted value, each value occurs once;
  a second raises `duplicate-<key>`. Drafts without a value are not counted.
- **`name_format`**: §7.4.

Each is checked by typed validation on the records a plan changes ([Operations §5](pkf-0.18-operations.md)), and
reported, never enforced by rewriting bytes. A note edited in Obsidian that breaks one is reported; nothing reverts
it. A plan is refused only for a fault it introduces ([Operations §5](pkf-0.18-operations.md)). A write through a
contract is such a plan ([Contracts §5](pkf-0.18-contracts.md)): behaviour keys apply to it unchanged.

### 8.2 When a new type is justified, and who adds one

Only when its records need a different lifecycle or treatment. Different fields alone are a kind with kind-scoped
properties, and a different length is not a different type. A record that several applications must understand is
not a reason for a new type either: the existing type implements their contracts ([Contracts
§1](pkf-0.18-contracts.md)).

Anyone may add a type: a person writing `plainkeep/types/<name>.type.md` in any editor, a pack installed through a
preview ([Contracts §7](pkf-0.18-contracts.md)), an agent's proposal, or a pull request in a Git repository
([Hosts §3](pkf-0.18-hosts.md)).

### 8.3 Checks

**Every new or changed type note is checked** before plainkeep creates records with it (Core's `schemas`
operation, [Application API §2](../engine/application-api-1.md); `proto/review6/library/check11.py` is the 0.11
baseline, which predates `set`, `email`, inverses, defaults, versions and `implements`; their cases are normative
vectors in `vectors/types/`).

**Errors**, which stop the type note being active:

| Check | Code (reason) |
|---|---|
| Every value of §3.2 is flat | `type-invalid` (`nested-value`) |
| No `schema` key | `type-invalid` (`schema-key`) |
| `name` is a value of §4.2, a portable file name, equal to the file's `<name>`, and unique among type notes | `type-invalid` (`name`) |
| `version`, when present, is an integer from 1 to 999999 | `type-invalid` (`version`) |
| `record_versions`, when present, is `true` or `false` | `type-invalid` (`record-versions`) |
| Every `implements` entry has the binding-name form (§3.5) | `type-invalid` (`implements`) |
| Declarations follow §4.1 and §4.2; no duplicates, no empty `enum()`/`set()` | `type-invalid` (`bad-declaration`, `value-grammar`, `duplicate-declaration`, `empty-declaration`) |
| No declared, required or defaulted core key | `type-invalid` (`core-key`) |
| No declared, required or defaulted `_` key | `reserved-key` |
| Each property keeps the vault's physical class for its name (§4.4) | `vocabulary-conflict` (holds both, §5.5) |
| `template` resolves to a file in the templates folder (by path, or by a basename unique among template files) whose header has `type` equal to `name`, no `id`, no `type_version`, and no value other than `type` and `kind` | `type-invalid` (`template`) |
| `name_format` uses only the placeholders of §7.4, `{period}` only for the journal, `{<p>}` only for required properties of the allowed datatypes | `type-invalid` (`name-format`) |
| `folder` is a portable name | `type-invalid` (`folder`) |
| `frozen`, `frozen_from` and `unique` name things the type note has | `type-invalid` (`behaviour-key`) |
| Kind scopes name the type's own kinds | `type-invalid` (`kind-scope`) |
| `## Meaning` and `## Not this` are present | `type-invalid` (`semantic-missing`) |
| `defaults`: one per key, declared or an unreserved core key, not reserved | `default-duplicate`, `default-undeclared`, `reserved-default` |
| `inverses` pass §5.4 against every installed type note | `inverse-undeclared`, `inverse-conflict` (holds both, §5.5) |
| Keys another part defines (`bundle`, `item_types`) pass that part's checks | `type-invalid` with that part's reason ([Records §§6, 9](pkf-0.18-records.md)) |

**Warnings**, which never stop it: a link type or a part type the vault lacks (`type-absent`); a neighbour in
`## Not this` the vault lacks (`neighbour-absent`); a **near-duplicate**, whose statuses and properties overlap
another type note's by 80% or more (`near-duplicate`); a reserved key (`type-key-reserved`); a breaking change
without a raised `version` (`type-version-unchanged`, §9.1).

### 8.4 What a change does

- **Adding** a type creates its type note and its template, and changes nothing else. Records that already carry
  that `type` are validated by it from then on; the preview lists them first, with every contract they become
  members of through the type's bindings ([Contracts §4](pkf-0.18-contracts.md)).
- **A change that only validates** may apply without editing records. A record the type note no longer accepts
  keeps its bytes and gets a diagnostic. Reordering statuses can change the display default: show the affected
  records if changing status order or scope changes a display default or an assigned protection. Type-note edits
  never trigger lifecycle effects by themselves. The preview of any type change shows its classification (§9.1),
  the records it leaves invalid, and the contract views it changes or invalidates ([Contracts §8](pkf-0.18-contracts.md)).
- **Renaming a property, a status, a kind or a type** is a breaking change: it raises `version` and its record
  edits are a migration (§9.4) in one previewed plan; nothing moves. A change of `folder` affects only where new
  records go. A binding that maps a renamed property is updated in the same plan ([Contracts §6](pkf-0.18-contracts.md)).
- **Merging two types**, or removing a kind or status still in use, is one plan of edits, previewed first: a
  migration of the records of the type that goes away (`retype` and `map_values` steps, §9.4).
- **Dropping a type** that still has records is refused until a plan retypes them, or the person keeps the records
  as plain notes (their `type` property then stays, `type-absent`). A dropped type's bindings stop being in force;
  the contract artifacts stay until the pack operation that removes them ([Contracts §7](pkf-0.18-contracts.md)).
- **Retyping a record** ([Files §12](pkf-0.18-files.md)) is an ordinary edit of one property, validated against the
  new type; a kind or status the new type does not allow is shown, not dropped silently; nothing moves; a record in
  a frozen status cannot be retyped. A retype changes which contracts the record is a member of; the preview says so.

## 9. Type versions and migration

A type changes over time. Its records were written under earlier definitions, and some arrive from other copies,
other tools or older exports. This section says how a type is versioned, which definition a record is read under,
and what a migration of records is. How a migration is planned, previewed, applied, recorded and rolled back is
[Contracts §8](pkf-0.18-contracts.md)'s rule; this section defines only what each step does to one record.

### 9.1 The type version

`version` is the version of the **local schema**: an integer from 1 to 999999, `1` when absent. It is independent
of the version of the pack that installed the type ([Contracts §7](pkf-0.18-contracts.md)) and of the versions of
the contracts the type implements.

A change of a type note is **breaking** when a record that was valid under the old definition can be invalid under
the new one, or when one persisted value would mean something different. Every other change is **compatible**.
Comparing the old and new headers:

| Change | Class |
|---|---|
| Remove or rename a declared property, a kind, a status, an `enum` or `set` value | breaking |
| Change a property's datatype, including a link's target type (`link(person)` → `link(organization)`) or `link` ↔ `links` | breaking |
| Add an entry to `required`, or remove a kind scope from a `required` entry | breaking |
| Add a kind scope to a property, or narrow one | breaking |
| Move `frozen_from` earlier, add to `frozen`, `append_only` or `unique` | breaking |
| Rename the type (`name`) | breaking |
| Add a property, a kind, a status, an `enum` or `set` value; reorder statuses | compatible (reordering statuses is previewed, §8.4) |
| Remove an entry from `required`, `frozen`, `append_only` or `unique`; widen or remove a kind scope on a property | compatible |
| Change `folder`, `template`, `name_format`, `ids`, `defaults`, `inverses`, `implements`, `uses`, `pack`, hints, or the body | compatible |

An author SHOULD raise `version` by one for a breaking change and SHOULD NOT raise it otherwise. A type change made
through plainkeep whose classification is breaking and whose `version` is unchanged is reported in its preview as
`type-version-unchanged` (a warning; the owner's type is theirs to change). A change made outside plainkeep is
classified on the next check against the last checked definition, when the implementation has it, and reported the
same way. Lowering `version` is `type-invalid` (reason `version`) when the implementation has a snapshot (§9.2) of a
higher version of the same type.

### 9.2 Version snapshots

When a plan raises a type's `version`, it writes the outgoing type note's exact bytes to
`plainkeep/types/versions/<name>@<old version>.type.snapshot` in the same plan, unless a file with those bytes is
already there. The `.type.snapshot` extension keeps a snapshot from being a note, a type note or a template: it is a
configuration asset that travels with the vault ([Records §11](pkf-0.18-records.md)), so a record written under an
old version can still be read under it with no network and no history.

A snapshot is **valid** when its bytes are a type note under §8.3 whose `name` and `version` equal the file name's.
An invalid one is `type-snapshot-invalid` (a warning) and is never used. Snapshots are removed only by a previewed
plan, and the preview lists the records whose `type_version` still names that version (§9.3). A snapshot never
validates new records, never creates records and never takes part in the vocabulary, inverses or bindings: only the
active type note does.

### 9.3 The applicable definition

Every record has **exactly one applicable definition**, chosen without guessing:

1. A record whose persisted `type_version` is absent or null is read under the **active type note**.
2. A record whose `type_version` is an integer equal to the type's `version` is read under the active type note.
3. A record whose `type_version` is an integer lower than the type's `version` is read under the valid snapshot of
   that version (§9.2) and reported `type-version-behind` (info), which offers a migration. Without a valid
   snapshot of that version it is read under the active type note and reported `type-version-unavailable` (a
   warning).
4. A record whose `type_version` is an integer higher than the type's `version` was written under a definition
   this vault does not have (another copy, a newer pack). It is read under the active type note and reported
   `type-version-ahead` (a warning). Behaviour keys, lifecycle effects, migrations and contract writes on that record
   are held until the vault's type reaches that version or a person rewrites the record's `type_version`.
5. A `type_version` that is not a positive integer is `type-version-value` (an error) and the record is read as in
   rule 1.

A definition is never inferred from which version a record happens to validate under: identical values may mean
different things under different versions. Rule 1 is the common case: most types never write `type_version`.

**`record_versions`.** A type note with `record_versions: true` asks plainkeep to write `type_version` into every
record it creates (§5.3 step 9) and as the last edit of every migration of a record (§9.4). Use it for types whose
records are written by several tools or whose migrations run in batches, so that records under different versions
coexist with one applicable definition each. A record of such a type with no `type_version` (native insertion,
another tool) is read by rule 1. Writing `type_version` into existing records is itself a previewed plan; turning
`record_versions` on never stamps records by itself.

Typed validation, the JSON Schema projection a consumer receives for a record, the display default, behaviour keys
and the contract views of a record all use the record's applicable definition. Bindings, the vocabulary and
inverses are always those of the active type note.

### 9.4 Migration steps

A **migration** turns records of a type from one version into another. It is a list of **steps**, applied in order
to each selected record's persisted values, written as narrow edits ([Operations §4](pkf-0.18-operations.md)); the
body is never touched, and keys the steps do not name keep their bytes. The step vocabulary is closed. No step runs
code, evaluates an expression or calls a provider; anything else is a person's edit or a module's proposal, not a
migration. Each step is written as a JSON object `{"op": "<step>", …members}`, as in a migration declaration
([Contracts §8](pkf-0.18-contracts.md)). Every step is idempotent (applied twice to one record, it gives what applying
it once gives) except a `map_values` whose map sends a value to another key of the same map (`a → b`, `b → c`);
[Contracts §8](pkf-0.18-contracts.md) says when such a migration may run.

| Step | Members | On one record | Inapplicable when |
|---|---|---|---|
| `rename_property` | `from`, `to` | Renames the key `from` to `to` in place: same position, same value bytes (Operations' `rename_key`, [Operations §4](pkf-0.18-operations.md)) | Both keys are present |
| `map_values` | `property`, `map` (old value → new value), optional `lossy: true` | Replaces each text value (or list item) equal by exact code points to a key of `map` with its value; other values unchanged. `property` may be `status` or `kind` | `map` sends two values to one (not injective) without `lossy: true` |
| `set_value` | `property`, `value`, optional `when` (`absent` default, or `absent-or-null`) | Writes `value` (a flat scalar or list) when the key is absent (or absent or null) | Never |
| `remove_property` | `property`, `lossy: true` (required) | Removes the key; its value goes into the migration's rollback evidence ([Contracts §8](pkf-0.18-contracts.md)) | Never |
| `wrap_list` | `property` | A scalar becomes a one-item list (`link` → `links`, `text` → `list`); a list or null is unchanged | Never |
| `unwrap_list` | `property` | A one-item list becomes its item; an empty list becomes null | The list has more than one item |
| `retype` | `to_type` | Sets `type` to `to_type` (a retype, [Files §12](pkf-0.18-files.md)) | The record's kind or status is not allowed by `to_type` |

After its steps, if the type has `record_versions: true`, a migrated record's `type_version` is set to the target
version. Each migrated record is then validated under the target definition. A record on which a step is
inapplicable, or whose result would introduce a fault it did not have before (§8.1), is **not migrated**: it keeps
its bytes and is reported `migration-step-inapplicable` (with `step` and `reason`), held for a person. A frozen
record (§8.1) is migrated only when the person approves that frozen edit in the preview.

**Generated migrations.** A breaking change made through plainkeep generates its migration: a rename of a property,
status, kind or type gives `rename_property`, `map_values` or `retype` steps; a new required property with a default
gives `set_value`. A pack ships its migrations as files ([Contracts §8](pkf-0.18-contracts.md)). A person may write
one. In every case the migration is applied by a previewed plan, never on reading.

**Vectors** (kit `vectors/types/migration/`, `staged`): each step on a record that has the key, lacks it, has null,
has a list of one, two and zero items; a non-injective `map_values` with and without `lossy`; a `retype` into a type
that lacks the record's status; a record with `type_version` behind, equal, ahead and malformed, with and without a
snapshot; a frozen record.

## 10. Claims and diagnostics

### 10.1 The claim `types`

An implementation that claims `types` (part "types 0.18") MUST:

- check type notes as §8.3 says, with the same errors, warnings and reasons;
- validate records against their applicable definitions (§4, §9.3) and report the codes below;
- compute the vocabulary (§4.4), the display default (§5.2), the creation order (§5.3) and inverses (§5.4),
  including the holds of §5.5;
- compute the JSON Schema projection (§6) and the schema digest byte-identically to the vectors;
- classify type changes (§9.1), write and read version snapshots (§9.2), and apply the migration steps of §9.4 with
  the same results as the vectors.

A claim MAY list limits (`limits: ["no migrations"]`, `["no snapshots"]`). Bundles, collections and their checks are
claimed with `records-read` and `records-write` ([Records §12](pkf-0.18-records.md)); packs, the lock, bindings and
contract views with `contracts` ([Contracts §10](pkf-0.18-contracts.md)).

A vault is **typed-valid** when it is Files-valid and, with `types` enabled: every `type` names an active type note;
every record's `type_version`, when present, is valid; required properties are present; statuses, kinds, datatypes
and kind scopes match under each record's applicable definition; the behaviour keys hold; every typed relation and
`file` link has one `target`; every number is portable. Body links that are unresolved, host-dependent or ambiguous
are diagnostics, never faults. A reader MUST NOT reject a vault for unknown properties, unknown types or broken links.

Vectors migrate from `proto/review6/library/`, `proto/review7/library/` and the round-eight and round-nine cases
into the kit's `vectors/types/`: value grammar, datatypes, vocabulary classes, creation order, inverses in both
arrival orders, projection bytes and schema digests, templates, version classification, snapshots, applicable
definitions and migration steps. Everything not yet run against an implementation is `staged`.

### 10.2 Diagnostics

Effects: **refuse** stops the type note (or the create) from being used; **hold** keeps the thing as found and
holds writes or effects that depend on it; **report** only reports.

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `type-invalid` | error | refuse | A type note fails a check of §8.3; `reason` names which (`nested-value`, `schema-key`, `name`, `version`, `record-versions`, `implements`, `bad-declaration`, `value-grammar`, `duplicate-declaration`, `empty-declaration`, `core-key`, `template`, `name-format`, `folder`, `behaviour-key`, `kind-scope`, `semantic-missing`, or a reason [Records](pkf-0.18-records.md) defines: `bundle-main-name` for `bundle`, `item-types` for `item_types`) |
| `type-key-reserved` | warning | report | A type note has `storage`, `library`, `extends` or `inherits`; kept and ignored |
| `reserved-key` | error | refuse | A type note declares, requires or defaults a `_` key |
| `reserved-default` | error | refuse | A default for `id`, `type`, `kind`, `type_version`, `author`, `external_ids`, `derived_from`, `generated_by`, `provenance` or a `_` key |
| `default-duplicate` | error | refuse | Two defaults for one key |
| `default-undeclared` | error | refuse | A default for a key the type does not declare and that is not an unreserved core key |
| `vocabulary-conflict` | error | hold | A property name with two physical classes; both type notes held (§5.5) |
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
| `append-only-changed` | error | report | A line in an `append_only` section changed or was removed |
| `changed-after-<status>` | error | report | A frozen key or section changed, with evidence of the freeze |
| `duplicate-<key>` | error | report | A `unique` property's value occurs twice among the type's records |
| `template-date-in-journal` | warning | report | The journal's template carries `{{date}}` |
| `type-version-unchanged` | warning | report | A breaking type change without a raised `version` (§9.1) |
| `type-version-behind` | info | report | A record's `type_version` is lower than its type's; read under its snapshot (§9.3) |
| `type-version-unavailable` | warning | report | A record's older `type_version` has no valid snapshot; read under the active type note |
| `type-version-ahead` | warning | hold | A record's `type_version` is higher than its type's; behaviour, migrations and contract writes on it held |
| `type-version-value` | error | report | A `type_version` that is not a positive integer, or a caller value that differs from the type's `version` at creation (the create is held) |
| `type-snapshot-invalid` | warning | report | A version snapshot that is not a valid type note of its name and version; never used |
| `migration-step-inapplicable` | warning | hold | A migration step cannot apply to a record, or its result would introduce a fault; the record is not migrated (§9.4) |

Hold effects in this table hold plainkeep's writes and effects on the things named; they never change bytes.

Codes other parts own that this part uses: `header-in-body` and `json-file-invalid` (Files); the binding and contract codes (Contracts); `bundle-*`, `item-type`, `collection-duplicate` (Records).

Codes Types 0.16 owned that moved: every `bundle-*` code, `item-type` and `collection-duplicate` to
[Records](pkf-0.18-records.md); the `library-*` codes to [Contracts](pkf-0.18-contracts.md) as `pack-*`.

## 11. Changes from 0.16

Types was unchanged in 0.17. Decisions are in [Page 39](../pages/39-review-response.md).

**Changed**

- §4.4: the vocabulary rule is rewritten. A property name has one **physical class** (Obsidian's property type)
  across the vault; enum and set values, link targets, requirement and kind scopes are local to each type; contract
  semantics are reached through bindings. `vocabulary-conflict` now means two physical classes. The vocabulary
  exposes `class`, per-type `datatype` and `common` (R181).
- §3.2: `library` is replaced by `pack` (`<pack id>@<semver>`); `implements` is no longer reserved (R180, R184).
- §§2, 8.2, 8.4: installation and upgrades of types go through packs ([Contracts §7](pkf-0.18-contracts.md)); a type
  change previews the contract views it changes (R182, R184).
- §8.4: renaming a property, status, kind or type is a migration with a raised `version` (R180).
- §6.2: the projection always carries `x-pkf-version`, and `type_version` when `record_versions` is on; §6.1 defines
  the schema digest that the interpretation digest uses (R175, R180).
- §5.3: `type_version` joins the creation order (step 9); `type_version`, `external_ids` and `provenance` join the
  reserved defaults, whose meaning is Records' (R180, R186).
- §8.1: concurrent additions to `append_only` sections are Replication's rule, not managed replication's (R191, R225).
- §4.3: typed relations to bundles follow Records (R186).
- Section numbers: 0.16 §9 (behaviour keys and changes) is §8; claims are §10. Cross-references to `name_format`
  now point at §7.4 (0.16 §3.2 pointed at §7.3).

**New**

- §3.2 `version` and §9.1: the type version and the breaking/compatible classification, `type-version-unchanged`
  (R180).
- §3.5 `implements`: bindings listed by name, in force only when the binding names the type too (R180, R182).
- §9.2: version snapshots `plainkeep/types/versions/<name>@<version>.type.snapshot` (R180, R176).
- §9.3: exactly one applicable definition per record; `record_versions` and the record property `type_version`;
  `type-version-behind`, `-unavailable`, `-ahead`, `-value` (R180).
- §9.4: the closed vocabulary of migration steps and `migration-step-inapplicable` (R180, R184, R185).
- §1: no inheritance; `extends` and `inherits` reserved (R185).
- §5.1: the contract view, defined in Contracts, is named beside the three views (R182).
- §3.2: the key `representation`, whose meaning is Records' (R186); the convention keys `derived` and `promote` are listed
  with `max_words` and `sealed`, their meaning Conventions' (R172, R223).

**Removed**

- §8 parts, wholes, bundles and collections: bundles are [Records §6](pkf-0.18-records.md), collections
  [Records §9](pkf-0.18-records.md); the `bundle-*` codes, `item-type` and `collection-duplicate` move there; the
  reasons `bundle-main-name` and `item-types` are Records' (R186, R178).
- §10 the library and its lock, the starter set table, upgrades and §10.5's deferral of contracts: packs, the lock,
  the catalogue and three-way upgrades are [Contracts §7](pkf-0.18-contracts.md); contracts are
  [Contracts §§2–6](pkf-0.18-contracts.md); the `library-*` codes become `pack-*` there (R182, R184).
- The rule "a property name has the same datatype in every active type note" (R181).
- `implements` as a reserved key and its `type-key-reserved` report (R180).
