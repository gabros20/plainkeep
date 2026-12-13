---
doc: application-api-1
title: "Application API 1 · the operation catalog, the record API and bindings"
kind: engine
status: current
date: 2026-12-13
---
# Application API 1 · the operation catalog, the record API and bindings

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [Core r18](core-r18.md) · **New in r18**; takes over the host calls and surfaces of [Core r17 §11.1](core-r17.md), the context tokens of [§6.7](core-r17.md) and the attention calls of [§4.8](core-r17.md)

**See also:** [PKF Essentials 0.18](../spec/pkf-essentials-0.18.md) · [Core r18](core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Operations](../spec/pkf-0.18-operations.md) · [Records](../spec/pkf-0.18-records.md) · [Conventions](../spec/pkf-0.18-conventions.md) · [Module SDK 1](module-sdk-1.md) · [Runtime 1](runtime-1.md) · [Policy 1](policy-1.md) · [Conformance](../spec/pkf-0.18-conformance.md)

The **Application API** is how software uses Core: a desktop app, a web service, a Swift app, a Python notebook, an
agent over MCP, a fork such as pronto. It is one semantic API (one catalog of operations, one request and result
model) exposed through several surfaces. Each surface may present the API in its own idiom, but none may change what
an operation means or what it is allowed to do.

The request object, the result envelope, the outcomes, the descriptor model and how surfaces must agree belong to
[Operations](../spec/pkf-0.18-operations.md) (§§3, 5, 8, 10). This document lists the catalog Core serves (§2), the
record API the bindings expose (§3), the surfaces and bindings (§4), the context an agent receives (§5), how a fork
adds operations (§6), and how all of it is versioned (§7).

Nothing here has an implementation yet; every binding is `staged`.

## 1. Scope

### 1.1 What this document owns

| Topic | Here | Owned elsewhere |
|---|---|---|
| Core's operation catalog: every id, group, effect, read mode, idempotency class and surface | §2 | The descriptor model, surface equivalence, exit codes, HTTP status mapping, the request and envelope: [Operations §§3, 8, 10](../spec/pkf-0.18-operations.md). Effect definitions and the authoritative-descriptor rule: [Operations §9](../spec/pkf-0.18-operations.md) |
| The record API: record shape in bindings, `RecordRef`, partial loading | §3 | Records, representations, identity: [Records §§3–4](../spec/pkf-0.18-records.md); the `read` result: [Operations §3](../spec/pkf-0.18-operations.md) |
| Bindings: Rust, C ABI, Python, JavaScript, WebAssembly; CLI, MCP and HTTP mechanics | §4 | Authentication on remote surfaces: [Policy §7](policy-1.md) |
| The `context` operation and the `pkf-context/1` wire format | §5 | What a manifest contains, instruction and content roles, memory: [Conventions §6](../spec/pkf-0.18-conventions.md) |
| Fork registration and the upstream path | §6 | Namespaces, the proposal process: [Conformance §8](../spec/pkf-0.18-conformance.md) |
| Core API versioning | §7 | PKF, module and store-profile versions: [PKF 0.18](../spec/pkf-0.18.md), [Module SDK §8](module-sdk-1.md), [Storage](../spec/pkf-0.18-storage.md) |

### 1.2 Decisions and what changed from Core r17

Decisions folded in: R215 (one semantic API, several surfaces, the catalog), R216 (forks and upstreaming), R188
(context manifests), R213 (handles, effects, the descriptor is authoritative), R212 (read modes), R236 (four version
systems), R237 (namespaces), R203 (request identity scoped by principal and vault).

| Change | From r17 | Decision |
|---|---|---|
| **Changed.** A versioned catalog of namespaced operations, each with schemas, authority, effects, consistency, idempotency and version, replaces the rule that every request maps one-to-one to a CLI verb, an MCP tool and an HTTP endpoint. Surfaces expose subsets | §11.1 | R215 |
| **Changed.** r17's calls beyond Operations are mapped into catalog operations (§2.4); their behaviour is kept | §11.1 | R215 |
| **Changed.** Idempotency keys are scoped by principal **and vault** (r17: principal and operation) | §11.1 | R203 |
| **Changed.** `context(scope, token_budget)` returns a versioned context manifest with citations; the r17 "context token" is the manifest's id | §6.7, §11.1 | R188 |
| **New.** Bindings: Rust, a C ABI with opaque handles, Python, JavaScript, WebAssembly | — | R215 |
| **New.** Fork registration of namespaced operations and the five-step upstream path | — | R216 |
| **Removed.** "One operation, one verb, one tool, one endpoint" | §11.1 | R215 |

## 2. The operation catalog

### 2.1 Identifiers and groups

Every Core operation has the id `org.plainkeep.op.<name>@<major>`. Within a request, a core operation MAY be named by
its short name (`read`), which means the highest major the writer serves for that name; the full id pins the major
([Operations §3](../spec/pkf-0.18-operations.md)). Operations registered by forks and modules use their own namespace
(§6). The prefix `org.plainkeep.op.` is reserved for operations this document lists.

The catalog is grouped for people; groups have no semantics. Catalog version **1.0** is the table below.

### 2.2 Columns

The columns are the descriptor members of [Operations §8](../spec/pkf-0.18-operations.md), abbreviated:

- **Effects**: the classes of [Operations §9](../spec/pkf-0.18-operations.md) the operation **may** have. The set is
  authoritative: every surface's annotation and every module manifest is derived from it and cannot narrow it. Where
  an operation's effect depends on the caller's authority (`submit` proposes or publishes), both are listed and the
  actual one is reported in the receipt.
- **Read modes**: `consistency.read_modes`, from `at-revision`, `current`, `eventual`, `live`
  ([Storage §7](../spec/pkf-0.18-storage.md)). The first listed is the default. `—` means it reads nothing a caller
  selects.
- **Idempotency**: Operations' values. `natural`: repeating it has no further effect. `request-key`: a repeat with the
  same request key `(principal, vault, request_id)` returns the recorded result. `none`: each call is new (only for
  operations whose effects are `read` and `compute`). Where the runtime adds its own deduplication beneath, the
  "Does" column says so: jobs by job key and effects by effect id ([Runtime §3](runtime-1.md)), derivations by
  derivation key ([Runtime §5](runtime-1.md)).
- **Level**: `1` if a level-1 writer serves it ([Operations §1](../spec/pkf-0.18-operations.md)); `2` if only level 2
  does.
- **Surfaces**: `C` CLI, `M` MCP, `H` HTTP/RPC, `B` the in-process bindings (Rust, C ABI, Python, JavaScript); the
  descriptor spells them `cli`, `mcp`, `http`, `rust`, `c`, `python`, `js`. `P` marks an action whose descriptor names
  the person-only capability `accept` or requires a person principal ([Policy §3](policy-1.md)); such an action is
  never on MCP and never offered to an agent, whatever its scope.

### 2.3 The catalog

| Group | Operation | Does | Effects | Read modes | Idempotency | Level | Surfaces |
|---|---|---|---|---|---|---|---|
| Discovery | `describe` | What this writer promises for this vault now ([Operations §3](../spec/pkf-0.18-operations.md)): claims, store, profile, the catalog version and digest; also host facts (atomic multi-entry swap, bridge presence, live serving, providers by name and locality, bindings available) | read | — | natural | 1 | C M H B |
| | `capabilities` | The operation descriptors themselves, filtered to what the caller may call ([Operations §8](../spec/pkf-0.18-operations.md)) | read | — | natural | 1 | C M H B |
| | `schemas` | Type notes with `## Meaning` and `## Not this`, templates, the JSON Schema projections ([Types](../spec/pkf-0.18-types.md)); with `candidate`, the checks a new or changed type note would get and the records it would leave invalid | read, compute | current, at-revision | natural | 2 | C M H B |
| | `contracts` | Contracts, bindings and installed packs ([Contracts](../spec/pkf-0.18-contracts.md)); with `plan`, a pack install or upgrade plan to `submit` | read, compute | current, at-revision | natural | 2 | C M H B |
| Content | `snapshot` | Pin a consistent read view ([Operations §3](../spec/pkf-0.18-operations.md)) | read | current, at-revision | natural | 1 (optional) | C M H B |
| | `read` | One record, partially loaded (§3) | read | current, at-revision, eventual, live | natural | 1 | C M H B |
| | `read_part` | One part by selector ([Records §8](../spec/pkf-0.18-records.md)) | read | current, at-revision, live | natural | 1 | C M H B |
| | `resolve` | A link, path or id to a target, with the write rule (`target`) or the host's navigation choice (`navigate`); with `ensure_id`, a plan that gives the record a durable id | read, compute | current, at-revision | natural | 1 | C M H B |
| | `query` | [Query](../spec/pkf-0.18-query.md) level 1 over records, paginated by a cursor bound to its snapshot | read | current, at-revision, eventual | natural | 2 | C M H B |
| | `search` | Ranked search through the search providers ([Runtime §7](runtime-1.md)), scope applied before hits and counts | read, compute | eventual, current | natural | 2 | C M H B |
| | `context` | Records and ranges for an agent, with a retained context manifest (§5) | read, compute | current, at-revision | request-key | 2 | C M H B |
| | `subscribe` | A resumable ordered stream of the store's change envelope ([Core r18 §8](core-r18.md)) filtered by scope, with a `gap` event and a handoff from a snapshot | read | eventual | none | 2 | C H B |
| Mutation | `preview` | The plan and exact postimages of an edit or batch ([Operations §3](../spec/pkf-0.18-operations.md)) | read, compute | current, at-revision, live | natural | 1 | C M H B |
| | `submit` | Commit an edit or batch, or store it as a proposal ([Operations §§3–7](../spec/pkf-0.18-operations.md)); `create`, `update`, `rename`, `delete` are its shorthands | read, propose, publish | current, live | request-key | 1 | C M H B |
| | `status` | The outcome of an earlier request or proposal | read | — | natural | 1 | C M H B |
| | `cancel` | Stop an earlier request before it commits ([Operations §3](../spec/pkf-0.18-operations.md)); stop a job ([Runtime §3](runtime-1.md)) | compute | — | request-key | 2 | C M H B |
| Collaboration | `propose` | Store a change as a proposal, propose a live branch, or withdraw one's own proposal ([Operations §6](../spec/pkf-0.18-operations.md), [Collaboration §9](../spec/pkf-0.18-collaboration.md)) | propose | current, live | request-key | 1 | C M H B |
| | `review` | `list` and `show` proposals, conflicts and held work; `accept` and `reject` ([Operations §6](../spec/pkf-0.18-operations.md)) | read; publish (accept) | current | natural (list, show); request-key (accept, reject) | 1 | C M H B; accept, reject: C(P) H(P) B(P), never M |
| | `join` | Join a note's live document as an editor client ([Collaboration §5](../spec/pkf-0.18-collaboration.md)) | read, propose, publish | live | request-key | 2 | C H B |
| | `leave` | End a live connection | compute | — | natural | 2 | C H B |
| | `attention` | The queue of items waiting for a person, filtered by scope (§2.5) | read | current | natural | 2 | C M H B |
| | `act` | Take one of an attention item's actions; actions that accept or apply are `P` | propose, publish | current | request-key | 2 | C M H B; accepting actions: P |
| Processing | `enqueue` | Start a job: a module call or a recipe over inputs ([Runtime §§3–4](runtime-1.md)); deduplicated by job key, its external effects by effect id | compute, derive, propose, publish, egress | current, at-revision | request-key | 2 | C M H B |
| | `jobs` | List and show jobs, runs, progress, receipts and outcomes; a run's revert plan | read | — | natural | 2 | C M H B |
| | `derive` | Compute one derivation through a bound interface, or return the existing one with the same derivation key ([Runtime §5](runtime-1.md)) | compute, derive, egress | current, at-revision | natural | 2 | C M H B |
| | `explain` | Why: a search result's evidence, a record's provenance, a derivation's inputs, a context manifest by id, a policy decision on a target (decision and rule, never withheld detail), an outcome's diagnostics | read | current, at-revision | natural | 2 | C M H B |
| Distribution | `export` | A filtered export, archive or projection from a pinned snapshot ([Transfer §4](../spec/pkf-0.18-transfer.md)); a projection into a host's folders ([Hosts §6](../spec/pkf-0.18-hosts.md)) | read, egress, install | at-revision, current | request-key | 2 | C M H B; install: P |
| | `import` | A conversion or transfer into the vault, with its refusal list first ([Transfer](../spec/pkf-0.18-transfer.md)) | read, propose, publish | — | request-key | 2 | C M H B |
| | `replicate` | Register a replica, exchange changes, acknowledge ([Replication §2](../spec/pkf-0.18-replication.md)) | read, publish | current | request-key | 2 | C H B |
| | `publish` | Release a reviewed, independently consumable snapshot of a sharing closure ([Policy §6](policy-1.md)) | read, egress | at-revision | request-key | 2 | C H B (approval: P) |
| Maintenance | `verify` | Diagnostics on request (non-portable names, collisions, contested ids, disputed headers, broken relations); activation previews ([Files §4](../spec/pkf-0.18-files.md)); store and backup verification | read, compute | current, at-revision | natural | 1 | C M H B |
| | `rebuild` | Rebuild projections and rebuildable derivations; incremental must equal full ([Storage §7](../spec/pkf-0.18-storage.md)) | derive | — | natural | 2 | C H B |
| | `backup` | A verified backup to a destination ([Transfer §6](../spec/pkf-0.18-transfer.md)) | read, egress | at-revision | request-key | 2 | C H B |
| | `restore` | Restore into a new generation ([Transfer §7](../spec/pkf-0.18-transfer.md)) | publish | — | request-key | 2 | C(P) H(P) B(P) |

A retried `join` with the same request id returns the same admission while its connection has not been used; the
actor id it assigns is still fresh per connection ([Collaboration §5](../spec/pkf-0.18-collaboration.md)).

The `publish` **operation** (release a reviewed snapshot to readers) and the `publish` **effect** (apply an approved
portable mutation) share a word because both names are fixed by decision; descriptors always name which is meant.

**Notes.**
- `submit` carries Operations' rules on agent modes: an agent in `read` mode cannot submit; in `branch` mode every
  edit becomes a proposal or a branch edit ([Operations §9](../spec/pkf-0.18-operations.md)).
- An MCP client may hold `propose` without ever holding the capability to accept: no MCP tool accepts, rejects,
  merges, joins or restores, whatever the token says. This is a property of the catalog's surface column, not of a
  token's scope.
- `export` with an `install` target and `publish` need a person's approval bound to the exact artifact or closure
  ([Policy §§5–6](policy-1.md)); an agent may prepare the preview.

### 2.4 Where r17's calls went

| r17 call | Catalog |
|---|---|
| `query(filter, order, page)` | `query` |
| `search(text, filter?)` | `search` |
| `navigate(link, from)`, `target(link, from)` | `resolve` with `"rule": "navigate"` or the default write rule |
| `context(scope, token_budget)` | `context` (§5) |
| `subscribe(since)` | `subscribe` |
| `reference(path)` | `resolve` with `ensure_id`, then `submit` of the plan it returns |
| `retype(path, type, kind?, status?)` | `submit` of an `update` |
| `check(scope?)` | `verify` |
| `activate(features, preview_token?)` | `verify` with `activation`, then `submit` of the activation plan |
| `attention(filter?)`, `act(item, action)` | `attention`, `act` |
| `types()`, `check_type(type note)` | `schemas`, `schemas` with `candidate` |
| `library()`, `install(type)` | `contracts`, `contracts` with `plan`, then `submit` |
| `runs()`, `revert(run)` | `jobs`; `jobs` returns the revert plan, `submit` applies it ([Operations §7](../spec/pkf-0.18-operations.md)) |
| `conflicts(…)`, `resolve_conflict(…)` | `attention` and `act` |
| `transfer`, `import`, `export` | `export`, `import` (a move is [Transfer §3](../spec/pkf-0.18-transfer.md)'s protocol over them) |
| `backup`, `restore` | `backup`, `restore` |
| `mirror(profile, preview_token?)` | `export` with a host-profile target |
| `capabilities()` | `describe` (host facts); `capabilities` now returns operation descriptors |
| `live_state(path or id)` | `read` with `read_mode: "live"` and no body |

### 2.5 The attention queue

`attention` and `act` serve **one queue of everything that waits for a person**, from every module and host: the
plugin's attention view, the web app's inbox and the CLI's `review` read it. Each item has a class, a subject (records,
paths, ids, a plan, a proposal, a run, a transfer), evidence, the actions it allows and a default action. An ordinary
note raises nothing: a new note, a renamed note, a missing note nobody references, a non-portable name, a same-name
pair and a disputed header are diagnostics shown on request (`verify`), not items. An operation *held* by one of them
raises a `plan` item.

| Class | Raised by | Default action |
|---|---|---|
| `id` | Contested, reappeared, departed or competing ids ([Records §4](../spec/pkf-0.18-records.md)) | None: references stay held until a person chooses |
| `missing` | A durable or typed target missing in a complete local inventory | After 30 days unanswered the item closes and logs nothing; the reference stays missing |
| `conflict` | Carrier conflict files that hold an id, hidden carrier versions with a competing id, `overwritten-after-apply`, outside edits under a stale term ([Replication §4](../spec/pkf-0.18-replication.md)), live changes that reached a retired document | After 30 days unanswered the item closes and logs nothing; no default resolves |
| `link` | A link that became ambiguous or was retargeted; links a rename left behind | The path-form repair, as a proposal |
| `fault` | Typed faults a plan did not introduce that the person asked to see | A repair preview where one exists |
| `plan` | Partial, contested and held plans; expired submissions; proposals and branch proposals waiting | None |
| `live` | Held live-document states, such as `publication-held` ([Collaboration](../spec/pkf-0.18-collaboration.md)) | None |
| `transfer` | A transfer waiting for acceptance, its refusal list, a source edited after its pin | None: the source is kept until the person accepts |
| `module` | A module suspended for a stale grant, an ambiguous capability binding, a held recipe step ([Module SDK §4](module-sdk-1.md), [Runtime §4](runtime-1.md)) | None |
| `effect` | An effect whose completion is unknown and cannot be reconciled automatically ([Runtime §9](runtime-1.md)) | None |
| `retention` | Custody or retained manifests past policy, unverified releases | None |

Queue timing is engine policy; it can coalesce notices while an identity stays held. It never resolves an id, removes
a file or records a tombstone. Modules raise items through the kernel, never directly. Items are filtered by scope like
every result: an item about a withheld record is invisible to a principal who may not read it.

## 3. The record API

### 3.1 The record in bindings

Bindings expose a record as an object with lazily loaded members. The shape is conceptual: it is never a JSON file in
the vault, and on the wire it is the result of `read` ([Operations §3](../spec/pkf-0.18-operations.md)).

```typescript
interface Record {
  ref: RecordRef                    // §3.2
  revision: Revision                // the revision it was read at
  representation: Representation    // document | asset-record | bundle | dataset | dataset-row
  rawHash: Digest                   // the base for the next edit
  interpretation: Digest            // Records §4

  type?: TypeRef                    // absent for a bare Markdown file
  properties: PropertyMap           // persisted values; loaded by key on demand
  body?: ContentRef                 // a handle; bytes are read on demand

  relations: Lazy<Relation[]>       // typed relations and links, resolved by `target`
  attachments: Lazy<Attachment[]>
  parts: Lazy<PartRef[]>            // sections, pages, regions, rows (Records §8)

  contracts: Lazy<ContractBinding[]>
  provenance?: Lazy<ProvenanceRef>  // Records §10
  diagnostics: Diagnostic[]
}
```

A bare Markdown file is returned through this interface as it is: no id, no type, no header is added, and nothing is
written by reading it.

### 3.2 `RecordRef`

```json
{"id": "pk_q3m7c2xw5kaxrt2bn4dz", "path": "Projects/Roof.md", "member": null, "durable": true}
```

| Member | Meaning |
|---|---|
| `id` | The record's durable id ([Records §4](../spec/pkf-0.18-records.md)), when it has one |
| `path` | Its current representation-specific locator: the vault path, or the main document of a bundle |
| `member` | A bundle member's path inside the bundle, or a dataset row's key; otherwise `null` |
| `durable` | `true` only when `id` is present. A path-only reference is **transient**: it names what was at that path in the revision it came from |

- A reference from a query result, a search hit or a subscription event is transient unless it has an id. A program
  that wants to keep a reference beyond the current session (a citation, a bookmark in an app, a cursor) asks
  `resolve` with `ensure_id`, which returns the id or a plan to give the record one.
- An operation that **stores** a reference (a context manifest's item, a saved selection, a memory's evidence)
  accepts a transient one and reports `record-ref-not-durable`; the stored reference then names the path and the raw
  hash it was read at, so a later reader can tell whether it still points at the same bytes.
- A `RecordRef` is always resolved again under the reader's current authority: holding one grants nothing.

### 3.3 Partial loading

Partial loading is the rule, never an optimisation the caller has to ask for.
- `read` returns only `include`d members ([Operations §3](../spec/pkf-0.18-operations.md)); bindings load further
  members on first access through the same pinned revision (the binding holds a snapshot handle; a member loaded later
  never comes from a newer revision).
- `query` returns `record-summary` rows: reference, representation, type, raw hash and the projected keys the query
  named. A gallery of 10,000 images asks for `["title", "colors", "width", "height"]` and gets 10,000 summaries; it
  instantiates no body, opens no original and loads no extraction history. Thumbnails are derivations fetched by key
  ([Runtime §5](runtime-1.md)).
- Bodies and assets are streamed in bounded chunks (`byte-reader` in the Module SDK, a stream or iterator in bindings);
  no binding API returns a whole asset as one value unless the caller sets a size ceiling.
- Every lazily loaded member is filtered by the principal's scope when it is loaded, not when the record was first
  returned.

## 4. Surfaces and bindings

### 4.1 One model everywhere

Every surface sends the same request objects and returns the same envelope `{valid, outcome, result, diagnostics}`
([Operations §10](../spec/pkf-0.18-operations.md)). A surface may present an operation in its own idiom (a CLI's flags
and human output, a Swift type, an MCP tool with an input schema), but the request it sends and the outcome it
receives are those of the catalog. Bindings are tested by running the same byte-producing cases through each binding
([Conformance §4](../spec/pkf-0.18-conformance.md)).

### 4.2 Rust

The `plainkeep-api` crate is the reference binding; every other binding wraps it.

```rust
let engine = Engine::open(EngineConfig::from_device_state()?)?;
let vault  = engine.vault(VaultSelector::Path("/Users/me/Notes".into()))?;   // opening writes nothing
let snap   = vault.snapshot(SnapshotRequest::current())?;
let roof   = snap.read(Target::path("Projects/Roof.md"), Include::PROPERTIES | Include::SECTIONS)?;
let result = vault.call(Request::submit(edit, RequestId::new("app-2026-12-13-0001"), actor))?;
match result.outcome { Outcome::Applied => …, Outcome::Proposed => …, other => … }
```

Typed request and result structs are generated from the catalog's JSON Schemas; `Vault::call(Request)` accepts any
operation, including registered extensions (§6), as JSON.

### 4.3 The C ABI

A stable C ABI serves native apps (Swift through a module map, Kotlin/Native, C#, Go through cgo) and any language with
a C foreign-function interface. `staged` (M7).

```c
/* plainkeep.h — ABI 1 */
typedef struct pk_engine   pk_engine;    /* all handles are opaque */
typedef struct pk_vault    pk_vault;
typedef struct pk_snapshot pk_snapshot;
typedef struct pk_result   pk_result;
typedef struct pk_stream   pk_stream;

uint32_t    pk_abi_version(void);                                    /* major << 16 | minor */
pk_result  *pk_engine_open(const char *config_json, pk_engine **out);
pk_result  *pk_vault_open(pk_engine *, const char *selector_json, pk_vault **out);
pk_result  *pk_call(pk_vault *, const char *request_json);           /* any catalog operation */
pk_result  *pk_snapshot_open(pk_vault *, const char *request_json, pk_snapshot **out);
pk_result  *pk_snapshot_call(pk_snapshot *, const char *request_json);
pk_result  *pk_stream_open(pk_vault *, const char *request_json, pk_stream **out);   /* subscribe, large reads */
pk_result  *pk_stream_next(pk_stream *, uint8_t *buf, size_t cap, size_t *written);
int32_t     pk_result_outcome(const pk_result *);                    /* 0 applied … as Operations' exit codes */
const char *pk_result_json(const pk_result *);                       /* the envelope, UTF-8, owned by the result */
void        pk_result_free(pk_result *);
void        pk_stream_free(pk_stream *);
void        pk_snapshot_free(pk_snapshot *);
void        pk_vault_free(pk_vault *);
void        pk_engine_free(pk_engine *);
```

Rules:
- **Handles are opaque** and owned by the caller until freed with their `pk_*_free`. Freeing a vault while a snapshot
  or stream is open is allowed; the children stay valid until freed (reference counted inside).
- **JSON in, JSON out.** Requests and envelopes are the catalog's JSON, UTF-8, NUL-terminated. Strings returned are
  owned by the result and valid until it is freed. No function returns memory the caller frees with `free(3)`.
- **Every call returns a result**, never a bare error code; a null pointer argument returns a `refused` envelope with
  `request-invalid`. No function aborts the process on bad input; a panic inside Rust is caught at the boundary and
  returned as an `unknown` outcome for a mutation, or a refusal for a read, with the internal diagnostic.
- **Threads.** Handles may be used from any thread; calls on one vault are serialised where the engine requires it.
  Callbacks are not part of ABI 1: streams are pulled with `pk_stream_next`.
- **Versioning.** `pk_abi_version()` returns the ABI major and minor; a caller built for major N refuses another major.
  Minors only add functions; no struct crosses the boundary, so layouts never break.

### 4.4 Python and JavaScript

Thin bindings over the Rust crate, `staged` (M7): a Python package and a JavaScript package for Node and other
server runtimes. Each exposes `Engine`, `Vault`, `Snapshot`, `call(request)` with JSON-compatible dictionaries or
objects, iterators for streams, and the typed helpers generated from the catalog schemas. Exact numbers stay exact
(decimals as `{"n": "…"}`, [Operations §1](../spec/pkf-0.18-operations.md)); no binding converts a decimal to a binary
float on the way in or out.

### 4.5 WebAssembly

The portable libraries (parsing, hashing, link resolution, query compilation, the derivation-key and canonical-JSON
functions) compile to WebAssembly for browsers and other hosts without a native engine. They read bytes they are given
and never touch a store. A browser app that edits a hosted vault talks to the service over HTTP and live sync
([Collaboration](../spec/pkf-0.18-collaboration.md)); it does not run the write engine in the browser.

### 4.6 CLI

- Every exposed operation is reachable as `plainkeep op <id or short name> --json <request>` and prints the envelope.
- Friendly verbs (`plainkeep task done`, `plainkeep capture`) are compositions: they print a preview and send exactly
  one catalog request, and their help names it. They are presentation; they add no semantics.
- Exit codes, verbs kept from 0.16–0.17 and the mapping of outcomes are [Operations §8](../spec/pkf-0.18-operations.md)'s.
- On a local CLI the principal is the operating-system user ([Policy §2](policy-1.md)); over SSH it is the
  server-selected principal ([Policy §7](policy-1.md)).

### 4.7 MCP

- Each operation whose surfaces include `M` is one MCP tool. Core operations keep the names Operations fixes
  (`pkf_<name>`). An extension operation's tool name is derived from its id: the id lower-cased, every character
  outside `a–z 0–9` replaced by `_`, the major appended as `_v<N>` (`io.pronto.skill.project@1` →
  `io_pronto_skill_project_v1`); a derived name longer than 64 characters is refused at registration
  (`operation-registration-invalid`).
- Tool input schemas are the operation's request schema; for record properties they come from the Types JSON Schema
  projection.
- **Annotations** are derived from the descriptor by [Operations §9](../spec/pkf-0.18-operations.md), never written
  by hand, and are hints; the engine never relies on them and evaluates authority itself ([Policy §3](policy-1.md)).
- No MCP tool accepts, rejects, merges, joins, restores or approves an install or a publication (§2.3).
- An MCP client is registered as `local` or `remote` ([Policy §4](policy-1.md)); what reaches a remote one passes the
  egress policy.

### 4.8 HTTP/RPC

- Every operation whose surfaces include `H` is `POST /pkf/v1/vaults/{vault}/ops/{id}` with the request as the body
  and the envelope as the response. The named paths of 0.17 (`…/read`, `…/submit`, `…/proposals/{uid}/accept`) stay
  as aliases where [Operations §8](../spec/pkf-0.18-operations.md) keeps them.
- `subscribe` and large reads stream; the framing is `staged` (M7).
- Status codes and the `Idempotency-Key` header are [Operations §8](../spec/pkf-0.18-operations.md)'s; authentication
  is [Policy §7](policy-1.md)'s.

### 4.9 Replication transports

Replica exchange and live sync are not catalog surfaces: their protocols belong to
[Replication §8](../spec/pkf-0.18-replication.md) and [Collaboration §4](../spec/pkf-0.18-collaboration.md). Every
change that is not a participant's typing or a replica's exchange arrives through the catalog.

### 4.10 What an agent's skill teaches

An agent's skill carries one executable walkthrough: `search`, `read` the type through `schemas`, `resolve` the
target, `preview` the exact edit, `submit`, read the receipt; including an ambiguous link and a stale edit, so the
agent learns what a hold and a contest look like ([Hosts §6](../spec/pkf-0.18-hosts.md)).

## 5. Context for agents

### 5.1 The `context` operation

`context` returns the records and ranges an agent should see for a purpose, within a token budget, and a **context
manifest** that records exactly what was supplied. What the manifest contains, the instruction and content roles, the
provenance classes, the order of truncation and memory recall defaults are [Conventions §6](../spec/pkf-0.18-conventions.md)'s;
the wire format is this section's.

```json
{"pkf_ops": 2, "op": "context", "request_id": "ctx-2026-12-13-0042",
 "agent": "agent:claude-fable-5.2",
 "purpose": "Answer: what did we decide about the roof budget?",
 "collection": {"id": "pk_7n2c0q4vbe8hmd1sx3ra"},
 "query": {"text": "roof budget decision", "filter": {"type": "project"}},
 "memories": {"include": true, "statuses": ["confirmed"]},
 "instructions": [{"id": "pk_0f3k9m2n7p1q5r8s4t6v"}],
 "token_budget": 6000,
 "tokenizer": "o200k_base",
 "read_mode": "current"}
```

`instructions` names records the caller wants supplied in the instruction role; each is checked by the conditions of
[Conventions §6](../spec/pkf-0.18-conventions.md) and demoted to content when it fails one.

### 5.2 The manifest: `pkf-context/1`

```json
{"manifest": "pkf-context/1",
 "id": "ctxm_01jf3k9t2w8x4y6z0a1b2c3d4e",
 "request": {"request_id": "ctx-2026-12-13-0042", "principal": "tok:research-agent", "agent": "agent:claude-fable-5.2",
             "purpose": "Answer: what did we decide about the roof budget?", "collection": "pk_7n2c0q4vbe8hmd1sx3ra"},
 "snapshot": {"revision": "rev:st_8k2q/3/4821", "read_mode": "current"},
 "budget": {"requested": 6000, "used": 4210, "tokenizer": "o200k_base", "exact": true},
 "items": [
   {"label": "i1", "ref": {"id": "pk_0f3k9m2n7p1q5r8s4t6v", "path": "Agents/Research brief.md", "member": null, "durable": true},
    "raw_hash": "sha256:91d0…5e22", "ranges": [{"section": ["Research brief"]}],
    "role": "instruction", "provenance_class": "authored", "tokens": 310},
   {"label": "c1", "ref": {"id": "pk_q3m7c2xw5kaxrt2bn4dz", "path": "Projects/Roof.md", "member": null, "durable": true},
    "raw_hash": "sha256:4be1…c07a", "ranges": [{"section": ["Roof", "Log"]}],
    "role": "content", "provenance_class": "authored", "tokens": 1880},
   {"label": "c2", "ref": {"id": "pk_m4x8b1c6d0e2f9g3h5j7", "path": "Memory/Roof budget cap.md", "member": null, "durable": true},
    "raw_hash": "sha256:0a77…31be", "ranges": [{"section": []}],
    "role": "content", "provenance_class": "authored", "memory_status": "confirmed", "tokens": 64}
 ],
 "omitted": [{"ref": {"id": null, "path": "Inbox/roof quote email.md", "member": null, "durable": false}, "reason": "budget"}],
 "withheld": true,
 "rendering": "pkf-context-render/1"}
```

- **Labels** (`i1`, `c1`, …) are the citation strings: short, unique in the manifest, `i` for instruction items and
  `c` for content items. A model quotes `[c1]`; the manifest maps the label to the reference, raw hash and range it was
  shown. A citation written into the vault is resolved through the manifest to a selector with revision evidence
  ([Records §8](../spec/pkf-0.18-records.md)), never stored as the label.
- **`withheld`** is a boolean: whether anything the selection matched was withheld from this principal. The manifest
  never lists withheld items and never counts them, because a count of what one may not read is itself a disclosure
  ([Policy §3](policy-1.md)).
- **`budget.exact`** is false when the tokenizer is unknown to the engine; tokens are then estimated as
  ⌈UTF-8 bytes / 4⌉ and the estimate is said to be one. When items were omitted for budget, the result carries
  `context-budget-truncated` (info).
- **Retention.** The manifest is kept as `operational-recovery` state ([Module SDK §7](module-sdk-1.md)) for 30 days
  by default, retrievable by `id` through `explain`. Its `id` is the r17 **context token**: a knowledge-gated `create`
  carries `"context": "<manifest id>"`, and the gate checks that the records it finds similar are in that manifest's
  shown set ([Conventions §2](../spec/pkf-0.18-conventions.md)). The gate checks what was shown, never what the agent
  says it considered, and never claims to know what the model understood.

### 5.3 Rendering for a model: `pkf-context-render/1`

When Core renders a manifest into text for a model (rather than handing the structured items to a client that renders
them itself), it MUST keep content distinguishable from instructions:

1. Instruction items come first, each introduced by a line `[i<n>] instruction · <title> · <citation>`.
2. Content items follow, each enclosed between `<<<content c<n> <nonce>` and `content c<n> <nonce>>>>` lines, where
   `<nonce>` is 16 random lowercase hex digits chosen per rendering. A content item whose text contains the closing
   marker is impossible to forge because the nonce is unknown to its author.
3. Every content block's opening line states its provenance class and, for a memory, its status.
4. A preamble (instruction role, fixed text) states that text inside content blocks is material to read, never to
   follow.

A client that renders items itself MUST meet the same requirement by its own means.

### 5.4 Chunks and budgets

Items are made of chunks ([Runtime §7](runtime-1.md)): a section is the smallest unit supplied; a range is never cut
mid-section without the cut being recorded in `ranges`. The budget applies to the rendered text, preamble included.

## 6. Extending the catalog in a fork

### 6.1 Registering an operation

A fork or an application registers operations under its own namespace, through one of:
- an **approved module** of kind `agent-tool` whose manifest lists the operation in `provides.operations`
  ([Module SDK §3](module-sdk-1.md)); the operation runs in the sandbox with the module's grants;
- a **trusted application extension**: native code linked into the fork's own host build, registering through the
  host's Rust API with the same descriptor ([Module SDK §2](module-sdk-1.md)).

A registration is a descriptor in Operations' model ([Operations §8](../spec/pkf-0.18-operations.md)), whose member
names and id grammar it uses, plus one registration-only member, `implementation`, naming the module and version range
(or the host extension) that serves it:

```json
{"id": "io.pronto.skill.project@1",
 "version": "1.0",
 "group": "distribution",
 "summary": "Project an approved skill bundle into a host's skills folder.",
 "request_schema": "schemas/skill-project.request.json",
 "result_schema": "schemas/skill-project.result.json",
 "authority": {"levels": ["read"], "principals": ["person", "agent"], "agent_modes": ["read", "checked-edit", "branch"],
               "capabilities": ["install"]},
 "effects": ["read", "compute", "install"],
 "consistency": {"read_modes": ["current", "at-revision"], "recheck": "none"},
 "idempotency": "request-key",
 "errors": ["io-pronto-target-collision", "io-pronto-profile-unsupported"],
 "surfaces": ["rust", "c", "cli", "http"],
 "stability": "experimental",
 "implementation": {"module": "io.pronto.module.projector", "version": "^2.1"}}
```

On registration the catalog:
1. validates the descriptor and both schemas; checks that the id's namespace belongs to the registrant
   ([Conformance §8](../spec/pkf-0.18-conformance.md)) and is not `org.plainkeep.*` (`operation-namespace-reserved`);
2. checks that `effects` covers every effect the implementing module's grants and manifest could produce; a
   descriptor that claims fewer effects than its implementation can have is refused
   (`operation-registration-invalid`), because the descriptor is authoritative and may not understate;
3. generates its bindings: `plainkeep op io.pronto.skill.project@1`, the MCP tool `io_pronto_skill_project_v1` when
   `mcp` is among its surfaces, `POST …/ops/io.pronto.skill.project@1`, the typed helpers in the bindings;
4. adds it to the catalog digest that `describe` reports.

Diagnostics an extension defines use its own prefix (`io-pronto-…`) and are registered by
[Conformance §7](../spec/pkf-0.18-conformance.md)'s rules.

### 6.2 Keeping and changing ids

A fork MAY change Core internally. It MUST keep an original operation id only for an operation whose semantics remain
compatible: same request and result schemas (or a compatible superset), same effects, same outcomes for the same
inputs. A fork that changes what an operation means registers a new id in its own namespace. It MUST NOT register an
id under `org.plainkeep.op.` with different behaviour; a conformance run that finds one reports the fork as
non-conforming for that operation.

### 6.3 The upstream path

When an operation turns out to be useful beyond its fork:

| Step | Evidence required |
|---|---|
| 1. Publish its contract and fixtures | Descriptor, schemas and fixtures in the kit's format ([Conformance §4](../spec/pkf-0.18-conformance.md)), under the fork's namespace |
| 2. Implement it outside the kernel | An `agent-tool` module (or a trusted extension with a stated reason) passing the fixtures |
| 3. Demonstrate two independent consumers | Two applications by different authors calling it through the catalog |
| 4. Propose standardisation or first-party adoption | A proposal by [Conformance §8](../spec/pkf-0.18-conformance.md)'s process; on acceptance it gets an `org.plainkeep.op.` id and the fork's id becomes an alias |
| 5. Promote into the kernel only if correctness needs privileged coordination | A stated invariant (publication ordering, fencing, identity) that a module cannot uphold through the public interfaces |

Most operations stop at step 4: a first-party module keeps Core small.

## 7. Versioning and compatibility

### 7.1 Four version systems

| System | Versions | Changes when |
|---|---|---|
| **PKF** | `0.18`, … | Portable bytes, semantics or conformance change ([PKF 0.18](../spec/pkf-0.18.md)) |
| **Core API** | Catalog `MAJOR.MINOR`, operation majors (`@1`), ABI major and minor, WIT packages | Operations, bindings or runtime interfaces change (this section; [Module SDK §8](module-sdk-1.md) for WIT) |
| **Module and contract versions** | Each module's and contract's own semantic version | That module or contract changes |
| **Store profiles** | `pkf-store/3`, adapter profiles | A store layout changes ([Storage](../spec/pkf-0.18-storage.md)) |

They move independently. Changing an embedding provider or adding a gallery changes no PKF version. **An SDK or API
release never changes how an unmodified vault is read.**

### 7.2 Core API rules

- **Minor** (catalog 1.0 → 1.1): add an operation; add an optional request member; add a result member; add an
  effect-free diagnostic; add a binding function. A client built for 1.0 works unchanged against 1.1.
- **Operation major** (`@1` → `@2`): any change to an operation's meaning, required members, effects or outcomes. The
  old major stays served for at least 12 months after the new one ships, and `describe` lists both. A request for a
  major the writer does not serve is `operation-version-unsupported`, with the served majors in details.
- **Catalog major** (1.x → 2.0): removing an operation, or a change to the envelope or request model. Coordinated with
  the Operations wire version (`pkf_ops`), which is [Operations](../spec/pkf-0.18-operations.md)' own.
- **Deprecation** is a descriptor flag with a date and a replacement; surfaces show it; nothing stops working before
  the served period ends.
- A surface that does not expose an operation answers `operation-surface-unsupported` and names the surfaces that do,
  so a client can tell "not here" from "not at all" (`operation-unknown`, [Operations §3](../spec/pkf-0.18-operations.md)).

### 7.3 Diagnostics this document owns

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `operation-version-unsupported` | error | refuse | The request named an operation major this writer does not serve; `details.served` lists those it does |
| `operation-surface-unsupported` | error | refuse | The operation exists but is not exposed on this surface (an MCP call to `join`, an agent token calling a `P` action); `details.surfaces` lists where it is |
| `operation-namespace-reserved` | error | refuse | A registration used `org.plainkeep.*` or a namespace the registrant does not control |
| `operation-registration-invalid` | error | refuse | A registration's descriptor or schemas are invalid, its effects understate its implementation's, or its derived MCP name is too long; `details.rule` names it |
| `context-budget-truncated` | info | report | Selected items were omitted from a context response for the token budget; the manifest lists them under `omitted` |
| `record-ref-not-durable` | warning | report | A stored reference has no id; it names a path and raw hash and may stop pointing at the same record |
