---
doc: core-r3
title: "Core r3 · plainkeep-core engine design"
kind: engine
status: superseded
superseded_by: core-r4
supersedes: core-r2
date: 2026-11-26
---
# Core r3 · plainkeep-core engine design

**Status:** superseded by [Core r4](core-r4.md) · **Date:** 26 Nov 2026 · **Supersedes:** [Core r2](core-r2.md)

**See also:** [PKF 0.3](../spec/pkf-0.3.md) · [Page 10 · Response to the first review](https://claude.ai/artifact/7JgvCDCmSnib5sGHkGMdES)

This revision answers the [independent review](../pages/10-codex-review.md); the decision for each
finding is in the [review response](../pages/10-review-response.md). It implements
[PKF 0.3](../spec/pkf-0.3.md). The prototype for the risky parts is `proto/kernel/`
(17 tests): the codec, both stores, the commit protocol with crash tests, and replication with a
randomized simulation.

## 1. Purpose

One engine that every host embeds: the CLI, the Obsidian plugin, your own multi-window app, agents
(through the CLI or MCP) and the scheduler. It reads, validates, indexes, searches and changes a
vault, in Markdown files or SQLite rows, and keeps copies of a vault in step. Hosts supply files,
events, a clock, a lock and a database handle. Everything else is the engine's.

## 2. Layers

```
format (Core + profiles, with test vectors)
   │ implemented by
kernel ── record stores · commit coordinator · index · graph · core validation · module host · jobs
   ▲ used by                                     │ supplied by
modules ── knowledge · media · capture · search · semantic · ai-assist · schedule · sync · bridge · interop
   │ use                                         host interface: Store · Events · Clock · Lock · Database
providers ── embedding · language model · remote · format · extractor
```

Dependency rules:
- The kernel imports nothing but the host interface.
- Modules use only the kernel's public API, never each other; dependencies are declared and served
  through the kernel.
- Providers know nothing about vaults.
- Hosts and products sit outside all of it.

**What moved out of the kernel in this revision.** Knowledge-specific operations and gates (extend,
confirm, supersede, must-consider, `max_words`), freshness and review now belong to the
`knowledge` module, which implements that profile. Workflows belong to `schedule`. The kernel's write
API is generic: changesets of `put`, `delete`, `rename` and `put_file`.

## 3. Context

- **Obsidian is a host, not a dependency.** Its CLI needs the app running and is closed source, so
  the engine never depends on it. The engine uses it in tests, as an oracle for link resolution (§9).
- **Obsidian's speed comes from its metadata cache:** parse once, persist, update one file per
  event. The kernel's index works the same way.
- **The language is Rust:**
  - PyO3, napi-rs and wasm-bindgen give one core for Python, Node and the browser or Obsidian;
  - comrak parses Markdown, `notify` watches files, rusqlite gives SQLite, tantivy does full-text
    search;
  - wasmtime runs third-party modules.

## 4. Kernel

### 4.1 Responsibilities

| Component | Does |
|---|---|
| Codec | PKF §6–7: the strict header grammar, the canonical form, the content hash and the revision. It must pass the shared vectors; it is contract-independent |
| Record stores | `files` and `table` behind one interface (§4.3) |
| Commit coordinator | The writer lock, the intent log, compare-and-swap writes, recovery (§4.4) |
| Index | The metadata cache: a projection of both stores, rebuildable, never authoritative (§4.7) |
| Graph and lookup | Links by Obsidian's resolution rule, backlinks, relation inverses, part links from module readers, ambiguity reports |
| Core validation | PKF Core and Typed conformance, incrementally. Profile rules come from the modules that implement each profile |
| Module host and jobs | Loads modules, enforces their grants, runs bounded, cancellable, idempotent jobs (§6) |
| Journal writer | Appends each change's line to the day's entry as part of the same changeset |

### 4.2 Host interface

| Interface | Contract |
|---|---|
| `Store` | `list(prefix)`, `read(path)`, `stat(path)`, `replace_if(path, base_rev, bytes)` and `remove_if(path, base_rev)`: compare-and-swap writes |
| `Events` | Created, changed, deleted and renamed, at least once, in order per path, with a resume token where the platform has one (FSEvents event ids) |
| `Clock` | `now()`. The kernel never reads system time itself, so every run replays in tests |
| `Lock` | `acquire()` and `release()` of the vault's single writer lease |
| `Database` | `open(path)`: a SQLite handle on `vault.sqlite` and on `.pk/` state |

How each host implements them:

| Host | `replace_if` | `Lock` | `Database` |
|---|---|---|---|
| CLI, own app (native) | Temp file, fsync, re-check the base, atomic rename, fsync the folder | `flock` on `.pk/writer.lock` | rusqlite |
| Obsidian desktop | `Vault.process(file, fn)`, which reads, checks and writes atomically with Obsidian's own editor | A lock file with a lease and a stale-holder check | SQLite WebAssembly on the file system |
| Obsidian mobile | `Vault.process` | In-process (one process) | SQLite WebAssembly, whole-file load and write-back; fine to tens of MB |

### 4.3 Record stores

One interface, two implementations: `scan()`, `get(id)`, `current_rev(id or path)`, and a
compare-and-swap `apply(change)` that returns *applied* or *base mismatch*.

- **Files.** One canonical Markdown file per record, written through `replace_if`.
- **Table.** One row per record in `vault.sqlite`: `UPDATE … WHERE id = ? AND rev = ?`, or
  `INSERT` for a new id, inside one SQLite transaction per changeset. Columns derived from the
  header are generated. A `dirty` flag (default 1, plus a trigger) marks rows that another tool
  changed.
- **Exactly one authority per record.** The type's `storage` decides which store holds a record.
  The same id or slug appearing in both stores is reported as `duplicate-id` or `duplicate-slug`,
  never silently merged in memory. A record found in the wrong store is reported as `wrong-store`.

### 4.4 The commit protocol

A changeset is a list of changes, each with the revision it was planned against (`base`, or none
for a new record).

1. **Lock**: take the writer lease, so one writer runs at a time across all processes.
2. **Recover** any intent a crash left pending (step 8).
3. **Validate and check.** Check the changeset against Core and Typed conformance and against the
   gates of every enabled profile module, **on the result in memory**. Then check every base revision
   against the stores. Any failure is a *refusal*, and nothing is written.
4. **Log the intent** durably in `.pk/txlog.sqlite`, with the full target of every change.
5. **Table changes** in one SQLite transaction, each as compare-and-swap.
6. **File changes** one by one: write a temp file, re-check the base, then an atomic rename.
7. **Mark the intent done**, update the index, release the lock.
8. **Recovery** replays steps 5–7 for a pending intent. For each change:
   - it is already at its target: skip it;
   - it is still at its base: apply it;
   - it is anything else (someone edited it in between): write the target as a **conflict copy**.

   Recovery is idempotent: running it twice changes nothing the second time.

Guarantees:
- **Nothing is lost.** After step 4 every change ends up applied or kept as a conflict copy. A
  change made by someone else is never overwritten.
- **No half state survives.** A crash at any point leaves an intent that recovery finishes. While an
  intent is pending, readers through the engine are told a commit is in progress; they never see
  half of it.
- **File-level readers** (Obsidian, grep) can see some files of a changeset before others, but never
  a half-written file.

Tested by killing a real process at every checkpoint (after the intent, after the table
transaction, after each file), then recovering twice. This is done for a mixed files-and-rows
changeset and for moving a collection in both directions. Everything ends applied, with no
duplicates and unchanged content hashes, and a second recovery is a no-op.

### 4.5 Edits from outside the engine

| Who | How it is caught | Outcome |
|---|---|---|
| Obsidian's editor | Writes go through `Vault.process`, atomic with the editor | Never overwritten; a base mismatch is a refusal or a conflict copy |
| Another editor saving between the base check and the write | The base is re-checked immediately before each rename (step 6) | The editor's text stays; ours becomes a conflict copy (tested) |
| Another editor saving in the microseconds between that re-check and the rename | Not detectable on POSIX file systems | Residual risk. The watcher sees the event; if the file then equals the engine's pre-image, the change is flagged as a possible revert |
| A stale editor buffer saved over an engine write | The watcher sees a change whose content equals the pre-commit version | Flagged as a "reverted engine change" for review, offering to reapply |
| A SQL tool writing a row | `dirty` or a `rev` mismatch | Re-validated and re-indexed; plans against the old revision are refused (tested) |
| A SQL tool writing during a commit | The row compare-and-swap fails | Its write stays; ours becomes a conflict copy (tested) |
| `git checkout`, a sync tool, a backup restore | Watcher events plus reconcile | External edits, handled the same way |

### 4.6 Writers and processes

Any number of processes may embed the engine: the CLI, the app with several windows, the Obsidian
plugin and an MCP server. Only one writes at a time; the lease is held only for the length of a
commit, not for a session. After each commit the txlog's sequence number advances, and other
processes refresh their index from it, so **no daemon is needed**. An app with several windows uses
one engine instance in its backend and gives its windows views, not engines. Opening and upgrading
the stores also happens under the lease; without that, two processes starting together fail with
"database is locked" (found by the two-writer test).

### 4.7 Index

- A projection in `.pk/index.sqlite`: records, links, backlinks, unresolved and ambiguous links,
  properties and full-text rows. It can always be rebuilt from the stores.
- **Staying correct.**
  - It applies watcher events and resumes from the platform's event id after a restart.
  - It reconciles on start, and cheaply (size and time, then hash on change) on a timer and when the
    app regains focus.
  - A conformance check compares a full rebuild with the live index.
  - A type or alias edit re-resolves only the records that depend on it, through stored maps.
- **Targets**, measured on a real 10,000-note corpus with cold and warm starts:

  | Measure | Target |
  |---|---|
  | First index | under 2 s |
  | One update | under 10 ms at p95 |
  | Search | under 50 ms at p95 |
  | Dropped events | none, after reconcile |

## 5. Providers

| Kind | Interface (sketch) | Examples |
|---|---|---|
| Embedding | `embed(texts or images) -> vectors`, `dimensions`, `model_id` | fastembed, Ollama, hosted APIs |
| Language model | `complete(messages, json_schema?)`, `model_id` | Ollama, LM Studio, hosted APIs |
| Remote | `exchange(state summary) -> changes`, `put(changes)`, `ack` | Another machine (SSH), S3, a plainkeep server, Postgres |
| Format | `import(source) -> records`, `export(records) -> target` | Obsidian, Notion and Craft exports, OKF, JSONL |
| Extractor | `extract(bytes, media_type) -> text, segments, metadata` | OCR, speech to text, PDF, readability, media probe |

Rules:
- Providers are configured per machine, never in the vault.
- Credentials are references (an environment variable name or `op://…`).
- Results carry the provider's identity (`model_id`).
- A provider that fails fails its module's call, never the kernel.
- **Data leaves the machine only through a grant** (§6.2). A record or type marked `sensitivity:
  private` is never sent to a provider marked remote.

## 6. Modules

### 6.1 What a module can do

- read through the kernel;
- subscribe to events;
- answer queries;
- propose or apply changesets through the commit protocol;
- run jobs;
- contribute validators for a profile;
- contribute part readers (link and text extraction for a file format);
- keep state in `.pk/<module>/`;
- use providers.

A module never writes files or rows itself.

### 6.2 Manifest and grants

```yaml
name: semantic-search
version: 0.1.0
kernel_api: ">=1,<2"
implements_profiles: []
reads: [note, report, source]          # types; "*" needs explicit approval
writes: none                           # none | propose | apply, optionally per type
providers:
  embedding: {send: [note, report, source], remote_ok: false}
part_readers: []
state: rebuildable                     # none | rebuildable | durable
budget: {cpu_ms_per_event: 50, memory_mb: 256, queue: 1000}
events: [created, changed, deleted, renamed]
config: {blend_weight: number, chunk_words: number}
```

The host shows the manifest before enabling a module and again when an update asks for more. A
module gets only what its manifest lists. `send` lists the types whose content may go to that
provider, and `remote_ok: false` keeps it on local providers only.

### 6.3 Jobs

Long work (embedding a thousand notes, transcribing an hour of audio, an agent loop) runs as jobs:
- **bounded**: a budget of time, calls and tokens;
- **cancellable**;
- **resumable**: progress lives in module state;
- **idempotent**, by key (a workflow name plus its time slot, a record id plus its revision), so a
  restart never doubles work or side effects.

An agent loop's writes are plans, applied only through the commit protocol under the module's
`writes` grant (propose by default).

### 6.4 State

| Class | Meaning | Example | Losing it costs |
|---|---|---|---|
| Rebuildable | Derived from the vault | Index, vectors, thumbnails | Time |
| Durable | Information the vault does not hold | The txlog, sync state, the scheduler's last runs, connector cursors | See the module's own entry; each must name its fallback |

Durable state lives in SQLite with synchronous writes. Related updates (appending a queue item and
recording a run) are one transaction. It SHOULD be backed up.

### 6.5 Sandboxing third-party modules

Third-party modules run as WebAssembly components under wasmtime:
- fuel and epoch interruption bound their CPU;
- memory is capped;
- event queues are bounded with back-pressure, and a module over budget is paused;
- capabilities are host functions granted by the manifest.

First-party modules compile into the engine as optional features, under the same grants.

### 6.6 First-party modules

| Module | Purpose | Providers | Writes | State |
|---|---|---|---|---|
| knowledge | The `knowledge` profile: operations (create, extend, confirm, supersede, link, map), gates, freshness, review queue, themes | none (semantic gate when semantic-search is on) | propose or apply | rebuildable |
| media | The `media` profile: seals, captured files, derived data, previews, part readers (tldraw, Excalidraw JSON, SQLite schema, EPUB, STL) | extractor | propose | rebuildable |
| capture | Turns a bundle from a share sheet or extension (URL, HTML, selection, files) into a source record with twins | extractor | apply (new records only) | none |
| work | The `work` profile: tasks, recurrence, the journal | none | apply | none |
| full-text-search | Ranked search over both stores, part text included, with property facets | none | no | rebuildable |
| semantic-search | Vector search blended with full text, including images | embedding | no | rebuildable |
| ai-assist | Distil, triage, describe, summarise | language model | propose | none |
| schedule | Due workflows and the agent queue | none | propose | durable |
| sync | The `replication` profile across copies (§7) | remote | apply | durable |
| bridge | Keeps an external database in step (Postgres for a server or other apps) | remote | apply when both ways | durable |
| interop | Import and export: JSONL, bundles, Craft, Notion, Obsidian | format, extractor | apply on import | none |

### 6.7 Knowledge gates that check, not trust

The review found that the `considered` list only records a claim of lookup, and that word-overlap
gates miss paraphrases. So:
- **Context tokens.** `context(query)` returns candidates and a token recording which records were
  shown. A `create` must carry a token whose shown set includes every record the gate finds similar.
  The gate checks what the agent was shown, not what it says.
- **Similarity.** Word overlap plus embeddings when semantic-search is enabled.
- **Proposing, not refusing, by default.** A near-duplicate goes to the review queue. A gate becomes
  mandatory only after a labeled evaluation on real captures (extend, create, supersede) measures
  false creates and false refusals below a set threshold.

### 6.8 Connectors

Calendar, email, X bookmarks and readers are modules with a remote or format provider. They:
- upsert by `external_ids`, so re-running never duplicates;
- keep cursors as durable state;
- write through changesets;
- never transmit (outbound actions produce drafts).

## 7. The sync module

PKF's `replication` profile fixes how concurrent values combine. This module moves them.

- **Model.** The proven model of Syncthing (version vectors per file, conflict copies), applied per
  record with finer parts. Each record is a small causal CRDT:
  - one multi-value register per header key;
  - one for the body;
  - a grow-only set per append-only section;
  - an enable-wins existence flag.

  Each write carries a **dot** (session, counter). Joining states is commutative, associative and
  idempotent, so duplicated, reordered or dropped deliveries cannot make copies disagree.
- **Sessions.** Every engine start takes a fresh session id. A copy restored from a backup therefore
  never reuses a dot. The simulation shows that reusing one is exactly what breaks convergence, and
  the engine detects it (`DotReused`).
- **External edits become writes.** An edit made in Obsidian, by git or by a SQL tool is diffed
  against the record's last known state and recorded as a write with a new dot.
- **Showing the result** is a pure function of the state (PKF §18): the greatest value per key, the
  greatest body at the path, the other bodies as deterministic conflict copies. Every copy writes
  identical files.
- **Deletions** are an existence flag plus the journal line with the id, so a copy that was away for
  a year still learns about them.
- **Files** move whole, by hash, in chunks, and can stay remote until opened. A SQLite file is never
  copied as a file: rows are records.
- **Losing sync state** (`.pk/sync`) costs no data. The engine rebuilds the state from the files
  under a new session. Equal values on two copies collapse into one; differing values become
  visible conflicts.
- **Later: text merging.** Concurrent body edits are kept as conflict copies today. A text CRDT
  (Loro, or Automerge) can replace the body register for real-time co-editing in the app, behind
  the same interface. The hard case to test first is turning a whole-file save from an editor into
  CRDT operations.

Tested: 60 random three-copy schedules, plus 60 with restores from backup. Together they cover
6,815 writes, 723 deletes, 313 restores, 63 conflict copies and 92 keys with concurrent values,
with duplicated deliveries. All copies converge to identical state and files, and without restores
no write that was not superseded is lost.

## 8. Table encoding and relocation

- Moving a type between encodings is **one changeset**: the contract's `storage` switch, plus a
  delete in the source store and a put in the target store for every record. It runs through the
  commit protocol, so a crash anywhere is finished by recovery (tested both ways at every
  checkpoint).
- Owned files never move.
- Typed SQL views are created after a move.
- Hashes are equal across encodings (tested on 20,000 records).
- `vault.sqlite` stays out of git and out of iCloud and Dropbox. Version history comes from JSONL
  exports, and copies are kept in step by the sync module.

## 9. The Obsidian host and plugin

- **Writes** go through `Vault.process`, so the plugin and Obsidian's editor never overwrite each
  other.
- **The index** follows Obsidian's events for files. The engine's own index is used for table
  records and part links, which Obsidian does not see.
- **Table collections**, which are invisible to Obsidian's core, get:
  - record, grid, table and board views;
  - link handling on click and hover;
  - search and a switcher covering both encodings;
  - a backlinks panel from the engine's graph.
- **Checkout editing**, so a row can be edited with Obsidian's own editor:
  - While a row is open, the plugin writes it as `_open/<slug>.md` and registers the checkout, with
    its base revision, in the txlog. PKF reserves `_open/`: its files are editing views of table
    records, not records, so they never count as duplicates.
  - Each save is committed to the row by compare-and-swap. A competing change makes the save a
    conflict copy, and the editor is told.
  - On close the file is removed. After a restart, leftover checkouts are committed if their base
    still matches, and kept as conflict copies otherwise.
  - The folder is visible to Obsidian (dot-folders are not indexed at all), so links and backlinks
    work while a row is open; the plugin hides it from the file explorer.
- **The compatibility oracle.** In CI, the Obsidian CLI opens the conformance fixtures with the app
  running and reports resolved links, backlinks and unresolved links. The engine must report the
  same. The same harness checks Bases result sets for the supported subset, Canvas backlinks, and
  that saving through the Excalidraw plugin keeps PKF keys.

## 10. Cross-cutting engineering

| Concern | Decision |
|---|---|
| Configuration | Portable in the vault: modules the vault expects, rule modes, grants. Machine-local in `.pk/` or user config: providers and credential references |
| Persistence | `.pk/` holds the index (rebuildable), the txlog, sync state and module state (durable), and the lock |
| Errors | A **refusal** (a rule was broken; it says which and how to fix it) and a **failure** (something broke; it says what) are never mixed. Conflicts are neither: they are kept and reported |
| Versioning | Format Core, each profile, the kernel API and the module API move independently |
| Security | Grants per module, per type and per provider. `sensitivity: private`. Sandboxed third-party modules. Credentials outside the vault |
| Observability | Vault changes go to the journal. Engine activity goes to a machine-local log. Conflicts, refusals, external edits and reverts go to the review queue |
| Testing | Shared vectors with two codecs, crash tests at every checkpoint, replication simulation, the Obsidian oracle, fake providers, a fixed clock |

## 11. Hosts

| Host | Supplies | Notes |
|---|---|---|
| CLI | Native store, watcher or reconcile, `flock`, rusqlite | Every module available |
| Own app (Tauri) | The same, in the backend | One engine; windows are views |
| Obsidian plugin | `Vault.process`, Obsidian's events, a lease lock, SQLite WebAssembly | Mobile: whole-file SQLite |
| MCP server | Through the CLI or a binding | Search, context with tokens, plan, validate, review |
| Agent with nothing installed | — | Writes plan JSON; any host applies it |
| Scheduler | — | Calls the CLI's due-workflow command |

## 12. Names and packaging

| Name | What it is |
|---|---|
| Plainkeep Format (PKF) | The specification and its conformance suite |
| plainkeep-core | The Rust project: kernel plus first-party modules as features |
| libplainkeep | The compiled C library |
| plainkeep-core (PyPI), @plainkeep/core (npm) | Bindings; npm ships native and WebAssembly builds |
| plainkeep (`plainkeep-cli`), plainkeep-mcp, plainkeep-skill, plainkeep-obsidian | Products |
| plainkeep-app, plainkeep-server | Later products |

## 13. Correctness

Four things guard correctness:
- **The conformance suite** (PKF §20) is the contract. Every implementation runs it: the Rust
  core, the Python prototype, and the JavaScript codec check.
- **Crash tests** kill a real process at every checkpoint of the commit protocol and of relocation.
- **The replication simulation** runs randomized multi-copy histories with restores and checks
  convergence and that no write is lost.
- **The Obsidian oracle** compares link graphs and Bases result sets with the real app.

## 14. Build plan

One developer with agents. Each milestone ends with tests that must pass, not with a feature list.

| # | Milestone | Exit tests | Estimate |
|---|---|---|---|
| M0 | Spec Core and vectors; Rust codec with Python binding | Rust, Python and JavaScript codecs agree on every vector; seal and link-resolution vectors | 2–3 weeks |
| M1 | Kernel on files: store, commit protocol, index, validation, CLI (search, context, plan, apply) | Crash tests at every checkpoint; editor-race test; 10k-note benchmark meets the targets in §4.7 | 5–6 weeks |
| M2 | `knowledge` module (port of pk2), skill and MCP | pk2's 27 behavioural tests as conformance cases; labeled gate evaluation recorded | 3–4 weeks |
| M3 | Obsidian plugin on files | Oracle: identical link graph on the fixtures; writes through `Vault.process` under a live editor | 3–4 weeks |
| M4 | Table store, relocation, SQL views, table views in the plugin | Crash tests for relocation; external SQL edits; 100k-record benchmark | 3 weeks |
| M5 | Sync: folder or SSH between two machines, then object storage | The simulation ported to Rust; two real machines editing offline, then converging | 5–6 weeks |
| M6 | `media` and `capture` modules, extractors, previews | The media fit suite against real files; a real OCR and a real speech model | 4 weeks |
| M7 | Module ABI: first-party modules behind grants, then WebAssembly third-party | Over-budget and out-of-grant fixture modules are stopped while a commit completes | 4–6 weeks |

That puts M0 to M5, a usable synced vault in files and rows, at roughly five to six months; M6 and
M7 follow.

## 15. Open questions

| Question | Kind |
|---|---|
| Does tantivy run in WebAssembly for Obsidian mobile, or does mobile use SQLite FTS5? | research |
| Obsidian plugin limits for WebAssembly size and threads | research |
| Which Bases filter subset to support first, and its exact grammar | decision |
| One `vault.sqlite` for all table collections (current) or one per collection | decision |
| Body register: conflict copies (current) or a text CRDT, and when | decision |
| Phones: through a server, or through object storage only | decision |
| Dot and context compaction for long-lived records (version vector plus exceptions) | design |

## 16. Changes from revision 2

| Change | Review finding |
|---|---|
| Compare-and-swap in the host interface; intent log; recovery; conflict copies after the intent | Writes promised all-or-nothing but allowed partial failure; base checks preceded the transaction |
| Validation of the result in memory before the intent | A record that failed its contract was written and only then linted |
| Writer lease, multi-process without a daemon, store creation under the lease | Several frontends needed a shared writer |
| One authority per record; duplicates reported | The hybrid reader hid same-slug records |
| External-edit matrix, `Vault.process` in Obsidian, revert detection | External edits overwritten (top risk) |
| Generic kernel write API; profile modules own policy | The kernel owned too much policy |
| Scoped grants, `sensitivity`, budgets, jobs | Grants too wide; no runtime limits; no job contract |
| Context tokens; similarity gates propose before they refuse | Gates rewarded paperwork |
| Sync as per-record causal CRDT with fresh sessions | Divergence, resurrection, and the unrepaired loss of sync state |
| Index correctness: resume tokens, reconcile, rebuild equivalence | Stale indexes, missed events |
| Durable state classified, with transactional updates | The queue and last-run state were called rebuildable but written separately |
| Build plan with exit tests | Feasibility |
