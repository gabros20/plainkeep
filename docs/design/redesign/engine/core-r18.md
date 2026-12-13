---
doc: core-r18
title: "Core r18 · plainkeep-core engine design"
kind: engine
status: current
supersedes: core-r17
date: 2026-12-13
---
# Core r18 · plainkeep-core engine design

**Status:** current · **Date:** 13 Dec 2026 · **Implements:** [PKF 0.18](../spec/pkf-0.18.md) · **Replaces:** [Core r17](core-r17.md)

**See also:** [PKF Essentials 0.18](../spec/pkf-essentials-0.18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Page 39 · Design proposal](../pages/39-design-proposal.md) · [Page 39 · Reviews](../pages/39-advisor-review.md) · companions: [Module SDK 1](module-sdk-1.md) · [Application API 1](application-api-1.md) · [Runtime 1](runtime-1.md) · [Policy 1](policy-1.md) · [Storage adapters 1](storage-adapters-1.md) · [Live 1](live-1.md) · [Replica 1](replica-1.md) · [Deployments 1](deployments-1.md) · parts: [Files](../spec/pkf-0.18-files.md) · [Records](../spec/pkf-0.18-records.md) · [Types](../spec/pkf-0.18-types.md) · [Contracts](../spec/pkf-0.18-contracts.md) · [Query](../spec/pkf-0.18-query.md) · [Operations](../spec/pkf-0.18-operations.md) · [Inventory](../spec/pkf-0.18-inventory.md) · [Storage](../spec/pkf-0.18-storage.md) · [Transfer](../spec/pkf-0.18-transfer.md) · [Store-SQL](../spec/pkf-0.18-store-sql.md) · [Replication](../spec/pkf-0.18-replication.md) · [Collaboration](../spec/pkf-0.18-collaboration.md) · [Hosts](../spec/pkf-0.18-hosts.md) · [Conventions](../spec/pkf-0.18-conventions.md) · [Conformance](../spec/pkf-0.18-conformance.md)

Plainkeep is four products, each useful alone: **PKF**, the open format; **PKF Kit**, its specifications, schemas,
fixtures, validators, reference tools and starter packs; **Plainkeep Core**, an embeddable engine; and the
**applications and modules** built on them ([Suite §1](../spec/pkf-0.18.md)). This document is Core's architectural
overview and dependency contract. It says what Core is made of, what each layer may depend on, how a change travels
from a request to a published revision, and which companion document holds the technology detail of each part.

Core is **one way to run PKF, not a requirement**. A vault at A0 (files only) or A1 (files plus the kit's `pkf`
script) needs no Core, and everything Core adds can be taken away again without losing information
([Suite §3](../spec/pkf-0.18.md)). The adoption levels A0–A5 are reference configurations; what an implementation
promises is its set of claims ([Conformance §2](../spec/pkf-0.18-conformance.md)), and Core publishes a claim record
for each release (§17).

Five sentences carry the design:
1. **The bytes are the vault.** A complete current snapshot (an inventory plus the exact bytes it names) is always
   independently authoritative. Indexes, logs, collaborative working state and replica state are either rebuildable
   or explicitly classified operational state; none of them is a second source of truth (§5.1).
2. **A small kernel.** The kernel owns snapshots, plans, authority, commit, recovery, policy, receipts and capability
   enforcement, and nothing else. Types, contracts, the index, jobs, transfer, replication and live collaboration are
   optional services above it; storage engines are trusted adapters below it (§§2, 4).
3. **One write protocol.** Every mutation, from a person, an agent, a module, a replica, a collaborative document or
   a transfer, is a plan that crosses the same checked boundary and ends in a durable receipt and a change envelope
   (§5).
4. **Capabilities, not ambient access.** Extensions receive scoped handles; the effect class of every operation is
   fixed by its descriptor and cannot be weakened by a surface or a manifest (§§6, 10, 15).
5. **Uncertainty preserves information.** When Core cannot prove a base, an owner, a completion or a destination, the
   outcome is a proposal, a hold or `unknown`, never a guess (§§5, 9, 11, 12, 13).

Nothing in this revision has run as Core, except where a measurement or test is cited. Everything that rests on the
new storage protocol, the module runtime, folder replication or collaborative documents is `staged` until the
milestone that proves it (§18).

**Decisions.** This revision folds in the decisions of [Page 39](../pages/39-review-response.md), R158–R242, at engine
level. The decisions of [Page 34](../pages/34-review-response.md) (R98–R139) and [Page 37](../pages/37-live-editing-decisions.md)
(R140–R157) still bind unless a Page 39 decision changes them. §19 lists every change from r17 with its decision.

**Prototypes and evidence.** Their fixtures migrate into the PKF Kit's `vectors/<area>/` in M0 (§18); until then the
folders below are the evidence this document cites. Rows marked *record* are kept as history; the features they
tested are retired.

| Folder | Covers |
|---|---|
| `proto/kernel/`, `proto/rust/` | Python reference; Rust codec, kernel and benchmarks |
| `proto/sandbox/` | Wasmtime components, 15 tests (the module runtime's starting point, [Module SDK §5](module-sdk-1.md)) |
| `proto/obsidian/` | The real-Obsidian oracle (1.14.4) |
| `proto/sync2/`, `proto/extract/` | Two machines; OCR and speech |
| `proto/ios-probe/` | Obsidian mobile file APIs under kills (iPhone 13 mini, Obsidian 1.15.1) |
| `proto/review3/` | Custody and plans, the operation log and phone, citations and egress (tables and transitions: *record*) |
| `proto/review4/` | Retention and verified plans, carrier-mode sync and forks, backups, the Files grammar and kit, 100k scale, projections and policy (tables contract: *record*) |
| `proto/real/` | Obsidian on macOS and iOS, iCloud Drive, Linux file systems and power loss, Git and vim, Typora, Cursor and Safari |
| `proto/review5/` | Records from bytes, arrivals, naming, resolution and the plan gate; path plans, the write owner and attention counts; the library and behaviour keys; link-click and rename experiments (managed-mode histories: *record*) |
| `proto/review6/` | Both link functions and the header value model against real Obsidian; the library with Obsidian's Templates and Daily notes; identity and carrier mode; portable names and Git; the plugin as a bridge and the safe write route |
| `proto/review7/` | Checked write and bridge, action targets and names, codec and clean-room reader (`cleanroom/`), carrier model, activation and lifecycle (table views: *record*) |
| `SCRATCH/r12/storage/` | The `pkf-store/2` exercises on SQLite 3.54.0 and PostgreSQL 17.11 (schema, independent publication, stale swap, rebuild identity, constraints, races, backup), and the round-13b reproductions of the frozen-head, null-entry, dangling-pin and session-release defects that `pkf-store/3` fixes |

Library and platform facts (Automerge, Wasmtime and WIT, SQLite, PostgreSQL, Cloudflare limits, TUF) are cited where
they are used, from the sources in [Page 39 · Design proposal](../pages/39-design-proposal.md); they come from
documentation, not from a run.

## 1. Purpose, architecture and supported claims

### 1.1 What Core is for

One engine that every plainkeep host embeds: the CLI and local MCP server, desktop and mobile applications, the
Obsidian bridge plugin, the always-on personal node, the hosted service and its workers, agents (through the
operation catalog on any surface) and the applications others build. Core reads, validates, indexes, queries and
changes a vault; stores it as a folder or in a database plus object storage; copies and moves it between the two;
reconciles independently edited folder replicas; lets several people and agents edit one note at once through a
collaborative working document; runs modules and processing pipelines under capabilities and budgets; and backs up
and recovers all of it.

Core does not define the format. Every rule about what bytes mean, what a mutation promises or what a publication
guarantees belongs to a PKF part (§1.4). Core says how an implementation performs those duties. **Where Core and a
part differ, the part is right and Core has a defect.**

**The eight invariants as engine obligations.** Every rule in this document is judged against the eight invariants
of [Suite §2](../spec/pkf-0.18.md). The table says how Core keeps each one and where.

| Invariant | What Core does to keep it | Where |
|---|---|---|
| 1. The owner can leave | Verified copy in both directions before any move; take-out always available without a support request and verifiable with the Kit alone; service recovery separate from take-out | §13 |
| 2. Ordinary files remain ordinary | Opening a vault writes nothing; no engine data in notes; device state outside every carried folder; bytes never re-serialised in transfer | §§3.5, 5, 13 |
| 3. Every fact has one authoritative representation | Hybrid persistence: one published revision per lineage; projections rebuildable and integrity-checked; no editable authoritative copy in a cache, a CRDT or a decoded row | §§5.1, 8 |
| 4. Meaning is optional and composable | Types, contracts and packs are optional services and passive data; an unsupported contract or representation fences only its own scope | §§2, 10 |
| 5. Identity, location and content are distinct | The identity table: path, record id, raw hash, content hash, tree hash, revision, interpretation digest, derivation key; equal bytes never imply equal identity | §3.7 |
| 6. Every mutation crosses a checked boundary | One write protocol; plans with read sets, preconditions, owner and term; capability handles instead of ambient access | §§5, 6 |
| 7. Uncertainty preserves information | Unknown bases become proposals; unknown completions are `unknown`; uncertain destinations leave the source frozen; unreadable engine files are evidence | §§5, 9, 11, 13 |
| 8. Removing software leaves the information useful | State classes: every durable module output is classified; portable data and portable semantic state survive take-out; uninstall asks about durable state | §§3.6, 10 |

### 1.2 Architecture at a glance

```
                               PRODUCTS
     CLI · MCP · desktop · mobile · web · Obsidian bridge · node · hosted service · Pronto · design collection
                                    │  operation catalog (application-api-1)
                          APPLICATION SERVICES
            commands · queries · pipelines · sharing · agents · host projection
                                    │
                         OPTIONAL CORE SERVICES
      types · contracts · index · jobs and effects · transfer · replica · live · module runtime
                                    │  kernel interfaces (§4)
                                  KERNEL
   snapshots · plans · authority · commit · recovery · policy · receipts · capability enforcement · attention
                                    │  adapter interfaces (§4.3)
                          TRUSTED HOST ADAPTERS
   filesystem (custody) · SQL (SQLite, PostgreSQL) · object storage · clock · identity · lease · host bridge
                                    │
                           PORTABLE LIBRARIES
          pkf-codec · pkf-tree · pkf-model · pkf-schema · pkf-query     (pure; no I/O, no clock)
```

Dependencies point **downward and toward interfaces**. The portable libraries depend on nothing in Core. The kernel
depends on the portable libraries and on adapter interfaces, never on a concrete adapter. Optional services depend on
kernel interfaces. Application services depend on services and the kernel through the operation catalog. Products
compose all of these and are the only place a concrete adapter is chosen (§14). Modules, first-party or third-party,
see only the SDK's capability handles (§10).

**What moved out of the kernel.** r17's kernel owned the codec's results, both stores, plans and custody, the
Operations engine, the index, Files validation, transfer, egress policy, the module host and the attention queue.
r18 keeps in the kernel only what correctness needs privileged coordination for:

| r17 kernel component | r18 home | Why |
|---|---|---|
| Codec | Portable library `pkf-codec` (§2) | Pure; replaceable by an independent implementation checked by the Kit runner |
| Native and database stores | Trusted adapters `plainkeep-store-fs`, `plainkeep-store-sql` behind the storage capability interfaces (§7) | The kernel never manufactures stronger consistency than an adapter declares |
| Operations engine: plans, checks, outcomes, proposals, receipts, fencing | Kernel (§5) | Needs privileged coordination |
| Index, graph, lookup, bindings | Optional service `plainkeep-index` (§8) | Rebuildable projections |
| Files validation | `pkf-codec` (syntax and Files diagnostics) plus the index (incremental inventory checks) | Pure checks plus a projection |
| Transfer | Optional service in `plainkeep-kernel`'s transfer module (§13), driven through the adapter interfaces | Needs pins and authority, not a private store API |
| Egress policy, grants | Kernel policy (§6); evaluation detail in [Policy](policy-1.md) | Authorisation decisions are kernel decisions |
| Module host and jobs | Optional service `plainkeep-runtime` (§§9, 10); the effect gateway stays in the kernel | Effects are fenced at the kernel boundary |
| Write route and owner | Kernel (§5.10) with host-bridge adapters | Owner checks are commit checks |
| Attention queue | Kernel (§4.5) | One queue for every service |

### 1.3 Supported claims

Core makes claims, not levels. Each claim is one of the set fixed by [Conformance §2](../spec/pkf-0.18-conformance.md);
a claim record states its profile, limits, implementation version and runner evidence. A claim without runner evidence
is a statement of intent and says so. Core's first claim record is published at the end of M0, for `files-read` and
`files-write` only.

| Claim | Owning part | What Core provides | Crate or service | Milestone |
|---|---|---|---|---|
| `files-read`, `files-write` | [Files](../spec/pkf-0.18-files.md) | The codec: header and value model, raw/content hashes, canonical serialisation of a new note, narrow writes keeping list style, names, both link functions, sections, ids, diagnostics | `pkf-codec` | M0 |
| `records-read` | [Records](../spec/pkf-0.18-records.md) | Representations `document`, `asset-record` (transient and materialised), `bundle` (reading and projection), `dataset` (reading) | `pkf-model`, `plainkeep-index` | M3 (datasets read-only) |
| `records-write` | Records | Writes of `document` and `asset-record`; `bundle` writes only through whole-folder custody (§5.8); `dataset-row` experimental | kernel, `pkf-model` | M3; `dataset-row` after measurement at 10⁴, 10⁵, 10⁶ rows |
| `types` | [Types](../spec/pkf-0.18-types.md) | Type notes, datatypes, defaults, inverses, JSON Schema projection, templates, `version`, `implements` | `pkf-schema`, `types` service | M3 |
| `contracts` | [Contracts](../spec/pkf-0.18-contracts.md) | Contracts, bindings, packs and the lock, three-way upgrades, mdbase-compatible artifacts | `pkf-schema`, `contracts` service | M3 |
| `query-1`, `views` | [Query](../spec/pkf-0.18-query.md) | The level-1 filter, ordering, pagination, compilation to SQL, Bases and CEL; saved views | `pkf-query`, `plainkeep-index` | M3 |
| `store-folder` | [Inventory](../spec/pkf-0.18-inventory.md) | The `folder` profile: native files plus device SQLite | `plainkeep-store-fs` | M1 |
| `store-database` | [Storage](../spec/pkf-0.18-storage.md) (schema: [Store-SQL](../spec/pkf-0.18-store-sql.md)) | `pkf-store/3` in the `sqlite-directory` profile (M1) and `postgres-object` (M7) | `plainkeep-store-sql` | M1, M7 |
| `transfer-copy` | [Transfer](../spec/pkf-0.18-transfer.md) | Verified copy in both directions; archives; SQLite snapshot export | transfer service | M1 |
| `transfer-move` | Transfer | The move state machine with fencing | transfer service | M7 |
| `independent-read`, `independent-publish` | Storage | Core passes the independence test as the system under test; its stores are readable and publishable by a program with no plainkeep code | `plainkeep-store-sql` | M1 (SQLite), M7 (PostgreSQL) |
| `replica-folder`, `replica-history` | [Replication](../spec/pkf-0.18-replication.md) | Folder replicas with durable bases, incarnations, deletion records and pending versions | `plainkeep-replica` | M8 |
| `live-client`, `live-authority` | [Collaboration](../spec/pkf-0.18-collaboration.md) | The document owner and admission (`live-authority`); the client library (`live-client`) | `plainkeep-live` | M9 |
| `backup-vault` | Transfer | Verified vault backups (folder and database) | transfer service | M6 |
| `recovery-service` | Transfer | Service recovery backups restored into a fresh generation | transfer service | M6 (node), M7 (hosted) |

The four promises are separate ([Suite §4](../spec/pkf-0.18.md), [Conformance §2](../spec/pkf-0.18-conformance.md)):
portability (`files-read`, `store-folder` and `transfer-copy` to a folder, for every store profile claimed),
replication (`replica-folder`), live collaboration (`live-client`, `live-authority`) and disaster recovery
(`backup-vault`, `recovery-service`). Operations owns no claim: its levels are required by `files-write` and
`records-write`, and level 2 is a profile. Host profiles and conventions are claim profiles (`host:obsidian@…`,
`convention:media@0.18`), not claims. Core can pass the first without the others, and every product states which
it offers (§14.7).

**Not claimed.** Core claims nothing for the `edge-object` profile until it passes the same qualification suite
(§7.8, M11), and nothing for writable datasets, cross-member collaborative replication, Obsidian live joining or
end-to-end encryption (§18.5).

### 1.4 One owner per rule

Each normative rule has one owner. Core implements; it does not restate.

| Rule | Owner | Core's part |
|---|---|---|
| What bytes represent | Files, Records | §2 (`pkf-codec`, `pkf-model`) |
| What a property means | Types | §§2, 10 (`types` service) |
| What another application expects | Contracts | §§2, 10 (`contracts` service) |
| How a selection is evaluated | Query | §§2, 8 |
| What a mutation promises | Operations | §5 |
| What the logical vault is and what a round trip keeps | Inventory | §§2, 13 |
| What a publication guarantees | Storage | §§5, 7 |
| How a vault moves | Transfer | §13 |
| How independent file changes reconcile | Replication | §11 |
| How collaborative edits converge and publish | Collaboration | §12 |
| What a host does and is measured to do | Hosts | §14 |
| How an implementation performs those duties | Core and its companions | this document |

The companion documents are version 1. Each holds the technology detail of one area; this document summarises it
and references the section.

| Companion | Holds | Summarised in |
|---|---|---|
| [Module SDK 1](module-sdk-1.md) | Trust classes and kinds, `module.json`, lifecycle, WebAssembly components and WIT, composition, state classes, distribution, developer experience | §10 |
| [Application API 1](application-api-1.md) | The operation catalog, the record API, surfaces and bindings, context for agents, forks, versioning | §15 |
| [Runtime 1](runtime-1.md) | Structured concurrency, jobs, effects, attempts and leases, recipes, derivations, media, search and AI providers, budgets, failure semantics | §9 |
| [Policy 1](policy-1.md) | Principals and roles, grants and capability handles, effects and egress, executable content trust, sharing, remote surfaces, audit | §6 |
| [Storage adapters 1](storage-adapters-1.md) | Capability interfaces, declared guarantees, the native filesystem adapter, SQL adapters, object stores, the edge adapter, qualification | §7 |
| [Live 1](live-1.md) | The pinned collaboration stack, the document owner process, wire protocol and admission, editor bindings, working-state storage, qualification | §12 |
| [Replica 1](replica-1.md) | The replica state store, watchers and full reconciliation, the merge engine, carriers in practice, testing | §11 |
| [Deployments 1](deployments-1.md) | Embedded and local, personal node, conventional cloud, Cloudflare edge, operations and migrations | §14 |

## 2. Portable libraries

The portable libraries are pure: no I/O, no clock, no randomness, no global state. Each takes bytes and versioned
rules and returns values and diagnostics. They build for native targets and for WebAssembly, so the same code runs in
the CLI, in a browser, in the Obsidian plugin and inside a sandboxed module. An independent implementer can use any of
them without the kernel, and can replace any of them: the Kit's runner checks Core's libraries and anyone else's with
the same vectors ([Conformance §5](../spec/pkf-0.18-conformance.md)).

| Crate | Responsibility | Normative owner | Depends on |
|---|---|---|---|
| `pkf-codec` | Lossless readers and narrow writers for notes: exact header fences and `fence-disputed`, the YAML value model, the raw hash (SHA-256 of the bytes) and the codec-versioned content hash, the canonical serialisation of a new note, narrow header writes that keep a changed list's flow or block style and every untouched byte, names and collision keys, both link functions (`navigate`, `target`), sections and anchors, ids, Files diagnostics | [Files](../spec/pkf-0.18-files.md) §§5–11 and Appendices H, C, N, L, I, R | nothing |
| `pkf-tree` | The `pkf-tree/2` grammar, canonical inventory hashing, verification of an inventory against bytes, capture receipts, archive primitives (folder, tar, ZIP) and the host-state overlay with its structural ancestors | [Inventory](../spec/pkf-0.18-inventory.md) §§2–6 | `pkf-codec` (names only) |
| `pkf-model` | The semantic record model: the thirteen primitives, the representations (`document`, `asset-record`, `bundle`, `dataset`, `dataset-row`), bundle inventories, dataset descriptors and the CSVW-borrowed `schema.json`, selectors, provenance records, the identity table and the interpretation digest | [Records](../spec/pkf-0.18-records.md) | `pkf-codec`, `pkf-tree` |
| `pkf-schema` | Type notes, datatypes and the value grammar, defaults and inverses, the JSON Schema projection, templates and generated names, contracts, bindings and their resolution, pack manifests and the lock, migration plans | [Types](../spec/pkf-0.18-types.md), [Contracts](../spec/pkf-0.18-contracts.md) | `pkf-codec`, `pkf-model` |
| `pkf-query` | The level-1 query AST, comparison rules, evaluation over in-memory records, total ordering, cursors, saved-view artifacts and compilation to SQL, a Bases filter and CEL | [Query](../spec/pkf-0.18-query.md) | `pkf-model`, `pkf-schema` |

Rules for the portable libraries:
- **Bytes in, bytes out.** A reader never normalises: BOM, CRLF, a lone CR, a missing final newline, YAML spelling,
  comments and unknown syntax survive every read and every narrow write. Transfer and replication never re-serialise a
  note; they move exact bytes ([Inventory §5](../spec/pkf-0.18-inventory.md)).
- **Versioned interpretation.** Every function whose output depends on rules (the content hash, link resolution,
  validation, projections) carries the version of those rules in its result, so that a stored result can be
  recognised as stale (§3.7, §8).
- **No hidden authority.** A library never decides whether a write may happen. It reports what bytes mean and what an
  edit would produce; the kernel decides.
- **Deterministic diagnostics.** The same input produces the same diagnostics in the same order, with the codes the
  owning part registers ([Conformance §7](../spec/pkf-0.18-conformance.md)).

**The interpretation digest.** [Records §4](../spec/pkf-0.18-records.md) defines it as the digest of the codec,
schema, binding and resolver versions under which a record was understood. Core computes it in `pkf-model` as the
SHA-256 of the canonical JSON (Appendix C) of:

```json
{"interpretation": 1,
 "codec": "pkf-codec/0.18.0",
 "resolver": "pkf-resolve/0.18.0",
 "manifest": "sha256:<raw hash of plainkeep/vault.md>",
 "types": {"task": "sha256:<content hash of the type note>"},
 "contracts": {"org.plainkeep.contract.task@1": "sha256:<artifact digest>"},
 "bindings": {"task→org.plainkeep.contract.task@1": "sha256:<binding digest>"},
 "pack_lock": "sha256:<raw hash of plainkeep/lock>"}
```

Only the entries that applied to the record are listed (the record's primary type, the contracts it is bound to,
their bindings). A projection row stores the digest it was computed under; a different digest marks the row stale
(§8.4). This is Core's computation of a Records-owned concept; if Records defines the input set differently, Records
is right.

**Language bindings of the libraries.** The libraries are exposed through PyO3 (Python), napi-rs (Node) and
wasm-bindgen (browser, Obsidian, sandboxed modules), as in r17. The Python reference in `proto/kernel/`, the clean-room
reader in `proto/review7/cleanroom/` and the Kit's `pkf` script remain independent implementations that the runner
compares with the Rust libraries (§17.1).

**Dependency rules for the whole workspace** (enforced by the build, §17.6):
- The portable libraries depend on nothing outside themselves and the Rust standard library and their pinned parsing
  dependencies (comrak for Markdown, a YAML reader restricted to the Files value model).
- `plainkeep-kernel` depends on the portable libraries and on the adapter traits it defines; never on
  `plainkeep-store-*`, `plainkeep-index`, `plainkeep-runtime`, `plainkeep-replica` or `plainkeep-live`.
- Optional services depend on the kernel's interfaces (§4.2) and the portable libraries, never on each other's
  internals. A service that needs another service's data asks for it through a capability (for example the replica
  service reads projections through the index's query handle).
- `plainkeep-sdk` re-exports the stable interfaces for applications and modules; nothing below it depends on it.
- `plainkeep-host-*` crates compose products and choose adapters; nothing depends on them.

## 3. Contexts, vaults, generations and identity

### 3.1 Terms

| Term | Meaning in Core | Owner of the definition |
|---|---|---|
| Logical vault | The inventory of entries and the exact bytes they name, independent of encoding | [Inventory §2](../spec/pkf-0.18-inventory.md) |
| Store | One encoding of one vault lineage under one publishing authority: a folder, a `pkf-store/3` database plus its object storage, a SQLite snapshot artifact. A store has a `store_id` | [Storage §2](../spec/pkf-0.18-storage.md) |
| Revision | An event in a lineage, identified by `store_id`, `generation`, `sequence`; carrying `parent_revision`, `vault_tree`, `host_tree`, `root_trees`, `writer_term`, `publication_id`, `published_at` | Storage §2 |
| Generation | A segment of a store's lineage. A restore, a point-in-time recovery or an import that must not be confused with earlier history starts a fresh generation | Storage §2 |
| Context | Where an engine instance works on a store: a folder worktree and, in a Git repository, its branch; or one store in a database | this section |
| Replica, member | A copy of a vault that reconciles with a publishing authority; a member is a replica with a record in the vault's membership | [Replication §2](../spec/pkf-0.18-replication.md) |
| Principal, actor | Who is authenticated (a person, a service, an agent token); the attribution string a change carries | [Policy §2](policy-1.md), [Records §10](../spec/pkf-0.18-records.md) |

### 3.2 Revisions, generations and lineage

A tree hash identifies content; a revision identifies an event. Core never treats two equal trees as the same event,
and never treats a sequence number alone as a revision.

- **A publication** advances `sequence` within the current `generation` and records `parent_revision`, the trees,
  the writer term and a fresh `publication_id` (§5.6).
- **A restore** of a database or a service recovery backup always starts a fresh generation, whatever it restores
  (§13.8). Sequences restart in the new generation; snapshots, receipts, cursors and live documents of the old
  generation are never reused under the new one.
- **A transfer** (copy or move) creates a destination store with its own `store_id` and records the origin revision in
  its first revision and in the transfer receipt ([Transfer §2](../spec/pkf-0.18-transfer.md)).
- **A deliberate fork** (a person copies a vault to start an independent line) is a new lineage: new `store_id`,
  generation 1, origin recorded.
- **A byte-exact copy** of a store (a backup copied unchanged, a folder duplicated by a file manager) keeps the vault's
  identity: Core never rewrites the manifest's vault id or the store's identity on its own. Two stores that both claim
  one `store_id` and generation and then diverge are detected at the first exchange of revisions and reported; Core
  holds publication on the one it opened second until a person chooses (a fork, or a retirement).

Core's in-memory revision reference is the triple `(store_id, generation, sequence)` plus the `publication_id`; it is
written in receipts, change envelopes and cursors as `rev:<store_id>/<generation>/<sequence>`. Storage §2 owns the
field list; this spelling is Core's.

### 3.3 Vault scope on every engine artifact

Every durable engine artifact names its vault and store generation: receipts, plan journal entries, change envelopes
and cursors, snapshots, pins and reservations, objects held for recovery, leases and terms, replica state and
collaborative documents ([Storage §10](../spec/pkf-0.18-storage.md)). An artifact whose generation is not the store's
current generation is evidence, never input: a cursor from an old generation forces a bootstrap; a receipt from an old
generation answers a status request but never satisfies an idempotency check in the new one; a collaborative document
of an old generation is retired (§12.10).

**Terms are generation-qualified.** Every fencing term (§5.11) is compared as the pair `(generation, term)`,
lexicographically. A role holder from an older generation is stale whatever its term number; this is the generation
check that keeps path terms sound across restores ([Storage §5](../spec/pkf-0.18-storage.md)).

### 3.4 Contexts

State is keyed by context. A context is a worktree and, in a Git repository, its branch; in a database store it is
the store. The **portable context id** is stored where no carrier carries it and no cleaner removes it:
- for a branch, in the repository's config as `branch.<name>.plainkeepContext`: Git moves it with `git branch -m`,
  does not copy it on `checkout -b`, and never pushes or clones it; an id found under two branch names (as
  `git branch -c` makes) stays with the older branch and is minted anew for the other;
- for a detached HEAD, in `<git-dir>/plainkeep-context`, except during a rebase, whose context is the branch being
  rebased (`rebase-merge/head-name` or `rebase-apply/head-name`);
- never in Git's common directory, which every worktree shares;
- outside Git, in `context-id` beside the device state.

The **local lock key** is the machine id plus the worktree path, because two machines can share a home path.
Switching branch switches context and a branch rename does not; the engine never reads one context's state as
another's, and a branch switch is never a batch of deletions.

### 3.5 Device state and where it lives

**Device state** is every file the engine produces or uses only on this device: projections, the plan journal and
receipts, custody, caches, grants, the context id, the revocation memory, replica state and, where this device owns
collaborative documents, their working state. It is never replicated as files and is never part of a vault's
inventory, a transfer or a tree hash ([Inventory §2](../spec/pkf-0.18-inventory.md)). In the folder profile it is
called `.plainkeep/` ([Files §3](../spec/pkf-0.18-files.md)), wherever it physically lives. In a database profile the
engine keeps it in the same database as the vault, in `x_core_` tables beside and never inside the `pkf-store/3`
tables, so one transaction can cover a publication, its receipt and its change envelope (§5.6).

```
.plainkeep/
  engine/<context>/   index.sqlite, plans.sqlite (journal, receipts, outbox), custody/, grants.sqlite,
                      replica.sqlite (replica state, §11), live.sqlite (collaborative working state, §12),
                      caches, module state
  context-id          outside Git only (§3.4)
```

- **It is not all cache.** Projections and caches can be rebuilt. The plan journal, receipts, unfinished custody,
  connector cursors, the scheduler's last runs, replica state and collaborative working state cannot; they are
  `operational-recovery` state (§3.6), backed up separately (§13.7) and never deleted to "clean up".
- **Where device state lives depends on who replicates or cleans the vault folder.** It lives inside the vault, in
  `.plainkeep/`, only when every service that replicates the folder is **positively known to exclude it**, and no
  tool that routinely cleans the folder removes it:
  - Obsidian Sync, which never syncs dot-folders;
  - Syncthing, with a `.stignore` line the engine can evaluate;
  - Dropbox, with the `com.dropbox.ignored` (or File Provider `com.apple.fileprovider.ignore#P`) attribute set on the
    folder.

  **In a Git checkout**, device state lives in the per-worktree Git directory, `<git-dir>/plainkeep/`
  (`git rev-parse --git-dir`; in a linked worktree `.git` is a file that names it), or outside the vault, never in the
  worktree: `git clean -x` and `-X` delete ignored files, `.plainkeep/` among them, without any sign. A `.gitignore`
  entry alone does not stop other tools copying it.

  **On iCloud Drive**, device state always lives outside the vault. iCloud uploads dot-folders, and its exclusions (a
  `.nosync` name, the `com.apple.fileprovider.ignore#P` attribute) work only if they exist before the folder's first
  upload: excluding a folder that was already uploaded deletes it from the server, and so from every other device (3
  of 3 in the test). A fixed name cannot carry `.nosync`, and any tool that copies without attributes loses the other.

  **Outside the vault** means a folder no service replicates (on macOS `~/Library/Application Support/plainkeep/`, on
  iOS the app's Application Support, excluded from backup) on **the vault's volume** (custody exchanges fail across
  volumes), keyed by the vault id, the context id and a local key.
- **Whether a folder is replicated is asked of the system, never guessed from its path.** On macOS a vault root whose
  `NSURLIsUbiquitousItemKey` is true, or that resolves under `~/Library/Mobile Documents` or `~/Library/CloudStorage`,
  is replicated by iCloud or a cloud provider; `~/Desktop` and `~/Documents` are replicated only when iCloud's Desktop
  & Documents setting says so. Only when the system cannot be asked does the path decide, and then it decides
  "outside".
- **No database file ever lives in a replicated folder.** Measured on iCloud: `-wal` and `-shm` were uploaded as
  separate files, the `-wal` as snapshots taken in the middle of an append, and a hot rollback journal reached the
  server while its transaction was open. The databases use WAL everywhere.
- **No engine state on FAT32 or exFAT.** Under simulated power loss both lost acknowledged data in every variant
  ([Storage adapters §4](storage-adapters-1.md)); a vault on such a volume keeps its device state elsewhere and
  promises *written*, not *durable*.
- **A copy of device state made by another device** (copied by a service, or restored from a backup) is never opened.
  A machine-local marker kept outside the vault records the last counter this member used, so a restored state is
  caught before it reuses one (Appendix C).
- Obsidian neither shows nor indexes dot-folders, and Obsidian Sync never syncs them.

**Core chooses, and explains at the first write.** Opening a vault writes nothing, so placement is decided only when
an authorised operation first needs device state (an activation, the first plan, `plainkeep setup`). Before that
write, the preview names the place and the reason in one line, from the evidence the engine gathered:

| Evidence | Choice | What the preview says |
|---|---|---|
| The vault root is ubiquitous (iCloud Drive or a File Provider domain) | Outside, on the vault's volume | "Device state goes to `~/Library/Application Support/plainkeep/<vault>/` because iCloud would upload `.plainkeep/` to every device." |
| A Git worktree | `<git-dir>/plainkeep/` | "Device state goes inside `.git/` because `git clean -x` would delete `.plainkeep/`." |
| Obsidian Sync only, or Syncthing with an evaluable `.stignore` line, or Dropbox with the ignore attribute already set | `.plainkeep/` in the vault | "Device state stays in `.plainkeep/`; Obsidian Sync never carries dot-folders." |
| FAT32 or exFAT volume | Outside, on another volume; the vault promises *written* | "This volume loses data on power loss; device state goes to …, and saves here are written, not durable." |
| Unknown, or the system cannot be asked | Outside | "Could not tell whether this folder is synced; device state goes outside the vault to be safe." |

The choice and its evidence are recorded in device state; `plainkeep doctor` repeats the explanation. When the
evidence changes (the vault moves into iCloud, a carrier is added), the engine stops writing, reports the change, and
moves device state only through a previewed plan: device state is never left where a new carrier would carry it.

### 3.6 Engine state and the state classes

Every durable thing Core keeps is in exactly one state class ([Module SDK §7](module-sdk-1.md) defines the classes for
modules; Core applies the same classes to itself). The class decides what survives take-out, what a backup carries and
what uninstall may delete.

| State | Class | Survives take-out | Backed up by | Losing it costs |
|---|---|---|---|---|
| Notes, assets, bundles, datasets, attachments, accepted derived content | `portable-data` | Yes, as entries | Every vault backup | Information |
| Type notes, contracts, bindings, views, manual collections, `identity/tombstones/`, `identity/resolutions/`, `proposals/`, the feature log under `plainkeep/log/` | `portable-semantic` | Yes, as entries under `plainkeep/` ([Records §11](../spec/pkf-0.18-records.md)) | Every vault backup | Meaning and identity decisions |
| Plan journal, receipts, outbox, unfinished custody, transfer journals, effect receipts, job checkpoints, connector cursors, scheduler last runs, replica state, collaborative working state (accepted unpublished changes, branches, actor map), drafts | `operational-recovery` | No; in a separate recovery package on request ([Transfer §8](../spec/pkf-0.18-transfer.md)) | Device-state backup; service recovery backup | Work in progress; each item names its fallback |
| Decoded rows, link graph, bindings history, full-text, chunks, embeddings, thumbnails, attention counts | `rebuildable` | No | Nothing (rebuilt) | Time |
| Window layout, preferred local model, UI filters, hidden-folder preference | `device-preference` | Optional profile | Optional | Convenience |
| Grants, provider configuration and credential references, tokens, key material, revocation memory | `authority-secret` | Never with content | Device or service policy backup, never in a vault archive | Re-authorisation |

Related updates within one class (appending a queue item and recording a run) are one transaction. A thing that holds
a person's correction is never `rebuildable`: an index that has absorbed a hand-fixed tag is misclassified, and Core's
own projections hold no user input (§8.1).

### 3.7 Identity

[Records §4](../spec/pkf-0.18-records.md) owns the identity table. Core uses each identity for one job and never
substitutes one for another.

| Identity | Core uses it for | Never used for |
|---|---|---|
| Path | Navigation, placement, the target of a path-explicit edit, collision checks | Durable references across renames |
| Record id (optional, assigned on need) | Durable references, carrier rename matching, action targets | Inferring identity from bytes |
| Raw hash (SHA-256 of bytes) | The bytes check at commit; content addressing in `contents` and object storage; verification | Proving a file instance or an editor's base |
| Content hash (codec-versioned) | Indexing and change detection that ignores byte-only reformatting | Commit preconditions |
| Tree hash (`pkf-tree/2`) | Verifying an inventory, a transfer, a snapshot, a bundle | Ordering events |
| Revision | Lineage, cursors, receipts, read modes | Content equality |
| Interpretation digest | Staleness of projections and validations | Authorising a write |
| Derivation key | Reuse of a computation within one authorisation domain (§9.5) | Cross-tenant reuse; identity of outputs |

**Identical bytes never imply identical identity.** A note that vanished at one path while the same content hash
appeared at another is a **suggested** move, shown, never an identity. A re-created file with identical bytes is a new
incarnation ([Replication §5](../spec/pkf-0.18-replication.md)).

**Id steps.** A plan that creates a durable reference (a citation, a saved agent reference; [Records §4](../spec/pkf-0.18-records.md))
to a record without an id includes, before the reference, a step that writes the id into the target through the
write route; the reference step depends on it and runs only after the id step was verified by re-reading the file. If
the id step is refused or proposed, its dependent reference is held. A create that requires an id renders it before
the first write. An id namespace that has not been activated needs the activation preview ([Files §4](../spec/pkf-0.18-files.md))
before this step can commit. No transfer, import, export, replication or storage operation ever plans an id step.

**External ids** are namespaced by source account or collection ([Records §11](../spec/pkf-0.18-records.md)). A
connector derives a record's id from its namespaced external id, so re-running, or two offline devices importing the
same item, never duplicates. A plan that depends on "no record with this external id exists" carries a predicate
precondition (§5.3), and a deleted external id is remembered as a tombstone under `plainkeep/identity/tombstones/` so a
later import does not resurrect it.

### 3.8 Principals, actors and agents

A **principal** is who the service or the device authenticated: a person's session, a token bound to an agent, a
module instance, a replica, the engine itself. An **actor** is the attribution string a change carries
([Records §10](../spec/pkf-0.18-records.md)); it is a record, not a proof. The principal selects grants; the actor never
does. A proposal carries only a non-secret audit identifier of the token it was made under.

Agents work in one of three modes ([Policy §2](policy-1.md)): **`read`** (research, retrieval and explanation),
**`checked-edit`** (small bounded changes with exact preconditions, through `preview` and `submit`) and **`branch`**
(rewrites, restructures and related multi-record changes, reviewed as a whole before merge). When a person holds an
editing connection to a collaborative document, an agent's non-rebaseable edit of that note goes to the agent's branch
unless the request says otherwise ([Collaboration §5](../spec/pkf-0.18-collaboration.md)). Agents never hold the
capability to accept their own proposals.

## 4. Kernel interfaces

### 4.1 The kernel and the workspace

The kernel (`plainkeep-kernel`) owns: **snapshots** (pinning a consistent read of a revision), **plans** (the plan
record, validation and the plan state machine), **authority** (owner, lease and term checks; grants and capability
handles), **commit** (driving an adapter's `Publisher`), **recovery** (settling incomplete publications, custody and
transfers), **policy** (scope, egress, effect classification), **receipts** (the durable result of every request and
the outbox of change envelopes), **capability enforcement** (the effect gateway) and the **attention queue**.

The Rust workspace draws these boundaries. They are dependency boundaries, not fifteen packages published with
independent versions; publishing is decided per crate when an outside consumer needs it (§15.8).

| Crate | Layer | Responsibility |
|---|---|---|
| `pkf-codec`, `pkf-tree`, `pkf-model`, `pkf-schema`, `pkf-query` | Portable libraries | §2 |
| `plainkeep-kernel` | Kernel | Authority, plans, preconditions, commit, receipts, recovery, policy, effect gateway, attention; the transfer service as a feature |
| `plainkeep-store-fs` | Trusted adapter | The `folder` profile: native storage, custody, durability, holder evidence, volume probes ([Storage adapters §4](storage-adapters-1.md)) |
| `plainkeep-store-sql` | Trusted adapter | `pkf-store/3` on SQLite and PostgreSQL, object coordination, the `sqlite-directory`, `sqlite-snapshot` and `postgres-object` profiles ([Storage adapters §§5–6](storage-adapters-1.md)) |
| `plainkeep-index` | Optional service | Rebuildable projections, the graph, bindings, dependency tracking, public views (§8) |
| `plainkeep-runtime` | Optional service | Module execution, jobs, queues, budgets, recipes, derivations, provider dispatch through the kernel's effect gateway (§§9–10) |
| `plainkeep-replica` | Optional service | Folder replication and reconciliation (§11) |
| `plainkeep-live` | Optional service | Collaborative working documents (§12) |
| `plainkeep-sdk` | Interface | The public application and module interfaces, re-exported (§15) |
| `plainkeep-host-*` | Products | Composition: `-cli`, `-mcp`, `-node`, `-service`, `-obsidian`, `-desktop`, `-mobile`, `-web` (§14) |

### 4.2 What the kernel offers to services and applications

These are the kernel's interfaces, sketched as Rust traits. The exact signatures, error types and versioning are
[Application API §§2–3](application-api-1.md) and [Module SDK §5](module-sdk-1.md); the sketch fixes what each
interface is responsible for.

```rust
trait Snapshots {
    fn pin(&self, scope: Scope, mode: ReadMode, min_freshness: Option<Revision>) -> Result<SnapshotHandle>;
    fn release(&self, pin: SnapshotHandle);
}
trait Planner {
    fn build(&self, req: Request, snap: &SnapshotHandle, principal: &Principal) -> Result<Plan>;   // §5.3
    fn validate(&self, plan: &Plan) -> Validation;                                                  // §5.5 step 2
    fn preview(&self, plan: &Plan) -> Preview;                                   // binds an approval to digests
}
trait Committer {
    fn submit(&self, plan: Plan, approval: Option<Approval>, deadline: Instant, key: IdempotencyKey) -> Receipt;
    fn status(&self, request: RequestId) -> Receipt;
    fn cancel(&self, request: RequestId) -> CancelOutcome;          // applied | not-applied | unknown
}
trait Authority {
    fn effective(&self, principal: &Principal, target: &Target, op: OperationId) -> Decision;  // §6
    fn handle<C: Capability>(&self, principal: &Principal, grant: GrantRef) -> Result<C::Handle>;
}
trait Changes {
    fn subscribe(&self, cursor: Option<Cursor>) -> ChangeStream;   // envelopes, §5.13; gap → bootstrap
    fn acknowledge(&self, consumer: ConsumerId, cursor: Cursor);
}
trait EffectGateway {
    fn dispatch(&self, effect: EffectRequest) -> EffectReceipt;    // checks grant, term, budget at dispatch, §9.2
}
trait Attention {
    fn raise(&self, item: AttentionItem) -> ItemId;
    fn list(&self, filter: AttentionFilter, principal: &Principal) -> Vec<AttentionItem>;
    fn act(&self, item: ItemId, action: Action, principal: &Principal) -> Receipt;
}
```

Every call carries a scope (request, job or service) with an owner, a deadline and a cancellation route (§9.1).

### 4.3 What the kernel requires from host adapters

| Interface | Contract | Detail |
|---|---|---|
| Storage capability interfaces | `SnapshotReader`, `ContentStore`, `Publisher`, `Recovery`, `ChangeSource`, each with declared guarantees (§7.1) | [Storage adapters §§2–3](storage-adapters-1.md) |
| `Clock` | `now()` and a monotonic clock. The kernel never reads system time itself, so every run replays in tests | [Runtime §2](runtime-1.md) |
| `Identity` | Authenticates a connection or a local person and returns a principal chosen by the server, never by the client | [Policy §§2, 7](policy-1.md) |
| `Lease` | `acquire()` and `release()` of a role (the context's writer lease, a job lease, a document owner lease); `acquire()` returns a generation-qualified term that grows with every new holder; also the exclusive create of an owner registration (§5.10) | [Runtime §3](runtime-1.md) |
| `Processes` | `holders(paths)`: which processes hold these files open or mapped, where the host can tell; evidence, never proof. Folder profile only | [Storage adapters §4](storage-adapters-1.md) |
| `HostBridge` | An editor host that owns writes while it has the vault open (the Obsidian plugin): registration, saving open views, a single host transaction with the precondition checked inside it, rename side effects (§§5.10, 14.2) | [Hosts §2](../spec/pkf-0.18-hosts.md) |

r17's `Database` interface is gone: no service or module receives a raw database connection (§6.2). An adapter owns
its database; services that keep tables of their own (the index, the replica, the live service) receive a scoped
`StateStore` handle for their own `x_core_<service>_` tables, in the same database and transaction domain as the
vault where the profile has one.

### 4.4 Capability handles

Extensions and services receive **capability-bearing handles**, never ambient authority ([Policy §3](policy-1.md)):

| Handle | Grants | Never grants |
|---|---|---|
| `ScopedSnapshot` | Read records, parts and asset ranges inside a scope at one revision, after scope and egress filtering | The filesystem, other scopes, history beyond the pinned revision |
| `QueryHandle` | Run level-1 queries and saved views inside a scope, with result caps and a scan budget | Raw SQL, counts of withheld records |
| `StagingHandle` | Stage derived artifacts and propose or (under an `apply` grant) submit plans; every staged output is classified (§3.6) | Publishing directly; writing bytes outside a plan |
| `ProviderHandle` | Call one named provider (an extractor, a model, a remote) through the effect gateway | Choosing another provider; network beyond that provider |
| `JobHandle` | Checkpoint, report progress, request continuation | Extending its own budget or lease |
| `StateStore` | The service's or module's own state tables or key space | Another service's state; the vault's tables |

A handle is bound to the principal, the scope, the grant's pinned digests (§6.2) and the generation. A handle used
after its grant was suspended or its generation retired fails at its next use with the authority diagnostic
(`authority-revoked`).

### 4.5 Attention

**One queue holds everything that waits for a person**, from every service, module and host: the operation catalog's
`review` operation (§15.2), the plugin's attention view, an application's inbox and the CLI's `review`.
Each item has a **class**, a subject (records, paths, ids, a plan, a proposal, a run, a transfer, a replica version or
a branch), the evidence, the actions it allows and a **default action**. **An ordinary note raises nothing**: no item
exists for a new note, a renamed note, a missing note nobody references, a non-portable name, a same-name pair or a
`fence-disputed` header; those are diagnostics, shown on request ([Files §12](../spec/pkf-0.18-files.md)). An operation
*held* by one of them raises a `plan` item.

| Class | Raised by | Default |
|---|---|---|
| `id` | `id-contested` for an observed duplicate, an id that reappeared or left its note ([Records §4](../spec/pkf-0.18-records.md)) | None: references stay held until a person chooses; the resolution is written under `plainkeep/identity/resolutions/` |
| `missing` | A durable or typed target is missing in a complete local inventory | After 30 days unanswered the item closes and logs nothing; the reference stays `missing` |
| `conflict` | `overwritten-after-apply` (§5.7); outside edits that arrived under a stale term (§5.11); a replica version preserved because its base is unknown, a binary conflict, delete versus edit (§11); iCloud hidden versions with a competing id | After 30 days unanswered the item closes and logs nothing; no default logs a resolution |
| `link` | `became-ambiguous`, `retargeted`, `id-path-mismatch` ([Files §9](../spec/pkf-0.18-files.md)); `.base` links a rename left behind; selectors that became `changed`, `ambiguous` or `unavailable` ([Records §8](../spec/pkf-0.18-records.md)) | The path-form repair, as a proposal |
| `fault` | Typed faults a plan did not introduce but the person asked to see; `changed-after-<status>`, `append-only-changed`, `duplicate-<key>`; `header-in-body`; decoded-row integrity failures (§8.5) | A repair preview where one exists |
| `plan` | Partial, contested and held plans, expired submissions, and **proposals** waiting for acceptance (the bridge silent, Obsidian open without it, link updates off, a node or agent edit, a bundle write, an agent branch) | None |
| `live` | A collaborative document whose merged header no longer reads (`header-merge-invalid`); held publications (`publication-held`); a rejected admission the participant has not reset; a document retired by a move or restore with pending drafts (§12) | None: editing and publication continue where they can |
| `transfer` | A copy or move waiting for acceptance; a refusal list (symlinks, case collisions, unavailable files, `external-unavailable`); a source edited after its pin (`source-changed`); a move frozen with an uncertain destination (§13.2) | None: the source is kept until the person accepts |
| `install` | An install approval gone stale because the projected artifact or its closure changed; a user-edited installed skill (a divergent working copy) offered for import (§14.8) | None |
| `mirror` | A host-profile mirror edited by another tool (§10.8): offered as a type-change proposal | None |
| `retention` | Custody or retained manifests past their policy, unverified releases (§5.7), a collection that could not establish quiescence (§7.6) | None |

Queue timing is engine policy. It can coalesce notices while the identity remains held. It cannot resolve an id,
remove a file or record a tombstone. Services and modules raise items through the kernel; scope is applied to every
item before it is shown (§6.4).

### 4.6 Outcomes and errors

A **refusal** (a rule was broken), a **failure** (something broke) and the **`contested`**, **`held`**, **`partial`**,
**`proposed`** and **`unknown`** outcomes are never mixed. Every surface returns them in the Operations result envelope
`{valid, outcome, result, diagnostics}` with registered diagnostic codes ([Operations §10](../spec/pkf-0.18-operations.md)).
A plan with problems is never reported as `applied`. A caller timeout leaves the request's state `unknown` until
`status` reports the recorded outcome; cancellation reports what was recorded.

## 5. Snapshot, plan and publication protocol

[Operations](../spec/pkf-0.18-operations.md) defines what a caller sends and gets back: level 1's single-file checked
write (§2), requests (§3), edits (§4), the three checks and the outcomes (§5), proposals, branches and receipts (§6),
and level 2's plans, recovery and fencing (§7). [Storage §4](../spec/pkf-0.18-storage.md) defines what a publication
guarantees. This section is how Core carries them out.

### 5.1 Hybrid persistence

Core does **not** event-source the vault. A plain folder is independently mutable and its history can be incomplete
or unavailable; requiring replay to reconstruct user data would break invariant 1. Each kind of state gets the
persistence that fits it:

| State | Persistence | Authoritative? |
|---|---|---|
| Note bytes, asset bytes, manifests | Immutable, content-addressed (`contents` rows and objects by raw SHA-256; files in a folder) | Yes, as named by the current revision |
| The current revision of a store | One transactional publication per change (a head row in a database profile; the folder itself plus the owner registration in the folder profile) | Yes |
| Uncertain operations: plans in flight, custody, transfers, effects dispatched, publications prepared | Durable journals with idempotent recovery | Operational evidence |
| What changed | A bounded, ordered change log of envelopes (§5.13), written in the publication's transaction | No: a distribution and resume aid |
| Projections | Rebuildable from a revision and versioned rules (§8) | No |
| State whose history is the point | Event-sourced: proposal and outcome records, feature-log operations (Appendix C), run receipts, accepted collaborative changes (§12) | Each for its own facts only |

A complete current snapshot is always independently authoritative: dropping every journal, log and projection leaves
a vault that the Kit can verify and any PKF reader can open. The event-sourced state above is either portable
(`plainkeep/proposals/`, `plainkeep/log/`) or operational recovery state; none of it is needed to read the notes.

### 5.2 The one write protocol

Every mutation follows the same sequence ([Operations §7](../spec/pkf-0.18-operations.md)):

```
command → resolve → authorise → read pinned inputs → build plan → validate → preview or approve
        → recheck → commit → durable receipt → publish change event
```

| Step | What Core does | Outcome when it fails |
|---|---|---|
| Command | Parse the catalog request; check its schema version; bind the idempotency key, scoped by principal and vault (§5.12) | `refused` (`request-invalid`) |
| Resolve | Turn targets into records: an id, or a path explicitly allowed; links only through `target`, never `navigate` | `held` (ambiguous, contested id, `fence-disputed`) or `refused` |
| Authorise | Effective authority for principal, target and operation (§6); the operation's effect class from its descriptor | `refused` (`authority-revoked`, scope) |
| Read pinned inputs | Pin a snapshot; read every input through it; record the read set | `held` when inputs are unavailable (placeholders, missing objects) |
| Build plan | Compile edits into steps with targets, preconditions, owners and dependencies; render payloads against the predicted state (§5.5) | `refused` for an edit the codec cannot apply |
| Validate | Introduced Files, typed and contract faults; gates; destination occupancy; adapter limits (§7.5) | `refused` or `proposed` |
| Preview or approve | Return the preview bound to its digests; or check a supplied approval against them (§5.4) | `proposed` when approval is required and absent |
| Recheck | Under the owner and term: target, exact bytes or narrow precondition, predicates, read set | `contested` or, for a rebaseable edit, recomputation (§5.9) |
| Commit | Drive the adapter's `Publisher` (§5.6) or custody (§5.7) | `contested`, `partial`, `unknown` |
| Durable receipt | Journal the outcome before acknowledging | — |
| Publish change event | The envelope is in the publication's own transaction (database) or journaled and published from the outbox (folder) | Retried from the outbox; never lost |

### 5.3 The plan record

A plan is a graph of steps compiled from one request (a single edit, or a `batch`). Core journals it before the first
effect. The record is canonical JSON (Appendix C); its fields:

```json
{"plan": 1,
 "plan_id": "pl-…", "request_id": "rq-…", "principal": "tok:anna-agent", "actor": "agent:claude",
 "vault": "v-8b2e…", "store_id": "st_…", "generation": 3, "snapshot": "rev:st_…/3/4821",
 "read_set": [{"path": "Projects/Roof.md", "id": "pk_7f3…", "raw_hash": "sha256:…", "instance": "…"},
              {"path": "Policies/Travel.md", "raw_hash": "sha256:…", "role": "policy-dependency"}],
 "predicates": [{"kind": "absent", "query": {"external_ids": {"has": "x:1849…"}}, "scope": "Sources/"}],
 "write_set": [{"step": "s1", "op": "update", "path": "Projects/Roof.md", "expect": {"narrow": {"status": "active"}},
                "payload": "sha256:…", "owner": "bridge:ctx-41", "depends_on": []}],
 "expected_identity": {"Projects/Roof.md": "pk_7f3…"},
 "required_capabilities": ["record.write:Projects/"],
 "policy_dependencies": ["grant:g-19@sha256:…", "egress:policy@sha256:…"],
 "effects": ["publish"],
 "postconditions": [{"path": "Projects/Roof.md", "links_reach": {"[[Budget]]": "pk_a10…"}}],
 "approval": {"preview_id": "pv-…", "postimages": {"Projects/Roof.md": "sha256:…"}},
 "deadline": "2026-12-13T10:15:00Z", "run": "run-…"}
```

- **The read set** lists every input the plan consulted, including records it only read: an agent updating a task
  because of an organisation's policy record depends on that record, and a changed policy is a changed input.
- **Predicates** cover what a read set cannot: "no record with this external id exists", "no file at this path", "the
  query returns these ids". A predicate is a level-1 query ([Query §3](../spec/pkf-0.18-query.md)) evaluated again at
  recheck against the revision being published. In a database profile it is evaluated inside the publication's
  transaction against the decoded rows of the expected head, which are current there by construction (§8.6). In the
  folder profile it is evaluated against the observed inventory under the owner registration; a folder cannot exclude
  outside writers, so a duplicate created by another program afterwards is detected as an identity contest and held,
  never silently merged. A failed predicate is `contested` with `precondition-failed`.
- **Effects** are the operation descriptor's classes (§6.3); a plan cannot claim fewer.
- **Postconditions** are what post-validation checks (§5.5 step 9).
- **The approval** binds the preview id and the exact postimage digests (§5.4).

### 5.4 Previews, approvals and consent

A preview is the same request evaluated without committing. It returns the plan, the diff, the diagnostics, the
effects and a **preview binding**: the snapshot revision, the read set's digests, the predicates' results and the
**postimage raw hash of every write**. An approval names that binding.

At recheck, the approval holds only if the plan would produce exactly the approved postimages. If anything changed the
result (a rebaseable edit recomputed on fresh bytes, a merge into moved text, a different template default), Core does
not commit under the old approval: it returns a fresh preview and the outcome `proposed`, naming what changed. The one
exception is a rebaseable narrow edit whose **own** precondition still holds and whose approval was given as "apply this
change" rather than "apply these bytes" ([Operations §4](../spec/pkf-0.18-operations.md)); its receipt records both raw
hashes.

**Consent to a proposal** is bound to the proposal's uid, the target the person reviewed, the preimages (raw hashes or
narrow preconditions), the exact plan and the postimages. If any of these changed since the person saw it (a held
proposal whose target moved, a rebased plan), fresh consent is needed. An actor name in a proposal is attribution, so
it cannot select a grant.

### 5.5 The plan state machine

One journal (`plans.sqlite` in the folder profile; the engine's journal tables in the vault's database otherwise)
drives every plan through the same states, and recovery replays it idempotently.
1. **Lease** the writer lease for this context, which returns its generation-qualified term, and **recover** any
   unfinished plan (§5.14).
2. **Validate** the plan on its predicted result: introduced Files, typed and contract faults, gates, targets,
   preconditions, predicates, adapter limits and destination occupancy. A `create` resolves scalar fields, `kind` and
   defaults first, then allocates the final path, then verifies relative links at that path
   ([Types §5](../spec/pkf-0.18-types.md)). On ordinary creation, report typed relations whose resolution changed and
   offer their repair as a separate action; a create never inserts a body rewrite of another note. Existing faults are
   diagnostics. A plan whose deadline has passed is refused with `deadline-expired`.
3. **Order.** Steps run in dependency order. An adapter that declares atomic multi-entry publication (§7.2) publishes
   every step of a plan in one publication, so a plan is applied or not at all. The folder adapter does not: each step
   commits on its own, so a plan can end `partial`; a caller who needs all-or-nothing in the folder profile sends a
   `batch` whose steps are independent and reads the per-step outcomes. **An atomic plan or batch that contains a step on a path
   with an open collaborative document is refused** (`live-plan-refused`) until a prepared-change protocol for live
   steps is proven ([Collaboration §6](../spec/pkf-0.18-collaboration.md)). In a non-atomic plan a live step is routed
   to the document owner (§12.8) and applied as one checked change; a later step that depends on it waits for that
   step's publication (the revision in its receipt) and rechecks against it; independent steps proceed.
4. **Render and persist payloads before acknowledging.** Every payload is rendered against the *predicted* state (the
   plan's own moves applied in memory), with the canonical serialisation for new notes and the narrow writer for edits
   ([Files §§7, 12 and App. H](../spec/pkf-0.18-files.md)), staged through `ContentStore.stage` and verified, hashed and
   journaled. A payload that later fails its hash is contested, never written.
5. **Apply** the steps through the write owner (§5.10), presenting the term: one `Publisher.publish` with the plan's
   read set and expected revision in a database profile (§5.6); custody in the folder profile (§5.7). A rebaseable
   narrow edit is recomputed against fresh bytes at commit (§5.9).
6. **Journal** each step's outcome and receipt in one transaction with the outbox: change envelopes and the
   feature-log operations the plan produces (identity holds, outcome records of proposals).
7. **Dependent steps** run through the same owner and exact checks. A stale payload cannot publish. An explicitly
   authorised link rewrite can be recomputed from newly read bytes when they establish the same target and affected
   occurrences; journal the fresh precondition. When the new bytes leave intent uncertain, hold the edit for review.
   Wait for native inbound rewrites (an editor's own link updates after a rename) to finish before preparing repairs.
8. **Publish the outbox.** Envelopes go to the change log (§5.13); feature-log operations go into segments named by
   their outbox range, so publishing twice writes the same bytes under the same name; recovery marks entries it finds
   in published segments (Appendix C).
9. **Post-validate by re-reading.** Every touched file is read again and its actual link occurrences parsed: the plan's
   own occurrences must reach their intended ids, and any new occurrence of a name the plan touched (the old and new
   names of every moved record) must still reach what it reached before. A changed occurrence is contested. (0.7
   checked the links the plan *meant* to write and reported done while `[[alpha]]` on disk reached another record.)
10. **Result**: an Operations outcome: `applied`, `proposed`, `held`, `contested`, `refused`, `partial` (with the
    suspended and contested steps and their recovery details, persisted) or `unknown` (the commit's effect could not be
    established, for example a lost connection after the commit was sent; `status` settles it from durable publication
    evidence, §5.14).

### 5.6 Publication through a transactional adapter

For a database profile, [Storage §4](../spec/pkf-0.18-storage.md) owns the publication protocol: read the head and the
full read set → reserve every new or reused object → stage and verify bytes → begin the transaction → check
generation, writer authority, session ownership and preconditions → install bytes and inventory references → publish
head, receipt and durable change notification in the same transaction → commit, acknowledge, release reservations →
update asynchronous projections. Core drives it through the adapter's interfaces:

```
prepared = Publisher.prepare(plan, read_set)              // reservations, staged bytes verified
outcome  = Publisher.publish(prepared, expected_revision, authority{generation, writer_term, session_term?})
```

**Head contention is not a conflict.** When `publish` reports that the head moved since `expected_revision`, Core
compares the plan's read set and predicates with the publications in between (their envelopes name the changed
entries):
- **no input changed**: Core revalidates the actual read set against the new head, re-renders nothing, and retries
  with the new head as the expected revision;
- **an input changed**: a whole-file precondition is a semantic conflict (`contested`, `precondition-failed`); a
  rebaseable narrow edit is recomputed (§5.9) and counts one rebase.

Head-only retries do not count toward the rebase limit. They are bounded by the request's deadline and by at most 64
attempts with jittered backoff (staged: M1 measures contention under a 50-step batch against a publishing collaborative
document). A plan that exhausts them is `held` with `publication-busy`, never `contested`.

On a lost connection after `publish` was sent, the outcome is `unknown` until `Publisher.status(publication_id)`
answers from the durable receipt (§5.14).

In a database profile a step is durable when its transaction has committed (on SQLite in WAL mode with
`synchronous=FULL`; on PostgreSQL with synchronous commit on) and, for an object, the object store has acknowledged it
and Core has read it back by hash before the transaction that names it. Nothing is ever destroyed by a publication: a
displaced `contents` row or object stays reachable from the previous revision until retention and collection release
it (§7.6).

### 5.7 Publication in the folder profile: custody

The folder adapter has no multi-entry atomicity and cannot exclude outside writers. It publishes one step at a time
through **custody**, so that the engine never destroys a file it did not create in the same plan. The volume facts this
relies on (exchange, no-replace rename, hard links, instance evidence, holder evidence, durability per file system)
are measured and listed in [Storage adapters §4](storage-adapters-1.md).

- **Replace**: exchange where the volume has it, the displaced file into custody; otherwise rename the old file into
  custody, then the new one into place with no-replace. Taking custody is the compare step: the custody file is
  checked for target, exact raw hash and observable instance. A mismatch restores custody only safely and contests the
  step.
- **Remove**: rename into custody, then check the exact precondition, as above.
- **Move** is **verified**: the source is captured into custody, its target and raw-hash precondition are checked, and
  only then it is placed at the destination with no-replace. Between capture and place the record is at neither path;
  on a weak volume the capture precedes the copy, and recovery puts the source back when the copy is unproven. (In 0.7
  a different record that had taken the source path was moved and the plan said done.)
- **Create**: render the full initial payload, including any required id and initial status. Write it aside, then use
  a no-replace rename or link; on weak volumes a create writes its payload with one `write()` after `O_EXCL`, and
  recovery never extends a file in place.

**Custody lives on the vault's volume**, outside every replicated folder: an exchange from another volume fails with
`EXDEV`, and replace then falls back to two renames.

**Retention by default.** Retained files stay recoverable under a visible policy (age and total size). Holder evidence
(descriptors **and memory mappings**) is a reason to keep a file, never proof that releasing it is safe: a writable
mapping outlived its descriptor and wrote into a released file, losing 5 of 5 writes in 0.7, and descriptors alone lost
5 of 5 on every Linux file system, where `/proc/*/maps`, matched by inode number, lost none (W29). Because some
processes can never be inspected (other users', non-dumpable ones, and on Linux other PID namespaces and hidepid,
invisibly), release is **never automatic**: cleanup is a command, run by a person or by a policy the person set, that
makes a holder pass, re-hashes, and only then removes, and reports that its guarantee is incomplete. A retained file
whose bytes changed was written after custody: its bytes are imported as a candidate value.

**Applied but unconfirmed.** An editor can overwrite a change the engine has just applied: Typora did so silently for
every engine change made up to 0.65 s before its own save (24 of 24), its "reload" answer once restored the pre-edit
version, and a vim save landed over a plan's payload in 454 of 675 races. So after the engine applies a change to a
file, it keeps that change's base and payload until an observation shows the payload or a descendant of it. If the
next bytes at the path do not contain the payload's change (a three-way diff against the kept base), the engine
records **`overwritten-after-apply`** with both values, shows it for review, does not re-apply, and reports the plan
`partial`, never `applied` (W45, W48).

**Durability.** A step is durable when its bytes **and its name** are: payload and custody files are flushed before
they are renamed, the directories a rename, exchange, link or unlink touched are flushed (source first) before the
journal records the step, and one full flush per plan on the journal then covers the receipts. The exact ordering per
file system, the macOS `F_FULLFSYNC` rule, the bulk-plan batching and the power-loss evidence (W30, W31, W36) are
[Storage adapters §4](storage-adapters-1.md)'s; the folder adapter implements them and the kernel journals a step only
after the adapter reports it durable.

**Recovery treats unreadable engine files as evidence**, never as fatal: torn custody metadata, payloads or segments
are kept and reported, and only the engine's own temporaries (`*.pkc.json.w`, `*.part`) are removed (W35).

**Tested.** `proto/review4/mutation/`: a kill at every step of 11 plan and volume combinations (586 kill points), each
recovered twice and retried with the same request, no failure; three deliberately injected bugs caught; the
held-descriptor grid, 0 lost. `proto/real/linux/`: 1,173 SIGKILL points on six Linux file systems, no failure; **power
loss**, replayed through a block-level write log at every flush point, every write and random reorderings of unflushed
writes on ext4, XFS and btrfs: 3,946 crash states of custody steps, mixed plans, segments and backups under the rules
above, none failed, fsck clean. The database profiles' interrupted publication (a kill before, during and after the
commit, on SQLite and PostgreSQL) is an M1 and M7 exit test (§18).

### 5.8 Bundles and whole-folder writes

Bundles are a first-class representation ([Records §6](../spec/pkf-0.18-records.md)), recognised from an active PKF
bundle declaration, an explicit portable descriptor or a recognised native layout under an enabled host profile (a
valid Agent Skill: a folder with `SKILL.md` carrying `name` and `description`, [Hosts §6](../spec/pkf-0.18-hosts.md)).
Recognition never executes anything. Core builds the **bundle inventory** (main document; every member's kind, path,
mode and digest; declared dot-file resources) in `pkf-model`, keys the bundle by its folder in the index, and keeps
member notes in the navigation inventory but never in the record index. The collision check applies to the folder
name.

Reading and projection come first. A write that touches a bundle is:
- **an edit of one member file**: an ordinary single-file checked write with two preconditions checked at commit, the
  member's raw hash and the bundle's `pkf-tree/2` hash;
- **a whole-folder write** (move, rename, archive, delete): in a database profile, one publication over every member
  entry; in the folder profile, a proposal unless the custody route below is available. When the person carries out a
  proposed whole-folder write in their editor or file manager, Core verifies the result afterwards (the tree hash at
  the destination equals the hash at the source) and proposes its own link repairs as separate checked steps after the
  host's writes settle.

**Whole-folder custody** (folder profile; its entry condition is below). Whole-folder writes go through private
custody, never straight from source to destination:
1. **Hold** if the bundle is forbidden, competing, nested, pending or unrepresentable ([Records §6](../spec/pkf-0.18-records.md)),
   if the inventory is incomplete (placeholders), or if it contains a symbolic link, a reparse point, a mount, an
   ignored descendant, a file with more than one hard link, or an entry outside `d/f/x`.
2. **Exclude competing writers first.** A negative holder scan cannot prove exclusivity: a process can write through a
   descriptor, a writable mapping or an external hard link after verification. So the route needs a host-backed
   exclusion (an exclusive open the platform enforces) or an immutable verified publication (copy into custody,
   verify, publish the copy, keep the original as evidence). Without either, the move stays a proposal.
3. **Journal** the plan and the root folder's instance, then rename the source folder, with no-replace, into this
   context's custody directory: a directory on the **same volume** that no carrier, editor or other process writes.
   Where no such directory exists on the volume, the write is a proposal.
4. **Verify in custody**: the root instance against the journal, the `pkf-tree/2` hash against the plan's
   precondition, every entry's instance where the host can tell, and the physical inventory including dot entries and
   hidden bytes.
5. **Publish** with one no-replace directory rename from custody to the destination (`renamex_np` with `RENAME_EXCL` on
   macOS, `renameat2` with `RENAME_NOREPLACE` on Linux, `MoveFileExW` without replace on Windows), journaling the root
   instance across both renames. **Recheck after publication**: the destination's root instance and tree hash; a late
   change is kept as contested evidence, never overwritten. For a delete, the folder stays in custody and is released
   under §5.7's cleanup rules.
6. **On a mismatch at step 4**, the folder goes back to the source with no-replace and the plan is contested. If the
   source is occupied by then, the folder stays in custody and an attention item names both.

The journal records each boundary, so recovery knows where the folder is: at the source (nothing happened), in custody
(verify root instance and contents again, then publish or return), or at the destination (verify root instance and
contents before declaring it complete). **Entry condition** for enabling the custody route on a carried folder: the
carrier tests show that the carrier delivers a delete followed by a create as a move, or at least without loss, and
that the host gives an atomic no-replace directory rename inside the carried folder (§18.6). Bundle members are never
collaborative documents.

Projecting a bundle into a host folder (the pronto pattern) is a separate pipeline with its own authorisations (§14.8).

### 5.9 Rebaseable narrow edits

An agent setting `status` must not fail because Obsidian autosaved the body a second earlier. So an edit that
describes its own change carries its own precondition instead of the whole file's raw hash
([Operations §4](../spec/pkf-0.18-operations.md)):

| Edit | Its precondition |
|---|---|
| `patch` of a header key | The key's prior value as read (or *absent*) |
| `unset` of a header key | The key's prior value |
| `add` to a list | The list's prior value, or at least that the item is absent |
| `remove` from a list | That the item is present |
| `body_edits` append to a section | That the section exists exactly once, by its anchor or heading |

At commit the owner, in one step: re-reads the file; checks that the header is readable and not `fence-disputed`, that
the target check still holds, and that the edit's precondition holds on the fresh bytes; recomputes the edit against
those bytes with the narrow writer, which keeps every untouched byte and the changed list's flow or block style
([Files App. H](../spec/pkf-0.18-files.md)); and applies the raw-hash check to the fresh bytes it recomputed from
(custody compare in the folder profile, inside the host transaction in the bridge, the publication's precondition in a
database profile). If the fresh bytes change again between read and publish, the owner retries the recomputation at
most three times, then holds the edit (`rebase-exhausted`). The receipt records both raw hashes: the one the caller
read and the one the edit was applied to. A body replacement, a rename and a delete keep the whole-file raw-hash
precondition.

On a path with an open collaborative document the same edits are applied by the document owner as narrow validated
splices on its current text, so concurrent typing never contests them ([Collaboration §6](../spec/pkf-0.18-collaboration.md), §12.8).

### 5.10 The write owner and the safe write route

A vault context has one owner for plainkeep commits at a time. Readers can run in any process. The kernel passes four
fields on each mutation; the first three are Operations' three checks ([Operations §5](../spec/pkf-0.18-operations.md)).

| Field | Checked at commit |
|---|---|
| Target | Unique id from the current header, or a path explicitly allowed for this operation. Check scope, current binding and destination occupancy. An edit whose rendering depends on path must also verify that path dependency. An id held by an identity contest, a `fence-disputed` header or an ambiguous link yields a hold |
| Read precondition | For a body replacement, a delete, a move or a whole-file write: the raw hash of the exact bytes used to calculate the edit, plus file instance where the host can tell. For a rebaseable narrow edit: the edit's own precondition (§5.9). A create checks a free destination. Predicates (§5.3) |
| Write owner | For a path with an open collaborative document: **its document owner** (§12.2). Otherwise: the bridge for an open Obsidian vault; the engine under its lease when it can establish that no editor host owns the context; the publication coordinator for a database-profile store. Validate the owner for this vault and lease at publish |
| Term | The generation-qualified fencing term of the role the writer acts under (§5.11). The adapter, the bridge or the provider refuses a stale term at the point of effect |

The content hash supports indexing and change detection. Commit uses the raw hash or the narrow edit's own
precondition. A unique old-text match provides no evidence that the same instance or exact base survived. If
available evidence cannot establish the target, bytes or owner, hold the edit as a proposal.

**Desktop registration.** The editor host registers its local listener by exclusive create while holding the context
lease. Keep the listener in the editor host. Additional cooperating views register as view hosts. The CLI, MCP and the
scheduler submit to the owner. Bind a request to the current registration, lease and term. A refused connection,
silence, a disabled bridge, a stale registration or a workspace file yields a proposal when it leaves ownership
uncertain. A heartbeat can guide a timeout; it does not prove who has the vault open.

**Headless custody.** Under the lease, the engine can publish only with fresh affirmative evidence that no editor host
owns this context. A host release is useful while its scope and liveness still hold. Recheck before publish. A previous
release alone cannot rule out a subsequent unobserved reopen. A host whose capability cannot establish the absence of
an editor makes a proposal. A level-1 writer without Core follows the same rule
([Operations §2](../spec/pkf-0.18-operations.md)): it refuses when the owner check is unknown and a host may be editing,
unless the person runs it.

**Obsidian edit.** Save all open views of the note in registered hosts. Use a single host transaction, with target id
or path, exact read bytes (or the narrow edit's own precondition) and observable instance checked inside the transform
before returning the replacement. After saving, compare each open editor to the checked disk text. If view bytes or
identity changed, or if the host cannot establish editor safety, keep the typing and hold the edit. The bridge uses
narrow header edits and leaves the other bytes untouched. §14.2 records what was measured for this route.

**Native rename.** Obsidian owns the inbound rewrites from its own rename and from a requested
`FileManager.renameFile`. Plainkeep does not run its own edit against affected files during that window. After host
writes settle, inspect the observed results and flag remaining repairs. A plainkeep-initiated rename needs the target
and exact precondition verified at the host commit. If the open host cannot make that check or link updates are off,
propose the rename. A verified headless owner can commit the explicit move and link plan through custody.

**Owners on other copies.** The owner is per context. A writer on a copy that does not hold the person's editor (the
node, §14.5) has no lock across copies, so:
- it **creates** new records, and writes only to records it alone writes: its own run records and its own log notes in
  a folder granted to it (for example `Agents/<node>/`). It never appends to a shared file such as the person's daily
  note: a line it wants there is a proposal;
- it **proposes** every edit of an existing note: a proposal ([Operations §6](../spec/pkf-0.18-operations.md)) with the
  target id, the exact raw hash it read (or the narrow edits with their own preconditions), the plan, the actor and the
  token's audit identifier. A target without an id, or whose id is contested, becomes a proposal that asks the person
  to choose the target; it is never applied unattended;
- on a note with a collaborative document the node owns, its agents' larger edits go on **branches** (§12.9).

**Proposals are files.** A proposal is a batch with a deferred outcome, written under `plainkeep/proposals/` in the
canonical form Operations §6 defines, so it travels with the vault at every level: by a carrier or replica, as an
ordinary entry in a transfer, as a branch and pull request in a Git repository (§10.8). Each proposal file is created
once, with no-replace, by its author, and never rewritten. Its per-step outcomes and its terminal decision are
canonical records written by the applying member only (Appendix C).

**One applying member.** Exactly one member, normally the person's main computer or, for a database-profile store, the
service, applies proposals ([Operations §7](../spec/pkf-0.18-operations.md), [Replication §2](../spec/pkf-0.18-replication.md)).
Only it applies them, and only through its own write owner with a fresh three-check. Then:
- **the person accepts every carried proposal** on that member, with the consent binding of §5.4. Automatic apply of
  carried proposals waits for authenticated members (§18.6). The node's own records need no proposal;
- an acceptance re-runs the fresh check;
- a raw-hash mismatch on a whole-file step is `stale` and is never rebased silently. A mismatch cannot tell whether
  this copy is ahead or behind, so the proposal is shown with both hashes. A rebased plan the person accepts is a new
  proposal with a new uid; `stale` is final for the old one. A narrow edit whose own precondition still holds is
  recomputed as in §5.9, and the receipt says so;
- `held` is not final: the proposal returns to the queue when its reason clears; the next attempt needs the consent
  binding to still hold;
- before mutating, the member journals "applying <uid>" with the plan and its term. It then records each step's
  outcome as it commits, so a crash after step one of two leaves a per-step receipt, never a plan with no matching
  outcome. Recovery finds the entry and either completes the plan or records the outcome it reached. The member writes
  the terminal decision before acknowledging and replicates it. A retry, a restart or a second delivery returns the
  recorded outcome. These receipts are `operational-recovery` state: the applying member's own backup captures them
  (§13.7), and a restored member rejoins as new and asks for outcomes before it applies anything;
- **handoff**: the role moves only by handoff. The current member stops accepting, drains its in-flight plans to a
  terminal or per-step outcome, writes the outcomes it has, and writes a member-record operation that names its
  successor, the next term and its exact accepted frontier (the last outcome it wrote). The successor starts only after
  it holds that operation and every outcome up to the frontier; receivers validate older outcomes against the frontier
  and refuse later ones under the old term;
- **loss**: a lost applying member is retired, which fixes its frontier. Proposal application is **frozen** until a
  successor is named under a new term; the old member's proposals with unknown outcomes are reconciled by the person
  against the files and never applied again automatically.

Proposals travel across copies only over a route whose delivery of `plainkeep/proposals/` and of the feature log has
been verified ([Replication §8](../spec/pkf-0.18-replication.md)). Until then the node keeps them as **drafts** in its
own device state. A person can read a draft through the node and **release** it, which writes it as a proposal file,
or discard it. Accepting a draft on the node never applies an edit to a person's note.

### 5.11 Terms: fencing at the point of effect

A lease on the node cannot stop a disconnected laptop. So every role whose holder can cause an effect has a **term**,
an integer that only grows, raised each time the role changes holder, and qualified by the store generation (§3.3):

| Role | Where the term lives | Who refuses a stale term |
|---|---|---|
| A context's writer lease | Device state beside the lease (folder profile); the head row (database profiles) | The folder adapter's commit (a second process on the same device holding an old term); the database publication's authority check |
| A path's session term while a collaborative document is open ([Storage §5](../spec/pkf-0.18-storage.md)) | The store's session table (database profiles) or the lease state (folder) | The publication, which requires a **positive match** of holder, path and term; session release serialises with publication, so a delayed publication from a released or replaced session finds no match and is refused. Session closure and replacement raise the term, so a delayed publication from the same vault writer is refused too |
| A document owner (§12.2) | The live service's lease table | The live service at admission; the publication (through the session term) |
| Write authority over a store during a move | The source's and destination's transfer state records (§13.2) | The source adapter in `draining` and `frozen` (refuses every ordinary publication); the destination before `active` |
| The applying member | Its member record, changed only by handoff | Every receiver of an outcome: an outcome under a stale term is refused and kept as evidence |
| A job's lease | The scheduler's durable state ([Runtime §3](runtime-1.md)) | The kernel's effect gateway at dispatch. **The lease term is never part of a deduplication key**: the effect id, stable across retries and lease changes, is (§9.2) |

A write the store cannot fence (a disconnected laptop writing its own local folder, which a carrier later delivers)
arrives as an outside edit (§5.15). If it was made under a role whose term has moved on, the outcome it carries is
refused, and the bytes are kept as delivered and reported for the person to reconcile, never adopted as an applied
proposal.

### 5.12 Receipts

Every submission carries a deadline and an idempotency key ([Operations §§3, 6](../spec/pkf-0.18-operations.md)).
- **Request identity** is scoped by principal and vault: the key `(vault, principal, request_id)` is unique; two
  principals may use the same `request_id`. Each step has a durable step id and each attempt a durable attempt id, so
  a retry never collides with an earlier attempt's records ([Store-SQL §2](../spec/pkf-0.18-store-sql.md)).
- If the deadline passes before commit, return `refused` with `deadline-expired`. Journal the result before
  acknowledging it. The same request returns its recorded outcome on retry. Refuse reuse of the same key for a
  different request.
- A receipt includes the request id, owner, lease and term, the checked precondition (both raw hashes for a rebased
  narrow edit), target, store and revision. An applied receipt includes the new raw hash and the publication id. A
  contested, held or proposed result includes the observation that blocked the commit and the proposal or recovery
  path.
- **A verified no-change publication still completes its receipts** (an edit whose result equals the current bytes;
  a publication that publishes no new entry): the receipt says `applied` with `no_change: true` and names the revision
  that already held the result. Pending receipts never wait on a publication that will not happen.
- Receipts are retained under a policy ([Storage §6](../spec/pkf-0.18-storage.md)); a receipt past retention answers
  `status` with `request-unknown`, and an idempotent retry after that point is a new request. Default retention: 90
  days for applied receipts, indefinitely for receipts that a proposal outcome or a run still references (staged).
- Every surface returns receipts in the Operations result envelope.

### 5.13 The change envelope

Every publication produces one ordered **change envelope** ([Storage §7](../spec/pkf-0.18-storage.md)), written in the
publication's own transaction (database profiles) or journaled with the step and published from the outbox (folder
profile):

```json
{"kind": "publication", "vault": "v-8b2e…", "store_id": "st_…", "generation": 3, "sequence": 4821,
 "publication_id": "pb_815…", "parent": "rev:st_…/3/4820", "published_at": "2026-12-13T09:14:03Z",
 "changes": [
   {"operation": "update", "path": "References/Editorial.md", "entry": "f", "id": "pk_7f3…",
    "before": "sha256:…", "after": "sha256:…"},
   {"operation": "move", "from": "Inbox/a.pdf", "path": "Sources/a.pdf", "entry": "f",
    "before": "sha256:…", "after": "sha256:…"}],
 "causal": {"request_ids": ["rq-…"], "plan_id": "pl-…", "effect_ids": [], "delivery_ids": ["dl-…"],
            "document": null},
 "trees": {"vault": "sha256:…", "host": "sha256:…"}}
```

- `kind` is `publication`, `generation-start` (the first envelope of a new generation, naming the restore or import
  that started it) or `retire` (a lineage ends after a move).
- `causal` lets a consumer recognise work it initiated without relying on byte equality: a replica recognises its own
  delivery by `delivery_ids`, never by matching bytes (§11); a module recognises its own derivations by `effect_ids`.
- **Consumers tolerate repeats** and are idempotent by `(generation, sequence)`. A consumer resumes from its cursor
  through `ChangeSource.changes_since`; a cursor from another generation, or one older than the retained log, gets a
  **bootstrap** from a pinned snapshot instead (§8.4).
- **Retention.** The change log keeps every envelope for at least 30 days and at least back to the oldest cursor of a
  registered durable consumer, up to a cap of 1,000,000 envelopes per store; beyond the cap the slowest consumer
  bootstraps. These defaults are staged until M7 measures them.
- For consumers outside the engine, `subscribe` may wrap envelopes in CloudEvents (open, §18.6).

### 5.14 Recovery

Recovery runs at every lease acquisition and before any new plan. It settles from durable evidence, never from
inference:
- **Prepared, not published** (database profiles): `Recovery.inspect_incomplete` lists prepared publications;
  `Recovery.settle` either finds the publication id in a committed head record (the plan is `applied`; receipts are
  completed) or releases its reservations (the plan is resumable from its journal, or `contested` if its read set
  changed).
- **Published, receipt unrecorded**: the publication record names the request and plan; the receipt is written from
  it.
- **Folder steps**: the journal names each custody boundary; recovery compares the path's raw hash with the journaled
  pre- and post-image hashes. When the path holds neither (another writer wrote over it before recovery), the outcome
  is **ambiguous and held**: both possibilities are preserved and an attention item raised; Core never guesses which
  state the other writer saw.
- **Transfers**: `Recovery.resume(transfer_id)` reads both sides' durable records (§13.2).
- **Effects**: a pending effect receipt without a result is `unknown` and is never dispatched again blindly (§9.2).

### 5.15 Edits from outside the engine

Opening an ordinary vault can inventory it in memory. Feature activation starts with a read-only preview
([Files §4](../spec/pkf-0.18-files.md)). Confirm its current inventory and exact inputs before taking any write step.
Create new paths with no-replace semantics. Publish the manifest after checking the prerequisite files. The manifest
records activation. A partial plan leaves its receipts and recovery evidence.

| Who | How it is caught | Outcome |
|---|---|---|
| Obsidian's editor, with a note open | The plugin saves every open view of the file, then runs one `Vault.process` whose precondition is checked inside the callback (§14.2) | A precondition mismatch is a refusal with a sibling draft, or, for a rebaseable narrow edit, a recomputation (§5.9); without saving first, overlapping edits were garbled 30 of 30 times |
| Obsidian reserialising a header | Compare content hash and raw bytes | A byte-only change invalidates a pending raw-hash precondition but not a rebaseable edit's prior value. Leave the host bytes in place |
| A rename made in Obsidian | Obsidian's rename event, through the bridge; or, without it, the same `id` at a new path, or for a note without an id the same content hash in one inventory (a suggestion, never an identity) | Obsidian has already rewritten the links ([Files §12](../spec/pkf-0.18-files.md)); the `.base` links it leaves are proposed after its writes have settled |
| **Typora** (replaces the file on save; overwrites an external change made less than about a second before its save) | Index update from bytes; the applied-change check (§5.7) | An engine change Typora overwrote is an `overwritten-after-apply` review item, never silent |
| **VS Code family** (saves in place; refuses to save over a newer file) | Index update; an empty read is re-read after a settle interval | A conflict the person resolves in the editor; the engine sees the result as an ordinary edit, or `overwritten-after-apply` if *Overwrite* was chosen |
| Finder, vim, other editors | Index update from the file's bytes, from stable inventories only ([Replication §3](../spec/pkf-0.18-replication.md)) | A vim save over a plan's payload imports the payload as a candidate and the plan is `partial` |
| The Kit's `pkf` script or another level-1 writer | Index update from bytes; a new inode at the path | An ordinary outside edit; any pending precondition on the path is invalidated |
| A writer holding a file open after custody | The retained file changes | Imported as a candidate value |
| A replica, a carrier or the Git bridge delivering a whole file | The replica service (§11) | Reconciled with proven ancestry: checked propagation, acknowledgement, a conservative three-way text merge with a fresh precondition, or a preserved proposal. On a path with an open collaborative document, a merged result is applied as one checked live change ([Collaboration §8](../spec/pkf-0.18-collaboration.md)) |
| An independent program publishing to a database profile with the published procedure ([Store-SQL §4](../spec/pkf-0.18-store-sql.md)) | A revision the engine did not publish: a publication with no receipt of the engine's | The engine diffs the new manifest against the one it indexed, re-decodes every path whose decoded rows are older than its bytes, and invalidates pending preconditions on the changed entries; the edit is kept as written. An object the manifest names but the store lacks is `object-missing`, and a `contents` row that is missing or fails its hash is refused with Storage's code; either holds adoption of that revision until repaired. Independent publication is **exclusive**: while a collaborative document is open on a changed path, the publication's session check refuses it ([Storage §5](../spec/pkf-0.18-storage.md)) |
| SQL that edits decoded tables (`UPDATE notes SET body = …`) | Decoded-row integrity check (§8.5) | Not a write route. The row is detected, reported and rebuilt from the bytes |
| An mdbase tool editing the mdbase mirror (§10.8) | The mirror file's bytes no longer match the bytes the module last generated | A **type-change proposal**, never a silent regeneration or merge |
| `git checkout`, `reset`, `stash`, `rebase`, `merge`, `pull`, `sparse-checkout`, `clean` | The context id, then the Git hint ([Replica §3](replica-1.md)); scans wait while `index.lock` exists | Absences are review items labelled `git-change`; nothing is deleted. `git clean` takes no lock and changes no hint, so its removals are ordinary absences |
| A sync service removing a file | A local absence in a complete inventory | **Absence is never a deletion.** A reference stays unresolved while its header is absent or unavailable. Only explicit intent deletes a managed note |
| iCloud keeping a conflict as a hidden version | The item's unresolved-conflicts flag on an attribute change | Offered as a conflict to look at; marked resolved only after the person chose |
| A note appearing (Obsidian, a script, an agent, a sync, an import) | Index update from bytes | Preserve the note as written. Report new conflicts for existing typed relations and offer a repair |

### 5.16 Agent runs

A plan can carry a **run id**. A run records receipts: the steps applied, their bases, the resulting values and any
side effects. Its status is derived from the receipts (*unfinished*, *applied*, *partial*, *refused*, *reverted*, with
the number of review items). **Revert** is a plan of its own, with its own run id, idempotent by the key
`revert:<run>`: text is merged three ways line by line (a person's change that overlaps the run's change is a
conflict, kept with a review item), a header key by key, a move only if the record is still where the run put it and
the source path is free, a create only if unchanged. Custody (or, in database profiles, the revisions) that a
revertible run's receipts refer to is pinned until the run is released. In the test, reverting a run after a person
had edited its results met all 9 expectations, kept every edit, and left 3 conflicts for review.

## 6. Authority, capabilities and policy

[Policy 1](policy-1.md) holds the evaluation rules, grammars and tests; this section fixes what the kernel decides and
when. Authorisation decisions are kernel decisions: no surface, manifest or module can make one.

### 6.1 Principals and roles

Six roles give defaults; scoped capabilities narrow them by vault, contract, record, operation, field and destination
([Policy §2](policy-1.md), [Collaboration §5](../spec/pkf-0.18-collaboration.md)):

| Role | Default authority | Collaborative documents | r17 access level |
|---|---|---|---|
| `viewer` | Read and query authorised published data | Watch (read-only) | `read` |
| `commenter` | `viewer` plus review comments and annotations | Watch; annotate | `read` (plus annotations) |
| `contributor` | Propose changes; own branches | Edit own branches only | `propose` |
| `editor` | Apply specified changes; join authorised live sessions | Edit | `apply` |
| `publisher` | `editor` plus reviewed exports and published releases | Edit | `apply` (plus publish) |
| `administrator` | Membership, policy and operational configuration | as granted | — |

Take-out, raw-history access, execution, installation, provider egress and ordinary reading are **distinct
capabilities**: a role never implies the right to export a vault's history, to run a module or to send data to a
remote provider. Field-level permission needs a projected representation: a principal unable to see a field is never
given the raw Markdown file that contains it. An ordinary full-folder replica cannot enforce per-note privileges against
someone with local filesystem access; a selective replica gets a scoped manifest containing only authorised content
([Replication §2](../spec/pkf-0.18-replication.md)).

On a personal node, `apply` applies only to the node's own records; edits of the person's notes are always `propose`,
whatever a token says, and whether a proposal is applied is decided only by the person on the applying member (§5.10).

### 6.2 Grants

**Requests sync; grants do not.** A file under `plainkeep/` may request a module or a capability; it grants nothing.
An effective grant lives in the context's `grants.sqlite` (or, in the hosted service, in the organisation's service
policy), is made by a local person (or an administrator under service policy), and is **pinned** to: the module
artifact's digest; the capability; the provider's local configuration digest (endpoint, model, whether it is remote);
the approved field view; the egress scope; and the PKF behaviour that can change the effect, namely the content hashes
of the type notes whose behaviour keys the module acts on, the contract and binding digests it relies on, and the pack
lock entries ([Contracts §7](../spec/pkf-0.18-contracts.md)). A change to any of these suspends the grant until a
person re-approves it.

**Checked when the call runs.** A grant is checked at dispatch, not when its job was queued. A grant's epoch is the
number of matching revocations this device has applied. **Every revocation the device has seen, and how far it had
read each member's log, is remembered outside the vault**, so restoring an old log together with an old grant database
cannot bring a revoked grant back (in 0.7 it did in 7 of 250 random restore sequences), and a rewound log is detected.
A revocation made on another member takes effect when it arrives; a vault may opt in to a lease that requires a recent
heartbeat from every active member before any remote call.

**When authority is checked.** At submission, at dispatch of a queued job, at commit, and again before each response.
Revocation is serialised with publication: the check before each irreversible step runs under the writer lease.
Revoking authority fails queued and in-flight writes at their next check with `authority-revoked`, stops
subscriptions, ends collaborative connections (§12.12), and is recorded in the audit log. Steps that committed before
the revocation stay committed; the receipt is `partial` with the recovery details. A job never outlives the authority
it was started under.

### 6.3 Effects

Every operation, module call and job step declares its possible effects from a fixed vocabulary
([Operations §9](../spec/pkf-0.18-operations.md), [Policy §4](policy-1.md)):

| Effect | Example | Default |
|---|---|---|
| `read` | Read an authorised field or asset range | Per scope |
| `compute` | Run a local bounded calculation | Allowed within budget |
| `derive` | Produce replaceable derived data (a thumbnail, an extract, a vector) | Allowed within grant; classified `rebuildable` or proposed |
| `propose` | Submit a proposed portable change | Per role |
| `publish` | Apply an approved portable mutation | Per role and grant |
| `install` | Materialise an artifact into another application's managed location (a skill into `~/.claude/skills/`) | Separate approval bound to the exact artifact (§6.6) |
| `egress` | Release authorised information to a named destination (a hosted model, a remote MCP client, a Git remote) | Off unless granted for that destination; checked against the egress policy |
| `external-mutation` | A non-vault action (send a message, post, pay, call a write API) | **Off by default.** Messages, posts and payments stay drafts the person sends |

**The authoritative operation descriptor states the possible effects** ([Application API §2](application-api-1.md)).
CLI text, MCP tool annotations and module manifests describe them but cannot weaken them: MCP annotations are hints a
client must trust, so the engine evaluates effective authority itself. A module manifest that declares fewer effects
than its implementation exercises is refused at the gateway when the undeclared effect is attempted.

### 6.4 Scope before traversal

A principal's or module's scope (its types, its field view, its egress policy) is applied **before** link traversal,
aggregates, result counts and provider dispatch, not after: a due-date module that reads tasks receives tasks' `due`
and `status`, never the journal bodies those tasks link to, and a count it asks for counts only records it may see. A
result that would reveal a withheld record says only that something was withheld. This applies to search hits and
snippets, backlinks, context chunks, error messages, job output, attention items and change envelopes delivered to a
subscriber.

Every plan step is checked, including both the source and the destination of a move and every file a step derives
from; a step whose source and destination resolve to different levels gets the lower.

**Remote-capable instances get only what the egress policy allows.** A module instance that can send data to a remote
provider receives only policy-allowed data on every input path: record reads, query results, job arguments and
progress, and local-provider results are filtered before they reach it. (0.7 offered "fresh instances" for modules
that read private data; one leaked private text through its job progress and another through its queries.) A module
that needs withheld data runs local-only.

**Provenance** is assigned by the kernel to everything a module writes: records, state, caches, attachments, logs and
provider requests ([Records §10](../spec/pkf-0.18-records.md)). The egress policy follows it to every exit: anything
derived from a withheld record is withheld too, exports, shares and publishing included. When provenance is uncertain,
remote release fails closed; local processing stays possible.

### 6.5 The egress policy

The egress policy belongs to the engine or the service, not the format: rules a person or an administrator sets, kept
with the grants, that withhold records by any property, type, area link, contract or path (for example everything
linked to `health`, or tagged `private`). **An area rule follows `projects` links transitively**: a project that names
`health` as its area, and its tasks, are withheld with it ([Conventions §3](../spec/pkf-0.18-conventions.md)).
**Every consumer is a destination**: a provider, an MCP client (registered as local or remote), a share, an export, a
Git remote. Provider configuration is per machine (or, in the hosted service, per organisation), never in the vault;
credentials are references (an environment variable name or `op://…`), never values; results carry the provider's
identity (`model_id`). Detail: [Policy §4](policy-1.md).

### 6.6 Executable content

**Store, inspect, install and execute are four separate authorisations** ([Policy §5](policy-1.md)). A vault received
from someone else is safe to inspect and enables no skill, module, workflow, hook, CI job or editor plugin. Executable
host state restored from a backup or a transfer is restored inert until trusted ([Inventory §5](../spec/pkf-0.18-inventory.md)).
An install approval covers the exact projected artifact and its dependency closure (by digest) and goes stale when any
of them changes (`install-approval-stale`). A declaration inside an agent artifact asking for shell, tools or network
grants nothing ([Conventions §6](../spec/pkf-0.18-conventions.md)). Imported web text, OCR output, email and notes are
untrusted content and never gain instruction authority.

### 6.7 Sharing

Share, publish and collaborate are separate products ([Policy §6](policy-1.md)). A share's granularity is a record, a
folder, a manual collection, a project, a vault, or a dynamic query result under explicit policy. Before anything is
shared or published, Core computes and shows the **sharing closure**: selected records + explicitly included
attachments + required portable descriptors + permitted referenced records − withheld content, and explains which
references become unavailable. Dynamic external shares default to reviewed membership changes: a newly tagged private
note never becomes visible automatically. Revocation stops subsequent service access; it cannot erase copies made
earlier.

### 6.8 Remote surfaces and the hosted trust model

Remote callers reach a node or the hosted service through one authorisation layer ([Policy §7](policy-1.md)): an SSH
forced command that binds a server-selected principal and ignores anything the client says about identity, scoped and
revocable tokens sent only over an encrypted channel, a deny-by-default scope grammar with deny-first precedence, and
the node rule above. A peer's identity is always the principal the server authenticated, never an identifier the
client claims.

The first hosted service is a **disclosed trusted-service model**: the service reads the vault to index it, run
agents and publish collaborative documents; isolation between tenants is strong and tested; the owner holds take-out at
any time. It is not end-to-end encrypted. An encrypted profile is investigated separately because it changes search,
server-side AI, sharing and recovery (§18.5). Every new token, scope change and revocation is recorded in the audit log
([Policy §8](policy-1.md)).

## 7. Storage adapters

[Storage adapters 1](storage-adapters-1.md) holds the interfaces, guarantees and reference implementations; the
normative publication, retention and independence rules are [Storage](../spec/pkf-0.18-storage.md) and the physical
schema is [Store-SQL](../spec/pkf-0.18-store-sql.md). Storage adapters are **trusted adapters** (§10.1): they are part
of the trusted computing base and are not run through the module sandbox.

### 7.1 The five capability interfaces

r17's single interface assumed a per-entry compare-and-swap, which cannot express the real differences between a
native filesystem, a transactional database and edge storage. An adapter now implements five interfaces:

| Interface | Operations | Used by |
|---|---|---|
| `SnapshotReader` | `pin(selection)`, `inventory(snapshot, prefix, cursor)`, `read(snapshot, entry, range)`, `verify(snapshot)`, `release(pin)` | Snapshots, projections, transfer, backup |
| `ContentStore` | `reserve(digest, length)`, `stage(stream)`, `verify(reservation)`, `retain(reservation)`, `release(reservation)` | Plan step 4; transfer staging; collection's live set |
| `Publisher` | `current()`, `prepare(plan, read_set)`, `publish(prepared, expected_revision, authority)`, `status(publication_id)` | Commit (§5.6) |
| `Recovery` | `inspect_incomplete()`, `settle(publication_id)`, `resume(transfer_id)` | Recovery (§5.14), transfer (§13) |
| `ChangeSource` | `changes_since(cursor)`, `acknowledge(cursor)`, `bootstrap()` | Projections (§8), replicas (§11), subscribers |

### 7.2 Declared guarantees

Each adapter declares what it can promise. **The kernel never manufactures stronger consistency than the adapter
declares**: a caller that needs a guarantee the adapter lacks gets a weaker, labelled outcome (`partial`, an observed
rather than point-in-time capture, a proposal).

| Guarantee | `folder` | `sqlite-directory` | `postgres-object` | `edge-object` (experimental) |
|---|---|---|---|---|
| Atomic publication of many entries | No (journaled steps; `partial` possible) | Yes (one transaction) | Yes (one transaction; objects staged before) | Within one Durable Object transaction; objects staged before (to qualify) |
| Exclusion of external writers | Cooperating writers only | Yes for engine writers; independent publication is exclusive by procedure | As SQLite, plus database roles | To qualify |
| Snapshot consistency | Only with a filesystem snapshot or controlled quiescence (§13.3) | Yes | Yes | To qualify |
| Durability after acknowledgement | Per volume (fsync rules, §5.7); *written* only on FAT and phones | `synchronous=FULL`, WAL | Synchronous commit | Platform guarantee, to qualify |
| Conditional create, replace, delete | No-replace rename, exchange, custody compare | In the transaction | In the transaction | In the transaction |
| Streamed object reads and writes | Yes | Yes | Yes | Yes, chunked |
| Fencing and recoverable receipts | Lease file and journal | Head row, receipt rows | Head row, receipt rows | Object-local state |
| Resumable change feed | Watcher hints plus full reconciliation; no durable feed from outside writers | Envelope table | Envelope table, optional notification channel | Outbox |
| Independent read and publication | Read: yes. Publish: any editor (outside edits) | Yes (Store-SQL procedure) | Yes | Read via export only (to qualify) |

### 7.3 Physical profiles

| Profile | Recommended implementation | Role | Status |
|---|---|---|---|
| `folder` | Native files plus device-local SQLite for engine state | First implementation; Obsidian and existing vaults | M1 |
| `sqlite-directory` | `pkf-store/3` in SQLite plus a SHA-256 object directory | Local database applications, small servers, tests, the independence test | M1 |
| `sqlite-snapshot` | One immutable SQLite artifact with chunked objects, made through the SQLite backup API | Offline analysis, handover, portable application snapshots (§13.4) | M1 (export), read-only |
| `postgres-object` | `pkf-store/3` in PostgreSQL plus an S3-compatible object store | Reference hosted implementation | M7 |
| `edge-object` | A SQLite-backed Durable Object per vault (head, chunked note bytes, publication records, outbox) plus R2 objects; D1 at most a derived projection | Edge and serverless, after qualification | Experimental, M11 |

**Placement** is a versioned property of a profile, described once in [Storage §3](../spec/pkf-0.18-storage.md). The
default is 0.17's deterministic path-and-size rule, which is a rule about paths and sizes, not about "notes versus
binaries": a file entry of at most 8 MiB (8,388,608 bytes) whose name ends in `.md` or `.base`, or whose path starts
with `plainkeep/`, is database-located; every other file entry is object-located; comparisons are case-sensitive on
stored bytes, so `Scan.MD` goes to object storage and a small ignored `Archive/old.md` goes to `contents`; host-state
and external-root entries follow the rule the profile states for them. Activation and indexing never move bytes.
Profiles may chunk large database-held bytes; the raw digest and length are independent of chunking.

**The edge profile's constraints** are documented platform limits, not assumptions: D1 caps a string, BLOB or row at
2,000,000 bytes and runs transactions through its API and batches; a SQLite-backed Durable Object caps a row and has
bounded per-object storage; R2's strong consistency helps verification but there is no transaction spanning R2 and a
Durable Object; D1 and a Durable Object never both own the head ([Deployments §5](deployments-1.md); sources:
Cloudflare's D1 limits, D1 database API, Durable Objects limits, R2 consistency and Durable Object SQLite storage API
pages, as cited in [Page 39 · Design proposal](../pages/39-design-proposal.md) §§4.3, 4.6). An 8 MiB note cannot be
assumed to fit one row there.

### 7.4 What the kernel needs from every adapter

- Every byte the engine reads is verified against its hash (`contents` rows and objects alike); a mismatch is
  `content-corrupt` and the entry is unavailable, never substituted.
- An adapter reports its declared guarantees and limits through `capabilities` (§15.3), and the kernel chooses the
  route from them (custody or transaction; point-in-time or observed capture).
- An adapter performs the probes its profile requires before its first write: volume probes for `folder`
  ([Storage adapters §4](storage-adapters-1.md)), collation (`C`) and schema probes for PostgreSQL, foreign-key
  enforcement and byte-class validation for SQLite ([Store-SQL §6](../spec/pkf-0.18-store-sql.md)).

### 7.5 Limits are part of the contract

Every adapter states its maximum row, object, path, transaction, manifest and decoded-value sizes, and its streaming
rules, and the qualification suite tests each at its boundary ([Store-SQL §6](../spec/pkf-0.18-store-sql.md)). Core
checks a plan against them at validation (§5.5 step 2) and refuses with `limit-exceeded` and the limit's name before
staging anything. A decoding limit never becomes a preservation limit: a note too large to decode is still stored,
transferred and verified byte-exact; its decoded rows carry an explicit partial-decoding state.

### 7.6 Retention and collection

[Storage §6](../spec/pkf-0.18-storage.md) owns retention and collection. Collection coordinates with publication
through durable state: unreferenced → eligible after retention → deletion reserved → rechecked → deleted → completed.
A writer meeting a deletion reservation waits for completion or establishes a fresh version the pending deletion cannot
remove. The live set includes current and retained revisions, manifest ancestors, pins, staging reservations,
snapshots, history, collaborative working-state objects, feature-log and recovery artifacts and every registered
durable reference.

**Concurrent collection is cut from the first storage milestones.** Core offers collection only as the maintenance
operation `org.plainkeep.op.collect@1`, bounded in objects and time, on a **quiescent** store: no open publication, no
open collaborative document, no staging reservation younger than the retention period, and the writer lease held by
the collector for the whole run. Without that evidence it refuses (`collection-not-quiescent`) and raises a
`retention` attention item. Concurrent collection returns only after its protocol passes an interleaving test under
the model checker (§17.4).

### 7.7 Snapshots to object storage

A database-profile store MAY publish a revision to object storage as a self-describing snapshot: the revision's
manifests plus every byte they reach, readable with no database ([Transfer §5](../spec/pkf-0.18-transfer.md)). Core:
- writes snapshots under a **per-generation namespace**, `snapshots/<generation>/<sequence>/`, so a restored database
  in a new generation never collides with snapshots of the old one;
- **verifies every selected manifest and every reachable byte** (raw hash, not size) before publishing the snapshot,
  including the host-state and root closures;
- writes `head.json` last, create-only, and registers the snapshot afterwards; recovery finds a `head.json` without a
  registration and either verifies and registers it or removes the incomplete snapshot;
- exports at most one revision per period (default 15 minutes, and only when the head moved) and always the revision a
  take-out or backup pins; the hosted service runs it by default. The period is staged until M7 measures the cost.

Take-out can be served from a snapshot without touching the database.

### 7.8 Qualification

Every writable adapter passes one black-box suite before Core makes a claim for it ([Storage adapters §8](storage-adapters-1.md),
[Conformance §4](../spec/pkf-0.18-conformance.md)):

| Test family | Required proof |
|---|---|
| Identity | Exact inventory and byte round trip, including untyped and undecodable files |
| Placement | Boundary sizes, location changes, duplicate content and cross-location renames |
| Independence | Outside reader and exclusive outside publisher where claimed |
| Publication | Two writers, stale operations, missing receipts, changed read sets, unrelated head contention |
| Recovery | Kill before and after each durable transition, recover twice |
| Retention | Pin, reuse, collection and abandoned staging (concurrent only once enabled) |
| Limits | Path length, enormous notes, enormous manifests, quota exhaustion and partial reads |
| Transfer | Every supported source and destination pair, interrupted copy and move |
| Restore | Independent restore, fresh generation, stale peer reconnect and missing object |
| Projection | Incremental rebuild equals complete rebuild, including unchanged inbound links |

## 8. Projections and incremental maintenance

### 8.1 What a projection is

A projection is derived, rebuildable state computed from a revision under versioned rules. It holds no user input
(§3.6). Each projection declares ([Storage §7](../spec/pkf-0.18-storage.md)):
- its **source snapshot** (the revision it reflects);
- its **interpretation digest** (§2);
- its **dependencies** (the inputs and relationships each row consulted, §8.3);
- its **frontier** (the last envelope applied);
- its **rebuild route** (from which revision, with which rules);
- its **read mode** (§8.2).

| Projection | Service | Rebuilt from |
|---|---|---|
| Decoded rows behind the `pkf_v1_*` views: files, notes, properties, items, links, diagnostics, state | index | Bytes and inventory |
| Link results with both functions (`navigate` with host-dependent candidates, `target`), bindings history, collision keys | index | Decoded rows, names |
| Section inventory and anchors; fragment-link resolution | index | Decoded bodies |
| Typed projection, defaults, inverses, contract membership, bundle inventories, dataset row indexes | types, contracts, index | Decoded rows, type notes, contracts, bindings |
| Manual and dynamic collections, saved-view results | index | Decoded rows, view artifacts |
| Selector state for annotations and citations (`current`, `moved`, `changed`, `ambiguous`, `unavailable`) | index | Bodies, assets, revisions |
| Full text, chunks | index | Decoded bodies and extracts |
| Embeddings, thumbnails, palettes, media probes | runtime (derived extensions) | Bytes, extracts, provider fingerprints |
| Attention counts | kernel | Queue |

**FTS and vectors are derived extensions** keyed by entry, raw hash, extraction version, chunk and model
([Storage §10](../spec/pkf-0.18-storage.md)). Authorisation applies before hits, snippets or counts are returned
(§6.4). Nothing embeds the whole vault by default (§9.7).

### 8.2 Read modes

Every read names its mode, and every result states the mode and the revision it reflects ([Storage §7](../spec/pkf-0.18-storage.md)):

| Read mode | Meaning | Typical use |
|---|---|---|
| `at-revision` | Exactly the requested revision, or `unavailable` | Previews, approvals, exports, citations |
| `current` | The current verified published revision; waits for projections to catch up or reads bytes directly | Plan inputs, `read` of a record |
| `eventual` | The most recently indexed revision, returned with that revision explicitly | Search lists, galleries, counts |
| `live` | A named collaborative working state (document and heads) | Reading a note others are typing in |

A search UI can offer `eventual` results. **A destructive operation, an authorisation decision and an agent action
recheck current inputs** at commit, whatever mode their preview read (§5.2). An index that is behind never quietly
serves as `current`.

**Freshness** is a watermark: `snapshot(scope, min_freshness)` returns only after the projections cover a revision at
least as new as requested; plans carry the snapshot token. A snapshot watermark cannot authorise a mutation by itself.

### 8.3 Dependency tracking

Incremental maintenance follows the data each row actually consulted, not only the paths that changed. When a row is
computed, the index records its **dependency keys**: the entry and raw hash it decoded; every name key it looked up
(so a new note that makes `[[Kitchen]]` ambiguous invalidates every row that resolved `Kitchen`); every id it looked
up; every heading anchor it resolved; the type note, contract and binding digests it applied; and the manifest digest.

| Change | Invalidates |
|---|---|
| A note's header changed | Its typed projection; inverse relations targeting it; contract membership; collections and views that filter or sort on changed keys |
| A note's heading changed or moved | Its section inventory; incoming fragment-link resolutions (`[[B#old]]` in unchanged `A.md`); citations and annotations whose selectors point into it |
| A path added, removed or renamed | Name-key resolutions for its basename and every alias; bindings that reached it; folder-scoped views |
| An id appeared, moved or became contested | Every link and reference resolved through that id |
| A type note, contract, binding or the pack lock changed | Every row computed under the old digest for that type or contract (by interpretation digest) |
| The manifest changed (activation, `ignore`, roots, link form) | Every row: the vault-wide interpretation digest changes and a full rebuild runs |
| A codec or resolver version changed | Every row: full rebuild |

### 8.4 Full rebuild and bootstrap

**Full rebuild is the fallback, never an error path.** Core rebuilds a projection entirely when dependency analysis is
uncertain, when the old indexed manifest or the change log behind the projection's frontier has expired, when the
interpretation digest changed vault-wide, or when a consumer's cursor is from another generation. Core builds a full
rebuild first and adds incremental maintenance only against a **differential test**: after any sequence of changes,
the incremental projection must equal a full rebuild from the same revision, row for row (§17.5).

### 8.5 Integrity of decoded rows

Decoded rows are not a write route ([Storage §8](../spec/pkf-0.18-storage.md)). Each decoded row carries the raw hash
of the bytes it came from, the interpretation digest and a **row digest** over its own decoded values. A verification
pass (on every catch-up, and on demand through `verify`) recomputes the row digest; a row whose values were edited
while its `raw_hash` stayed the same fails and is reported (`decoded-row-mismatch`), and the row is rebuilt from the
bytes. The public views expose the row digest so an independent reader can make the same check.

### 8.6 Where projections live

- **One schema, every profile.** The decoded tables are `pkf-store/3`'s decoded tables
  ([Store-SQL §2](../spec/pkf-0.18-store-sql.md)). In the `folder` profile they live in the context's `index.sqlite`,
  created from the same DDL; the tables that hold authority in a database profile (`contents`, manifests, the head)
  stay empty there, because the files are authoritative. In a database profile they sit beside the bytes in the
  vault's database and the publication's transaction updates the rows of the entries it changed (or marks them
  `decode_pending` when decoding is deferred). So a query compiled for one runs on the other, and dropping the decoded
  rows and rebuilding them gives the same rows.
- **Public read views.** The versioned, read-only views `pkf_v1_state`, `pkf_v1_files`, `pkf_v1_notes`,
  `pkf_v1_properties`, `pkf_v1_items`, `pkf_v1_links` and `pkf_v1_diagnostics` ([Storage §8](../spec/pkf-0.18-storage.md))
  are defined over the decoded tables in every profile, including the `sqlite-snapshot` export. They expose source
  revision, tree hash, index revision, codec and resolver versions, freshness, path, raw hash, id, decoding status,
  exact decimals and the absent/null/empty/unsupported distinctions.
- **Engine tables** carry the prefix `x_core_` (inside the `x_` prefix Storage reserves for implementations): link
  results with both functions, bindings, collision keys, dependency keys, full-text rows (FTS5 on SQLite;
  PostgreSQL's full-text search in the hosted profile, staged until compared), the chunk index, the dirty-path queue,
  the plan journal, receipts and outbox, and each service's state tables (`x_core_replica_*`, `x_core_live_*`).
  Query's helper relations (`query_files`, `query_values`, `query_link_props`) are temporary projections created per
  query session, never persistent tables ([Query §6](../spec/pkf-0.18-query.md)).
- **Bindings are diagnostic history.** A rebuild never removes a current bare-name ambiguity or authorises an action by
  old path.

### 8.7 Staying correct with a folder

Watcher events are hints that feed a durable dirty-path queue with a commit cursor; after a gap (an overflow, a context
change, sleep, a restart without a resume token) a full inventory runs and compares `(size, mtime_ns, ctime_ns, inode)`,
hashing on any difference (in the test, 100 of 1,000 edits made during a gap kept their size and modification time and
were caught only by `ctime`). After catch-up the index must equal a rebuild. Inventories count only when stable
(no `index.lock`, the same context and Git hint at start and end); placeholders are unavailable, never missing and
never hashed; editor scratch files are never notes; an empty read is re-read after a settle interval; opening a file
is not editing it. These detection rules are normative in [Replication §3](../spec/pkf-0.18-replication.md) and
implemented once, in [Replica §3](replica-1.md), for both a lone folder and a replica. In a database profile a gap is a
missing envelope sequence, and catch-up is a manifest diff followed by re-decoding every path whose decoded rows are
older than its bytes.

### 8.8 Chunks and context

**Chunks** (one per section, plus text before the first heading; keyed by path or id, content hash and sequence; UTF-8
byte offsets into the canonical body; the section's selector; a token estimate) serve the `context` operation for
agents ([Application API §5](application-api-1.md)). A context request returns a versioned manifest of the authorised
records and ranges supplied, with citations and a token budget ([Conventions §6](../spec/pkf-0.18-conventions.md)).

### 8.9 Measurements

At 100,000 records (70,000 files and 30,000 table rows, before tables were retired; Python, so upper bounds; a cold
disk cache could not be produced without administrator rights):

| Measure | Result |
|---|---|
| Warm open | 2–9 ms |
| Full inventory | 0.3–0.75 s |
| Catch-up after a watcher gap | 1.1–3.6 s; equal to a rebuild |
| Rename linked from 4,290 files and 1,000 rows | 2.4 s, 0 post-validation problems |
| Chunk index | 321,597 chunks in 16–42 s |
| Phone memory, checkpoint applied row by row | 60 MB peak (104 MB if a 4 MB chunk is decoded whole) |

Earlier Rust measurements at 10,000 notes still stand: first index 1.31 s, warm start 42 ms, reindex 2.1 ms, durable
commit 10.1 ms, FTS5 search 6 ms. Projection freshness and the cost of dependency tracking are measured on the
benchmark vault (§18.3).

## 9. Runtime, jobs and effect delivery

[Runtime 1](runtime-1.md) holds the execution detail. This section fixes the rules every service and module meets.

### 9.1 Structured concurrency

- Every operation belongs to a **request, job or service scope** with an owner, a deadline and a cancellation route;
  child work inherits them and cannot outlive its scope.
- **All queues are bounded.** A full queue pushes back; it never drops work silently. Event queues never block the
  publisher (a full module queue pauses the module, which resumes with a resync, [Module SDK §5](module-sdk-1.md)).
- **No publication lock is held by long work.** Parsing, hashing, extraction, indexing and module code run before the
  publication step, outside the commit executor; CPU-bound and untrusted code run on separate executors.
- **One coordinator per active vault**, which serialises the final short publication step; everything before it runs
  in parallel.
- **Cancellation after external dispatch returns `unknown`** when completion cannot be proved. **Scope termination
  never discards a committed result**: a result that was committed is recorded and reported even if its caller has
  gone.

### 9.2 Jobs, effects, attempts and leases

Four identifiers, each with its own lifetime ([Runtime §3](runtime-1.md)):

| Identifier | Lifetime | Used for |
|---|---|---|
| Job id | One logical processing request | Progress, cancellation, the run it belongs to |
| Effect id | One intended externally observable action, **stable across retries and lease changes** | Deduplication with a provider; the pending and result receipts |
| Attempt id | One execution attempt | Logs, per-attempt receipts, metrics |
| Lease term | The current authority to execute | Checked by the effect gateway **at dispatch**; never part of a deduplication key |

r17 put the term inside the deduplication key (`<job>:<term>:<step>`), which defeats deduplication exactly when a job
changes owner. In r18 a provider that accepts a deduplication key or a conditional request receives the effect id; the
gateway refuses a stale term before dispatch with `term-stale`.

**Side effects have receipts.** Before a provider call with an effect, the job writes a durable *pending* receipt with
the effect id and the term it holds; after it, the result. A crash between the two leaves `unknown`, never a silent
retry: the job retries only through a verified deduplication protocol with that provider, and otherwise asks a
person. A provider timeout is `unknown`, not failed. (In 0.7 a call that succeeded just before the worker died was made
again; the 30-case kill grid now gives at most one effect.) Pure deterministic steps retry freely; staged writes resume
from their durable plan and operation id.

Jobs are **bounded** (time, calls, tokens, bytes, cost), **cancellable** (reporting whether the work ran, did not run,
or is unknown), **resumable** (progress in module state, checkpointed) and have **one owner** holding the job's lease.
An agent loop's writes are plans under the module's write grant (propose by default), grouped in a run (§5.16).

**Schedules** name a timezone and say what happens across daylight-saving changes and missed runs: a daily slot that
does not exist on the spring change day runs at the next valid time, an hourly schedule has 23 or 25 slots on change
days, and missed runs are either collapsed into one or skipped, as the schedule declares (tested for Europe/Budapest;
[Runtime §3](runtime-1.md)).

### 9.3 The processing model

Every pipeline follows one shape ([Runtime §§4–6](runtime-1.md)):

```
input → capture original → identify and register → extract → enrich → index → present
             └──────────────── immutable evidence ────────────────┘
```

The original is captured, sealed and registered before expensive work: a failed OCR job never makes a source
disappear, and a model upgrade never forces recapture. Each stage has its own recovery boundary. Today's ingestion
flow is an instance:

| Stage | What happens |
|---|---|
| Arrive | The browser extension, the share sheet or a Shortcut, a connector, the CLI, Obsidian, a drag into an application. Remote captures post to the node or service with a capture-only token |
| Capture | A capture bundle (URL, HTML, selection, files) becomes one **new** source record through a plan, never an edit of an existing note. Its id is derived from its namespaced external id, so a second clip, a rerun or two offline devices make one record |
| Keep | The original (photo, PDF, recording) is kept as a file and sealed by its raw hash; an article snapshot or platform captions are sealed content ([Conventions §5](../spec/pkf-0.18-conventions.md)) |
| Extract | Per medium, by the defaults in [Runtime §6](runtime-1.md) |
| Enrich | Description, keywords and summary as derived content with provenance; embeddings; concept and hub links as proposals |
| Index and present | Search, views, the attention queue; the person triages proposals |

**Large originals** may stay outside the vault folder in a declared external root ([Files §10](../spec/pkf-0.18-files.md)):
the manifest declares the root by a portable name and a record refers to an original as `root:<name>/<path>`. A
client's original under `in/` is append-only. A transfer captures the referenced files of declared roots as entries
and remaps the root ([Transfer §2](../spec/pkf-0.18-transfer.md)); an undeclared absolute path, a URL or a cloud
placeholder cannot satisfy a complete transfer and is reported `external-unavailable`.

### 9.4 Recipes

A **recipe** is a portable declaration of a bounded processing graph: versioned steps (`document.extract@1`), typed
inputs and outputs, optional steps, explicit joins and bounded fan-out ([Runtime §4](runtime-1.md)). The runtime binds
each step to an authorised implementation through capability dependencies (§10.5) and checks authorisation; a recipe
can request an embedding capability but never grants access to a hosted model. Agent loops are separate budgeted
activities, not recipe steps. A general workflow language is not part of PKF.

### 9.5 Derivations and caching

A **derivation key** identifies a reusable computation ([Runtime §5](runtime-1.md), [Records §10](../spec/pkf-0.18-records.md)):

```
input digests and selectors + operation and interface version + module artifact digest
+ recipe and normalised parameters + provider/model fingerprint + interpretation digest
```

scoped by the authorisation (isolation) domain: identical bytes in two tenants never authorise cross-tenant reuse. For
non-deterministic AI processing the key identifies the computation, not the output: the actual output digest and the
recorded run remain the evidence. A durable derivation records inputs and revisions, selectors, the producing module
and its digest, the fingerprints, the output identity and digest, time, actor and review state, following W3C PROV
(entity, activity, agent), beside the derived content or in a provenance artifact, never with private paths or
credentials.

### 9.6 Media

Each medium has its derived artifacts ([Runtime §6](runtime-1.md)): images (dimensions, preview, orientation,
palette, OCR, perceptual similarity), PDFs (text layer, page images, OCR, sections, tables, annotations), voice
(transcript, language, timestamps, speakers), video (technical metadata, keyframes, captions, audio transcript, time
anchors), web pages (original snapshot, readable article, metadata, highlights, canonical URL evidence) and design
files (preview, dimensions, optional parts). Selectors follow the W3C Web Annotation model (Markdown sections, text
quotes with context, PDF pages and regions, image rectangles, media time ranges) with revision evidence and the states
`current`, `moved`, `changed`, `ambiguous`, `unavailable` ([Records §8](../spec/pkf-0.18-records.md)).
**Re-extraction never replaces a human correction**: an edited transcript is authored content with a derivation
relationship, and a new extraction is another candidate version written beside it.

### 9.7 Search and AI providers

Exact and structured queries, full-text search, optional embeddings and optional hybrid ranking are separate providers
([Runtime §7](runtime-1.md)). Every result carries its source, revision, matched ranges and retrieval method. Nothing
embeds the whole vault by default: the owner controls scope, cost, provider, retention and reprocessing. An AI output
used to change durable information goes through the same plan, review and permission rules as any other write.

Providers know nothing about vaults. A provider that fails fails its caller's call, never the kernel. An effect a
provider makes is fenced and receipted (§9.2).

### 9.8 Budgets and privacy

Budgets apply at the operation, job, module, vault and organisation levels: input and output bytes, CPU and elapsed
time, provider calls, tokens or media duration, estimated and actual cost, concurrency ([Runtime §8](runtime-1.md)).
Cost is **reserved before dispatch**, reconciled afterwards, and an uncertain bill is reported as such. Privacy follows
derived data: a summary, a vector, a thumbnail, a progress message or a citation can disclose its source, and carries
its source's egress classification (§6.4).

### 9.9 Gates that check, not trust

A `considered` list only records a claim of lookup, and word-overlap gates miss paraphrases. So:
- **Context tokens.** `context(query)` returns candidates and a token recording which records were shown. A `create`
  that a knowledge gate guards must carry a token whose shown set includes every record the gate finds similar. The
  gate checks what the agent was shown, not what it says.
- **Similarity** is word overlap plus embeddings when semantic search is enabled.
- **Proposing, not refusing, by default.** A near-duplicate goes to the review queue. A gate becomes mandatory only
  after a labelled evaluation on real captures (extend, create, supersede) measures false creates and false refusals
  below a set threshold.

### 9.10 Connectors

Calendar, email, bookmarks and readers are connector modules with a remote or format provider. They create records
with deterministic ids from namespaced external ids; keep cursors as `operational-recovery` state; write only through
plans; remember deleted external ids as tombstones (§3.7); and **never transmit**: outbound actions produce drafts
(`external-mutation` is off by default).

## 10. Module discovery and execution

[Module SDK 1](module-sdk-1.md) holds the manifest schema, the WIT worlds, the lifecycle state machine, the budgets and
the developer tooling.

### 10.1 Trust classes and module kinds

| Trust class | Examples | Execution |
|---|---|---|
| Declarative contributions | Types, templates, views, contracts, bindings, recipes, packs | Data interpreted by Core; no code runs at installation |
| Sandboxed modules | Importers, extractors, processors, validators, agent tools, custom views, connectors | WebAssembly components under Wasmtime, with capability handles only |
| Trusted adapters | Filesystem, database and object storage, authentication, host bridges, native media APIs | Explicitly trusted host code, installed through a trusted path and described as fully trusted |

| Kind | Receives | Produces |
|---|---|---|
| Schema pack | An installation preview | Types, contracts, bindings and passive artifacts |
| Importer | A scoped source stream | Candidate records and assets |
| Extractor | A content stream and media type | Text, segments and metadata |
| Processor | Authorised inputs | Derived artifacts or staged changes |
| Validator | A candidate record or plan | Deterministic diagnostics |
| View | Query results and actions | Declarative presentation |
| Connector | A named provider capability | Imported events or staged changes |
| Workflow | Typed inputs and step results | A bounded job graph |
| Agent tool | A typed operation request | A checked result or a proposal |
| Host bridge | An explicitly managed host location | A verified projection |
| Replication adapter | Revision streams and acknowledgements | Replica changes |
| Storage adapter | Trusted content and publication interfaces | A qualified store |

### 10.2 The manifest

A module is described by `module.json`, machine configuration whose schema is versioned independently of PKF
([Module SDK §3](module-sdk-1.md)). An illustration:

```json
{"id": "org.example.image-palette", "version": "1.2.0", "runtime": "wasm-component", "api": "^1.0",
 "requires": {"contracts": ["org.plainkeep.contract.asset@1"],
              "capabilities": ["record.read", "asset.read", "derivation.write"]},
 "provides": ["org.example.palette.extract@1"],
 "inputs": {"media_types": ["image/png", "image/jpeg"]}, "outputs": ["palette"],
 "triggers": ["asset.created", "asset.content_changed"],
 "state": "rebuildable", "network": "none", "writes": "propose",
 "effects": ["read", "compute", "derive", "propose"],
 "limits": {"memory_mib": 128, "input_mib": 64, "wall_ms": 5000, "concurrent_jobs": 2}}
```

A module requests capabilities; the kernel resolves them against actual grants and reports the resulting scope before
anything is enabled, and again when an update asks for more.

### 10.3 Lifecycle

```
discover → authenticate artifact → validate compatibility → resolve dependencies → preview requested authority
         → install inactive → grant → activate → checkpoint → update or suspend → uninstall
```

A vault may contain a **request** for a module; **opening a vault never downloads or runs code**. Uninstall removes
`rebuildable` caches, keeps portable data, and asks about durable state (export, retain or remove).

### 10.4 Execution

WebAssembly components with WIT interfaces under Wasmtime are the first portable execution interface
([Module SDK §5](module-sdk-1.md)). The host interface uses scoped resource handles (§4.4), never serialised vaults.
Kept from r17's measured sandbox (`proto/sandbox/`, 15 tests, an unrelated commit kept completing in every one): no
default filesystem, environment, process or network; fuel, memory, wall-time and stack limits; an outer timeout around
calls that block inside the host; host-call and host-time budgets; bounded payloads crossing the boundary and
streaming; deadlines; publication queued to the kernel's committer with a per-module rate and fairness between
modules; virtual clocks unless a clock is granted; isolation between remote-capable and private-data-capable
instances. Native extensions are possible only as explicitly fully trusted code. **First-party modules implement the
same semantic interface and pass the same tests as third-party ones**, even when statically linked, so no private
superior interface grows inside the official distribution.

### 10.5 Composition

Modules compose through **typed capability dependencies** ([Module SDK §6](module-sdk-1.md)): a module depends on an
interface version (`DocumentExtractor@1`), not on a package. Rules: explicit provider choice when several qualify;
cycles detected before activation; no hidden fallback from local to remote processing; no network lookup to compose
installed modules; delegation only narrows authority, and a module cannot increase its authority by invoking a more
privileged dependency.

### 10.6 State classes

Every durable module output is classified into one of the six classes of §3.6 ([Module SDK §7](module-sdk-1.md)). A
"cache" that holds user corrections is misclassified: if a classifier proposes ten labels and a person accepts three
and adds two, those five are `portable-data` in the record and survive the classifier's removal.

### 10.7 Distribution

A package is `module.json`, `component.wasm`, `interfaces/`, `schemas/`, `fixtures/`, `LICENSE`, checksums and
signatures; local directories, offline archives, organisational and public registries share one metadata format; the
installation lock pins the exact artifact digest; a public registry uses The Update Framework's signed metadata and
rollback protection ([Module SDK §8](module-sdk-1.md)). Changes to requested capabilities, executable artifacts,
provider configuration, relevant type behaviour or egress scope need re-authorisation (§6.2). Ids are reverse-DNS
(`org.plainkeep.module.media`); local development ids need no registry; core ids are reserved.

### 10.8 First-party modules

First-party modules ship with Core as optional features and pass the same contract tests as third-party ones.

| Module | Kind | Purpose | Writes | State | Milestone |
|---|---|---|---|---|---|
| `types` | schema service | [Types](../spec/pkf-0.18-types.md): activation, validation, defaults and inverses, the JSON Schema projection, templates, behaviour keys and protection checks, type versions and migrations | Checked plans | Kernel receipts for freeze evidence | M3 |
| `contracts` | schema service | [Contracts](../spec/pkf-0.18-contracts.md): contracts, bindings, resolution, packs and the lock, previews of changed meanings, migrations, mdbase-compatible artifacts | Checked plans; proposals for pack upgrades | None | M3 |
| `knowledge` | processor, validator | The `knowledge` convention: extend, confirm, supersede, link, add to a hub; claims and gates (§9.9); citations and drift; freshness; the LLM-wiki recipe | Propose or scoped apply | `rebuildable` | M3 (operations), M5 (jobs) |
| `action` | validator, workflow | The `action` convention: statuses, recurrence, periods, due and overdue | Apply | None | M3, M6 (jobs) |
| `agent` | schema pack, validator | The `agent` convention: prompts, instructions, agents, skills, workflows, memory with lifecycle, context collections, evaluations, projections ([Conventions §6](../spec/pkf-0.18-conventions.md)) | Propose | None | M4 |
| `collection` | schema pack, view | The `collection` convention: manual, dynamic and annotated collections, galleries ([Conventions §7](../spec/pkf-0.18-conventions.md)) | Apply | None | M4 |
| `media` | extractor, processor | The `media` convention: sealed originals, asset records materialised on need, derived data with provenance and the re-extraction rule, previews, part readers (tldraw, Excalidraw JSON, Canvas JSON, SQLite schema, EPUB, STL) | Propose | `rebuildable` | M5 |
| `capture` | importer | Turns a capture bundle into a new source record | Apply (new records only) | None | M5 |
| `journal` | processor | One line per run in the day's entry, optional; on the node, the node's own log note, or a proposal to the day's entry | Apply (own records) | None | M6 |
| `full-text-search` | search provider | Ranked search over the index, part text included, with property facets | No | `rebuildable` | M2 |
| `semantic-search` | search provider | Vector search blended with full text, including images | No | `rebuildable` | M5 |
| `ai-assist` | processor | Distil, triage, describe, summarise | Propose | None | M5 |
| `schedule` | workflow | Due workflows and the agent queue (§9.2) | Propose | `operational-recovery` | M6 |
| `replica` | replication adapter | Folder replication (§11); carrier routes; history on the node (§13.10) | Apply through the replica protocol | `operational-recovery` | M8 |
| `live` | service | Collaborative working documents (§12) | Publication through checked plans; branches as proposals | `operational-recovery` | M9 |
| `git-bridge` | connector, host bridge | Mirrors a vault to and from a Git remote; proposals as pull requests (below) | Apply when bases match; proposals otherwise | `operational-recovery` | M6 |
| `interop` | host bridge, importer | Host-profile mirrors (the mdbase mirror, below); conversions from Notion, Craft and Anytype exports, OKF and JSONL with a receipt | Propose mirrors; apply conversions | `operational-recovery` (last generated bytes) | M3 (mdbase), later |
| `skill-projection` | host bridge | The projection pipeline into agent host folders (§14.8) | `install` effect, separately approved | `operational-recovery` (deployment records) | M4 |
| `evidence` | processor | The `evidence` convention (deferred) | Propose | `rebuildable` | deferred |

Whole-vault import and export are transfers (§13), not conversions; `interop` keeps only conversions from foreign
formats.

**Types are proposed, not applied.** A module or agent that adds or changes a type note, a contract or a binding does
so as a proposal whose preview shows the artifact, the result of `check_type`, its JSON Schema projection, the changed
meanings and every record the change would leave invalid ([Contracts §8](../spec/pkf-0.18-contracts.md)). A person
applies it, unless that person granted `apply` on `plainkeep/types/` (or `contracts/`, `bindings/`). A person editing
those folders by hand is an outside edit: the artifact is checked and used only if it passes.

**Scoped apply.** A person may grant a module or an agent `apply` for one scope instead of proposing: the records a
hub links (an LLM wiki's index), one type's records, one project's records. Everything outside the scope stays a
proposal.

**Lifecycle of protected values.** Compute the display (effective) value from the current type note; a displayed
default never activates behaviour ([Types §5](../spec/pkf-0.18-types.md)). Run an effect only from an explicit valid
status. Check transitions against the stored prior state. Preserve freeze evidence in checked receipts across an index
rebuild. A backward status step carries that evidence forward. An explicit unfreeze is a checked plan that names the
record and protection it releases. When an imported record lacks the evidence needed to validate a protected edit,
hold it and ask. The `action` module creates one successor for each checked task-note completion, keyed by the
completion receipt; the Tasks plugin owns repeating checkboxes.

**Mirrors and projections are derived.**
- A mirror is keyed by the type's `name`, never by its label, and written only under `plainkeep/mirrors/<host>/`, or at
  a root path the person consented to in a checked preview. It is created with no-replace.
- The module keeps the bytes it last generated for each mirror. It regenerates a mirror only while the file still has
  those bytes; otherwise it shows the edit as a diff and, where the host field maps to a type or contract key, as a
  **type-change proposal**. `generated_by` in a file never authorises replacing it.
- A mirror for a profile whose rows are documented but not measured (Tolaria) is preview-only.
- A projection outside the vault is a **copy** by default, made through a checked preview of its destination and
  checked against the layout the tool accepts. A symbolic link is offered only on request, with the warning that a tool
  writing through it edits the vault. A projection that drifted is reported, never merged back (§14.8).

**The mdbase mirror** ([Hosts §5](../spec/pkf-0.18-hosts.md), [Contracts §9](../spec/pkf-0.18-contracts.md)). So that a
generic mdbase reader can read and validate a PKF vault offline, `interop` generates, with a preview and the person's
consent:
- `mdbase.yaml` at the vault root, the one root file outside `plainkeep/`, written only with consent and named as such
  in the preview: `explicit_type_keys: [type]`, `validation: warn`, the vault time zone, `types_folder` under
  `plainkeep/mirrors/mdbase/`, and `exclude` for `plainkeep/**`, the templates folder and each bundle's member paths.
  `id_field: id` is set only while the id namespace has no collisions, because it makes a simple wikilink try an id
  before a file name;
- one mdbase type file per PKF type under `plainkeep/mirrors/mdbase/`: no `match` section (a folder never decides a
  type), `schema` from the JSON Schema projection with `additionalProperties: true`, links from `link(type)`
  properties, read defaults from the display default, uniqueness as `enforce: report`, a path pattern from `folder` and
  `name_format` with no path-stored fields, and no lifecycle;
- where a PKF contract matches a published mdbase contract artifact, the mirror references or emits the compatible
  artifact instead of a competing vocabulary.

The mirror is regenerated only while its bytes still match; an mdbase tool that edits a mirror file produces a
type-change proposal. The claim is that a generic mdbase reader can read and validate the vault offline; TaskNotes
completing a task with its intended status and recurrence is a separate integration test, not claimed. Divergences (the
bare-link tiebreak, path keys against Obsidian's `toLowerCase`, the collision suffix, root-anchored links, ids absent on
records an mdbase tool created) are listed and tested in the profile.

**The Git bridge** (`git-bridge`). It mirrors a vault to and from a Git remote, so an organisation can keep its
repository as the home of its wiki and procedures while using Core, and so a hosted vault can be read and reviewed on a
Git host:
- **Remote.** A person configures the remote and approves it once. Every push is `egress`: before it, every commit and
  blob the remote would receive is checked against the egress policy, and the push is refused with the path and commit
  if any is withheld. Approving an address does not approve its contents.
- **Outbound.** Commits are built from a pinned, verified capture (§13.10), never by staging a working folder; in a
  database profile the commit tree is built from `contents` rows and objects directly. **The bridge commits published
  revisions only**: unpublished collaborative work never reaches Git. Runs are attributed with `PKF-Run`, `PKF-Step` and
  `PKF-Actor` trailers, in that order, only along an unambiguous receipt chain; a collaborative publication record is a link in
  that chain, and a commit that carries publications gets one `PKF-Actor` trailer for each actor its publication
  records list, in their order, one `PKF-Step` trailer for each durable step reference (`pkf-step:<32 hex>`,
  [Operations §7](../spec/pkf-0.18-operations.md)), and one `PKF-Run` trailer for each run those steps belong to.
- **Inbound.** Fetched commits on the tracked branch are verified by the Git host profile's rules (byte fidelity,
  `.gitattributes` `* -text`, case collisions, LFS pointers as unavailable files; [Hosts §3](../spec/pkf-0.18-hosts.md))
  and handed to the replica service with **the commit's parent blob as the proven base** of each changed path: a
  change whose base equals the current raw hash is checked propagation; a change with a proven base and disjoint text
  is a conservative three-way merge; anything else becomes a proposal ([Replication §4](../spec/pkf-0.18-replication.md)).
  A force-push that rewrites published history is refused and reported; nothing is deleted because a remote forgot it.
- **Proposals as pull requests.** A proposal file can be carried as a branch `pkf/proposal/<uid>` and a pull request.
  The pull request's merge is the acceptance ([Operations §6](../spec/pkf-0.18-operations.md)); the bridge sees the
  merge arrive inbound and records the terminal decision `applied` with the merge commit. A pull request closed
  unmerged records `rejected`. Opening a pull request is `egress` and needs the same approval and egress check.
- **Writes from people on the Git host** arrive as inbound changes; their author is recorded as the actor from the
  commit, as attribution only.
- When the vault's carrier is Git itself (every copy a clone), the bridge is not needed: the Git rules of
  [Replication §8](../spec/pkf-0.18-replication.md) apply.

## 11. Folder replication

Folder replication is its own protocol and service, separate from collaboration, and works with a plain editor when no
collaborative document exists ([Replication](../spec/pkf-0.18-replication.md) is normative; [Replica 1](replica-1.md)
holds the implementation). Its claims are `replica-folder` and `replica-history`. Nothing here has run; every rule is
`staged` until M8.

**What a replica keeps** (durable, `operational-recovery`, in `replica.sqlite` or `x_core_replica_*`): the store
identity and generation; the last acknowledged revision and its manifest; per path, the base identity, raw hash and
access to the base bytes; known path incarnations; confirmed renames; deletion records; pending local versions with
their provenance and operation ids; and records of engine-originated writes sufficient to recognise their actual
delivery.

**How Core reconciles.** Watchers are hints; a full inventory reconciliation runs after overflow, sleep, checkout,
disconnection or recovery (§8.7). For each changed path the replica service establishes the base `B`, the local
candidate `L` and the published version `R`, and applies [Replication §4](../spec/pkf-0.18-replication.md)'s table:
one side changed → checked propagation; same result → acknowledge and advance; known base and disjoint text →
conservative three-way text merge (byte spelling, BOM and line terminators preserved, UTF-8 never split, no conflict
markers in YAML, header and selectors revalidated), published only after validation and a fresh precondition; unknown
ancestry or overlapping structured changes → preserved as a proposal, showing likely bases; binary conflict → both
versions; delete versus edit → both kept; rename only on a verified id or an acknowledged rename; **absence is never a
deletion**; expired history → a fresh bootstrap keeping every unresolved local version.

Two rules carry the round-13 fixes and are where Core's implementation is most likely to go wrong:
- **No base is inferred from the nearest historical bytes.** For each two-sided change the replica service computes
  the **candidate base set** C(p) from the evidence it has ([Replication §4](../spec/pkf-0.18-replication.md)): a
  declared base (an editor bridge's save record, a Git parent, an SQL writer's expected hash) is the set by itself;
  otherwise the set is the path's last local anchor together with every state delivered since. Only when every
  candidate gives the same outcome is ancestry **settled** and the change merged; otherwise it is a proposal.
- **No restore is classified as an echo by equality.** An echo is recognised only by the replica's own **write
  records** (each naming the delivery id of the revision it wrote, §5.13) and by operation ids; bytes equal to an older
  retained state, arriving without a matching write record, are a candidate edit (a deliberate restore), reconciled
  like any other.

The replica service journals a write record before every write it makes into the folder, and settles a write whose
outcome is unknown at restart from that record ([Replication §4](../spec/pkf-0.18-replication.md)); the state store,
the watchers and the merge engine are [Replica §§2–4](replica-1.md).

**Carriers.** A carrier (iCloud Drive, Obsidian Sync, Syncthing, Dropbox, Git) owns the bytes it moves between copies;
the replica service observes the results. The feature log (Appendix C) carries only what files cannot carry safely:
membership, the applying member's role, term and frontier, identity holds and resolutions, explicit deletes, module
requests and revocations, and editor save evidence ([Replication §2](../spec/pkf-0.18-replication.md)); identity
resolutions are also files and tombstones are only files under `plainkeep/identity/` and proposals are files under `plainkeep/proposals/`. A route
has verified delivery only when a fresh peer with no local engine state has rebuilt the expected state from what that
route delivered; file delivery and feature-state delivery are verified separately ([Replication §8](../spec/pkf-0.18-replication.md),
[Replica §5](replica-1.md)). A phone never counts as a checkpoint custodian.

**What replication is not.** Managed sync mode stays retired. Cross-member replication of collaborative documents is
cut from the normative suite and kept as research notes and fixtures (§12.15). A collaborative document on a carried
folder receives whole-file inputs only through the replica service (§12.7); **until the M0–M1 Automerge investigation
and the M8 replication proof have both passed, a vault whose folder has a carrier runs no collaborative documents**.

## 12. Collaborative working documents

[Collaboration](../spec/pkf-0.18-collaboration.md) is normative; [Live 1](live-1.md) pins the stack, the process model,
the wire protocol, the bindings and the qualification. This section fixes the architecture. Nothing here has run;
every rule is `staged` until M9, and the Automerge investigation (§18.2) runs first.

### 12.1 Position

A collaborative document is **durable working state: accepted work awaiting publication**, not a second source of
truth. The vault's published revision is authoritative; the document holds edits that participants made and the owner
accepted, which become part of the vault only through publication. Acknowledging that an edit is durable and publishing
it into the vault are distinct events, and a held publication can stay held. The claims are `live-authority` (the
document owner) and `live-client` (participants).

### 12.2 The document owner

The collaboration engine (`plainkeep-live`) is a separate runtime component with a stable PKF-facing interface. Each
document has **one logical document owner** at a time; one owner may host many documents. The owner holds a lease per
document and a generation-qualified session term on the document's path (§5.11). **One process owns a document**: the
process that admits participants' changes is the process that applies Operations edits and publishes, so there is no
storage-only handoff between a sync server and a separate writer ([Live §3](live-1.md)). A lease routes each document
to exactly one owner instance; a successor takes over with a higher term.

### 12.3 The PKF-facing interface

```rust
trait DocumentOwner {
    fn open(&self, path: &Path, generation: Generation) -> Result<DocumentRef>;            // catches up from the store
    fn admit(&self, doc: &DocumentRef, peer: &Principal, changes: Changes) -> Admission;   // accepted | rejected(reason)
    fn apply(&self, doc: &DocumentRef, edit: Edit, base: Base, req: RequestId) -> Receipt; // Operations edits as splices
    fn publish(&self, doc: &DocumentRef, trigger: Trigger) -> PublicationRecord;           // through the kernel's write protocol
    fn branch(&self, doc: &DocumentRef, author: &Principal) -> BranchRef;
    fn retire(&self, doc: &DocumentRef, reason: Retirement) -> RetireOutcome;              // move, restore, delete, ineligible
    fn export_draft(&self, doc: &DocumentRef, principal: &Principal) -> Draft;             // a participant's own unaccepted work
}
```

The choice of CRDT library and sync protocol is behind this interface. Automerge is the first engine; the specific
stack (Automerge version, repository and sync layer, server implementation) is pinned and qualified in
[Live §2](live-1.md). samod and any particular automerge-repo generation are implementation choices, not the
architectural boundary: the ecosystem is moving (an automerge-repo 3.0 alpha on Subduction, Keyhive in alpha, samod
self-described as experimental). Eg-walker is noted for later performance comparison. No new CRDT is invented.

### 12.4 Core-owned metadata outside the CRDT

Path, permissions, session ownership, publication state, actor assignments and the document's generation live in
Core's tables (`x_core_live_*`, [Live §6](live-1.md)), outside anything a participant can edit. The participant-editable
document holds only the note's text. r17's `pkf` root (the flush record inside the document) is removed: an `.automerge`
file read alone says nothing authoritative.

### 12.5 Admission

Changes from a participant are authenticated and **validated before canonical admission** ([Collaboration §4](../spec/pkf-0.18-collaboration.md),
[Live §4](live-1.md)): the owner receives a peer's changes into a per-peer staging copy, checks them (the actor is the
one assigned to that connection; only text operations on the note's text object; size and rate limits; the peer's role
allows editing), and only then merges them into the canonical document, persists them, and relays them. A rejected
change (`live-change-rejected`) is never persisted or relayed; it stays on the client's private fork, which must reset or rebase, and the
participant can export it as a draft where policy permits. Accepted changes are durable before acknowledgement. Each
independent writer gets a fresh actor id. An authenticated connection is not proof of the author of every forwarded
change; attribution is advisory until signed changes exist.

### 12.6 Publication

A publication is an ordinary plan through the kernel's write protocol (§5): the owner computes the text at the chosen
heads, the kernel checks the vault writer term and the path's session term (a positive match of holder, path and term),
and the adapter publishes. Each publication writes a **publication record** ([Collaboration §7](../spec/pkf-0.18-collaboration.md)):
document reference and generation, published record identity, authority term, accepted change frontier, document heads,
canonical visibility policy digest, base raw digest, published raw digest, published vault revision, included request
and effect receipts. Replica-specific masking (Automerge author masking) is prohibited in the canonical publication
view, so the heads and the visibility policy digest together identify the published text. Publication cadence defaults
(10 s idle, 60 s maximum) are hypotheses to benchmark with commit grouping and fairness (§16.3). A publication that
cannot happen (the path is missing, the text has a U+0000) is held (`publication-held`); a merged header that no longer reads
is published and reported (`header-merge-invalid`).

### 12.7 Inputs

| Input | Treatment |
|---|---|
| Native changes from an admitted participant | Merged by Automerge, preserving their causal identity |
| An Operations edit with an established live base | Applied by the owner as narrow validated splices; consent conditions preserved (§12.8) |
| A whole file with a proven base (delivered by the replica service, §11) | A conservative three-way text merge against the current text, applied as one checked live change |
| A whole file with an uncertain base | Preserved as a proposal, showing likely bases |
| Binary, invalid text or uncertain structural overlap | Both versions kept for explicit resolution |

Whole-file inputs arrive only through Replication; Collaboration never infers causality for a file snapshot.

### 12.8 Operations edits on a live note

An agent never needs the CRDT: it submits Operations requests, and the document owner applies them
([Collaboration §6](../spec/pkf-0.18-collaboration.md)). A rebaseable narrow edit is applied on the current text as
splices; a non-rebaseable edit (a body replacement) is applied from the base the request names, merged, and reported
`merge-coarse`; a request whose base the owner cannot find is `contested` (`precondition-failed`) or a proposal. Every
live read returns the heads it read, and a request may name them as its base, so the owner keeps no time-limited memory
of states it served. The receipt says `applied` with the publication pending, and `status` reports the publication that
carried it.

### 12.9 Branches and review

Larger agent changes go on a **branch** reviewed as a whole ([Collaboration §9](../spec/pkf-0.18-collaboration.md)).
Whole-branch review and merge ship first; hunk acceptance is deferred until per-hunk idempotency, accepted-region
identity and later branch editing are solved. One branch per agent run per note, not one per submit. Approval binds the
actual resulting text at merge: if the note moved so the merged result differs from what the person reviewed, Core
shows a fresh preview of the new result. A branch proposal is also written as a proposal file with equivalent ordinary
steps, so it is meaningful after take-out. Atomic plans containing live steps are refused (§5.5 step 3).

### 12.10 Recovery, moves and restores

Recovery works from durable publication evidence ([Collaboration §10](../spec/pkf-0.18-collaboration.md)): a successor
owner reads the journal and the publication records; a publication whose outcome is ambiguous (the path holds neither
the base nor the published bytes) is held, never replayed; receipts complete even for a verified no-change publication.
**A move or a restore retires every collaborative document of the affected store and generation** and starts fresh ones
from the published bytes; peers reconnecting to a retired generation are quarantined, and their returning changes
become proposals or exportable drafts, never silent merges.

### 12.11 Editor bindings

Bindings are qualified per editor ([Collaboration §3](../spec/pkf-0.18-collaboration.md), [Live §5](live-1.md)).
CodeMirror maps a line break to one position, so a note with CR line endings is ineligible for an unqualified binding;
a BOM is preserved and does not by itself make a note ineligible. A binding records only user-originated transactions:
a transaction that does not carry a user-input event, or that arrives while the view shows another file, suspends the
binding and is reconciled as an outside edit. The first bindings are the web editor and the desktop application's
editor; Obsidian is not bound (§12.15).

### 12.12 Authorisation and history

Reading the current text does not authorise the CRDT history, which can contain deleted material. A restricted share
uses a clean document generation or a separately projected working document. Authority is server-mediated first;
cryptographic multi-party access (Keyhive) is a separate later capability. Revocation ends the peer's connections and
publishes nothing further to it; changes it made before revocation stay, attributed.

### 12.13 Presence

Who is in a document and where their cursor is are ephemeral, not part of the document or the vault. The owner relays
presence to participants and returns a summary in `read` (participants and recently changed sections), so an agent can
stay out of the paragraph being typed ([Live §4](live-1.md)).

### 12.14 Offline commitments

A hosted application may claim local-first only if it shows ([Collaboration §12](../spec/pkf-0.18-collaboration.md)):
authorised local data readable without the service; permitted offline changes survive restart; the interface
distinguishes local durability, server acknowledgement and vault publication; reconnection never silently discards
pending work; a revoked participant can recover their own unaccepted draft where policy permits; revocation cannot
erase copies made earlier. One that offers only a ZIP is portable, not local-first.

### 12.15 What is cut

Cut from the normative suite and from Core's milestones: cross-member replication of collaborative documents (r17
§7.10: live members, location materialisation, the live map and known-state wire formats, the side channel,
provisional documents, flush frontiers; kept as research notes and fixtures); Obsidian live joining (a research note in
[Hosts §2](../spec/pkf-0.18-hosts.md) until measured); hunk merging; multi-server document ownership; the known-state
kinds `materialised`, `bound-save` and `served`; echo recognition by retained equality. Managed sync mode stays retired.

## 13. Transfer, backup and recovery

[Inventory](../spec/pkf-0.18-inventory.md) says what the logical vault is and what a round trip keeps;
[Transfer](../spec/pkf-0.18-transfer.md) owns copy, move, archives, snapshots, backups, service recovery, restore,
generations and history, with their steps, states, diagnostics and evidence. This section says how Core runs them:
which component coordinates, what it journals, which adapter interface each step uses, and what the engine does to its
own state. It restates none of Transfer's algorithms. Every transfer, backup, snapshot and history capture reads
**published revisions only**: collaborative working state reaches them only through a publication (§12.6).

### 13.1 The transfer coordinator and copy

The **transfer coordinator** is a kernel feature (§4.1). It keeps one **transfer record** per transfer
([Transfer §1](../spec/pkf-0.18-transfer.md)) in a transfer journal: `transfers.sqlite` beside `plans.sqlite` in the
folder profile's device state, or the `x_core_transfer_*` tables of the coordinating store's database. The record is
`operational-recovery` state (§3.6), written before each step and never in the vault, so every step resumes after a
crash through `Recovery.resume(transfer_id)` (§7.1).

A **copy** ([Transfer §2](../spec/pkf-0.18-transfer.md)) maps onto the adapters as follows:

| Transfer step | What Core does |
|---|---|
| Capture | Database source: `SnapshotReader.pin` of the head. Folder source: wait until the index has caught up and no plan of this context is partial, else hold the step with `source-busy` (Transfer's code); then capture by a stated method (§13.3) and pin |
| Closure and refusal set | Computed from the pinned inventory by `pkf-tree`, plus the destination adapter's declared limits (§7.5) |
| Preview and digest | A preview (§5.4) whose binding is Transfer's preview digest; the approval names it |
| Materialise | Destination `ContentStore.reserve`, `stage`, `verify` for every entry, placed by the destination profile's rule (§7.3); a fresh folder created with no-replace. A destination that is not fresh is refused (Transfer's `destination-not-fresh`) |
| Verify every byte | `SnapshotReader.verify` at the destination against the pinned manifests |
| Receipt | Written by the coordinator; the result class is `exact` or `incomplete` ([Transfer §2](../spec/pkf-0.18-transfer.md)) |

The source keeps write authority throughout a copy; the destination is a new lineage (§3.2) until a move activates it.
No id is minted anywhere.

### 13.2 Move

A **move** is Transfer §3's state machine, source `active → draining → frozen → moved` (or `frozen → cancelled →
active`) and destination `staged → verified → active`, with the destination's single **outcome slot** (`active` or
`abandoned`) that makes activation and abandonment exclusive, through Transfer's transitions T1–T9. Core's part:
- **The coordinator drives the transitions**, journaling each before it is attempted and presenting the expected
  state, term, sequence and transfer id the transition requires. In database profiles each transition is one
  transaction of the adapter ([Store-SQL §4](../spec/pkf-0.18-store-sql.md)).
- **Draining** in engine terms: the kernel refuses new plans on the source; in-flight plans finish to a terminal or
  per-step outcome, so the drain never cuts a plan into a partial outcome; every open collaborative document publishes
  its accepted changes and is retired (§12.10); scheduled jobs stop at a checkpoint. What cannot finish (held
  proposals, drafts, effects whose outcome is `unknown`) goes into Transfer's packages (`history`, `drafts`,
  `unresolved`) and the unresolved-work report, listed in the move preview.
- **The freeze** (T4) raises the source writer term; the kernel, the bridge and every document owner then refuse the
  old term at the point of effect (§5.11).
- **Uncertainty.** When the outcome slot cannot be read, the source stays frozen (`move-uncertain`), a `transfer`
  attention item is raised, and the coordinator retries reading; it never cancels on a guess.
- **A folder source fences cooperating writers only.** Edits made to it after the freeze are offered against the
  destination by Transfer's rules (`source-changed`, `edited-after-move`), never dropped.

Move is disabled in Core until the move machine passes model checking and the fault-injection suite (§17.4); copy plus
a manual change of hosts covers the milestones before M7.

### 13.3 Capture consistency

A folder capture states its method ([Inventory §6](../spec/pkf-0.18-inventory.md)). Core chooses the strongest the host
offers:

| Method | How Core establishes it |
|---|---|
| `filesystem-snapshot` | An APFS local snapshot, a btrfs or ZFS snapshot, a volume shadow copy, where the host can take one and Core has the privilege |
| `controlled-quiescence` | Core holds the context's writer lease, the bridge reports no editor host, no watcher event arrives during the capture, and every entry is re-hashed at the end |
| `observed-inventory` | Otherwise: every entry verified against its pinned hash, the set possibly spanning several instants; the receipt says so |

A database-profile capture is always a pinned revision.

### 13.4 Exports and imports

The export formats and their layouts are [Transfer §4](../spec/pkf-0.18-transfer.md)'s. Core makes the SQLite snapshot
export from a `sqlite-directory` store through SQLite's consistent snapshot mechanism, and from any other store by
building `pkf-store/3` tables of the pinned revision with the public views (§8.6). Parquet is deferred. **Import** is a
copy into a store; the preview shows the refusal list, the size, what goes to the database and what to object
storage, the declared roots and what the destination will not carry (device state never; dot-folders only as the
selected host-state set). **Take-out** is an export of a hosted store, available at any time without a support request,
and may be served from a snapshot (§7.7).

### 13.5 Backups of a folder

The backup procedure, its loud-failure rule and its evidence are [Transfer §§6.1, 9.3](../spec/pkf-0.18-transfer.md).
Core runs it as a job of the `backup` maintenance operation: the pin waits for the index to catch up and for no plan of
the context to be partial; captures use `clonefile` on APFS for large files; the publication of a finished backup
follows the durability rules of [Storage adapters §4](storage-adapters-1.md). A capture with unavailable files is a
failed backup unless the person accepts an `incomplete` result.

### 13.6 Backups of a database store

A database store needs a database backup and a backup of its objects ([Transfer §6](../spec/pkf-0.18-transfer.md)).
Because Core keeps its `x_core_` tables (journal, receipts, outbox, change log, replica and collaborative working state)
in the vault's database, one consistent database backup covers them with the store; a snapshot (§7.7) complements it
and never replaces it.

### 13.7 Device state and the applying member

**Device state is backed up separately**, because the vault does not hold it: the plan journal, receipts, drafts,
unfinished custody, transfer journals, connector cursors, replica state and any collaborative working state this
device owns (§3.6). Core backs it up as one consistent copy of its SQLite files (the online backup API, never a file
copy of a database in use) plus the custody directory, verified by reopening the copy and checking each database's
integrity. **The applying member has its own verified backup** of this state, on its own schedule: a node's backup of
the vault cannot reconstruct a receipt the computer had not yet published. Without it the node topology does not
qualify (§14.5, step 5). A restore of device state never reopens it in place: it is imported as evidence, and the
member rejoins as new and asks peers for the outcomes it recorded before it applies anything. Restored collaborative
working state is never reopened either: its accepted, unpublished changes are offered as drafts, and documents start
afresh in the store's current generation (§12.10). Credentials are never in this backup.

### 13.8 Service recovery and restore

Service recovery backups, restores, generation claims and the quarantine of returning changes are
[Transfer §§6.3, 7](../spec/pkf-0.18-transfer.md). When a restore claims a new generation, Core: starts sequences anew
and emits a `generation-start` envelope (§5.13); writes snapshots under the new generation's namespace (§7.7); retires
every collaborative document of the old generation; treats receipts, cursors, pins and leases of the old generation as
evidence only (§3.3); and routes changes from peers that reconnect against the old generation to quarantine, where they
become proposals or exportable drafts. A point-in-time recovery of PostgreSQL is a restore and follows the same rule.

### 13.9 The round trip and the independence test

The round-trip proof and the independence test are [Transfer §9](../spec/pkf-0.18-transfer.md) and
[Storage §9](../spec/pkf-0.18-storage.md); Core is their system under test. The M1 proof (§18.4) runs them on `folder`
and `sqlite-directory`; M7 repeats them on `postgres-object`. On restart after an independent edit, Core picks it up
through §5.15, re-decodes every path whose decoded rows are older than its bytes, and its decoded rows then equal a
rebuild. A variant runs the independent procedure while a collaborative document is open on that note in a second
Core instance: it passes when the procedure is refused by the session check (independent publication is exclusive)
and succeeds after the session closes.

### 13.10 History

Recording history in Git, its attribution by receipt chains, and pushing history as egress are
[Transfer §8](../spec/pkf-0.18-transfer.md). Core runs the history writer as a scheduled job on the node (or, in a
hosted store, exports the revision chain); it builds trees from the verified captures of §13.5 and supplies the
receipt chains from its receipts and from collaborative publication records (§12.6). `git-bridge` (§10.8) uses the
same capture and the same egress check. Whether history still leaves out paths that `ignore` globs exclude is open
(§18.6).

## 14. Hosts, products and deployment profiles

[Hosts](../spec/pkf-0.18-hosts.md) records what each host profile does and what was measured; [Deployments 1](deployments-1.md)
holds the operational detail of each deployment. Each host embeds the same engine, so search, links and write checks
behave identically everywhere. Apps are hosts, not forks.

### 14.1 Hosts

| Host | Reference level | Supplies | Notes |
|---|---|---|---|
| CLI (`plainkeep`) and its terminal UI | A2 | `folder` and `sqlite-directory` adapters, watcher and queue, `flock`, holder evidence | Every first-party module available; today's verbs keep their names (§14.9) |
| MCP server | A2, A4, A5 | Through the CLI host or a binding; submits to the write owner when one is registered (§5.10). Local over stdio; on a node over SSH or HTTPS behind tokens; hosted over HTTPS | Exposes catalog operations as tools (§15.2); tool input schemas come from the Types JSON Schema projection |
| Obsidian plugin | A2–A5 | `Vault.process`, Obsidian's events; the native engine as a child process on desktop | The bridge (§14.2). Mobile: read-only in-memory index; writes are single checked edits or proposal files (§14.3) |
| Desktop application | A3 | The CLI host's adapters in the backend, plus a document owner for its own collaborative documents (§12) | One engine; windows are views. A first editor binding (§12.11) |
| Mobile application | A3 | Native file APIs; the phone's durability is *written* (§3.5) | Capture, read and light edits; later |
| **Personal node** | A4 | The CLI host on an always-on machine holding a full copy: watcher, scheduler, history (§13.10), backups (§13.5), the remote surface ([Policy §7](policy-1.md)) and, when editors connect to it, document owners | A member of kind `server` ([Replication §2](../spec/pkf-0.18-replication.md)). Owns no person's editor: it writes its own records and proposes every other edit (§5.10); on a collaborative note its agents work on branches (§12.9) |
| **Hosted service** | A5 | `postgres-object` stores, document owners, workers, the scheduler, the remote surface over HTTPS (§14.6) | Multi-tenant; the write owner, the document owner and the applying member of its vaults |
| **Web application** | A5 | A browser client of the hosted service: CodeMirror 6 bound to collaborative documents; a read cache in SQLite WebAssembly on OPFS for search and lists | Browser storage is never the only copy; branch review lives here first (§14.4) |
| A1 repository tools | A1 | The Kit's `pkf` script and CI check; no Core | Level-1 checked writes; Core treats them as outside edits (§5.15) |
| Agent with nothing installed | A0 | — | Reads `AGENTS.md` and the PKF skill; edits files directly following Essentials, or writes a proposal file under `plainkeep/proposals/` |

### 14.2 The Obsidian bridge plugin

**The plugin is a bridge.** It hooks nothing, renames nothing and post-processes nothing: Obsidian names, creates,
renames and links notes as it always does, and plainkeep observes the results. The plugin does three things:
1. **it is the write owner** (§5.10) while Obsidian has the vault open: every change the engine, an agent or the
   scheduler wants is applied through the safe write route, or becomes a proposal;
2. **it shows what only the engine knows**: the attention queue and proposals, diagnostics (*Check vault*:
   non-portable names, collisions, same-name pairs, contested ids, disputed headers, broken typed relations, `.base`
   links a rename left behind);
3. **it offers commands**: *New record* (type and title; the type's template, folder, name and id rule), *Check
   vault*, *Activate features*, and the engine's actions on the current note (cite, retype, run a module).

It also writes **save records** (`pkf_save`, [Replication §3](../spec/pkf-0.18-replication.md)): for a save, the raw
hash the editor's buffer was loaded from and the raw hash saved. The replica service uses them as declared base
evidence (§11); in carrier mode they travel as the feature log's `save` operation (Appendix C).
Obsidian is not bound to collaborative documents: live joining is a research note in
[Hosts §2](../spec/pkf-0.18-hosts.md) until measured (§12.15).

**One desktop bridge path first.** So that the first agent edit runs while the person is actually editing, M2 ships a
minimal desktop plugin: it registers as the owner and carries out the safe write route for single-file `update`
requests (rebaseable narrow edits and body replacements) with the precondition checked inside `Vault.process`;
everything else (renames, creates, bundle writes) becomes a proposal. Its exit test is live two-pane typing during an
agent submission. The full plugin follows.

The plugin tests each combination of app version, installer version and platform before it enables the corresponding
host write. Browsing, validation and export still work outside those combinations. Earlier fixtures exercised
Obsidian 1.14.4 and 1.15.1 on macOS with installer 1.14.4. The iPhone 1.15.1 fixture measured file publication. See
[Page 27](../pages/27-review-response.md) for round-seven evidence; the format-level observations are recorded in
[Hosts §2](../spec/pkf-0.18-hosts.md).

| Situation | Rule | Evidence |
|---|---|---|
| A note is open, possibly with unsaved text, or in a second pane | The safe write route (§5.10): save every open view, then check target, exact bytes (or the narrow edit's precondition) and available instance inside a single host transaction. A changed exact base is a refusal or proposal with the draft. The native engine never writes an open note directly | Obsidian's plain route moved unsaved typing into another paragraph 10 of 10; the r11 route refused 20 overlapping edits and applied 20 other edits with the old precondition on 1.15.1; 0.9: 30 of 30 garbled, 40 of 40 refused, 40 of 40 applied (1.14) |
| A new note (Cmd+N, a click on a link to a page not yet written, the quick switcher, a template, a daily note) | **Nothing.** It is a note, named and placed by Obsidian ([Files §12](../spec/pkf-0.18-files.md)). The plugin never intercepts a click and never renames | `proto/review6/bridge/`: `Kitchen plan.md` created by the click and left as is; 0.10's link-click hook (10 of 10) and arrival rule are gone |
| A rename made in Obsidian | Obsidian owns the inbound writes with *Automatically update internal links* on. The plugin observes and waits until the new path appears in `resolvedLinks` and no file has been written for 600 ms (Canvas saves about 500 ms after a rename), then proposes repairs for references Obsidian leaves, including `.base` files | 12 of 12 renames; every `.base` left behind |
| A rename plainkeep makes (a command, an agent) | With link updates on, through `FileManager.renameFile`, so the result is Obsidian's own, then the same verification. With link updates off, Obsidian would stop at its *Update links?* dialog and queue every later rename behind it, so the rename is a **proposal** | `renameFile` updated every link form in 4–19 ms; with updates off it did not return while the dialog waited (4+ minutes) (`proto/review5/obsidian-linkfirst/`) |
| Properties, Bases cells, Linter, Templater, DataviewJS, another sync plugin rewrite a file | External writers. A same-content-hash header can have different bytes. Keep those bytes and invalidate any earlier raw-hash precondition. A removed or duplicated `id`, a coerced value, a moved anchor or a changed sealed section keeps the incoming bytes and raises a diagnostic naming the writer's rule; **an id changed under a known note** (a Templater template carrying an id) becomes `id-contested` and a proposal to restore it. DataviewJS and Templater scripts are host code outside any module sandbox (W5, W7). Obsidian's `processFrontMatter` turns flow lists into block lists and can drop comments even on a no-op, so the bridge's narrow writes do not use it ([Hosts §2](../spec/pkf-0.18-hosts.md)) | Properties and Bases changed only the edited value, 7 of 7; Templater replaced an id and was caught; Dataview wrote nothing |
| Canvas, Excalidraw, Bases | Canvas is a whole-document value: **opening one rewrites its bytes**, moving a node reorders it, unknown keys survive. It stays an asset with an optional JSON part reader ([Files §10](../spec/pkf-0.18-files.md)). An Excalidraw rename is complete when the scene reopens with the new link. `.base` files are the host's; Query level 1 compiles to a Bases filter but plainkeep does not evaluate the Bases dialect | Excalidraw 5 of 5 |
| The phone suspends | `visibilitychange: hidden` (it fires after blur; `pagehide` and `freeze` never fire on iOS) starts writing pending proposals at once; the save status shown is the awaited one; unsaved drafts are shown explicitly (W17) | An 8 MB segment was done 199 ms after hidden |
| The plugin is disabled, re-enabled, uninstalled; Obsidian updates | On unload, listeners, intervals, workers, commands and explorer styling are removed. **Proposals, drafts and recovery state live outside the plugin folder**: proposals under `plainkeep/proposals/`, drafts and recovery state in device state (W9). A new Obsidian version is untrusted until the capability tests pass. While the plugin is off and Obsidian is open or ownership is uncertain, writes become proposals (§5.10) | Five earlier lifecycle cycles. Round seven disabled a loaded bridge in the isolated app. The stale listener refused and the file's SHA-256 stayed unchanged |
| `plainkeep/` is hidden | A reversible, CSS-only preference with a reveal command; Excluded files only with consent: search and the graph drop the folder, the switcher demotes it, link suggestions and resolution are unchanged (W10) | Verified both ways |
| Settings | The plugin recommends *Automatically update internal links: on*, the link form the manifest declares (wikilinks by default, Markdown links for `links: markdown`), shortest links, and the Templates and Daily notes configuration ([Hosts §2](../spec/pkf-0.18-hosts.md)); it changes none without consent, and shows which differ | — |

The round-seven CLI test driver submitted to the bridge's listener in isolated Obsidian 1.14.4. A current request
applied once and both panes agreed with disk. After saving started, one input in the edited paragraph and one input in
a different paragraph each yielded a proposal. Both markers stayed in their intended paragraphs. A fresh request that
read the saved typing applied once and kept it. A byte-identical path replacement changed the session-local file
instance and held the edit. Obsidian rewrote a dirty inbound Markdown link and kept the user's typing. The competing
bridge request held and the `.base` reference stayed unchanged.

The session-local Obsidian file token is evidence for the tested session. The driver measured the listener and checked
string identity, bytes and instance in the host. The native engine lease and affirmative closed-vault evidence are
modelled in `proto/review7/write/`. See the [review response](../pages/27-review-response.md) for the bridge fixture, UI
observations and remaining host tests. Rebaseable narrow edits through the bridge have not yet run against a live
host; they are `staged` until the M2 bridge test.

**New record and Obsidian's own templates.** A person can make a typed record with Obsidian alone: name a note, run
*Insert template*, or open today's daily note; ordinary core Templates set only `type` and the journal `kind` when
applicable. Inserting a template uses Obsidian's merge behaviour ([Types §7](../spec/pkf-0.18-types.md)). *New record*
adds what Obsidian cannot: the type's folder, its `name_format`, a portable free name and an initial payload in the
canonical serialisation with the written status of Types §5's creation order and any required id.

### 14.3 Mobile

**On a phone**, the plugin reads through Obsidian's own file list and an in-memory, read-only SQLite index
(WebAssembly, inlined in the plugin) built from the files' bytes. **The index image has a budget**, checked before it
is built: about 2.5–3.5 KB per record with FTS5 (about 100 MB for 30,000 records), 35 MB without; above the budget the
phone searches without FTS5 (W18). SQLite with FTS5 loads on the phone from a copy shipped with the plugin (W19).
Single Markdown edits go through `Vault.process` with the narrow edit's precondition; plans with dependent steps
become proposal files written aside (§5.10); a save is shown as *written* or *received*, never *durable*; nothing
relies on IndexedDB or OPFS surviving. A phone is never a checkpoint custodian and never the applying member.

Human input methods during a host transaction, other sync plugins as competing writers, Windows and Linux desktops,
Android and the phone bridge remain acceptance tests. The owner phone script is recorded on
[Page 27](../pages/27-review-response.md).

### 14.4 The web application

The editor is CodeMirror 6 bound to a note's collaborative document through the qualified binding ([Live §5](live-1.md)),
with a local copy of every document it opened, so offline edits are admitted on reconnect instead of returning
`contested`. A read cache for search and lists uses the official SQLite WebAssembly build (FTS5 included) on OPFS: the
`opfs-sahpool` VFS needs no cross-origin isolation but lets one tab own the database (0.34 ms per small commit in
Safari 27.2); the `opfs` VFS needs COOP same-origin and COEP require-corp (7 ms per commit). The host asks
`navigator.storage.persist()` and shows the answer: Safari 27.2 answered false, so browser storage is best-effort there
and never the only copy, and the editor distinguishes local durability, server acknowledgement and vault publication
(§12.14). Whole-branch review lives here first. Opening a local folder directly needs `showDirectoryPicker`, in
Chromium-based browsers only; Safari can import a folder read-only through `<input webkitdirectory>`, and export
(W51). Either way a folder enters a hosted store only by import (§13.4).

### 14.5 Deployment profiles and topologies

A person or an organisation picks one topology. Each states how files move, where history and backups live, and how
agents reach the vault. Moving from one to another is a change of hosts or a transfer (§13), never a change of the
vault. [Deployments §§2–5](deployments-1.md) hold each profile's processes, configuration and operations.

| Topology | Reference level | Copies | Files move by | History | Backup | Agents reach it by |
|---|---|---|---|---|---|---|
| **Git home** | A0–A1 (A2 optional) | an organisation's repository and every clone | Git | the repository | the remote, plus §13.5 where Core runs | `AGENTS.md` and the skill, the `pkf` script, pull requests; local CLI and MCP where installed |
| **Laptop: solo** | A2/A3 | one computer | — | optional local Git (§13.10) | §13.5 to a local disk, device state included | the local CLI and MCP |
| **Laptop: personal** | A2/A3 | computer + phone | iCloud or Obsidian Sync | none, or a node later | §13.5 on the computer | the local CLI and MCP on the computer |
| **Personal node** (recommended once qualified, below) | A4 | computer + phone + an always-on node | a carrier (iCloud, Obsidian Sync, Syncthing) with the node as one more copy, reconciled by the replica service (§11); or Git with the node as hub remote | Git on the node, pushed to a private remote the person approved | §13.5 on the node, to a second disk or remote; the applying member's own backup on the computer (§13.7) | remote MCP and CLI on the node; local tools on the computer. Collaborative documents on the node only where no carrier carries the folder until M8 and M9 pass (§11) |
| **Hosted** | A5 | a `postgres-object` store; optionally a Git remote through `git-bridge` | the service: collaborative documents for notes being co-edited, catalog operations for everything else | the store's revision chain; Git through the bridge | the database backups and snapshots (§§13.6, 7.7); take-out at any time | remote MCP and HTTP with tokens; the web application; agents on branches of co-edited notes |
| **Edge** (experimental) | A5 | an `edge-object` store | as hosted | as hosted | to qualify | as hosted |

**The node topology in brief.** The computer is the editor and the applying member (Obsidian with the bridge,
the CLI, local MCP); the phone captures, reads and makes light edits; the node is an always-on member of kind
`server` that runs the scheduler, agent jobs, connectors, history and backups and serves the remote surface, writes
its own records and proposes every edit to the person's notes. Files move between them by the carrier; agents and
capture reach the node over a private network with named, revocable tokens; proposals travel as files and the computer
applies them after the person accepts. Where each process runs, which job each place owns, how the node bootstraps and
restores as a new member, and how it reports per-route freshness ("phone route last verified at …", never just
"synced") are [Deployments §3](deployments-1.md).

**Qualifying the node topology.** A topology is recommended for a carrier combination only after one acceptance run on
that combination passes every check below. File delivery and feature-state delivery are measured separately: a probe
that arrives in the log proves nothing about a note's bytes. Each route is classified first: **direct** (the phone's
carrier reaches the node without the computer, for example Syncthing or Obsidian Sync with the node as a client) or
**relayed** (the phone's edits reach the node only through the computer, for example iCloud with a Linux node).

| Step | Passes when |
|---|---|
| 1. Computer asleep; the phone edits a note | **Direct route:** the node holds the phone's bytes, verified by raw hash before the computer wakes, and reports the route current. **Relayed route:** the node reports the phone route stale, never "current", and does not serve the phone's edit as present; its raw hash for the note is still the pre-edit one before the computer wakes |
| 2. The computer wakes | The note converges on every copy with the phone's bytes, and the freshness report clears |
| 3. An offline phone edit and a node proposal for the same note, in both arrival orders | The applying member records exactly one **terminal** decision for the proposal (`stale` when the phone's bytes arrived first and the step was a whole-file write; `applied` after a recomputation when a narrow edit's precondition still held; otherwise the person's acceptance or rejection); an interim `held` is allowed. Both edits stay recoverable as versions. No bytes are lost |
| 4. Empty-peer rebuild of the node | The rebuilt feature state equals the expected coverage, and the proposal files equal the expected set |
| 5. Restore the node from an independent backup, computer offline | The restore uses a **verified-complete** backup; a capture attempt with unavailable files is reported as a failed backup and is never the restore source. The node serves the restored copy **read-only** and reports its frontier. It writes only after the computer sponsors it as a new member. The report names what the node's backup cannot hold, and the run checks that the computer's own device-state backup (§13.7) holds it: the applying member's receipts and its other device state; credentials are restored by neither |
| 6. A history commit and push under a live carrier write | The commit is a verified capture with attribution only along unambiguous receipt chains; the push passes the egress check |

**iCloud and the node.** A Linux node cannot be an iCloud client. With iCloud as the carrier, the node is a Mac. A
Linux node needs Syncthing (or Git) between it and the computer. iCloud can still serve the phone, but then the phone's
route to the node is relayed: with the computer asleep the node serves older bytes, and the freshness report shows it.

### 14.6 The hosted service

The hosted service runs Core over `postgres-object` stores ([Deployments §4](deployments-1.md)):

| Part | What it is | Holds |
|---|---|---|
| **PostgreSQL** | One schema per vault: `pkf-store/3` (note bytes in `contents`, entries, manifests, the head, decoded rows, public views) and, beside it, the engine's `x_core_` tables (journal, receipts, outbox, change log, replica and collaborative working state) | The source of truth for notes, the inventory and the head |
| **Object storage** | S3-compatible; per vault a prefix with `objects/sha256/<hex>` for object-located bytes and `snapshots/<generation>/<sequence>/` for snapshots (§7.7) | Object-located bytes; snapshots |
| **Document owners** | `plainkeep-live` processes, one logical owner per document routed by lease, behind the service's authentication (§12.2, [Live §3](live-1.md)) | Nothing of their own: working state in PostgreSQL and object storage |
| **Workers** | Stateless processes under leases: the indexer (decoding, full text, embeddings), agents and scheduled jobs, snapshots and `git-bridge` runs | Leases and terms only; everything durable is in PostgreSQL or object storage |

- **Tenancy.** One schema and one object prefix per vault first. Shared tables would need a mandatory vault key and
  isolation tests, because PostgreSQL table owners bypass row security ([Storage §10](../spec/pkf-0.18-storage.md)).
  Per-tenant encryption keys, noisy-neighbour limits and the accounting of working-state growth are service policy
  (§18.6).
- **Historical reads, exports and raw object retrieval are explicitly authorised**: knowing a SHA-256 grants nothing.
  The privileged independent-store interface is separate from application access.
- **Organisations, members and roles are service policy**, never written into the vault; a role maps to §6.1's roles.
  Writes carry the member as an actor (attribution); take-out carries actors, never roles.
- **The write owner** of a hosted vault is the service; it is also the applying member: proposals from agents, the Git
  bridge or contributors are accepted in the web application by a member whose role allows it, with the consent
  binding of §5.4.
- **Bring your own storage.** An organisation may give the service an S3-compatible bucket and a PostgreSQL database it
  owns; the service then keeps nothing of the vault elsewhere except caches. This, and take-out, is how A5 meets the
  rule that a person chooses where working data lives.
- **The independence test** runs against a bring-your-own store in the service's acceptance suite (§13.9).
- **The trust model** is a disclosed trusted service (§6.8).

**The edge profile** (experimental, M11): a SQLite-backed Durable Object per vault holding the head, chunked note
bytes, publication records and the outbox, with R2 for objects and D1 at most a derived projection
([Deployments §5](deployments-1.md), §7.3). Not required for the first hosted release.

### 14.7 Products are compositions

Products are compositions of Core and modules; none adds a rule to the kernel. Each product is designed in its own
document.

| Product | Composition | Design |
|---|---|---|
| Personal wiki | `knowledge`, `action`, `journal`, `capture`, `full-text-search`, the Obsidian bridge, a node | [personal-wiki](../products/personal-wiki.md) |
| Organisation wiki | `knowledge`, `contracts`, roles and sharing, `git-bridge`, the hosted service, collaborative documents | [organization-wiki](../products/organization-wiki.md) |
| Research library | `media`, extractors, selectors and annotations, citations, `semantic-search`, `ai-assist` | [research-library](../products/research-library.md) |
| Design collection | Asset records materialised on need, `collection`, image extraction and similarity, galleries | [design-collection](../products/design-collection.md) |
| Pronto | The `agent` convention, bundles, a contract and pack, `skill-projection` into host folders | [pronto](../products/pronto.md) |
| Bookmarks | `capture`, connectors, web snapshots, `semantic-search` | [bookmarks](../products/bookmarks.md) |
| Datasets and ledgers | Read-only datasets, `schema.json`, dataset row indexes | [datasets-and-ledgers](../products/datasets-and-ledgers.md) |
| Agent context | `agent` memory records, context collections, the `context` operation, egress | [agent-context](../products/agent-context.md) |

Pronto and the design collection are the M4 proof (§18.1): both use only the public Core interfaces, neither needs
direct SQL or a change to the write engine, and removing both leaves independently useful vaults.

### 14.8 Projection into host folders

Projecting approved artifacts into another application's managed folder (a skill into `~/.claude/skills/`, the pronto
pattern) is a pipeline run by `skill-projection` through a trusted host bridge ([Hosts §6](../spec/pkf-0.18-hosts.md)):

```
select approved artifacts → resolve dependencies → validate native package contracts → compile target documents
  → compare with the deployed inventory → preview → apply through a trusted host bridge → verify and record
```

- **A deployment record** (`operational-recovery`) holds the source bundle digest, the source revision, the compiler
  identity and version, the target profile and scope, the previous and new deployed inventory, and the approval
  evidence.
- **Applying is the `install` effect** (§6.3): its approval covers the exact projected artifact and its dependency
  closure by digest and goes stale when any of them changes (`install-approval-stale`). Installing never executes.
- **A user-edited installed skill is a divergent working copy**: shown as an `install` attention item, offered for
  import into the vault as a proposal, never overwritten.
- The projection is a copy by default; a symbolic link only on request, with the warning that a tool writing through
  it edits the vault (§10.8).

### 14.9 Today's verbs on Core

Each current `plainkeep` verb keeps its name where it makes sense; it calls the engine instead of writing files
itself, and every write it makes is one catalog request.

| Today | New home | How | Milestone |
|---|---|---|---|
| `search`, `open` | `full-text-search` (+ `semantic-search`); `resolve` | The same index in every host and on the node | M2 (full text), M5 (semantic) |
| `vault`, `setup`, `doctor` | CLI host and activation | Opening writes nothing; activation previews first; `doctor` explains device-state placement | M2 |
| `status`, `orient`, `ui`, `complete` | CLI host and the attention queue | Read-only views over the engine | M2 |
| `index` | `plainkeep-index` | Incremental, rebuildable, never authoritative | M2 |
| `capture`, `triage` | `capture`; `ai-assist` and the attention queue | A new record in the inbox folder; proposals accepted or rejected on any device | M3 (plain create), M5 (pipeline) |
| `task` | `types` and `action` | Status is a property; recurrence makes exactly one successor; folders decide nothing | M3 |
| `wiki new`, `backlinks` | `types` and the link projection | Create from the type's template; backlinks from the index | M3 |
| `organize` | `knowledge` | Extend, confirm, supersede, link: as proposals | M3 |
| `wiki stale`, `orphans`, `consolidate` | `knowledge` (freshness) | A nightly job writes proposals, never edits | M5 |
| `start`, `close`, `week` | `schedule`, `journal` and `action` | Jobs on the node; edits to the person's entries are proposals | M6 |
| `job` | `schedule` and the scheduler | Budgets, receipts, fencing, timezone and missed-run rules | M6 |
| `bookmark`, `files ingest`, `files extract`, `files distill`, `enrich` | `capture`, `media`, extractors, `ai-assist` (§9.3) | Original kept and sealed in the vault or a declared root; derived text with provenance; concept notes as proposals | M5 |
| `wiki canvas` | `media` part readers | Canvas and drawings readable by search and links | M5 |
| x-bookmarks archive | connectors | Vault records with deterministic ids | M5 |
| `models` | providers, per machine | Configured outside the vault; egress-checked | M5 |
| `backup` | §§13.5–13.10 | Verified capture, egress-checked push, rehearsed restore; the applying member's own backup | M6 |
| `share` | sharing and the node or service (§6.7) | A filtered export from a pinned revision with its sharing closure | later |
| `plugin`, `new`, `repo`, `archive`, `sweep`, `invoice`, `clone-client` | the owner's own modules, behind a manifest and grants | Outside PKF; they touch `~/work` and `~/files`, not the note format. Invoices and messages stay drafts | M5 first-party; M10 third-party |

## 15. API, SDK and language bindings

[Application API 1](application-api-1.md) owns the operation catalog, the record API, the surfaces and bindings,
context for agents, forks and versioning; [Operations §8](../spec/pkf-0.18-operations.md) owns the portable request and
result shapes. This section fixes how Core exposes them.

### 15.1 One semantic API, several surfaces

r17's rule of one operation, one verb, one tool, one endpoint is replaced by a versioned **operation catalog**
([Application API §2](application-api-1.md)). Each operation has a namespaced id, request and result schemas, its
authority, its effect class (§6.3), its consistency (read mode, §8.2), its idempotency, its errors and its version.
Surfaces present catalog operations in the form that suits them; they never add or weaken authority.

| Surface | What it is |
|---|---|
| Rust | `plainkeep-sdk`, the stable library API |
| C ABI | Opaque handles and catalog requests as canonical JSON, for Swift and other native applications |
| Python, JavaScript | PyO3 and napi-rs bindings over the same catalog; JavaScript also as WebAssembly for the portable libraries |
| CLI | Verbs named after catalog operations, plus friendly compositions that print a preview and send exactly one request; their help says which |
| MCP | Tools for the operations a principal may call. Tool annotations are hints; the engine evaluates authority itself (§6.3). An MCP client may propose without ever holding the capability to accept: there is deliberately no MCP tool that accepts a proposal or merges a branch |
| HTTP/RPC | Catalog operations under `/pkf/v1/vaults/{vault}/…` with the same envelope |
| Replication transports | Carrier routes and the document owners' sync connection. Not a request surface: every edit that is not a participant's typing arrives as a catalog request |

Every surface takes the same JSON request and returns the Operations result envelope `{valid, outcome, result,
diagnostics}`. A preview is the same request with `dry_run: true`.

### 15.2 The catalog groups and Core's operations

| Group | Operations |
|---|---|
| Discovery | `describe`, `capabilities`, `schemas`, `contracts` |
| Content | `snapshot`, `read`, `read_part`, `resolve`, `query` |
| Mutation | `preview`, `submit`, `status`, `cancel` |
| Collaboration | `propose`, `review`, `join`, `leave` |
| Processing | `enqueue`, `jobs`, `derive`, `explain` |
| Distribution | `export`, `import`, `replicate`, `publish` |
| Maintenance | `verify`, `rebuild`, `backup`, `restore` |

Operation ids follow the reverse-DNS namespace rule ([Conformance §8](../spec/pkf-0.18-conformance.md)). Core writes
them as `org.plainkeep.op.<name>@<major>` (for example `org.plainkeep.op.read@1`); where Application API §2 lists an
operation differently, Application API is right. r17's calls map onto the catalog as follows; the CLI keeps
friendly verbs for them.

| r17 call | r18 operation | Notes |
|---|---|---|
| `read`, `snapshot` | `read`, `snapshot` | A read names its read mode (§8.2) |
| `query(filter, order, page)` | `query` | Query level 1, paginated by a cursor bound to its snapshot, with one captured instant and time zone |
| `search(text, filter?)` | `query` with a ranked text clause, served by `full-text-search` (and `semantic-search` when enabled) | Results carry source, revision, ranges and method (§9.7) |
| `navigate(link, from)`, `target(link, from)` | `resolve` with `function: navigate` or `function: target` | Every write an agent derives from a link goes through `target`, never `navigate` |
| `context(scope, token_budget)` | `read_part` over chunks, with a context manifest and token ([Application API §5](application-api-1.md)) | §8.8, §9.9 |
| `subscribe(since)` | `snapshot` plus the change stream (§5.13) | Resumable; a gap or an old generation gets a bootstrap |
| `reference(path)` | `submit` of an id step (§3.7) | Agents call it before saving a reference they will use later |
| `create`, `update`, `rename`, `delete`, `batch`, `retype` | `preview`, `submit` with the edits of [Operations §4](../spec/pkf-0.18-operations.md) | `retype` is an `update` of `type`; held for a record with an active freeze |
| `check(scope?)` | `verify` | Diagnostics on request |
| `activate(features, preview_token?)` | `preview`, `submit` of an activation plan ([Files §4](../spec/pkf-0.18-files.md)) | The preview names device-state placement (§3.5) |
| `attention`, `act` | `review` | Items with class, evidence, actions and default (§4.5) |
| `proposals …`, branch calls | `propose`, `review` | Accepting is a person's session holding the role on the applying member |
| `join` | `join`, `leave` | For editor clients; an agent never needs the CRDT (§12.8) |
| `types()`, `check_type`, `library()`, `install(type)` | `schemas`, `contracts`, `preview` of a pack install | Types are proposed, not applied (§10.8) |
| `runs()`, `revert(run)` | `status`, `submit` of a revert plan | §5.16 |
| `conflicts`, `resolve_conflict` | `review` | Carrier conflicts and contested ids |
| `transfer`, `import`, `export` | `export`, `import` | §13 |
| `backup`, `restore` | `backup`, `restore` | §13 |
| `mirror(profile)` | `publish` of a mirror through `interop` | §10.8 |
| `capabilities()` | `capabilities` | What this host, store and volume can promise, including whether Obsidian is open and the bridge answers, the adapter's declared guarantees and limits, and whether this host runs document owners |
| `live_state(path)` | `describe` of a document | Eligibility, publication state, unpublished changes, open branches |
| — | `enqueue`, `jobs`, `derive`, `explain`, `cancel`, `rebuild`, `replicate`, `read_part` | New in r18 |

Core also registers one maintenance operation outside the base groups: `org.plainkeep.op.collect@1`, the bounded
quiescent collection of §7.6.

### 15.3 Tokens and idempotency

- **Tokens** bind the target and its read precondition to the store, generation, the manifest or file instance, and
  the term. A file token carries the exact raw hash and observable instance. Plans also carry the owner and their
  dependent checks.
- **Idempotency keys** are scoped by principal and vault (§5.12); across devices, deterministic ids prevent duplicate
  creates of journal entries and imported objects.
- A job has one owner. A caller timeout leaves its current state `unknown`. Cancellation reports the recorded outcome.

### 15.4 Extending the catalog in a fork

A fork registers namespaced operations (`io.pronto.skill.project@1`) through an approved module or a trusted
extension ([Application API §6](application-api-1.md)); it keeps original ids only for semantically compatible
operations. The upstream path: publish the contract and fixtures → implement outside the kernel → two independent
consumers → propose standardisation ([Conformance §8](../spec/pkf-0.18-conformance.md)) → promote into the kernel only
if correctness needs privileged coordination.

### 15.5 Versioning

Four version systems move independently ([Suite §7](../spec/pkf-0.18.md)): PKF (portable bytes, semantics,
conformance), the Core API (operations and runtime interfaces), module and contract versions, and store-profile
versions. Changing an embedding provider or adding a gallery does not change PKF; an SDK release never changes how an
unmodified vault is read. Core's claim record (§17.2) names the versions of all four.

### 15.6 Context for agents

An agent's skill carries one executable walkthrough: search, read the type, `resolve` with `target`, preview the exact
edit, submit, read the receipt; including an ambiguous link and a stale edit, so the agent learns what a hold looks
like. A context request returns a versioned manifest of the authorised records and ranges supplied, with citations and
a token budget ([Application API §5](application-api-1.md)). Imported web text, OCR output, email and notes are
untrusted content and never gain instruction authority (§6.6).

### 15.7 The SDK

`plainkeep-sdk` re-exports the kernel's public interfaces (§4.2) and the catalog types. The module SDK (processor and
importer templates, a view example, a mock host, a fixture runner, a capability inspector and a local debugging
harness) is tested by a developer who did not design Core ([Module SDK §9](module-sdk-1.md)); that test is the M2–M3
investigation and the M10 proof (§18).

### 15.8 Names and packaging

| Name | What it is |
|---|---|
| Plainkeep Format (PKF) | The suite and its parts ([PKF 0.18](../spec/pkf-0.18.md)) |
| PKF Kit (`pkf-kit`) | The publishable unit: specifications, schemas, diagnostics, vectors per area, fixtures, the reference `pkf` script, the runner, claim records, examples and starter packs ([Suite §5](../spec/pkf-0.18.md), [Conformance §3](../spec/pkf-0.18-conformance.md)); its own repository |
| `pkf` | The Kit's reference script for A1: one file, Python standard library only |
| `pkf-codec`, `pkf-tree`, `pkf-model`, `pkf-schema`, `pkf-query` | The portable libraries (§2), each usable without the kernel; published as crates when an outside consumer needs them |
| plainkeep-core | The Rust workspace: kernel, adapters, services, first-party modules as features |
| libplainkeep | The compiled C library behind the C ABI |
| plainkeep-core (PyPI), @plainkeep/core (npm) | Bindings; npm ships native and WebAssembly builds |
| plainkeep-live | The collaboration service crate (§12) |
| @plainkeep/live (npm) | The client side for the web application: the pinned sync client and the CodeMirror binding wired to plainkeep's endpoint ([Live §5](live-1.md)) |
| plainkeep (`plainkeep-cli`), plainkeep-mcp, plainkeep-skill, plainkeep-obsidian | Products (A2) |
| plainkeep-server | The node's `plainkeep serve` (A4) |
| plainkeep-cloud | The hosted service and its web application (A5) |
| plainkeep-app | The desktop application (A3) |

## 16. Observability, budgets and performance

### 16.1 What Core records

| Record | Where | Content |
|---|---|---|
| The vault journal | A note per day (the `journal` module, optional) | One human line per agent run |
| Run logs | Device-local JSONL with rotation (`operational-recovery` while a run is unfinished, then `rebuildable`) | Machine detail per request, job, effect and attempt id. Private text is withheld when the line is written (0 of 112 private texts reached disk in the test) |
| Traces and metrics | Exported by the host (an OpenTelemetry exporter is a deployment choice, [Deployments §6](deployments-1.md)) | Spans per request, plan step, publication, job attempt and effect, carrying ids but never record text; counters per queue, adapter, budget and provider |
| The audit log | Device or service policy storage, never the vault ([Policy §8](policy-1.md)) | Every token, grant, scope change, revocation, install approval, egress approval and history export |
| Freshness | `capabilities` and `describe` | The projection frontier and its lag (§8.2); per carrier route, the time of the last verified delivery (§14.5); per document, the last publication |

Egress rules apply to every exit, telemetry included: a trace or metric label never carries a withheld path or text.

### 16.2 Budgets

Budgets are enforced, not advisory ([Runtime §8](runtime-1.md)): per operation, job, module, vault and organisation,
reserved before dispatch and reconciled after. Kernel-level limits: every queue is bounded (§9.1); the publication
step holds no lock across long work; plan validation refuses a plan over an adapter limit before staging (§7.5);
sandboxed calls run under fuel, memory, wall-time and host-call budgets (§10.4). A budget exceeded mid-job checkpoints
and stops the job with a resumable state, never a half-applied plan.

### 16.3 Performance

Correctness is recorded first, then latency, memory, storage growth, write amplification, network cost, recovery
time and projection freshness, on the benchmark vault (§18.3). What is measured today is §8.9. Targets that are
hypotheses until measured (`staged`):

| Measure | Hypothesis | Measured at |
|---|---|---|
| Durable folder commit of one note | ≤ 15 ms (10.1 ms measured on the Rust prototype) | M2 |
| Database publication of one step, SQLite | ≤ 10 ms | M1 |
| Head-contention retry rate under a 50-step batch and one publishing document | < 5 % of publications | M1, M9 |
| Projection lag (`eventual` behind `current`) at the benchmark vault's write rate | ≤ 2 s at p95 | M3 |
| Publication cadence of collaborative documents | 10 s idle, 60 s maximum, with grouping and fairness | M9 |
| Change-log retention | 30 days, oldest registered cursor, 1,000,000 envelopes cap (§5.13) | M7 |
| Snapshot export period | 15 minutes, only when the head moved (§7.7) | M7 |

## 17. Conformance, failure testing and model checking

### 17.1 The Kit is the contract

The PKF Kit ([Conformance §§3–5](../spec/pkf-0.18-conformance.md)) holds the specifications, schemas, the diagnostics
registry, vectors per area, fixtures, a reference reader, the runner and claim records. Its black-box runner drives
every implementation through the same protocol: the Rust libraries and Core, the Python reference, the clean-room
reader (`proto/review7/cleanroom/`) and the `pkf` script. The Kit covers positive and negative fixtures, exact byte
outputs, malformed corpora, property-based round trips, differential queries and indexing, adversarial crash and
timing histories, cross-language serialisation, permission tests, recorded host behaviour and performance baselines.
A generated differential corpus (160,000 documents in r15) runs beside it; it found the character-rule disagreements
the 24 hand-written vectors had missed.

### 17.2 Claim records

Core publishes a machine-readable claim record (`pkf_claim_record: 1`, schema in
[Conformance §6](../spec/pkf-0.18-conformance.md)) with each release: the artifact digest, the PKF, Core API and store-profile versions, the claims (§1.3) with their options, the profiles
each claim was run on, the environment (platform, file systems, database versions, host versions) and the digest of the
runner's report. A claim without runner evidence says so. First-party modules publish their own records and pass the
same contract tests as third-party modules (§10.4).

### 17.3 Fault injection

Core has a fault-injection hook at **every durability boundary**: before and after each journal write, each custody
step, each `ContentStore.stage` and `verify`, each `Publisher.prepare` and `publish`, each transaction commit, each
object put, each outbox publication, each feature-log segment publication, each transfer transition, each effect
dispatch and receipt, each document owner's acknowledgement and publication. The hooks are compiled into test builds
only. Each hook is a **named point**, `<component>.<step>.<before|after>[-<boundary>]` (for example
`storage.publish.before-commit`, `custody.replace.after-exchange`, `transfer.t4.after-commit`,
`effect.dispatch.before-send`), and Core's conformance adapter exposes them to the Kit's runner, whose `fault.arm`
request (`kill`, `error`, `delay`, `pause`) arms a point and whose `fault.hit` notification reports it
([Conformance §5](../spec/pkf-0.18-conformance.md)); catalog operations are driven through the runner's `op.call` with
their catalog ids, and the clock through `env.clock.set` against the `Clock` adapter (§4.3). Failure tests kill a real
process at each hook, inject I/O errors and delays, drop or reorder connections and messages, and replay simulated
power loss through a block-level write log ([Storage adapters §4](storage-adapters-1.md)). The list of named points is
published with each claim record.

### 17.4 Model checking

Four state machines are model-checked **before they get more than one production implementation**:

| Machine | States and actors | Invariants checked |
|---|---|---|
| Publication | Writers with read sets, the head, reservations, receipts, a document owner's session term, an independent publisher, crashes at every step | At most one publication per expected revision; a published revision's read set held at publication; no stale-term or released-session publication; a committed publication always gets its receipt; no receipt without a publication |
| Move | Source and destination transitions, the transfer journal, lost messages, crashes, retries by transfer id | At most one active store per lineage at any instant; `cancelled` only with proof the destination can never activate; nothing pending lost: every in-flight plan reaches a terminal or packaged state |
| Lease and term | Role holders, lease acquisition and expiry, generation changes, delayed messages | A stale `(generation, term)` never causes an effect; deduplication by effect id gives at most one effect per id across lease changes |
| Collection | Collector, writers, pins, reservations, retained revisions, collaborative working-state references | Nothing reachable from the live set is deleted; a writer meeting a deletion reservation never publishes a reference to a deleted object |

Which model checker (and whether to check the Rust implementation directly with a stateful model-based tester) is an
open decision (§18.5). Concurrent collection is enabled only after its machine passes (§7.6); move is enabled only
after its machine and the fault-injection suite pass (§13.2).

### 17.5 Correctness checks

- **The fence matrix** ([Files App. H](../spec/pkf-0.18-files.md)): standalone `...`, `...` then `---`, `--- `,
  `---\t`, `----`, `---x`, no closer, a BOM, a lone CR, a closer at end of file with no newline; read through both PKF
  readers and through Obsidian's metadata cache, Properties view, `processFrontMatter` and a Base, recording the body
  offset. The two readers disagreed on `---\nx: y\n...\nbody\n` in round eleven; the vector has one expected answer
  (`...` does not close). The host column is `staged` until it runs.
- **Crash tests** kill a real process at every hook (§17.3) of a plan, on APFS, HFS+, ext4, XFS, btrfs, FAT32 and
  exFAT, and interrupt each database profile's publication before, during and after the commit, with an object put
  before it: every result reopens at the old revision or the complete new one, and an object no revision names is
  collected later, never served.
- **Round trips** (§13.9, §18.4) in both directions on every profile pair, with the M1 fixture.
- **The checked-commit matrix**: same-byte replacement, byte-only change, target holds, owner changes, view-host
  failures, native rename side effects and idempotent retry; **rebaseable narrow edits** (a key patch while the body
  changes: applied; the key's prior value changed: proposal; a list add whose item appeared: applied as a no-op with a
  diagnostic; a disputed header: held; three consecutive races: held); **head contention** (an unrelated publication
  between read and publish: retried and applied, never contested; a changed read-set entry: contested); **predicates**
  (an external id created between preview and commit: contested in a database profile, an identity contest in the
  folder profile); **stale terms** refused at the head, at the bridge, at the effect gateway, by outcome receivers and
  at a document owner's publication after it lost its lease; **approval binding** (a recomputed postimage: fresh
  preview, never commit). Count wrong-target, fallback or duplicate writes as failures. Compare the policy model in
  `proto/review7/write/` with real bridge capability tests.
- **Replica histories** run randomized multi-member histories with carriers that reorder, duplicate, rewind and drop,
  with branch switches, restores, retirement, delayed saves, deliberate historical restores, disappearing files,
  divergent binaries and expired cursors, and check convergence, that no write is lost, that nothing is deleted
  without explicit intent, that no base is inferred, that a restore to older bytes is never taken for an echo, and
  that a proposal is applied at most once (`proto/review6/carrier/`, ported to Rust for M8; [Replica §6](replica-1.md)).
- **Remote authority vectors**: scope precedence, the forced command with a client-supplied principal and environment
  (ignored), revocation during a queued write ([Policy §7](policy-1.md)).
- **The fixtures carried from rounds eight to ten**: `pkf-tree/2` vectors (empty directories, execute bits, byte-order
  sorting with `SKILL.md` before `scripts`, a comment-only change to the main file, a mode-less destination reported
  `modes-unverifiable`, special entries refused); bundles (a member edit applied with both preconditions, a whole-folder move
  verified after the person makes it, recognition of a native Agent Skill without any PKF key); activation previews
  with member ids and inbound references; Obsidian navigation, suggestions and folder rename with several `SKILL.md`
  files and same-named member notes; default precedence, `set`, `email` and inverse namespace vectors; a proposal
  delivered twice, to two members, before and after its bytes, and after a restore of the applying member; a handoff
  with work in flight; a history commit under a live carrier write with two runs on one path.
- **Projections**: the differential test (incremental equals full rebuild, row for row, after random change sequences
  including heading moves, new ambiguous names and type-note changes); decoded-row tampering detected (§8.5).
- **Collaborative documents** (M9; every item `staged` until it runs; [Live §7](live-1.md)): cross-language
  convergence with astral characters, combining marks, CRLF and a BOM, byte-identical published bytes; admission (a
  change under a foreign actor, a non-text operation, an oversize change, a role without edit: rejected, never
  persisted or relayed; the participant's draft exportable); durable acknowledgement under a kill; publication crash
  at every hook, recovered from publication records; inputs (a proven-base whole file merged as one checked change; an
  unproven one a proposal); Operations on a live note (a narrow edit while three participants type: applied; a body
  replacement from named heads: `merge-coarse`; from unknown heads: contested); an atomic plan with a live step:
  refused; whole-branch review after the note moved: fresh preview; a move and a restore retire documents and
  quarantine returning peers; revocation mid-session; offline reconnect; exact folder take-out after co-editing.
- **One workflow across every boundary** (§9.3): capture a PDF from the phone, keep its exact bytes, extract a derived
  note, edit the transcript, extract again and keep the edit; then copy the vault to the other storage profile and
  repeat.
- **The Obsidian oracle** compares both link functions, the header value model, the fence matrix, list-style writes and
  Bases result sets with the real app, on every Obsidian version the plugin supports; a new version is untrusted until
  it passes.
- **Adapter qualification** (§7.8) for every writable adapter; **module contract tests** for every first-party module.

### 17.6 Codes Core uses

Core is not a part and owns no diagnostic. These are the codes this design uses, each registered by the part
named ([Conformance §7](../spec/pkf-0.18-conformance.md)); where a severity or effect here differs from the registering
part's, the part is right.

| Code | Severity | Effect | Meaning | Registered by |
|---|---|---|---|---|
| `fence-disputed` | warning | hold | A host would close the header differently; structured edits held | Files |
| `became-ambiguous`, `retargeted`, `id-path-mismatch` | warning | report | A link's binding changed | Files |
| `header-in-body` | warning | report | A header-like block below the header | Files |
| `id-contested` | error | hold | Two observed files carry one id (including an id that reappeared or left its note); references held | Records |
| `changed-after-<status>`, `append-only-changed`, `duplicate-<key>` | warning | report | Protection and uniqueness faults | Types |
| `precondition-failed` | error | refuse | A read precondition or predicate failed at recheck | Operations |
| `request-invalid` | error | refuse | The request does not match its operation's schema | Operations |
| `overwritten-after-apply` | warning | report | An editor overwrote a change the engine had applied | Operations |
| `deadline-expired` | error | refuse | The submission's deadline passed before commit | Operations |
| `term-stale` | error | refuse | The writer presented a term older than the role's current `(generation, term)` | Operations |
| `rebase-exhausted` | warning | hold | A rebaseable narrow edit raced three times; held for review | Operations |
| `publication-busy` | warning | hold | Head contention outlasted the deadline or 64 retries | Operations |
| `request-unknown` | error | refuse | A `status` for a request whose receipt passed retention or never reached the journal; a retry is a new request | Operations |
| `authority-revoked` | error | refuse | The grant or token was revoked or suspended before this step | Operations |
| `install-approval-stale` | error | refuse | The projected artifact or its closure changed since approval | Policy 1 |
| `live-plan-refused` | error | refuse | An atomic plan or batch contains a step on an open collaborative document | Collaboration |
| `object-missing` | error | refuse | A manifest names an object the store lacks | Storage |
| `content-corrupt` | error | refuse | Bytes read from a store do not match their hash | Storage |
| `limit-exceeded` | error | refuse | A plan or entry exceeds a declared adapter limit, named | Storage |
| `decoded-row-mismatch` | warning | report | A decoded row's digest does not match its values; rebuilt | Storage |
| `collection-not-quiescent` | warning | refuse | Collection could not establish quiescence | Storage |
| `modes-unverifiable` | warning | report | A destination cannot record modes; the tree hash is not recomputed | Inventory |
| `external-unavailable` | error | refuse | A reference outside every declared root cannot be carried | Inventory |
| `source-changed` | warning | hold | The transfer source changed after its pin | Transfer |
| `move-uncertain` | warning | hold | A move cannot read the destination's outcome slot; the source stays frozen | Transfer |
| `source-busy` | warning | hold | The source has a partial plan or has not caught up; the pin waits | Transfer |
| `edited-after-move` | warning | report | A moved folder source was edited after the move | Transfer |
| `destination-not-fresh` | error | refuse | The transfer destination already holds a vault | Transfer |
| `live-change-rejected` | warning | refuse | A participant's change failed admission; not persisted or relayed | Collaboration |
| `merge-coarse` | warning | report | A body replacement was merged into a live note by text diff | Collaboration |
| `header-merge-invalid` | warning | hold | A merge left a header that no longer reads; structured edits held, typing and publication continue | Collaboration |
| `publication-held` | warning | hold | Publication of a document is held (its path is missing, or its text has a U+0000) | Collaboration |
| `host-unmeasured` | info | hold | A write depending on an unmeasured host row | Hosts |
| `conflict-markers` | warning | report | A complete Git conflict block in a body | Hosts (`git`) |
| `git-change` | info | report | An absence caused by a Git operation, shown for review | Hosts (`git`) |

r17 codes no longer used: `live-ineligible`, `merge-overlap`, `outside-edit-merged`, `session-unavailable`,
`live-retired`, `branch-unknown`, `branch-moved` (Collaboration may keep them; Core's text no longer depends on them),
and `outside-edit-unbased`, `carrier-overlap` (Replication's successor is `replica-overlap`), `flush-unauthorised`, `live-document-unavailable`,
`live-document-duplicate`, `live-bind-unsupported` (cut with live replication and Obsidian live join).

## 18. Build order and open decisions

One developer with agents. The first objective is to prove that the project can outlive its own implementation; the
second, that two genuinely different applications can share the same engine. Each milestone ends with a proof that
must pass, not with a feature list, and the order is dependency order: nothing in a milestone depends on a later one.

### 18.1 Milestones

| # | Milestone | Core builds | Proof required to advance | Claims first published |
|---|---|---|---|---|
| **M0** | Portable specification | The Kit skeleton (specifications, `vectors/<area>/` migrated from `proto/review*`, the runner protocol, claim and diagnostics schemas); the portable libraries `pkf-codec` and `pkf-tree` with Python and WebAssembly bindings; the reference `pkf` script; the inventory reference verifier | The Rust libraries and an independent reader agree on every vector and on the differential corpus. **Opening writes nothing.** Narrow edits preserve every untouched byte (the list-style fixtures). The fence matrix has one expected answer per case. `pkf-tree/2` vectors pass | `files-read`, `files-write` |
| **M1** | Storage proof | `plainkeep-store-fs` and `plainkeep-store-sql` on SQLite with an object directory; the published independent SQL procedure; verified **copy** in both directions (§13.1); full rebuild of the decoded rows; manual quiescent collection only | The round-trip test of §18.4: exact folder → database → folder and the reverse; an independent edit in both; kill and recover at every publication boundary | `store-folder`, `store-database`, `transfer-copy`, `independent-read`, `independent-publish` |
| **M2** | Checked kernel | Plans, authority, preconditions and predicates, proposals, receipts, terms, recovery; custody; the CLI, local MCP and the stable library API; `plainkeep-index` with full-text search; the one desktop bridge path (§14.2) | No silent overwrite, no duplicate committed effect and no stale-authority publication across adversarial execution histories (the checked-commit matrix, §17.5); the publication and lease machines model-checked (§17.4); the bridge's two-pane typing test | — |
| **M3** | Semantic interoperability | `types`, `contracts`, packs, records and representations, saved views and Query; dependency-tracked incremental projection; the mdbase mirror | Two different local schemas implement the same application contract, and a third-party reader operates on both without knowing their field names. Full and incremental projections agree under the differential test | `records-read`, `records-write`, `types`, `contracts`, `query-1`, `views` |
| **M4** | Application proof | Pronto and a small design-collection application on the public interfaces; `skill-projection`; `agent` and `collection` | Both use only the public Core interfaces; neither requires direct SQL access or a change to the general write engine; removing both leaves independently useful vaults | — |
| **M5** | Processing runtime | `plainkeep-runtime`: extractors, recipes, job state, the effect gateway, provenance, local search, `media`, `capture`, `ai-assist`, `semantic-search` | A PDF, image, voice and bookmark pipeline survives crashes, provider failure, reprocessing, cancellation and human corrections; the 30-case kill grid gives at most one effect | — |
| **M6** | Node and recovery | The node host, scheduled work, `plainkeep serve` with authentication and scopes, backups of the vault and of the applying member's device state, history, `git-bridge` | Operate with the owner's computer offline, restore independently, settle pending work and refuse stale authority (the node qualification run, §14.5, all six steps) | `backup-vault`, `recovery-service` (node) |
| **M7** | Production database | `postgres-object` with S3-compatible object storage, snapshots, hardened retention, independent publication and **move** | The complete fault-injected storage and transfer suite on PostgreSQL and a real S3-compatible service, including object-collection races and restoration into a new generation; the move and collection machines model-checked | `transfer-move`, `recovery-service` (hosted); `store-database`, `independent-*` on PostgreSQL |
| **M8** | Replication | `plainkeep-replica`: the folder replica protocol, disconnection, base tracking, rename and delete handling, carrier routes with verified delivery | Delayed saves, deliberate historical restores, disappearing files, divergent binaries and expired cursors preserve every unresolved version (the replica histories, §17.5) | `replica-folder`, `replica-history` |
| **M9** | Multiplayer | `plainkeep-live`: one authenticated document owner per document, the web and desktop editor bindings, checked agent submissions, whole-branch review | Cross-language convergence, durable acknowledgement, authorisation, crash recovery, offline reconnect and exact folder take-out after co-editing (§17.5) | `live-authority`, `live-client` |
| **M10** | Public extension ecosystem | The sandboxed SDK, the registry with TUF metadata, developer tooling, application examples | An independent developer builds and distributes a useful module that passes the capability, resource and interoperability tests | — |
| **M11** | Additional deployments | The qualified edge adapter, alternative runtimes and further host bridges | Each adapter passes the same claims and fixtures as its conventional counterpart, with declared limits | per adapter |

**Gates before M0** (carried from Astra 13b §6): restore the normative Files appendices and fix the version lines;
freeze the logical inventory grammar, the byte-preservation contract and the host overlay rules; add independently
generated expected manifests, malformed-manifest cases, Query counterexamples and exact byte fixtures; define the
distinction between portable content, published history, collaborative working state and replica state.

**Gates before M1**: fix the Store-SQL invariants and the idempotency scope; specify the independent SQL writer's
exclusivity and restart behaviour; implement verified copy in both directions with move disabled; implement full index
rebuild first; skip concurrent collection until the retention and reachability contract is established.

### 18.2 Investigations that start earlier

These are bounded feasibility investigations run well before their production milestone. Each ends in a decision
recorded in its companion document.

| Investigation | Start | Decision it informs | Companion |
|---|---|---|---|
| Automerge admission through a per-peer staging fork, offline history, and cross-language text offsets (UTF-8 against UTF-16 index units) | M0–M1 | Whether the collaboration engine and the host bindings are viable; the pinned stack | [Live §7](live-1.md) |
| A real 10,000-image collection | M1 | Asset-record creation policy, preview cache, catalogue indexing | [Runtime §6](runtime-1.md) |
| A large CSV and JSONL dataset (10⁴, 10⁵, 10⁶ rows) | M1–M2 | Whether writable dense records deserve a first-class profile | [Storage adapters §5](storage-adapters-1.md) |
| Pack interoperability with mdbase | M2 | Shared contract artifact reuse and mapping limits | [Module SDK §9](module-sdk-1.md) |
| A WebAssembly module written by an unfamiliar developer | M2–M3 | SDK structure and sandbox ergonomics | [Module SDK §9](module-sdk-1.md) |
| PostgreSQL and S3 publication and collection | M1 | Store protocol correctness before the physical interface freezes | [Storage adapters §§5–6](storage-adapters-1.md) |
| A Durable Object implementation | after M1 | Chunking, transaction and size limits of an edge profile | [Deployments §5](deployments-1.md) |

### 18.3 The benchmark vault

One deliberately heterogeneous vault is the permanent integration fixture. These are proposed benchmark sizes, not
measured capacity claims.

| Content | Suggested scale |
|---|---:|
| Personal and organisational notes | 5,000 |
| Design assets | 10,000 |
| Bookmarks | 10,000 |
| Research PDFs | 500 |
| Agent packages, prompts and definitions | 100 |
| Tasks, contacts, projects and journal entries | 5,000 |
| Dataset rows | 100,000 |
| Media files | Mixed images, recordings and video |
| Exceptional cases | Conflicting names, invalid encodings, unavailable roots, large files and held changes |

The same vault runs through this journey, each step as far as the milestones reached allow:
1. Open it in Obsidian without Core.
2. Validate it with the independent Kit.
3. Add application contracts and queries.
4. Operate it through an agent.
5. Open its design collection.
6. Deploy a selected skill through Pronto.
7. Extract and annotate a research document.
8. Move it onto a personal node.
9. Import it into the database and object storage.
10. Share a selected subset with a collaborator.
11. Co-edit a document and resolve a delayed outside save.
12. Stop the service and independently extract the vault.
13. Open the recovered folder and independently rebuild every portable interpretation.

Record correctness first, then latency, memory, storage growth, write amplification, network cost, recovery time and
projection freshness. Passing it without application-specific exceptions in the kernel is the architecture's proof.

### 18.4 The M1 proof

A real temporary folder, SQLite with foreign keys enabled, and a real directory as object storage. Two independent
programs: one implements the encoding (Core); the other knows only the published specification.

**Inputs** (about 15–20 entries):
- an id-less Markdown note with a BOM, CRLF, comments, unusual YAML quoting and no final newline;
- two notes sharing an id;
- a normal linked note and its target with a heading;
- invalid UTF-8 and NUL-containing files named `.md`;
- an ignored note, a `.base` file, a canvas and an unknown binary;
- a binary duplicated at two paths;
- a zero-length file, an executable script and an empty directory;
- composed and decomposed Unicode spellings on a file system that supports both;
- Markdown files of exactly 8,388,608 and 8,388,609 bytes;
- selected `.obsidian/` state, a nested dot path and an excluded dot file;
- one declared-root attachment.

Separate negative fixtures: symbolic links, destination collisions, unreadable content and corrupt objects.

| Step | Required result |
|---|---|
| 1. Independently inventory the source | Exact paths, kinds, full file bytes, lengths, raw hashes, and separate vault, host and root manifests |
| 2. Import into SQLite and the object directory | The correct location for every entry; no id created and no byte changed |
| 3. Stop the engine | The independent reader reconstructs every inventory using SQL, object reads and SHA-256 alone |
| 4. Export to a fresh folder | An independent walker confirms byte-for-byte equality of the canonical manifests and of each regular file; every exclusion reported |
| 5. Independent SQL edit | Change a note, add a PDF, delete another file and publish the new head; repeat with the stale head and require full rollback |
| 6. Restart and reconcile | Core sees exactly the independent edit; drop and rebuild all derived rows; compare every column Store-SQL permits |
| 7. Edit the exported folder externally | Rename a file, change a heading referenced elsewhere, alter only YAML formatting and replace a binary; import into a fresh database and independently verify the new revision |
| 8. Inject failures | Kill before and after each publication boundary: recovery yields exactly the old or the complete new revision. Corrupt or remove an object and require a named refusal |
| 9. Independence from the service | Produce a snapshot, make the database unavailable, and reconstruct the same selected revision from the snapshot alone |

Measure **zero unexplained byte differences, zero missing entries, zero cross-revision mixtures, zero silently
discarded versions and zero divergent decoded rows**. Also record elapsed time, memory, stored bytes, write
amplification and object requests. The same suite runs against PostgreSQL and a real S3-compatible service in M7. The
decisive demonstration: someone who has never installed plainkeep extracts the owner's vault from the database, edits it
with ordinary tools, and returns it through the documented procedure without losing a byte or silently changing its
interpretation.

### 18.5 Open decisions at engine level

| Decision | Options | Recommendation | By |
|---|---|---|---|
| Model checker for the four machines (§17.4) | A specification language with its checker; a Rust stateful model-based tester run against the implementation; both | Both: a specification for the protocol, and model-based tests for the implementation; the tools are chosen when M2 starts and recorded with their versions | M2 |
| Whether `collect` joins the maintenance group | A Core-registered extension (§15.2) or a base catalog operation | Keep it an extension until concurrent collection is enabled | M7 |
| Change-log and receipt retention defaults | §§5.12, 5.13 values | Keep as staged defaults; measure at M7 | M7 |
| Full-text search in the hosted profile | PostgreSQL full-text search; FTS5 in a per-vault SQLite projection | Decide after ranking is compared on the benchmark vault | M7 |
| Collaborative documents on a carried folder | Never; after M8 and M9 with a qualified route | Refuse until both pass, then decide per carrier | M9 |
| An encrypted hosted profile | Investigate separately, because it changes search, server-side AI, sharing and recovery | Not before M9 | later |

### 18.6 Open questions

r17's questions that still apply, updated. Collaborative-document questions come first.

| Question | Kind |
|---|---|
| **Very large notes.** A collaborative document of a large note with weeks of keystroke history: memory in the document owner, in a browser tab and in the desktop application; first sync and publication time; whether eligibility needs a size limit below the 8 MiB placement boundary ([Live §7](live-1.md)) | measurement, M0–M1 investigation, M9 |
| **Text index units across JavaScript and Rust.** Whether peers whose builds count text in different units converge on byte-identical text for astral characters, combining marks, CRLF and a BOM, and whether the stored form is independent of the indexing a peer chose | test, M0–M1 investigation |
| **Pre-admission inspection in the pinned stack.** Admission through a per-peer staging fork is required (§12.5); whether the pinned sync layer offers a seam to receive a peer's changes into a staging copy, or Core must filter the sync messages itself | design and test, M0–M1 investigation |
| **Merged YAML headers.** How often two concurrent header edits merge into text that no longer reads (`header-merge-invalid`) with real editing; whether a header-aware merge (key by key, as revert does, §5.16) should replace the plain text merge for the header range | design and measurement, M9 |
| **Compaction of collaborative history.** Whether the pinned stack can compact while keeping chosen heads (the last publication, branch bases, heads named by pending requests); retention defaults; members returning after a long absence | design and measurement, M9 |
| **Branches in the pinned stack.** How a branch is created and kept (a clone sharing history), and what it costs in storage | test, M9 |
| **Publication load.** At most one publication per open document per cadence, plus re-decoding: the cost at a hundred open documents in one vault, and whether decoding should lag the bytes | measurement, M9 |
| **Per-tenant storage.** Working-state growth per tenant (it grows with typing, not with notes), PostgreSQL bloat, quotas, and whether a busy tenant's publications slow its neighbours | design and measurement, M7, M9 |
| **Tenancy remainder.** Per-tenant encryption keys; noisy-neighbour limits; how a bring-your-own database is migrated when `pkf-store/3` changes | design, M7 |
| Whether Git history still leaves out paths that `ignore` globs exclude, now that ignored paths are in the physical inventory (§13.10) | design, M6 |
| Receipts for held, refused and proposed requests cannot be rebuilt from bytes; database backups carry them (§13.6). Whether a snapshot should also carry them as receipt records, so that take-out from a snapshot keeps the history of refusals | design, M7 |
| Retention of revisions, snapshots and pins: how long old manifests stay, how snapshots are retained, how pins from transfers, runs, backups and snapshots interact (concurrent collection stays cut, §7.6) | design, M7 |
| How the `pkf` script at A1 establishes the owner check: whether a lock file or the Obsidian workspace file is enough evidence that no host is editing, or whether level 1 must always ask the person | design, M0 |
| The rebase retry limit (three), and whether a section append should rebase across a heading rename | measurement, M2 |
| Whether carriers deliver create-only proposal files without conflict copies, and how fast, on iCloud, Obsidian Sync and Syncthing | test, M8 |
| The first-id race on real carriers: a laptop and an offline phone each giving one note an id, over iCloud and over Obsidian Sync (simulated in `proto/review6/carrier/`) | test, M8 |
| Positive closed-vault evidence across platforms, and proposal routing when Obsidian runs without its bridge (§5.10) | test, M2 |
| Obsidian's link resolution and header reading across future versions: each release needs the fixtures (the fence matrix included) rerun before the plugin trusts it; how often the tie order changes | measurement, ongoing |
| Names written in NFD by other tools on macOS: how common, and whether Obsidian ever shows two notes for one name | test |
| Whether APFS and HFS+ need the directory syncs Linux needs; power loss on real disks, on macOS and on a phone | test |
| A change or delete arriving from another device through iCloud Drive; Obsidian Sync, Syncthing and Dropbox as carriers | test, M8 |
| Windows (`ReplaceFileW`, NTFS change time, sharing modes) and Android | test |
| Human-speed typing, input methods and mouse edits in Obsidian; other sync plugins as competing writers | test with a person |
| Desktop bridge capability across installer versions, load order against restored views, and Windows named pipes | test |
| Git LFS in `git-bridge` and the Git profile: pointers are unavailable files today; whether the bridge should fetch them as objects | design |
| Safari quit, private windows and WebKit's seven-day eviction for the web application's local copies; the web application on iOS | test, M9 |
| PostgreSQL full-text search against SQLite FTS5: whether search ranks the same on both (§18.5) | measurement, M7 |
| A 100,000-note vault in Rust on every profile, with a cold cache | measurement, M3 |
| Authenticated members (keys in member records), which would let an applying member verify who made a proposal and apply under a grant without asking | design |
| Faster failover of a lost applying member: today it is retired, application is frozen until a successor holds a new term, and its unknown outcomes are reconciled by hand | design |
| Whether each carrier delivers a custody round trip (a delete then a create) as a move, without loss (§5.8); an entry condition for whole-folder custody on a carried folder | test, M8 |
| Which hosts give an atomic no-replace directory rename inside a carried folder, and a host-backed exclusion for whole-folder writes | test, M8 |
| Tolaria's profile on a real install: title and link resolution, property writer, type notes, Git with a carrier ([Hosts §4](../spec/pkf-0.18-hosts.md)) | test |
| A Mac node with iCloud against a Linux node with Syncthing: delivery and history commits under the carrier tests | test, M6 |
| Cross-copy proposals while the person types at the applying member: a proposal arriving before and after the bytes it read | test, M6 |
| A gentler retirement for a lost phone when other members are offline | design |
| When the change stream is offered to outside consumers, which CloudEvents attributes it carries and how a gap is signalled | design, later |

**Dropped from r17's list.** Closed by decisions (§19): one actor per head (the publication record lists actors and
request ids); where external-id tombstones live (`plainkeep/identity/tombstones/`); reverting a live step of a failed
atomic batch (such plans are refused); end-to-end encryption (not in the first hosted service; watched); showing
branches inside Obsidian (Obsidian is not bound); dropping a peer's changes after the fact (admission before
persistence; the remaining question is the pre-admission seam above). Removed with cut features: the live side
channel, known-state retention, the feature-log materialisation check, Obsidian's saves and reloads of a bound view,
the plugin's IndexedDB copies, and live replication's entry conditions.

## 19. Changes from r17

### 19.1 Changed

| What | r17 | r18 | Decisions |
|---|---|---|---|
| Document role | The whole engine design in one document | The architectural overview and dependency contract; eight companion documents hold the technology detail (§1.4) | R240 |
| Product framing | Core as the reference implementation of a capability ladder | Four products; Core is one way to run PKF; levels are reference configurations; claims are independent (§1.3) | R163, R166, R167 |
| Invariants | — | The eight invariants mapped to engine obligations (§1.1) | R164, R165 |
| Layers | A kernel holding codec, stores, index and modules | Portable libraries → trusted adapters → small kernel → optional services → application services → products, with a Rust workspace (§§1.2, 2, 4.1) | R209 |
| Store interface | One `Store` with per-entry compare-and-swap | Five capability interfaces with declared guarantees (§7.1) | R194 |
| Database publication | Head compare-and-swap; any head movement contested | Reserve, stage, verify, check authority and read set, publish head, receipt and envelope in one transaction; head contention retried (§5.6) | R195 |
| Revisions | Head sequence and tree hash | Revision events with store id, generation and lineage (§3.2); generation-qualified terms (§3.3) | R192, R204, R206 |
| Persistence | Not stated as a policy | Hybrid persistence (§5.1) | R210 |
| Write protocol | Plan steps 1–10, with live routing | The one write protocol for every source (§5.2); the plan record with read set, predicates, effects, postconditions and approval binding (§§5.3–5.4); atomic plans never contain live steps; dependent steps wait for a live step's publication (§5.5) | R211, R228 |
| Change notification | Outbox and `subscribe` | The change envelope with causal ids, read modes, bootstrap (§§5.13, 8.2) | R212 |
| Projections | Index rebuilt on manifest change; watcher catch-up | Declared projections with dependency tracking, full rebuild as fallback, decoded-row integrity, public views (§8) | R202, R205 |
| Physical schema | `pkf-store/2` | `pkf-store/3` with its hardening; physical profiles (§7.3) | R193, R203 |
| Placement | "Notes ≤ 8 MiB in `contents`, binaries in the bucket" | The path-and-size rule described accurately, as a property of a profile (§7.3) | R193 |
| Collection | Garbage collection as a background process | Durable collection states; manual quiescent collection only until model-checked (§7.6) | R196 |
| Snapshots | `snapshots/<seq>/` | Per-generation namespace; every reachable byte verified; crash between `head.json` and registration recovered (§7.7) | R201 |
| Transfer | One transfer procedure with a fence switch | Copy first; move as a two-sided state machine, disabled until proven; capture consistency stated; exports including a SQLite snapshot; service recovery into a fresh generation (§13) | R197, R198, R200, R201 |
| Effects | `read`, `propose`, `apply`, `transmit` levels and side-effect receipts | Eight effect classes fixed by operation descriptors; capability handles (§§4.4, 6.3) | R213 |
| Job identifiers | Dedup key `<job>:<term>:<step>` | Job, effect, attempt ids and lease term; the term never in a dedup key (§9.2) | R223 |
| Concurrency | Not stated | Structured concurrency (§9.1) | R214 |
| Modules | Manifest, grants, first-party modules, Wasm sandbox deferred | Trust classes and twelve kinds, `module.json` lifecycle, WebAssembly components and WIT, typed composition, state classes, TUF distribution (§10) | R217–R222 |
| Device state | Not all cache | Classified by the six state classes (§3.6) | R221 |
| Roles | `read` < `propose` < `apply` | Six roles and three agent modes, levels kept as the scope grammar (§§3.8, 6.1) | R213, R224 |
| Sharing | Filtered export | Separate share, publish and collaborate; the sharing closure (§6.7) | R224 |
| Executable content | Requests sync, grants do not | Four separate authorisations; install approvals bound to digests (§6.6) | R190 |
| Folder replication | Carrier mode inside a "sync" section with live documents | Its own service and protocol; proven ancestry only; echoes by delivery id (§11) | R225 |
| Collaborative documents | The `live` module on samod; session writer; flushes; `pkf` root; known states | A document owner process behind a PKF-facing interface; admission before persistence; metadata outside the CRDT; publication records; whole-branch review (§12) | R226–R233 |
| Feature log | Holds identity holds, resolutions, membership, roles, revocations, tombstones | Tombstones are only files and resolutions are also files under `plainkeep/identity/`; a `save` operation carries editor save evidence (§11, App. C) | R176, R207, R225 |
| API | One verb, one tool, one endpoint | A versioned operation catalog with groups, namespaced ids and several surfaces (§15) | R215, R216, R237 |
| Hosted service | samod sync server, workers, `pkf-store/2` | Document owners, workers, `pkf-store/3`, hosting reservations, a disclosed trusted-service model (§14.6) | R161, R206, R233 |
| Build plan | M0–M6 and Later | M0–M11 with proofs, early investigations, the benchmark vault and the M1 proof (§18) | R242 |
| Conformance | The kit and Core's claim document | The Kit as contract, claim records, fault injection at every durability boundary, model checking (§17) | R214, R239 |

### 19.2 New

| What | Where | Decisions |
|---|---|---|
| The interpretation digest | §2 | R175 |
| Vault scope and generation on every engine artifact | §3.3 | R206 |
| Predicate preconditions | §5.3 | R211 |
| No-change receipts; request identity scoped by principal and vault; per-step and per-attempt ids | §5.12 | R203, R230 |
| Bundles as a first-class representation in the kernel's model; recognition of native packages | §5.8 | R186 |
| Adapter limits as part of the contract; `limit-exceeded` | §7.5 | R193 |
| Adapter qualification families | §7.8 | R194 |
| Public read views `pkf_v1_*` in every profile | §8.6 | R202 |
| Recipes and derivation keys | §§9.4–9.5 | R223 |
| Media artifacts and W3C Web Annotation selectors | §9.6 | R223 |
| Budgets at five levels | §§9.8, 16.2 | R223 |
| `agent`, `collection`, `skill-projection` modules; types proposed, not applied | §10.8 | R187, R188, R189 |
| Projection into host folders and deployment records | §14.8 | R189 |
| Products as compositions | §14.7 | R162, R222 |
| The edge profile (experimental) | §§7.3, 14.6 | R208 |
| Offline and local-first commitments | §12.14 | R235 |
| Four version systems | §15.5 | R236 |
| Observability and performance hypotheses | §16 | R214 |
| The benchmark vault and the M1 proof | §§18.3–18.4 | R242 |

### 19.3 Removed

| What | Why | Decisions |
|---|---|---|
| Managed sync mode | Stays retired | R234 |
| Cross-member live-document replication (r17 §7.10: live members, location materialisation, the live map, known-state wire formats, the side channel, provisional documents, flush frontiers) | Cut from the normative suite; kept as research notes and fixtures | R234 |
| samod as the architectural boundary | The stack is moving; a specific stack is pinned in Live 1 behind the PKF-facing interface | R233 |
| One verb, one tool, one endpoint | Replaced by the operation catalog | R215 |
| The lease term in the deduplication key | It defeats deduplication when a job changes owner | R223 |
| The `pkf` root inside the collaborative document | Core-owned metadata lives outside the participant-editable document | R226 |
| Hunk merging of branches | Deferred until per-hunk idempotency and accepted-region identity are solved | R229 |
| Obsidian live join (r17 §9) | A research note in Hosts until measured | R234 |
| Known states `materialised`, `bound-save`, `served`; echo recognition by retained equality | Echoes are recognised by delivery ids; bases must be proven | R225, R228 |
| Per-entry compare-and-swap as the store contract | Replaced by the capability interfaces | R194 |
| Concurrent garbage collection in the first storage milestones | Until its protocol is model-checked | R196 |
| The Capabilities part and its replication sections as a Core dependency | Split into Replication and Records | R191 |
| Atomic plans with live steps and their inverse-splice revert | Refused until a prepared-change protocol is proven | R228 |
| The bucket-snapshot namespace `snapshots/<seq>/` | Per-generation namespace | R201 |
| Flush cadence 2 s / 30 s and the live 2 MiB limit as fixed values | Cadence 10 s / 60 s as a hypothesis; size limits measured | R231 |

## Appendix C. Canonical JSON and the feature-log wire format, version 1

Canonical JSON is used beyond the log: **plan records, proposals, per-step outcomes and receipts**
([Operations §6](../spec/pkf-0.18-operations.md)), collaborative publication records among them (§12.6), are canonical
JSON records, and their uids are computed by the rule below. The rest of the appendix is the wire format of the feature
log that folder replication carries ([Replication §2](../spec/pkf-0.18-replication.md)). It carries only what files cannot carry
safely, never note bytes; identity resolutions are also files, and tombstones are ordinary files under `plainkeep/identity/`
([Records §11](../spec/pkf-0.18-records.md)) and proposals are files under `plainkeep/proposals/`. Collaborative
documents never travel in the feature log.

| Item | Rule |
|---|---|
| Canonical JSON | RFC 8785 (the JSON Canonicalization Scheme): UTF-8, no insignificant whitespace, object members sorted by their UTF-16 code units, numbers in the ECMAScript shortest form. PKF numbers in record values travel as strings, so no record value is passed through a binary float |
| Record uid | `<author>:<counter>:` + the first 16 hex characters of SHA-256 of the record's canonical bytes. For a log operation the author is the member; for a proposal it is the proposing member or, without replication, the proposing context |
| Proposal and outcome records | Defined by Operations §6 and written in canonical JSON. A proposal file is created once with no-replace and never rewritten. Per-step outcomes and the terminal decision name the proposal uid, the applying member and its `(generation, term)` |
| Operation | One JSON object in canonical form: vault id, store generation, context id, member, counter, kind, record id, parts, causal context (uids), depth. Its uid follows the record-uid rule |
| Operation kinds | `join`, `retire`, `role`, `contest`, `resolve`, `delete`, `request`, `revoke`, `save`; their meaning is [Replication §2](../spec/pkf-0.18-replication.md)'s. This appendix fixes only their bytes |
| Save evidence | A `save` operation's parts are the `pkf_save` record of [Replication §3](../spec/pkf-0.18-replication.md) (path, `loaded` and `saved` raw hashes, editor, time). It is evidence, not state: excluded from checkpoints and prunable 7 days after it was written, without custody |
| Carrier identity hold | A `contest` operation names the contested record id. Its parts include the paths, ids and exact raw hashes of the observed readable candidates. A peer holds the id on receipt. An unavailable placeholder alone supplies no identity evidence |
| Carrier identity resolution | The resolution itself is a file under `plainkeep/identity/resolutions/`, created once with no-replace, naming the contested id, the keeper path and each candidate's path with its before and after ids and raw hashes. A `resolve` operation references that file by path and raw hash; its causal context names the holds and competing resolutions it addresses. A receiver applies the operation only once it holds the file with that hash, rechecks it against all named readable postimages, and never makes the checked Markdown changes on the resolving writer's behalf |
| External-id tombstones | Files under `plainkeep/identity/tombstones/`, created once with no-replace; no log operation is needed, because they travel as entries |
| Role and term | A member-record operation that moves the applying-member role names the successor, the next term and the exact accepted frontier (the last outcome uid). Receivers refuse an outcome whose term is older than the current one, and an outcome under the current term beyond a retired member's frontier; both are kept as evidence |
| Segment name | `<counter-start>-<counter-end>-<hash8>.pkj`, in `plainkeep/log/<member-id>/` |
| Segment body | JSON lines, one operation each, at most 1 MiB per operation and 8 MiB per segment, then a trailer `{"count", "sha256", "prev"}` where `prev` is the SHA-256 of the member's previous segment |
| Writing | As `<name>.part`: written, fsynced, renamed, and **its directory fsynced** before the segment counts as published and its outbox entries are marked. A host that cannot sync a directory, or a FAT32 or exFAT volume, writes the segment but does not call it durable. A reader ignores `.part` files and any segment whose trailer or name hash fails, and never stops on one; recovery deletes such a file and republishes it from the outbox under the same name. Without the directory sync, acknowledged segments were missing after simulated power cuts in 79 of 111 (ext4), 34 of 50 (XFS) and 93 of 124 (btrfs) states; with it, in none of 401 (W32) |
| Counters | Contiguous per member, starting at 1; a gap is requested from peers; two different operations for one counter are a fork. A machine-local marker outside the vault records the last counter used, so a restored device state is caught before it reuses one (§3.5) |
| Checkpoint | A manifest (hash, coverage as counter ranges per member, chunk list) and chunks of at most 4 MB decoded, each a list of current feature state: membership, the applying-member role, term and frontier, module requests and revocations, identity holds with references to their resolution files, delete confirmations, and the uids of pending and terminal proposals. `save` operations are never checkpointed |
| Acknowledgement | `plainkeep/log/<member-id>/ack.json`: per member, the highest contiguous counter received, and the checkpoint hashes this member holds in custody |
