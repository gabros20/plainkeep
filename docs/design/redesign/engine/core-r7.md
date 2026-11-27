---
doc: core-r7
title: "Core r7 · plainkeep-core engine design"
kind: engine
status: superseded
superseded_by: core-r8
supersedes: core-r6
date: 2026-11-27
---
# Core r7 · plainkeep-core engine design

**Status:** superseded by [Core r8](core-r8.md) · **Date:** 27 Nov 2026 · **Supersedes:** [Core r6](core-r6.md)

**See also:** [PKF 0.7](../spec/pkf-0.7.md) · [Page 17 · Response to the third review](../pages/17-review-response.md) · [Page 18 · Format 0.7](https://claude.ai/artifact/NPR3XW77pBWQhmSK2Z9wuo)

- Revision 3 answered the [first review](../pages/10-codex-review.md); revision 4 folded in the
  [verification run](../pages/11-verification-run.md); revision 5 moved every engine file into
  `plainkeep/` and `.plainkeep/`; revision 6 answered the [second review](../pages/15-codex-review.md).
- This revision answers the [third review](../pages/17-codex-review.md), as decided and tested in the
  [response](../pages/17-review-response.md) and `proto/review3/`. It redesigns how the engine
  changes files (one custody protocol and plans as graphs), how it replicates (one operation log),
  how it makes bulk changes (transitions), and how other tools write rows (an inbox). It implements
  [PKF 0.7](../spec/pkf-0.7.md). §16 lists what changed.

Prototypes:

| Folder | Covers |
|---|---|
| `proto/kernel/` | Python reference, 20 tests |
| `proto/rust/` | Rust codec, kernel and benchmarks |
| `proto/sandbox/` | wasmtime modules, 15 tests |
| `proto/obsidian/` | The real-Obsidian oracle |
| `proto/sync2/` | Two machines |
| `proto/extract/` | OCR and speech |
| `proto/review3/` | Custody and plans, the operation log and phone, transitions, tables and names, citations and egress |

## 1. Purpose

One engine that every host embeds: the CLI, the Obsidian plugin, your own multi-window app, agents
(through the CLI or MCP) and the scheduler. It reads, validates, indexes, searches and changes a
vault, in Markdown files or SQLite rows, and keeps copies of a vault in step. Hosts supply file
mutations, events, a clock, a lock, a database handle and, where they can, who holds a file open. Everything else is the engine's.

## 2. Layers

```
format (Core + profiles, with test vectors)
   │ implemented by
kernel ── record stores · commit coordinator · index · graph · core validation · module host · jobs
   ▲ used by                                     │ supplied by
modules ── knowledge · media · capture · search · semantic · ai-assist · schedule · sync · bridge · interop
   │ use                                         host interface: Store · Events · Clock · Lock · Database · Processes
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
API is generic: plans of `put`, `create`, `delete`, `move` and `put_file` steps (§4.4).

## 3. Context

- **Obsidian is a host, not a dependency.** Its CLI needs the app running and is closed source, so
  the engine never depends on it. The engine uses it in tests, as an oracle for link resolution (§9).
  - Its CLI is `Obsidian.app/Contents/MacOS/obsidian-cli`, enabled in Settings → General →
    Advanced.
  - It reports `links`, `backlinks` and `unresolved` as JSON, returns `base:query` result sets, and
    runs JavaScript in the app with `eval code=`. All of these were used in the verification run.
- **Obsidian's speed comes from its metadata cache:** parse once, persist, update one file per
  event. The kernel's index works the same way.
- **The language is Rust:**
  - PyO3, napi-rs and wasm-bindgen give one core for Python, Node and the browser or Obsidian;
  - comrak parses Markdown, `notify` watches files, rusqlite gives SQLite with FTS5 for full-text
    search (§4.7);
  - wasmtime runs third-party modules.

## 4. Kernel

### 4.1 Responsibilities

| Component | Does |
|---|---|
| Codec | PKF §6–7: the strict header grammar, the canonical form, the content hash and the revision. It must pass the shared vectors; it is contract-independent |
| Record stores | `files` and `table` behind one interface (§4.3) |
| Commit coordinator | The writer lock, plans, custody, recovery (§4.4) |
| Index | The metadata cache: a projection of both stores, rebuildable, never authoritative (§4.7) |
| Graph and lookup | Links by Obsidian's resolution rule, backlinks, relation inverses, part links from module readers, ambiguity reports |
| Core validation | PKF Core and Typed conformance, incrementally. Profile rules come from the modules that implement each profile |
| Module host and jobs | Loads modules, enforces their grants, runs bounded, cancellable, idempotent jobs (§6) |
| Journal writer | Appends each change's line to the day's entry as part of the same plan |

### 4.2 Host interface

| Interface | Contract |
|---|---|
| `Store` | `list(prefix)`, `read(path)`, `stat(path)`, and **`mutate(step)`**: one step of a plan (§4.4): `replace`, `remove`, `move` or `create`, each against an expected base, returning *applied*, *contested* (with what it found) or *failed* |
| `Events` | Created, changed, deleted and renamed, at least once, in order per path, with a resume token where the platform has one (FSEvents event ids) |
| `Clock` | `now()`. The kernel never reads system time itself, so every run replays in tests |
| `Lock` | `acquire()` and `release()` of the vault's single writer lease, one per context |
| `Database` | `open(path)`: a SQLite handle on `.plainkeep/vault.sqlite` and on `.plainkeep/engine/<context>/` state |
| `Processes` | `holders(paths)`: which processes hold these files open, where the host can tell (§4.4) |

How each host implements them:

| Host | `mutate` | `Lock` | `Database` |
|---|---|---|---|
| CLI, own app (native) | The custody protocol (§4.4) | `flock` on `.plainkeep/engine/<context>/writer.lock` | rusqlite, with the guard function registered (PKF §15.2) |
| Obsidian desktop | The native engine as a child process. Files open in Obsidian's editor are written through `Vault.process`, atomic with the editor | The native engine's lock | The native engine's |
| Obsidian mobile | `Vault.process` for single Markdown edits; **no plans with dependent steps** (they become proposals for a desktop) | In-process (one process) | **Read-only** in-memory SQLite (WebAssembly, inlined in the plugin) built from snapshot chunks and the log. Writes are new log segments only |

**Why mobile never rewrites `vault.sqlite`,** measured on an iPhone (`proto/ios-probe/`) and from
the platform research:
- the only file APIs a plugin has on iOS write in place, and a force-quit during `writeBinary` left a
  torn file (4 of 8 MB);
- a rename over an existing file is delete-then-move in Capacitor's file plugin, and `copy`
  overwrites silently;
- iOS gives an app about five seconds after it is backgrounded, then suspends or kills it;
- IndexedDB and OPFS storage is best-effort and can be evicted; OPFS is not persisted;
- a 50 MB `writeBinary` hangs on Android.

A new, self-checking segment file is the only write that a kill at any instant cannot corrupt. The
mobile adapter has no documented flush, so a phone promises a save is *written*, not *durable*
(PKF §16.7).

**Capabilities per volume.** What the engine can promise depends on the file system, so the engine
probes each vault's volume on open and records the result:

| Probe | APFS | HFS+ | FAT32, exFAT | Network shares | Without it |
|---|---|---|---|---|---|
| Atomic exchange | yes | no | no | varies | Replace is two renames through custody; a reader can see the path absent for well under a millisecond (38–43% of polls in a tight replace loop) |
| No-replace rename onto a free name | yes | yes | no | varies | Create writes in place with `O_EXCL` and checks the inode is the engine's own: nothing is lost, but a reader can see a partial file. A move is a copy plus custody of the source |
| Hard links | yes | yes | no | varies | As above |
| `ctime` changes on every write | yes | yes (1 s granularity) | no | varies | The signature only schedules work; the hash decides |
| Open-file holders visible | own user's processes | same | same | no | Custody release waits for the retention period only, and the promise says so (§4.4) |

Measured with disk images on macOS; Linux (`renameat2`, `/proc/*/fd`) and Windows (`ReplaceFileW`,
`MoveFileEx`, sharing modes) are from documentation and are probed the same way. **On FAT32 and
exFAT the engine cannot both lose nothing and never show a partial file; it chooses to lose nothing**
and reports the volume as such.

### 4.3 Record stores

One interface, two implementations: `scan()`, `get(id)`, `token(id or path)`, and `apply(step)` that
returns *applied*, *contested* or *failed*.

- **Files.** One canonical Markdown file per record, changed only through the custody protocol.
- **Table.** One row per record in `.plainkeep/vault.sqlite`, written only by the engine's connection
  (PKF §15.2), with every change checked against its token (id, revision, placement, epoch) inside
  one SQLite transaction per plan. Other tools' writes arrive through `pk_inbox` and become plans.
- **Exactly one authority per record.** The type's `storage:<type>` entry in `pkf_meta` decides which
  store holds a record. The same id in both stores outside a transition is `duplicate-id`, never
  silently merged.

### 4.4 The commit protocol

Every change, from a person, an agent, the inbox, a module or a transition, is a **plan**: a graph of
steps. Each step is one record or file operation with the token it was planned against, and names the
steps it depends on. A link rewrite is a step that means "every link in this file that reaches id X
names X", and records the id, not the text.

1. **Lock**: take the writer lease for this context.
2. **Recover** any plan a crash left pending (step 8).
3. **Validate and check.** Check the plan against Typed conformance and against the gates of every
   enabled profile module, **on the result in memory**. Check every token. Any failure is a
   *refusal*, and nothing is written.
4. **Journal the plan** durably in `.plainkeep/engine/<context>/plans.sqlite`, with every step's
   target.
5. **Table steps** in one SQLite transaction, each checked against its token.
6. **File steps** in dependency order, each through custody:
   - **replace**: where the volume has an exchange, exchange the new file into place and take the
     displaced file into custody; otherwise rename the old file into custody, then rename the new one
     into place with no-replace. **Taking custody is the compare step**: the custody file is hashed,
     and if it is not the expected base, it is put back with no-replace and the step is contested;
   - **remove**: rename into custody, then hash, as above;
   - **move**: a no-replace rename. It keeps the inode, so descriptors held open follow it, and it
     needs no custody. A destination that exists, or a source that left its base, contests it;
   - **create**: write a temporary, then rename into place with no-replace, or link it.
7. **A contested step suspends every step that depends on it and has not yet run.** A link rewrite
   contested *after* the move it depends on has run is **rebased**: re-derived from the file's current
   bytes (links that reach the id, or that use a name the plan saw for it and that now reach nothing),
   journaled, and written against the new base. Only a rewrite that cannot be rebased stays contested.
8. **Post-validate.** After apply, and after any recovery, every link the plan touched is resolved and
   checked to reach its intended id. Rewrites are rendered in the shortest form that is not
   ambiguous. A plan with suspended steps or post-validation problems ends as *partial* with a review
   item, never as plain *done*.
9. **Recovery** replays a journaled plan idempotently: a step at its target is skipped, a step at its
   base is applied, anything else is contested. Running recovery twice changes nothing the second time.

**Custody.** The engine never destroys a file it did not create in the same plan. Replaced and
removed files wait in `.plainkeep/engine/<context>/custody/` on the same volume. A custody file is
released only when **all three** hold:
1. it has been unchanged for the retention period (the signature `(size, mtime_ns, ctime_ns)` is only
   a hint that schedules this check);
2. its bytes, re-hashed at release, equal the expected ones;
3. the host reports **no process holding it open** (macOS: one `libproc` pass per sweep, about
   10 ms; Linux: `/proc/*/fd`; Windows: an open without sharing fails while it is held).

If its bytes changed, a writer that held the file open wrote into it after custody: the new bytes are
imported as a **late write**, a candidate value against the revision it was based on. Release by time
and bytes alone lost 24 of 24 late writes in the test; with the third condition, none. Where the
host cannot see other users' or root's processes, the promise is "never lost, unless a writer holding
a file open outlives the retention period", and the engine says so. A backup pin (PKF §21.5) holds all
release.

**Guarantees, as measured** (`proto/review3/mutation/`):

| Case | 0.6 protocol | Custody protocol |
|---|---|---|
| An edit written through a descriptor held across a relocation | Lost in 8 of 10 | 0 of 10; imported as a candidate |
| Link rewrites while another writer creates the destination name | 5 of 5 links reached the wrong record, and the moved record lost its id | No link silently retargeted, in 4 interleavings |
| Removal racing an editor that holds the file / saves by rename | 233 and 391 of 1,500 saves lost | 0 of 1,500 |
| A reader during create | 18,331 empty reads (`O_EXCL`) | 0 on APFS and HFS+ |
| A process killed at every checkpoint, recovery run twice | — | Passes on APFS, HFS+, FAT32 and exFAT (37–67 checkpoints per volume) |

**Durability on macOS, measured.** `fsync()` does not flush the drive's cache; `F_FULLFSYNC` does, at
about 3 ms, and Rust's `File::sync_all` uses it; `F_BARRIERFSYNC` orders writes for about 0.3 ms. The
commit protocol uses one full flush per plan, on the journal, because recovery replays from it;
table and file steps are ordered behind barriers, and a bulk plan (an import, a transition) flushes
once at the end. One durable commit is 10.1 ms at p95 on 10,000 notes; a 1,000-file plan 517 ms.

### 4.5 Edits from outside the engine

| Who | How it is caught | Outcome |
|---|---|---|
| Obsidian's editor | Writes go through `Vault.process`, atomic with the editor | Never overwritten; a token mismatch is a refusal or a sibling. `vault.modify` after a stale read lost the user's text, so the plugin never uses it |
| Obsidian re-serialising a header | Content hash unchanged | No change, and the file is not rewritten back to canonical bytes |
| A rename made in Obsidian | Same `id` at a new path | Logged as a `move`; the engine rewrites the links Obsidian leaves behind, in `.base` files |
| Another editor saving during a replace | The exchange or the custody take returns bytes that are not the base | The editor's bytes stay; the engine's change is contested |
| An editor writing through a held descriptor after custody | The custody file changes | Imported as a late write (§4.4) |
| A stale editor buffer saved over an engine write | Content equals the pre-commit value | A sibling and a review item, offering to reapply |
| A SQL tool writing a row | The guard refuses it before it runs | The tool is told to write through `pk_inbox` |
| A tool that drops the guard or the schema | Schema fingerprint mismatch | Writes stop until a full verification passes (1.3 s per 100,000 rows) |
| `git checkout` of another branch | `.git/HEAD` changed | A context switch: the engine loads that context's state; nothing is deleted |
| A file-sync service, a backup restore | Echo detection, the log, absence rules (PKF §16.3–16.4) | Old bytes a tombstone lists are suspect until every member acknowledged; a restore is an operation |

### 4.6 Writers and processes

Any number of processes may embed the engine: the CLI, the app with several windows, the Obsidian
plugin and an MCP server. Only one writes at a time per context; the lease is held only for the
length of a plan, not for a session. After each plan the journal's sequence number advances, and
other processes refresh their index from it, so **no daemon is needed**. Opening and upgrading the
stores also happens under the lease. Two engines writing one vault at once, with custody and plans,
is not yet tested.

### 4.7 Index

- A projection in `.plainkeep/engine/<context>/index.sqlite`: records, links, backlinks, unresolved,
  ambiguous and `needs-path` links, properties and full-text rows. It can always be rebuilt from the
  stores.
- **Staying correct.**
  - It applies watcher events into a **durable dirty-path queue**, with a commit cursor, and resumes
    from the platform's event id after a restart.
  - A **full inventory** runs only after a gap: a watcher overflow, a context change, a restart
    without a resume token. It compares each file's signature `(size, mtime_ns, ctime_ns, inode)` and
    hashes on any difference, and everywhere on a volume whose `ctime` is not reliable.
  - **Three states.** A file is *present*, *unavailable* (a dataless placeholder, an iCloud stub, an
    unmounted folder) or *missing*. Only a missing record can become a delete, under PKF §16.4. A
    command on an unavailable file downloads it first.
  - `._*` files and every dot name are ignored.
  - A type or alias edit re-resolves only the records that depend on it, through stored maps.
  - A conformance check compares a full rebuild with the live index.
- **Freshness on request.** `snapshot(scope, min_freshness)` (§11.1) lets an agent require that the
  scope it plans over is fully reconciled; its plan carries the snapshot token and is refused if the
  scope changed.
- **Measured** (Python, warm cache, so upper bounds, `proto/review3/mutation/`): a full signature
  scan of 100,000 files in 259 ms, a warm rescan in 265 ms, hashing every file in 2.1 s, and
  catching up 1,000 changed files from the queue in 19 ms.
- **Targets**, with the Rust prototype's results on a generated 10,000-note corpus (an M3 Pro shared
  with other jobs, so upper bounds):

  | Measure | Target | Rust prototype |
  |---|---|---|
  | First index, fresh process | under 2 s | 1.31 s; 209 MB peak |
  | Warm start (open, reconcile, first query) | under 100 ms | 42 ms |
  | Reindex one file after a save | under 5 ms at p95 | 2.1 ms |
  | One durable commit | under 15 ms at p95 on macOS | 10.1 ms |
  | Search, FTS5 | under 15 ms at p95 | 6.0 ms; prefix 11.9 ms; 100k rows 5.2 ms |
  | 100,000 table rows, first index | under 3 s | 1.96 s, 502 MB peak |
  | 100,000-record mixed vault: first view from the snapshot / catch-up after a gap | under 300 ms / under 5 s | acceptance test, not yet run in Rust |

- Full text uses SQLite FTS5: it meets every target, it is one engine on every host including
  WebAssembly, and it keeps the index a single SQLite file.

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
- **Data leaves the machine only through a grant checked at dispatch** (§6.2). A record or type marked `sensitivity:
  private` is never sent to a provider marked remote.

## 6. Modules

### 6.1 What a module can do

- read through the kernel;
- subscribe to events;
- answer queries;
- propose or apply plans through the commit protocol;
- run jobs;
- contribute validators for a profile;
- contribute part readers (link and text extraction for a file format);
- keep device state in `.plainkeep/engine/<context>/<module>/`, and state every copy needs as records
  of the module's own types, or as operations in the log. **Nothing else goes under `plainkeep/`**
  (PKF §3.1);
- use providers.

A module never writes files or rows itself. Every record it writes carries `generated_by` and
`derived_from`, written by the kernel from what the module actually read (PKF §12.1).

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
budget: {fuel_per_call: 2e8, wall_ms: 200, host_calls_per_call: 20000, host_ms_per_call: 100,
         hostcall_mb: 16, memory_mb: 256, queue: 1000, commits_per_minute: 60}
clock: false                           # true: real clocks and now(); default: virtual clocks
events: [created, changed, deleted, renamed]
config: {blend_weight: number, chunk_words: number}
```

The host shows the manifest before enabling a module and again when an update asks for more. A
module gets only what its manifest lists.

**Requests sync; grants do not.** `plainkeep/modules/<name>.md` is a request every copy sees; it
grants nothing (PKF §12.5). An effective grant lives in `.plainkeep/engine/<context>/grants.sqlite`,
is made by a local person (or, later, a signed team policy), and is bound to:
- the module artifact's SHA-256;
- the capability;
- **the provider's local configuration digest** (endpoint, model, whether it is remote). A provider
  name repointed from localhost to a remote host is a new provider and needs a new grant.

**Checked when the call runs.** A provider call is checked at dispatch, not when its job was queued.
A grant's **epoch** is the number of matching revocations this member has applied from the log; it
is computed, never stored, so restoring an old `grants.sqlite` cannot roll a revocation back. A call
queued under an older epoch fails closed. A re-approval names the revocations it has seen, so it beats
them without trusting any clock. Tested as a 30,720-row truth table (`proto/review3/evidence/`).

**The remaining window, and the lease.** A revocation made on another member takes effect here when
it arrives: the gap is the carrier's delay, which epochs cannot close. A vault may opt in to a
**lease**: a remote call is dispatched only when this member holds, from every active member, a
contiguous log up to a heartbeat younger than the lease. Contiguity matters: a heartbeat delivered
past a dropped revocation segment must not count, which the hash chain (PKF §16.2) guarantees. The
cost: a member offline longer than the lease blocks remote calls everywhere.

**Taint is per instance.** A module instance that has read a private record is tainted until the
kernel discards it: taint recorded per call leaked through the instance's own memory in the test. A
module that may read private records is therefore instantiated fresh for calls that send data
(9–13 µs per instantiation), or holds no remote grant at all. Declassifying is a recorded decision by
a person, shown the value itself.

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
| Durable | Information the vault does not hold | The plan journal, sync state, the scheduler's last runs, connector cursors | See the module's own entry; each must name its fallback |

Durable state lives in SQLite with synchronous writes. Related updates (appending a queue item and
recording a run) are one transaction. It SHOULD be backed up.

### 6.5 Sandboxing third-party modules

Third-party modules run as WebAssembly components (WIT interface) under wasmtime. The prototype
(`proto/sandbox/`, wasmtime 51) passes 15 tests. In every one, an unrelated commit keeps completing
while a misbehaving module runs.

**Budgets per call:**

| Budget | What it stops | Evidence |
|---|---|---|
| Fuel | Guest computation | Stopped at exactly the budget |
| Epoch deadline | Wall time spent in guest code | 240 ms against a 200 ms budget |
| An outer timeout around the call | A guest blocked inside a host call; epochs cannot interrupt it | A 2 s sleep ran past a 300 ms epoch deadline; the outer timeout stopped it at 553 ms |
| Host calls and host time, metered in wasmtime's call hook | A guest that makes the host do the work; fuel does not see host time | `query` loops: 480 ms by epoch, 100 ms by the host-time budget |
| Memory, through the store limiter | Allocation | Capped at 64 MiB, and the failure is classified |
| Bytes crossing the boundary (`hostcall_fuel`) | Huge arguments or return values | A 300 MB return stopped before the host copied it |
| Stack | Recursion | Stack-overflow trap |

**Other rules:**
- **Commits are queued, not taken.** `stage-write` hands a plan to the kernel's own committer,
  with a per-module commit rate limit.
  - While a module spammed writes on its own thread, unrelated commits slowed from 0.2 ms to up to
    159 ms.
  - `query` is bounded: a result cap, a scan budget, and a snapshot read that holds no lock.
- **Privacy is structural.** A module holding any `remote_ok` send grant cannot read private
  records at all. Checking the record ids a module declares when sending was bypassed by leaving
  them out. Per-call taint caught that case, but leaked through the instance's own memory, so taint
  is per instance (§6.2).
- **WASI:**
  - no preopened folders, no environment, no arguments, no sockets, no processes;
  - standard output is captured;
  - clocks are virtual unless `clock` is granted: wall time frozen at 0, and a monotonic clock that
    advances 1 µs per read. Rust's standard library imports the clocks, so denying them would fail
    instantiation.
- **Events.** Event queues are bounded. Pushing never blocks the host (21 µs at worst). A module
  paused for overflow resumes with a full resync from the index, because it missed events.
- **Jobs.** Jobs checkpoint in module state and dedupe staged writes by `(module, idempotency key,
  change index)`. A job stopped at item 424 resumed at its checkpoint, 400, and wrote each of its
  1,000 records exactly once.

Costs, measured:

| Operation | Cost |
|---|---|
| Compiling a component | 15–30 ms, once, then cached |
| Instantiating | 9–13 µs |
| A call into the module | 0.9 µs |
| A call back to the host | about 0.1 µs |
| A tagging module over 10,000 records | 600,000 records/s |

So per-record module hooks during indexing are affordable.

First-party modules compile into the engine as optional features, under the same grants.

### 6.6 First-party modules

| Module | Purpose | Providers | Writes | State |
|---|---|---|---|---|
| knowledge | The `knowledge` profile: operations (create, extend, confirm, supersede, link, add to a hub), gates, freshness, review queue, themes | none (semantic gate when semantic-search is on) | propose or apply | rebuildable |
| media | The `media` profile: seals, captured files, derived data with provenance and the re-extraction rule (PKF §18), previews, part readers (tldraw, Excalidraw JSON, SQLite schema, EPUB, STL) | extractor | propose | rebuildable |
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

### 6.8 Extraction

**Default extractors**, chosen from the extraction test (`proto/extract/`):

| Input | Default | Fallback, or for other languages |
|---|---|---|
| Images | Apple Vision: 0.2 s and 67 MB per page; CER 0.000 on clean text and phone photos | tesseract `eng+hun` (Vision has no Hungarian). Vision splits receipt columns, so line boxes decide the layout |
| PDFs | The text layer, when a page has 40 or more characters | OCR per page |
| Speech | whisper.cpp large-v3-turbo: WER 0.006 on English and 0.17 on Hungarian, real-time factor 0.1–0.2 | Apple's on-device speech for fast English (WER 0.006, real-time factor 0.017). It has no Hungarian |
| Vision language models (qwen3-vl:4b) | Opt-in provider only | 7 s and 5 GB per page, and it silently dropped every price on a receipt |

On iOS, a capture keeps the original and extracts on the device only in languages Apple supports.
The desktop extracts the rest after sync.

### 6.9 Connectors

Calendar, email, X bookmarks and readers are modules with a remote or format provider. They:
- create records with deterministic ids from their `external_ids` (PKF §13), so re-running, or two
  offline devices importing the same item, never duplicates;
- keep cursors as durable state;
- write through plans;
- never transmit (outbound actions produce drafts).

## 7. The sync module

PKF's `replication` profile fixes what copies record and how operations combine (PKF §16). This
module moves them, observes the vault, and decides when an observation becomes an operation.

- **One log.** Every intent is an operation in this member's log, `plainkeep/log/<member-id>/`
  (PKF §16.2). 0.6's ledger and row segments are gone. With `files_sync: carrier` the service carries
  Markdown and asset bytes, and the log carries `create`, `move`, `delete`, `restore`, `resolve` and
  `revert` for them, and every operation for rows. With `files_sync: plainkeep` the log carries
  everything, bytes included, and each member writes its own files.
- **Model.** Each record is a small causal CRDT: one multi-value register per header key and per
  coupled unit, one for the body, a grow-only set per append-only section, and existence decided by
  operations that name what they supersede. Joining is commutative, associative and idempotent, so
  duplicated, reordered or dropped deliveries cannot make copies disagree. What a copy shows is the
  deepest value, and the greatest hash among equals (PKF §16.6).
- **Observing.** The module turns what it sees into operations:
  - an edit made in Obsidian, by git, by a SQL tool through the inbox, or arriving from a carrier is
    diffed against the record's known value and logged as a `put` with a new dot (echoes are not);
  - a rename seen on disk is a `move`, logged before any rename the engine itself makes;
  - **an absence follows PKF §16.4**: a stable context, a complete inventory by id, settled (in
    carrier mode, acknowledged by every other active member after this member's probe), not a folder
    gone, not a mass absence. Otherwise it is shown as missing and nothing is logged.
- **Context.** Every operation and segment carries its context. A git branch switch is detected from
  `.git/HEAD` and switches the engine's state to that context; the log in the tree switches with the
  checkout. In the test, an engine that did not read `.git/HEAD` still tombstoned 2 of 2 notes that
  only existed on the other branch; with context, none.
- **Peer repair.** Every member that applied a verified segment can republish it verbatim into its
  author's folder when a carrier rewound or dropped it. Without it, 35 of 1,000 random histories
  diverged.
- **Membership.** Members are records (PKF §16.1). Retirement is an operation; a member retires
  former members as soon as it learns of them; a retired member, or one whose own log went backwards,
  rejoins as a new member and imports its unpublished operations as candidates.
- **Snapshots** are chunked, with coverage, and fill gaps at any time; the loaded image is the union of
  every member's newest verified snapshot plus every retained operation outside its coverage
  (PKF §16.7).
- **Transports.** SSH or a plainkeep server (bundles of operations), and the log folder itself, carried
  by any file-sync service the user already has. The same folder is how the Obsidian plugin on a phone
  hands its operations to every other copy.
- **State** is kept in SQLite under `.plainkeep/engine/<context>/sync/`. Losing it costs no data: the
  member rejoins as a new member and rebuilds from the log and the files.
- **Later: text merging.** Concurrent bodies are kept as siblings. A text CRDT (Loro or Automerge) can
  replace the body register for real-time co-editing behind the same interface.

**Tested** (`proto/review3/causal/`), each failure reproduced on 0.6 first:

| Case | 0.6 | r7 |
|---|---|---|
| A git branch switch, real repository | 100 tombstones; switching back trashed 100 notes | 0 tombstones; 120 of 120 notes kept |
| A rename delivered late by a carrier | 50 of 50 notes lost | 0 lost |
| Restoring exact old bytes on purpose | Blocked 50 of 50 | 50 of 50 restored, in both modes |
| A typo fix in the shown version beside a concurrent edit | Moved to a conflict copy in 67 of 200 | 0 of 200 |
| A phone loading an older image after a peer acknowledgement | Missed edits in 200 of 200 runs | 0 |
| Random histories (rewinds, duplicated and torn segments, branch switches, placeholders, folder exclusions, state loss, retire and rejoin) | — | 3,000 histories, 0 violations |
| The phone killed at every write point, and twice | — | 151 points and 600 double kills, nothing lost |

Reported, not hidden: 16 losses that need two faults at once (an operation held only by a member that
then lost its state, removed by a rewind before any peer copied it), and Finder deletes made while
every engine was off, which no engine observed and so left no tombstone.

The two-machine harness (`proto/sync2/`, this Mac and a Mac mini over Tailscale SSH) passed 13
scenarios against the 0.4 protocol; it is to be rerun against the log.

## 8. Table encoding and transitions

**Tables** follow PKF §15:
- only the engine's connection registers `write_through_pk_inbox()`, as an innocuous function (or
  with `trusted_schema` on, or the engine blocks itself), so any other connection reads freely and
  cannot write;
- the engine drains `pk_inbox` as plans, and writes each result back in the same transaction;
- every write is checked against its token (id, revision, placement, epoch);
- names go through the registry `pk_names`, shared with file records, aliases and assets;
- on open, and whenever `PRAGMA schema_version` changes, the schema fingerprint is checked; after a
  mismatch or an unclean shutdown, a full verification runs before the next write;
- journal mode is WAL on a local disk and a rollback journal in a watched folder;
- `.plainkeep/vault.sqlite` is never synced as a file and stays out of git.

Measured (`proto/review3/tables/`): the guard adds 0.9 s per 100,000 inserts, 0.04 s per 100,000
updates and nothing to reads; 24 name-collision pairs across scripts give the same answer as the
Mac's APFS disk.

**Transitions** follow PKF §21: relocation between encodings, type renames, format and profile
upgrades, and backups are one mechanism. The engine:
1. plans, scanning every reference and checking every precondition, and refuses before anything moves
   if a destination exists;
2. stages with no-replace creates and journals every step;
3. activates per member when the inventory is satisfied, importing late values first and starting
   absence observation of the new projection in the same durable step;
4. retires the old projection only after every active member acknowledged, keeping custody of what it
   retires;
5. imports late edits through the mapping: operations against their base, carrier bytes as siblings
   that supersede nothing;
6. aborts as a transition, with one coordinator deciding both retirement and abort.

Readers see one projection per member: which one is the member's durable state. The PKF resolver
ignores the inventory's retired paths while both projections are on disk.

Measured (`proto/review3/transitions/`), each failure reproduced on 0.6 first: an occupied destination
is refused before anything moves (0.6 overwrote it and rollback deleted it); 0.6's schema upgrade
fails on `NEW.seq` and its trigger breaks a table rename, and r7's upgrade works on both; a carrier
relocation with an offline phone lost 3 of 3 edits and logged 5 false deletes in 0.6, none in r7; a
type rename resumes cleanly after a crash at any of 31 points and rolls back byte for byte at all 27
points before retirement; 1,200 random histories, 1,140 with a crash at every phase and 300 aborts
have 0 violations (0.6: 300 of 300 broke); a pinned backup restores one consistent generation in 25
of 25 trials with a 4 ms lock.

**In carrier mode** the engine offers relocation only as an explicit conversion until a test on a
real carrier passes (PKF §21.6).

## 9. The Obsidian host and plugin

- **Writes** go through `Vault.process` for files open in Obsidian's editor, so the plugin and the
  editor never overwrite each other; everything else goes through the native engine's custody
  protocol. The plugin never uses `vault.modify` after a read, and never uses `processFrontMatter` on
  PKF records, which re-serialises the whole header.
- **What Obsidian does to records** is the `obsidian` profile (PKF §20), tested in the real app
  (`proto/obsidian/`).
- **The index** follows Obsidian's events for files. The engine's own index is used for table records,
  part links and the PKF resolution results, which Obsidian does not compute.
- **Table collections**, invisible to Obsidian's core, get record, grid, table and board views, link
  handling on click and hover, search and a switcher covering both encodings, and a backlinks panel
  from the engine's graph. Bases cannot show them: its rows are files only.
- **Editing table rows** happens only in the plugin's own editor view, backed by the engine. 0.6's
  checkout into `plainkeep/open/` is removed: it put draft bytes into the shared tree, where a carrier
  copied them to every device.
- **On a phone** (PKF §16.7):
  - rows are read from an in-memory SQLite built from snapshot chunks plus every retained operation
    outside their coverage; the WebAssembly is inlined in the plugin, because fetching a file from the
    plugin folder fails on iOS;
  - edits become log segments, written aside and renamed; Markdown edits go through `Vault.process`;
  - a save is shown as *written*, *received* or *covered*, never as *durable*, because the mobile
    adapter cannot flush;
  - a phone that finds its own log went backwards rejoins as a new member;
  - pending work is flushed on `visibilitychange: hidden`, because Obsidian has no pause event;
  - plans with dependent steps (a rename with link rewrites) become proposals for a desktop, because
    the phone cannot keep custody;
  - nothing relies on IndexedDB or OPFS surviving.
- **A quiet vault root** (PKF §3): the plugin hides `plainkeep/` from the file explorer as a
  reversible preference, adds it to Obsidian's Excluded files, and opens Home when the vault opens.
- **The compatibility oracle.** In CI, the Obsidian CLI opens the conformance fixtures with the app
  running; the engine must report Obsidian's results for the `obsidian` profile and the PKF results
  for conformance.

## 10. Cross-cutting engineering

| Concern | Decision |
|---|---|
| Configuration | Shared, in `plainkeep/`: the manifest (format, epoch, profiles, sync mode, timezone), module requests, members and transitions. Device-only, in `.plainkeep/engine/<context>/` or user config: grants, providers and credential references |
| Persistence | `.plainkeep/engine/<context>/` holds the index (rebuildable), the plan journal, custody, sync state and module state (durable), the lock, and this device's member id. A `.plainkeep/` made by another member is set aside, never opened; this copy joins as a new member |
| Errors | A **refusal** (a rule was broken; it says which and how to fix it) and a **failure** (something broke; it says what) are never mixed. Contested steps and conflicts are neither: they are kept and reported |
| Versioning | Files, each profile, the kernel API and the module API move independently |
| Security | Requests in the vault, grants on each member, checked at dispatch, bound to the provider configuration; taint per module instance; publish all or nothing; credentials outside the vault. Actors are attribution until membership carries keys |
| Observability | Vault changes go to the journal. Engine activity goes to a machine-local log. Conflicts, refusals, contested and partial plans, late writes, suspect bytes and missing records go to the review queue |
| Testing | Shared vectors with three codecs, the differential corpus, crash tests at every checkpoint on four file systems, the operation-log and transition histories, the two-machine harness, the Obsidian oracle, sandbox fixture modules, the extraction suite, fake providers, a fixed clock |

## 11. Hosts

| Host | Supplies | Notes |
|---|---|---|
| CLI | Native store with custody, watcher and queue, `flock`, rusqlite, process holders | Every module available |
| Own app (Tauri) | The same, in the backend | One engine; windows are views |
| Obsidian plugin | `Vault.process`, Obsidian's events; the native engine as a child process on desktop | Mobile: read-only in-memory SQLite; writes are log segments; plans with dependencies become proposals |
| MCP server | Through the CLI or a binding | Search, context with tokens, plan, validate, review |
| Agent with nothing installed | — | Writes plan JSON, or a `pk_inbox` row; any host applies it |
| Scheduler | — | Calls the CLI's due-workflow command |

### 11.1 The editor API

What a new editor needs from the engine, in every binding:

| Call | Meaning |
|---|---|
| `snapshot(scope?, min_freshness?)` | A consistent read view with its token, generation and freshness; with `min_freshness`, it waits until the scope is fully reconciled (§4.7) |
| `resolve(link, from)` | A target, `ambiguous` with candidates, or `missing` with a reason (`needs-path` with hints); plus, under the `obsidian` profile, what Obsidian would show |
| `query(filter, page)` | Records and rows, the same in both encodings, paginated by a cursor that lives as long as its snapshot |
| `subscribe(since)` | A resumable stream of changes, ordered per record; a `gap` event when the stream cannot resume, after which the editor takes a new snapshot |
| `preview(plan)` | The effect of a plan before it runs: files, rows, links rewritten, refusals, and which steps could be contested |
| `commit(plan)` | Applies a plan whose steps carry the tokens the editor read. Returns *done*, *partial* (with the suspended steps and post-validation problems), or a refusal |
| `conflicts(id)`, `resolve_conflict(id, value, seen)` | The siblings, and the explicit resolution (PKF §16.6) |
| `capabilities()` | What this host and volume can promise (§4.2) |

- **Tokens.** Every read returns, and every write takes, an opaque token: id, revision, placement and
  epoch (PKF §15.3). One token replaces separate revision, path and generation checks.
- **Idempotency keys** are scoped to a principal and an operation, and dedupe on one device. Across
  devices, duplicates are prevented by deterministic ids (PKF §13).
- **Cancellation** reports whether the operation ran, did not run, or is unknown. A job has one owner;
  a caller's timeout does not stop it.

This API comes before the WebAssembly module ABI: third-party modules stay native until another host
can enforce the same grants, limits, taint and cancellation.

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
  core, the Python prototype, and the JavaScript codec check. A generated differential corpus
  (160,000 documents and 30,000 row forms) runs beside it. It found the character-rule
  disagreements that the 24 hand-written vectors had missed.
- **Crash tests** kill a real process at every checkpoint of a plan and of a transition, on APFS,
  HFS+, FAT32 and exFAT.
- **The operation-log and transition histories** run randomized multi-member histories with
  carriers that reorder, duplicate, rewind and drop, with branch switches, restores, retirement and
  crashes, and check convergence, that no write is lost, that nothing is deleted without a delete
  operation, and that no record is ever visible twice.
- **The Obsidian oracle** compares link graphs and Bases result sets with the real app.

## 14. Build plan

One developer with agents. Each milestone ends with tests that must pass, not with a feature list.

| # | Milestone | Exit tests | Prototype status (verification run) | Estimate |
|---|---|---|---|---|
| M0 | Spec Core and vectors; Rust codec with Python and WebAssembly builds | Rust, Python and JavaScript codecs agree on every vector and on the generated corpus; seal and link-resolution vectors | Done as a prototype. After the PKF 0.4 character rules, all codecs agree on 34 vectors and 190,000 generated inputs with 0 disagreements: Rust native, WebAssembly (70 KB) and PyO3 (367 MB/s), and JavaScript | 1 week |
| M1 | Kernel on files: custody store, plans, index with the dirty queue, validation, CLI (search, context, plan, apply) | Crash tests at every checkpoint on four file systems, including across implementations; editor-race and held-descriptor tests; 10k-note benchmark meets §4.7 with the one-flush policy as the default | Rust prototype meets every §4.7 target and passes the crash tests. Left: contract validation, the CLI, the FSEvents watcher and platform locks | 4–5 weeks |
| M2 | `knowledge` module (port of pk2), skill and MCP | pk2's 27 behavioural tests as conformance cases; labeled gate evaluation recorded | Unchanged | 3–4 weeks |
| M3 | Obsidian plugin on files, desktop and mobile | Oracle: identical link graph and `base:query` results on the fixtures; Obsidian write fixtures parse with unchanged hashes; `.base` links fixed after an Obsidian rename; writes through `Vault.process` under a live editor; the mobile path writes only segments | Oracle harness built and run against the real app; 13 differences turned into spec rules | 4–5 weeks |
| M4 | Table store with the guard and inbox, transitions, SQL views, table views in the plugin | Transition histories and crash tests; foreign writes refused; 100k-record mixed-vault acceptance test | Rust: 100k rows index in 1.96 s; relocation of 20k records takes 8.5 s and 5.9 s with hashes verified | 3 weeks |
| M5 | Sync: the operation log over SSH and through a carrier, two machines and a phone, then object storage | The log histories ported to Rust; the two-machine scenarios rerun on the log; a real carrier and a real phone | Two real machines converge in 13 scenarios; four bugs fixed; state needs SQLite | 5–6 weeks |
| M6 | `media` and `capture` modules, extractors, previews | The media fit suite against real files; the extraction suite (CER, WER, determinism) with Vision, tesseract and whisper | Extraction suite built: 34 fixtures with ground truth, all engines measured | 3–4 weeks |
| M7 | Module ABI: first-party modules behind grants, then WebAssembly third-party | Over-budget and out-of-grant fixture modules are stopped while a commit completes | wasmtime prototype passes 15 tests, including host-time budgets and the outer timeout | 4–6 weeks |

That puts M0 to M5, a usable synced vault in files and rows on desktop and phone, at roughly five
months. M6 and M7 follow. The verification run retired the technical unknowns it covered. What is
left is engineering, and the risks listed in §15.

## 15. Open questions

| Question | Kind |
|---|---|
| The log and transitions on real carriers: Obsidian Sync, iCloud, Syncthing, Dropbox, git | test |
| The new phone protocol on a real iPhone and Android; FTS5 build size and speed on a phone | measurement on a device |
| Linux and Windows: `renameat2`, `ReplaceFileW`, open-file holders, NTFS change time; network shares | test |
| Real power loss during plans and transitions | test |
| Real editors and memory-mapped writers against custody; custody growth over weeks | measurement |
| Two engines writing one vault at once | test |
| Authenticated members and actors, so attestations and grants can be trusted between people | design |
| A 100,000-record mixed vault in Rust: cold start, catch-up after a gap, concurrent writers | measurement |
| One `vault.sqlite` for all table collections (current) or one per collection | decision |
| Body register: siblings (current) or a text CRDT, and when | decision |
| Diarization: no tested engine produced speaker turns | research |

## 16. Changes from revision 6

All answer the [third review](../pages/17-codex-review.md), as decided and tested in the
[response](../pages/17-review-response.md) and `proto/review3/`.

| Change | Why |
|---|---|
| **One custody protocol** for replace, remove, move and create; custody released only when unchanged, re-hashed, and held open by no process; late writes imported | An edit through a descriptor held across a relocation was lost in 8 of 10 cases; removal lost up to 391 of 1,500 saves; release by time lost 24 of 24 late writes |
| **Plans as dependency graphs**: rewrites held by id, suspension of dependents, rebase after a move, post-validation, *partial* outcomes | Link rewrites reached the wrong record in 5 of 5 cases, and the moved record lost its id |
| `mutate(step)` replaces `replace_if` and `remove_if`; a `Processes` host interface; the probe tests no-replace onto a free name; FAT32 and exFAT write in place and say so | Two fallbacks destroyed editor saves on FAT (up to 90 of 500); nothing can be both lossless and free of partial reads there |
| **The operation log** replaces the ledger and row segments; observation rules for absences; context from `.git/HEAD`; peer repair; membership and rejoin | A branch switch logged 100 tombstones; a late rename lost 50 of 50 notes; 35 of 1,000 histories diverged without peer repair |
| **Transitions** for relocation, renames, upgrades and backups, with per-member activation and acknowledged retirement | 0.6's random histories broke an invariant in 300 of 300; r7's in 0 of 2,640 |
| **Engine-only table writes**, the inbox, tokens, the name registry, the schema fingerprint; `dirty` and `seq` removed | A key change went unnoticed; the `NOCASE` index got names wrong both ways |
| **Grants at dispatch**, epochs computed from the log, provider configuration digests, an opt-in lease, taint per instance | A queued call ran after a revocation; per-call taint leaked through instance memory |
| Row editing only in the plugin's view; the phone promises *written*; plans with dependencies are proposals on a phone | Draft bytes reached every device through the carrier; the mobile adapter cannot flush or keep custody |
| Device state keyed by context; a dirty-path queue; freshness on request; the editor API with tokens, partial outcomes and scoped idempotency | The review's large-vault and editor findings |
| Text corrected where r6 contradicted itself: §4.4 no longer says "atomic rename", §7 no longer says "greatest body", §10 no longer calls requests grants, §6.1 no longer lets modules write under `plainkeep/` | The review's second pass |

## Changes from revision 5 (in revision 6)

| Change | Why |
|---|---|
| Replacing a file is an exchange that returns the displaced bytes; displaced files are retained and swept; create-if-absent by `link()` | The review's finding 1: an editor's save could vanish after the last check. Measured: 0 lost with the exchange, up to 1,761 of 2,000 without |
| A capability probe per volume, with a weaker mode where the file system lacks exchange, hard links or a reliable `ctime` | The exchange works on APFS only; HFS+, FAT32 and exFAT refused it |
| Reconcile signature with `ctime_ns` and inode; three availability states; catch-up budgets | Size and mtime missed 1,000 of 1,000 disguised edits |
| One sync owner per encoding; scan before each exchange; the ledger; explicit restore, revert, fork, reconnect, import and retire | Findings 3 and 4; tested over 2,400 random histories |
| Relocation as an authority transition with authority in `pkf_meta`, an overlay for readers, and per-batch locking | Finding 2; 1,240 crash-and-edit cases passed |
| Row placement in the compare-and-swap; the `seq` counter | Finding 11 |
| Grants made per device and bound to the artifact, capability and provider | Finding 7 |
| Rows edited in a plugin view; per-device checkouts | Finding 10 |
| The editor API (§11.1) before the WebAssembly module ABI | The review's advice on primitives for editors |

## Changes from revision 4 (in revision 5)

| Change | Why |
|---|---|
| Every engine file moves: `vault.sqlite` to `.plainkeep/vault.sqlite`, `.pk/` to `.plainkeep/engine/`, `_sync/` to `plainkeep/sync/`, `_open/` to `plainkeep/open/` | PKF 0.5 §3: shared files in `plainkeep/`, device files in `.plainkeep/`, nothing else at the root |
| Module approvals become records in `plainkeep/modules/`; vault-wide settings stay in `plainkeep/vault.md` | Every copy, the phone included, must enforce the same grants; records merge like any other |
| Device id in `.plainkeep/engine/`; a foreign `.plainkeep/` is set aside and rebuilt | iCloud and Dropbox copy dot-folders; reusing another device's change counters loses data silently (PKF §18) |
| The knowledge module's linking type is `hub` (`hubs/`); its operation is "add to a hub" | PKF 0.5 renamed `map` to free the word for geographic maps |
| The plugin hides `plainkeep/`, excludes it from search, and opens Home on start | Obsidian has no setting that keeps a folder out of its explorer, and lists folders before files |

## Changes from revision 3 (in revision 4)

All from the [verification run](../pages/11-verification-run.md).

| Change | Evidence |
|---|---|
| Mobile never rewrites `vault.sqlite`; rows are read in memory and edits become `_sync/` segments | iOS file APIs write in place; Capacitor's rename deletes first; suspension aborts transactions; browser storage is best-effort |
| Desktop plugin runs the native engine as a child process, or the WebAssembly build | Node is available on desktop; one engine everywhere |
| Durability: one full flush per commit, barriers for ordering, one flush per bulk changeset | macOS `fsync` doesn't flush; full flush costs 3 ms; 137 s against 5.9 s for a relocation |
| §4.7 targets restated per path, with measured results: reindex < 5 ms and search < 15 ms (tighter), durable commit < 15 ms (split out); FTS5 chosen | The Rust prototype: reindex 2.1 ms, search 6 ms, durable commit 10.1 ms |
| Obsidian rows in the external-edit matrix: re-serialised headers are no change; `.base` links fixed after Obsidian renames | Oracle: whole-header rewrites, `.base` not updated |
| Plugin never uses `vault.modify` or `processFrontMatter` on PKF records; checkouts omit `type` | Oracle: lost text; `_open/` in Bases |
| Sandbox budgets: outer timeout, host-call and host-time budgets, boundary bytes; queued commits; structural privacy; virtual clocks | Sandbox prototype: epochs miss blocked calls, fuel misses host time, declared ids bypassable, spam slows commits |
| Sync: random sessions, deletes take dots, range-set version vectors, digest check, crash journal, SQLite state, the exchange folder | Two-machine test: silent loss with a reused session, invisible deletes, JSON state too slow |
| Default extractors and the iOS rule for unsupported languages | Extraction suite |
| Build plan with prototype status; M0 shortened, M3 widened to mobile | Verification run |

## Changes from revision 2 (in revision 3)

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
