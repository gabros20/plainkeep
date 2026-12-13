---
doc: pkf-0.18
title: "PKF 0.18 · Plainkeep Format specification"
kind: spec
status: current
supersedes: pkf-0.17
date: 2026-12-13
---
# PKF 0.18 · Plainkeep Format specification

**Status:** current · **Date:** 13 Dec 2026 · **Supersedes:** [PKF 0.17](pkf-0.17.md)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Page 39 · Design proposal](../pages/39-design-proposal.md) · [Page 39 · Reviews](../pages/39-advisor-review.md) · [Products](../products/README.md)

This document is the **suite**: what plainkeep and PKF are, the eight invariants every rule is judged against, the
levels at which people adopt a vault, the parts PKF is made of and which part owns which rule, the kit, the peers PKF
follows, how versions work, and what changed from 0.17. The rules themselves are in the parts. A person or agent
adopting PKF starts with [PKF Essentials](pkf-essentials-0.18.md), the one-page form. MUST, SHOULD and MAY follow
RFC 2119.

## 1. What plainkeep and PKF are

> Plainkeep is an open system for storing, understanding, processing and sharing personal and organisational
> information.
>
> A vault is an independently usable collection of documents and files. Its records may be described by locally owned
> schemas and understood by applications through shared contracts.
>
> The same vault can be used directly in ordinary editors, embedded into an application, operated by agents,
> synchronised across devices or hosted by a service.
>
> Every application may add capabilities. The owner retains the underlying information and the ability to use it
> independently.

There are four products, each useful on its own:

| Product | What it provides | For |
|---|---|---|
| **PKF** | An open, independently implementable format: this suite and its parts | Anyone with files; application developers; archivists |
| **PKF Kit** | Specifications, schemas, fixtures, validators, reference tools and starter packs (§5, [Conformance](pkf-0.18-conformance.md)) | Implementers, Git repositories, agents |
| **Plainkeep Core** | An embeddable engine that operates a vault safely ([Core r18](../engine/core-r18.md)) | Application, automation and service developers |
| **Applications and modules** | Specific experiences, integrations and workflows built on Core ([Products](../products/README.md), [Module SDK](../engine/module-sdk-1.md)) | People, teams, organisations |

Plainkeep's own CLI, desktop app, node and hosted service are distributions of this infrastructure. Other
applications may adopt any part without adopting plainkeep's product.

**One format for many kinds of information.** Notes, a knowledge base, an LLM wiki and shared agent memory, an
organisation's wiki, bookmarks and design collections, research sources, prompts, agent skills and agent definitions,
tasks, projects, contacts and leads, financial and health records, datasets: these are polymorphic, but they share
the same needs — a record with an identity, properties, an optional body, relations, attachments, a type that says
what it means, and a history of who changed it. PKF does not define a universal schema of every domain's properties
([Records §2](pkf-0.18-records.md)). It defines **thirteen primitives** (entry, blob, record, property, body,
reference, relation, part, attachment, collection, view, revision, derivation), **local types** an owner controls
([Types](pkf-0.18-types.md)), **contracts** that let independent applications understand each other's records
([Contracts](pkf-0.18-contracts.md)), and the rules for composing them. A record is most often one Markdown note; it
can also be an asset with a Markdown description, a folder such as an agent skill, or a row of a dataset
([Records §3](pkf-0.18-records.md)).

**What belongs in the format.** Data, its meaning, and the deterministic functions every implementation must compute
identically: the header value model, the hashes, ids, portable names, both link functions, sections, records and
representations, type and contract validation, the query semantics, the operation outcomes, the inventory and storage
encodings, and the reconciliation outcomes. Each is specified by rules and by normative fixtures (§5). Anything that
depends on time, state or policy — scheduling, indexing, ranking, permissions, retention, transport, module execution,
live documents — belongs to the engine ([Core r18](../engine/core-r18.md)) or the service that runs a vault.

## 2. The eight invariants

Every rule in every part is judged against these. A proposal that breaks one is rejected or the invariant is changed
deliberately, never silently.

| | Invariant | Consequence |
|---|---|---|
| 1 | **The owner can leave.** | A published vault can be recovered as independently readable files, with exact bytes and an explicit inventory ([Transfer](pkf-0.18-transfer.md)). |
| 2 | **Ordinary files remain ordinary.** | Opening a folder requires no enrolment, ids, migrations or background writes. A folder Obsidian opens is already a valid vault. |
| 3 | **Every fact has one authoritative representation.** | The same property is never independently authoritative in Markdown, an SQL row and a plugin database ([Records §3](pkf-0.18-records.md)). |
| 4 | **Meaning is optional and composable.** | Types, conventions and contracts add interpretation progressively, after activation and a preview. Folders never decide meaning. |
| 5 | **Identity, location and content are distinct.** | Renaming, moving and editing do not create a different entity. Identical bytes do not imply identical identity ([Records §4](pkf-0.18-records.md)). |
| 6 | **Every mutation crosses a checked boundary.** | Modules and agents request changes; the engine verifies target, bytes, authority and intended effects ([Operations](pkf-0.18-operations.md)). |
| 7 | **Uncertainty preserves information.** | Conflicting edits, unknown outcomes and unsupported representations survive for resolution. An ambiguous link, a disputed header or an unknown base stops a write or becomes a proposal; nothing is resolved by a silent choice. |
| 8 | **Removing software leaves the user's information useful.** | A missing module removes an experience, a computation or an automation, never the owner's durable information ([Module SDK §7](../engine/module-sdk-1.md)). |

Two standing rules from earlier versions stay with them: **privacy is policy, not format** (who may read or change
what is decided by the engine or service, never by a key in a note), and **host behaviour is measured** (what
Obsidian, Git or another tool does is recorded from tests in a host profile, [Hosts](pkf-0.18-hosts.md)).

## 3. Adoption levels

Levels are **reference configurations**, not capability tiers. They describe how people usually run a vault; what an
implementation actually promises is its claim set (§4.2). An application can be A3 without live editing; a node can be
A4 on SQLite; a hosted service can offer take-out without every client being online.

| Level | Experience | Usual storage | Typical claims |
|---|---|---|---|
| **A0** | Ordinary files: Obsidian, any Markdown editor, GitHub's web view, agents that read `AGENTS.md` | Folder or Git working tree | none required; following Essentials is enough |
| **A1** | Repository with tools: the kit's reference `pkf` script, a CI check | Folder or Git | `files-read`, `files-write`, `store-folder` |
| **A2** | Local engine: Core's CLI and MCP on a laptop | Folder plus a derived index, or a local `sqlite-directory` store | A1 plus `records-read`, `records-write`, `types`, `contracts`, `query-1`, `views`, `transfer-copy` |
| **A3** | Local application: a specialised interface (a knowledge app, a design gallery, pronto), offline | Folder or local database | A2, optionally `live-client` |
| **A4** | Personal or team node: remote access, scheduled jobs, pipelines, backups, replication, optional live documents | Folder, or database plus object directory | A2 plus `replica-folder`, `backup-vault`, optionally `live-authority`, `store-database` |
| **A5** | Hosted service: many users, permissions, collaboration, managed operations | Database plus object storage (`postgres-object`; `edge-object` experimental) | `store-database`, `independent-read`, `transfer-copy`, `transfer-move`, `recovery-service`, optionally `independent-publish`, `live-authority` |

**The guarantee.** Every level reads and writes the same logical vault ([Inventory §2](pkf-0.18-inventory.md)). A
vault moves between any two levels by a verified copy ([Transfer §2](pkf-0.18-transfer.md)) that keeps every byte
and reports every exclusion. Nothing a higher level adds is needed to read or edit the vault at A0: a vault taken out
of A5 is a folder that Obsidian opens and Git can commit.

**Four promises, claimed separately** ([Conformance §2](pkf-0.18-conformance.md)):

| Promise | Meaning | Claims |
|---|---|---|
| **Portability** | Any committed revision can be recovered as ordinary files | `files-read`, `store-folder`, `transfer-copy` to a folder from every claimed store; `independent-read` makes it hold without the implementation |
| **Replication** | Independent changes reconcile without silently losing a version | `replica-folder`, `replica-history` |
| **Live collaboration** | Participants exchange fine-grained edits while working | `live-client`, `live-authority` |
| **Disaster recovery** | The service recovers its working state, receipts and coordination records | `backup-vault`, `recovery-service` |

An implementation can pass portability without implementing the other three.

**Going up.** A0 → A1 adds a script and a CI check, nothing to the notes. A1 → A2 installs Core and turns on features
with a preview. A2 → A4 adds a node. A0–A4 → A5 is an import: the hosted service stores the same bytes, notes and
configuration in its database and other files in its bucket ([Storage §3](pkf-0.18-storage.md)).

**Going down.** A5 → A0 is take-out: a folder, an archive or a self-contained SQLite snapshot with every note, every
file and everything under `plainkeep/`, verified against the revision's tree hash, with an explicit report of
anything excluded and of every piece of work still awaiting resolution ([Transfer §§4, 8](pkf-0.18-transfer.md)).
Take-out MUST be available at any time without a support request, and MUST NOT depend on the service continuing to
run once the export is in hand.

**The independence test.** The movement at [interoperable.md](https://interoperable.md) counts a format only when it
is the tool's working data, in a location the user chooses, readable and writable by other programs. PKF adopts that
test ([Storage §9](pkf-0.18-storage.md)): with plainkeep stopped, an independent program can edit the folder form,
and, with SQL access and the bucket, can read the database form through published views and publish an edit by the
documented exclusive procedure; restarting plainkeep picks the edit up. Online SQL integrations submit checked
requests instead of writing rows.

**Several editors at once.** People and agents can edit one note at the same time in an application, on a node or in
the hosted service ([Collaboration](pkf-0.18-collaboration.md)). The collaborative document is durable working state,
not a second source of truth: what it publishes is ordinary note bytes through the checked write, so A0–A2 tools, Git
and take-out see plain notes. Edits that arrive as whole files from outside — Obsidian without a live binding, a Git
pull, a script, a sync service — are reconciled by [Replication](pkf-0.18-replication.md) against a proven base, and
become a proposal when the base is unknown. An agent's larger change goes on a branch a person reviews.

**Organisations.** A vault may belong to a person or an organisation. The format records who did what (actors and
provenance, [Records §10](pkf-0.18-records.md)); membership, roles and access belong to the service, the Git host or
the engine's policy ([Policy](../engine/policy-1.md)). Take-out carries actors, not access control.

## 4. Parts, claims and owners

### 4.1 The parts

| Part | File | What it defines | Depends on |
|---|---|---|---|
| **Files** | [pkf-0.18-files.md](pkf-0.18-files.md) | The vault folder and its manifest, notes, properties, hashes and the byte precondition, names, links, files that are not notes, sections, the byte-level life of a note, extensions and the write fence; Appendices H, C, N, L, I, R | — |
| **Records** | [pkf-0.18-records.md](pkf-0.18-records.md) | The three layers and thirteen primitives, records and representations (document, asset record, bundle, dataset), identity, assets, bundles and packages, datasets, parts and selectors, collections, provenance and derivations, portable semantic state | Files |
| **Types** | [pkf-0.18-types.md](pkf-0.18-types.md) | Type notes, datatypes and the value grammar, persisted/effective/projected values, defaults and inverses, the JSON Schema projection, templates, changing a type, type versions and migration | Files, Records |
| **Contracts** | [pkf-0.18-contracts.md](pkf-0.18-contracts.md) | Versioned shared interfaces, bindings from local types, discovery, writing through a contract, vocabulary conflicts, packs and the lock, upgrades and migrations, mdbase compatibility | Types |
| **Query** | [pkf-0.18-query.md](pkf-0.18-query.md) | The level-1 filter, ordering, pagination, the captured clock, compilation to SQL, Bases and CEL, portable saved views | Files, Types |
| **Operations** | [pkf-0.18-operations.md](pkf-0.18-operations.md) | Requests, edits, the three checks, outcomes, proposals, branches and receipts, level 1 and level 2 plans, the operation catalog and surfaces, effects and authority, the result envelope | Files, Records |
| **Inventory** | [pkf-0.18-inventory.md](pkf-0.18-inventory.md) | The logical vault, `pkf-tree/2`, the folder encoding, what a round trip keeps, capture consistency | Files |
| **Storage** | [pkf-0.18-storage.md](pkf-0.18-storage.md) | Revisions and lineage, placement and physical profiles, publication, authority and fencing, retention and collection, projections, public read views, the independence test, hosting reservations | Inventory, Operations |
| **Transfer** | [pkf-0.18-transfer.md](pkf-0.18-transfer.md) | Copy, move, archives and exports, snapshots, backups and service recovery, restore and generations, history and unresolved work in a take-out, the round-trip proof | Inventory, Storage |
| **Store-SQL** | [pkf-0.18-store-sql.md](pkf-0.18-store-sql.md) | The `pkf-store/3` physical profile: tables, constraints, procedures, `pkf_v1_*` views, backend limits | Storage |
| **Replication** | [pkf-0.18-replication.md](pkf-0.18-replication.md) | Replicas and their state, change detection, three-way reconciliation with proven ancestry, renames and deletes, unresolved versions, bootstrap, carriers | Inventory, Storage, Operations |
| **Collaboration** | [pkf-0.18-collaboration.md](pkf-0.18-collaboration.md) | Collaborative documents, eligibility and editor bindings, the document owner and admission, roles and agents, checked edits in a live document, publication, branches and review, recovery, authorisation and history, offline commitments | Operations, Storage, Replication |
| **Hosts** | [pkf-0.18-hosts.md](pkf-0.18-hosts.md) | Measured host profiles: `obsidian`, `git`, `markdown` and `tolaria`, `mdbase`, `agent-skills`; adding a profile | Files, Records |
| **Conventions** | [pkf-0.18-conventions.md](pkf-0.18-conventions.md) | Optional conventions: `knowledge`, `action`, `media`, `agent`, `collection`; `evidence` deferred | Files, Records, Types |
| **Conformance** | [pkf-0.18-conformance.md](pkf-0.18-conformance.md) | Claims, the kit, vectors and fixtures, the runner protocol, claim records, the diagnostics registry, proposals, namespaces and contribution | all |

Capabilities 0.17 is retired: replication moved to Replication, the reserved `records` capability became Records'
datasets, writable bundles became Records' bundles. Every outline is fixed in [Page 39 · Decisions](../pages/39-review-response.md).

### 4.2 Claims

An implementation states what it conforms to in a machine-readable **claim record** ([Conformance §6](pkf-0.18-conformance.md)):
the implementation's artifact digest, the suite and part versions, the claims with their profiles and limits, the
environment, and the digest of the runner's report. "PKF compatible" without a claim set and evidence is not a claim.

| Claim | Owner | Promise |
|---|---|---|
| `files-read`, `files-write` | Files | Reads every vault as Files says; creates notes canonically and makes narrow writes that keep untouched bytes |
| `records-read`, `records-write` | Records | Serves records in every stable representation; writes them without breaking representation rules |
| `types` | Types | Validates type notes, values, defaults, inverses; computes the JSON Schema projection |
| `contracts` | Contracts | Resolves bindings, validates and writes through contracts, installs packs with the lock |
| `query-1`, `views` | Query | Evaluates the level-1 filter and ordering exactly; reads and writes portable saved views |
| `store-folder` | Inventory | Reads and writes the folder encoding |
| `store-database` | Storage | Reads and publishes the database encoding with its declared guarantees |
| `transfer-copy`, `transfer-move` | Transfer | Verified copy between encodings; the move state machine |
| `independent-read`, `independent-publish` | Storage | An outside program can read through the public views, and publish by the exclusive procedure |
| `replica-folder`, `replica-history` | Replication | Folder replicas reconcile without losing a version; history-backed bases |
| `live-client`, `live-authority` | Collaboration | Joins collaborative documents; owns them, admits changes and publishes |
| `backup-vault`, `recovery-service` | Transfer | Vault backups that restore exactly; service recovery into a fresh generation |

A claim is qualified by **profiles** (`kind:name@version`): the host it was measured beside (`host:obsidian@1.12`,
`host:git`, `host:agent-skills`), the conventions and packs it implements (`convention:media@0.18`), the
representations, store profiles, query targets, carriers and archive formats it covers, and the Operations level
(`operations:level-2`). Conventions and host profiles are therefore profiles of claims, not claims of their own
([Conformance §2](pkf-0.18-conformance.md)). A claim without runner evidence is a statement of intent and says so.

### 4.3 One owner per rule

Each kind of rule has one normative owner. Any other document references the owner and describes only how it
integrates; it never restates the algorithm.

| Rule | Owner |
|---|---|
| What bytes represent | Files, Records |
| What a property means | Types |
| What another application expects | Contracts |
| How a selection is evaluated | Query |
| What a mutation promises | Operations |
| The logical vault and what a round trip keeps | Inventory |
| What a publication guarantees | Storage |
| How a vault moves, is backed up and restored | Transfer |
| How independent file changes reconcile | Replication |
| How captured collaborative edits converge and publish | Collaboration |
| How an implementation performs those duties | [Core r18](../engine/core-r18.md) and its companion documents |

### 4.4 Diagnostics

Every diagnostic has a stable kebab-case code, one owning part, a severity (`error`, `warning`, `info`) and an effect
(`hold`, `refuse`, `report`). Each part lists its codes; the registry is [Conformance §7](pkf-0.18-conformance.md)
and the kit's generated `diagnostics/registry.json` (Conformance §7.4 lists every code and its one owner). A code moves with its rule when a rule changes parts, and is never reused
with a different meaning.

## 5. The kit

The kit is what an independent implementer, an A1 repository or an agent needs. It lives in its own public repository,
versioned with the suite; its full layout and the runner protocol are in [Conformance §§3–5](pkf-0.18-conformance.md).

| Item | What it is |
|---|---|
| `specs/`, `schemas/` | This suite and its parts; JSON Schemas for claim records, contracts, bindings, packs, saved views, recipes and module manifests |
| `vectors/<area>/` | Normative vectors per area (files, inventory, types, contracts, operations, query, transfer, storage, replication, collaboration, modules) |
| `fixtures/` | Positive and negative fixtures, malformed corpora, the round-trip fixture of [Transfer §9](pkf-0.18-transfer.md) and the heterogeneous benchmark vault |
| `runner/` | A black-box runner that drives an implementation and writes a claim record's evidence |
| `reference/` | A small reference reader and verifier, independent of Core, and the A1 `pkf` script (Python standard library only), which reads and writes the folder form and a local `sqlite-directory` store |
| `diagnostics/registry.json`, `claims/`, `examples/` | The diagnostics registry ([Conformance §7](pkf-0.18-conformance.md)), example claim records, worked example vaults |
| `starter/` | Starter packs (knowledge, action, media, agent, collection) and a starter vault |

Vectors are normative: where the text and a vector disagree, that is a defect in the suite.

## 6. Peers

PKF adopts what other projects do **when it is better or equal and costs none of the invariants (§2)**; otherwise it
records the divergence in a host profile and keeps its own rule.

| Peer | What PKF takes | What it does not take, and why |
|---|---|---|
| [interoperable.md](https://interoperable.md) and its signers | The test for counting a format (§3, Storage §9) | — |
| [mdbase](https://mdbase.dev) 0.3 | Claim records and separately claimed parts; the operation vocabulary and envelope; structured predicates, total ordering and a captured clock; exact `---` fences; the pack lock; **data contracts and field maps**, pursued for compatibility ([Contracts §9](pkf-0.18-contracts.md)) | Path-derived types; a required root marker; a link tiebreak that differs from Obsidian; JSON Schema as the authored form; a second authoritative set of projected records |
| Obsidian (Properties, Bases, JSON Canvas, Templates) | The value model, link resolution, templates; Bases as a native compile target for saved views | Liberal header closers are recorded, not adopted |
| Git and GitHub | History, sharing and review: commits as provenance, pull requests as proposals | — |
| [Agent Skills](https://agentskills.io/specification) (Claude Code, Codex) | A skill folder is a recognised native bundle with no PKF key ([Records §6](pkf-0.18-records.md), [Hosts §6](pkf-0.18-hosts.md)) | Executing anything on recognition |
| [Ink & Switch](https://www.inkandswitch.com): [Automerge](https://automerge.org), Patchwork, [local-first software](https://www.inkandswitch.com/essay/local-first/), Cambria | Automerge as the first collaboration engine; branches reviewed by a person; local-first commitments as a separate, testable claim ([Collaboration §12](pkf-0.18-collaboration.md)) | An Automerge document as the stored form of a note; a particular automerge-repo or samod generation as the architectural boundary ([Live](../engine/live-1.md)); Keyhive and Cambria are watched |
| W3C [PROV](https://www.w3.org/TR/prov-o/), [Web Annotation](https://www.w3.org/TR/annotation-model/), [CSV on the Web](https://www.w3.org/TR/tabular-metadata/) | Provenance of derivations; selectors for parts of records and media; dataset schemas | Full RDF serialisations |
| Eagle, mymind, Zotero, Raindrop, Tana, Anytype | Asset records beside originals, capture-first flows, smart collections, linked versus stored attachments, supertag-like contracts ([Products](../products/README.md)) | Proprietary libraries as the only representation; meaning that exists only in a service's inference |
| [WebAssembly components and WIT](https://component-model.bytecodealliance.org/design/wit.html), [The Update Framework](https://theupdateframework.io/) | The module execution interface and registry signing ([Module SDK](../engine/module-sdk-1.md)) | — |

## 7. Versions

Four version systems move independently:

| Version | Governs | Example |
|---|---|---|
| **PKF** (this suite, `0.18`) | Portable bytes, semantics and conformance rules | A new representation or a changed header rule |
| **Core API** | Application operations and runtime interfaces ([Application API](../engine/application-api-1.md)) | A new operation in the catalog |
| **Module and contract versions** | Independently evolving domain behaviour and interfaces | `org.plainkeep.contract.bookmark@1.0.0` → `@2.0.0` |
| **Store profile** | A physical database layout | `pkf-store/2` → `pkf-store/3` |

Changing an embedding provider, adding a gallery view or shipping another UI does not change PKF. A module SDK release
never changes how an unmodified vault is read. Every part of suite 0.18 is at 0.18. A vault's manifest names the
suite version it was written for ([Files §4](pkf-0.18-files.md)). Until 1.0, a minor version may change any rule; a
reader MUST read a vault written for an earlier 0.x version and report what it could not interpret, and MUST NOT
rewrite a vault to a newer version without a preview. Foundational wire formats (Files, Inventory, `pkf-tree/2`, the
store profile) need a second independent implementation or a clean-room reader before 1.0
([Conformance §8](pkf-0.18-conformance.md)).

## 8. Changes from 0.17

0.18 follows round thirteen: two reviews of 0.17 (Fable 5.2, Codex Astra 6.3), Astra's design proposal and the owner's
decision to follow it ([Page 39](../pages/39-review-response.md), R158–R242). Nothing about how an ordinary note is
written changed; what changed is the model above it, the storage and reconciliation protocols, the engine and the
module system.

**A universal data model.** Records over files: three layers, thirteen primitives, five representations (documents,
asset records, bundles, datasets, dataset rows), one authoritative home for every fact, contracts between applications,
portable semantic state under `plainkeep/` (R163–R190).

**Storage rewritten around revisions.** Inventory, Storage, Transfer and Store-SQL replace one Storage part; revisions
with generations; physical profiles; the adapter contract; a publication protocol that revalidates read sets; collection
with reservations (concurrent collection cut); copy before move and a move state machine; public `pkf_v1_*` views;
`pkf-store/3` (R191–R208).

**Replication and collaboration separated.** Folder replication is its own protocol that never infers a base from
nearby bytes and never treats a restore as an echo; collaboration is a separate component with admission before
persistence, metadata outside the CRDT, whole-branch review and an explicit publication record (R225–R235). Fixes
Fable C1, C2 and Astra C1–C6.

**Engine and modules.** A smaller kernel, one write protocol, capability handles and an effect vocabulary, an operation
catalog instead of one-verb-one-tool, WebAssembly components for modules, typed capability dependencies, state
classes, recipes for pipelines, and governance for outside contributors (R209–R223, R236–R242).

| Part | 0.17 → 0.18 |
|---|---|
| Files | Appendices restored (lost in 0.17); identity and provenance moved to Records; extension fencing at the smallest safe scope; new `plainkeep/` folders |
| Records | New: the data model, representations, identity, assets, bundles (from Types 0.16 §8 and Capabilities §4), datasets (from Capabilities §3), provenance (from Files §14) |
| Types | 0.16 → 0.18: `version` and `implements`; vocabulary rule rewritten; bundles and collections to Records; packs and lock to Contracts |
| Contracts | New: contracts, bindings, packs and the lock, mdbase compatibility |
| Query | Round-13 SQL fixes; compiles to the public views; saved views |
| Operations | Live documents moved to Collaboration; operation catalog; effects; read-set revalidation; scoped request ids; approval binds the result |
| Inventory | New: from Storage 0.17 §§2–4, 8, with the round-trip table and capture consistency |
| Storage | Rewritten: revisions, profiles, publication, fencing, collection, projections, public views, hosting |
| Transfer | New: from Storage 0.17 §§7, 9–10, with copy first, the move state machine, generations and the round-trip proof |
| Store-SQL | New: `pkf-store/3` (from Storage 0.17 App. S, hardened) |
| Replication | New: from Capabilities 0.17 §2 and Operations 0.17 §8.8, rewritten |
| Collaboration | New: from Operations 0.17 §8, rewritten; cross-member live replication and Obsidian live joining are research notes |
| Hosts | `agent-skills` profile; Obsidian live joining now a research note; mdbase contract compatibility |
| Conventions | `agent` and `collection` conventions |
| Conformance | New: claims, kit, runner, claim records, registry, proposal process |
| Capabilities | Retired |
