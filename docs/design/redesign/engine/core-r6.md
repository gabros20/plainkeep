---
doc: core-r6
title: "Core r6 · plainkeep-core engine design"
kind: engine
status: superseded
superseded_by: core-r7
supersedes: core-r5, page-06, page-07
date: 2026-11-27
---
# Core r6 · plainkeep-core engine design

**Status:** superseded by [Core r7](core-r7.md) · **Date:** 27 Nov 2026 · **Supersedes:** [Core r5](core-r5.md), [Page 06 · The engine](https://claude.ai/artifact/FiCGECKvchYshaYpF266Nx), [Page 07 · Modules and sync](https://claude.ai/artifact/GtK3qEEePKtMzkYvCitBoo)

**See also:** [PKF 0.6](../spec/pkf-0.6.md) · [Page 15 · Response to the second review](../pages/15-review-response.md) · [Page 16 · Format 0.6](https://claude.ai/artifact/TuLTHonQGEGttdrZmke68i)

- Revision 3 answered the [first review](../pages/10-codex-review.md); revision 4 folded in the
  [verification run](../pages/11-verification-run.md); revision 5 moved every engine file into
  `plainkeep/` and `.plainkeep/`.
- This revision answers the [second review](../pages/15-codex-review.md), as decided and tested in
  the [response](../pages/15-review-response.md) and `proto/review2/`. It implements
  [PKF 0.6](../spec/pkf-0.6.md). §18 lists what changed.

Prototypes:

| Folder | Covers |
|---|---|
| `proto/kernel/` | Python reference, 20 tests |
| `proto/rust/` | Rust codec, kernel and benchmarks |
| `proto/sandbox/` | wasmtime modules, 15 tests |
| `proto/obsidian/` | The real-Obsidian oracle |
| `proto/sync2/` | Two machines |
| `proto/extract/` | OCR and speech |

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
| `Database` | `open(path)`: a SQLite handle on `.plainkeep/vault.sqlite` and on `.plainkeep/engine/` state |

How each host implements them:

| Host | `replace_if` | `Lock` | `Database` |
|---|---|---|---|
| CLI, own app (native) | Temp file, fsync, re-check the base, atomic rename, fsync the folder | `flock` on `.plainkeep/engine/writer.lock` | rusqlite |
| Obsidian desktop | `Vault.process(file, fn)`, which reads, checks and writes atomically with Obsidian's own editor | A lock file with a lease and a stale-holder check | The native engine as a child process when installed; otherwise the engine's WebAssembly build with Node's file system (temp file and atomic rename) |
| Obsidian mobile | `Vault.process` for Markdown | In-process (one process) | **Read-only** in-memory SQLite (WebAssembly, inlined in the plugin) loaded from `.plainkeep/vault.sqlite`. Writes go only to new segment files in `plainkeep/sync/` (§8), never to `vault.sqlite` in place |

**Why mobile never rewrites `vault.sqlite`.** In the research:
- The only file APIs a plugin has on iOS write in place.
- A rename over an existing file is delete-then-move in Capacitor's file plugin.
- iOS gives an app about five seconds after it is backgrounded, then suspends or kills it without
  notice.
- IndexedDB transactions in flight are aborted when the app is suspended (Self-hosted LiveSync
  #1366).
- OPFS and IndexedDB storage is best-effort and can be evicted.

A new, self-checking segment file is the only write that a kill at any instant cannot corrupt.
**Measured on an iPhone** (`proto/ios-probe/`):
- A force-quit during `writeBinary` left a torn file (4 of 8 MB). The swap protocol and the segment files stayed
  complete.
- A 26 MB database writes in 287 ms and reads in 21 ms.
- `rename` refuses to overwrite, but `copy` overwrites silently, so the engine never uses `copy` as a commit step.
- OPFS works but is not persisted, so it is at most a cache.
- sql.js has no FTS5, so the plugin bundles an FTS5 build of SQLite.

**Capabilities per volume.** What the engine can promise depends on the file system, not on the
operating system, so the engine probes each vault's volume on open, in `.plainkeep/engine/`, and
records the result:

| Probe | APFS | HFS+ | FAT32, exFAT | Network shares | What changes without it |
|---|---|---|---|---|---|
| Atomic exchange | yes | no (ENOTSUP) | no (ENOTSUP) | varies | Single changes check then rename and may lose a save in the window; bulk changes become proposals the user applies |
| Hard links | yes | yes | no | varies | Create-if-absent uses `O_EXCL`, so a reader can see a partial file (about 85,000 partial reads in the test, against 0 with `link()`) |
| `ctime` changes on every write | yes | yes | no (unchanged after 2.1 s) | varies | Change detection hashes instead of trusting the signature |

Measured with disk images on macOS; Linux and Windows are from documentation and are probed the
same way. The Windows `st_ctime` that Python reports is creation time; the engine reads the NTFS
ChangeTime instead.

### 4.3 Record stores

One interface, two implementations: `scan()`, `get(id)`, `current_rev(id or path)`, and a
compare-and-swap `apply(change)` that returns *applied* or *base mismatch*.

- **Files.** One canonical Markdown file per record, written through `replace_if`.
- **Table.** One row per record in `.plainkeep/vault.sqlite`: `UPDATE … WHERE id = ? AND rev = ?`, or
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
4. **Log the intent** durably in `.plainkeep/engine/txlog.sqlite`, with the full target of every change.
5. **Table changes** in one SQLite transaction, each as compare-and-swap.
6. **File changes** one by one: write a temp file, re-check the base, then an atomic rename.
7. **Mark the intent done**, update the index, release the lock.
8. **Recovery** replays steps 5–7 for a pending intent. For each change:
   - it is already at its target: skip it;
   - it is still at its base: apply it;
   - it is anything else (someone edited it in between): write the target as a **conflict copy**.

   Recovery is idempotent: running it twice changes nothing the second time.

Guarantees:
- **Nothing is lost.** After step 4 every change ends up applied or kept as a conflict copy.
  Replacing an existing file is an **exchange that returns the displaced bytes**: macOS
  `renamex_np(RENAME_SWAP)`, Linux `renameat2(RENAME_EXCHANGE)`, Windows `ReplaceFileW` with a
  backup name. The engine hashes the displaced file. If it equals the base, the file is retired.
  If not, someone wrote in the window, and the displaced bytes become a conflict sibling. Measured
  on APFS over 2,000 races per case: the old check-then-rename lost up to 1,761 editor saves; the
  exchange lost none.
- **Displaced files are retained, then swept.** An editor that holds a file descriptor open and
  writes after the exchange writes into the displaced file. No fixed grace period catches every
  such write (a 500 ms grace covered writes up to about 250 ms), so displaced files stay in
  `.plainkeep/engine/displaced/` until a later sweep, which re-hashes them first. The promise is
  "never lost, unless a writer holding a file open outlives the retention period".
- **New files** are created with create-if-absent: `link()` from a written temporary where the
  file system has hard links, otherwise `O_EXCL`.
- **No half state survives.** A crash at any point leaves an intent that recovery finishes. While an
  intent is pending, readers through the engine are told a commit is in progress; they never see
  half of it.
- **File-level readers** (Obsidian, grep) can see some files of a changeset before others, but never
  a half-written file.

Tested by killing a real process at every checkpoint (after the intent, after the table
transaction, after each file), then recovering twice. This is done for a mixed files-and-rows
changeset and for moving a collection in both directions. Everything ends applied, with no
duplicates and unchanged content hashes, and a second recovery is a no-op. The Python prototype and
the Rust port pass the same crash tests. A commit killed in one recovers correctly in the other.

**Durability on macOS, measured.**
- `fsync()` does not flush the drive's cache. `F_FULLFSYNC` does, at about 3 ms each, and Rust's
  `File::sync_all` uses it.
- `F_BARRIERFSYNC` orders writes for about 0.3 ms.

The commit protocol therefore uses one full flush per commit, on the intent, because recovery
replays from it:
- table and file writes are ordered behind barriers;
- the done mark is written after a barrier and not flushed, because recovery is idempotent;
- a bulk changeset (an import or a relocation) flushes once at the end, not per file.

Measured on 10,000 notes:

| Mode | One commit, p95 | 1,000-file changeset |
|---|---|---|
| Plain `fsync` | 2.8 ms | |
| One full flush plus barriers (the default) | 10.1 ms | 517 ms |
| A full flush on every step | 20.1 ms | 6.3 s |

Relocating 20,000 records back to files took 137 s with a full flush on every file, and 5.9 s with
one flush at the end.

### 4.5 Edits from outside the engine

| Who | How it is caught | Outcome |
|---|---|---|
| Obsidian's editor | Writes go through `Vault.process`, atomic with the editor | Never overwritten; a base mismatch is a refusal or a conflict copy. Tested: `Vault.process` merged with unsaved editor text 4 of 4 times. `vault.modify` after a stale read lost the user's text, so the plugin never uses it |
| Obsidian re-serialising a header (a Properties edit, a Bases edit, or a rename of a file the record links to) | Content hash unchanged | No change. The file is not rewritten back to canonical bytes. If a value changed, as with non-portable numbers, lint reports it (PKF 0.4 §5) |
| A rename made in Obsidian | Same `id` at a new path | Recorded as a rename. The engine rewrites the links Obsidian leaves behind, in `.base` files |
| Another editor saving between the base check and the write | The base is re-checked immediately before each rename (step 6) | The editor's text stays; ours becomes a conflict copy (tested) |
| Another editor saving in the microseconds between that re-check and the replace | The exchange hands back the displaced bytes, and they differ from the base | The editor's text is kept as a conflict sibling. Where the volume has no exchange (§4.2), this remains a residual risk |
| A stale editor buffer saved over an engine write | The watcher sees a change whose content equals the pre-commit version | Flagged as a "reverted engine change" for review, offering to reapply |
| A SQL tool writing a row | `dirty` or a `rev` mismatch | Re-validated and re-indexed; plans against the old revision are refused (tested) |
| A SQL tool writing during a commit | The row compare-and-swap fails | Its write stays; ours becomes a conflict copy (tested) |
| `git checkout`, a sync tool, a backup restore | Watcher events plus reconcile; content equal to a known revision | A known revision is a revert, not an edit: a deleted record is not resurrected, a live record keeps its newer value as a sibling, and a review item is raised (PKF §18.4) |

### 4.6 Writers and processes

Any number of processes may embed the engine: the CLI, the app with several windows, the Obsidian
plugin and an MCP server. Only one writes at a time; the lease is held only for the length of a
commit, not for a session. After each commit the txlog's sequence number advances, and other
processes refresh their index from it, so **no daemon is needed**. An app with several windows uses
one engine instance in its backend and gives its windows views, not engines. Opening and upgrading
the stores also happens under the lease; without that, two processes starting together fail with
"database is locked" (found by the two-writer test).

### 4.7 Index

- A projection in `.plainkeep/engine/index.sqlite`: records, links, backlinks, unresolved and ambiguous links,
  properties and full-text rows. It can always be rebuilt from the stores.
- **Staying correct.**
  - It applies watcher events and resumes from the platform's event id after a restart.
  - It reconciles on start, on a timer and when the app regains focus, comparing each file's
    signature `(size, mtime_ns, ctime_ns, inode)` and hashing on any difference. `ctime` catches a
    same-size edit whose mtime was put back: size and mtime missed 1,000 of 1,000 such edits on
    APFS, and `ctime` caught all of them. Where the volume probe shows `ctime` is not reliable, the
    engine hashes.
  - **Three states.** A file is *present*, *unavailable* (a macOS dataless placeholder with
    `SF_DATALESS`, an iCloud `.name.icloud` stub, an unmounted folder) or *missing*. Only a missing
    file can become a delete, and only through the ledger rules (PKF §18.4).
  - **Catching up** starts from the cached snapshot, shows how fresh it is, and reconciles in
    bounded batches. A watcher overflow forces a full reconcile. Budgets at 100,000 records:
    first useful view in under 300 ms from the snapshot, catch-up in under 5 s, peak memory under
    600 MB on desktop. The Rust prototype's warm open with reconcile at 100,000 rows took 1.96 s.
  - A conformance check compares a full rebuild with the live index.
  - A type or alias edit re-resolves only the records that depend on it, through stored maps.
- **Targets**, with the Rust prototype's results on a generated 10,000-note corpus (40 MB,
  5.6 links per note). The prototype was measured on an M3 Pro shared with other jobs (load average
  about 4.5), so the results are upper bounds:

  | Measure | Target | Rust prototype |
  |---|---|---|
  | First index, fresh process | under 2 s | 1.31 s (scan and hash 118 ms; SQLite and FTS5 load 1.18 s); 209 MB peak |
  | Warm start (open, reconcile, first query) | under 100 ms | 42 ms |
  | Reindex one file after a save | under 5 ms at p95 | 2.1 ms |
  | One durable commit | under 15 ms at p95 on macOS | 10.1 ms (§4.4) |
  | Search, FTS5 | under 15 ms at p95 | 6.0 ms; prefix queries 11.9 ms; 100k rows 5.2 ms |
  | 100,000 table rows, first index | under 3 s | 1.96 s, 502 MB peak |
  | Dropped events | none, after reconcile | not yet measured |

- Full text uses SQLite FTS5 rather than tantivy. It meets every target, it is one engine on every
  host including WebAssembly, and it keeps the index a single SQLite file.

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
- keep device state in `.plainkeep/engine/<module>/`, and state every copy needs in
  `plainkeep/<module>/`, as records;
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
budget: {fuel_per_call: 2e8, wall_ms: 200, host_calls_per_call: 20000, host_ms_per_call: 100,
         hostcall_mb: 16, memory_mb: 256, queue: 1000, commits_per_minute: 60}
clock: false                           # true: real clocks and now(); default: virtual clocks
events: [created, changed, deleted, renamed]
config: {blend_weight: number, chunk_words: number}
```

The host shows the manifest before enabling a module and again when an update asks for more. A
module gets only what its manifest lists. `send` lists the types whose content may go to that
provider, and `remote_ok: false` keeps it on local providers only.

**Grants are made on each device** (PKF §12). `plainkeep/modules/<name>.md` is a request that
syncs; it grants nothing. An effective grant lives in `.plainkeep/engine/grants.sqlite` and is
created only by a local person (or, later, a signed team policy). It is bound to the module
artifact's SHA-256, the capability and the provider. A new artifact hash, a new provider, or a
synced revocation cancels it. A re-approval records the revocation ids it has seen, so it beats a
revocation without trusting any clock. Requests from different copies combine with deny on
conflict. Tested as a 480-row truth table (`proto/review2/rules/`).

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
- **Commits are queued, not taken.** `stage-write` hands a changeset to the kernel's own committer,
  with a per-module commit rate limit.
  - While a module spammed writes on its own thread, unrelated commits slowed from 0.2 ms to up to
    159 ms.
  - `query` is bounded: a result cap, a scan budget, and a snapshot read that holds no lock.
- **Privacy is structural.** A module holding any `remote_ok` send grant cannot read private
  records at all. Checking the record ids a module declares when sending was bypassed by leaving
  them out. Per-call taint caught that case, but a module can launder data through its own state.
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
| media | The `media` profile: seals, captured files, derived data with provenance and the re-extraction rule (PKF 0.6 §16), previews, part readers (tldraw, Excalidraw JSON, SQLite schema, EPUB, STL) | extractor | propose | rebuildable |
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
- upsert by `external_ids`, so re-running never duplicates;
- keep cursors as durable state;
- write through changesets;
- never transmit (outbound actions produce drafts).

## 7. The sync module

PKF's `replication` profile fixes how concurrent values combine. This module moves them.

- **Who carries what** (PKF §18.1). With `files_sync: carrier`, the vault's file-sync service owns
  Markdown and assets: the engine writes no segments for them, applies what arrives as edits from
  outside with echo detection, and folds the service's conflict files into PKF siblings. With
  `files_sync: plainkeep`, the engine carries everything and each device writes its own files.
  Rows and the deletion ledger always travel as segments. Tested with Obsidian-Sync, Syncthing and
  iCloud behaviour: 0 violations in 2,400 random histories, against 497 of 900 when files were
  carried both ways.
- **Scan before every exchange**, and log a delete for every record whose file is missing.
  Without it, deletes made while the engine was not running reached no ledger: 174 of them in 600
  histories, and up to 17 came back silently.
- **The ledger, restore, revert and retirement** follow PKF §18.4. Old bytes coming back go to
  `.plainkeep/engine/trash/` with a review item. The operations `restore`, `fork`, `reconnect`,
  `import`, `revert` and `retire` are explicit verbs.
- **Known limits, reported for review rather than hidden:** a delete made while a device's state is
  lost cannot be honoured in `plainkeep` mode; a restored file edited before the next scan is an
  edit of old content.

- **Model.** The proven model of Syncthing (version vectors per file, conflict copies), applied per
  record with finer parts. Each record is a small causal CRDT:
  - one multi-value register per header key;
  - one for the body;
  - a grow-only set per append-only section;
  - an enable-wins existence flag.

  Each write carries a **dot** (session, counter). Joining states is commutative, associative and
  idempotent, so duplicated, reordered or dropped deliveries cannot make copies disagree.
- **Sessions.** Every engine start takes a session id from a random source, never from anything a
  backup could restore. A copy restored from a backup therefore never reuses a dot.
  - The two-machine test restored the Mac mini from a backup without a new session.
  - Where a reused dot met a different value for the same field, it was refused (`DotReused`).
  - Where it named a different record, it was **invisible**, and incremental syncs never delivered
    the record.
- **Deletes take a dot,** like any other change. The in-memory simulation shipped whole states, so
  it missed that a delete was invisible to version vectors.
- **Version vectors are range sets** per session, not maxima.
- **Every exchange ends with a digest check** of the exchanged records, falling back to full state
  on a mismatch.
- **Materialising files** goes through a crash journal. Without one, a crash between writing a
  file and recording it made the next scan silently resolve a conflict.
- **External edits become writes.** An edit made in Obsidian, by git or by a SQL tool is diffed
  against the record's last known state and recorded as a write with a new dot.
- **Showing the result** is a pure function of the state (PKF §18): the greatest value per key, the
  greatest body at the path, the other bodies as deterministic conflict copies. Every copy writes
  identical files.
- **Deletions** are an existence flag plus the journal line with the id, so a copy that was away for
  a year still learns about them.
- **Files** move whole, by hash, in chunks, and can stay remote until opened. A SQLite file is never
  copied as a file: rows are records.
- **Transports.**
  - SSH or a plainkeep server: bundles of changes.
  - The **exchange folder** `plainkeep/sync/` (PKF 0.6 §18.5): immutable per-copy segment files, carried by
    any file-sync service the user already has (iCloud, Dropbox, Syncthing, Obsidian Sync with
    "Sync all other types" on).
  - The same folder is how the Obsidian plugin on a phone hands its changes to every other copy.
- **The sync state** is kept in SQLite, not JSON. With JSON state, an incremental sync of a
  10,000-record vault took 4.5–7.6 s, almost all of it loading and saving the 15 MB state. The ssh
  round trip was 36 ms.
- **Losing sync state** (`.plainkeep/engine/sync`) costs no data. The engine rebuilds the state from the files
  under a new session. Equal values on two copies collapse into one; differing values become
  visible conflicts.
- **Later: text merging.** Concurrent body edits are kept as conflict copies today. A text CRDT
  (Loro, or Automerge) can replace the body register for real-time co-editing in the app, behind
  the same interface. The hard case to test first is turning a whole-file save from an editor into
  CRDT operations.

Tested two ways.
- **Simulation:** 60 random three-copy schedules, plus 60 with restores from backup. Together they
  cover 6,815 writes, 723 deletes, 313 restores, 63 conflict copies and 92 keys with concurrent
  values, with duplicated deliveries. All copies converge to identical state and files, and without
  restores no write that was not superseded is lost.
- **Two real machines** (`proto/sync2/`): this Mac (ARM, Python 3.12) and a Mac mini (Intel,
  Python 3.9) over Tailscale SSH, editing real files offline. 13 scenarios pass:
  - disjoint edits, key and body conflicts, edit against delete, append-only sections;
  - a relay A↔M↔C, where A and C never talk to each other;
  - 8 corrupt bundles refused, and kills at three points;
  - restore from backup, clock skew of years, and ssh killed mid-stream;
  - 160 random rounds that matched an independent oracle with 0 lost writes;
  - identical hashes on all codec vectors on both machines.

  It found four bugs in the prototype's `sync.py`, now fixed:
  - list values crashed materialisation;
  - mixed value types did not compare;
  - deletes took no dot;
  - conflict-copy names were not cut to length.

  Initial sync of 10,000 records took 13 s, with an 8.4 MB bundle (1.1 MB gzipped).

## 8. Table encoding and relocation

- **Moving a type between encodings is an authority transition** with one active generation.
  1. **Stage**: copy every source record into the target, marked staged and invisible. The writer
     lock is taken per batch, not for the whole move, so other writers wait milliseconds, not
     seconds.
  2. **Verify**: re-read every source revision. A changed source is staged again, up to three
     times; then the move stops with the source still authoritative.
  3. **Publish**: under the writer lock, in one SQLite transaction, write `storage:<type>` and the
     new generation to `pkf_meta`, make the staged records live, and delete the sources by
     compare-and-swap. If any delete fails, the publish rolls back and the move stays pending. The
     contract's `storage` key is updated afterwards as a mirror.
  4. **Recovery**: a crash before publish discards the staged records. After publish started, it
     finishes only if every source still matches, and rolls back otherwise.
- **Readers** see one generation: while a move is in flight they read through an overlay (sources
  not yet deleted, or staged rows not yet live) checked by a sequence lock before and after.
- **A collision at the destination** (a record with the same slug already there) keeps both: the
  moved record keeps its id, takes the slug `<slug>-<first 6 hex of its id>`, and a review item is
  raised. A record created in the old encoding after the publish is adopted into the new one by
  the next reconcile.
- Tested on the Python kernel over 1,240 cases (both directions, four kinds of concurrent change,
  every crash point, every phase), plus 120 double crashes and 22 real process kills, with no
  invariant broken. Before the fix, an edit during the move left the edited file outside the
  declared encoding in both directions. Power loss is still untested.
- **Row placement.** The table carries a `seq` write counter. The trigger marks `dirty` on any
  change to `header`, `body`, `slug` or `path` not made by the engine. A row compare-and-swap checks
  the revision, the path and the storage generation, so a path-only change is a real change.
- Owned files never move.
- Typed SQL views are created after a move.
- Hashes are equal across encodings (tested on 20,000 records).
- `.plainkeep/vault.sqlite` stays out of git. It is never synced as a file. Every service checked keeps the
  last modified copy of a whole file, and separating it from its `-wal` corrupts it. Version history
  comes from JSONL exports, and copies are kept in step by the sync module, through the exchange
  folder when a file-sync service is the transport.
- **Journal mode.** WAL for a vault on local disk. Rollback journal (a single file at rest) when
  the vault sits in a folder a file-sync service watches.
- **Compaction from a phone,** when no desktop ever applies its segments, uses a swap that survives
  a kill at any point without an atomic rename:
  1. write and verify `.plainkeep/vault.sqlite.next` (integrity check plus content hashes);
  2. remove the old file;
  3. rename the new one into place.

  On open, a missing `.plainkeep/vault.sqlite` with a verified `.next` is promoted.

## 9. The Obsidian host and plugin

- **Writes** go through `Vault.process`, so the plugin and Obsidian's editor never overwrite each
  other.
  - It merged with unsaved editor text in every test.
  - The plugin never uses `vault.modify` after a read, which lost the user's text.
  - It never uses `processFrontMatter` on PKF records, which re-serialises the whole header. The
    plugin writes canonical bytes through `process`.
- **What Obsidian does to records,** tested in the real app (`proto/obsidian/`):
  - Every Obsidian write re-serialises the header. A rename re-serialises every record that links
    to the renamed file. Formatting-only changes keep the content hash. Non-portable numbers are
    corrupted, which PKF 0.4 now forbids.
  - Obsidian counts header wikilinks, Markdown links and canvas links as backlinks.
  - It does not resolve `[[alias]]`, and does not update `.base` files on a rename. The engine
    rewrites links on its own renames, and fixes `.base` files after Obsidian's.
  - Excalidraw 2.29.4 keeps a PKF header byte-identical along with our own sections. It adds a
    `# Excalidraw Data` heading.
  - Canvas reformats on save and keeps unknown keys.
- **The index** follows Obsidian's events for files. The engine's own index is used for table
  records and part links, which Obsidian does not see.
- **Table collections**, which are invisible to Obsidian's core, get the items below. Bases cannot
  show them: the Bases plugin API (`registerBasesView`, since 1.10) renders rows that are files
  only. The plugin uses that API for its own views over file collections, such as a media gallery.
  - record, grid, table and board views;
  - link handling on click and hover;
  - search and a switcher covering both encodings;
  - a backlinks panel from the engine's graph.
- **Editing table rows.** By default rows open in the plugin's own editor view, backed by the engine:
  nothing is written to the shared tree. The optional native-editor checkout writes
  `plainkeep/open/<device-id>/<checkout-id>.md`, **without its `type` key**, and registers the
  checkout, with its base revision, in the txlog. Each device writes only its own folder and
  ignores the others.
  - Without `type`, Bases filters on `type` do not list the checkout. The real app showed that
    checkout files otherwise appear in Bases, search and the graph.
  - Each save is committed to the row by compare-and-swap. A competing change makes the save a
    conflict copy, and the editor is told.
  - On close the file is removed. After a restart, leftover checkouts are committed if their base
    still matches, and kept as conflict copies otherwise.
  - The folder is visible to Obsidian (dot-folders are not indexed at all), so links and backlinks
    work while a row is open.
- **On a phone:**
  - Table rows are read from an in-memory SQLite. The WebAssembly is inlined in the plugin, because
    fetching a file from the plugin folder fails on iOS.
  - The plugin loads `.plainkeep/vault.sqlite` with `adapter.readBinary`, which works on a dot-folder
    (measured on an iPhone). Practical up to tens of MB: a 50 MB
    `writeBinary` hangs on Android.
  - **States**: fresh, bootstrapping (newest verified snapshot, then later segments), ready,
    compacting. A save is **locally durable** once its segment is written aside, flushed and
    renamed into place; it has **reached a peer** when that peer's acknowledgement covers it. The
    in-memory database is the loaded image with this device's unacknowledged segments replayed on
    top, at every start too, so the phone always sees its own edits. Tested by killing the model at
    all 164 write points, 600 double kills and 400 random histories: no acknowledged save lost.
  - Edits become `plainkeep/sync/` segments, and Markdown edits go through `Vault.process`.
  - Pending work is flushed on `visibilitychange: hidden`, because Obsidian has no pause event and
    `onunload` may never run.
  - Nothing relies on IndexedDB or OPFS surviving.
- **A quiet vault root** (PKF 0.6 §3):
  - The plugin hides `plainkeep/` from the file explorer, the way community plugins hide folders;
    Obsidian has no API for it. `.plainkeep/` needs nothing: Obsidian ignores dot-folders.
  - It adds `plainkeep/` to Obsidian's Excluded files, so the manifest, segments and checkouts stay
    out of search, the graph and the switcher.
  - **Home.** Obsidian lists folders before files, so `Home.md` is always below every folder. The
    plugin opens Home when the vault opens (a setting, on by default), adds a ribbon button for it,
    and offers to add it to Bookmarks. The same works on a phone.
- **The compatibility oracle.**
  - In CI, the Obsidian CLI opens the conformance fixtures with the app running. The engine must
    report the same links, backlinks, unresolved links and `base:query` result sets.
  - It needs a runner with the app installed and a display.
  - The prototype harness (`proto/obsidian/check.py`) found 13 differences. All are now spec rules
    in PKF 0.4.

## 10. Cross-cutting engineering

| Concern | Decision |
|---|---|
| Configuration | Shared by every copy, in `plainkeep/`: the manifest `plainkeep/vault.md` (format, profiles, timezone, rule modes) and one record per approved module in `plainkeep/modules/<name>.md` (its grants as flat keys). Device-only, in `.plainkeep/engine/` or user config: providers and credential references |
| Persistence | `.plainkeep/engine/` holds the index (rebuildable), the txlog, sync state and module state (durable), the lock, and this device's id. On start the engine checks the id: a `.plainkeep/` made by another device (copied by iCloud, Dropbox or a restore) is set aside, never opened, and this copy rebuilds through replication. `plainkeep init` writes `.plainkeep/` into `.gitignore` and `.stignore` |
| Errors | A **refusal** (a rule was broken; it says which and how to fix it) and a **failure** (something broke; it says what) are never mixed. Conflicts are neither: they are kept and reported |
| Versioning | Format Core, each profile, the kernel API and the module API move independently |
| Security | Grants per module, per type and per provider. `sensitivity: private`. Sandboxed third-party modules. Credentials outside the vault |
| Observability | Vault changes go to the journal. Engine activity goes to a machine-local log. Conflicts, refusals, external edits and reverts go to the review queue |
| Testing | Shared vectors with three codecs (Python, JavaScript, Rust), a 190,000-input differential corpus, crash tests at every checkpoint, replication simulation and the two-machine harness, the Obsidian oracle, sandbox fixture modules, the extraction suite, fake providers, a fixed clock |

## 11. Hosts

| Host | Supplies | Notes |
|---|---|---|
| CLI | Native store, watcher or reconcile, `flock`, rusqlite | Every module available |
| Own app (Tauri) | The same, in the backend | One engine; windows are views |
| Obsidian plugin | `Vault.process`, Obsidian's events, a lease lock; hides `plainkeep/`; opens Home; on desktop the native engine as a child process or the WebAssembly build | Mobile: read-only in-memory SQLite; writes are `plainkeep/sync/` segments, written aside and renamed |
| MCP server | Through the CLI or a binding | Search, context with tokens, plan, validate, review |
| Agent with nothing installed | — | Writes plan JSON; any host applies it |
| Scheduler | — | Calls the CLI's due-workflow command |

### 11.1 The editor API

What a new editor needs from the engine, in every binding:

| Call | Meaning |
|---|---|
| `snapshot()` | A consistent read view with its generation and freshness |
| `resolve(link, from)` | The target, or `ambiguous` with candidates, or `missing` |
| `query(filter, page)` | Paginated records and rows, the same in both encodings |
| `subscribe(since)` | A resumable stream of changes; a `gap` event when the stream cannot resume, after which the editor takes a new snapshot |
| `preview(changeset)` | The effect of a change before it is made: files, rows, links rewritten, refusals |
| `commit(changeset, base)` | Compare-and-commit against the revisions the editor read; refused or turned into conflict copies otherwise |
| `conflicts(rid)`, `resolve_conflict(rid, value, seen)` | The siblings, and the explicit resolution (PKF §18.3) |
| `capabilities()` | What this host and volume can promise (§4.2) |

Every mutating call takes an idempotency key that is durable across devices, so a retried call
never applies twice. A job has one owner: a caller's timeout does not stop the job, so jobs are
cancelled explicitly. This API comes before the WebAssembly module ABI: third-party modules stay
native until another host can enforce the same grants, limits and cancellation.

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
- **Crash tests** kill a real process at every checkpoint of the commit protocol and of relocation.
- **The replication simulation** runs randomized multi-copy histories with restores and checks
  convergence and that no write is lost.
- **The Obsidian oracle** compares link graphs and Bases result sets with the real app.

## 14. Build plan

One developer with agents. Each milestone ends with tests that must pass, not with a feature list.

| # | Milestone | Exit tests | Prototype status (verification run) | Estimate |
|---|---|---|---|---|
| M0 | Spec Core and vectors; Rust codec with Python and WebAssembly builds | Rust, Python and JavaScript codecs agree on every vector and on the generated corpus; seal and link-resolution vectors | Done as a prototype. After the PKF 0.4 character rules, all codecs agree on 34 vectors and 190,000 generated inputs with 0 disagreements: Rust native, WebAssembly (70 KB) and PyO3 (367 MB/s), and JavaScript | 1 week |
| M1 | Kernel on files: store, commit protocol, index, validation, CLI (search, context, plan, apply) | Crash tests at every checkpoint, including across implementations; editor-race test; 10k-note benchmark meets §4.7 with the one-flush policy as the default | Rust prototype meets every §4.7 target and passes the crash tests. Left: contract validation, the CLI, the FSEvents watcher and platform locks | 4–5 weeks |
| M2 | `knowledge` module (port of pk2), skill and MCP | pk2's 27 behavioural tests as conformance cases; labeled gate evaluation recorded | Unchanged | 3–4 weeks |
| M3 | Obsidian plugin on files, desktop and mobile | Oracle: identical link graph and `base:query` results on the fixtures; Obsidian write fixtures parse with unchanged hashes; `.base` links fixed after an Obsidian rename; writes through `Vault.process` under a live editor; the mobile path writes only segments | Oracle harness built and run against the real app; 13 differences turned into spec rules | 4–5 weeks |
| M4 | Table store, relocation, SQL views, table views in the plugin | Crash tests for relocation; external SQL edits; 100k-record benchmark | Rust: 100k rows index in 1.96 s; relocation of 20k records takes 8.5 s and 5.9 s with hashes verified | 3 weeks |
| M5 | Sync: SSH and the exchange folder between two machines and a phone, then object storage | The simulation ported to Rust; the two-machine scenarios; a phone's segments applied on the desktop | Two real machines converge in 13 scenarios; four bugs fixed; state needs SQLite | 5–6 weeks |
| M6 | `media` and `capture` modules, extractors, previews | The media fit suite against real files; the extraction suite (CER, WER, determinism) with Vision, tesseract and whisper | Extraction suite built: 34 fixtures with ground truth, all engines measured | 3–4 weeks |
| M7 | Module ABI: first-party modules behind grants, then WebAssembly third-party | Over-budget and out-of-grant fixture modules are stopped while a commit completes | wasmtime prototype passes 15 tests, including host-time budgets and the outer timeout | 4–6 weeks |

That puts M0 to M5, a usable synced vault in files and rows on desktop and phone, at roughly five
months. M6 and M7 follow. The verification run retired the technical unknowns it covered. What is
left is engineering, and the risks listed in §15.

## 15. Open questions

| Question | Kind |
|---|---|
| The bundled FTS5 SQLite build on an iPhone (size, speed); memory above 26 MB (26 MB measured: 287 ms write, 21 ms read; OPFS present but not persisted) | measurement on a device |
| The external-editor race: one of five early attempts lost to a dirty editor; how often it happens in real use | measurement |
| Which Bases filter subset to support first, and its exact grammar (`base:query` gives the oracle) | decision |
| One `vault.sqlite` for all table collections (current) or one per collection | decision |
| Body register: conflict copies (current) or a text CRDT, and when | decision |
| Segment compaction: when every copy has acknowledged; snapshot segments | design |
| Dot and context compaction for long-lived records (range sets) | design |
| Diarization: no tested engine produced speaker turns | research |

Answered by the verification run:
- tantivy against FTS5: FTS5 meets the targets.
- WebAssembly size: the codec is 80 KB, and the WebAssembly must be inlined on iOS.
- Phones: through the exchange folder now, a server later.

## 18. Changes from revision 5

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

## 17. Changes from revision 4

| Change | Why |
|---|---|
| Every engine file moves: `vault.sqlite` to `.plainkeep/vault.sqlite`, `.pk/` to `.plainkeep/engine/`, `_sync/` to `plainkeep/sync/`, `_open/` to `plainkeep/open/` | PKF 0.5 §3: shared files in `plainkeep/`, device files in `.plainkeep/`, nothing else at the root |
| Module approvals become records in `plainkeep/modules/`; vault-wide settings stay in `plainkeep/vault.md` | Every copy, the phone included, must enforce the same grants; records merge like any other |
| Device id in `.plainkeep/engine/`; a foreign `.plainkeep/` is set aside and rebuilt | iCloud and Dropbox copy dot-folders; reusing another device's change counters loses data silently (PKF §18) |
| The knowledge module's linking type is `hub` (`hubs/`); its operation is "add to a hub" | PKF 0.5 renamed `map` to free the word for geographic maps |
| The plugin hides `plainkeep/`, excludes it from search, and opens Home on start | Obsidian has no setting that keeps a folder out of its explorer, and lists folders before files |

## 16. Changes from revision 3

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
