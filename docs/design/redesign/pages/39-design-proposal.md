---
doc: page-39d
title: "Page 39 · Design proposal for PKF 0.18 and Core r18 (Astra)"
kind: proposal
status: record
folded_into: [pkf-0.18, core-r18]
date: 2026-12-13
page: 39
---
# Page 39 · Design proposal for PKF 0.18 and Core r18 (Astra)

**Status:** record, adopted by the [Page 39 decisions](39-review-response.md) · **Date:** 13 Dec 2026

**See also:** [Page 39 · Reviews](39-advisor-review.md) · [Page 39 · Decisions](39-review-response.md) · [PKF 0.17](../spec/pkf-0.17.md) · [Core r17](../engine/core-r17.md)

After reading the two round-13 reviews, the owner decided to follow Astra's recommendations and asked for one more
step first: the same Codex `gpt-6.3-astra` session (xhigh reasoning, read-only) was resumed with the owner's message
quoted exactly, and asked for a design proposal rather than a review. Its answer is verbatim below; the request is
after it. Astra checked public sources (Agent Skills, Eagle, Zotero, Raindrop, mdbase, Cloudflare D1/R2/Durable
Objects limits, Automerge reports) and said what it could not verify. Nothing was run in this step.

## The proposal

I would keep the conclusions of round 13b, including the scores and the correctness findings. Further investigation has strengthened my view that the storage model is fundamentally right.

I would make one substantial addition to those recommendations. **The missing abstraction between the universal format and independently developed applications is a versioned data contract.** This deserves as much design attention as storage and collaboration.

The opportunity is considerably larger than building a personal knowledge-management application. Plainkeep could become the common data and application infrastructure on which people build personal software.

For the references below, paths are relative to `docs/design/redesign/`. F, T, Q, O, S, C and H refer to the current Files, Types, Query, Operations, Storage, Capabilities and Hosts specifications. T is `spec/pkf-0.16-types.md`. R refers to `engine/core-r17.md`.

All proposed names and interfaces below are design proposals, not existing implementations.

---

## 1. The thesis

### 1.1 What plainkeep should be

**[rewrite]** Replace the opening definition in `spec/pkf-0.17.md` §§1–3 and R §§1–2.

> Plainkeep is an open system for storing, understanding, processing and sharing personal and organizational information.
>
> A vault is an independently usable collection of documents and files. Its records may be described by locally owned schemas and understood by applications through shared contracts.
>
> The same vault can be used directly in ordinary editors, embedded into an application, operated by agents, synchronized across devices or hosted by a service.
>
> Every application may add capabilities. The owner retains the underlying information and the ability to use it independently.

There are four products here, each useful on its own.

| Product | What it provides | Intended users |
|---|---|---|
| **PKF** | An open, independently implementable format | Anyone with files, application developers, archivists |
| **PKF Kit** | Specifications, schemas, fixtures, validators, reference tools and starter packs | Implementers, Git repositories, agents |
| **Plainkeep Core** | An embeddable engine for safely operating a vault | Application, automation and service developers |
| **Plainkeep applications and modules** | Specific experiences, integrations and workflows | People, teams, organizations |

Plainkeep's own CLI, desktop app, node and cloud service should be excellent distributions of this infrastructure. Other applications should be able to adopt individual parts without adopting plainkeep's product experience.

### 1.2 The eight invariants

**[new]** Put these on the first page of the suite. Every future design decision should be evaluated against them.

| Invariant | Consequence |
|---|---|
| **1. The owner can leave.** | A published vault can be recovered as independently readable files, with exact bytes and an explicit inventory. |
| **2. Ordinary files remain ordinary.** | Opening a folder requires no enrollment, identifiers, migrations or background writes. |
| **3. Every fact has one authoritative representation.** | The same property cannot be independently authoritative in Markdown, an SQL row and a plugin database. |
| **4. Meaning is optional and composable.** | Schema, conventions and application contracts add interpretation progressively. |
| **5. Identity, location and content are distinct.** | Renaming, moving and editing do not inherently create a different entity. Identical bytes do not imply identical identity. |
| **6. Every mutation crosses a checked boundary.** | Modules and agents request changes. The engine verifies authority, assumptions and intended effects. |
| **7. Uncertainty preserves information.** | Conflicting edits, unknown outcomes and unsupported representations survive for resolution. |
| **8. Removing software leaves the user's information useful.** | A missing module may remove an experience, computation or automation. Its removal cannot make the owner's durable information disappear. |

The eighth invariant is especially important. It distinguishes a genuinely extensible system from a plugin platform whose plugins gradually acquire control of the data.

### 1.3 What stays and what breaks

| Keep | Change |
|---|---|
| Ordinary folders, Markdown, YAML, links, exact bytes | Generalize records beyond an equivalence with individual `.md` files |
| Optional activation and identity | Introduce explicit portable semantic state and application contracts |
| Flat type notes and JSON Schema projection | Separate a local type from the shared interface it implements |
| Raw, content and tree hashes | Add interpretation and publication identities |
| Database-held note bytes and bucket assets | Separate the logical store protocol from individual physical schemas |
| Checked Operations, proposals and receipts | Make capability and effect boundaries explicit |
| Rebuildable indexes | Give projections versioned public interfaces |
| Automerge for collaborative editing | Isolate collaborative working state from file replication |
| First-party modules | Design the public module interface now and qualify third-party execution separately |

**[cut]** Do not pursue a universal schema containing every property needed by every domain. It would become a poorly governed ontology, an API compatibility burden and an obstacle to applications that need their own vocabulary.

The universal part should be the primitives and the rules for composing them.

---

## 2. The universal data model

### 2.1 Separate physical, semantic and application structures

**[rewrite]** F §§2, 5, 10–12, T §§3–10, C §3, R §4.3.

The current model defines a record as a Markdown note with an active type or identity. That is sufficient for the first applications, but unnecessarily ties the semantic model to its most common representation.

I would define three layers.

```text
Physical inventory
    Directory · File · Exact bytes · Path · Mode · Digest
                           │
                    interpreted by
                           ▼
Semantic records
    Identity · Type · Properties · Body · Relations
    Attachments · Parts · Provenance · Revision
                           │
                      exposed as
                           ▼
Application contracts
    Task · Contact · Asset · Bookmark · Skill
    Source · Memory · Transaction · Collection
```

The physical inventory is the portability boundary. The semantic model is the common application-facing representation. Contracts describe which parts of that model a particular application understands.

An application working with a task should not need to know whether the underlying type is named `task`, `todo`, `issue` or `follow-up`.

#### The minimal primitives

**[new]**

| Primitive | Meaning |
|---|---|
| **Entry** | A physical directory or file in a logical inventory |
| **Blob** | Immutable bytes identified by digest and length |
| **Record** | An independently addressable unit of meaning |
| **Property** | A named persisted value with an optional declared datatype |
| **Body** | An optional document payload, ordinarily Markdown |
| **Reference** | A link to an entry, record, part, external resource or supported selector |
| **Relation** | A typed reference with declared semantics |
| **Part** | An addressable portion of a record or asset |
| **Attachment** | An associated file, optionally captured, sealed or versioned |
| **Collection** | Explicit membership and optional ordering |
| **View** | A saved query and optional presentation description |
| **Revision** | Evidence identifying a particular state |
| **Derivation** | A recorded relationship between inputs, a computation and its outputs |

Everything else should be expressed using these primitives unless a demonstrated workload proves that another primitive is necessary.

#### An application-facing record

**[new]** Conceptual API shape, never a compulsory JSON file in the vault.

```typescript
interface Record {
  ref: RecordRef
  revision: Revision
  representation: Representation

  type?: TypeRef
  properties: PropertyMap
  body?: ContentRef

  relations: Relation[]
  attachments: Attachment[]
  parts: PartRef[]

  contracts: ContractBinding[]
  provenance?: ProvenanceRef
  diagnostics: Diagnostic[]
}
```

The engine should support partial loading. A gallery querying 10,000 images should not instantiate 10,000 Markdown bodies, read all 10,000 originals or load their extraction history.

`RecordRef` should support an optional durable identity and a current representation-specific locator. Its use must distinguish a durable reference from a transient query result.

A bare Markdown file can be returned through this interface without receiving an ID, type or additional header.

### 2.2 One record model, several representations

**[restructure]** F §5, T §8, C §§3–4.

Define a small registry of representation profiles.

| Representation | Authoritative content | Typical use | 0.18 status |
|---|---|---|---|
| `document` | One Markdown file | Notes, tasks, contacts, prompts, bookmarks | Stable target |
| `asset-record` | Markdown description plus referenced original | Images, video, audio, PDF, design assets | Stable target |
| `bundle` | A designated main document and a verified folder inventory | Agent skills, portable projects, compound documents | Reading and projection first |
| `dataset` | A descriptor plus a specified external data file | CSV ledgers, generated datasets, research measurements | Reading first |
| `dataset-row` | A stable row inside a qualified dataset | Transactions, observations, large imports | Experimental |

Representation answers how the record is encoded. Type answers what it means.

A `source` type could be represented by a bookmark document, a PDF asset record, a video asset record or an article with a captured HTML original. A consuming application should discover the capabilities of each representation.

**[cut]** Do not introduce a generic rule that allows any module to define authoritative bytes anywhere it likes. A representation must specify extraction, round-trip behaviour, identity, conflicts, indexing and independent recovery before an implementation can make a write claim.

### 2.3 Where metadata lives

**[rewrite]** S §§2, 5.2, 5.11, F §10, `spec/pkf-0.17-conventions.md` §5.

I would establish a clear ownership rule.

> Information that the owner expects to retain, edit, share or recover independently must have a documented portable representation. Physical storage may place those bytes in a database or object store. Derived indexes and operational state have separate contracts.

| Information | Authoritative representation |
|---|---|
| Human-authored title, description, tags, rating, notes | Markdown record or explicit metadata sidecar |
| Original image, PDF, video or recording | Original file |
| User annotations and corrections | Portable record, body section or annotation document |
| Original capture metadata the owner wants preserved | Portable properties or a captured source artifact |
| Automatically detected dimensions, duration, codec and EXIF | Rebuildable index unless explicitly promoted |
| Thumbnail, waveform, preview and embeddings | Derived cache |
| OCR or transcript | Derived cache initially, portable derived document when retained or edited |
| Model-generated classifications | Suggested or derived values, separate from user-confirmed properties |
| Service leases, pending jobs and synchronization cursors | Operational database |
| Credentials, authentication and effective grants | Device or service policy outside the vault |

There should never be two independently editable authoritative copies of the same rating, tag set or caption.

#### Example A — a wiki note

```markdown
---
type: note
kind: concept
tags: [design, typography]
sources:
  - "[[Sources/Bringhurst]]"
---

# Typographic rhythm

...
```

One ordinary note. No sidecar, database requirement or automatic ID.

#### Example B — an asset record

```text
Design/
  Editorial/
    Swiss poster 1964.jpg
    Swiss poster 1964.jpg.md
```

```markdown
---
type: asset
kind: image
file: "[[Design/Editorial/Swiss poster 1964.jpg]]"
media_type: image/jpeg
rating: 5
tags: [poster, swiss, typography]
source_url: https://example.org/archive/poster
---

The relationship between the headline and the photograph
is worth revisiting for the exhibition identity.
```

The image is the original. The Markdown file is the record containing the owner's knowledge about it.

`file_sha256` can be added when the captured-original convention is active. A user-editable working image needs an explicit versioning or replacement policy.

#### Example C — a collection of 10,000 images

I would support three arrangements.

| Arrangement | Best for |
|---|---|
| Adjacent Markdown records | A collection intended to be browsed and maintained directly in a file manager |
| Separate `Catalog/` and `Originals/` folders | A large gallery with a clean separation between descriptions and media |
| Imported originals with metadata created on demand | An existing directory containing thousands of images with little human annotation |

For the third arrangement:

1. Index every eligible asset without modifying it.
2. Expose a temporary asset record derived from its path and bytes.
3. Create a portable record when the user first adds durable metadata, annotations, collection membership requiring identity or a durable reference.
4. Keep untouched images as ordinary files.

A gallery can therefore be useful without generating 10,000 Markdown files on opening day. If the owner subsequently annotates every image, 10,000 portable records are reasonable.

The UI should hide the distinction during ordinary use.

**[new]** An asset record's `file` relationship is explicit. Filename adjacency is a creation convention and discovery hint. Moving the original or the record independently must not silently associate it with a different file of the same name.

### 2.4 Dense data needs a deliberate exception

**[restructure]** C §3, decision R131 in `pages/34-review-response.md`.

A bank transaction, time-series sample or imported event need not become an independently editable Markdown document.

I would bring forward a **read-only dataset profile** while keeping general writable dense records experimental.

```text
Finance/
  Transactions.md
  Transactions/
    2026-01.csv
    2026-02.csv
    2026-03.csv
    schema.json
```

`Transactions.md` is an ordinary dataset descriptor. The CSV files are authoritative data. `schema.json` declares the column grammar, exact decimal conventions, identifiers and references.

A database projection can expose the rows to queries, applications and modules. A user can still work with the original CSV in ordinary tools.

Borrow the schema, dialect, primary-key and foreign-key concepts from [W3C CSV on the Web](https://www.w3.org/TR/tabular-metadata/).

For generated or append-oriented data, qualified JSONL is another reasonable representation. Require deterministic keys, explicit schema versions and bounded shards. The current C §3 proposal's use of RFC 8785 needs care because JSON canonicalization assumes double-precision numbers. Preserve exact amounts and other high-precision quantities using declared decimal strings or an exact representation. [RFC 8785 §3.1](https://www.rfc-editor.org/rfc/rfc8785.html#section-3.1).

**Do not generalize dense records into independently mutable SQL tables yet.** First measure actual workloads at 10,000, 100,000 and one million rows. Include manual editing, import, full rebuild, concurrent changes and archive recovery.

A row without a stable key can be queried but cannot safely receive a durable reference based only on its current position.

### 2.5 Types, contracts and packs

This is the most important addition beyond round 13b.

#### Local types

**[edit]** Keep T §§3–6, including flat properties, semantic explanations in the type note's body, defaults, inverses and JSON Schema projection.

Add an explicit type-definition version and contract binding references.

```yaml
---
type: type
name: reference
version: 2
folder: References
properties:
  - "source_url: url"
  - "saved: datetime"
  - "rating: number"
  - "related: links(any)"
required:
  - source_url
implements:
  - reference-bookmark
---
```

`version` describes the local schema version. An installed pack's version is independent. A record requiring migration must have an unambiguous applicable schema, supplied by a pinned active type definition or an explicit record schema version when multiple versions coexist.

#### Application contracts

**[new]** Bring forward T §10.5, previously deferred by R110.

A contract is a small, versioned interface that describes what another application can rely on. A local type implements it through an explicit field mapping.

```text
plainkeep/
  types/
    reference.type.md
  contracts/
    org.example.bookmark/
      1.0.0.json
  bindings/
    reference-bookmark.json
```

Illustrative binding:

```json
{
  "type": "reference",
  "contract": "org.example.bookmark",
  "version": "1.0.0",
  "fields": {
    "url": "source_url",
    "captured_at": "saved",
    "rating": "rating"
  },
  "body": "description"
}
```

The installed contract artifact is immutable and pinned by digest in the pack lock. It declares its required fields, datatypes, cardinalities and semantic constraints.

A bookmark application can now query all bookmark implementations. A CRM can query contacts implemented by the organization's own `person` or `lead` types.

This is a demonstrated design in [mdbase's contract catalog](https://mdbase.dev/contracts/) and [contract adapter SDK](https://mdbase.dev/sdk/contracts/). I would actively pursue compatibility with that ecosystem.

**Contract rules**

- One local primary type per record.
- Any number of compatible contracts implemented by that type.
- No implicit selection if several local types implement a contract.
- Binding resolution and validation before writing.
- Only uniquely reversible mapped fields are writable through the contract.
- Computed, inferred and lossy fields are read-only.
- No arbitrary executable transformations in the portable binding format.
- Unknown fields survive all contract writes.
- Contract implementation grants no execution or data-access permission.

The last two rules are essential to interoperability.

#### Why contracts matter more than type inheritance

Suppose a single record is simultaneously useful to a bookmark manager, a reading list and an LLM wiki.

```text
Local type: reference
    ├── implements Bookmark
    ├── implements ResearchSource
    └── implements Reviewable
```

Each application gets the information it requires. None governs the storage of the whole record.

This provides much of the flexibility people like in [Tana's supertags](https://outliner.tana.inc/learn/features/supertags), without introducing multiple-inheritance order or conflicting automatic defaults.

**[cut]** General schema inheritance, executable type definitions and arbitrary bidirectional transformations from the first contract specification.

[Ink & Switch's Cambria research](https://www.inkandswitch.com/cambria/) is worth following for future schema evolution. Initially, explicit mappings and reviewed migrations are easier to audit.

#### Vocabulary

**[rewrite]** T §4.4.

The existing rule that every property name must have exactly the same datatype across all types becomes difficult when unrelated developers install packs into the same vault.

Separate:

- **Physical property compatibility**, including the representation Obsidian expects.
- **Type-local constraints**, including valid values and relation targets.
- **Contract-level semantics**, including what a consumer expects.

For example, `status` may be a text-valued property in two types while allowing different status vocabularies. Two types may both have `related` lists while requiring different target contracts.

If an installed pack requires a physically incompatible interpretation of an existing name, offer a local property rename and generate the binding accordingly.

Never silently reinterpret existing content.

#### Packs

**[restructure]** T §10.

A pack is a versioned, passive distribution of related artifacts.

```text
research-pack/
  pack.json
  types/
  contracts/
  bindings/
  templates/
  views/
  examples/
  tests/
  migrations/
```

Keep the existing seed semantics. Installed local types and templates belong to the vault. Retain the baseline, installed digests, exact resolved dependencies and three-way upgrade procedure.

Add:

- Immutable shared contract artifacts.
- Explicit dependencies on other contracts and packs.
- A preview of changes to existing meanings and invalidated records.
- Migration plans with preconditions and rollback evidence.
- A locally editable mapping for vocabulary conflicts.
- An offline package containing every required artifact.

No executable code runs during pack installation.

A pack may recommend modules by capability. Installing a schema must never implicitly install or enable software.

### 2.6 Relations, collections and views

**[restructure]** T §§5.4, 8.2, Q §§2–7.

Keep ordinary outgoing links as the source of relationships. Compute backlinks and inverses.

Introduce three distinct collection forms.

| Form | Stored as | Example |
|---|---|---|
| Manual collection | Ordered `items` links | Selected references for a proposal |
| Dynamic collection | Saved query | Every five-star poster tagged typography |
| Annotated membership | Membership records with a collection, target and metadata | A ranked exhibition list with notes about each selection |

Annotated membership is useful when a relationship has its own meaningful properties. Avoid introducing a universal graph-edge database. The relationship can itself be an ordinary record.

**[new]** A portable saved view should contain a structured Query level-1 expression, order, projection and optional presentation hints. Store the complex query as a referenced JSON artifact or an explicitly defined fenced block in a view note.

Presentation types could include table, cards, gallery, list, board, calendar, timeline and graph.

They are hints. A terminal can show a gallery query as a list.

Preserve `.base` as a native host format and compile supported views into it. Report unsupported predicates and approximation explicitly. [Obsidian Bases](https://help.obsidian.md/bases) already demonstrates the value of keeping data in Markdown while offering database-like interfaces.

**[edit]** Correct the Query defects from round 13b, including empty-folder matching, rank-specific ordering, equal instant handling, exact-number residual ordering and cursor consistency.

### 2.7 Identity, revisions and provenance

**[restructure]** F §§7, 12, 14, S §§3, 5–9.

Use the following identities for different purposes.

| Identity | Answers |
|---|---|
| Path | Where is it now? |
| Vault-scoped record ID | Which logical record is this? |
| Raw SHA-256 | Which exact bytes? |
| Content hash | Which codec-defined content? |
| Tree hash | Which exact inventory? |
| Store generation and sequence | Which publication in this lineage? |
| Interpretation digest | Under which codec, schema, binding and resolver definitions was this understood? |
| Derivation key | Which computation of which inputs produced this output? |

An interpretation digest is especially useful for modules and caches. A type definition can change the meaning of records without changing any record bytes. A projection must detect that change.

Keep optional IDs and assignment on a demonstrated need. Avoid inventing separate IDs for every physical entry.

**[new]** Give portable shared semantic state a defined home.

```text
plainkeep/
  identity/
    tombstones/
    resolutions/
  proposals/
  contracts/
  bindings/
  types/
  views/
```

Use documented, independently readable files. Tombstones and identity resolutions must carry the evidence necessary to avoid resurrecting deleted external records or silently resolving contested identities.

For external IDs, add a namespace for the source account or collection when the upstream identifier is unique only within that account. The same upstream ID in two unrelated accounts must not collide. F §12.4 currently leaves too much of that responsibility implicit.

Operational receipts, replication acknowledgements, store leases and credentials stay outside this semantic inventory.

#### Provenance

**[new]** Adapt the entity, activity and agent concepts from [W3C PROV](https://www.w3.org/TR/prov-o/).

A durable derivation needs:

- Input record references and exact relevant revisions.
- Input byte ranges or selectors where meaningful.
- Producing module, artifact version and digest.
- Provider, model, recipe and configuration fingerprints.
- Output identity and digest.
- Timestamp and actor evidence.
- Review or correction state when applicable.

Store concise provenance alongside portable derived content. Put larger reusable receipts in documented provenance artifacts. Never expose private source paths or credentials through public provenance.

### 2.8 Lessons from comparable products

| Product | Adopt | Avoid |
|---|---|---|
| [Eagle](https://en.eagle.cool/support/article/why-does-eagle-use-a-centralized-library-structure) | Fast gallery index, media previews, rich asset metadata and managed originals | Requiring every application to own a separate proprietary library |
| [Eagle Item API](https://developer.eagle.cool/plugin-api/api/item) | Rich, application-friendly representation of an asset | Depending on undocumented on-disk `metadata.json` mutations as the integration API |
| [mymind](https://mymind.com/how-to-get-the-most-out-of-spaces) | Capture-first experience and automatically maintained searches | Making organizational meaning depend exclusively on a service's inference |
| [Zotero](https://www.zotero.org/support/attaching_files) | Separation of bibliographic records, stored attachments and linked originals | Pretending external references are available on every device |
| [Raindrop](https://developer.raindrop.io/v1/raindrops) | First-class bookmarks, highlights, previews, tags and collections | Requiring a proprietary identifier to understand an exported item |
| [Obsidian Bases](https://help.obsidian.md/bases) | Directly editable Markdown with database-like views | Making a particular host's expression language compulsory |
| [mdbase](https://mdbase.dev/spec/) | Data contracts, field maps, packs, conformance and application discovery | Making a second authoritative set of projected records |
| [Anytype](https://github.com/orgs/anyproto/discussions/177) | Object-oriented user experience and offline work | Requiring Markdown to be reconstructed from a richer proprietary native object representation |
| [Tana](https://outliner.tana.inc/learn/features/supertags) | Adding meaning to ordinary content and displaying it through several views | Unbounded composition of competing schema behaviours |

I checked Eagle's documented library behaviour and APIs, including its acknowledgement of `metadata.json`. I did not establish a stable, complete specification for its internal folder layout. I also could not verify mymind's internal storage or the complete fidelity of Anytype's current export implementation. Those products inform the experience, not a purported compatible disk format.

---

## 3. Folder-shaped records and agent artifacts

### 3.1 Bundles should become a first-class representation

**[rewrite]** T §8.1, C §4, R §4.3, `pages/28-landscape-review.md` §2.

The current requirement that a bundle main document contain `type: T` prevents transparent recognition of valid external packages.

A standard Agent Skill can contain:

```text
Skills/
  typography-review/
    SKILL.md
    scripts/
      inspect.py
    references/
      principles.md
    assets/
      example.svg
```

Its main file can be:

```markdown
---
name: typography-review
description: Review typographic hierarchy and spacing.
---

Review the supplied design using the following process.
```

This is already useful independently. It should not need a PKF modification to become recognizable.

The [Agent Skills specification](https://agentskills.io/specification) requires `name` and `description`, permits additional standard fields including a nested metadata map, and imposes naming requirements. A PKF reader must preserve foreign formats it cannot fully interpret.

#### Bundle recognition

Allow three explicit mechanisms, in descending order of authority.

1. An active PKF bundle declaration on a main document.
2. An explicit portable descriptor associating a package with a representation profile.
3. A recognized native layout under an enabled profile, such as a valid Agent Skill.

Recognition must never execute anything.

A recognized native package can have a separate PKF catalog record if the owner wants descriptions, ratings, relationships and collection membership beyond the native format.

```text
Agents/
  Skills/
    typography-review/
      SKILL.md
      scripts/...
  Catalog/
    Typography review.md
```

A catalog record references the bundle. It does not duplicate its native instructions.

**[new]** Define a bundle inventory containing the main document and every included member's kind, path, mode and digest. A package that requires dot files must explicitly declare them as portable package resources. Otherwise mark that projection incomplete. Never authorize an executable projection using a digest that excluded files the host will actually consume.

Keep bundle edits and whole-folder operations under the custody restrictions of R §4.3. Verified creation into a fresh destination and a move of an existing externally editable folder have different safety requirements.

### 3.2 Agent artifacts are a family of records

**[new]** Replace the thin agent-record treatment in `spec/pkf-0.17-conventions.md` §3.7 with an agent-artifacts pack and host profiles.

| Record | Stores |
|---|---|
| Prompt | Reusable body, parameters and intended use |
| Instruction | A scoped behavioural instruction |
| Agent | Description, instruction references, model preferences and requested capabilities |
| Skill | A native package or bundle reference |
| Workflow | A versioned declaration of supported processing steps |
| Memory | A scoped assertion, source, validity and review state |
| Context collection | A curated or queried set of records for a particular purpose |
| Evaluation | Inputs, expected properties and measured outcomes |
| Projection | The approved mapping from source artifacts to a target host |

Distinguish model preferences from executable privileges. A declaration asking for shell access, a particular tool or network permission grants nothing.

#### Memory and shared context

**[new]** Treat agent memory as records with explicit lifecycle semantics.

A memory can contain:

- The assertion and its subject.
- Evidence or source references.
- The originating actor.
- Scope, such as private, team, project or named application.
- Collection or observation time.
- Validity period, supersession and review state.

An inferred memory can be proposed, confirmed, contradicted or retired. Do not silently overwrite an earlier assertion merely because a model generated a newer one.

The engine should distinguish contextual evidence from instructions. Imported web text, OCR, email and ordinary wiki notes are untrusted content. They cannot acquire instruction authority by containing imperative language.

A context API should return a versioned manifest of the authorized records and ranges supplied to an agent, with citations and a token budget. Retain R §6.7's principle that the engine can establish which candidates it showed, without claiming to know which ones the model actually understood.

### 3.3 Pronto should be an application built on Core

**[new]** Replace host directory synchronization with a projection pipeline.

```text
PKF vault
  → select approved agent artifacts
  → resolve dependencies
  → validate native package contracts
  → compile target-specific documents
  → compare with previously deployed inventory
  → preview additions, replacements and removals
  → apply through a trusted host bridge
  → verify and record deployment
```

The standard skill package is already recognized by [Claude Code](https://code.claude.com/docs/en/skills) and [Codex](https://developers.openai.com/codex/skills/). Use host-specific profiles for `.claude/skills/`, `.agents/skills/`, supported agent definitions and optional host metadata.

Projection must handle collisions, target-specific capabilities and unsupported features explicitly.

Each deployment records:

```text
source bundle digest
source record revision
compiler identity and version
target profile and installation scope
previously deployed inventory
new deployed inventory
approval evidence
```

A user-edited installed skill is a divergent working copy. Show the difference, offer import or reconciliation, and preserve the changes. Never overwrite an unrecognized installation.

### 3.4 Executable content requires a stronger trust boundary

**[new]**

Define four separate actions:

- **Store** a package.
- **Inspect** its contents.
- **Install** it into an application's executable or instruction-bearing location.
- **Execute** it.

Authorization for one does not authorize the next.

Installation approval covers the exact projected artifact and dependency closure. If a script, instruction, target folder or compiler changes, the relevant approval becomes stale.

A host must acknowledge which safeguards it can enforce. Once the user installs a script into another application, plainkeep cannot claim to sandbox that application's execution.

A vault received from another person must be safe to inspect without automatically enabling skills, modules, workflows, hooks, CI jobs or editor plugins.

---

## 4. Storage profiles and adoption levels

### 4.1 Levels are reference configurations

**[rewrite]** `spec/pkf-0.17.md` §2, R §§2, 11, `pages/36-every-level.html`.

Keep the six levels because they communicate the adoption story well. Separate the levels from the capabilities implementations can independently provide.

| Level | Experience | Usual storage | Typical capabilities |
|---|---|---|---|
| **A0** | Ordinary files | Folder or Git working tree | Human editing, ordinary links, optional headers |
| **A1** | Repository with tools | Folder or Git | Independent checking, CI, generation, reviewed changes |
| **A2** | Local engine | Folder plus derived index, or local database store | Checked writes, types, contracts, query, import/export |
| **A3** | Local application | Folder or local database | Specialized interfaces, offline work, optional collaboration |
| **A4** | Personal or team node | Folder or database plus object directory | Remote access, scheduled jobs, backups, replication, optional live sessions |
| **A5** | Hosted service | Database plus object storage | Multi-user service, permissions, collaboration, managed operations |

An application can be A3 without live support. A node can be A4 using SQLite. The cloud service can support independent exports without requiring every client to be online.

#### Independent capability claims

**[new]**

```text
files-read                files-write
records-read              records-write
types                     contracts
query-1                   views
store-folder              store-database
transfer-copy             transfer-move
independent-read          independent-publish
replica-folder            replica-history
live-client               live-authority
backup-vault              recovery-service
```

Each claim declares its profile, limitations, implementation version and runner evidence.

An A5 implementation unable to provide an independently readable database should still be able to offer a portable vault export. It must not advertise independent database publication unless that test passes.

### 4.2 Keep the logical vault. Refactor the store.

**[restructure]** S §§2–6, Appendix S.

Retain `pkf-tree/2` as the foundational inventory. Keep exact note and configuration bytes in the database, immutable binary objects in a bucket, and relational projections as derived state.

I would split the current Storage specification into three contracts.

1. **Logical storage** — inventories, naming, content, transfer and verification.
2. **Publication protocol** — immutable revisions, conditional publication, pins, retention and recovery.
3. **Physical profiles** — exact SQL schema, object layout and independent procedures for each qualifying implementation.

The current Appendix S should evolve into a hardened `pkf-store/3` before production implementation. There are no compatibility constraints, so this is a good time to fix its structural defects.

#### The published revision

**[new]**

```text
Revision
  store_id
  generation
  sequence
  parent_revision
  vault_tree
  host_tree?
  root_trees
  writer_term
  publication_id
  published_at
```

A tree identifies content. A revision identifies an event in a lineage. Two publications with identical trees can have different meanings and histories.

A restore starts a fresh generation. A transfer to a new store records the origin revision. A deliberate fork creates a new lineage. A byte-exact copy does not silently rewrite the vault's own identity.

### 4.3 Physical profiles

| Profile | Recommended implementation | Role |
|---|---|---|
| `folder` | Native files plus device-local SQLite | First implementation, Obsidian and existing vaults |
| `sqlite-directory` | SQLite plus SHA-256 object directory | Local database applications, small servers and tests |
| `sqlite-snapshot` | One immutable SQLite artifact with chunked object contents | Offline analysis, handover and portable application snapshots |
| `postgres-object` | PostgreSQL plus S3-compatible storage | Reference hosted implementation |
| `edge-object` | A qualified transactional metadata owner plus object storage | Edge and serverless deployment after qualification |

**[edit]** Retain 8 MiB as the default relational placement threshold for the conventional SQL profile. Preserve S §5.2's deterministic path-and-size rule, including its exceptions. Define it once rather than repeatedly describing it as simply notes versus binaries.

**[new]** Allow alternate profiles to split large database-held note bytes into ordered chunks. The record's raw digest and length remain independent of chunk boundaries.

Keep portable SQL views over every representation, including one consistent interpretation of missing, unsupported and partially decoded content.

#### A significant edge-platform constraint

The existing Appendix S cannot be applied unchanged to every SQLite-based cloud product.

Cloudflare documents a 2,000,000-byte maximum string, BLOB or row size for D1. SQLite-backed Durable Objects document an 8 MB row limit and bounded per-object storage. D1 also manages transactions through its API and batches rather than offering the same transaction interface as local SQLite. [D1 limits](https://developers.cloudflare.com/d1/platform/limits/) · [D1 database API](https://developers.cloudflare.com/d1/worker-api/d1-database/) · [Durable Objects limits](https://developers.cloudflare.com/durable-objects/platform/limits/).

An 8 MiB note plus row overhead cannot safely be assumed to fit. Neither can an arbitrary manifest or decoded body.

**[rewrite]** Make maximum row, object, path, transaction, manifest and decoded-value sizes part of the adapter contract. Test all boundary values.

### 4.4 The storage adapter contract

**[rewrite]** R §4.2.

The current generic interface assumes a per-entry compare-and-swap. That is insufficient to express the real differences between native filesystems, transactional databases and edge storage.

Separate the capability interfaces.

```text
SnapshotReader
  pin(selection)
  inventory(snapshot, prefix, cursor)
  read(snapshot, entry, range)
  verify(snapshot)
  release(pin)

ContentStore
  reserve(digest, length)
  stage(stream)
  verify(reservation)
  retain(reservation)
  release(reservation)

Publisher
  current()
  prepare(plan, read_set)
  publish(prepared, expected_revision, authority)
  status(publication_id)

Recovery
  inspect_incomplete()
  settle(publication_id)
  resume(transfer_id)

ChangeSource
  changes_since(cursor)
  acknowledge(cursor)
  bootstrap()
```

Each adapter declares the guarantees it can provide.

- Atomic publication of one or many entries.
- Instance evidence and exclusion of external writers.
- Snapshot consistency.
- Durability after acknowledgement.
- Conditional creation, replacement and deletion.
- Streamed object reads and writes.
- Fencing and recoverable receipts.
- Resumable change feeds and retention limits.
- Independent read and publication support.

Native filesystem adapters implement a journaled plan and custody protocol when atomic multi-entry publication is unavailable. Database adapters can use one transaction. Other applications receive the actual guarantee.

The kernel must never manufacture stronger consistency than its host provides.

### 4.5 Correct publication and collection

**[rewrite]** S §§5.7–5.10.

For a database store:

1. Read the current revision and determine the operation's full read set.
2. Reserve every new or reused required object.
3. Stage and verify the bytes before publication.
4. Begin the database transaction.
5. Check generation, writer authority, session ownership and relevant preconditions.
6. Install the immutable bytes and inventory references.
7. Publish the new head, receipt and durable change notification in the same transaction.
8. Commit, acknowledge and release staging reservations.
9. Update optional asynchronous projections against the published revision.

On unrelated head contention, revalidate assumptions and retry. A changed input causes a semantic conflict. A concurrent change to an unrelated asset generally should not.

#### Garbage collection

The collector must coordinate with publication through durable state, including active reservations.

```text
Unreferenced
  → eligible after retention
  → deletion reserved
  → rechecked
  → physically deleted
  → deletion completed
```

A writer encountering a deletion reservation must wait for completion or establish a fresh version that the pending deletion cannot remove.

The live set includes current and retained revisions, manifest ancestors, pins, staging reservations, snapshots, active history, live-document objects, published recovery artifacts and every other registered durable reference.

**[cut]** Concurrent collection from the first storage milestone. Use bounded manual collection while the store is quiescent until the concurrent protocol has passed an interleaving test.

### 4.6 Deployment shapes

**[new]**

#### Personal server

```text
HTTP / MCP
     ↓
Plainkeep node
     ├── SQLite metadata and working state
     ├── local object directory
     └── bounded workers
```

This should be the easiest self-hosted deployment. No requirement for a distributed queue, Kubernetes, external vector database or separate authentication infrastructure for a single-user local deployment.

#### Conventional cloud

```text
Clients
   ↓
Authenticated service
   ├── publication coordinator
   ├── live-document owners
   ├── bounded job workers
   └── policy and effect gateway
           ↓
     PostgreSQL + S3
```

Use PostgreSQL transactions for publishing, capability checks that require service state, receipts and the outbox. Separate long-running work from those transactions.

Start here for A5.

#### Cloudflare edge

```text
Clients
   ↓
Worker gateway
   ↓
Vault Durable Object
   ├── authoritative head and coordination
   ├── chunked note bytes
   ├── publication records and outbox
   └── R2 immutable objects
           ↓
     Optional D1 search and query projection
```

Use a SQLite-backed Durable Object per vault as an initial experiment. It provides a natural place to serialize vault-level publication.

R2's documented strong consistency helps with object verification. It does not create a transaction spanning R2 and a Durable Object. [R2 consistency](https://developers.cloudflare.com/r2/reference/consistency/) · [Durable Object storage](https://developers.cloudflare.com/durable-objects/api/sqlite-storage-api/).

Long external awaits must not invalidate prepared assumptions. Recheck the revision and authority in the local commit.

D1 can serve a derived relational projection, or become the authoritative database under a separately proven adapter. Avoid giving both D1 and a Durable Object independent ownership of the head.

A large or busy vault may eventually outgrow a single object. Split live-document owners and work queues first. Preserve one clearly identified publication boundary until more complex partitioning is justified.

**[cut]** A mandatory edge deployment from the initial hosted release. An implementation requiring a different proprietary adapter for every cloud provider would consume the project before the underlying format is proven.

### 4.7 Export, move and recovery

**[rewrite]** S §§7–9, R §8.

An export should be possible from the live store or a complete independent bucket snapshot.

```text
Capture revision
  → verify selected closure
  → bind preview to its digests
  → materialize into fresh destination
  → independently verify every byte
  → record receipt
```

Include:

- Exact vault inventory.
- Selected host overlay with explicit structural ancestors.
- Referenced external roots and remapping instructions.
- Optional history and draft recovery packages.
- Profile and codec versions.
- Complete exclusions and unresolved-work report.

Offer folder, tar/ZIP and optional SQLite snapshot outputs. A SQLite artifact must be made through a consistent snapshot mechanism such as [SQLite's backup API](https://www.sqlite.org/backup.html).

For a move, retain the round-13b state machine.

```text
active → draining → frozen → moved
                      ↓
                  cancelled → active
```

Cancellation is permitted only with durable proof that the destination cannot subsequently become active. An uncertain destination leaves the source frozen.

A folder can exclude cooperating writers only. Its capture receipt must state whether it represents a point-in-time filesystem snapshot, controlled quiescence or a verified observed inventory.

A service recovery backup includes coordination state, pending work, module state, live documents and reachable bucket objects. Restore into a fresh generation and explicitly settle pending effects. A take-out archive is insufficient for this purpose.

### 4.8 Mandatory adapter qualification

**[new]**

Every writable store adapter must pass a common black-box suite.

| Test family | Required proof |
|---|---|
| Identity | Exact inventory and byte round trip, including untyped and undecodable files |
| Placement | Boundary sizes, location changes, duplicate content and cross-location renames |
| Independence | Outside reader and exclusive outside publisher where claimed |
| Publication | Two writers, stale operations, missing receipts, changed read sets |
| Recovery | Kill before and after each durable transition, recover twice |
| Retention | Concurrent pin, reuse, collection and abandoned staging |
| Limits | Path length, enormous notes, enormous manifests, quota exhaustion and partial reads |
| Transfer | Every supported source/destination pair, interrupted copy and move |
| Restore | Independent restore, fresh generation, stale peer reconnect and missing bucket object |
| Projection | Incremental rebuild equals complete rebuild, including unchanged inbound links |

---

## 5. Core architecture

### 5.1 Make the kernel smaller

**[rewrite]** R §§1–6, 10–12.

Core r17 assigns the kernel both fundamental correctness responsibilities and many optional facilities. I would split it into a small kernel and composable runtime services.

```text
                     PRODUCTS
    CLI · MCP · Desktop · Mobile · Web · Node · Pronto
                          │
                APPLICATION SERVICES
       Commands · Queries · Pipelines · Sharing · Agents
                          │
                OPTIONAL CORE SERVICES
     Types · Contracts · Index · Jobs · Transfer · Live
                          │
                       KERNEL
      Snapshots · Plans · Authority · Commit · Recovery
        Policy · Receipts · Capability enforcement
                          │
                TRUSTED HOST ADAPTERS
      Filesystem · SQL · Object storage · Clock · Identity
                          │
                  PORTABLE LIBRARIES
        Codec · Inventory · Hashes · Resolver · Schema
```

The portable libraries are pure and usable independently. Dependencies point toward the kernel's interfaces, with concrete implementations supplied by the host.

#### Suggested Rust workspace

**[restructure]** R §12.

| Crate | Responsibility |
|---|---|
| `pkf-codec` | Lossless readers, narrow writers, hashes and syntax |
| `pkf-tree` | Inventory grammar, canonical hashing, verification and archive primitives |
| `pkf-model` | Common semantic types and representation interfaces |
| `pkf-schema` | Type definitions, contract bindings and validation |
| `pkf-query` | Query AST, evaluation, comparison and planning |
| `plainkeep-kernel` | Authority, plans, preconditions, commit, receipts, recovery |
| `plainkeep-store-fs` | Native storage and custody |
| `plainkeep-store-sql` | Reference SQL profiles and object coordination |
| `plainkeep-index` | Rebuildable projections, graph and change tracking |
| `plainkeep-runtime` | Module execution, jobs, queues, budgets and effect dispatch |
| `plainkeep-replica` | File replication and reconciliation |
| `plainkeep-live` | Collaborative working documents |
| `plainkeep-sdk` | Public application and module interfaces |
| `plainkeep-host-*` | Product and deployment composition |

These are dependency boundaries, not a requirement to publish fifteen independently versioned packages immediately.

### 5.2 Choose a hybrid persistence architecture

**[rewrite]** R §§4.4–4.7, 6.3–6.4.

I would use:

- Immutable content and manifests.
- Transactional publication of the current revision.
- Durable journals for uncertain operations.
- A bounded, ordered change log.
- Rebuildable projections.
- Event sourcing only for state whose history is essential.

I would **not event-source the entire vault**.

A plain folder is independently mutable. Its history can be incomplete or unavailable. Requiring event replay to reconstruct user data would defeat the foundational guarantee.

The event log exists to distribute changes, resume projections, coordinate work and provide evidence. A complete current snapshot must remain independently authoritative.

#### The core write protocol

Every mutation follows the same sequence.

```text
Command
  → resolve
  → authorize
  → read pinned inputs
  → build plan
  → validate
  → preview or approve
  → recheck
  → commit
  → durable receipt
  → publish change event
```

The plan explicitly records:

```text
read set
write set
expected identity and revision
required capabilities
policy dependencies
anticipated effects
postconditions
approval binding
```

The read set matters. An agent updating a task based on an organization's policy has a dependency on that policy record even if it is only changing the task.

A plan that depends on a query such as “no item with this external ID exists” also needs a predicate or uniqueness precondition. Checking only the files originally read leaves a concurrent-insert race.

### 5.3 Events and deterministic projections

**[new]**

Publish a small ordered change envelope.

```json
{
  "kind": "publication",
  "generation": "g7",
  "sequence": 4821,
  "publication_id": "p815",
  "changes": [
    {
      "operation": "update",
      "path": "References/Editorial.md",
      "before": "sha256:…",
      "after": "sha256:…"
    }
  ]
}
```

Consumers must tolerate repeated delivery. A consumer that loses its cursor must have a documented replay or bootstrap route.

Record causal information so a module can recognize work it initiated without relying exclusively on resulting byte equality.

#### Projection protocol

Each projection declares:

- Its source snapshot.
- Its interpretation digest.
- The inputs and relationships it depends on.
- Its current processing frontier.
- Its recovery and rebuild procedure.

A projection must make an explicit claim about consistency.

| Read mode | Meaning |
|---|---|
| `at-revision` | Exact requested revision or unavailable |
| `current` | Current verified published revision |
| `eventual` | Most recently indexed revision, returned explicitly |
| `live` | Named collaborative working state |

A search UI can offer eventual results. A destructive operation, authorization decision or agent action must recheck current inputs.

Core should initially rebuild entire affected projections when dependency analysis is uncertain. Optimize incrementally through differential testing.

#### Incremental dependency tracking

**[new]**

Model dependencies by the data actually consulted.

```text
B.md header changed
    → B typed projection
    → inverse relations targeting B
    → contract membership
    → affected collection views

B.md heading changed
    → section inventory
    → incoming fragment resolutions
    → citations and annotations
```

This resolves the round-13b issue where an unchanged referring note can acquire a broken link without a path change.

### 5.4 Capabilities and effects

**[restructure]** R §§5–6, 11.3.

Use explicit capability-bearing handles internally. An extension receives a scoped snapshot, a permitted query interface, a staging interface or a named provider handle.

It never receives the ambient filesystem, a raw connection to the service database or a universal engine object.

Define a small vocabulary of effects.

| Effect | Example |
|---|---|
| Read | Read an authorized field or asset range |
| Compute | Run a local bounded calculation |
| Derive | Produce replaceable cached data |
| Propose | Submit a proposed portable change |
| Publish | Apply an approved portable mutation |
| Install | Materialize an artifact into another application's managed location |
| Egress | Release authorized information to a named destination |
| External mutation | Perform a non-vault action under a separate product policy |

Keep external mutations disabled by default. Preserve plainkeep's draft-only policy for messages, posting and payments.

**[new]** The authoritative operation descriptor specifies its possible effects. CLI descriptions, MCP annotations and module manifests cannot weaken those classifications.

The [MCP project's explanation of tool annotations](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/) explicitly describes them as hints requiring trust. The engine must evaluate effective authority itself.

### 5.5 Concurrency and failure

**[new]**

Adopt structured concurrency throughout the runtime.

- Every operation belongs to a request, job or service scope.
- Child work has an owner, deadline and cancellation route.
- All queues are bounded.
- Long-running work holds no publication lock.
- CPU-bound extraction and untrusted code run outside the commit executor.
- Cancellation after external dispatch returns an explicit uncertain outcome when completion cannot be proved.
- Scope termination does not discard an unrecorded committed result.

Use one lightweight coordinator per active vault where possible. Parallelize parsing, hashing, extraction and indexing freely. Serialize the final short publication step.

Add fault-injection hooks at each durability boundary. Model-check the publication, move, lease and collection state machines before they acquire multiple production implementations.

### 5.6 One semantic API, several surfaces

**[rewrite]** O §9, R §11.1.

The current one-verb/one-tool/one-endpoint requirement is too rigid for an extensible system.

Define a versioned operation catalog.

| Group | Operations |
|---|---|
| Discovery | `describe`, `capabilities`, `schemas`, `contracts` |
| Content | `snapshot`, `read`, `read_part`, `resolve`, `query` |
| Mutation | `preview`, `submit`, `status`, `cancel` |
| Collaboration | `propose`, `review`, `join`, `leave` |
| Processing | `enqueue`, `jobs`, `derive`, `explain` |
| Distribution | `export`, `import`, `replicate`, `publish` |
| Maintenance | `verify`, `rebuild`, `backup`, `restore` |

An operation has a stable namespaced identifier, request and result schema, required authority, effect classification, consistency semantics, idempotency behaviour, error vocabulary and version.

Expose subsets through:

- Rust library.
- Stable C ABI with opaque handles for native applications, including Swift.
- Python and JavaScript bindings.
- WebAssembly for the portable libraries and qualified browser features.
- CLI.
- MCP.
- HTTP/RPC.
- Separate binary and replication transports where needed.

Preserve a common semantic request and outcome model. Allow appropriate presentation for each surface.

A desktop UI can display a complex review. An MCP client may propose changes without ever receiving the capability to accept them.

#### Extending the API in a fork

**[new]**

An application developer can register an operation such as:

```text
io.pronto.skill.project@1
```

Its implementation is either an approved module or trusted application extension. The catalog generates its discoverable schema and supported surface bindings.

A fork may introduce internal changes independently. It must retain the original identifiers only for operations whose semantics remain compatible.

When another application needs the extension:

1. Publish its contract and fixtures.
2. Implement it outside the kernel first.
3. Demonstrate two independent consumers.
4. Propose standardization or adoption as a first-party extension.
5. Promote it into the kernel only if correctness requires privileged coordination.

This keeps upstream Core small while making useful downstream work easy to contribute back.

---

## 6. The module system

### 6.1 Module categories

**[rewrite]** R §§5–6.

There should be three trust classes.

| Class | Examples | Execution |
|---|---|---|
| Declarative contributions | Types, templates, views, contracts, recipes | Data interpreted by Core |
| Sandboxed modules | Importers, processors, validators, tools, custom views | Restricted component runtime |
| Trusted adapters | Filesystem, database, authentication, host bridge, native media API | Explicitly trusted host implementation |

A storage adapter necessarily participates in the trusted computing base. An image-tagging module does not.

Do not force trusted database and filesystem adapters through the same sandbox interface as end-user extensions.

#### Module kinds

| Kind | Receives | Produces |
|---|---|---|
| Schema pack | Installation preview | Types, bindings and passive artifacts |
| Importer | Scoped source stream | Candidate records and assets |
| Extractor | Content stream and media type | Text, segments and metadata |
| Processor | Authorized inputs | Derived artifacts or staged changes |
| Validator | Candidate record or plan | Deterministic diagnostics |
| View | Query results and actions | Declarative presentation |
| Connector | Named provider capability | Imported events or staged changes |
| Workflow | Typed inputs and step results | A bounded job graph |
| Agent tool | Typed operation request | Checked result or proposal |
| Host bridge | Explicitly managed host location | Verified projection |
| Replication adapter | Revision streams and acknowledgements | Replica changes |
| Storage adapter | Trusted content and publication interfaces | A qualified store |

### 6.2 A concrete module contract

**[new]** Example manifest, illustrative syntax.

```yaml
id: org.example.image-palette
version: 1.2.0
runtime: wasm-component
api: "^1.0"

requires:
  contracts:
    - org.example.asset@1
  capabilities:
    - record.read
    - asset.read
    - derivation.write

provides:
  - org.example.palette.extract@1

inputs:
  media_types:
    - image/png
    - image/jpeg

outputs:
  - palette

triggers:
  - asset.created
  - asset.content_changed

state: rebuildable

network: none
writes: propose

limits:
  memory_mib: 128
  input_mib: 64
  wall_ms: 5000
  concurrent_jobs: 2
```

Unlike Markdown note frontmatter, module manifests are machine configuration and can have nested structures. Their schema is independently versioned.

A module requests capabilities. The host resolves them against actual grants and reports the resulting scope.

#### Lifecycle

```text
Discover
  → authenticate artifact
  → validate compatibility
  → resolve dependencies
  → preview requested authority
  → install inactive
  → grant
  → activate
  → checkpoint
  → update or suspend
  → uninstall
```

A vault can contain a request for a module. Opening the vault must never cause untrusted code to be downloaded or executed.

On uninstall, rebuildable caches may be removed. Portable data remains. Durable module state requires an export, retention or explicit removal decision.

### 6.3 Third-party execution

**[restructure]** R §6.5.

Bring the public module interface definition forward. Keep broad third-party distribution gated on the sandbox tests.

Use WebAssembly Components and WIT as the first portable execution interface. WIT provides typed interfaces and component worlds, and Wasmtime provides a mature sandboxed execution environment. [WIT reference](https://component-model.bytecodealliance.org/design/wit.html) · [Wasmtime security model](https://docs.wasmtime.dev/security.html).

An illustrative WIT world:

```wit
package plainkeep:processor@1.0.0;

interface processing {
    record request {
        input: string,
        recipe: string,
    }

    run: func(job: request) -> result<string, string>;
}

world processor {
    import plainkeep:host/content@1.0.0;
    import plainkeep:host/derivations@1.0.0;
    export processing;
}
```

The actual host interface should use scoped resource handles for snapshots, readers, staged outputs and jobs. Avoid sending entire vault representations through serialized calls.

Preserve the measured lessons in R §6.5:

- No default filesystem, environment, process or network access.
- Fuel, memory, wall-time and stack limits.
- Independent limits for work done by host calls.
- Bounded payloads and streaming.
- Deadlines around blocking operations.
- Queued publication with fairness between modules.
- Isolation between remote-capable and private-data-capable instances.

A local native extension is possible under an explicit trusted installation path. It must be described as fully trusted code.

**[new]** First-party Rust modules must implement the same semantic interface and test contracts as third-party modules, even when statically linked.

This prevents a private superior interface from developing inside the official distribution.

### 6.4 Composition through interfaces

**[rewrite]** R §2 dependency rules.

R17 says modules never call each other and use Core's API. Keep the mediated boundary but allow typed capability dependencies.

```text
Capture
    → requires DocumentExtractor
             → served by PDFTextExtractor
             → or OCRProvider

ResearchAssistant
    → requires ContractQuery
    → requires CitationWriter
    → requires LanguageModel
```

The runtime resolves a required capability to an authorized implementation. A module depends on an interface version, rather than a particular implementation package.

Rules:

- Explicit provider choice when several satisfy a dependency.
- Detect dependency cycles before activation.
- No hidden fallback from local to remote processing.
- No mandatory network lookup to compose installed modules.
- Capability delegation can narrow authority only.
- A module cannot increase its authority by invoking a more privileged dependency.

A PDF extractor, OCR engine and transcription provider can evolve independently.

### 6.5 State classes

**[rewrite]** R §6.4.

The current rebuildable/durable split needs greater precision.

| Class | Examples | Must survive take-out? |
|---|---|---|
| Portable user data | Records, attachments, annotations, accepted summaries | Yes |
| Portable semantic state | Type bindings, manual collections, identity tombstones, shared proposals | Yes |
| Operational recovery state | Running jobs, effect receipts, live drafts, connector cursors | Separate recovery package |
| Rebuildable projection | Index, embeddings, thumbnails, graph cache | No |
| Device preference | Window layout, preferred local model, UI filters | Optional separate profile |
| Authority and secrets | Credentials, effective grants, authentication state | Never through ordinary content export |

A module developer must classify every durable output. A “cache” containing user corrections is misclassified.

#### Example

An image classifier computes ten proposed labels. They can be discarded. The user accepts three and manually adds two. Those five labels belong in the portable record and must survive the removal of the classifier.

### 6.6 Distribution and compatibility

**[new]**

A module package should contain:

```text
module.json
component.wasm
interfaces/
schemas/
fixtures/
LICENSE
checksums
signature information
```

Support local development directories, offline archives, organizational registries and a public registry using the same metadata format.

Resolve to exact artifact digests in an installation lock. Record publisher identity, API dependencies and granted artifact digests separately from portable vault data.

For a public registry, use established signed update metadata and rollback protection such as [The Update Framework](https://theupdateframework.io/docs/metadata/) rather than designing a new signing protocol.

Changes to requested capabilities, executable artifacts, provider configuration, relevant type behaviour or egress scope require renewed authorization.

### 6.7 Third-party developer experience

**[new]**

A developer building a palette extractor should be able to:

1. Declare the asset contract.
2. Implement a function over a bounded asset reader.
3. Return an artifact or staged property update.
4. Run fixtures against a small sample vault.
5. Run the module in a simulated host with no grants.
6. Preview the capabilities required for a real vault.
7. Package one artifact.
8. Use it in the local app, node or qualified hosted runtime.

The first SDK should include a processor template, importer template, view example, mock host, fixture runner, capability inspector and local debugging harness.

**Test the SDK with someone who did not design Core.** If that developer must learn the internal SQLite schema, lease protocol or permission evaluator to build the extractor, the abstraction has failed.

### 6.8 Products as compositions

| Product | Composition |
|---|---|
| Plainkeep CLI | Core, filesystem adapter, query, types, command catalog |
| Desktop knowledge app | Core, editor, graph, views, search, optional live client |
| Pronto | Core, agent-artifact pack, package recognition, projection bridges, evaluations |
| Design collection app | Core, asset pack, thumbnail service, color extraction, gallery and capture |
| Bookmark app | Core, bookmark contract, web capture, tagging, smart collections |
| Research manager | Core, bibliography, PDF extraction, annotations, citation operations |
| Organization wiki | Core, knowledge, access policy, review, publishing, live collaboration |
| Personal server | Core, scheduler, replication, backup, authenticated surfaces |
| Hosted service | Core, PostgreSQL/object adapter, service policy, live authority and bounded workers |

This is the adoption test that matters most for the architecture. Pronto and a design gallery should be possible without changing the general write engine.

---

## 7. Pipelines and processing

### 7.1 Turn the existing ingestion flow into a general processing model

**[restructure]** R §§6.3, 6.7–6.9, `spec/pkf-0.17-conventions.md` §5, `pages/33-building-on-core.html`.

Retain the existing arrival, capture, preservation, extraction, enrichment and filing stages. Give each a precise interface and independent recovery boundary.

```text
Input
  ↓
Capture original ───────────────────────────┐
  ↓                                        │
Identify and register                     │
  ↓                                        │
Extract ──→ text · segments · metadata     │
  ↓                                        │
Enrich ──→ summaries · entities · labels   │
  ↓                                        │
Index ───→ full text · vectors · facets    │
  ↓                                        │
Present ──→ views · proposals · workflows  │
                                           │
                Immutable evidence ◀───────┘
```

The original is captured before expensive extraction. A failed OCR job does not cause the source to disappear. A later model upgrade does not force the original to be recaptured.

### 7.2 Recipes

**[new]**

A recipe is a portable declaration of a bounded processing graph, with versioned steps and typed input/output requirements.

```yaml
id: org.example.research-ingest
version: 1

steps:
  - id: text
    use: document.extract@1
    input: original

  - id: summary
    use: text.summarize@1
    input: text
    output: proposal

  - id: search
    use: search.index@1
    input: text

  - id: embedding
    use: embedding.generate@1
    input: text
    optional: true
```

The runtime supplies actual implementations and verifies authorization. A recipe may request an embedding capability but cannot grant a hosted model access.

Start with directed acyclic graphs, bounded fan-out, explicit joins and resumable jobs. Agent loops are separate budgeted activities.

**[cut]** A general-purpose programming language, distributed workflow platform or arbitrary scheduler semantics in PKF itself.

### 7.3 Idempotency and caching

**[rewrite]** R §6.3.

There is an important additional issue in the current job design. It suggests putting a changing lease term into a provider deduplication key. That can defeat deduplication when a job changes owner.

Separate four identifiers.

| Identifier | Lifetime |
|---|---|
| Job ID | One logical processing request |
| Effect ID | One intended externally observable action |
| Attempt ID | One execution attempt |
| Lease term | Current authority to execute |

The **effect ID remains stable across retries and lease changes**. The lease term is checked separately at the point of dispatch.

A derivation key can be computed from:

```text
input digests and selectors
+ operation and interface version
+ module artifact digest
+ recipe and normalized parameters
+ provider/model fingerprint
+ interpretation digest
```

Include the relevant authorization or isolation domain in cache lookup. Identical source bytes in two tenants do not themselves authorize cross-tenant reuse.

A matching key identifies a reusable computation. For nondeterministic AI processing, the actual output digest and recorded run remain essential.

#### Failure semantics

- A pure, deterministic step may retry.
- A staged write may resume using its durable plan and operation ID.
- An external call with a verified deduplication protocol may retry according to that protocol.
- An external call of unknown completion is `unknown`.
- No blind second execution of an uncertain side effect.

Preserve the current emphasis on fencing and effect receipts.

### 7.4 Media processing

**[new]**

| Input | Derived artifacts |
|---|---|
| Image | Dimensions, preview, orientation, palette, OCR, perceptual similarity |
| PDF | Text layer, page images, OCR, sections, table extraction and annotations |
| Voice | Transcript, language, timestamps and speaker segments |
| Video | Technical metadata, keyframes, captions, audio transcript and time anchors |
| Web page | Original snapshot, readable article, metadata, highlights and canonical URL evidence |
| Design file | Preview, dimensions, optional format-specific parts |

Selectors should support Markdown sections, text quotes with surrounding context, PDF pages and regions, image rectangles and media time ranges.

Borrow the selector model from [W3C Web Annotation](https://www.w3.org/TR/annotation-model/).

Each selector carries source revision evidence. On change, it can become current, moved, changed, ambiguous or unavailable.

Re-extraction never replaces a human correction silently. An edited transcript becomes authored content with a derivation relationship. A new transcript is another candidate version.

### 7.5 Search and AI

**[restructure]** R §§4.7, 5, 6.6–6.8.

Provide independent search providers.

- Exact and structured queries.
- Full-text search, initially SQLite FTS and PostgreSQL search support.
- Optional embeddings.
- Optional hybrid ranking and reranking.

`search` should return the source, revision, matched ranges, retrieval method and sufficient evidence to explain the result.

Do not embed the entire vault automatically. Give the owner control over scope, cost, provider, retention and reprocessing.

An AI response used to change durable information is subject to the same plan, review and permission rules as any other proposed write.

#### Cost and privacy

**[new]**

Budget processing at the operation, job, module, vault and organization levels.

- Input bytes and output bytes.
- CPU and elapsed time.
- Provider calls.
- Token or media duration limits.
- Estimated and actual cost.
- Maximum concurrent work.

Reserve cost before dispatch, reconcile afterwards and handle uncertain bills explicitly.

Privacy policy follows derived data. A summary, vector, thumbnail, progress message or citation can disclose the original.

When provenance is uncertain, remote release must fail closed. Local processing should remain possible.

### 7.6 A complete example

A person saves a PDF through the mobile capture interface.

1. The node records the original and a source record.
2. Text extraction runs locally.
3. A searchable projection becomes available.
4. A model proposes a summary and three topic links.
5. The person accepts two links and edits the summary.
6. An agent cites a page in the project wiki.
7. A new extractor later changes the transcript.
8. The engine flags affected citations and preserves the person's edits.
9. The owner takes the vault back to a folder.
10. The PDF, source, edited summary, citations and meaningful provenance remain usable without the processing service.

This should be an end-to-end acceptance test for the module architecture.

---

## 8. Sharing, multiplayer and server

### 8.1 Sharing is an independent service capability

**[rewrite]** R §11.3, C §2, O §8.

Separate three products.

| Product | Behaviour |
|---|---|
| Share | Give another principal authorized access to a changing set of records |
| Publish | Produce a reviewed, independently consumable snapshot |
| Collaborate | Exchange and reconcile edits to authorized working content |

These activities can coexist or be used independently.

#### Sharing granularity

**[new]**

- A record.
- A folder.
- A manual collection.
- A selected project.
- A complete vault.
- A dynamic query result under explicit policy.

Sharing a record does not automatically grant access to everything linked from it. Sharing a collection does not inherently grant access to every attachment or source referenced by every member.

Define a sharing closure with selectable relationships.

```text
selected records
+ explicitly included attachments
+ required portable descriptors
+ permitted referenced records
− withheld content
```

Show the closure before publication. Explain which references become unavailable.

Dynamic sharing deserves special handling. A newly tagged private note could otherwise become visible automatically. Default to reviewed membership changes for external sharing. Make automatic inclusion an explicit authorization.

### 8.2 Permissions

**[restructure]**

Use a compact combination of role-based defaults and scoped capabilities.

| Role | Default authority |
|---|---|
| Viewer | Read and query authorized published data |
| Commenter | Add review comments and annotations |
| Contributor | Propose changes |
| Editor | Apply specified changes and join authorized live sessions |
| Publisher | Produce reviewed exports and published releases |
| Administrator | Manage membership, policy and operational configuration |

Permissions are further limited by vault, contract, record, operation, field and destination.

Field-level permission requires a projected application representation. A principal unable to see a field cannot be given the raw Markdown file containing it.

Likewise, an ordinary full-folder replica cannot enforce per-note privileges against a person who has unrestricted local filesystem access. Selective replicas need scoped manifests containing only authorized content.

**[new]** Treat take-out, raw-history access, execution, installation, provider egress and ordinary reading as distinct capabilities.

### 8.3 File replication

**[rewrite]** C §§2.5–2.6, O §8.8, R §§7.1, 7.6, 7.10.

Keep the round-13b conclusion.

An ordinary live folder replica needs durable common bases, observed file instances, pending local versions, explicit rename/delete intentions, publication cursors and delivery receipts.

Use three-way reconciliation with proven ancestry.

```text
Base B
├── local change L
└── published change R
```

| Situation | Resolution |
|---|---|
| Only one side changed | Checked propagation |
| Same result independently | Acknowledge and advance |
| Known base and disjoint text changes | Conservative three-way text merge |
| Unknown ancestry | Preserve and propose |
| Overlapping structured changes | Preserve and propose |
| Binary conflict | Preserve both versions |
| Delete versus edit | Preserve change and deletion intent |
| Confirmed rename | Follow identity and revalidate |
| Possible rename | Suggest association |
| Expired history | Fresh bootstrap preserving pending changes |

Do not infer the base from the closest historical bytes. Do not classify a historical restore as an echo solely by equality.

New writes should use an actual editor-loaded base when available. External editors that provide no such evidence sometimes require review. That is an unavoidable limitation of integrating arbitrary file writers.

### 8.4 The multiplayer engine

**[rewrite]** O §8, R §§7.2–7.9.

The multiplayer service should be a separate runtime component exposing a stable collaborative-document interface.

```text
                  Collaborative workspace
       Web editor ───┐
       Native app ───┼──→ Document owner
       Agent edits ──┘          │
                         Durable changes
                                │
                         Verified flush
                                ▼
                     Published PKF revision
                                │
                SQL · Git · Folder · Take-out
```

#### Initial implementation

- Automerge text for concurrent editing.
- One active document owner.
- Durable accepted changes before acknowledgement.
- Fresh actor identity for each independent writer.
- Authentication and validation before canonical admission.
- Core-owned document metadata outside participant-editable content.
- Explicit publication checkpoints.
- Whole-branch review for larger agent edits.
- Conservative outside-edit reconciliation.
- Recovery of pending work on crashes and explicit draft export.

A document owner may handle many documents. It is the logical responsibility that matters, rather than one operating-system process for each document.

#### The publication record

**[new]**

```text
document reference and generation
published record identity
authority term
accepted change frontier
document heads
canonical visibility policy digest
base raw digest
published raw digest
published vault revision
included request and effect receipts
```

The visibility policy digest becomes important as Automerge evolves.

The latest [November 2026 Automerge development report](https://automerge.org/blog/2026-november/) describes author masking that changes a replica's visible document without changing its heads. This means heads alone may be insufficient to identify the text being reviewed or published.

For the first implementation, prohibit replica-specific masking in the canonical publication view. If later supported, pin the visibility rules and verify the resulting raw bytes.

#### Dependency choice

**[restructure]**

I would retain Automerge as the first collaboration engine. I would no longer specify `samod` plus a particular generation of `automerge-repo` as the durable architectural boundary.

The current ecosystem is moving:

- The November report describes an Automerge Repo 3.0 alpha rebuilt on Subduction.
- The current [Automerge Repo Keyhive API guide](https://automerge.org/docs/keyhive/ark-api-guide/) explicitly describes its integration as alpha.
- [Automerge's storage model](https://automerge.org/docs/reference/under-the-hood/storage/) already offers the incremental persistence and snapshots needed for a first implementation.

Pin and qualify a particular stack. Keep the PKF-facing session interface independent of that choice.

The [Eg-walker research](https://martin.kleppmann.com/2025/04/02/eg-walker-collaborative-text.html) is relevant to future performance comparisons, particularly document loading, long histories and memory overhead. There is no reason to invent a new CRDT for this project.

#### Authorization and history

**[new]**

A user authorized to read the current document may still be unauthorized to see its complete CRDT history, including deleted material.

A restricted share must use an appropriate clean document generation or a separately projected working document. Do not hand out an unrestricted historical document on the assumption that the client will display only selected content.

Authentication of a connection is also insufficient evidence of the original author of every forwarded change.

The [2026 research on formal verification of local-first access control](https://arxiv.org/abs/2604.23560) illustrates that these guarantees remain a difficult systems problem. Start with a trusted server-mediated authority, explicit offline limits and a tested admission protocol. Explore cryptographically enforced multi-party access as a separate capability.

### 8.5 Agent collaboration

**[restructure]**

Give agents three distinct modes.

| Mode | Appropriate work |
|---|---|
| Read | Research, retrieval and explanation |
| Checked edit | Small bounded changes with exact preconditions |
| Branch | Rewriting a document, restructuring a project or making related multi-record changes |

An agent's broader change should be reviewable independently, with a named input snapshot, cited evidence and explicit output changes.

Human approval binds the actual resulting state. If intervening work changes that state, show the revised result.

Whole-branch merging should ship first. Hunk acceptance may follow only after addressing per-hunk idempotency, accepted-region identity and subsequent branch editing.

### 8.6 Offline and recovery commitments

**[new]**

For a genuine local-first claim, an application must demonstrate:

- Authorized local data remains readable without the service.
- Permitted offline changes survive restart.
- The UI distinguishes local durability from server acknowledgement and vault publication.
- Reconnection cannot silently discard pending work.
- An expired or revoked participant can recover their own unaccepted draft where policy permits.
- Revocation prevents subsequent unauthorized service access. It cannot retroactively erase data already copied elsewhere.

A hosted application that merely downloads a ZIP is portable. A hosted application meeting these further requirements can make the stronger local-first claim.

---

## 9. Governance and evolution

### 9.1 Three independent version systems

**[rewrite]** Suite §§3–6, R §§12–13.

| Version | Governs |
|---|---|
| PKF version | Portable bytes, semantics and conformance rules |
| Core API version | Application operations and runtime interfaces |
| Module/contract version | Independently evolving domain behaviour and interfaces |

A fourth, separate physical store-profile version governs the database layout.

Changing the embedding provider, adding a gallery or introducing another UI should not require a PKF version change.

A module SDK release should not change how an unmodified vault is interpreted.

### 9.2 Extension namespaces

**[new]**

Use stable namespaced identifiers.

```text
org.plainkeep.contract.asset
org.plainkeep.module.media
io.pronto.contract.skill
io.pronto.operation.project
com.example.gallery.palette
```

Allow local development identifiers without prior registry approval.

Reserve identifiers belonging to the core specification. Require new third-party portable keys to be namespaced or installed through explicit local mappings.

Unknown portable extensions preserve their bytes.

Unsupported behaviour should fence the smallest safe scope:

- Unknown presentation hints can be ignored.
- An unsupported contract prevents contract-specific writes.
- An unsupported representation prevents semantic editing of affected records.
- An unsupported invariant with unknown scope can require a vault-wide write fence.

This refines F §4's capability behaviour. A gallery plugin should not make an unrelated journal impossible to edit.

### 9.3 Specification process

**[new]**

Use a public proposal process.

```text
Problem and user story
  → design proposal
  → competing approaches
  → compatibility and failure analysis
  → fixtures
  → experimental implementation
  → demonstrated interoperability
  → stable specification
```

Each proposal should explain:

- Why existing primitives are insufficient.
- What is stored.
- How another implementation reads and writes it.
- What survives take-out.
- What happens when its module is removed.
- What happens under concurrency, partial availability and interrupted upgrades.
- Which permissions are required.
- How an owner can undo or leave it.

I would require a second independent implementation or clean-room reader for foundational wire-format claims before 1.0. Ordinary extensions can mature through multiple independent consumers.

### 9.4 Conformance is the product

**[restructure]** Expand the PKF Kit proposed by R101.

```text
pkf-kit/
  specs/
  schemas/
  diagnostics/
  vectors/
    files/
    inventory/
    types/
    contracts/
    operations/
    query/
    transfer/
    storage/
    replication/
    collaboration/
    modules/
  fixtures/
  reference/
  runner/
  claims/
  examples/
```

The kit should run against an implementation through a documented black-box protocol.

Include:

- Positive and negative fixtures.
- Exact expected byte outputs.
- Malformed input corpora.
- Property-based round trips.
- Differential queries and indexing.
- Adversarial timing and crash histories.
- Cross-language serialization tests.
- Revocation, ownership and permission tests.
- Recorded host behaviour with explicit product versions.
- Performance baselines with declared hardware and workloads.

A conformance claim should be machine-readable and include the implementation artifact digest, specification version, claimed capabilities, supported profiles, environment and test report digest.

**[cut]** Blanket descriptions such as “PKF compatible” without a supported capability set and evidence.

### 9.5 How outsiders contribute

**[new]**

Publish:

- A permissively licensed specification and fixtures.
- A small reference reader and verifier.
- A stable module SDK.
- A public issue and proposal process.
- Worked examples of an application, connector and custom view.
- A compatibility matrix.
- A documented way to fork, experiment and upstream an extension.

The ecosystem should reward an implementation that understands PKF without importing Core. Independent implementations are evidence that the owner's objective has been achieved.

---

## 10. The new document set

I would reorganize the documentation around independently implementable contracts. This also addresses the repeated definitions and conflicting algorithms in 0.17.

### 10.1 PKF 0.18 suite

**[restructure]**

| Document | Principal contents | Source |
|---|---|---|
| `pkf-essentials-0.18.md` | One-page guarantee, examples and adoption | Existing Essentials |
| `pkf-0.18.md` | Thesis, invariants, levels, claims, versioning | Suite §§1–6 |
| `pkf-0.18-files.md` | Physical files, note syntax, lossless editing, links and navigation | F §§3–11, 13 and restored appendices |
| `pkf-0.18-records.md` | Records, representations, references, identity, provenance, assets and parts | F §§5, 10, 12, 14 and T §8 |
| `pkf-0.18-types.md` | Local types, values, defaults, validation, schema projection | T §§2–7, 9 |
| `pkf-0.18-contracts.md` | Versioned shared interfaces, bindings, discovery, pack distribution and migration | T §10 and new application-contract design |
| `pkf-0.18-query.md` | Query AST, comparison, pagination, portable saved views | Q §§2–7 |
| `pkf-0.18-operations.md` | Requests, preconditions, plans, outcomes, receipts, proposals | O §§1–7 |
| `pkf-0.18-inventory.md` | Logical vault, exact paths, tree grammar, manifests and mode evidence | S §§2–4 |
| `pkf-0.18-storage.md` | Publication, retention, pins, projections and independence | S §§5–6 |
| `pkf-0.18-transfer.md` | Copy, move, archive, snapshots, backups and restoration | S §§7–10 |
| `pkf-0.18-store-sql.md` | `pkf-store/3` DDL, public SQL views and independent procedures | Appendix S rewritten |
| `pkf-0.18-replication.md` | Bases, cursors, moves, tombstones, conflicts and bootstrap | C §2 and O §8.8 rewritten |
| `pkf-0.18-collaboration.md` | Collaborative document semantics, durability, reviews and publication | O §8 rewritten |
| `pkf-0.18-hosts.md` | Obsidian, Git, Agent Skills, mdbase and other profile measurements | H |
| `pkf-0.18-conventions.md` | Optional knowledge, media, action, research and agent conventions | Existing conventions |
| `pkf-0.18-conformance.md` | Runner, claims, diagnostics and evidence | Suite §§3–4 |

These need not all be long prose documents. Several should primarily contain normative tables, schemas and executable examples.

### 10.2 Core r18

**[rewrite]** `engine/core-r18.md` should be the architectural overview and dependency contract.

1. Purpose, architecture and supported claims.
2. Portable libraries.
3. Contexts, vaults, generations and identity.
4. Kernel interfaces.
5. Snapshot, plan and publication protocol.
6. Authority, capabilities and policy.
7. Storage adapters.
8. Projections and incremental maintenance.
9. Runtime, jobs and effect delivery.
10. Module discovery and execution.
11. Folder replication.
12. Collaborative working documents.
13. Transfer, backup and recovery.
14. Hosts, products and deployment profiles.
15. API, SDK and language bindings.
16. Observability, budgets and performance.
17. Conformance, failure testing and model checking.
18. Build order and open decisions.

Keep technology-specific details in companion documents.

| Companion document | Purpose |
|---|---|
| `engine/module-sdk-1.md` | Module ABI, WIT worlds, lifecycle, grants, state classes and testing |
| `engine/application-api-1.md` | Operation catalog and bindings |
| `engine/runtime-1.md` | Jobs, execution, cancellation, leases, deduplication and recovery |
| `engine/storage-adapters-1.md` | Capability interfaces and concrete reference profiles |
| `engine/policy-1.md` | Remote access, sharing, scope evaluation, egress and execution trust |
| `engine/live-1.md` | Specific collaboration engine choice, wire protocol and empirical qualification |
| `engine/replica-1.md` | Concrete folder reconciliation implementation |
| `engine/deployments-1.md` | Local, embedded, node, conventional cloud and edge reference deployments |

#### Application examples

**[new]** Replace speculative application descriptions with end-to-end worked designs.

- `products/personal-wiki.md`
- `products/organization-wiki.md`
- `products/research-library.md`
- `products/design-collection.md`
- `products/pronto.md`
- `products/bookmarks.md`
- `products/datasets-and-ledgers.md`
- `products/agent-context.md`

Each example must declare the type pack, contracts, module set, privileges, physical representation, API usage, offline behaviour and take-out result.

### 10.3 One owner per rule

**[new]**

| Rule | Normative owner |
|---|---|
| What bytes represent | Files and Records |
| What a property means | Types |
| What another application expects | Contracts |
| How a selection is evaluated | Query |
| What a mutation promises | Operations |
| What a publication guarantees | Storage |
| How a vault moves | Transfer |
| How independent file changes reconcile | Replication |
| How captured collaborative edits converge | Collaboration |
| How an implementation performs those duties | Core |

No other document should reproduce a full normative algorithm from this table. It references the owning document and describes its integration.

### 10.4 Carry forward all round-13b fixes

**[edit]** Make this an explicit release checklist.

| Area | Mandatory corrections |
|---|---|
| Files and Query | Restore normative appendices, correct version references, empty-folder predicate and equal-instant SQL ordering |
| Database | Non-null file checks, linked head consistency, pin integrity, byte-class validation and scoped receipts |
| Transactions | Actual read-set revalidation, unrelated-head retry, positive session fencing, durable no-change outcomes |
| Transfer | Pin before approval, drain live inputs, legal frozen transitions, idempotent recovery and uncertain activation handling |
| Snapshots | Verify all objects and inventories, include host/root closure, qualify capacity limits |
| Retention | Object reservations, complete live set, recovery-state coverage, honest history thinning |
| Identity | Portable tombstones and contest resolutions, no identity inferred from content equality |
| Live | Proven bases, actual delivery identities, validated admission, correct editor offsets and recovery evidence |
| Consent | Verify actual approved postimages, refuse unsupported atomic live plans |
| Restore | New generations, retired live documents, fresh peer establishment and stale-work recovery |
| Security | Pre-dispatch authority, bounded execution, explicit historical access and inert imported executable content |

**[cut]** Remove the experimental cross-member live-document replication algorithm from the normative suite until it qualifies. Retain its research notes and fixtures.

---

## 11. Build order

I would change R §14 substantially. Its milestones mix too many independent risks.

The first objective should be to prove that the project can outlive its own implementation. The second should be to prove that two genuinely different applications can share the same engine.

### Milestones

| Milestone | Build | Proof required to advance |
|---|---|---|
| **M0 — Portable specification** | Files, inventory, reference verifier, fixtures, diagnostics | Rust codec and independent reader agree. Opening writes nothing. Narrow edits preserve untouched bytes. |
| **M1 — Storage proof** | Native folder, SQLite plus object directory, independent SQL procedure, verified copy | Exact folder → database → folder and reverse. Independent edit in both. Kill/recover at every publication boundary. |
| **M2 — Checked kernel** | Plans, authority, preconditions, proposals, receipts, recovery, CLI and stable library API | No silent overwrite, duplicate committed effect or stale-authority publication across adversarial execution histories. |
| **M3 — Semantic interoperability** | Types, contract bindings, packs, records, views and query | Two different local schemas implement the same application contract. A third-party reader operates without knowing their field names. Full and incremental projections agree. |
| **M4 — Application proof** | Pronto and a small design collection application | Both use the public Core interfaces. Neither requires direct SQL access or modifications to the general write engine. Removing both leaves independently useful vaults. |
| **M5 — Processing runtime** | Extractors, recipes, job state, effect gateway, provenance and local search | PDF, image, voice and bookmark pipeline survives crashes, provider failure, reprocessing, cancellation and human corrections. |
| **M6 — Node and recovery** | Always-on node, scheduled work, authentication, backup and restoration | Operate with the owner's computer offline, restore independently, settle pending work and refuse stale authority. |
| **M7 — Production database** | PostgreSQL plus object store, snapshots, hardened retention, independent publication and move | Complete fault-injected storage and transfer suite, including object collection races and restoration into a new generation. |
| **M8 — Replication** | Folder replica protocol, disconnection, base tracking, rename/delete handling | Delayed saves, deliberate historical restores, disappearing files, divergent binaries and expired cursors preserve all unresolved versions. |
| **M9 — Multiplayer** | One authenticated collaborative owner, web/native editors, checked agent submissions, whole-branch review | Cross-language convergence, durable acknowledgement, authorization, crash recovery, offline reconnect and exact folder take-out. |
| **M10 — Public extension ecosystem** | Sandboxed SDK, registry, developer tooling and application examples | An independent developer builds and distributes a useful module that passes capability, resource and interoperability tests. |
| **M11 — Additional deployments** | Qualified edge adapter, alternative runtimes and further host bridges | Each adapter passes the same claims and fixtures as its conventional counterpart, with declared limits. |

#### Investigations that should start earlier

**[new]** The milestone order is dependency order. Several bounded feasibility investigations should run well before their production milestone.

| Investigation | Start | Decision |
|---|---|---|
| Automerge admission, offline history and cross-language text offsets | M0–M1 | Collaboration engine and host binding viability |
| Real 10,000-image collection | M1 | Sidecar creation policy, preview cache and catalog indexing |
| Large CSV and JSONL dataset | M1–M2 | Whether writable dense records deserve a first-class profile |
| Pack interoperability with mdbase | M2 | Shared contract artifact reuse and mapping limitations |
| Wasm module written by an unfamiliar developer | M2–M3 | SDK structure and sandbox ergonomics |
| PostgreSQL and S3 publication/collection model | M1 | Store protocol correctness before the physical API freezes |
| Durable Object implementation | After M1 | Chunking, transaction and size limits of an edge profile |

### The most valuable integration fixture

**[new]** Build one deliberately heterogeneous vault that serves as a permanent product benchmark.

| Content | Suggested scale |
|---|---:|
| Personal and organizational notes | 5,000 |
| Design assets | 10,000 |
| Bookmarks | 10,000 |
| Research PDFs | 500 |
| Agent packages, prompts and definitions | 100 |
| Tasks, contacts, projects and journal entries | 5,000 |
| Dataset rows | 100,000 |
| Media files | Mixed images, recordings and video |
| Exceptional cases | Conflicting names, invalid encodings, unavailable roots, large files and held changes |

These are proposed benchmark sizes, not measured capacity claims.

Run the same vault through the following journey.

1. Open it in Obsidian without Core.
2. Use the independent kit to validate it.
3. Add application contracts and queries.
4. Operate it through an agent.
5. Open its design collection.
6. Deploy a selected skill through Pronto.
7. Extract and annotate a research document.
8. Move it onto a personal node.
9. Import it into the database and bucket.
10. Share a selected subset with a collaborator.
11. Co-edit a document and resolve a delayed outside save.
12. Stop the service and independently extract the vault.
13. Open the recovered folder and independently rebuild every portable interpretation.

Record correctness first, then latency, memory, storage growth, write amplification, network cost, recovery time and projection freshness.

If this passes without application-specific exceptions in the kernel, plainkeep has demonstrated something substantial.

---

## Open decisions for the owner

There are five decisions I would leave to the owner. The remaining architectural choices have sufficiently clear recommendations.

| Decision | My recommendation |
|---|---|
| **Should plainkeep actively pursue compatibility with mdbase contracts?** | **Yes.** Adopt compatible published contract artifacts where semantics match. Keep PKF's physical format, safety and hosting advantages. Avoid creating a competing vocabulary unnecessarily. |
| **Should every asset receive a Markdown metadata record immediately?** | **No.** Index existing assets without modification. Materialize portable records when meaningful metadata or references first require them. Offer explicit bulk materialization. |
| **Should financial, research and health-style dense data be a first-release write target?** | **Read-only dataset support first.** Prove actual workload requirements before specifying writable dense records. Keep domain-specific validation in packs and qualified modules. |
| **Should the first hosted service promise end-to-end encryption?** | **No.** Start with a clearly disclosed trusted-service model, strong isolation and user-owned export. Investigate an encrypted profile separately because it changes search, server-side AI, sharing and recovery. |
| **Which applications should prove the architecture?** | **Pronto and a design collection application**, alongside the existing personal wiki. They exercise unusually different demands on the same foundation and will expose assumptions that another note-taking application would leave undiscovered. |

My strongest recommendation is to judge 0.18 by a single architectural question. **Can an independent developer build an application plainkeep's authors never anticipated, use the owner's existing information safely, and subsequently disappear without taking that information with them?**

If the answer is yes, the format, kernel and module architecture are doing their job.

## The request

# Follow-up from the owner, round 13c: from review to design

Thank you for the review. The owner read it and decided: **"Lets follow what astra suggests"** — the next version
(PKF 0.18 / Core r18) will be written from your recommendations. Before that is written, the owner asks you to think
further and give design updates, refactors and additions. Their message, exactly as they wrote it:

````text
Lets follow what astra suggests its the latest most smart model right now. Update the design accordingly. But before that reopen the same codex astra session and ask it to further think trough and give further design updates refactor or additions to perfect the format, core modules and modular design. So it can be really adapted with different levels as we discussed earlier. The core and modules design really needs to be cutting edge built on the best software engineering learnings and latest research. This this can be really a good foundation for personal knowledge base vault, llm wiki, org wiki, catalog/bookmark/collection system, ingesting/processing/pipeline for ai processing and programatic processing, possibel vault compat for apps like my pronto app supporting agent skills (folders with mds and script as a skill), support share ability, a server node, a multiplayer engine, moving the vault to cloude environment db+storage on a server or worker or durable objects etc. and being interoperable with local format so export back form server to local with ease. The core and module architecture needs to be well designed for this composability with the universal format that can cater any kind of use, wether user just using it for notes, or as KB or as llm wiki for shared knowledge context and memory, or just as design collection vault like Eagle app (its a bookamrking and creative collection app we can research its format, also mymind.app or zottero, or raindrop etc..) so either storing meta data as md files or in a db or both in hybrid mode notes + index + binaries (images, videos, voice, pdf etc.) creat ling the best flexibility approach picked for the plainkeep that is just works for the need. And never have to think about a format again or how to store organise notes, or my design collection, or my agent shared context and memory or my agent skills, agent definitions, systems promps, my general saved  prompts collections, my leads data, financial data, health data, my research data, projects, tasks etc. these are all polymorphic but the share the  somewhat same data shape and schema needs and we just reinvent the well at all times about data structure, format and shape, when devs build a new app. The goal is to solve this who don't want to deal with this they just want s universal format, core and modules to extend capabilities and write their own modules if they want and even fork the core to create their own api surface additions, and maybe even PR it back to the origin potentially outsourcing the evolution and growth of the format core and module system and its api surface. That's what we aim for great foundation and primitives for local and serve side data and binaries storage that is interoperable and extendable by design so it does not limit or lock in but gives a great initial starring point or solution. Thats what we aim for thats what we need to a achieve you and Astra knows about software engineering. Design this based on what we have but not exclusively on what we already have we can break it and change it and refactor it if it needs it. Fin-tune and polish the design accordingly to perfection. To bring the best format and core option to the agentic era and the personal software era. Ask astra 6.3 for design and pass this exactly as I wrote as quote from me.
````

Notes from Claude (the controller who will write 0.18 from your answer):

- "different levels as we discussed earlier" = the adoption levels A0 (plain folder: Obsidian, GitHub, any editor)
  to A5 (hosted service on a database + object bucket), lossless moves both ways. See `spec/pkf-0.17.md` and
  `pages/36-every-level.html`.
- "my pronto app": the owner's native macOS vault of agent artifacts (prompts, skills, agents) compiled into Claude
  Code and Codex folders; summarised in `pages/28-landscape-review.md` (row "pronto"). Agent skills in the Claude
  Code / Codex / agentskills sense are folders with a `SKILL.md` plus scripts and references.
- Earlier rounds that bear on this: types and type notes (`spec/pkf-0.16-types.md`), modules and grants
  (`engine/core-r17.md` §6), mdbase comparison (`pages/34-advisor-review.md`, `pages/34-review-response.md`),
  landscape (`pages/28-*.md`), how products are built on Core (`pages/33-building-on-core.html`,
  `pages/36-every-level.html`).
- Same rules as before: read-only in the repo, no git state changes, no `plainkeep` verbs, no `.env` files. You may
  check public sources (Eagle's library format, mymind, Zotero's data model and storage, Raindrop.io API, Agent
  Skills spec, Durable Objects, local-first research, etc.); cite what you checked and say what you could not.

## What to produce

A **design proposal**, not another review. Build on your round-13 review (keep its conclusions unless you now
think otherwise, and say so). Dense Markdown, no filler. Cite repo paths/sections where you change something.
Tag each change **[rewrite] / [restructure] / [edit] / [new] / [cut]**.

1. **The thesis.** In one page: what PKF + Core + modules is, for whom, and the few invariants that make "never
   think about a format again" true across all the uses the owner lists. What stays from 0.17, what breaks.
2. **The universal data model.** One model for polymorphic records (notes, collection items/bookmarks/assets,
   prompts, skills, agent definitions, memory, leads, finance, health, research, projects, tasks): records,
   bodies, properties, types/schemas, relations, attachments/binaries, collections/views, identity, provenance,
   history. How a type is declared, versioned, shared and composed (type packs). Where metadata lives — in the
   Markdown file, in a sidecar, in the index/db, or hybrid — and the rule that picks it per kind (e.g. a
   10,000-image design collection vs. a wiki note vs. a skill folder vs. a CSV-like ledger). Media (images, video,
   voice, PDF): sidecars, derived extracts, thumbnails, embeddings. Compare with Eagle's library format, mymind,
   Zotero, Raindrop, Obsidian Bases, mdbase, Anytype, Tana/Capacities if useful.
3. **Folder-shaped records and agent artifacts.** Skills (folder + `SKILL.md` + scripts), agent definitions,
   system prompts, prompt collections, shared agent memory/context; projection into host folders (Claude Code,
   Codex, others) the way pronto does; executable content and trust.
4. **Storage profiles and levels.** A0–A5 restated with your round-13 split (portability / replication /
   live collaboration / disaster recovery claims). Folder, SQLite file, server node, Postgres + S3, edge workers /
   Durable Objects / D1+R2 (or equivalents). What a storage adapter must implement; the conformance tests; the
   export-back-to-local path.
5. **Core architecture.** The kernel and its primitives (cutting-edge but proven: e.g. event-sourced or
   log-structured state, content addressing, capability-based security, effect systems, deterministic
   reconciliation, CRDTs where they fit, WASM components / WIT for modules, structured concurrency, etc. — choose
   and justify, don't list). Layer map, the API surface (library, CLI, MCP, HTTP/RPC, sync protocol), and how a
   fork adds API surface and upstreams it.
6. **The module system.** Module kinds (types/schema packs, importers/ingesters, processors/pipelines incl. AI and
   programmatic, views, sync/storage adapters, host bridges, agent tools), the module contract and lifecycle,
   sandboxing and grants, versioning and compatibility, composition, distribution/registry, testing. How a
   third party writes one; how the owner's own products (CLI, app, web app, server node, pronto) are just
   compositions of Core + modules.
7. **Pipelines and processing.** Ingestion → extraction → enrichment → indexing (FTS, vectors) → views; jobs,
   idempotency, provenance of derived data, cost/privacy controls, AI providers as modules.
8. **Sharing, multiplayer and server.** Sharing granularity (note, folder, collection, vault), permissions,
   publishing, the server node, multiplayer engine (your round-13 position on Automerge as an optional durable
   workspace), cloud deployment shapes.
9. **Governance and evolution.** Spec process, versioning, conformance suite and kit, extension namespaces,
   how outsiders evolve the format/core/modules and get PRs merged without fragmenting it.
10. **The new document set.** Proposed table of contents for the PKF 0.18 suite and Core r18 (and any new
    documents, e.g. a module spec or type-pack spec), what moves, what is cut. Keep the round-13 fixes in it.
11. **Build order.** Milestones from M0, each with its proof test, ordered so the foundation is proven before
    breadth.

End with "Open decisions for the owner": the few choices you cannot make for them, each with your recommendation.
