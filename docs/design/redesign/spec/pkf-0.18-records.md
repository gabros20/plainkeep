---
doc: pkf-0.18-records
title: "PKF 0.18 · Records"
kind: spec
status: current
date: 2026-12-13
---
# PKF 0.18 · Records

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **New in 0.18**; takes over
identity, external ids, actors and provenance and module requests from [Files 0.17](pkf-0.17-files.md) §§10.1, 12, 14,
bundles and collections from [Types 0.16](pkf-0.16-types.md) §8, and the reserved `records` and writable-bundle
sections from [Capabilities 0.17](pkf-0.17-capabilities.md) §§3–4

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Files](pkf-0.18-files.md) · [Types](pkf-0.18-types.md) · [Contracts](pkf-0.18-contracts.md) · [Query](pkf-0.18-query.md) · [Inventory](pkf-0.18-inventory.md) · [Hosts](pkf-0.18-hosts.md) · [Conventions](pkf-0.18-conventions.md) · [Application API](../engine/application-api-1.md)

**Records** is the semantic layer of PKF. [Files](pkf-0.18-files.md) says how the bytes of each file are read, named,
linked and changed; Records says what those files **are** to a program: which files and folders are records, how each
kind of record is encoded (its representation), how a record is identified over time, how an original file, a folder
package or a table of rows becomes a record, how a record points into a part of another, how records are gathered into
collections, how a derived record records where it came from, and where the shared state that must survive a move
lives. The two parts together own "what bytes represent". Records changes no byte rule of Files: everything here is an
interpretation of files that stay ordinary files. This part carries two conformance claims, `records-read` and
`records-write` (§12). MUST, SHOULD and MAY follow RFC 2119. The vectors in the kit's `vectors/records/`
([Conformance §4](pkf-0.18-conformance.md)) are normative; anything not yet run against an implementation is marked
`staged`.

---

## 1. Scope

**What Records defines.** The three layers and the thirteen primitives of the data model (§2); what a record is, its
representations and where its metadata lives (§3); identity: paths, ids, contests, external and derived ids, the
interpretation digest and the derivation key (§4); assets and asset records (§5); bundles and packages, Agent Skills
among them (§6); read-only datasets (§7); parts, selectors and annotations (§8); collections (§9); actors, provenance and
derivations (§10); the portable semantic state under `plainkeep/` (§11).

**Non-goals.** A universal schema of every domain's properties (§2.3); a graph-edge database (§9); writable dense
records before they are measured (§7); access control and privacy classification (§3.7); executing anything (§6.11).

| Topic | Part |
|---|---|
| Headers, values, hashes, names, links, sections, the byte-level life of a note, the manifest, the write fence | [Files](pkf-0.18-files.md) |
| Type notes, datatypes, defaults, inverses, templates, type versions | [Types](pkf-0.18-types.md) |
| Contracts, bindings, packs, vocabulary mappings | [Contracts](pkf-0.18-contracts.md) |
| Selecting and ordering records; saved views | [Query](pkf-0.18-query.md) |
| Requests, previews, the three checks, outcomes, proposals, receipts | [Operations](pkf-0.18-operations.md) |
| Entries, `pkf-tree/2`, host state, what a round trip keeps | [Inventory](pkf-0.18-inventory.md) |
| Revisions, placement, the decoded index and its dependency tracking | [Storage](pkf-0.18-storage.md) |
| Agent Skills validity and projection into host folders | [Hosts §6](pkf-0.18-hosts.md) |
| The `media`, `agent` and `collection` conventions | [Conventions](pkf-0.18-conventions.md) |
| The record API, partial loading, the operation catalog | [Application API](../engine/application-api-1.md) |
| Jobs, recipes, providers, media processing | [Runtime](../engine/runtime-1.md) |
| Store, inspect, install and execute authorisations | [Policy §5](../engine/policy-1.md) |

Records depends on Files. Types and Contracts depend on Records. A rule of another part that changes what Records says a
file is, is a defect.

## 2. Layers and primitives

### 2.1 Three layers

```text
Physical inventory          Files, Inventory
    Directory · File · Exact bytes · Path · Mode · Digest
                       │  interpreted by
                       ▼
Semantic records            Records, Types
    Identity · Type · Properties · Body · Relations
    Attachments · Parts · Provenance · Revision
                       │  exposed as
                       ▼
Application contracts       Contracts
    Task · Contact · Asset · Bookmark · Skill
    Source · Memory · Transaction · Collection
```

The **physical inventory** is the portability boundary: what a take-out carries and what every encoding reproduces
([Inventory §2](pkf-0.18-inventory.md)). **Semantic records** are the common application-facing model, defined here and
in [Types](pkf-0.18-types.md). **Application contracts** describe which parts of that model a particular application
relies on ([Contracts §2](pkf-0.18-contracts.md)): an application working with tasks does not need to know whether the
vault's type is called `task`, `todo` or `issue`.

A lower layer never depends on a higher one. Removing every type, contract and module leaves the physical inventory
intact and every record still readable as files (the eighth invariant, [Suite §2](pkf-0.18.md)).

### 2.2 The thirteen primitives

Everything PKF stores or exposes is expressed with these primitives. Nothing else is added without a demonstrated
workload, through the proposal process of [Conformance §8](pkf-0.18-conformance.md).

| Primitive | Meaning | In PKF | Defined in |
|---|---|---|---|
| **Entry** | A physical directory or file in a logical inventory | A `d`, `f` or `x` entry | [Inventory §2](pkf-0.18-inventory.md) |
| **Blob** | Immutable bytes identified by digest and length | A file's bytes, its raw hash and size | [Files §7](pkf-0.18-files.md), [Inventory §2](pkf-0.18-inventory.md) |
| **Record** | An independently addressable unit of meaning | A note, an asset record (materialised or transient), a bundle, a dataset, a keyed dataset row | §3 |
| **Property** | A named persisted value with an optional declared datatype | A header entry; a dataset cell | [Files §6](pkf-0.18-files.md), [Types §4](pkf-0.18-types.md), §7 |
| **Body** | An optional document payload, ordinarily Markdown | A note's body; a bundle's main document body | [Files §6](pkf-0.18-files.md) |
| **Reference** | A link to an entry, record, part, external resource or selector | A link ([Files §9](pkf-0.18-files.md)), a root reference ([Files §10](pkf-0.18-files.md)), an id handle (§4.3), a part reference (§8) | Files, §§4, 8 |
| **Relation** | A typed reference with declared semantics | A typed relation ([Types §5](pkf-0.18-types.md)), a contract field ([Contracts §3](pkf-0.18-contracts.md)), `file` (§5), `items` (§9), `annotates` (§8) | Types, Contracts, §§5, 8, 9 |
| **Part** | An addressable portion of a record or asset | A section, a block, a page, a region, a time range, a row, a bundle member | §8 |
| **Attachment** | An associated file, optionally captured, sealed or versioned | An asset record's original, a record's embedded files, a bundle's members, a dataset's data files | §§5–7, [Conventions §5](pkf-0.18-conventions.md) |
| **Collection** | Explicit membership and optional ordering | A manual, dynamic or annotated collection | §9 |
| **View** | A saved query and optional presentation description | A portable saved view | [Query §7](pkf-0.18-query.md) |
| **Revision** | Evidence identifying a particular state | A raw, content or tree hash; a store revision | §4, [Storage §2](pkf-0.18-storage.md) |
| **Derivation** | A recorded relationship between inputs, a computation and its outputs | `derived_from` and `generated_by`, a derivation record, a provenance artifact | §10 |

### 2.3 No universal schema

PKF defines no schema of every domain's properties. A vault's types are its own ([Types §3](pkf-0.18-types.md)); what
another application can rely on is a contract that a local type implements ([Contracts §2](pkf-0.18-contracts.md)). The
universal part of PKF is the primitives above and the rules for composing them. A key Records gives meaning to (§3.2) is
a primitive's encoding, not a domain property.

### 2.4 The application-facing record

A program sees every record through one conceptual shape. It is an interface, **never a file in the vault**: no JSON
copy of a record is written beside it, and [Application API §3](../engine/application-api-1.md) owns its concrete
serialisation.

```typescript
interface Record {
  ref: RecordRef                    // §4.3: durable id when present, plus the current locator
  revision: Revision                // §4.1: raw hash, content hash or tree hash; the store revision it was read at
  representation: Representation    // §3.2
  type?: TypeRef                    // Types §3, with the interpretation digest of §4.7
  properties: PropertyMap           // header values, or a row's cells (§7)
  body?: ContentRef                 // loaded on request
  relations: Relation[]             // typed relations, `file`, `items`, `annotates`
  attachments: Attachment[]         // §§5–7
  parts: PartRef[]                  // §8
  contracts: ContractBinding[]      // Contracts §3
  provenance?: ProvenanceRef        // §10
  diagnostics: Diagnostic[]
}
```

- **Partial loading is required.** A reader returns only the members a request asks for. A gallery that lists 10,000
  images does not read 10,000 bodies, open 10,000 originals or load their extraction history; a query that needs
  `rating` reads the index, not the files ([Storage §7](pkf-0.18-storage.md)).
- **A bare file stays bare.** A Markdown file with no header is returned as a `document` record with empty properties,
  no id and no type; nothing is written to give it any.
- **A reference says whether it is durable.** A `RecordRef` with an id is durable (§4.3); one with only a locator (a path,
  a path and a selector) is valid for one operation (§4.2). A query result carries the locator of each hit and the id
  where the record has one; a program that keeps a reference for later asks for a durable one, which may need an id to
  be minted (§4.3).
- `diagnostics` carry every Files, Types, Contracts and Records code that applies to the record, so a program never
  re-derives them.

## 3. Records and representations

### 3.1 What is a record

| What | Representation | Its locator | Where its id lives |
|---|---|---|---|
| A note that is none of the below | `document` | its path | its header (§4.3) |
| A note with a `file` relation | `asset-record` | its path | its header |
| An asset that no asset record describes | `asset-record` (**transient**, §5.4) | the asset's path | none until materialised |
| A folder recognised as a bundle (§6) | `bundle` | its main document's path | the main document's header, or its catalog record's (§6.10) |
| A dataset descriptor (§7) | `dataset` | the descriptor's path | the descriptor's header |
| A row of a keyed dataset (§7.7) | `dataset-row` (experimental) | the dataset's locator and `key=` selector | none of its own: (dataset id, key) |

These are **not** records: configuration files ([Files §3](pkf-0.18-files.md)); ignored paths
([Files App. I](pkf-0.18-files.md)), which still resolve as link targets; the members of a bundle (parts of the bundle,
§6.6); a dataset's schema and data files (attachments of the dataset, §7); a file under an external root (§5.9); a dot
entry (host state, [Inventory §2](pkf-0.18-inventory.md)).

A **typed record** is a record with an active type ([Types §2](pkf-0.18-types.md)); an **identified record** has an id
(§4.3). Any record may be either, both or neither.

### 3.2 The representations

A **representation** says how a record is encoded; its **type** says what it means. A `source` type can be represented by
a bookmark document, a PDF asset record, a video asset record or a captured web page with its original; a consuming
application asks each record for its representation and its capabilities.

| Representation | Authoritative content | Status | Write claim |
|---|---|---|---|
| `document` | One Markdown file | stable | `records-write` (through Files' writes) |
| `asset-record` | A Markdown record plus the original its `file` relation names | stable | `records-write`: create, materialise, edit the record. Never writes the original (§5) |
| `bundle` | A designated main document and a verified folder inventory | reading and projection | none: every change is a proposal (§6.9) |
| `dataset` | A descriptor note, a `schema.json` and data files (CSV or qualified JSONL) | reading | none: read-only (§7) |
| `dataset-row` | A keyed row inside a qualified dataset | **experimental** | none |

**Every representation publishes six definitions** before any implementation may claim to write it, and this table is
where they are:

| Definition | `document` | `asset-record` | `bundle` | `dataset` | `dataset-row` |
|---|---|---|---|---|---|
| **Extraction**: how properties, body, relations and parts are read | [Files §§5–6, 9, 11](pkf-0.18-files.md) | Files, plus §5.2 | §§6.2–6.6 | §§7.2–7.6 | §7.7 |
| **Round trip**: what an encoding keeps | exact bytes ([Inventory §5](pkf-0.18-inventory.md)) | exact bytes of record and original | exact bytes of every member; declared resources as host state (§6.6) | exact bytes of descriptor, schema and data files | the data file's exact bytes |
| **Identity** | §4.3 | §§4.3, 5.2 | §§4.3, 6.10 | §4.3 | §7.7 |
| **Conflict**: what two concurrent changes do | whole-file and narrow writes under the byte precondition ([Files §7](pkf-0.18-files.md)); file reconciliation ([Replication §4](pkf-0.18-replication.md)) | as `document`; the original is a whole-file value | the tree-hash precondition; proposals (§6.8) | whole-file values per file; never merged by row | not defined: experimental |
| **Indexing**: what the decoded index holds | [Storage §7](pkf-0.18-storage.md) | plus the original's rebuildable facts (§3.6) | the bundle inventory (§6.6) | rows by key, exact decimals (§7.8) | as `dataset` |
| **Recovery**: how a reader rebuilds it from files alone | read the files | read the files; a transient record is recomputed | recompute the inventory | re-read the schema and data files | as `dataset` |

**No module defines authoritative bytes on its own.** A new representation is added only by this part, through the
proposal process ([Conformance §8](pkf-0.18-conformance.md)), with all six definitions, fixtures and a reader that does
not depend on the module that proposed it. A module may derive records from files (§10); it never makes a private format
the authority for information the owner keeps.

### 3.3 Finding a record's representation

Records reads these keys only in a vault with a recognized manifest ([Files §4](pkf-0.18-files.md)); in any other folder
every note is a `document` and every asset a transient `asset-record`. With a recognized manifest, for each path, the
first rule that applies decides:

1. A configuration file, an ignored path or a dot entry: not a record.
2. A path inside a recognised bundle folder (§6.2): the bundle's main document is the `bundle` record; every other path
   in the folder is a member, not a record.
3. A note whose header has `representation: dataset`, with the `dataset` feature enabled: a `dataset` record (§7.2). Its
   schema and data files are its attachments.
4. A note whose header has a `file` key whose value is one file reference ([Files §10](pkf-0.18-files.md)): an
   `asset-record` (§5.2).
5. Any other note: a `document`.
6. Any other asset that is not an attachment (a dataset's schema or data file, §7; a provenance artifact a record
   links, §10.5): a transient `asset-record` (§5.4), unless a materialised asset
   record's `file` targets it, in which case it is that record's original and not a record of its own.

**The `representation` key.** A note MAY state its representation: `representation: document`, `asset-record` or
`dataset`. The value never overrides the rules above; where it disagrees with them (`asset-record` without a `file`
value, `dataset` without the feature) the note is read by the rules and reported `representation-mismatch`. Any other
value is kept and reported `representation-unknown`. A type note MAY state the representation its records are expected
to have with the same key ([Types §3](pkf-0.18-types.md)); absent, it states no expectation. A record of that type whose
representation differs is reported `representation-mismatch` and validated as what it is. A create through a type that
expects `asset-record` and is given no `file` value is held with `representation-mismatch` before anything is written.

**Marker keys.** Some keys Records defines are read only next to a **marker key**, so that the same spelling from another
system is never misread: `selector`, `quote`, `quote_prefix`, `quote_suffix`, `target_sha256` and `motivation` only with
`annotates` (§8.4); `order` and the membership's own properties only on a note that has both `collection` and `item`
(§9.4); `schema` only with `representation: dataset` (§7.2); `bundle_profile` and `bundle_resources` only with
`bundle_main` (§6.4). Activation previews every note that already carries a marker key
([Files §4](pkf-0.18-files.md)).

### 3.4 An unsupported representation

An implementation that does not read a representation the vault uses (a `dataset` without dataset reading) returns the
affected records as what rules 4–6 make of them (the descriptor as a `document`, data files as transient asset records),
reports `representation-unsupported` on them, and makes no semantic edit of them: the fence of
[Files §13](pkf-0.18-files.md). An implementation that reads a representation but does not write it (every
implementation, for `bundle` and `dataset`, in 0.18) refuses semantic edits with `representation-read-only` and offers a
proposal where §6.9 says so.

### 3.5 Records and types

The type of a record is its own business ([Types](pkf-0.18-types.md)): one primary local type per record, given by its
`type` key, whatever its representation. A bundle's type is its main document's `type` where the main document has one,
else none (a native Agent Skill has no PKF type, and needs none: its catalog record may have one). A dataset row's type is
the dataset's `row_type` (§7.2), if any. A transient asset record has no type. Contracts bind to types, never to
representations ([Contracts §3](pkf-0.18-contracts.md)); a contract that needs an original asks for the `asset-record`
representation's `file` relation through its binding.

### 3.6 Where metadata lives

**The ownership rule.** Information the owner expects to keep, edit, share or recover independently has a documented
portable representation, in the files of the vault. A physical store may place those bytes in a database or a bucket
([Storage §3](pkf-0.18-storage.md)); that never changes what they are. Derived indexes and operational state have
separate contracts, and losing them loses nothing the owner made.

This table is normative:

| Information | Authoritative representation | Where in PKF |
|---|---|---|
| Human-authored title, description, tags, rating, notes | The Markdown record (an asset record for an original), or an explicit metadata sidecar that is itself a record | §§3.1, 5 |
| An original image, PDF, video or recording | The original file | §5, [Files §10](pkf-0.18-files.md) |
| User annotations and corrections | A portable record, a body section, or an annotation record | §8, [Conventions §5](pkf-0.18-conventions.md) |
| Original capture metadata the owner wants preserved | Portable properties of the record, or a captured source artifact | §5.8, [Conventions §5](pkf-0.18-conventions.md) |
| Automatically detected dimensions, duration, codec, EXIF | A rebuildable index, unless the owner promotes a value into a property | [Storage §7](pkf-0.18-storage.md) |
| Thumbnail, waveform, preview, embeddings | A derived cache | [Runtime §6](../engine/runtime-1.md) |
| OCR text, a transcript | A derived cache at first; a portable derived section or record once retained or edited | §10, [Conventions §5](pkf-0.18-conventions.md) |
| Model-generated classifications | Suggested or derived values, kept apart from the properties a person confirmed | §3.6 below, §10 |
| Service leases, pending jobs, synchronisation cursors | Operational state outside the vault | §11.6, [Core r18 §9](../engine/core-r18.md) |
| Credentials, authentication, effective grants | Device or service policy outside the vault | [Core r18 §6](../engine/core-r18.md) |

- **One authority per fact.** There are never two independently editable authoritative copies of one rating, tag set or
  caption: not a property and a database column, not a record and a plugin's own store, not two asset records of one
  original (§5.7). A store's decoded rows are an index of the record's bytes ([Storage §7](pkf-0.18-storage.md)); an
  edit to them is not a write route.
- **Promotion is explicit.** A detected value (an image's width, a PDF's page count) becomes portable only when a writer
  writes it into the record as a property, through a checked write the person or a recipe asked for. From then on it is
  the owner's value, and re-detection never overwrites it; a different detected value is reported, not applied.
- **Suggestions are not confirmations.** A value a model proposes (a tag, a summary, a classification) is a proposal
  ([Operations §6](pkf-0.18-operations.md)) or a derived value with its provenance (§10), never written silently into a
  property a person confirms. Accepting it is an ordinary write, attributed to the person who accepted it.

### 3.7 Access and privacy are not in the format

A vault may belong to a person or to an organisation. **The format records who did what; it never records who may do
what.** Membership, roles, permissions and sharing belong to whatever runs the vault: the Git host's permissions at
A0–A1, the engine's policy at A2–A4, the hosted service at A5 ([Core r18 §6](../engine/core-r18.md)). A key such as
`owners:`, `access:` or `visibility:` in a note or in the manifest is an ordinary property: every writer keeps it, and no
reader grants or denies anything because of it. Take-out carries actors and every property; it carries no access control.

PKF does not classify records as private or public. What a program may send off the machine, publish or export is the
policy of the engine or tool that reads the vault ([Core r18 §6](../engine/core-r18.md)). Such a policy may match anything a
record has: a tag, a type, a link to an area such as `health`, a path. Every key is preserved, so a vault may keep a key
such as `sensitivity` for its tools to read; the format gives it no meaning. Privacy follows derived data: a summary, a
vector, a thumbnail or a citation can disclose its source, so a policy applies to derivations as to their inputs (§10).
Whatever the policy, a vault in a synced folder, a Git repository or a hosted bucket is as private as the service that
carries it.

### 3.8 Example A: a wiki note

```markdown
---
type: note
kind: concept
tags: [design, typography]
sources:
  - "[[/Sources/Bringhurst]]"
---

# Typographic rhythm

...
```

One ordinary note: a `document` record. No sidecar, no database requirement, no id. With `types` enabled and an active
`note` type note, it is a typed record and its interpretation digest (§4.7) names the type note it was read under; the
`sources` value is a typed relation if the type declares `sources: links(source)`. Without `types`, `type` is an ordinary
property and the record is still returned, with the same properties.

## 4. Identity

### 4.1 The identities

PKF keeps separate identities for separate questions. Each is defined once.

| Identity | Answers | Form | Defined in |
|---|---|---|---|
| Path | Where is it now? | The vault-relative path, as stored | [Files §8](pkf-0.18-files.md), [Inventory §2](pkf-0.18-inventory.md) |
| Vault-scoped record id | Which logical record is this? | `id`: `pk_` + 20 base32 characters, scoped by the vault id | §4.3 |
| Raw SHA-256 | Which exact bytes? | 64 lowercase hex | [Files §7](pkf-0.18-files.md) |
| Content hash | Which codec-defined content? | `pkf-content/2` | [Files §7](pkf-0.18-files.md) |
| Tree hash | Which exact inventory? | `pkf-tree/2` | [Inventory §3](pkf-0.18-inventory.md) |
| Store generation and sequence | Which publication in this lineage? | The revision fields `store_id`, `generation`, `sequence` | [Storage §2](pkf-0.18-storage.md) |
| Interpretation digest | Under which codec, schema, binding and resolver definitions was this understood? | `pkf-interp/1` | §4.7 |
| Derivation key | Which computation of which inputs produced this output? | `pkf-derivation/1` | §4.8 |

**Identical bytes never imply identical identity.** Two files with the same raw hash are two records. Two daily notes
made from one template, two copies of one photo, a file and its backup stay distinct (§4.9). A store may keep one copy of
identical bytes ([Storage §3](pkf-0.18-storage.md)); that is storage, not identity.

### 4.2 Paths name records for an immediate operation

**A path names a record within one operation**: a read, a preview and the submit that follows it. A mutation carries its
target, the byte precondition ([Files §7](pkf-0.18-files.md)) and its write owner; the writer verifies the target
evidence at commit ([Operations §5](pkf-0.18-operations.md)). A path is enough for that: no id is needed to edit, rename,
move, link, query, index, transfer or take out a note. A same-byte replacement at a reused path can defeat a raw-hash
check alone (`proto/review7/bridge/RESULTS.txt`), which is why the file instance is part of the evidence where the host
can tell.

**Without an id, a move is only a suggestion.** When one note disappears from a path and a file with the same raw hash or
content hash appears at another path in one inventory, an implementation MAY show it as a suggested move for a person to
review. It is never an identity: no reference, binding, history, field value or review is transferred automatically, and
two identical files stay two records. Generic field merges and automatic history transfer are not part of PKF.

**An id-less record is first-class at every level.** It is read, linked, queried, indexed, transferred, imported, exported
and taken out exactly like a record with an id. The database form keeps its row with a null id
([Storage §7](pkf-0.18-storage.md)); its storage row key is never written into a header.

### 4.3 Ids and durable references

An **`id`** is a durable identifier in the active PKF identity namespace ([Files §4](pkf-0.18-files.md)). It travels with
the header on rename or move. Writers MUST NOT reuse an issued id or replace it outside explicit identity repair (§4.4).
Ids are optional, and assigned only on a demonstrated need.

**Form.** `pk_` plus 20 lowercase base32 characters (RFC 4648 alphabet `a`–`z` and `2`–`7`), random unless derived
(§§4.5–4.6). Ids carry no time: a creation time inside an id travels everywhere and misleads after imports and clock
drift. In an active namespace, an `id` value of another form is `id-malformed`: it stays in the file and the record has
no id. The vault's own id (the manifest's `id`, [Files §4](pkf-0.18-files.md)) has the same form.

**Where a record's id lives.** In the header of the note that is the record (a document, an asset record, a dataset
descriptor), or of a bundle's main document when that is a PKF note the bundle's declaration covers, or of a bundle's one
catalog record (§6.10). A transient asset record has no id; giving it one materialises it (§5.5). A dataset row is named
by its dataset's id and its key (§7.7). An entry that is not a record (a member, a configuration file) never has a record
id; an `id` in a bundle member's header is reported `bundle-member-id` (§6.3).

Some references must survive the record being renamed or moved, by the person, by a host, or on another device. They are
**durable references**, and they use the id:
- a **citation**'s target ([Conventions §2](pkf-0.18-conventions.md));
- a **saved agent reference**: an agent that will come back to "that record" later
  ([Application API §3](../engine/application-api-1.md));
- a job, schedule, recipe or module that acts on a record later ([Core r18 §9](../engine/core-r18.md));
- an annotation or membership that must survive its target's rename (§§8.4, 9.4);
- a record of a type whose type note says `ids: required` ([Types §3](pkf-0.18-types.md)): records plainkeep tracks, such
  as tasks and invoices.

**An id is minted only by an explicit, verified step of the action that needs it.** Creating a citation to a note that
has no id first writes the id into the target, through a checked write ([Operations §5](pkf-0.18-operations.md)),
verifies it by re-reading the file, and only then writes the citation. Nothing assigns ids in the background, and
opening, reading, editing, renaming or moving a record never adds one. A record of a type with `ids: required` gets its
id when plainkeep creates it, in the initial bytes ([Files §12](pkf-0.18-files.md)). One made by a host's own template
gets it the first time plainkeep acts on it as a record, as a step of that action. A native package's main document
(a `SKILL.md`) never receives a PKF id: its durable identity is its catalog record's (§6.10).

**Moving a vault never mints an id.** No storage encoding, transfer, import into a database, export, take-out, carrier,
index rebuild or host-profile mirror writes an id into any file, or assigns one to an id-less record in any form.
(Creating a new note from an external object is a create, not a move: §4.5.)

**A saved id is scoped to its vault.** A durable reference saved outside the vault is the pair (vault id, record id). It
resolves only in a vault whose manifest has that vault id. A vault with no active identity namespace has no ids; a
durable reference there needs activation first ([Files §4](pkf-0.18-files.md)). A copy of a vault made to become a
separate vault (a deliberate fork, [Storage §2](pkf-0.18-storage.md)) SHOULD be given a new vault id when it is
activated; until then, saved references cannot tell the two apart. A byte-exact copy keeps the vault's identity.

**Ids and links are different things.** A relation property stores the verified path link
([Files §9](pkf-0.18-files.md)), which every host opens; the id is the handle a program acts on. A writer never stores
a bare id, or `[[pk_…]]`, as a relation value. An action request may name its target by id; that is resolved through the
identity namespace, never through the link rules.

### 4.4 Contested ids

A current readable header supplies a file's id. A remembered path, hidden version, placeholder or similar body supplies
evidence for repair. It cannot identify a target for a write. Two observed files with one id are **`id-contested`**. Keep
both and hold references as soon as the duplicate is seen. Losing sight of one copy leaves the contest open. Where a copy
and the original were never seen together, and there is no explicit deletion or other contradictory evidence, the
surviving header carries the id as it would after a rename.

A first-assignment race can leave one of two ids absent, present on a conflict copy, or unavailable. Hold or report the
affected reference according to the evidence. A saved id reference never silently changes to a different id. Templates
carry no id ([Types §7](pkf-0.18-types.md)).

**An identity resolution** identifies the contested id, the candidates the person examined and the approved id for each
resulting file. Candidate evidence names the path, header id and exact whole-file raw hash before and after the repair.
The keeper retains the contested id. Each split file gets a distinct new id. The resolving writer verifies the chosen
candidates under the checked write ([Operations §5](pkf-0.18-operations.md)) and records the resolution as a file under
`plainkeep/identity/resolutions/` (§11.4), in the same plan as the header edits. Keep a reference held until the
resolution and the expected header outcomes can both be verified. A copy that receives the resolution file and the edited
headers from a carrier or a transfer reaches the same conclusion from the files alone; the resolution never rewrites
Markdown on a receiving copy. A saved reference known to point to a split candidate stays held until the person approves
an explicit repair for that reference. An id-only reference uses the verified keeper.

A transfer carries a contest as it is, both files with both ids; a transfer never resolves one
([Transfer §2](pkf-0.18-transfer.md)). The mdbase profile sets `id_field: id` only while the namespace has no contest
([Hosts §5](pkf-0.18-hosts.md)).

### 4.5 External ids

`external_ids` lists the identifiers of a record in other systems, each an **external id**:

```abnf
external-id = system [ "/" scope ] ":" local
system      = ( ALPHA / DIGIT ) *63( ALPHA / DIGIT / "." / "+" / "_" / "-" )
scope       = 1*256scope-byte          ; UTF-8, byte for byte; no ":", no U+0000-U+001F, no U+007F
local       = 1*1024local-byte         ; UTF-8, byte for byte; no U+0000
```

The first `:` ends the system part; the first `/` before it ends the system name. Examples:
`gmail/anna@example.org:18c2f0a1b2c3`, `raindrop/9314221:812345`, `doi:10.1000/182`, `x:1795…`.

- **`system`** names the source system. Its canonical form is ASCII-lowercased.
- **`scope`** names the **source account or collection** within which `local` is unique, as the importer knows it: an
  account's address or the provider's account id, a library or collection id. An importer MUST give a scope for a system
  whose identifiers are unique only within an account or collection (mailbox message ids, a bookmark service's per-user
  ids), so the same upstream id in two unrelated accounts never collides. A system whose ids are globally unique (DOI,
  ISBN) has no scope. A scope never contains a credential, a token or a private path; an importer documents how it
  derives the scope, and derives it the same way on every device.
- **`local`** is the identifier in that system, used **byte for byte**: the NFC and NFD spellings of an external id are
  different objects.
- Anything else is `bad-external-id`.

Within one vault, a canonical external id belongs to at most one record; two records that carry the same one are
`external-id-overlap`. The same object imported through two systems gets two external ids; when records with
overlapping `external_ids` meet, both are kept and reported.

**Unscoped ids from 0.17.** 0.17 wrote `system:id` with no scope. Such an id stays valid as written. When an importer
that now scopes that system finds an existing record whose unscoped id equals its scoped id's `system` and `local`, the
record is a **candidate**, not a match: the import holds that object with `external-id-unscoped` until the person
confirms. Confirming adds the scoped id to the record's `external_ids` (the unscoped one stays) and keeps the record's
id; rejecting creates a separate record.

**A record created from an external object has a deterministic id** when it gets one. An ingestion that records
`external_ids` needs a durable reference to its record (so that a re-import finds it instead of creating a second one),
and so gives it an id by the ingestion order below:

```
pk_ + first 20 characters of lowercase base32 (RFC 4648, no padding) of
SHA-256( "pkf-external-id/1" 0x00 vault-id 0x00 claim )
```

- **The claim is named by the importer**: the one canonical external id the record is derived from. It must be among
  the record's `external_ids`, and it is recorded. A request with `external_ids`, no claim and no explicit id is refused
  with `claim-required`. 0.7's rule, "the smallest pair", gave one email two ids when two devices had seen different
  aliases of it.
- The claim's bytes are its canonical form: the lowercased system, then `/` and the scope if any, then `:` and the local
  part, in UTF-8. A claim without a scope has exactly the bytes 0.17 used, so an id derived under 0.17 from the same
  vault id and claim is the same id. An empty or malformed vault id is `bad-vault-id`.
- **Ingestion order**: an explicit id wins; then a named claim; then `claim-required` if there are external ids;
  otherwise a fresh random id.
- **Tombstones.** An external id outlives its record as a **tombstone** (§11.3), so a re-import does not resurrect a
  deliberately deleted record. A plan that would create a record for an external id that has a tombstone holds it with
  `external-id-tombstoned`; the person may import it anyway (which writes a retirement of the tombstone in the same plan, §11.3)
  or skip it. A plan that depends on "no record with this external id exists" carries that as a uniqueness precondition
  ([Operations §5](pkf-0.18-operations.md)), checked against both the records and the tombstones at commit.

### 4.6 Derived ids

**Ids derived inside the vault** use the construction of §4.5 with a claim of their own, so that two copies that give the
same record an id give it one id: a journal entry named by `{period}` ([Types §7](pkf-0.18-types.md)) gets, when it needs
an id, the claim `pkf-period:<type>:<period>`. Claims whose system begins with `pkf-` are reserved for this part.

Ids that are not derived are opaque random values.

### 4.7 The interpretation digest

A type note, a binding or a dataset schema can change what a record means without changing a byte of the record. The
**interpretation digest** names the definitions a record was understood under, so a projection, a cache or a module can
tell that its reading is stale.

It is the lowercase hex SHA-256 of the canonical JSON (the compact form of [Files App. C2](pkf-0.18-files.md), rule 1) of
this object, for one record:

| Member | Value |
|---|---|
| `scheme` | `"pkf-interp/1"` |
| `codec` | `"pkf-content/2"` |
| `files`, `records` | The part versions whose reading rules applied (`"0.18"`); the link resolver is Files' |
| `representation` | The representation (§3.2), with `"-transient"` appended for a transient asset record |
| `type` | `null`, or an object: `name`, `version` (the type note's `version` as text, or `null`, [Types §9](pkf-0.18-types.md)) and `schema` (the type note's schema digest, [Types §6](pkf-0.18-types.md)) |
| `conventions` | The sorted `name@version` of the conventions the type note `uses`; `[]` without a type |
| `bindings` | For each binding that applies to the record's type, an object: `contract` (`<id>@<version>`), `digest` (the contract digest) and `binding` (the binding digest), both as [Contracts §§2–3](pkf-0.18-contracts.md) define them, sorted by `contract` then `binding`; `[]` without `contracts` ([Contracts §3](pkf-0.18-contracts.md)) |
| `schema` | A dataset's or row's `schema.json` raw hash; else `null` |
| `layout` | For a bundle recognised by a native layout, `"<feature>@<version>"` (`"agent-skills@0.18"`); else `null` |

A projection records, with every record it holds, the record's raw hash (or tree hash) **and** its interpretation digest
([Storage §7](pkf-0.18-storage.md)). Either changing makes the projected record stale. Editing a type note's presentation
hint or its body outside `## Meaning` leaves the schema digest, and so the interpretation digest, unchanged. The
interpretation digest is identity of a reading, not of a record: it never appears in a file.

### 4.8 The derivation key

A **derivation key** identifies one computation of one set of inputs, so a result can be reused instead of recomputed,
and so a cache never serves an output across an authorisation boundary. It is the lowercase hex SHA-256 of the compact
canonical JSON of:

| Member | Value |
|---|---|
| `scheme` | `"pkf-derivation/1"` |
| `inputs` | In the order the operation declares them, each an object: `digest` (the input's raw hash, or a bundle's tree hash), `interpretation` (its interpretation digest, §4.7, or `null` for a non-record input) and `selector` (the part used, §8.2, or `null`) |
| `operation` | The operation's namespaced id and version (`org.plainkeep.op.extract-text@1`) |
| `interface` | The interface the implementation was bound through, `<id>@<version>`, or `null` ([Module SDK §5](../engine/module-sdk-1.md)) |
| `module` | The module artifact's SHA-256, or `null` for a built-in step |
| `recipe` | `null`, or `{"id": …, "version": …, "step": …}`: the recipe that ran the step and the step's id within it, so two steps of one recipe over the same input get different keys ([Runtime §5](../engine/runtime-1.md)) |
| `parameters` | The step's normalised parameters as a JSON object; every number written as a string |
| `provider` | The provider fingerprint, `sha256:<hex>` ([Runtime §7](../engine/runtime-1.md)), or `null` |
| `domain` | The authorisation or isolation domain the result may be reused in: `vault:<vault id>` (the manifest's `id`) for one vault, or the service's domain id for one tenant's vault; a domain shared across vaults only for public inputs, and only where explicitly declared ([Runtime §5](../engine/runtime-1.md)) |

- A matching key means the computation may be reused **within that domain**. Identical source bytes in two domains never
  authorise reuse across them.
- For a nondeterministic step (a model call), a matching key identifies a reusable request, not a known output: the
  output's digest and the recorded run (§10.4) remain the evidence of what was produced.
- Retries, attempts and lease terms are never part of a derivation key ([Core r18 §9](../engine/core-r18.md)).

### 4.9 Identity is never inferred from content

Equal raw hashes, equal content hashes, a similar name or a matching title are **evidence**, never identity:
- they may suggest a move (§4.2), a duplicate asset record (§5.7) or a re-association of a broken `file` relation (§5.6),
  always as a proposal for a person;
- a restored file whose bytes equal an earlier version is a new observation, not an echo of the earlier one
  ([Replication §4](pkf-0.18-replication.md));
- a store that deduplicates identical bytes keeps one blob for two entries and two records ([Storage §3](pkf-0.18-storage.md)).

Continuity is established only by a verified id in a header, an acknowledged rename recorded by the operation that made
it, or a host's own rename of a file it owns (Obsidian's rename with link updates, [Files §12](pkf-0.18-files.md)).

## 5. Assets and asset records

### 5.1 Terms

An **asset** is a file of the vault that is not a note and not configuration ([Files §10](pkf-0.18-files.md)): its bytes
are the authority, kept exactly. An **asset record** is the record that describes one asset, its **original**. An asset
record is either **materialised**, a Markdown note whose `file` relation names the original, or **transient**, computed
from the original's path and bytes and never written (§5.4).

### 5.2 The `file` relation and its companions

A note is an asset record when its header's `file` value is exactly one **file reference**
([Files §10](pkf-0.18-files.md)): a quoted wikilink to an asset of the vault, or a root reference.

| Key | Value | Meaning |
|---|---|---|
| `file` | One file reference | **The original.** Explicit and authoritative: the record describes this file and no other. Resolved by `target` ([Files §9](pkf-0.18-files.md)); a root reference by `locate` ([Files App. L8](pkf-0.18-files.md)) |
| `media_type` | Text: an IANA media type (`image/jpeg`) | The original's media type as the record states it. Optional; when absent, readers use the transient value (§5.4) |
| `bytes` | Number | The original's size in bytes as last recorded. Optional; a stale value is reported, never acted on |

- **Written form.** `file` is written as a root-anchored full wikilink with the asset's extension
  (`file: "[[/Design/Editorial/Swiss poster 1964.jpg]]"`), as [Files §9](pkf-0.18-files.md) says for relations.
- **A `file` value that is not one file reference** (a list, a URL, a path string, a bare name that `target` refuses)
  leaves the note a `document` and is reported `asset-record-file-invalid`. A list of files is a different key
  (an `attachments` property a type declares, [Types §4](pkf-0.18-types.md)); a record has one original.
- **The original's content is the original's.** Records never writes, renames, moves, converts or deletes an original
  on behalf of an asset-record operation. Replacing an original is a whole-file write of an asset, under its own byte
  precondition ([Files §7](pkf-0.18-files.md)), by an operation that names it.
- **Contracts and conventions** add keys (the `media` convention's `file_sha256`, `file_policy`, `captured`, `source_url`;
  [Conventions §5](pkf-0.18-conventions.md)). Records gives meaning only to the three above.

### 5.3 Three arrangements

Where an asset record lives relative to its original is the person's choice, or the type's `folder`
([Types §7](pkf-0.18-types.md)). PKF supports three arrangements, and a vault may mix them:

| Arrangement | Layout | Suits |
|---|---|---|
| **Adjacent** | `Design/Editorial/Swiss poster 1964.jpg` and `Design/Editorial/Swiss poster 1964.jpg.md` | Hand-curated folders a person browses in Finder and Obsidian |
| **Catalog and originals** | `Catalog/Swiss poster 1964.md` (the type's `folder`) with `file: "[[/Originals/2026/IMG_2041.jpg]]"` | Libraries whose originals are named by a camera or an importer; one folder of records to browse |
| **Indexed originals** | `Originals/**` only, with a record materialised on demand (§5.5) | Large libraries: 10,000 images, of which a few hundred have notes |

**Adjacency is a hint, never a relation.** The name `<name>.<ext>.md` is the convention a writer uses when it creates a
record beside its original, and a discovery hint when a reader looks for a record that has lost its `file` value. It
never makes a note an asset record: a note named `poster.jpg.md` without a `file` value is a `document`, and a note
whose `file` names another asset describes that other asset.

### 5.4 Transient asset records

For every asset that no materialised asset record's `file` targets, and that is not a member of a bundle or an
attachment of a dataset, a reader with `records-read` serves a **transient asset record**:

| Member | Value |
|---|---|
| `ref` | The asset's path; no id |
| `representation` | `asset-record`, marked transient |
| `revision` | The original's raw hash, when computed |
| `properties.title` | The file name without its last extension (`Swiss poster 1964` for `Swiss poster 1964.jpg`) |
| `properties.file` | The asset's root-anchored link |
| `properties.media_type` | From the last extension, by the pinned table of the kit (`vectors/records/media-types.json`, `staged`), else `application/octet-stream`. Never sniffed from bytes for this purpose |
| `properties.kind` | The media type's top-level type mapped to the `media` convention's kinds (`image`, `video`, `audio`; `application/pdf` → `pdf`); else absent ([Conventions §5](pkf-0.18-conventions.md)) |
| `properties.bytes` | The file's size |

- A transient record is **never written**, never stored as a file, and never durable: it has no id, no
  interpretation-dependent properties a person set, and no history. Two readers of one inventory compute the same
  transient record.
- It is a record for **reading and querying** ([Query §2](pkf-0.18-query.md)): a gallery lists it, a query filters it, a
  contract that a transient record satisfies read-only (the `media` convention's `asset`) exposes it. Every write
  that would change it materialises it first (§5.5).
- A file at the vault root ([Files §3](pkf-0.18-files.md)) gets no transient record; nor does a file under an external
  root, a dot entry, configuration or an ignored path.

### 5.5 Materialisation

**Materialising** an asset writes its asset record: a create ([Files §12](pkf-0.18-files.md)) whose header has `file`
naming the original and the values the triggering action supplies. It happens only as a step of an action that needs
it, when the first of these is required:

1. **durable metadata**: a person or an accepted proposal sets a property (a rating, a tag, a caption, a promoted
   value, [Conventions §5](pkf-0.18-conventions.md));
2. **an annotation**: an annotation record that `annotates` the asset needs a target that survives the original's
   rename (§8.4);
3. **membership needing identity**: an annotated membership record (§9.4), or a manual collection whose `items` should
   follow the asset through a rename;
4. **a durable reference**: a citation, saved agent reference or job that names the asset (§4.3).

Merely viewing, listing, searching, indexing, extracting, thumbnailing or transferring an asset never materialises it.
**Where** the record goes: the type's `folder` when the action names an asset type that has one (catalog arrangement);
else adjacent, `<original file name>.md` in the original's folder, named by [Files §8](pkf-0.18-files.md). **Which
keys**, in this order: `type` (when the action names a type), `file`, then the action's values, then `media_type` and
`bytes` from the transient record when the type declares them. An id is added only when the trigger is a durable
reference or the type says `ids: required` (§4.3).

**Bulk materialisation** (materialise every asset under a folder, every asset of a query) is an explicit operation:
the preview lists the number of records, their paths, the folder they go to and any name collisions, and nothing is
written until a person confirms it ([Operations §6](pkf-0.18-operations.md)). An import from a service that holds
per-item metadata (an Eagle library, a Raindrop export) is a bulk materialisation of the items that carry metadata.

### 5.6 A broken `file` relation

A materialised record whose `file` no longer resolves (the original was renamed outside a host that updates links,
moved, or deleted) is **`asset-record-file-missing`**. The record stays, with its properties; nothing is deleted.
- **Suggestions are by raw hash only.** An implementation MAY show, as a suggested repair, assets with the raw hash the
  record last recorded (`file_sha256`, or the index's last value). A matching name, size or title never suffices, and
  no repair is applied without a person (§4.9).
- An asset whose record's `file` broke becomes transient again until repaired; a reader reports the pair so a person
  sees both.

### 5.7 Two records for one original

Two materialised records whose `file` values target the same asset are **`asset-record-duplicate`**. Both are kept and
read. Writes that set metadata **through a contract** (an application writing `rating` on "the asset") are held until a
person merges or retargets one record, because there would be two authoritative copies of one rating (§3.6). Direct
edits of either note, which name the note, are not held. Identical bytes in two files are two originals and two
records, not a duplicate (§4.9).

### 5.8 Originals the owner wants kept

An original's own embedded metadata (EXIF, XMP, a PDF's info dictionary) stays in the original's bytes, which are kept
exactly. What a reader extracts from it is a **derived value** until promoted (§3.6). Capture metadata that exists only
outside the bytes (the page an image was saved from, the time it was captured) is written as portable properties of the
asset record when it is captured ([Conventions §5](pkf-0.18-conventions.md)), so it is never only in a service.

### 5.9 Originals outside the vault

An asset record's `file` may be a root reference (`file: "root:archive/2019/scan-0042.tif"`). The record is then an
asset record whose original is **external**: it is read and queried, and its availability is the root reference's
([Files §10](pkf-0.18-files.md)). A reader computes no transient record for files under a root, and computes the
original's facts only where the root is bound and the file is available on that device. Whether a transfer carries the
original is [Transfer §2](pkf-0.18-transfer.md)'s.

### 5.10 Example B: an asset record

`Design/Editorial/Swiss poster 1964.jpg.md`, adjacent to its original:

```markdown
---
type: asset
file: "[[/Design/Editorial/Swiss poster 1964.jpg]]"
media_type: image/jpeg
rating: 5
tags: [swiss, poster, grid]
source_url: https://example.org/archive/posters/1964-0412
---

Bought at the Zürich flea market. The grid is three columns; the red is printed, not overlaid.
```

Representation `asset-record`; the original is `Design/Editorial/Swiss poster 1964.jpg`; its bytes are untouched.
Moving the JPEG in Obsidian rewrites `file` ([Files §12](pkf-0.18-files.md)); moving it in Finder leaves the record
`asset-record-file-missing` until a person repairs it. The record's `rating` and `tags` are the only authoritative copy;
a gallery that shows them reads the record (or the index of it), never a database of its own.

### 5.11 Example C: a 10,000-image collection

`Design/Library/Originals/` holds 10,000 JPEGs and PNGs from a design-library export. 312 of them have been rated or
annotated; the rest have not been touched.

```text
Design/Library/
  Originals/2019/IMG_0001.jpg … Originals/2026/IMG_9988.png      10,000 assets
  Catalog/Swiss poster 1964.md      type: asset, file: "[[/Design/Library/Originals/2021/IMG_4410.jpg]]"
  Catalog/…                         312 materialised asset records
  Boards/Editorial grids.md         type: collection, view: "[[/plainkeep/views/editorial-grids.view.json]]"
  Boards/Talk picks.md              type: collection, items: [ … 24 links … ]
  Boards/Talk picks/IMG_4410 note.md  collection: "[[/Design/Library/Boards/Talk picks]]",
                                      item: "[[/Design/Library/Catalog/Swiss poster 1964]]", order: 1.5
```

- **Records.** 312 materialised asset records and 9,688 transient ones; one query (`kind = image`) returns 10,000.
  The 9,688 transient records cost no file: a reader computes them from the inventory, and the index keeps their derived
  values (dimensions, palette) with provenance ([Storage §7](pkf-0.18-storage.md), [Conventions §5](pkf-0.18-conventions.md)).
- **Rating an untouched image** materialises it: one create in `Catalog/` (the `asset` type's `folder`), with `type`,
  `file` and `rating`; previewed with the transient record it replaces.
- **Boards.** `Editorial grids` is a dynamic collection over a saved view (§9.3); `Talk picks` a manual collection whose
  `items` name catalog records, with one annotated membership carrying its own order and note (§9.4).
- **Bulk import** of the export's per-item metadata is one previewed bulk materialisation; items with no metadata stay
  transient.
- **Partial loading.** A gallery's first page reads titles, ratings and thumbnails (a derived cache) for 50 records;
  no original is opened and no body is read (§2.4).

## 6. Bundles and packages

### 6.1 What a bundle is

Some records are folders: an agent skill is `SKILL.md` with `scripts/`, `references/` and `assets/` beside it, and the
agent that runs it needs that shape. A **bundle** is a folder that is one record. It has one **main document**, a direct
child Markdown file, and **members**: every other entry inside the folder that the inventory lists (§6.6). The bundle's
title is its folder name, and [Files §8](pkf-0.18-files.md) applies to the folder name.

**Bundles are read-only for every implementation in 0.18.** An implementation recognises bundles, reads them, computes
their inventory and digests, targets them, projects them where a host profile says so
([Hosts §6](pkf-0.18-hosts.md)), and **never writes one**: a move, rename, archive or delete of a bundle, and an edit of
its main document or of any member, is a **proposal** ([Operations §6](pkf-0.18-operations.md)) with reason
`bundle-read-only`, which a person carries out in their own editor, file manager or Git. The implementation then
observes and re-verifies the result. Writable bundles are not specified until the entry conditions of §6.12 hold.

### 6.2 Recognition

A folder is a bundle when one of these recognises it, in **descending authority**. A folder recognised by a higher rule
is never re-recognised by a lower one.

1. **A PKF bundle declaration** (needs `types`). A type whose active type note has `bundle: <main name>`
   ([Types §3](pkf-0.18-types.md)) makes a folder a bundle of that type when it has a direct child file with that exact
   name whose header has `type: <the type>`.
2. **A portable descriptor** (needs a recognised manifest). A folder with a direct child note whose header has
   `bundle_main` (§6.4) is a bundle whose main document is the file `bundle_main` names.
3. **A native layout** (needs the layout's feature in the manifest, [Files §4](pkf-0.18-files.md)). A folder that the
   layout's host profile recognises without any PKF key. 0.18 defines one: **`agent-skills`**, a folder with a direct
   child file named exactly `SKILL.md` whose header has a valid `name` and `description`
   ([Hosts §6](pkf-0.18-hosts.md), which owns the validity rules and their diagnostics `skill-invalid` and
   `skill-field-invalid`).

**Recognition never executes anything.** It reads bytes: it never runs a script, evaluates a command line in a body,
follows a symbolic link, loads a member as configuration, installs anything or contacts a network.

**Eligibility.** Whatever recognises it, a folder is not a bundle when:
- it is the vault root, is under `plainkeep/` or `.plainkeep/` or any dot folder, is the templates folder, or is inside
  an `ignore` glob (`bundle-forbidden`). A type note's `bundle` value that is not a file name (it contains `/`, is
  empty, or is not a portable name, [Files §8](pkf-0.18-files.md)) is `type-invalid` with reason `bundle-main-name`
  ([Types §8](pkf-0.18-types.md));
- two rules or two declarations of the same authority qualify it with different main documents (two type notes'
  main names both present, a descriptor and a declaration naming different files): `bundle-competing`, and the folder
  is no bundle until a person removes one or changes a type note. A declaration and a native layout that name the same
  main file are one bundle, recognised by the declaration;
- a folder above it is a bundle. The outermost qualifying folder is the bundle; a qualifying main deeper inside is a
  member and is reported (`bundle-nested`). A skill folder inside a bundle is a member of it, never a second bundle.

### 6.3 Activation, retype and arrival

Making a folder a bundle changes records, so it is **previewed** like any activation
([Types §2](pkf-0.18-types.md), [Files §4](pkf-0.18-files.md)). The preview lists:
- each folder that would become a bundle, and by which rule;
- each member note that stops being a record;
- each **id in a member's header**: it stops being a record id and is reported `bundle-member-id`;
- each **inbound durable reference and typed relation** to a member: held until a person points it at the bundle's id
  or path, or excludes the folder;
- each folder that is forbidden, competing or nested.

Confirmation applies only to the previewed inventory and is checked again at commit. A type-note change that adds,
removes or renames `bundle`, a retype of a main document, adding or removing a descriptor, and enabling or disabling a
native layout's feature take the same preview. So does the reverse: a bundle that stops being one previews the member
notes that become records again, their ids, and any contests those ids make (§4.4).

**Arrival.** A main document, descriptor or `SKILL.md` that arrives from another copy, a carrier or another tool does not
make a bundle by itself: the claim is `bundle-pending`, the folder stays as it was, and actions on its members are held
until a person confirms the preview. Enabling a native layout over a vault that already holds such folders is one
preview, not one per folder.

### 6.4 The portable descriptor

A descriptor makes any folder a bundle without a type and without changing the main document: a package whose main file
must stay byte-identical to its upstream (a skill copied from a repository), or a project folder a person wants to treat
as one record.

| Key | Value | Meaning |
|---|---|---|
| `bundle_main` | A quoted root-anchored wikilink to a direct child file of the descriptor's folder, with its extension | The main document. The marker key: without it, the other keys are ordinary properties |
| `bundle_profile` | Text: a native layout's feature name (`agent-skills`) or a namespaced id | The package format the bundle claims, for validation and projection. Optional |
| `bundle_resources` | List of text: globs relative to the bundle folder, in [Files App. I](pkf-0.18-files.md)'s syntax, each matching only entries whose name begins with `.` or that are inside a dot folder | Dot entries that are part of the package (§6.6). Optional |

- The descriptor is an ordinary note: it may have `type`, `id`, tags and a body. It is part of the bundle: a member, and
  the place where a bundle's id lives when its main document must not carry one.
- The descriptor's file name is the person's choice (`bundle.md`, `About this skill.md`). A folder with two descriptors
  is `bundle-competing`.
- `bundle_main` that does not name a direct child file of the descriptor's folder is reported `bundle-forbidden` (reason
  `main-not-child`) and the folder is no bundle.
- A native package's own files (a `SKILL.md`) are never given PKF keys to make them bundles: that is what the native
  layout and the descriptor are for. A write that would add a key to a native main document that its format does not
  define is refused ([Hosts §6](pkf-0.18-hosts.md), `skill-key-foreign`).

### 6.5 Targeting and navigation

**Navigation stays physical.** Every Markdown file in a bundle, the main document and member notes alike, stays in the
inventory of notes and assets ([Files App. L3](pkf-0.18-files.md)), because Obsidian still sees and opens it. Bundles
change only what an implementation may act on:
- a link to the main document's path (`[[/Agents/Skills/typography-review/SKILL.md]]`), to the descriptor, or the
  bundle's id targets the bundle;
- a bare main name (`[[SKILL]]`) never targets a bundle, **even when only one exists**: the next bundle would make the
  same link ambiguous (`bundle-main`, [Files App. L5](pkf-0.18-files.md));
- a link to a member note navigates as usual but is not an action target: member changes are changes of the bundle, and
  so are proposals;
- a typed relation to a member is a typed fault ([Types §5](pkf-0.18-types.md)); its repair names the bundle.

### 6.6 The bundle inventory

The **bundle inventory** lists what a bundle is made of. It is computed from the files, never stored as the authority;
an implementation that records one (a projection record, a deployment record, [Hosts §6](pkf-0.18-hosts.md)) records a
copy with its digest. Its format, `pkf-bundle-inventory/1`, as a JSON object in the form of
[Files App. C7](pkf-0.18-files.md):

| Member | Value |
|---|---|
| `format` | `"pkf-bundle-inventory/1"` |
| `bundle` | The bundle folder's vault-relative path |
| `main` | The main document's path, relative to the bundle folder |
| `recognition` | `"declaration"`, `"descriptor"` or `"layout:<feature>"` |
| `entries` | Every member and declared resource, sorted by path (unsigned bytes of the UTF-8 path): `path` (relative to the bundle folder), `kind` (`d`, `f` or `x`, [Inventory §3](pkf-0.18-inventory.md)), `size` and `sha256` (for files), `role` (`main`, `member` or `resource`), `mode` (`recorded`, `evidenced` or `unknown`: how the execute bit is known, [Inventory §3](pkf-0.18-inventory.md)) |
| `tree` | The `pkf-tree/2` tree hash over the entries whose role is `main` or `member` ([Files §7](pkf-0.18-files.md)) |
| `digest` | The **bundle digest**: SHA-256 of the C7 bytes of `entries` (resources included) |
| `complete` | `true` when every entry was read and none of the conditions below holds |
| `incomplete` | The reasons it is not complete, each `{path, reason}` with a reason from the list below; sorted by path |

**Members and resources.**
- Every entry inside the folder whose name does not begin with `.` and that is not inside a dot folder is a **member**,
  whatever its extension: never a record of its own.
- An entry whose name begins with `.` (`.DS_Store`, `.git`, `.env.example`), and everything under it, is **host state**
  ([Inventory §2](pkf-0.18-inventory.md)): outside the tree hash and outside the inventory, unless a descriptor's
  `bundle_resources` declares it a **resource**. A declared resource is in the inventory and the bundle digest, is
  carried by every projection, and travels in the host overlay of every selection, the default vault-only one included
  ([Inventory §2](pkf-0.18-inventory.md)), so a bundle always travels whole.
- An undeclared dot entry that a package format needs (an Agent Skill's dot file that a script reads) cannot be told
  from clutter by a reader. It is reported **`bundle-resource-undeclared`** when the bundle's profile or the person marks
  it as needed, and **every install and projection of the bundle is held** until a person declares or removes it. A
  bundle with no profile reports nothing for its dot entries; a proposal that moves the bundle lists them, because the
  folder carries them.

**Conditions** reported on the bundle, listed in `incomplete` and in every proposal for it, and each an entry condition
for writable bundles (§6.12):
- a symbolic link inside the bundle (`bundle-symlink`; reason `symlink`);
- an unhydrated placeholder, or a file that could not be read (`bundle-incomplete`; reason `placeholder` or
  `unreadable`);
- a descendant that matches an `ignore` glob, a Windows reparse point or a mount point (`bundle-foreign-entry`; reason
  `ignored`, `reparse-point` or `other-volume`);
- an entry name that `pkf-tree/2` cannot encode (`bundle-unrepresentable`; reason `unrepresentable`);
- an undeclared needed dot entry (`bundle-resource-undeclared`; reason `resource-undeclared`).

**Hashes and preconditions.** The tree hash is the bundle's byte precondition: a proposal for the whole bundle carries
the tree hash it read, and a proposal for one member carries that member's raw hash and the tree hash. The bundle's
content hash is its main document's, for change detection only. The bundle digest identifies the package as projected
and installed (members and declared resources); an install approval names it ([Hosts §6](pkf-0.18-hosts.md)).

### 6.7 Transfers and exports

A bundle transfers and exports as its folder, unchanged: every member as an ordinary entry, and every declared
resource in the host overlay of whatever selection the transfer uses ([Inventory §2](pkf-0.18-inventory.md)), so a
tool that expects `SKILL.md` folders reads an export without a second copy in the vault. Other dot entries in the
folder are host state and travel only as the selection says. A destination that cannot record the execute bit reports
the tree hash `unverifiable` ([Inventory §3](pkf-0.18-inventory.md)).

### 6.8 Bundles and replication

Bundle members are files: a carrier moves them, Git versions them, replication reconciles them file by file
([Replication §4](pkf-0.18-replication.md)). Two concurrent changes to one bundle are two file changes, each reconciled
as a file; the bundle's tree hash after reconciliation is recomputed, never assumed. Bundle members are never live
documents.

### 6.9 Proposals for bundles

Every change an implementation would make to a bundle is a proposal with reason `bundle-read-only`, carrying the tree
hash (and a member's raw hash) it read, the change described file by file, and the inventory conditions of §6.6. A
person applies it outside the implementation; the implementation observes the result as outside changes, recomputes the
inventory and closes the proposal when the result matches, or reports what differs.

**Creating a bundle into a fresh destination** (`staged`): an implementation MAY write a new bundle into a folder that
does not exist, as a batch of creates with free-destination preconditions ([Operations §4](pkf-0.18-operations.md)),
verified by recomputing the inventory, with no existing bytes at risk. Until its fixture runs on each claimed platform,
creating a bundle is a proposal too.

### 6.10 Catalog records and identity

A **catalog record** describes a bundle without duplicating it: a `document` that links the bundle with the property
`bundle`, a quoted root-anchored link to the bundle's main document, and carries the owner's own properties (rating,
tags, notes, collection membership, approval state). It never copies the package's `name`, `description` or
instructions: a program reads those from the main document.

**Where a bundle's id lives**, in this order: the main document's header, when the bundle is recognised by a PKF
declaration; the descriptor's header; the one catalog record that links the bundle. A native main document never
receives a PKF id. Two catalog records linking one bundle are both kept and reported `bundle-catalog-duplicate`, and
writes through a contract to "the skill" are held as for asset records (§5.7). A durable reference to a bundle that has
no id mints one by creating or writing that place, as a step of the action that needs it (§4.3).

### 6.11 Store, inspect, install, execute

**Four separate authorisations**, none implying the next ([Policy §5](../engine/policy-1.md)):
- **store**: the bundle's bytes are in the vault. An ordinary vault write; it grants nothing else;
- **inspect**: recognition, the inventory, validation, diffs and previews. Reading only;
- **install**: projecting the exact bundle digest, and its dependency closure, into a host's folder
  ([Hosts §6](pkf-0.18-hosts.md)). An install approval names the digest and goes stale when any byte it covers changes;
- **execute**: the host loading and running it, under the host's own permissions.

**A vault received from someone else is safe to inspect.** Opening, cloning, importing or transferring a vault enables
no skill, module, workflow, hook, CI job or editor plugin, whatever its files contain ([Files §12](pkf-0.18-files.md)).

### 6.12 Writable bundles: entry conditions

Whole-folder writes (move, rename, archive, delete) and member edits made by an implementation itself, under a tree-hash
precondition, through private same-volume custody (the folder is renamed into custody, verified there and published to
its destination), are not specified until each of these holds, with a fixture on every platform claimed:

1. **Exclusion of competing writers.** A process can write through an open descriptor, a memory mapping or an external
   hard link after custody verification, and a script can change after verification and before publication; a negative
   holder scan cannot prove exclusivity. A whole-folder write needs a host-backed exclusion or an immutable, verified
   publication route; otherwise the move stays a proposal.
2. **Custody verification.** Check the captured root instance and hidden bytes, hold external aliases (hard links), and
   journal identities across both renames.
3. **The destination recheck**: recheck the destination before publication, and recheck after publication, keeping any
   late change as contested evidence.
4. **Recovery** verifies the root instance and contents before declaring a destination complete.
5. **Portable mode evidence**: the execute bit comes from the pinned manifest, and a destination that cannot record
   modes reports the tree hash unverifiable ([Inventory §3](pkf-0.18-inventory.md)).
6. **Approval persistence and scope** for bundling and unbundling are specified, so a fresh copy reaches the same
   classification as one that saw the approval.
7. **Host-open bundles**: a move while Obsidian has the vault open stays a proposal until the bridge proves the checks
   above inside the host ([Core r18 §14](../engine/core-r18.md)).
8. **Its own claim and vectors**: bundle eligibility (forbidden, competing, nested, pending), main-document targeting,
   and custody crash and race histories.

### 6.13 Example D: an Agent Skill and its catalog record

```text
Agents/Skills/typography-review/
  SKILL.md                    name: typography-review
                              description: Reviews a layout's typography against the house rules. Use when …
  scripts/measure.py          kind x
  references/house-rules.md
  assets/specimen.pdf
  .skillrc                    declared? see below
Agents/Catalog/Typography review.md
```

`plainkeep/vault.md` lists `agent-skills` in `features`. `Agents/Catalog/Typography review.md`:

```markdown
---
type: skill
bundle: "[[/Agents/Skills/typography-review/SKILL.md]]"
id: pk_7m3qk2vd5x4ajw6rnc2e
rating: 4
tags: [design, review]
---

Approved for Claude Code on the studio Mac. Works best with the 2026 house rules.
```

- **Recognition** is by the native layout: `SKILL.md` has a valid `name` (equal to the folder name) and `description`.
  The folder is one `bundle` record; `scripts/measure.py`, `references/house-rules.md` and `assets/specimen.pdf` are
  members, not records. `references/house-rules.md` stays in Obsidian's navigation, and a link to it is not an action
  target.
- **Nothing executes.** `scripts/measure.py` has kind `x` in the inventory; that grants nothing.
- **`.skillrc`** is host state, outside the inventory. If the skill needs it, a person adds a descriptor
  (`Agents/Skills/typography-review/bundle.md` with `bundle_main: "[[/Agents/Skills/typography-review/SKILL.md]]"` and
  `bundle_resources: [".skillrc"]`); the descriptor, of higher authority, then recognises the same main document, and
  the resource joins the inventory and the bundle digest. Until then, if the `agent-skills` profile marks it as needed,
  projection is held with `bundle-resource-undeclared`.
- **Identity.** `SKILL.md` carries no PKF key. The bundle's id is the catalog record's; a saved reference to "the
  typography skill" uses it. The catalog record's `rating` and `tags` are the owner's; `name` and `description` are read
  from `SKILL.md`.
- **Install** into `~/.claude/skills/typography-review/` is a projection that names the bundle digest
  ([Hosts §6](pkf-0.18-hosts.md)); editing `SKILL.md` in an editor changes the digest and makes the approval stale.

## 7. Datasets

### 7.1 What a dataset is

A **dataset** is a table of rows kept as data files in the vault, described by a descriptor note and a schema: a bank
ledger, measurements, a reading log exported from a service. The rows are queried as data; editing each one in a
Markdown editor is secondary. **Datasets are read-only in 0.18**: no implementation writes a dataset's descriptor,
schema or data files as a semantic edit (§7.10). A person edits them with any tool; a spreadsheet keeps a CSV's exact
bytes in every encoding.

The dataset representation needs the `dataset` feature ([Files §4](pkf-0.18-files.md)). Without it, the descriptor is a
`document` and the data files are transient asset records.

### 7.2 The descriptor

A dataset's **descriptor** is an ordinary note whose header has `representation: dataset` and:

| Key | Value | Meaning |
|---|---|---|
| `schema` | A quoted root-anchored wikilink to a `schema.json` file in the vault | The schema (§7.3). Required: a descriptor without one is `dataset-schema-invalid` (reason `schema-missing`) and reads as a `document` |
| `row_type` | Text: a type name | The type each row is read as, for queries and contracts ([Types §3](pkf-0.18-types.md)). Optional |
| `dataset_version` | Text | The dataset's own version, as the person or importer names it. Optional; compared with the schema's `version` (`dataset-version-mismatch`) |

The descriptor's body is the dataset's documentation. Its other properties (title, source, tags) are the dataset
record's own. The descriptor is where the dataset's id lives.

### 7.3 The schema: `schema.json`

`schema.json` is a PKF JSON file ([Files App. C7](pkf-0.18-files.md)) of the format **`pkf-dataset/1`**. It borrows
the dialect, column, primary-key and foreign-key concepts of W3C *Metadata Vocabulary for Tabular Data* (CSV on the
Web, Recommendation, 17 Dec 2015) and their names where they match. **It does not claim CSVW conformance**: a CSVW
processor is not required to read it, and its datatypes are PKF's, not XSD's.

| Member | Value | Default |
|---|---|---|
| `format` | `"pkf-dataset/1"` | required |
| `version` | Text: the schema's version | required |
| `tables` | A list of table paths or globs ([Files App. I](pkf-0.18-files.md) syntax), relative to the schema file's folder, never above it | required |
| `encoding` | `"csv"` or `"jsonl"` | `"csv"` |
| `dialect` | For CSV: `delimiter` (one character, `","`), `quoteChar` (`"\""`), `doubleQuote` (`true`), `header` (`true`), `encoding` (`"utf-8"`; the only value in 0.18), `lineTerminators` (`["\r\n", "\n"]`), `skipBlankRows` (`false`), `trim` (`false`, or `true`, `"start"`, `"end"`), `decimalChar` (`"."`) | as shown |
| `tableSchema` | `columns` (below), `primaryKey` (a column name or a list of names), `foreignKeys` (a list of `{columnReference, reference: {resource, columnReference}}`) | required, with at least one column |
| `null` | A list of cell texts that mean null | `[""]` |
| `maxShardBytes` | Integer: the largest data file a reader must accept | 67108864 (64 MiB), `staged` |

**Columns**, each an object:

| Member | Value |
|---|---|
| `name` | Required. The column's name: in a CSV the header cell, in JSONL the member name. Unique within the table |
| `titles` | Optional. Other header spellings that match this column (a bank's localized header) |
| `datatype` | Required. One of `string`, `integer`, `decimal`, `boolean`, `date`, `datetime` |
| `required` | `true` when a null or missing cell is invalid. Default `false` |
| `scale` | For `decimal`: the maximum number of fraction digits. Optional |
| `enum` | A list of allowed string values. Optional |

A schema that does not match this table, a glob that reaches above the schema's folder, or a `primaryKey` naming a
missing column is **`dataset-schema-invalid`** with a reason; the dataset is read as unavailable (its descriptor still a
record) until it is fixed. Unknown members are kept ([Files §13](pkf-0.18-files.md)) and ignored. `foreignKeys`'
`resource` is a table path of the same schema, or a link to another dataset's descriptor.

### 7.4 Cell values and exact decimals

Each cell is read by its column's datatype; nothing goes through a binary floating-point number. These datatypes are
Records' own: `string`, `integer`, `boolean`, `date` and `datetime` read as the Types datatypes of the same names, and
`decimal` exists only here:

| Datatype | Accepted text (CSV cell, or JSONL value as below) | Value |
|---|---|---|
| `string` | Any | The text |
| `integer` | `[-+]?[0-9]+` | Exact integer |
| `decimal` | `[-+]?[0-9]+(D[0-9]+)?` where `D` is `decimalChar` | **Exact decimal**: its value is written with the exact decimal spelling of [Files App. C2](pkf-0.18-files.md) (`-12.50` → `-12.5`); `scale` is checked on the digits as written |
| `boolean` | `true`, `false` (any ASCII case) | Boolean |
| `date` | `YYYY-MM-DD` | A date as [Types §4](pkf-0.18-types.md) defines it |
| `datetime` | ISO 8601 date and time, with or without offset | A datetime as [Types §4](pkf-0.18-types.md) defines it |

- A cell whose text is in `null` is null. A cell that does not parse is **`dataset-value-invalid`** (with table, row
  number and column): the row is still read, with that cell null, and the diagnostic is reported. Thousands separators,
  currency symbols and exponents are not accepted in `integer` or `decimal`; an importer converts them before writing,
  or the column is `string`.
- **RFC 8785 is not used where exact numbers matter.** Its numbers are IEEE doubles. A projection of a dataset (the
  decoded index, an export to JSON, a contract value) writes decimals as strings in the exact decimal spelling, or as
  database decimal types that keep every digit ([Storage §7](pkf-0.18-storage.md)).

### 7.5 CSV tables

A CSV table is read as RFC 4180 under the dialect: UTF-8 (a leading U+FEFF set aside), the delimiter and quote
character given, a doubled quote inside a quoted field when `doubleQuote`, records ended by any of `lineTerminators`.
With `header`, the first record names the columns: each header cell is matched to a column by `name`, then by `titles`;
a column with no matching header cell is missing in every row; a header cell that matches no column is kept in the bytes
and ignored. Without `header`, cells are matched to columns by position. `skipBlankRows` skips records whose cells are
all empty; `trim` trims spaces and tabs from cells before parsing. Positions (`row=N`) count data records from 1,
excluding the header, as RFC 7111 counts rows.

### 7.6 JSONL tables

A JSONL table is UTF-8, one JSON object per line (RFC 8259), lines ended by LF or CR LF, blank lines skipped. Each
member whose name is a column's `name` is that column's cell:
- `integer`: a JSON number that is an integer with magnitude at most 2^53 − 1, or a string as for CSV;
- `decimal`: a **string** in the decimal grammar above. A JSON number in a decimal column is accepted only when it is an
  integer within ±(2^53 − 1); any other number is `dataset-value-invalid`, because its exact value is already lost;
- `string`, `date`, `datetime`: a string; `boolean`: `true` or `false`; null: `null` or a missing member.
- An optional member `$v`, an integer, is the row's own format version, for importers that change shape; readers keep it
  and expose it.
- A line that is not a JSON object, or an object with a duplicate member name, is `dataset-value-invalid` (the row is
  unread). Members that are not columns are kept and ignored.

**Keys.** Within a table, two rows with the same `primaryKey` values are **`dataset-key-duplicate`**: both rows are read
and reported, and neither is durably referenceable until one is fixed. A JSONL line is "qualified" when it is a valid
object under the schema; R174's "qualified JSONL" means exactly this.

### 7.7 Rows and row references

A dataset's rows are parts of the dataset record (§8). A **row reference** is a reference to the dataset record together
with a selector:
- **by key** (durable): `key=<values>`, the row's `primaryKey` values in the order the schema lists them, each
  percent-encoded as UTF-8 (every byte outside `A–Z a–z 0–9 - . _ ~` encoded, uppercase hexadecimal), joined by `,`.
  Decimal and integer key values are written in their exact decimal spelling. Example:
  `key=2026-11-03,17`. A key reference survives row reordering, file splits and re-imports that keep the key.
- **by position** (transient): `row=<n>` in one table, as RFC 7111 counts. It is valid for one operation (§4.2) and
  never stored in a durable reference.

A durable reference to a row of a table without `primaryKey`, or to a row whose key is duplicated, is refused with
**`dataset-row-unkeyed`**: such a row can be queried but not durably referenced.

The **`dataset-row`** representation (experimental) is a row returned as a record: its `ref` is (dataset ref, key
selector), its properties are the cells, its type is the descriptor's `row_type`, and it has no body, no id of its own
and no relations except those a `row_type` declares for link-valued string columns. An implementation MAY claim reading
it; nothing writes it.

### 7.8 Indexing and projections

The data files are authoritative; every database projection is derived. A store keeps their exact bytes like any
asset ([Storage §3](pkf-0.18-storage.md)); the decoded index MAY hold one row per dataset row, keyed by (dataset id or
path, table, key or position), with decimals as exact values, and records with each the table file's raw hash, the
schema's raw hash and the interpretation digest (§4.7). A change to any of them makes the projected rows stale. Query
reaches rows through the dataset's projection ([Query §2](pkf-0.18-query.md)).

A data file larger than `maxShardBytes` is **`dataset-shard-oversize`**: it is kept, and a reader MAY refuse to project
it. Splitting a table into shards (one file per month, per account) is the person's or the importer's, expressed by the
`tables` globs.

### 7.9 Where data files live

A dataset's schema and every data file it names live **in the vault**, below the schema file's folder. A glob that
reaches a root reference, a dot entry or a file outside the schema's folder is `dataset-schema-invalid`. Data files are
attachments of the dataset, not records of their own: they get no transient asset record (§5.4) while the dataset is
recognised.

### 7.10 Writes, and what must be measured first

In 0.18, an implementation makes no semantic edit of a dataset: adding, changing or deleting a row, changing the
schema, or re-sharding is refused with `representation-read-only` and offered as a proposal, or done by a person or an
importer as a whole-file write the person approves ([Operations §2](pkf-0.18-operations.md)). An importer that appends a
month writes a **new** data file (a create), never rewrites an existing one.

Writable dense records stay experimental until measured at 10^4, 10^5 and 10^6 rows (`staged`): scan, index and
rebuild time; carrier conflicts on a data file and a line-level merge by key that keeps both versions of a conflicting
row; Obsidian's and Git's behaviour with the file sizes involved; and a round trip through every encoding
([Inventory §5](pkf-0.18-inventory.md)). Each measurement names its consumer and its latency budget, and gets its own
claim and fixtures ([Conformance §8](pkf-0.18-conformance.md)).

### 7.11 Example E: a CSV ledger

```text
Finance/
  Transactions.md                 the descriptor
  Transactions/schema.json
  Transactions/2026-10.csv
  Transactions/2026-11.csv
```

`Finance/Transactions.md`:

```markdown
---
type: ledger
representation: dataset
schema: "[[/Finance/Transactions/schema.json]]"
row_type: transaction
dataset_version: "2026.11"
---

Exported monthly from the bank's CSV download. Amounts are in HUF; refunds are negative.
```

`Finance/Transactions/schema.json`:

```json
{
  "dialect": {
    "decimalChar": ",",
    "delimiter": ";"
  },
  "encoding": "csv",
  "format": "pkf-dataset/1",
  "tableSchema": {
    "columns": [
      {
        "datatype": "date",
        "name": "date",
        "required": true,
        "titles": [
          "Dátum"
        ]
      },
      {
        "datatype": "integer",
        "name": "seq",
        "required": true
      },
      {
        "datatype": "decimal",
        "name": "amount",
        "required": true,
        "scale": 2,
        "titles": [
          "Összeg"
        ]
      },
      {
        "datatype": "string",
        "name": "payee"
      }
    ],
    "primaryKey": [
      "date",
      "seq"
    ]
  },
  "tables": [
    "*.csv"
  ],
  "version": "2026.11"
}
```

`Finance/Transactions/2026-11.csv` (bytes as the bank wrote them):

```text
Dátum;seq;Összeg;payee
2026-11-03;17;-12500,50;Corner bakery
2026-11-03;18;250000;Salary
```

- **Reading.** Two tables, one schema; `amount` of the first row is the exact decimal `-12500.5` (written `-12500.5`
  in every projection), never `-12500.499999…`. The header `Dátum` matches the column `date` by `titles`.
- **A durable row reference**: the dataset's id with `key=2026-11-03,17`. A citation of that transaction stays valid
  when November is re-exported with the rows in another order.
- **Writes.** Adding December is a new file `2026-12.csv` written by the importer; correcting a payee in November is a
  person's edit in a spreadsheet, or a whole-file proposal. No implementation rewrites `2026-11.csv` row by row.
- **Without the `dataset` feature**: `Transactions.md` is a `document`, the CSVs are transient asset records, nothing is
  lost.

## 8. Parts, selectors and annotations

### 8.1 Parts

A **part** is an addressable portion of a record or of its original: a section or a block of a document, a page or a
region of a PDF, a rectangle of an image, a time range of a recording, a character range of a text file, a row of a
dataset, a member of a bundle. A part is not a record: it has no id, no properties and no file of its own. A **part
reference** is a reference to a record together with a **selector** that picks the part out.

- **Sections and blocks** of a Markdown record use the link fragment: `[[Note#Heading]]`, `[[Note#^block]]`, with the
  section selector of [Files §11](pkf-0.18-files.md) where a durable comparison is needed. They need nothing in this
  section.
- **Every other part** uses a selector of §8.2 next to a link or an id. The link syntax of Files is never extended
  (`[[poster.pdf#page=3]]` is a heading fragment to Obsidian, `broken-heading` to Files, not a page).

### 8.2 Selectors

Selectors follow the model of W3C *Web Annotation Data Model* (Recommendation, 23 Feb 2017): a **fragment selector**
that conforms to the fragment specification of the target's media type, optionally **refined** by a text-quote
selector. PKF writes them in one **text form**, a string with no spaces, used in record properties (`selector`), in the
citation and highlight grammars of [Conventions §§2, 7](pkf-0.18-conventions.md) after `part:`, in `pk-derived`
fences, and in derivation inputs (§4.8):

```abnf
selector    = base *( "&" refinement )
base        = media-frag / pdf-frag / text-frag / row-frag / key-frag / member-frag / quote-sel
media-frag  = %s"xywh=" [ %s"pixel:" / %s"percent:" ] num "," num "," num "," num   ; Media Fragments URI 1.0
            / %s"t=" [ %s"npt:" ] [ num ] [ "," num ]                              ; Media Fragments URI 1.0
pdf-frag    = %s"page=" 1*DIGIT                                                    ; RFC 3778 (now RFC 8118)
text-frag   = %s"char=" 1*DIGIT "," 1*DIGIT                                        ; RFC 5147
row-frag    = %s"row=" 1*DIGIT                                                     ; RFC 7111; transient
key-frag    = %s"key=" pct-text *( "," pct-text )                                  ; §7.7
member-frag = %s"member=" pct-text                                                 ; a bundle member's relative path
quote-sel   = %s"quote=" pct-text
refinement  = %s"viewrect=" num "," num "," num "," num                            ; with page=, RFC 3778
            / %s"quote=" pct-text / %s"prefix=" pct-text / %s"suffix=" pct-text
num         = 1*DIGIT [ "." 1*DIGIT ]
pct-text    = 1*( ALPHA / DIGIT / "-" / "." / "_" / "~" / pct-encoded )             ; UTF-8, uppercase hex
```

| Selector | Applies to | Web Annotation equivalent | Counts |
|---|---|---|---|
| `xywh=` | Images and video frames | FragmentSelector, `conformsTo` Media Fragments | Pixels (default) or percent of the original's dimensions |
| `t=` | Audio and video | FragmentSelector, Media Fragments | Seconds (normal play time) |
| `page=` (with `viewrect=`) | PDF | FragmentSelector, `conformsTo` RFC 3778 | Pages from 1; `viewrect` in PDF points |
| `char=` | Plain text files, and the body of a Markdown record | FragmentSelector, `conformsTo` RFC 5147 | **Unicode code points** from 0, end exclusive; in a Markdown record, over the body as [Files §6](pkf-0.18-files.md) reads it, LF line endings |
| `row=` | CSV tables | FragmentSelector, `conformsTo` RFC 7111 | Data rows from 1; **transient** (§7.7) |
| `key=` | Datasets | none (PKF) | The primary key's values (§7.7); durable |
| `member=` | Bundles | none (PKF) | A member path relative to the bundle folder |
| `quote=` with `prefix=`, `suffix=` | Any text | TextQuoteSelector (`exact`, `prefix`, `suffix`) | Matched exactly, code point by code point |

- A refinement narrows its base: `page=3&quote=Grid%20systems` is a quote on page 3 (Web Annotation's `refinedBy`).
  At most one `quote=`, one `prefix=` and one `suffix=`; `prefix=` and `suffix=` only with a quote.
- **Reading and writing.** Decoding is by percent-decoding UTF-8; encoding writes every byte outside the unreserved set
  as `%XX`. Two selectors are equal when their decoded components are equal in the same order.
- A string that does not match the grammar, a base that does not fit the target's media type (`page=` on an image), or a
  `char=` range with end before start is **`selector-invalid`**; the reference keeps its bytes and resolves to no part.
- Other Web Annotation selectors (CSS, XPath, SVG, data position, range) have no text form in 0.18. A record that
  needs one keeps it in a provenance or annotation artifact as JSON; readers report it as unsupported, not invalid.

### 8.3 Selector states

Resolving a part reference gives one **selector state**. It is result vocabulary, not a diagnostic; the conventions map
their own states onto it ([Conventions §2](pkf-0.18-conventions.md)).

| State | When |
|---|---|
| `current` | The target's raw hash equals the reference's recorded `target_sha256`; or the selector resolves and, where it carries a quote, the quote is found at the selected position |
| `moved` | The quote (with its prefix and suffix, where given) is not at the selected position but occurs exactly once elsewhere in the target |
| `changed` | The target is available, and the part is not what it was: the quote occurs nowhere, the fragment falls outside the target (a page past the end), or the fragment has no quote and the target's raw hash differs from `target_sha256` |
| `ambiguous` | The quote occurs two or more times and the selected position matches none of them |
| `unavailable` | The target record or its bytes cannot be read: no record has the id, a tombstone explains its deletion (§11.3), the original is a placeholder, or a root reference is unavailable ([Files §10](pkf-0.18-files.md)) |

- Positions and quotes count **Unicode code points**, as Web Annotation does: two implementations in languages with
  different string units (UTF-16, UTF-8) select the same part.
- A selector without `target_sha256` and without a quote can only be `current` (it resolves), `changed` (it does not)
  or `unavailable`: it carries no evidence of what it selected.
- Resolving never rewrites a reference. Moving a `moved` reference to its new position is an explicit repair a person
  or a plan approves.

### 8.4 Annotation records

An **annotation** is a record about a part of another record: a comment on a region of a poster, a note on a page of a
PDF, a correction of a transcript line. It is an ordinary note with the marker key `annotates`:

| Key | Value | Web Annotation |
|---|---|---|
| `annotates` | A quoted link to the target record (a document, a materialised asset record, a bundle, a dataset); the marker key | `target.source` |
| `selector` | A selector in the text form of §8.2 | `target.selector` |
| `quote`, `quote_prefix`, `quote_suffix` | Text: the exact text selected, and its context | TextQuoteSelector `exact`, `prefix`, `suffix` |
| `target_sha256` | The raw hash of the target's bytes (for an asset record, the original's) when the annotation was made | `target.state` (a TimeState-like record of what was seen) |
| `motivation` | Text or a list: Web Annotation motivations (`commenting`, `highlighting`, `describing`, `tagging`, `questioning`, `editing`, `classifying`, `identifying`, `linking`, `assessing`, `bookmarking`, `moderating`, `replying`) | `motivation` |
| the body | The annotation's text | `body` (a TextualBody) |

- `annotates` that is not one link is **`annotation-invalid`** and the note is a plain `document`. `selector`, `quote`
  and the others are read only next to `annotates` (§3.3).
- **Annotating an unmaterialised asset materialises it** (§5.5): `annotates` names the asset record, whose `file`
  follows the original through renames. An annotation that must survive its target's rename where no host updates
  links carries the target's id as well (`annotates_id`), a durable reference (§4.3).
- **An annotation is the person's.** It is portable data (§3.6); re-extracting, re-capturing or re-importing the target
  never deletes or rewrites it, and a human correction is never replaced by a new extraction
  ([Conventions §5](pkf-0.18-conventions.md)). Its state follows §8.3.
- Annotations in line form inside another record (highlights, citations) are the conventions'
  ([Conventions §§2, 7](pkf-0.18-conventions.md)); they use the same selectors and states.
- An annotation export to Web Annotation JSON-LD maps the keys as in the table; the exported `id` is the record's id or a
  URN the exporter documents. Import maps the other way and keeps unknown members in a provenance artifact (§10.4).

## 9. Collections

A **collection** is a record that gathers other records: a reading list, a board of images, the sources for a talk.
It is not a folder (a record may be in many collections, and leaving one never moves or deletes it) and **there is no
universal graph-edge database**: membership is recorded in ordinary record properties and records, and every index of
it is rebuildable.

A record is a collection when its header has `items` or `view`, or when a membership record names it (§9.4). Which of
the forms a collection uses, and the `collection` convention's names for its arrangements, are
[Conventions §7](pkf-0.18-conventions.md)'s.

### 9.1 Manual: ordered `items`

- **One property.** `items` is a core key ([Files §5](pkf-0.18-files.md)) whose value is a list of links, with the
  datatype `links(any)` ([Types §4](pkf-0.18-types.md)). A type note never declares it (`type-invalid`, reason
  `core-key`, [Types §4](pkf-0.18-types.md)); a collection type MAY constrain its members with the type-note key
  `item_types: [book, source]`, which validates without changing the vocabulary: **`item-type`** when a member's type
  is outside the list. An `item_types` value that is not a list of type names is `type-invalid` with reason
  `item-types` ([Types §8](pkf-0.18-types.md)).
- **Order and repeats.** The order of `items` is the collection's order. A target listed twice is
  **`collection-duplicate`**; the bytes are kept.
- **Missing and ambiguous items** are faults of a typed relation ([Types §5](pkf-0.18-types.md),
  `relation-unresolved`): reported, kept, repaired by the path form ([Files §9](pkf-0.18-files.md)) or by an id.
- **Concurrent reorders** are concurrent edits of one property, reconciled as such
  ([Replication §4](pkf-0.18-replication.md)).
- An item may be any record: a note, a materialised asset record, a bundle (by its main document's path), a dataset.
  A transient asset record is named by the asset's link; when the item must follow a rename, it is materialised (§5.5).

### 9.2 Queries are not collections

A query selects by properties; a collection lists by hand. [Query](pkf-0.18-query.md) level 1 finds a manual
collection's members with `linked_from` (in result order, not collection order). A collection's order is read from the
collection itself (§9.5).

### 9.3 Dynamic: a saved view

A collection with **`view`** (a quoted link to a view artifact, `*.view.json`) or with a view block in its body
([Query §7](pkf-0.18-query.md)) has the view's results as members, in the view's order, at the snapshot the reader uses
([Query §2](pkf-0.18-query.md)). The membership is never stored: two readers of one snapshot compute the same members.
A view over suggested values selects only accepted ones unless it says otherwise ([Conventions §7](pkf-0.18-conventions.md)).

### 9.4 Annotated membership

An **annotated membership** is a record that says one item is in one collection, and carries properties of that
membership: a rank, a caption for this board, a note on why the work is in the exhibition.

| Key | Value |
|---|---|
| `collection` | A quoted link to the collection record (marker key, with `item`) |
| `item` | A quoted link to the member record (marker key, with `collection`) |
| `order` | A number (an exact decimal, [Files §6](pkf-0.18-files.md)): the item's position. Optional |
| any other key, and the body | The membership's own properties and note |

- A note is a membership record only when it has both `collection` and `item`; with one of them, both are ordinary
  properties. Membership records live where the person or the type's `folder` puts them, commonly a folder beside the
  collection.
- Fractional `order` lets an item be placed between two others by writing one record (`1.5` between `1` and `2`); no
  other membership is rewritten.
- A membership whose `item` is a transient asset record materialises it, as a membership needing identity (§5.5).
- Membership records are records: they are queried, linked, transferred and taken out like any note, and the index of
  them is rebuildable.

### 9.5 The members of a collection

A collection's members, in order, are the union of:
1. the targets of `items`, in list order;
2. then the items of membership records naming the collection that are not already listed, ordered by `order`
   (records without `order` after those with one), ties broken by the membership record's path (unsigned bytes of the
   UTF-8 path);
3. then the results of `view`, in the view's order, that are not already listed.

Duplicates are removed by target, the first occurrence winning. **A membership record for a target already in `items`
annotates that entry**: the item keeps its `items` position and the membership's properties apply to it. Whether a
collection should use more than one of these forms at once is the convention's rule
([Conventions §7](pkf-0.18-conventions.md), `membership-duplicated`); Records only defines the union.

## 10. Actors, provenance and derivations

### 10.1 Actors

An **actor** is `human:<name>`, `agent:<name>` (for example `agent:claude-fable-5.2`), `process:<name>` or
`outside:<name>`. `outside:` names a change that reached the vault from outside every engine that records actors: a Git
pull (`outside:git`), a carrier (`outside:carrier.icloud`), an editor without the plugin; `outside:unknown` when the
source cannot be named ([Operations §8](pkf-0.18-operations.md)). `<name>` is 1–128 characters of Unicode letters,
digits, `.`, `_`, `-`, `+` and `@`; actors compare exactly. In an organisation's vault, a person's actor names the member
as the organisation knows them (`human:anna.kovacs`); the format gives the name no other meaning. `author` names who
wrote a record.

An actor is **attribution, not authentication**: anyone who can write the vault can write any actor's name. A node's
access tokens and a hosted service's accounts authenticate a caller there, which then writes the actor the caller is
([Core r18 §3](../engine/core-r18.md)); to every other copy that name is still attribution. A Git commit's author is
attribution in the same sense ([Hosts §3](pkf-0.18-hosts.md)).

### 10.2 Generated records

**Generated records carry their provenance.** A record written by a module carries `generated_by:
<module>@<version>` and `derived_from: [...]`, the records the module read to produce it. Each `derived_from` item is
the source's id when the source has one, otherwise the verified root-anchored path link of
[Files §9](pkf-0.18-files.md): a module run never mints ids in its sources to record provenance. These keys are
written by the engine that applies the module's change, never by the module
([Core r18 §10](../engine/core-r18.md)). A generated record without `derived_from` cannot be traced, and engines treat it
as derived from everything its module could read.

### 10.3 The PROV model

Provenance in PKF uses the terms of W3C *PROV-O* (Recommendation, 30 Apr 2013):

| PROV | In PKF |
|---|---|
| Entity | A record, an original, a part (record plus selector), a derived output; identified by its ref and its raw hash or tree hash |
| Activity | One run of an operation: a derivation (§10.4), an import, an accepted proposal |
| Agent | An actor (§10.1); a module, named by id, version and artifact digest; a provider and model |
| `used` | The activity's inputs, with the selector of the part used |
| `wasGeneratedBy` | `generated_by`, and an artifact's `activity` |
| `wasDerivedFrom` | `derived_from` |
| `wasAssociatedWith`, `wasAttributedTo` | The actor and module of the activity; the record's `author` |
| `startedAtTime`, `endedAtTime` | The activity's times |

Provenance has three forms, from most concise to most complete; a record uses the smallest that holds what must be
kept:
1. **keys** on the record: `generated_by`, `derived_from` (§10.2);
2. **a `pk-derived` fence** on a derived section: the concise in-body form, defined by the `media` convention
   ([Conventions §5](pkf-0.18-conventions.md)), whose keys map to the derivation record of §10.4;
3. **a provenance artifact**, linked by the record's `provenance` key (§10.5).

### 10.4 Derivation records

A durable derivation (an output a person keeps: a transcript, a summary, an extracted table, a generated note) records:

| Field | Value |
|---|---|
| `inputs` | Each input's ref, its raw hash or tree hash at the time, its interpretation digest (§4.7) and the selector of the part used (§8.2) |
| `operation` | The operation's namespaced id and version, and the interface it was bound through |
| `module` | The producing module's id, version and artifact digest; `null` for a built-in step |
| `recipe` | The recipe's id, version and step, or `null` |
| `parameters` | The normalised parameters (numbers as strings) |
| `provider` | The provider fingerprint ([Runtime §7](../engine/runtime-1.md)), or `null` |
| `key` | The derivation key (§4.8) |
| `output` | The output's ref (record, section or part) and its digest |
| `at` | The time of the run (RFC 3339, UTC) |
| `actor` | Who ran it or asked for it (§10.1) |
| `review` | `unreviewed`, `accepted` or `rejected`, with the actor and time of the decision |

**Provenance never holds** a private absolute path, a credential, a token, an account secret or a provider's request
body. Inputs outside the vault are named by a root reference or by digest only; a provider by its name and model, never
its endpoint credentials.

**Privacy follows derivation.** A summary, a vector, a thumbnail or a citation can disclose its source, so whatever
policy applies to an input applies to the outputs derived from it ([Policy §5](../engine/policy-1.md)); `derived_from`
and the derivation record are how a policy finds them.

### 10.5 Provenance artifacts

A record whose provenance does not fit its keys or a fence (several inputs, a long parameter set, a chain of
activities, an imported Web Annotation's extra members) links a **provenance artifact** with `provenance`:

```yaml
provenance: "[[/Research/Transcripts/Interview 3.prov.json]]"
```

The artifact is a PKF JSON file ([Files App. C7](pkf-0.18-files.md)) named `<name>.prov.json`, conventionally beside the
record, of the format **`pkf-prov/1`**:

| Member | Value |
|---|---|
| `format` | `"pkf-prov/1"` |
| `entity` | The record it describes: `ref` (path, and id where present) and `digest` at the time of writing |
| `activities` | A list of derivation records (§10.4), each with an `id` (its derivation key, or a uid for a non-derivation activity) and `informed_by` (the ids of activities whose outputs it used: PROV `wasInformedBy`) |
| `agents` | The actors and modules named in `activities`, each `{id, kind: "actor" | "module" | "provider", …}` |
| `extra` | Members an importer kept from another format, unchanged |

- An artifact linked by `provenance` is an **attachment** of its record: never a record of its own, never a transient
  asset record (§5.4). One not linked from any record is an ordinary asset.
- Artifacts are written once per derivation and replaced only by a checked whole-file write of the engine that applies
  the next derivation. A person's review decision is written into the record (`review` in the fence, or a property the
  type declares), not only in the artifact.
- An artifact that is not valid `pkf-prov/1` is **`provenance-invalid`**: kept, reported, and the record treated as
  untraced.

## 11. Portable semantic state

### 11.1 What lives under `plainkeep/`

Some state is neither a note nor operational: it is what the vault has decided about meaning and identity, and it must
survive every transfer, take-out and restore, or the copy that receives the vault decides differently. That state
(class `portable-semantic`, [Module SDK §7](../engine/module-sdk-1.md)) lives in ordinary files under `plainkeep/`
([Files §3](pkf-0.18-files.md)), so it travels as entries at every adoption level:

| Home | What | Format | Owner |
|---|---|---|---|
| `plainkeep/vault.md` | The manifest | A note | [Files §4](pkf-0.18-files.md) |
| `plainkeep/types/`, `plainkeep/types/versions/` | Type notes; snapshots of earlier versions | Notes; `.type.snapshot` | [Types §§3, 9](pkf-0.18-types.md) |
| `plainkeep/contracts/`, `plainkeep/bindings/`, `plainkeep/packs/` | Contracts, bindings, the pack lock, pack baselines, migration records | PKF JSON and baselines | [Contracts §§2–3, 7](pkf-0.18-contracts.md) |
| `plainkeep/views/` | Saved views | `*.view.json` | [Query §7](pkf-0.18-query.md) |
| `plainkeep/identity/tombstones/` | Deleted external ids | `pkf-identity/1` | §11.3 |
| `plainkeep/identity/resolutions/` | Resolved id contests | `pkf-identity/1` | §11.4 |
| `plainkeep/proposals/` | Proposals and their outcomes | Notes | [Operations §6](pkf-0.18-operations.md) |
| `plainkeep/modules/<name>.md` | Module requests | Notes | §11.5 |
| `plainkeep/log/`, `plainkeep/members/` | The feature log and its members | Replication's | [Replication §2](pkf-0.18-replication.md) |

Manual collections, membership records, annotations, catalog records, dataset schemas and provenance artifacts are also
portable semantic state, but they are records or attachments in the person's folders, not under `plainkeep/`.

### 11.2 Writing it so copies merge

Two copies of a vault that each record a fact must, when their files are combined by a carrier, Git or a transfer,
reach the same conclusion without a coordinator. Every file of this section is therefore written by the
**one-file-per-event rule**:
- each event (a deletion, a resolution, a retirement) is **one new file**, named by a unique id, written once and never
  rewritten;
- readers read the folder as a **union** of its files; the order of events, where it matters, comes from their
  contents, never from file times;
- files are written in the canonical form of [Files App. C7](pkf-0.18-files.md), so two writers that record the same
  fact write the same bytes;
- a file that fails its format is kept and reported (`identity-file-invalid`, or `json-file-invalid` when it is not
  JSON at all), and ignored for decisions; a decision that depended on it is held;
- removing such files is an explicit, previewed, checked operation, never a side effect.

**Uids.** An event's uid is `pk_` and 20 lowercase base32 characters, random, in the form of an id (§4.3); it identifies
the event, never a record.

### 11.3 Tombstones

A **tombstone** records that a record carrying an external id was deliberately deleted, so a re-import does not
resurrect it (§4.5). It is written in the same plan as the delete.

**Path.** `plainkeep/identity/tombstones/<k>-<uid>.json`, where `<k>` is the lowercase base32 (RFC 4648, no padding) of
the SHA-256 of the canonical external id's UTF-8 bytes (§4.5), and `<uid>` the event's uid. A reader finds every event
for one external id by the prefix `<k>-`.

**Content** (`pkf-identity/1`):

| Member | Value |
|---|---|
| `format` | `"pkf-identity/1"` |
| `kind` | `"tombstone"` |
| `uid` | The event's uid |
| `external_id` | The canonical external id |
| `record_id` | The deleted record's id, or `null` |
| `path` | The record's last vault-relative path |
| `raw_hash` | The record's last raw hash |
| `deleted_at` | RFC 3339 UTC |
| `deleted_by` | The actor (§10.1) |
| `operation` | The id of the operation or plan that deleted it |

A record with several external ids leaves one tombstone per external id.

**Retiring.** Importing a tombstoned object anyway writes a **retirement** event at
`plainkeep/identity/tombstones/<k>-<uid>.json` with `kind: "retirement"`, `external_id`, `retires` (the uids of the
tombstones it retires, sorted), `retired_at`, `retired_by` and `operation`, in the same plan as the create. An external
id is **tombstoned** when the folder holds a tombstone for it that no retirement names. A tombstone written later (a
second deletion) is a new event and needs its own retirement. Compacting the folder (removing tombstones together with
the retirements that name them) is a previewed operation.

### 11.4 Identity resolutions

An identity resolution (§4.4) is written at `plainkeep/identity/resolutions/<uid>.json` (`pkf-identity/1`), in the same
plan as the header edits it explains:

| Member | Value |
|---|---|
| `format`, `kind`, `uid` | `"pkf-identity/1"`, `"resolution"`, the event's uid |
| `contested_id` | The id that was contested |
| `candidates` | Each file the person examined, sorted by path: `path`, `header_id`, `raw_hash_before`, `raw_hash_after`, `outcome` (`keeper` or `new-id`) and `new_id` (or `null`) |
| `resolved_at`, `resolved_by`, `operation` | When, by which actor, in which plan |

A copy that receives the resolution and the edited headers reaches the same conclusion from the files alone. A copy
that receives the resolution but not yet the matching headers holds references to the contested id until the headers
match the `raw_hash_after` values; it never rewrites a header because of a resolution file.

### 11.5 Module requests

`plainkeep/modules/<name>.md` records what the vault asks a module to be allowed: the module, a version range, the
artifact's SHA-256 and the capabilities. Requests from different copies combine with **deny on conflict**, and a
removal is a revocation. A request **grants nothing by itself**: each device or service decides, and checks a grant
**when the call runs**, bound to the provider's local configuration ([Core r18 §6](../engine/core-r18.md)). Each device
remembers every revocation it has seen outside the vault, so restoring an old request file together with an old grant
database cannot bring a revoked grant back. With a feature log, revocations are also operations in the log
([Replication §2](pkf-0.18-replication.md)). The request's fields are [Module SDK §8](../engine/module-sdk-1.md)'s.

### 11.6 What stays outside the vault

These are never written under `plainkeep/` or anywhere in the vault ([Core r18 §3](../engine/core-r18.md),
[Module SDK §7](../engine/module-sdk-1.md)):
- **receipts and acknowledgements** of operations and effects, plan journals, outboxes (`operational-recovery`);
- **leases**, job checkpoints, connector cursors, scheduler state;
- **replica state**: bases, change records, carrier observations ([Replication §2](pkf-0.18-replication.md));
- **caches and indexes**: decoded rows, the link graph, full text, embeddings, thumbnails (`rebuildable`);
- **grants, credentials, tokens, key material** and revocation memory (`authority-secret`).

A take-out carries `portable-data` and `portable-semantic` state. Operational state travels only in a separate recovery
package on request ([Transfer §8](pkf-0.18-transfer.md)). **History thinning** that loses attribution (squashing commits,
pruning old versions) marks the affected interval of an export **incomplete**, with what was lost
([Transfer §8](pkf-0.18-transfer.md)); it never rewrites actors in the files.

## 12. Claims and diagnostics

### 12.1 Claims

| Claim | An implementation that makes it |
|---|---|
| **`records-read`** | Claims `files-read`, and: finds each record's representation (§3.3) and reports mismatches; reads `document` and `asset-record` records, serves transient asset records (§5.4) and computes their properties identically; reads ids, contests, external ids (scoped and unscoped) and derived ids (§4), and computes the interpretation digest (§4.7); recognises bundles by all three rules where their features are enabled, computes the bundle inventory, tree hash and bundle digest, and applies bundle targeting (§6); reads datasets with exact decimals and row references, or reports `representation-unsupported` (§7); parses selectors and computes selector states (§8); computes collection members (§9); reads actors, provenance keys and provenance artifacts (§10); reads the files of §11 as unions; reports every diagnostic of §12.3 it can observe |
| **`records-write`** | Claims `records-read` and `files-write`, and: mints ids only as §4.3 allows, derives external and period ids by §§4.5–4.6, never mints an id in a move, transfer or import of existing files; materialises asset records only on the triggers of §5.5, bulk only after a preview; writes tombstones, retirements and resolutions by §11 in the same plan as their edits; writes annotations (§8.4), collections and membership records (§9) and provenance keys and artifacts (§10); never writes an original on behalf of an asset-record operation; **never writes a bundle or a dataset** (§§6.9, 7.10) |

Each claim is made with **profiles** ([Conformance §§2, 6](pkf-0.18-conformance.md)): the representations read or
written (`representation:document`, `representation:asset-record`, `representation:bundle`, `representation:dataset`,
`representation:dataset-row`) and the conventions implemented (`convention:media@0.18`). `bundle` and `dataset` are
profiles of `records-read` only: their writing is not claimable in 0.18, and `representation:dataset-row` is
experimental. The runner calls `records.read`, `records.bundle-inventory` and `records.selector-resolve`
([Conformance §5](pkf-0.18-conformance.md)), whose results are the record view of §2.4, the bundle inventory of §6.6
and a selector state of §8.3 with the resolved position. A claim names its limits as `{id, value}` objects (`{"id": "native-layouts", "value": []}`); a claim without runner evidence is a statement of intent ([Conformance §6](pkf-0.18-conformance.md)).

### 12.2 Vectors

The vectors live in the kit's `vectors/records/` ([Conformance §4](pkf-0.18-conformance.md)). Every set is new in 0.18
and **`staged`** unless it names a prototype source.

| Vector set | Checks |
|---|---|
| Identity | Ids and external ids through a storage round trip; contests and resolutions; derived ids (`pkf-external-id/1`, scoped and unscoped claims, byte-equal to 0.17's for unscoped claims; source `proto/review7/props/` ids); tombstones and retirements as unions |
| Interpretation digest and derivation key | Canonical JSON bytes and hashes for fixed inputs; a hint-only type-note edit leaves the digest unchanged; a binding change changes it |
| Representations | The precedence of §3.3 on every combination; `representation-mismatch`; activation gating |
| Asset records | Transient records for a fixed inventory and the pinned media-type table; materialisation triggers; arrangements; `asset-record-file-missing`, `asset-record-duplicate` |
| Bundles | Recognition by declaration, descriptor and native layout (eligibility: forbidden, competing, nested, pending); member targeting; the inventory, tree hash and bundle digest; undeclared resources |
| Datasets | Dialects, exact decimals (including values that a double would round), JSONL integer bounds, keys and duplicates, row references |
| Selectors | The text form, each media type, code-point counting with astral characters, every selector state |
| Collections | The union and order of §9.5 |
| Scale (R242) | A real 10,000-image collection (M1); CSV and JSONL at 10^4, 10^5, 10^6 rows (M1–M2) |

### 12.3 Diagnostics

Records owns these codes ([Conformance §7](pkf-0.18-conformance.md)). Effects as in [Files §14](pkf-0.18-files.md):
`hold`, `refuse`, `report`.

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `representation-unsupported` | warning | refuse | The vault uses a representation this implementation does not read; semantic edits of the affected records are refused (§3.4, [Files §13](pkf-0.18-files.md)) |
| `representation-read-only` | warning | hold | A semantic edit of a representation no implementation writes in 0.18 (`bundle`, `dataset`), or one the writer does not recognise; offered as a proposal (§3.4) |
| `representation-mismatch` | warning | report | A note's `representation` disagrees with what §3.3 finds; read as what it is (§3.3) |
| `representation-unknown` | warning | report | A `representation` value Records does not define; kept (§3.3) |
| `id-malformed` | warning | report | An `id` of the wrong form in an active namespace; the record has no id (§4.3) |
| `id-contested` | error | hold | Two observed files carry one id; references to it are held until resolved (§4.4) |
| `external-id-overlap` | warning | report | Two records carry the same canonical external id (§4.5) |
| `bad-external-id` | warning | report | An `external_ids` item does not follow the grammar (§4.5) |
| `external-id-unscoped` | warning | hold | A scoped import matches an existing unscoped external id; held until a person confirms the match (§4.5) |
| `external-id-tombstoned` | warning | hold | A create for an external id that has an unretired tombstone (§§4.5, 11.3) |
| `claim-required` | error | refuse | A create with `external_ids`, no claim and no explicit id (§4.5) |
| `bad-vault-id` | error | refuse | A derived id was requested with an empty or malformed vault id (§4.5) |
| `asset-record-file-invalid` | warning | report | A `file` value that is not one file reference; the note is a `document` (§5.2) |
| `asset-record-file-missing` | warning | report | An asset record's `file` does not resolve; suggestions only by raw hash (§5.6) |
| `asset-record-duplicate` | warning | hold | Two asset records for one original; writes through a contract are held (§5.7) |
| `bundle-read-only` | warning | hold | A move, rename, delete or edit of a bundle or its member; it is offered as a proposal (§6.9) |
| `bundle-forbidden` | warning | report | A qualifying folder may not be a bundle (root, configuration, dot folder, templates, ignored; or `main-not-child`) (§§6.2, 6.4) |
| `bundle-competing` | error | hold | Two recognitions of one folder disagree on the main document; no bundle until resolved (§6.2) |
| `bundle-nested` | warning | report | A qualifying folder inside a bundle; it is a member (§6.2) |
| `bundle-pending` | warning | hold | A bundle that arrived awaits a person's confirmation; actions on its members are held (§6.3) |
| `bundle-member-id` | warning | report | An `id` in a member's header; it is not a record id (§6.3) |
| `bundle-symlink` | warning | report | A symbolic link inside a bundle (§6.6) |
| `bundle-incomplete` | warning | hold | A placeholder or unreadable entry; the inventory is incomplete, install and projection are held (§6.6) |
| `bundle-foreign-entry` | warning | report | An ignored descendant, reparse point or mount point inside a bundle (§6.6) |
| `bundle-unrepresentable` | warning | report | An entry name `pkf-tree/2` cannot encode (§6.6) |
| `bundle-resource-undeclared` | warning | hold | A needed dot entry that no descriptor declares; install and projection are held (§6.6) |
| `bundle-catalog-duplicate` | warning | hold | Two catalog records link one bundle; writes through a contract are held (§6.10) |
| `dataset-schema-invalid` | error | report | A missing or invalid `schema.json`, or a table glob that leaves the schema's folder; the dataset is unavailable (§7.3) |
| `dataset-value-invalid` | warning | report | A cell or JSONL line that does not parse; the cell is null or the line unread (§§7.4, 7.6) |
| `dataset-key-duplicate` | warning | report | Two rows share a primary key; neither is durably referenceable (§7.6) |
| `dataset-row-unkeyed` | warning | refuse | A durable reference to a row without a unique key (§7.7) |
| `dataset-version-mismatch` | info | report | The descriptor's `dataset_version` differs from the schema's `version` (§7.2) |
| `dataset-shard-oversize` | warning | report | A data file larger than `maxShardBytes`; a reader may refuse to project it (§7.8) |
| `selector-invalid` | warning | report | A selector that does not parse or does not fit its target (§8.2) |
| `annotation-invalid` | warning | report | `annotates` is not one link; the note is a `document` (§8.4) |
| `collection-duplicate` | warning | report | A target listed twice in `items` (§9.1) |
| `item-type` | warning | report | An item whose type is outside the collection type's `item_types` (§9.1) |
| `provenance-invalid` | warning | report | A provenance artifact that is not valid `pkf-prov/1`; the record is untraced (§10.5) |
| `identity-file-invalid` | warning | hold | A file under `plainkeep/identity/` that is not valid `pkf-identity/1`; decisions that depend on it are held (§11.2) |

**Result vocabulary**, not diagnostics: the selector states `current`, `moved`, `changed`, `ambiguous`, `unavailable`
(§8.3); the bundle inventory's `incomplete` reasons (§6.6); the recognitions `declaration`, `descriptor`, `layout:<feature>`.

Codes other parts own that Records refers to: `relation-unresolved`, `type-invalid` (Types); `skill-invalid`,
`skill-field-invalid`, `skill-key-foreign`, `skill-projection-incomplete` (Hosts); `membership-duplicated`,
`promoted-value-differs`, `derived-edited` (Conventions); `json-file-invalid`, `feature-unsupported` (Files).

## 13. Changes from 0.17

Records is new in 0.18. Its rules come from four places; a rule that moved keeps its meaning unless an item below says
otherwise.

### Changed (moved here)
- Identity, ids, contested ids, external and derived ids, the ingestion order and the id-minting rule, from Files 0.17
  §12 and App. C5; their codes `id-malformed`, `id-contested`, `external-id-overlap`, `claim-required`,
  `bad-external-id`, `bad-vault-id` (R175, R240).
- Actors and generated-record provenance, from Files 0.17 §14.1; organisations, access and privacy, from Files 0.17
  §§14.2–14.3, now §3.7; module requests, from Files 0.17 §14.4, now §11.5 (R177, R240).
- The meaning of `file`, `media_type` and `bytes`, from Files 0.17 §10.1 (R173).
- Bundles, from Types 0.16 §8.1: recognition, eligibility, members, targeting, hashes, activation and arrival, read-only
  writes, and the `bundle-*` codes (R186).
- Collections, from Types 0.16 §8.2: `items`, `item_types`, `collection-duplicate`, `item-type` (R178).
- The writable-bundle entry conditions, from Capabilities 0.17 §4.3, now §6.12 (R186, R191).
- External ids are **namespaced by source account or collection**: `system/scope:local`. Unscoped 0.17 ids stay valid;
  derived ids from unscoped claims are byte-identical to 0.17's (R176).
- Tombstones (Files 0.17 §12, prose only) get a home and a format: `plainkeep/identity/tombstones/`, `pkf-identity/1`,
  one file per event, retirements instead of deletions (R176, R207).
- Identity resolutions get a home and a format: `plainkeep/identity/resolutions/` (R176, R207).

### New
- The three layers and thirteen primitives; no universal schema; the application-facing record, never a file, with
  partial loading (R168, R169, R170).
- Representations `document`, `asset-record`, `bundle`, `dataset`, `dataset-row`, their six definitions, the precedence
  of §3.3, the `representation` key (R171).
- The metadata ownership rule and table; promotion; suggestions kept apart from confirmed values (R172).
- The identity table, the interpretation digest `pkf-interp/1` and the derivation key `pkf-derivation/1` (R175).
- Asset records: the explicit `file` relation, three arrangements, transient asset records, materialisation on demand
  and in bulk, broken and duplicate records (R159, R173).
- Bundles by portable descriptor (`bundle_main`, `bundle_profile`, `bundle_resources`) and by native layout
  (`agent-skills`); the bundle inventory `pkf-bundle-inventory/1` and bundle digest; declared resources; catalog records;
  store, inspect, install and execute as four authorisations (R186, R190).
- Read-only datasets: the descriptor, `schema.json` (`pkf-dataset/1`, CSVW concepts, no CSVW conformance claim), exact
  decimals, CSV and JSONL tables, key and position row references (R160, R174).
- Parts, the selector text form, selector states and annotation records on the Web Annotation model (R170, R223).
- Dynamic collections over a saved view; annotated membership records; the member union (R178).
- The PROV model, derivation records and provenance artifacts `pkf-prov/1` (R177).
- Portable semantic state under `plainkeep/`, the one-file-per-event rule, and what stays outside the vault (R176, R207).
- Claims `records-read` and `records-write` (R167).
- Codes: `representation-unsupported`, `representation-read-only`, `representation-mismatch`,
  `representation-unknown`, `external-id-unscoped`, `external-id-tombstoned`, `asset-record-file-invalid`,
  `asset-record-file-missing`, `asset-record-duplicate`, `bundle-read-only` (0.16's proposal reason, now a code),
  `bundle-resource-undeclared`, `bundle-catalog-duplicate`, the six `dataset-*` codes, `selector-invalid`,
  `annotation-invalid`, `provenance-invalid`, `identity-file-invalid`.

### Removed
- The `records` capability (Capabilities 0.17 §3) and its candidate, sharded RFC 8785 JSONL with SQLite as an index:
  dense data is the read-only `dataset` representation; RFC 8785 is not used for exact numbers. What carries forward from
  0.15's retired tables: SQLite as an index only, exact decimals never through a binary float, no transitions (R160,
  R174).
- The writable-bundles capability as a manifest name (Capabilities 0.17 §4); its entry conditions remain (R191).
- `tombstone-reappeared` is retired and never reused; a re-import that meets a tombstone is `external-id-tombstoned`.
