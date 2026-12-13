---
doc: core-r16
title: "Core r16 · plainkeep-core engine design"
kind: engine
status: superseded
superseded_by: core-r17
supersedes: core-r15
date: 2026-12-10
---
# Core r16 · plainkeep-core engine design

**Status:** superseded by [Core r17](core-r17.md) · **Date:** 10 Dec 2026 · **Supersedes:** [Core r15](core-r15.md)

**See also:** [PKF 0.16](../spec/pkf-0.16.md) (the suite) · [Files](../spec/pkf-0.16-files.md) · [Types](../spec/pkf-0.16-types.md) · [Operations](../spec/pkf-0.16-operations.md) · [Query](../spec/pkf-0.16-query.md) · [Storage](../spec/pkf-0.16-storage.md) · [Conventions](../spec/pkf-0.16-conventions.md) · [Hosts](../spec/pkf-0.16-hosts.md) · [Capabilities](../spec/pkf-0.16-capabilities.md) · [PKF Essentials 0.16](../spec/pkf-essentials-0.16.md) · [Page 34 · Decisions](../pages/34-review-response.md)

Core is plainkeep's engine: one Rust library that implements the PKF 0.16 parts and runs a vault at adoption levels
A2 to A5 ([Suite §2](../spec/pkf-0.16.md)). It is **one way to run PKF, not a requirement**: a vault at A0 (files
only) or A1 (files plus the kit's `pkf` script) needs no Core, and everything Core adds can be taken away again
without loss. The kernel opens an ordinary vault for browsing and search and writes nothing until a person activates
a feature through a preview. Every change goes through **PKF Operations**: read, preview, submit, receipt. Core
implements Operations levels 1 and 2 with three checks at commit: the target, the exact read precondition (or, for
a rebaseable narrow edit, the prior value it changes) and the owner that can commit. The bridge owns note writes
while Obsidian has the vault open. Uncertain ownership yields a proposal. Every effect is fenced at the point where
it happens by the term of the role that makes it.

Core stores a vault in one of two forms: the **folder** form on a local file system (the native store) and the
**objects** form, a bucket of raw bytes with a database index (the objects store), which is what the hosted service
(A5) runs. Moving a vault between them is a verified transfer, lossless in both directions
([Storage §7](../spec/pkf-0.16-storage.md)). An always-on **node** (§11.2) runs agents and keeps history and
backups; it reaches the person's notes only through proposals that the person accepts on the applying member (§4.6).

r16 answers round eleven ([Page 34](../pages/34-review-response.md), R98–R139) and the round-ten findings that were
still open ([Page 32](../pages/32-advisor-review.md)). Read §16 for the changes and [Core r15](core-r15.md) for
earlier revisions.

Prototypes. Their fixtures migrate into the PKF kit's `vectors/<part>/` in M0 (§14); until then the folders below
are the evidence this document cites.

| Folder | Covers |
|---|---|
| `proto/kernel/`, `proto/rust/` | Python reference; Rust codec, kernel and benchmarks |
| `proto/sandbox/` | wasmtime modules, 15 tests (deferred third-party ABI, §6.5) |
| `proto/obsidian/` | The real-Obsidian oracle (1.14.4) |
| `proto/sync2/`, `proto/extract/` | Two machines; OCR and speech |
| `proto/ios-probe/` | Obsidian mobile file APIs under kills (iPhone 13 mini, Obsidian 1.15.1) |
| `proto/review3/` | Custody and plans, the operation log and phone, transitions, tables and names, citations and egress (round three) |
| `proto/review4/` | Retention and verified plans, carrier-mode sync and forks, transition lineage and backups, the Files grammar and kit, the tables contract and 100k scale, projections and policy (round four) |
| `proto/real/` | The real-world run: Obsidian on macOS and iOS, iCloud Drive, Linux file systems and power loss, git and vim, Typora, Cursor and Safari |
| `proto/review5/` | Records from bytes, arrivals, naming, resolution without precedence and the plan gate (`files/`); path plans, the write owner and attention counts (`sync/`); the library and behaviour keys (`library/`); the link-click and rename experiments that led to 0.11 (`obsidian-linkfirst/`) |
| `proto/review6/` | 0.11: both link functions and the header value model against real Obsidian (`links/`, `props/`), the library with Obsidian's own Templates and Daily notes (`library/`), identity and carrier mode (`carrier/`), portable names and git (`names/`), the plugin as a bridge and the safe write route (`bridge/`) |
| `proto/review7/` | 0.12: checked write and bridge, action targets and names, codec and independent check (`cleanroom/`), carrier model, activation and lifecycle, and table views |

Evidence for tables and transitions in `proto/review3/`, `proto/review4/` and `proto/review7/tables/` is kept as a
record; those features are retired (§8, §16).

## 1. Purpose

One engine that every plainkeep host embeds: the CLI and MCP server (A2), the editor application (A3, later), the
always-on node (A4), the hosted service (A5), the Obsidian plugin, agents (through the CLI, MCP or HTTP) and the
scheduler. It reads, validates, indexes, queries and changes a vault, stores it as a folder or as objects, moves it
between the two, and keeps copies of a vault in step through a carrier. Hosts supply a store, events, a clock, a
lease, a database handle and, where they can, who holds a file open. Everything else is the engine's.

**What Core implements.** Each row is a PKF 0.16 part and the claim Core makes for it in its claim document
([Suite §3.2](../spec/pkf-0.16.md)), with the milestone that brings the evidence (§14).

| PKF part | Claim | What Core provides | Milestone |
|---|---|---|---|
| [Files](../spec/pkf-0.16-files.md) | `files-read`, `files-write` | The codec: header and value model, the three hashes (raw, content, tree), the canonical serialisation of a new note, narrow writes that keep list style, names, both link functions, sections, ids, diagnostics | M0 |
| [Operations](../spec/pkf-0.16-operations.md) | `checked-write` level 1 and level 2 | Read, snapshot, preview, submit, status; the edit vocabulary; rebaseable narrow edits; the three checks; outcomes; proposals and receipts; plans, recovery and fencing | M1 |
| [Storage](../spec/pkf-0.16-storage.md) | `store-folder`, `store-objects`, `transfer` | The native store (folder encoding) and the objects store (bucket plus `pkf-store/1`); `pkf-tree/2`; transfer, import, export, take-out; the independence test | M1 (both stores, round trip), M3 (production) |
| [Types](../spec/pkf-0.16-types.md) | `types` | The `types` module: type notes, datatypes, defaults and inverses, the JSON Schema projection, templates, read-only bundles, collections, the library and its lock | M2 |
| [Query](../spec/pkf-0.16-query.md) | `query-1` | The level-1 filter, ordering and pagination, compiled to SQL over the index; compilation to a Bases filter and to CEL | M2 |
| [Hosts](../spec/pkf-0.16-hosts.md) | `obsidian`, `git`, later `mdbase` | The Obsidian bridge (§9), the Git rules (§7) and Git bridge module (§6.6), the mdbase mirror (§6.6, after M2) | M1–M3; mdbase later |
| [Conventions](../spec/pkf-0.16-conventions.md) | — (module behaviour) | `knowledge`, `action`, `media` as first-party modules (§6.6); `evidence` deferred | M2, M4 |
| [Capabilities](../spec/pkf-0.16-capabilities.md) | `replication` (carrier mode) | The `sync` module (§7); managed mode experimental | M4 |

A claim without runner evidence is a statement of intent and says so. Core's first claim document is published at the
end of M0, for `files-read` and `files-write` only.

## 2. Layers

The layers are restated around the adoption levels. Each level adds hosts above the same kernel; nothing a higher
level adds is needed to read or edit the vault at a lower one.

```
PKF kit ── suite text · vectors per part · runner · claim schema · diagnostics registry · pkf script · templates · starter
   │ A0–A1 stop here: a folder or Git repository, any editor, agents with AGENTS.md and the skill, the pkf script, CI
   │ implemented by
codec ── Files: header and values, raw/content/tree hashes, canonical serialiser, narrow writer, names, links, sections
   │ used by
kernel ── stores (native · objects) · operations (plans · owner · receipts · proposals · fencing) · index (pkf-store/1
          tables) · graph · Files validation · transfer · module host and jobs · attention
   ▲ used by                                   │ supplied by
modules ── types · knowledge · action · media · journal · capture · full-text-search · semantic-search · ai-assist ·
           schedule · sync · git-bridge · interop        host interface: Store · Events · Clock · Lease · Database · Processes
providers ── embedding · language model · remote · format · extractor
hosts ── CLI and MCP (A2) · editor app (A3) · node and plainkeep serve (A4) · cloud service and web app (A5) · Obsidian plugin
```

| Level | Hosts | Store | Core components in use |
|---|---|---|---|
| **A0** Files | none (Obsidian, any editor, Git, agents with the skill) | the folder | none |
| **A1** Repo tools | the kit's `pkf` script, a CI check | the folder or Git working tree | none; the script makes level-1 checked writes (Operations §2) |
| **A2** CLI and MCP | `plainkeep` CLI, local MCP over stdio, the Obsidian bridge | native | codec, kernel, `types`, index, Operations level 2, transfer |
| **A3** App | the editor application (later); windows are views of one engine | native | as A2 |
| **A4** Node | the CLI host on an always-on machine; `plainkeep serve` over SSH and HTTPS | native, carried by a carrier | as A2, plus `sync` (carrier mode), `schedule`, first-party modules, backup, history |
| **A5** Cloud | the hosted service and its web app; remote MCP and HTTP | objects (bucket plus database) | as A2, with the objects store as the only store; transfer for import and take-out; `git-bridge` |

Dependency rules:
- The codec depends on nothing; it is the part of Core an independent implementer can replace (its claim is checked by
  the kit's runner, the same runner that checks theirs).
- The kernel imports nothing but the codec and the host interface.
- Modules use only the kernel's public API, never each other; dependencies are declared and served through the kernel.
- Providers know nothing about vaults.
- Hosts and products sit outside all of it.

**What the kernel owns** is what every vault needs, including a vault with no manifest: the codec's results, both
stores, plans and custody, the Operations engine (checks, outcomes, proposals, receipts, fencing), the index with both
link functions and their bindings, id lookup, snapshots, **Files** validation (headers including `fence-disputed`,
portable names and collisions, ids), transfer, egress policy, the module host and the attention queue. The `types`
module implements Types: validation, defaults, inverses, the JSON Schema projection, templates, bundles (read-only),
collections and behaviour keys. First-party modules implement journal writing, Canvas parsing, knowledge operations,
freshness, review, capture, extraction and schedules. The kernel's write API is generic: Operations edits (`create`,
`update`, `rename`, `delete`, `batch`) compiled into plans of `put`, `create`, `delete` and `move` steps (§4.4).

## 3. Context

- **Obsidian is a host, not a dependency.** Its CLI needs the app running and is closed source, so
  the engine never depends on it. The engine uses it in tests, as the oracle for link resolution and the header
  value model: PKF follows Obsidian for navigation and properties, and the host profile records what each tested
  version does ([Hosts §2](../spec/pkf-0.16-hosts.md), §9).
  - Its CLI is `Obsidian.app/Contents/MacOS/obsidian-cli`, enabled in Settings → General → Advanced.
  - It reports `links`, `backlinks` and `unresolved` as JSON, returns `base:query` result sets, and
    runs JavaScript in the app with `eval code=`. All of these were used in the verification run.
- **Obsidian's speed comes from its metadata cache:** parse once, persist, update one file per
  event. The kernel keeps an incremental index (§4.7).
- **Git is a host too.** An organisation's wiki and procedures can live in a GitHub repository at A0 or A1 with no
  plainkeep at all ([Hosts §3](../spec/pkf-0.16-hosts.md)). Core reads such a repository as a folder, follows the
  Git rules of §7, and can mirror a vault to and from a Git remote with the `git-bridge` module (§6.6).
- **The language is Rust:**
  - PyO3, napi-rs and wasm-bindgen give one codec and core for Python, Node and the browser or Obsidian;
  - comrak parses Markdown, `notify` watches files, rusqlite gives SQLite with FTS5 for full-text
    search (§4.7);
  - wasmtime would run third-party modules; that ABI is deferred (§6.5).

### 3.1 Device state

**Device state** is every file the engine produces or uses only on this device: the index, the plan journal,
custody, receipts, caches, grants, the context id and the revocation memory. It is never replicated as files and is
never part of a vault's inventory, a transfer or a tree hash ([Storage §8](../spec/pkf-0.16-storage.md)). In the
folder form it is called `.plainkeep/` ([Files §3](../spec/pkf-0.16-files.md)), wherever it physically lives. In the
objects form (A5) the service keeps it in its own database, beside and never inside the `pkf-store/1` tables.

```
.plainkeep/
  engine/<context>/   index.sqlite, plans.sqlite (journal and receipts), custody/, grants.sqlite, caches, module state
  context-id          outside git only (below)
```

- **It is not all cache.** The index and caches can be rebuilt. The plan journal, receipts, unfinished custody,
  connector cursors and the scheduler's last runs cannot; they are durable state (§6.4), backed up separately (§8.2)
  and never deleted to "clean up".
- **Where device state lives depends on who replicates or cleans the vault folder.** It lives inside the
  vault, in `.plainkeep/`, only when every service that replicates the folder is **positively known to
  exclude it**, and no tool that routinely cleans the folder removes it:
  - Obsidian Sync, which never syncs dot-folders;
  - Syncthing, with a `.stignore` line the engine can evaluate;
  - Dropbox, with the `com.dropbox.ignored` (or File Provider `com.apple.fileprovider.ignore#P`)
    attribute set on the folder.

  **In a git checkout**, device state lives in the per-worktree git directory, `<git-dir>/plainkeep/`
  (`git rev-parse --git-dir`; in a linked worktree `.git` is a file that names it), or outside the vault,
  never in the worktree: `git clean -x` and `-X` delete ignored files, `.plainkeep/` among them, without
  any sign. A `.gitignore` entry alone does not stop other tools copying it.

  **On iCloud Drive**, device state always lives outside the vault. iCloud uploads dot-folders, and its
  exclusions (a `.nosync` name, the `com.apple.fileprovider.ignore#P` attribute) work only if they exist
  before the folder's first upload: excluding a folder that was already uploaded deletes it from the
  server, and so from every other device (3 of 3 in the test). A fixed name cannot carry `.nosync`, and
  any tool that copies without attributes loses the other.

  **Outside the vault** means a folder no service replicates (on macOS
  `~/Library/Application Support/plainkeep/`, on iOS the app's Application Support, excluded from
  backup) on **the vault's volume** (custody exchanges fail across volumes), keyed by the vault id, the
  context id and a local key.
- **Whether a folder is replicated is asked of the system, never guessed from its path.** On macOS a vault
  root whose `NSURLIsUbiquitousItemKey` is true, or that resolves under `~/Library/Mobile Documents` or
  `~/Library/CloudStorage`, is replicated by iCloud or a cloud provider; `~/Desktop` and `~/Documents` are
  replicated only when iCloud's Desktop & Documents setting says so. Only when the system cannot be asked
  does the path decide, and then it decides "outside". (On the test Mac, `~/Documents` was not synced,
  which the 0.8 detector, reading the path, could not tell.)
- **No database file ever lives in a replicated folder.** Measured on iCloud: `-wal` and `-shm` were
  uploaded as separate files, the `-wal` as snapshots taken in the middle of an append, and a hot
  rollback journal reached the server while its transaction was open. The databases use WAL everywhere.
- **No engine state on FAT32 or exFAT.** Under simulated power loss both lost acknowledged data in every
  variant (§4.2); a vault on such a volume keeps its device state elsewhere and promises *written*.
- **State is keyed by context.** A context is a worktree and, in a git repository, its branch. The
  **portable context id** is stored where no carrier carries it and no cleaner removes it:
  - for a branch, in the repository's config as `branch.<name>.plainkeepContext`: git moves it with
    `git branch -m`, does not copy it on `checkout -b`, and never pushes or clones it; an id found under
    two branch names (as `git branch -c` makes) stays with the older branch and is minted anew for the
    other;
  - for a detached HEAD, in `<git-dir>/plainkeep-context`, except during a rebase, whose context is the
    branch being rebased (`rebase-merge/head-name` or `rebase-apply/head-name`);
  - never in git's common directory, which every worktree shares;
  - outside git, in `context-id` beside the device state.

  The **local lock key** is the machine id plus the worktree path, because two machines can share a home
  path. Switching branch switches context and a branch rename does not; the engine never reads one
  context's state as another's, and a branch switch is never a batch of deletions.
- A copy of device state made by another member (copied by a service, or restored from a backup) is
  never opened. A machine-local marker kept outside the vault records the last counter this member used,
  so a restored state is caught before it reuses one (Appendix C).
- Obsidian neither shows nor indexes dot-folders, and Obsidian Sync never syncs them.

**Core chooses, and explains at the first write.** The person never has to know these rules. Opening a vault writes
nothing, so placement is decided only when an authorized operation first needs device state (an activation, the
first plan, `plainkeep setup`). Before that write, the preview names the place and the reason in one line, from the
evidence the engine gathered:

| Evidence | Choice | What the preview says |
|---|---|---|
| The vault root is ubiquitous (iCloud Drive or a File Provider domain) | Outside, on the vault's volume | "Device state goes to `~/Library/Application Support/plainkeep/<vault>/` because iCloud would upload `.plainkeep/` to every device." |
| A git worktree | `<git-dir>/plainkeep/` | "Device state goes inside `.git/` because `git clean -x` would delete `.plainkeep/`." |
| Obsidian Sync only, or Syncthing with an evaluable `.stignore` line, or Dropbox with the ignore attribute already set | `.plainkeep/` in the vault | "Device state stays in `.plainkeep/`; Obsidian Sync never carries dot-folders." |
| FAT32 or exFAT volume | Outside, on another volume; the vault promises *written* | "This volume loses data on power loss; device state goes to …, and saves here are written, not durable." |
| Unknown, or the system cannot be asked | Outside | "Could not tell whether this folder is synced; device state goes outside the vault to be safe." |

The choice and its evidence are recorded in device state; `plainkeep doctor` repeats the explanation. When the
evidence changes (the vault moves into iCloud, a carrier is added), the engine stops writing, reports the change, and
moves device state only through a previewed plan: device state is never left where a new carrier would carry it.

## 4. Kernel

### 4.1 Responsibilities

| Component | Does |
|---|---|
| Codec | [Files §§6–8, 11, App. H and C](../spec/pkf-0.16-files.md): the YAML value model, the **raw hash** (SHA-256 of the file's bytes), the **content hash** (codec-versioned, semantic, independent of which editor is installed), the **tree hash** (`pkf-tree/2`, [Storage §3](../spec/pkf-0.16-storage.md)), the canonical serialisation of a new note, and narrow header writes that keep a changed list's flow or block style. It must pass the kit's vectors; it is contract-independent |
| Stores | The native store (folder form, POSIX or Windows file system) and the objects store (bucket plus `pkf-store/1` database), behind one interface whose generic path assumes only compare-and-swap on a manifest entry (§4.2) |
| Operations engine | [Operations](../spec/pkf-0.16-operations.md) level 2: requests, edits, rebaseable narrow edits, the three checks, outcomes, proposals, receipts; plans, custody, recovery (§4.4); fencing terms (§4.6) |
| Index | The metadata cache: `pkf-store/1`'s index tables in a local SQLite file, rebuildable, never authoritative (§4.7) |
| Graph and lookup | Both link functions ([Files §9](../spec/pkf-0.16-files.md)): `navigate`, what Obsidian opens, and `target`, what plainkeep may act on; **bindings** (each link's last target), so a change that makes a link ambiguous or point elsewhere is reported (`became-ambiguous`, `retargeted`); id lookup; backlinks, relation inverses (suppressed while a contract that declares them is held, [Types §5](../spec/pkf-0.16-types.md)), part links from module readers |
| Files validation | Files conformance, incrementally: readable headers, `fence-disputed`, portable names and collisions, contested ids. A plan is judged by the faults it introduces ([Operations §5](../spec/pkf-0.16-operations.md)). Typed validation comes from the `types` module, convention rules from the modules that implement them |
| Transfer | [Storage §§7–8](../spec/pkf-0.16-storage.md): pin, verify, stage, verify, switch with fencing, keep the source until accepted; import, export and take-out are transfers (§8.1) |
| Module host and jobs | Loads modules, enforces their grants, runs bounded, cancellable, idempotent jobs with effect receipts and fencing (§6) |
| Write route | One owner per context while an editor host is open, and the safe route through it (§4.6) |
| Attention | One queue for everything that waits for a person, with classes, default actions and safe age-outs (§4.8) |

### 4.2 Host interface and stores

| Interface | Contract |
|---|---|
| `Store` | `inventory(prefix?)`: the entries (exact path, kind `d`/`f`/`x`, size, raw hash where known) with a version token; `read(path)`: bytes plus the evidence of which instance they came from; `stat(path)`; and **`swap(changes, term)`**: for each change a path, the expected current state (a raw hash, or *absent*) and the new state (an object, or *absent*), presented under a fencing term (§4.6). It returns `applied`, `contested` (with the observed state), `fenced` (the term is stale) or `failed`. `capabilities()` says what the store can promise: whether a multi-entry swap is atomic, whether it has instance and holder evidence, whether it can record modes |
| `Events` | Created, changed, deleted and renamed, at least once, in order per path, with a resume token where the platform has one (FSEvents event ids; the head sequence of the objects store) |
| `Clock` | `now()`. The kernel never reads system time itself, so every run replays in tests |
| `Lease` | `acquire()` and `release()` of the vault's single writer lease, one per context; `acquire()` returns the lease's **term**, an integer that grows with every new holder. Also the exclusive create of the owner registration (§4.6) |
| `Database` | `open(name)`: a SQLite handle on the context's `index.sqlite`, `plans.sqlite` and module state (native), or the service's database connection (objects) |
| `Processes` | `holders(paths)`: which processes hold these files open or mapped, where the host can tell; evidence, never proof (§4.4). Native store only |

**One generic path, two stores.** The kernel's plan machinery (§4.4) assumes only what every store offers: read an
entry with its raw hash, and compare-and-swap that entry under a term. Everything POSIX-specific (custody, inodes,
`flock`, holder evidence, volume probes) lives inside the native store. Both stores exist from M1, so the kernel
cannot harden around one of them.

| | Native store | Objects store |
|---|---|---|
| Encoding | Folder ([Storage §4](../spec/pkf-0.16-storage.md)): the vault's own directory, or a Git working tree | Objects ([Storage §5](../spec/pkf-0.16-storage.md)): `objects/sha256/<hex>` raw bytes, `pkf-tree/2` manifests, a head; the `pkf-store/1` database as the index (Storage App. S) |
| What is authoritative | The files | The bucket (objects, manifests and head); the database can be dropped and rebuilt from it with the same rows |
| `swap` of one entry | Custody (§4.4): exchange or rename into custody, compare raw hash and instance, publish with no-replace | Put the new object and verify its hash; write a new manifest; advance the head by compare-and-swap from the expected manifest, presenting the term; update the database rows in the same database transaction as the head where the head lives in the database (§15) |
| Multi-entry atomicity | No: steps are journaled and a plan can end `partial` (§4.4) | Yes: one head swap publishes every change of a plan or none |
| Instance evidence | (device, inode, generation) or (device, inode, birth time) where the volume has them | The manifest hash and head sequence the read came from |
| Holder evidence | `Processes.holders` (descriptors and mappings) | None needed: objects are immutable; a reader holds a manifest, not a file |
| Lease and term | `flock` on the context's `writer.lock`; the term is kept in device state beside it | A lease row in the service database; the term is part of the head record, so a stale writer's swap is `fenced` |
| Outside writers | Any program that edits the folder (§4.5) | Any program that publishes a new head from the published layout ([Storage §6](../spec/pkf-0.16-storage.md)); seen as a head the engine did not make (§4.5) |
| Events | `notify` (FSEvents, inotify, ReadDirectoryChangesW) and a scan after a gap | The head sequence: each head names its predecessor, so a gap is a missing sequence number and leads to a manifest diff |

How each host supplies the interface:

| Host | `Store` and the write route | `Lease` | `Database` |
|---|---|---|---|
| CLI, editor app, node (native) | Native store; custody and the plan state machine (§4.4) | `flock` on `<device state>/engine/<context>/writer.lock` | rusqlite, WAL |
| Obsidian desktop | The native engine as a child process. The bridge commits Markdown edits through the checked host route (§4.6). Obsidian owns native rename side effects | The native engine's lease | The native engine's |
| Obsidian mobile | `Vault.process` for single Markdown edits; **no plans with dependent steps** (they become proposals for a desktop, written as files under `plainkeep/proposals/`) | In-process (one process) | **Read-only** in-memory SQLite (WebAssembly, inlined in the plugin) built from Obsidian's file list and the files' bytes (§9) |
| Cloud service (A5) | Objects store; the service is the vault's write owner (§11.2) | A lease row per vault with its term | The service database: `pkf-store/1` tables, plus the engine's journal and receipt tables beside them (§3.1) |
| Web app in a browser | Talks to the cloud service (A5); a local browser host keeps a read cache only (§11) | — | SQLite WebAssembly on OPFS, best-effort (§11) |

**Why mobile never rewrites a file in place,** measured on an iPhone 13 mini with Obsidian 1.15.1
(`proto/ios-probe/`, `proto/real/iphone/`) and from the platform research:
- Obsidian's adapter writes in place; `writeBinary` of 5 MB or more truncates the file and then appends
  1 MB pieces. Under SIGKILL, an in-place rewrite tore 4 of 4 times, and so did a new file written
  directly under its final name (W13);
- a rename over an existing file is delete-then-move in Capacitor's file plugin, and `copy` overwrites
  silently;
- iOS gives an app about five seconds after it is backgrounded, then suspends or kills it;
- IndexedDB and OPFS storage is best-effort and can be evicted; OPFS is not persisted;
- a 50 MB `writeBinary` hangs on Android.

**A new file the phone writes (a proposal, a log segment, a captured original) is written as `<name>.part`, then
renamed onto its free final name.** In 23 kills (20 SIGKILL and 3 force-quits, 8 of them in the middle of a `.part`
write), no final name was ever torn; what remained was a torn `.part`, or a whole `.part` never renamed.
**Recovery** deletes a `.part` whose trailer or declared hash fails, renames one that verifies if its final name is
free, and deletes it otherwise; a reader never opens a `.part` file (W14). The mobile file APIs have no flush at all
(none in Obsidian 1.15.1's adapter or its native plugin), so a phone promises a save is *written*, not *durable*
([Capabilities §2](../spec/pkf-0.16-capabilities.md)): a kill does not lose written data, and power loss on a phone
is untested (W15). Files in a visible folder fire two Obsidian file events each (the `.part` create and the rename);
the plugin filters events for its own files, and device-only state fires none (W16).

**Capabilities per volume** (native store). What the engine can promise depends on the file system. A zero-write
open can read existing capability evidence. Defer active volume probes and setup of device state
until an authorized operation needs them (§3.1). Measured with disk images on macOS, with loop
devices on Linux 7.2 (`proto/real/linux/`), and in an iCloud Drive folder (`proto/real/icloud/`);
Windows (`ReplaceFileW`, `MoveFileEx`, sharing modes) is from documentation.

| Probe | APFS | iCloud Drive (File Provider on APFS) | HFS+ | ext4, XFS, btrfs, tmpfs | FAT32 (macOS / Linux) | exFAT (macOS / Linux) |
|---|---|---|---|---|---|---|
| Atomic exchange | yes | yes, 8 of 8 with server copies verified: the provider follows the document id, so a swap uploads as an update | no | yes | no / yes | no / no |
| No-replace rename onto a free name | yes | yes | yes | yes | no / yes | no / yes |
| Hard links | yes | created, but both names then cannot be evicted: **never link inside a File Provider domain** | yes | yes | no | no |
| `ctime` changes on every write | yes | yes, **and on eviction and download**; download also shifts mtime by about 100 ns | yes (1 s) | yes (400 of 400) | no (2 s) | no (10 ms) |
| Inode stable across mounts | yes | yes | yes | yes | no | no |
| A rename is durable after a file fsync | untested: **the directory rule applies** | as APFS | untested | ext4, XFS: yes (ordered journal); btrfs: only after fsyncing both directories, source first | never | yes, but a cut inside a cross-directory rename left the file at neither path |
| Which processes hold a file | own user's descriptors **and mappings** (about 230 of 720 processes cannot be inspected) | same | same | `/proc/<pid>/fd` and `/proc/<pid>/maps`, mappings **matched by inode number** (btrfs reports another device in maps than `stat()`); other users', non-dumpable, other PID namespaces' and hidepid-hidden processes are not seen, the last two without any sign | same as the OS | same as the OS |
| Upload state | — | lags a write by up to 0.26 s: **never an acknowledgement** | — | — | — | — |

- **A file instance** needs evidence the host can verify. Native hosts can use (device, inode,
  generation) or (device, inode, birth time). Inode alone is weak evidence: ext4 gave a re-created
  file the same inode in 20 of 20 cases (W28). Session-local host file identity needs a separate
  replacement test.
- **Custody lives on the vault's volume**, outside every replicated folder: an exchange from another volume
  fails with `EXDEV`, and replace then falls back to two renames (W21).
- Two more probes run when an operation first needs them: whether the vault is in a **File Provider domain**
  (`NSURLIsUbiquitousItemKey`) and whether **placeholders** are possible there (the domain, or any `SF_DATALESS`
  file seen).

**Weak volumes.** On macOS, FAT32 and exFAT have no no-replace rename onto a free name and no hard links,
and no file id can prove a file is the engine's own there: an empty file's id is synthetic and reassigned at
every mount, and a re-created file got the same id in 20 of 20 tests. So a create writes its payload with one
`write()` after `O_EXCL`; **recovery never extends a file in place**. If recovery sees the payload at the
destination but cannot establish that the plan created it, it records the matching bytes and holds dependent
changes, keeping both the observation and the staged payload for explicit repair. On Linux they have no-replace
rename and take the ordinary path. On both, **no FAT volume survives a power cut**: `sync(2)` and `syncfs` send no
cache flush, and cuts left files that read EIO, SQLite reporting I/O errors, and on exFAT a record at neither path
(W34). The engine never keeps its own state on FAT32 or exFAT; a vault there promises *written*, like a phone.

**The objects store** needs no volume probes. Its promises are those of the bucket and the database it is given:
an object is written once under its hash and never changed, so a reader can never see a torn object; a manifest is
an object too; only the head changes, by compare-and-swap. Where the head lives (a conditional write in the bucket,
or a row in the database) is open (§15); both are allowed by Storage as long as an independent program can advance
it from the published layout. Garbage collection removes an object only when no retained manifest reaches it and no
transfer or plan pins it.

### 4.3 Records and bundles

The kernel reads every store through one record interface. A record is a note at a path, which may have an id
([Files §12](../spec/pkf-0.16-files.md)); an asset is a file at a path. Obsidian opens records by path. There is one
store per vault at a time: tables, the second store of r15, are gone (R131), and with them the coordinator that
checked two inventories. A `create` or `move` checks the destination with the Files collision key against the
store's inventory, including folder components. An occupied destination, an unresolved collision or a changed
inventory is `contested`.

**Bundles** ([Types §8](../spec/pkf-0.16-types.md)) are recognised **read-only**. The inventory keys a bundle by its
folder; member notes stay in the navigation inventory but never in the record index. The collision check applies to
the folder name. Every plainkeep write that would touch a bundle is a **proposal**:
- **an edit of one member file**: once the person accepts it, it is applied as an ordinary single-file checked write
  with two preconditions checked at commit, the member's raw hash and the bundle's `pkf-tree/2` hash;
- **a whole-folder write** (move, rename, archive, delete): the proposal describes the steps, and the person carries
  them out in their editor or file manager. While Obsidian has the vault open, Obsidian then updates links itself
  (§4.6). Plainkeep verifies the result afterwards (the tree hash at the destination equals the hash at the source)
  and proposes its own link repairs as separate checked steps after the host writes settle.

**Writable bundles** are a reserved capability ([Capabilities §4](../spec/pkf-0.16-capabilities.md)). Its entry
condition is the round-ten custody rule below; nothing on the milestone path depends on it. Whole-folder writes
would go through **private custody**, never straight from source to destination:
1. **Hold** if the bundle is forbidden, competing, nested, pending or unrepresentable (Types §8), if the inventory is
   incomplete (placeholders), or if it contains a symbolic link, a reparse point, a mount, an ignored descendant, a
   file with more than one hard link, or an entry outside `d/f/x`.
2. **Exclude competing writers first.** A negative holder scan cannot prove exclusivity: a process can write through
   a descriptor, a writable mapping or an external hard link after verification. So the route needs a host-backed
   exclusion (an exclusive open the platform enforces) or an immutable verified publication (copy into custody,
   verify, publish the copy, keep the original as evidence). Without either, the move stays a proposal.
3. **Journal** the plan and the root folder's instance, then rename the source folder, with no-replace, into this
   context's custody directory: a directory on the **same volume** that no carrier, editor or other process writes
   (under `.plainkeep/engine/` when device state lies outside every carried folder, otherwise the engine's data
   directory on that volume). Where no such directory exists on the volume, the write is a proposal.
4. **Verify in custody**: the root instance against the journal, the `pkf-tree/2` hash against the plan's
   precondition, every entry's instance where the host can tell, and the physical inventory including dot entries
   and hidden bytes.
5. **Publish** with one no-replace directory rename from custody to the destination (`renamex_np` with
   `RENAME_EXCL` on macOS, `renameat2` with `RENAME_NOREPLACE` on Linux, `MoveFileExW` without replace on Windows),
   journaling the root instance across both renames. **Recheck after publication**: the destination's root instance
   and tree hash; a late change is kept as contested evidence, never overwritten. For a delete, the folder stays in
   custody and is released under §4.4's cleanup rules.
6. **On a mismatch at step 4**, the folder goes back to the source with no-replace and the plan is contested. If the
   source is occupied by then, the folder stays in custody and an attention item names both.

The journal records each boundary, so recovery knows where the folder is: at the source (nothing happened), in custody
(verify root instance and contents again, then publish or return), or at the destination (verify root instance and
contents before declaring it complete). A carrier sees a delete followed by a create; carrier tests must show that a
carrier delivers this as a move, or at least without loss, before bundle moves are enabled on it (§15). In the objects
store a bundle move is one head swap of every member entry and needs none of this; it still waits for the capability.

### 4.4 Plans, custody and runs

[Operations](../spec/pkf-0.16-operations.md) defines what a caller sends and gets back: the requests (§3), the edit
vocabulary (§4), the three checks and the outcomes (§5), proposals and receipts (§6), and level 2's plans, recovery
and fencing (§7). This section is how Core carries those out; where the two differ, Operations is right and this
section is a defect.

Every change, from a person, an agent, a module, a proposal being applied or a transfer, is a **plan**: a graph of
steps compiled from one Operations request (a single edit, or a `batch`). Each step carries its target, its read
precondition and its owner (§4.6) and names its dependencies. A link rewrite names the intended id or a verified
explicit target and the occurrences it changes.

**Id steps.** A plan that creates a durable reference (a citation, a saved agent reference; [Files §12.2](../spec/pkf-0.16-files.md))
to a note without an id includes, before the reference, a step that writes the id into the target through the write
route; the reference step depends on it and runs only after the id step was verified by re-reading the file. If the
id step is refused or proposed, its dependent reference is held. A plainkeep create that requires an id renders it
before the first write. An id namespace that has not been activated needs the Files §4 preview before this step can
commit. No transfer, import, export or storage operation ever plans an id step ([Storage §7](../spec/pkf-0.16-storage.md)).

**The plan state machine.** One journal (`plans.sqlite` in the native store, the engine's journal tables in the
objects store) drives every plan through the same states, and recovery replays it idempotently.
1. **Lease** the writer lease for this context, which returns its current term, and **recover** any unfinished plan.
2. **Validate** the plan on its predicted result. Check introduced Files and typed faults, gates, targets,
   preconditions and destination occupancy. A `create` resolves scalar fields, `kind` and defaults first, then
   allocates the final path, then verifies relative links at that path ([Types §5](../spec/pkf-0.16-types.md)). On
   ordinary creation, report typed relations whose resolution changed and offer their repair as a separate action;
   a create never inserts a body rewrite of another note. Existing faults are diagnostics. A plan whose
   deadline has passed is refused with `deadline-expired`.
3. **Order.** Steps run in dependency order. In the objects store every step of a plan is published by one head
   swap, so a plan is applied or not at all. In the native store each step commits on its own, so a plan can end
   `partial`; a caller who needs all-or-nothing in the folder form sends a `batch` whose steps are independent and
   reads the per-step outcomes.
4. **Render and persist payloads before acknowledging.** Every payload is rendered against the *predicted* index
   (the plan's own moves applied in memory), with the canonical serialisation for new notes and the narrow writer
   for edits ([Files §13.2, App. H](../spec/pkf-0.16-files.md)), written aside, hashed and journaled. A payload that
   later fails its hash is contested, never written.
5. **Apply** the steps through the checked write owner (§4.6), presenting the term. The headless native route uses
   custody. A rebaseable narrow edit is recomputed against fresh bytes at commit (§4.6).
6. **Journal** each step's outcome and receipt in one transaction with the outbox of feature-log operations the plan
   produces (identity holds and resolutions, outcomes of proposals) when `replication` is on (§7).
7. **Dependent steps** run through the same owner and exact checks. A stale payload cannot publish. An explicitly
   authorized link rewrite can be recomputed from newly read bytes when they establish the same target and affected
   occurrences; journal the fresh precondition. When the new bytes leave intent uncertain, hold the edit for review.
   Wait for native inbound rewrites to finish before preparing repairs.
8. **Publish the outbox** as log segments named by their outbox range, so publishing twice writes the same bytes
   under the same name; recovery marks entries it finds in published segments (Appendix C).
9. **Post-validate by re-reading.** Every touched file is read again and its actual link occurrences parsed: the
   plan's own occurrences must reach their intended ids, and any new occurrence of a name the plan touched (the old
   and new names of every moved record) must still reach what it reached before. A changed occurrence is contested.
   0.7 checked the links the plan *meant* to write, and reported done while `[[alpha]]` on disk reached another
   record.
10. **Result**: an outcome from [Operations §5](../spec/pkf-0.16-operations.md): `applied`, `proposed`, `held`,
    `contested`, `refused`, `partial` (with the suspended and contested steps and their recovery details, persisted)
    or `unknown` (the commit's effect could not be established, for example a lost connection to the objects store
    after the head swap was sent). A plan with problems is never reported as `applied`.

**Custody** (native store). The engine never destroys a file it did not create in the same plan.
- **Replace**: exchange where the volume has it, the displaced file into custody; otherwise rename the old
  file into custody, then the new one into place with no-replace. Taking custody is the compare step: the
  custody file is checked for target, exact raw hash and observable instance. A mismatch restores custody
  only safely and contests the step.
- **Remove**: rename into custody, then check the exact precondition, as above.
- **Move** is **verified**: the source is captured into custody, its target and raw-hash precondition are checked,
  and only then it is placed at the destination with no-replace. Between capture and place the record
  is at neither path; on a weak volume the capture precedes the copy, and recovery puts the source back
  when the copy is unproven. In 0.7 a different record that had taken the source path was moved and the
  plan said done.
- **Create**: render the full initial payload, including any required id and initial status. Write it aside, then
  use a no-replace rename or link; on weak volumes as in §4.2.

In the objects store, nothing is ever destroyed by a swap: the displaced object stays reachable from the previous
manifest until retention releases it ([Storage §9](../spec/pkf-0.16-storage.md)).

**Retention by default.** Retained files stay recoverable under a visible policy (age and total size).
Holder evidence (descriptors **and memory mappings**) is a reason to keep a file, never proof that
releasing it is safe: a writable mapping outlived its descriptor and wrote into a released file, losing 5
of 5 writes in 0.7, and descriptors alone lost 5 of 5 on every Linux file system, where `/proc/*/maps`,
matched by inode number, lost none (W29). Because some processes can never be inspected (other users',
non-dumpable ones, and on Linux other PID namespaces and hidepid, invisibly), release is **never
automatic**: cleanup is a command, run by a person or by a policy the person set, that makes a holder
pass, re-hashes, and only then removes, and reports that its guarantee is incomplete. A retained file
whose bytes changed was written after custody: its bytes are imported as a candidate value.

**Applied but unconfirmed.** An editor can overwrite a change the engine has just applied: Typora did so
silently for every engine change made up to 0.65 s before its own save (24 of 24), its "reload" answer
once restored the pre-edit version, and a vim save landed over a plan's payload in 454 of 675 races. So
after the engine applies a change to a file, it keeps that change's base and payload until an observation shows the
payload or a descendant of it. If the next bytes at the path do not contain the payload's change (a three-way diff
against the kept base), the engine records **`overwritten-after-apply`** with both values, shows it for review, does
not re-apply, and reports the plan `partial`, never `applied` (W45, W48).

**Agent runs.** A plan can carry a **run id**. A run records receipts: the steps applied, their bases, the
resulting values and any side effects. Its status is derived from the receipts (*unfinished*, *applied*,
*partial*, *refused*, *reverted*, with the number of review items). **Revert** is a plan of its own, with
its own run id, idempotent by the key `revert:<run>`: text is merged three ways line by line (a person's
change that overlaps the run's change is a conflict, kept with a review item), a header key by key, a move
only if the record is still where the run put it and the source path is free, a create only if
unchanged. Custody (or, in the objects store, the manifests) that a revertible run's receipts refer to is pinned
until the run is released. In the test, reverting a run after a person had edited its results met all 9
expectations, kept every edit, and left 3 conflicts for review.

**Durability** (native store). A step is durable when its bytes **and its name** are (W30, W31):
- every payload and custody file is fsynced **before** it is renamed: renaming a file whose data was not
  flushed left an empty or zero-filled file after a simulated power cut on ext4, XFS and btrfs, even with
  its directory fsynced;
- every rename, exchange, link or unlink is followed by an fsync of **the directories it touched, the
  source first**, before the journal records the step. ext4 and XFS make an earlier rename durable through
  any later fsync, because their journals are ordered; btrfs does not: without directory syncs,
  acknowledged removes and plans came back after a cut in 28 of 118, 85 of 243 and 60 of 389 crash states,
  and with them in none of 1,056; syncing the destination directory first left a file at both names;
- one full flush per plan, on the journal, then covers the receipts; a bulk plan writes every file aside,
  flushes each, renames, then syncs each touched directory once (per-file full flushes cost 27–46 s for
  4,290 files on macOS);
- on macOS `fsync()` does not flush the drive's cache and `F_FULLFSYNC` does, at about 3 ms; on Linux
  `fsync()` is the full flush (a FLUSH and a FUA write, measured). **Whether APFS needs the directory syncs
  is untested; the rule applies there too** (W36).

In the objects store a step is durable when the bucket has acknowledged the object and the manifest and the head
swap has committed; the engine reads the object back by hash before it swaps the head.

**Recovery treats unreadable engine files as evidence**, never as fatal: torn custody metadata, payloads
or segments are kept and reported, and only the engine's own temporaries (`*.pkc.json.w`, `*.part`) are
removed (W35). The prototype's recovery crashed on such files under simulated power loss on FAT.

**Tested.** `proto/review4/mutation/`: a kill at every step of 11 plan and volume combinations (586 kill
points), each recovered twice and retried with the same request, no failure; three deliberately injected
bugs caught; the held-descriptor grid, 0 lost. `proto/real/linux/`: 1,173 SIGKILL points on six Linux
file systems, no failure; **power loss**, replayed through a block-level write log at every flush point,
every write and random reorderings of unflushed writes on ext4, XFS and btrfs: 3,946 crash states of
custody steps, mixed plans, segments and backups under the rules above, none failed, fsck clean. The objects
store's interrupted publication (a kill before and after the head swap) is an M1 exit test (§14).

### 4.5 Edits from outside the engine

Opening an ordinary vault can inventory it in memory. Feature activation starts with a read-only
preview ([Files §4](../spec/pkf-0.16-files.md)). Confirm its current inventory and exact inputs before taking any
write step. Create new paths with no-replace semantics. Publish the manifest after checking the prerequisite files.
The manifest records activation. A partial plan leaves its receipts and recovery evidence (§4.4).

| Who | How it is caught | Outcome |
|---|---|---|
| Obsidian's editor, with a note open | The plugin saves every open view of the file, then runs one `Vault.process` whose precondition is checked inside the callback (§9) | A precondition mismatch is a refusal with a sibling draft, or, for a rebaseable narrow edit, a recomputation (§4.6); without saving first, overlapping edits were garbled 30 of 30 times |
| Obsidian reserializing a header | Compare content hash and raw bytes | A byte-only change invalidates a pending raw-hash precondition but not a rebaseable edit's prior value. Leave the host bytes in place |
| A rename made in Obsidian | Obsidian's rename event, through the bridge; or, without it, the same `id` at a new path, or for a note without an id the same content hash in one inventory (a suggestion, never an identity) | Obsidian has already rewritten the links (Files §13.5); the `.base` links it leaves are proposed after its writes have settled (§9) |
| **Typora** (replaces the file on save; overwrites an external change made less than about a second before its save) | Index update from bytes; the applied-change check (§4.4) | An engine change Typora overwrote is an `overwritten-after-apply` review item, never silent |
| **VS Code family** (saves in place; refuses to save over a newer file) | Index update; an empty read is re-read after a settle interval | A conflict the person resolves in the editor; the engine sees the result as an ordinary edit, or `overwritten-after-apply` if *Overwrite* was chosen |
| Finder, vim, other editors | Index update from the file's bytes, **from stable inventories only** (§4.7) | In carrier mode the carrier owns the bytes; a vim save over a plan's payload imports the payload as a candidate and the plan is `partial` |
| The kit's `pkf` script or another level-1 writer (Operations §2) | Index update from bytes; a new inode at the path | An ordinary outside edit; any pending precondition on the path is invalidated |
| A writer holding a file open after custody | The retained file changes | Imported as a candidate value |
| An independent program editing the **objects form** (Storage §6) | A head the engine did not publish: the sequence advanced, or the swap of the engine's next plan is `contested` | The engine diffs the new manifest against the one it indexed, updates the index, and invalidates pending preconditions on the changed entries; the edit is kept as written. Objects the head names but the bucket lacks are `object-missing` and hold the head's adoption until repaired |
| An mdbase tool editing the mdbase mirror (§6.6) | The mirror file's bytes no longer match the bytes the module last generated | A **type-change proposal**, never a silent regeneration or merge |
| `git checkout`, `reset`, `stash`, `rebase`, `merge`, `pull`, `sparse-checkout`, `clean` | The context id, then the git hint (§4.7); scans wait while `index.lock` exists | Absences are review items labelled `git-change`; nothing is deleted. `git clean` takes no lock and changes no hint, so its removals are ordinary absences |
| The `git-bridge` module receiving commits (§6.6) | The commit's parent tree and the vault's current raw hashes | Changes whose base matches apply as a checked plan; the rest become proposals |
| A sync service removing a file | A local absence in a complete inventory ([Capabilities §2](../spec/pkf-0.16-capabilities.md)) | A reference stays unresolved while its header is absent or unavailable. Only explicit intent can delete a managed note |
| iCloud keeping a conflict as a hidden version | The item's unresolved-conflicts flag on an attribute change (§7) | Offered as a conflict to look at; marked resolved only after the person chose |
| A note appearing (Obsidian, a script, an agent, a sync, an import) | Index update from bytes | Preserve the note as written. Report new conflicts for existing typed relations and offer a repair (Files §13.2) |

### 4.6 The write owner and the safe write route

A vault context has one owner for plainkeep commits at a time. Readers can run in any process. The kernel passes
four fields on each mutation; the first three are Operations' three checks ([Operations §5](../spec/pkf-0.16-operations.md)).

| Field | Checked at commit |
|---|---|
| Target | Unique id from the current header, or a path explicitly allowed for this operation. Check scope, current binding and destination occupancy. An edit whose rendering depends on path must also verify that path dependency. An id held by replication, a `fence-disputed` header or an ambiguous link yields a hold |
| Read precondition | For a body replacement, a delete, a move or a whole-file write: the raw hash of the exact bytes used to calculate the edit, plus file instance where the host can tell; the host checks both when available. For a **rebaseable narrow edit**: the edit's own precondition (below). A create checks a free destination |
| Write owner | The bridge for an open Obsidian vault. The engine under its lease when it can establish that no editor host owns the context. The cloud service for an objects-form vault. Validate the owner for this vault and lease at publish |
| Term | The fencing term of the role the writer acts under (below). The store, the bridge or the provider refuses a stale term at the point of effect |

The content hash supports indexing and change detection. Commit uses the raw hash or the narrow edit's own
precondition. A unique old-text match provides no evidence that the same instance or exact base survived. If
available evidence cannot establish the target, bytes or owner, hold the edit as a proposal.

**Rebaseable narrow edits** ([Operations §4](../spec/pkf-0.16-operations.md)). An agent setting `status` must not
fail because Obsidian autosaved the body a second earlier. So an edit that describes its own change carries its own
precondition instead of the whole file's raw hash:

| Edit | Its precondition |
|---|---|
| `patch` of a header key | The key's prior value as read (or *absent*) |
| `unset` of a header key | The key's prior value |
| `add` to a list | The list's prior value, or at least that the item is absent |
| `remove` from a list | That the item is present |
| `body_edits` append to a section | That the section exists exactly once, by its anchor or heading |

At commit the owner, in one step: re-reads the file; checks that the header is readable and not `fence-disputed`,
that the target check still holds, and that the edit's precondition holds on the fresh bytes; recomputes the edit
against those bytes with the Files narrow writer, which keeps every untouched byte and the changed list's flow or
block style ([Files App. H5](../spec/pkf-0.16-files.md)); and applies the raw-hash check to the fresh bytes it
recomputed from (custody compare in the native store, inside the `Vault.process` callback in the bridge, the
entry's swap in the objects store). If the fresh bytes change again between read and swap, the owner retries the
recomputation at most three times, then holds the edit. The receipt records both raw hashes: the one the caller read
and the one the edit was applied to. Target and owner checks are unchanged. A body replacement, a rename and a delete
keep the whole-file raw-hash precondition.

**Terms: fencing at the point of effect.** A lease on the node cannot stop a disconnected Mac. So every role whose
holder can cause an effect has a **term**, an integer that only grows and is raised each time the role changes
holder:

| Role | Where the term lives | Who refuses a stale term |
|---|---|---|
| A context's writer lease | Device state beside the lease (native); the head record (objects) | The native store's commit (a second process on the same device holding an old term); the objects store's head swap |
| Write authority over a store after a transfer | The source's fence record and the destination's head (§8.1) | The source store (fenced: refuses every swap) and the destination (accepts only the new term) |
| The applying member (below) | Its member record ([Capabilities §2](../spec/pkf-0.16-capabilities.md)), changed only by handoff | Every receiver of an outcome: an outcome under a stale term is refused and kept as evidence |
| A job's lease (§6.3) | The scheduler's durable state | The kernel's effect gateway at dispatch; a provider that accepts a conditional or deduplication key gets the term inside it |

A write the store cannot fence (a disconnected Mac writing its own local folder, which a carrier later delivers)
arrives as an outside edit (§4.5). If it was made under a role whose term has moved on, the outcome it carries is
refused, and the bytes are kept as delivered and reported for the person to reconcile, never adopted as an applied
proposal.

**Desktop registration.** The editor host registers its local listener by exclusive create while
holding the context lease. Keep the listener in the editor host. Additional cooperating views
register as view hosts. CLI, MCP and scheduler submit to the owner. Bind a request to the current
registration, lease and term. A refused connection, silence, bridge disabled, stale registration or
workspace file yields a proposal when it leaves ownership uncertain. A heartbeat can guide a
timeout. It does not prove who has the vault open.

**Headless custody.** Under the lease, the engine can publish only with fresh affirmative
evidence that no editor host owns this context. A host release is useful while its scope and
liveness still hold. Recheck before publish. A previous release alone cannot rule out a subsequent
unobserved reopen. A host whose capability cannot establish the absence of an editor makes a
proposal. The native write follows custody (§4.4). A level-1 writer without Core follows the same rule
([Operations §2](../spec/pkf-0.16-operations.md)): it refuses when the owner check is unknown and a host may be
editing, unless the person runs it.

**Obsidian edit.** Save all open views of the note in registered hosts. Use a single host
transaction, with target id or path, exact read bytes (or the narrow edit's own precondition) and observable
instance checked inside the transform before returning the replacement. After saving, compare each open editor to
the checked disk text. If view bytes or identity changed, or if the host cannot establish editor
safety, keep the typing and hold the edit. The bridge uses narrow header edits. It leaves the other bytes untouched.
§9 records what was measured for this route.

**Native rename.** Obsidian owns the inbound rewrites from its own rename and from a requested
`FileManager.renameFile`. Plainkeep does not run its own edit against affected files during that
window. After host writes settle, inspect the observed results and flag remaining repairs. A
plainkeep-initiated rename needs the target and exact precondition verified at the host commit.
If the open host cannot make that check or link updates are off, propose the rename. A verified
headless owner can commit the explicit move and link plan through custody.

**Owners on other copies.** The owner is per context. A writer on a copy that does not hold the person's editor
(the node, §11.2) has no lock across copies, so:
- it **creates** new records, and writes only to records it alone writes: its own run records and its own log notes
  in a folder granted to the node (for example `Agents/<node>/`). It never appends to a shared file such as the
  person's daily note: a line it wants there is a proposal;
- it **proposes** every edit of an existing note: a proposal ([Operations §6](../spec/pkf-0.16-operations.md)) with
  the target id, the exact raw hash it read (or the narrow edits with their own preconditions), the plan, the actor
  and the token name it acted under (§11.3). A target without an id, or whose id is contested, becomes a proposal
  that asks the person to choose the target; it is never applied unattended.

**Proposals are files.** A proposal is a batch with a deferred outcome, written as a file under
`plainkeep/proposals/` in the canonical form Operations §6 defines, so it travels with the vault at every level: by
the carrier at A4, as an ordinary entry in a transfer, as a branch and pull request in a Git repository (§6.6). Each
proposal file is created once, with no-replace, by its author, and never rewritten. Its per-step outcomes and its
terminal decision are canonical records written by the applying member only (Appendix C gives the canonical JSON).

**One applying member.** Exactly one member, normally the person's main computer, has `applies_proposals: true` in its
member record ([Capabilities §2](../spec/pkf-0.16-capabilities.md)); in the cloud (A5) the service is the applying
member of its vaults. Only it applies proposals, and only through its own write owner with a fresh three-check:
the current target, the exact bytes now on disk (or each narrow edit's precondition), and the owner. Then:
- **the person accepts every carried proposal** on that member. **Consent is bound** to the proposal's uid, the
  target the person reviewed, the preimages (raw hashes or narrow preconditions) and the exact plan. If any of these
  changed since the person saw it (a held proposal whose target moved, a rebased plan), fresh consent is needed. An
  actor name in a proposal is attribution ([Files §14](../spec/pkf-0.16-files.md)), so it cannot select a grant; a
  proposal carries only a non-secret audit identifier of the token it was made under. Automatic apply of carried
  proposals waits for authenticated members (§15). The node's own records need no proposal (above);
- an acceptance re-runs the fresh check;
- a raw-hash mismatch on a whole-file step is `stale` and is never rebased silently. A mismatch cannot tell whether
  this copy is ahead or behind, so the proposal is shown with both hashes. A rebased plan the person accepts is a new
  proposal with a new uid; `stale` is final for the old one. A narrow edit whose own precondition still holds is
  recomputed as above, and the receipt says so;
- `held` is not final: the proposal returns to the queue when its reason clears (bytes arrive, a contest resolves);
  the next attempt needs the consent binding above to still hold;
- before mutating, the member journals "applying <uid>" with the plan and its term (§4.4). It then records each
  step's outcome as it commits, so a crash after step one of two leaves a per-step receipt, never a plan with no
  matching outcome. Recovery finds the entry and either completes the plan or records the outcome it reached. The
  member writes the terminal decision before acknowledging and replicates it. A retry, a restart or a second
  delivery returns the recorded outcome. These receipts are durable state: the applying member's own backup (§8.2)
  captures them, and a restored member rejoins as new and asks for outcomes before it applies anything;
- **handoff**: the role moves only by handoff. The current member stops accepting, drains its in-flight plans to a
  terminal or per-step outcome, writes the outcomes it has, and writes a member-record operation that names its
  successor, the next term and its exact accepted frontier (the last outcome it wrote). The successor starts only
  after it holds that operation and every outcome up to the frontier; receivers validate older outcomes against the
  frontier and refuse later ones under the old term;
- **loss**: a lost applying member is retired ([Capabilities §2](../spec/pkf-0.16-capabilities.md)), which fixes its
  frontier. Proposal application is **frozen** until a successor is named under a new term; the old member's
  proposals with unknown outcomes are reconciled by the person against the files and never applied again
  automatically. A faster failover is part of the experimental managed mode (§7, §15).

Proposals travel across copies only over a carrier whose delivery of `plainkeep/proposals/` and of the feature log
has been verified (§7). Until then the node keeps them as **drafts** in its own device state. A person can read a
draft through the node (§11.3) and **release** it, which writes it as a proposal file, or discard it. Accepting a
draft on the node never applies an edit to a person's note: application happens only on the applying member, with the
consent binding above.

**Receipts.** Every submission carries a deadline and an idempotency key ([Operations §§6–7](../spec/pkf-0.16-operations.md)).
If the deadline passes before commit, return `refused` with `deadline-expired`. Journal the result before acknowledging it.
The same request returns its recorded outcome on retry. Refuse reuse of the same key for a different request. A
failed precondition or an uncertain commit owner is a visible result. A receipt includes the request id, owner,
lease and term, the checked precondition (both raw hashes for a rebased narrow edit), target and store. An applied
receipt includes the new raw hash. A contested, held or proposed result includes the observation that blocked the
commit and the proposal or recovery path. Every surface returns it in the Operations result envelope
`{valid, outcome, result, diagnostics}` (Operations §9).

### 4.7 Index

- **One schema, two places.** The index is SQLite only, and its tables are **`pkf-store/1`'s index tables**
  ([Storage App. S](../spec/pkf-0.16-storage.md)): the current inventory (entries with path, kind, size and raw
  hash), decoded headers and bodies, the content hash, links, and a nullable id. In the native store they live in the
  context's `index.sqlite`; in the objects store the same tables are the database half of the objects form. So a query
  compiled for one runs on the other, and dropping either and rebuilding it from the files or the bucket gives the
  same rows. Core's engine-only tables, which `pkf-store/1` does not define, carry the prefix `core_`: link results
  with both functions (`navigate`, with the candidates where it is host-dependent, and `target`), bindings, collision
  keys, full-text rows (FTS5), the **chunk index** and the dirty-path queue. The index can always be rebuilt.
  Bindings are diagnostic history. A rebuild never removes a current bare-name ambiguity or authorizes an action by
  old path.
- **No authoritative rows.** Nothing in the index is the only copy of anything. The tables store of r15 is retired
  (R131); dense data, if it returns, is the `records` capability, decided against a measured workload
  ([Capabilities §3](../spec/pkf-0.16-capabilities.md)).
- **Queries.** [Query](../spec/pkf-0.16-query.md) level 1 compiles to SQL over these tables: the structured filter,
  the total order with a final path tiebreak, the defined missing and null ordering, pagination by a cursor bound
  to its snapshot, and one captured instant and time zone per query.
- **Staying correct.** Watcher events feed a durable dirty-path queue with a commit cursor. After a gap
  (an overflow, a context change, a restart without a resume token) a full inventory runs; it compares
  `(size, mtime_ns, ctime_ns, inode)` and hashes on any difference: in the test, 100 of 1,000 edits made
  during a gap kept their size and modification time and were caught only by `ctime`. After catch-up, the
  index must equal a rebuild. In the objects store a gap is a missing head sequence number, and catch-up is a
  manifest diff.
- **An inventory counts only if it is stable** (W39): no `index.lock` in the worktree's git directory
  when it starts, and the same context and the same **git hint** at its start and its end. The hint is
  HEAD, the commit it resolves to, the index checksum (the index file's last 20 bytes), `refs/stash`, and
  the markers `MERGE_HEAD`, `CHERRY_PICK_HEAD`, `REVERT_HEAD`, `rebase-merge/`, `rebase-apply/` and
  `sequencer/`. HEAD alone misses `reset --hard` on the same commit (3 of 3), `stash -u` (4 of 4) and a
  non-cone sparse checkout (5 of 5). An unstable inventory is discarded and repeated. Without this rule,
  scans during a checkout read 5 half-written files and made three times the review items (113 against
  37 over 23 scenarios).
- **Moves.** A path whose inode changed is the same path rewritten (git always writes a new inode; vim
  never does), not a move. A move is matched by inode only for local renames (`git mv`, Finder), and by
  id for renames that arrive through a carrier (W40); a note without an id that vanished at one path while the same
  content hash appeared at another is a **suggested** move, shown, never an identity.
- **Placeholders** (W25). The scanner runs with dataless materialisation **off**
  (`setiopolicy_np(IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES, …, OFF)`; a read then fails at once with
  `EDEADLK`). A file with `SF_DATALESS` is *unavailable*: listed, never missing, never hashed. While its
  size and inode match the index it keeps its last raw hash as repair evidence; otherwise mark it
  changed-unavailable. An unavailable file supplies no current target evidence.
  Eviction and download change ctime, so a dataless transition alone never schedules a hash. Reading an
  unavailable file is an explicit per-file request (about 1 s each, measured), made only when an
  operation needs its bytes; the engine sets the policy on for that read, never to its default, which
  also refused reads in the test. Under 0.8's "hash on any difference", every evicted file would have
  been downloaded.
- **Scratch files and empty reads.** Editor scratch names (`*.md.sb-*`, `*~.md`, `.*.md.swp`) are never
  indexed as notes; an empty or missing file is re-read after a settle interval before any decision (W47).
- **Opening is not editing.** Opening a file in Typora adds `com.apple.lastuseddate#PS`, which changes
  ctime but not bytes; the re-hash finds no change (W50).
- **Freshness** is a watermark: `snapshot(scope, min_freshness)` returns only after an inventory of the
  scope newer than the request; plans carry the snapshot token. At commit, recheck target, exact bytes (or the
  narrow precondition), owner and dependent occupancy. A snapshot watermark cannot authorize a mutation by itself.
- **Chunks** (one per section, plus text before the first heading; keyed by path or id, content hash and
  sequence; UTF-8 byte offsets into the canonical body; the section's selector; a token estimate) serve
  `context()` for agents (§11.1).
- **Measured at 100,000 records** (70,000 files and 30,000 table rows, before tables were retired; Python, so upper
  bounds; a cold disk cache could not be produced without administrator rights):

  | Measure | Result |
  |---|---|
  | Warm open | 2–9 ms |
  | Full inventory | 0.3–0.75 s |
  | Catch-up after a watcher gap | 1.1–3.6 s; equal to a rebuild |
  | Rename linked from 4,290 files and 1,000 rows | 2.4 s, 0 post-validation problems |
  | Chunk index | 321,597 chunks in 16–42 s |
  | Phone memory, checkpoint applied row by row | 60 MB peak (104 MB if a 4 MB chunk is decoded whole) |

- Earlier Rust measurements at 10,000 notes still stand: first index 1.31 s, warm start 42 ms, reindex
  2.1 ms, durable commit 10.1 ms, FTS5 search 6 ms.

### 4.8 Attention

**One queue holds everything that waits for a person**, from every module and every host: `attention(filter)` and
`act(item, action)` (§11.1), the plugin's attention view, the web app's inbox and the CLI's `review`. Each item has a
**class**, a subject (notes, paths, ids, a plan, a proposal, a run or a transfer), the evidence, the actions it allows
and a **default action**. **An ordinary note raises nothing**: no item exists for a new note, a renamed note, a
missing note nobody references, a non-portable name, a same-name pair or a `fence-disputed` header; those are
diagnostics, shown on request (Files §13.1). An operation *held* by one of them raises a `plan` item.

| Class | Raised by | Default |
|---|---|---|
| `id` | `id-contested` for an observed duplicate, `id-reappeared`, `id-left-note`, `id-competing` ([Files §12.3](../spec/pkf-0.16-files.md)) | None: references stay held until a person chooses; the resolution travels in the log |
| `missing` | A durable or typed target is missing in a complete local inventory | After 30 days unanswered the item closes and logs nothing; the reference stays `missing` |
| `conflict` | Carrier conflict files that hold an id, iCloud hidden versions with a competing id, `overwritten-after-apply` (§4.4), outside edits that arrived under a stale term (§4.6); siblings in experimental managed mode | After 30 days unanswered the item closes and logs nothing; no default logs a `resolve` |
| `link` | `became-ambiguous`, `retargeted` or `id-path-mismatch` ([Files §9.4](../spec/pkf-0.16-files.md)). `.base` links a rename left behind | The path-form repair, as a proposal |
| `fault` | Typed faults a plan did not introduce but the person asked to see; `changed-after-<status>`, `append-only-changed`, `duplicate-<key>`; `header-in-body` | A repair preview where one exists |
| `plan` | Partial, contested and held plans, expired submissions, and **proposals** waiting for acceptance (the bridge silent, Obsidian open without it, link updates off, a node or agent edit, a bundle write; §§4.3, 4.6, 9) | None |
| `transfer` | A transfer waiting for acceptance; a refusal list (symlinks, case collisions, unavailable files, `external-unavailable`); a source edited after its pin (§8.1) | None: the source is kept until the person accepts |
| `mirror` | A mirror edited by another tool (§6.6): offered as a type-change proposal | None |
| `retention` | Custody or retained manifests past their policy, unverified releases (§4.4) | None |

Queue timing is engine policy. It can coalesce notices while the identity remains held. It cannot
resolve an id, remove a file or record a tombstone. Modules raise these items through the kernel.

## 5. Providers

| Kind | Interface (sketch) | Examples |
|---|---|---|
| Embedding | `embed(texts or images) -> vectors`, `dimensions`, `model_id` | fastembed, Ollama, hosted APIs |
| Language model | `complete(messages, json_schema?)`, `model_id` | Ollama, LM Studio, hosted APIs |
| Remote | `exchange(state summary) -> changes`, `put(changes)`, `ack` | Another machine (SSH), a plainkeep node or service, a Git remote (§6.6), the X API, IMAP |
| Format | `import(source) -> notes and files`, `export(notes and files) -> target` | Notion, Craft and Anytype exports, OKF, JSONL |
| Extractor | `extract(bytes, media_type) -> text, segments, metadata` | OCR, speech to text, PDF, readability, media probe |

A bucket and a database are not providers: they are the objects store (§4.2), and a vault moves into or out of them
only by a transfer (§8.1).

Rules:
- Providers are configured per machine (or, in the cloud, per organisation), never in the vault.
- Credentials are references (an environment variable name or `op://…`).
- Results carry the provider's identity (`model_id`).
- A provider that fails fails its module's call, never the kernel.
- An effect a provider makes is fenced and receipted (§6.3).
- **Data leaves the machine only through a grant checked at dispatch** (§6.2), and only what the
  **egress policy** allows. The policy belongs to the engine or the service, not the format
  ([Files §14](../spec/pkf-0.16-files.md)): rules a person sets, kept with the grants, that withhold records by any
  property, type, area link or path (for example everything linked to `health`, or tagged `private`). **An area rule
  follows `projects` links transitively**: a project that names `health` as its area, and its tasks, are withheld with
  it ([Conventions §3](../spec/pkf-0.16-conventions.md)). A withheld record is never sent to a provider marked
  remote, and neither is anything derived from it. **Every consumer is a destination**: an MCP client is registered
  as local or remote, and what reaches a remote one (a hosted model behind a local MCP socket) passes the same policy.

## 6. Modules

### 6.1 What a module can do

- read through the kernel, within its scope (§6.2);
- subscribe to events;
- answer queries;
- submit Operations requests: propose, or apply under an `apply` grant, through the commit protocol;
- run jobs, with fenced and receipted effects (§6.3);
- contribute validators for a convention;
- contribute part readers (link and text extraction for a file format);
- keep device state in `<device state>/engine/<context>/<module>/`, and state every copy needs as records
  of the module's own types, or as operations in the feature log. **Nothing else goes under `plainkeep/`**
  ([Files §3](../spec/pkf-0.16-files.md));
- use providers.

A module never writes files, objects or rows itself. Every record it writes carries `generated_by` and
`derived_from`, written by the kernel from what the module actually read ([Files §14](../spec/pkf-0.16-files.md)).

**First-party only, for now.** First-party modules compile into the engine as optional features and run under the
same grants as any module would. They keep **scoped grants, effect receipts and `unknown` outcomes from day one**,
plus fencing at the point of effect. The third-party WebAssembly ABI, presentation mirrors, CloudEvents and a durable
workflow runtime are deferred (§6.5, §15); CloudEvents becomes the envelope for external events when `subscribe` is
offered to outside consumers.

### 6.2 Manifest and grants

```yaml
name: semantic-search
version: 0.1.0
kernel_api: ">=1,<2"
implements_features: []
reads: [note, source]                  # types; "*" needs explicit approval
fields: [title, summary, keywords]     # the approved field view; omitted: every field of the types it reads
writes: none                           # none | propose | apply, optionally per type
providers:
  embedding: {send: [note, source], remote_ok: false}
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

**Scope comes first.** A module's scope (its types, its field view, and the egress policy for its destinations) is
applied **before** link traversal, aggregates, result counts and provider dispatch, not after: a due-date module that
reads tasks receives tasks' `due` and `status`, never the journal bodies those tasks link to, and a count it asks for
counts only records it may see. A result that would reveal a withheld record says only that something was withheld.

**Types are proposed, not applied.** A module or agent that adds or changes a type note in `plainkeep/types/` does
so as a proposal: a plan whose preview shows the type note, the result of `check_type` (§11.1), its JSON Schema
projection ([Types §6](../spec/pkf-0.16-types.md)) and every record the change would leave invalid. A person applies
it, unless that person granted the module `apply` on `plainkeep/types/`. A person editing `plainkeep/types/` by hand
is an outside edit (§4.5): the type note is checked, and used only if it passes.

**Scoped apply.** A person may grant a module or an agent `apply` for one scope instead of proposing: the
records a hub links (an LLM wiki's index, [Conventions §2](../spec/pkf-0.16-conventions.md)), one type's records, or
one project's records. Everything outside the scope stays a proposal.

**Requests sync; grants do not.** `plainkeep/modules/<name>.md` is a request every copy sees; it grants
nothing ([Files §14](../spec/pkf-0.16-files.md)). An effective grant lives in the context's `grants.sqlite` (or, in
the cloud, in the organisation's service policy), is made by a local person (or, later, a signed team policy), and is
**pinned** to: the module artifact's SHA-256; the capability; the provider's local configuration digest (endpoint,
model, whether it is remote); the approved field view; and the PKF behaviour that can change the effect, namely the
content hashes of the type notes whose behaviour keys the module acts on and the library lock entries it relies on
([Types §§9–10](../spec/pkf-0.16-types.md)). A change to any of these suspends the grant until a person re-approves
it.

**Checked when the call runs.** A provider call is checked at dispatch, not when its job was queued. A
grant's epoch is the number of matching revocations this device has applied. **Every revocation the
device has seen, and how far it had read each member's log, is remembered outside the vault**, so
restoring an old log together with an old grant database cannot bring a revoked grant back (in 0.7 it did
in 7 of 250 random restore sequences), and a rewound log is detected. A revocation made on another member
takes effect when it arrives; a vault may opt in to a lease that requires a recent heartbeat from every
active member before any remote call.

**Remote-capable instances get only what the egress policy allows.** A module instance that can send
data to a remote provider receives only policy-allowed data on every input path: record reads, query results, job
arguments and progress, and local-provider results are filtered before they reach it. 0.7 offered "fresh instances"
for modules that read private data; one leaked private text through its job progress and another through its
queries. A module that needs withheld data runs local-only.

**Provenance** is assigned by the kernel to everything a module writes: records, state, caches,
attachments, logs and provider requests. The egress policy follows it to every exit: anything derived
from a withheld record is withheld too, exports, take-out to a shared destination and publishing included
([Storage §7](../spec/pkf-0.16-storage.md)).

### 6.3 Jobs

Long work (embedding a thousand notes, transcribing an hour of audio, an agent loop) runs as jobs:
- **bounded**: a budget of time, calls and tokens;
- **cancellable**, and cancellation reports whether the work ran, did not run, or is unknown;
- **resumable**: progress lives in module state;
- **one owner** per job, holding the job's lease and its **term** (§4.6).

**Side effects have receipts.** Before a provider call with an effect, the job writes a durable *pending*
receipt, with the term it holds; after it, the result. A crash between the two leaves `unknown`, never a silent
retry: the job retries only when the provider offers a deduplication key, and otherwise asks. A provider timeout is
`unknown`, not failed. In 0.7 a call that succeeded just before the worker died was made again; now a
kill at any point of the 30-case grid gives at most one effect.

**Fenced at the point of effect.** Every effect goes through the kernel's effect gateway, which checks the job's term
against the current lease term immediately before dispatch, under the lease, and refuses a stale term with
`term-stale`. Where the provider accepts a conditional request or a deduplication key, the term is part of it
(`<job>:<term>:<step>`), so a worker that lost its lease while a request was in flight cannot have that request
honoured twice. A worker on another machine whose lease expired (a disconnected Mac that still thinks it runs the
morning job) cannot write into the vault through the node's store, and its carried writes arrive as outside edits
under a stale term (§4.6). Effects plainkeep never makes on its own (sending, posting, paying) stay drafts.

**Schedules** name a timezone and say what happens across daylight-saving changes and missed runs: a
daily slot that does not exist on the spring change day runs at the next valid time, an hourly schedule
has 23 or 25 slots on change days, and missed runs are either collapsed into one or skipped, as the
workflow declares. Tested for Europe/Budapest.

An agent loop's writes are plans, applied only through the plan state machine under the module's
`writes` grant (propose by default), grouped in a run (§4.4).

**The node's timetable.** Today `launchd` runs plainkeep verbs on the Mac. On Core the `schedule` module owns the
timetable and the node runs it (§11.2). An illustrative timetable (times are examples, set per vault):

| Job | When | Modules | What it writes |
|---|---|---|---|
| Morning start | 07:00 daily | schedule · action · journal | The node's own log line; the due list; a proposal to today's entry |
| Connectors | hourly | connectors | New source records (X bookmarks, readers) |
| Extraction queue | continuous, budgeted | media · extractors | Derived text and transcripts |
| Enrich and embed | after extraction | ai-assist · semantic-search | Derived summaries and keywords; vectors (device state) |
| Index refresh | on change, plus a nightly check against a rebuild | kernel index | Device state only |
| Knowledge freshness | nightly | knowledge | Stale and orphan proposals |
| Evening close | 21:00 daily | schedule · journal | The node's own log line; a proposal to today's entry |
| History capture | nightly | sync (history) | A Git commit from a verified capture (§8.3) |
| Backup | nightly, verified | backup | A verified backup of the vault, the log and the node's device state (§8.2) |
| Weekly review | Sunday 18:00 | schedule · action · knowledge | A shipped-and-stalled summary, as a proposal |

### 6.4 State

| Class | Meaning | Example | Losing it costs |
|---|---|---|---|
| Rebuildable | Derived from the vault | Index, vectors, thumbnails | Time |
| Durable | Information the vault does not hold | The plan journal, run and effect receipts, the applying member's outcomes before they are published, drafts, sync state, transfer journals, the scheduler's last runs, connector cursors | See the module's own entry; each must name its fallback |

Durable state lives in SQLite (or the service database) with synchronous writes. Related updates (appending a queue
item and recording a run) are one transaction. It is backed up separately from the vault (§8.2).

### 6.5 Sandboxing third-party modules (deferred)

**Deferred, and for third parties only** (R133). First-party modules are compiled in as features and run under
grants (§6.2); nothing an ordinary vault uses needs the sandbox. The design and its prototype are kept here as the
starting point for when third-party modules have a named consumer. Third-party modules would run as WebAssembly
components (WIT interface) under wasmtime. The prototype (`proto/sandbox/`, wasmtime 51) passes 15 tests. In every
one, an unrelated commit keeps completing while a misbehaving module runs.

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
- **Privacy is structural.** An instance that can send data to a remote provider receives only
  policy-allowed input on every path (§6.2). Checking the record ids a module declares was bypassed by leaving
  them out, and per-call taint leaked through the instance's own memory.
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

So per-record module hooks during indexing would be affordable.

### 6.6 First-party modules

| Module | Purpose | Providers | Writes | State | Milestone |
|---|---|---|---|---|---|
| types | [Types](../spec/pkf-0.16-types.md): activation, validation, defaults and inverses, the JSON Schema projection, templates, read-only bundles, collections, behaviour keys and protection checks, the library and its lock | none | through a checked plan | kernel receipts for freeze evidence | M2 |
| knowledge | The `knowledge` convention ([Conventions §2](../spec/pkf-0.16-conventions.md)): operations (extend, confirm, supersede, link, add to a hub), claims and their gates, citations and drift, freshness, the LLM-wiki recipe, themes | none (semantic gate when semantic-search is on) | propose or apply | rebuildable | M2 (operations), M4 (freshness jobs) |
| action | The `action` convention ([Conventions §3](../spec/pkf-0.16-conventions.md)): statuses, recurrence, periods, due and overdue | none | apply | none | M2 (validation), M4 (jobs) |
| media | The `media` convention ([Conventions §5](../spec/pkf-0.16-conventions.md)): seals, captured files, originals in declared external roots, derived data with provenance and the re-extraction rule, previews, part readers (tldraw, Excalidraw JSON, Canvas JSON, SQLite schema, EPUB, STL) | extractor | propose | rebuildable | M4 |
| capture | Turns a bundle from a share sheet, a Shortcut or the browser extension (URL, HTML, selection, files) into a new source record with twins (§6.8) | extractor | apply (new records only) | none | M4 |
| journal | One line per run in the day's entry ([Conventions §3](../spec/pkf-0.16-conventions.md)); optional. On the node, lines go to the node's own log note, or to the day's entry as a proposal (§4.6) | none | apply (the day's entry on the applying member; the node's own log note on the node) | none | M4 |
| full-text-search | Ranked search over the index, part text included, with property facets | none | no | rebuildable | M1 |
| semantic-search | Vector search blended with full text, including images | embedding | no | rebuildable | M4 |
| ai-assist | Distil, triage, describe, summarise | language model | propose | none | M4 |
| schedule | Due workflows and the agent queue (§6.3) | none | propose | durable | M4 |
| sync | The `replication` capability in carrier mode across copies (§7); history on the node (§8.3) | remote | apply | durable | M4 |
| git-bridge | Mirrors a vault to and from a Git remote; proposals as pull requests (below) | remote | apply when both ways; proposals otherwise | durable | M3 |
| interop | Host-profile mirrors (the mdbase mirror, below); projections of bundles into tool folders (`.claude/skills/`, Codex); conversions from Notion, Craft and Anytype exports, OKF and JSONL with a receipt | format, extractor | propose mirrors and projections; apply on conversion | durable (last generated bytes) | later (mdbase after M2) |
| evidence | The `evidence` convention: reviews and their projections, corrections, redactions, purge ([Conventions §4](../spec/pkf-0.16-conventions.md)) | none | propose | rebuildable | deferred |

r15's `bridge` module (keeping an external Postgres database in step) is retired: the objects store and its
`pkf-store/1` database are that database, published and rebuildable (R120). Whole-vault import and export are
transfers in the kernel (§8.1), not conversions; `interop` keeps only conversions from foreign formats.

**Lifecycle.** Compute the display (effective) value from the current type note; a displayed default never activates
behaviour ([Types §5](../spec/pkf-0.16-types.md)). Run an effect only from an explicit valid status. Check transitions
against the stored prior state. Preserve freeze evidence in checked receipts across an index rebuild. A backward
status step carries that evidence forward. An explicit unfreeze is a checked plan that names the record and
protection it releases. When an imported record lacks the evidence needed to validate a protected edit, hold it and
ask. Keep external bytes and report a violation when the prior protected value is known. The action module creates
one successor for each checked task-note completion, keyed by the completion receipt. The Tasks plugin owns repeating
checkboxes.

**Mirrors and projections are derived.**
- A mirror is keyed by the type's `name`, never by its label, and written only under `plainkeep/mirrors/<host>/`, or
  at a root path the person consented to in a checked preview. It is created with no-replace.
- The module keeps the bytes it last generated for each mirror. It regenerates a mirror only while the file still
  has those bytes; otherwise it shows the edit as a diff and, where the host field maps to a type-note key, as a
  **type-change proposal**. `generated_by` in a file never authorizes replacing it.
- A mirror for a profile whose rows are documented but not measured (Tolaria, [Hosts §4](../spec/pkf-0.16-hosts.md))
  is preview-only.
- A projection outside the vault is a **copy** by default, made through a checked preview of its destination and
  checked against the layout the tool accepts. A symbolic link is offered only on request, with the warning that a
  tool writing through it edits the vault. A projection that drifted is reported, never merged back.
- **Presentation mirrors** (Obsidian `.base` views generated from a type's display hints, Tolaria type notes) are
  deferred (R133).

**The mdbase mirror** ([Hosts §5](../spec/pkf-0.16-hosts.md); after M2). So that a generic mdbase reader can read and
validate a PKF vault offline, `interop` generates, with a preview and the person's consent:
- `mdbase.yaml` at the vault root, the one root file outside `plainkeep/`, written only with consent and named as
  such in the preview: `explicit_type_keys: [type]`, `validation: warn`, the vault time zone, `types_folder` under
  `plainkeep/mirrors/mdbase/`, and `exclude` for `plainkeep/**`, the templates folder and each bundle's member paths.
  `id_field: id` is set only while the id namespace has no collisions, because it makes a simple wikilink try an id
  before a file name;
- one mdbase type file per PKF type under `plainkeep/mirrors/mdbase/`: no `match` section (a folder never decides a
  type), `schema` from the JSON Schema projection with `additionalProperties: true`, links from `link(type)`
  properties, read defaults from the display default, uniqueness as `enforce: report`, a path pattern from `folder`
  and `name_format` with no path-stored fields, and no lifecycle.

The mirror is regenerated only while its bytes still match. An mdbase tool that edits a mirror file produces a
type-change proposal, never a silent discard or merge. The claim is that a generic mdbase reader can read and
validate the vault offline; TaskNotes completing a task with its intended status and recurrence is a separate
integration test, not claimed. Divergences (the bare-link tiebreak, path keys against Obsidian's `toLowerCase`, the
collision suffix, root-anchored links, ids absent on records an mdbase tool created) are listed and tested in the
profile.

**The Git bridge** (`git-bridge`, M3). It mirrors a vault to and from a Git remote, so an organisation can keep its
repository as the home of its wiki and procedures while using plainkeep at A2–A5, and so an A5 vault can be read and
reviewed on GitHub:
- **Remote.** A person configures the remote and approves it once. Every push is a transmission: before it, every
  commit and blob the remote would receive is checked against the egress policy (§5), and the push is refused with
  the path and commit if any is withheld. Approving an address does not approve its contents.
- **Outbound.** Commits are built from a pinned, verified capture (§8.3), never by staging a live folder; in the
  objects store, the capture is a manifest, so the commit tree is built from objects directly. Runs are attributed
  with `PKF-Run` and `PKF-Actor` trailers only along an unambiguous receipt chain (§8.3).
- **Inbound.** Fetched commits on the tracked branch are verified (the Git host profile's rules: byte fidelity,
  `.gitattributes` `* -text`, case collisions, LFS pointers as unavailable files; [Hosts §3](../spec/pkf-0.16-hosts.md))
  and applied as a checked plan: a changed path whose base (its blob in the commit's parent) equals the vault's
  current raw hash is applied; any other change becomes a proposal. A force-push that rewrites published history is
  refused and reported; nothing is deleted because a remote forgot it.
- **Proposals as pull requests.** A proposal file can be carried as a branch `pkf/proposal/<uid>` and a pull
  request. The pull request's merge is the acceptance (Operations §6); the bridge sees the merge arrive inbound and
  records the terminal decision `applied` with the merge commit. A pull request closed unmerged records `rejected`.
  Opening a pull request is a transmission and needs the same one-time approval and egress check.
- **Writes from people on GitHub.** Commits and merged pull requests made directly on the Git host arrive as inbound
  changes; their author is recorded as the actor from the commit, as attribution only.
- When the vault's carrier is Git itself (every copy a clone), the bridge is not needed: §7's Git rules apply.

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

### 6.8 Ingestion and extraction

**One pipeline for everything a person saves.** A bookmark, an article, an X post, a photo, a video or a voice memo
take the same six steps; only the extractor changes. The original is kept and sealed; anything a program extracted is
marked as derived, so it can be redone with a better model without losing the person's edits
([Conventions §5](../spec/pkf-0.16-conventions.md)).

| Step | Module | What happens |
|---|---|---|
| 1. Arrive | sources | The browser extension, the iOS share sheet or a Shortcut, a connector (X bookmarks, readers), the CLI, Obsidian, a drag into the app, email and calendar (later). The extension and the phone post to `plainkeep serve` on the node with a capture-only token (§11.3); with no node, the extension reaches the desktop app through native messaging |
| 2. Capture | capture | A capture bundle (URL, HTML, selection, files) becomes one **new** source record through a plan, never an edit of an existing note. Its id is derived from its external id ([Files §12](../spec/pkf-0.16-files.md)), so a second clip, a rerun or two offline devices make one record |
| 3. Keep | media | The original (photo, PDF, recording) is kept as a file and sealed by `file_sha256`; an article snapshot or platform captions are sealed as `## Content` |
| 4. Extract | extractor providers | Images, PDFs, speech, web pages and video, by the defaults below |
| 5. Understand | ai-assist, semantic-search | Description, keywords and summary as derived text with provenance (`by=`, `model=`, its own hash); embeddings; concept notes and a hub or project link as proposals |
| 6. File | knowledge, attention | The person triages the proposals; accepted ones are linked from a hub and cited by notes. Re-extraction never overwrites an edit: if derived text was edited, a rerun writes beside it (for example `## Transcript (whisper)`) |

**Where originals live: declared external roots.** Large originals may stay outside the vault folder, as `~/files`
does today. The manifest declares such a root with a portable name (`roots: ["files: ~/files"]`), and a note refers to an
original as `root:files/<path>` ([Files §10](../spec/pkf-0.16-files.md)). A client's original under `in/` is
append-only: it is kept unchanged and sealed; work copies go elsewhere. A whole-vault transfer captures the
referenced files of declared roots as objects and remaps the root on restore ([Storage §7](../spec/pkf-0.16-storage.md));
an undeclared absolute path, a URL or a cloud placeholder cannot satisfy a complete transfer and is reported
`external-unavailable`. In the objects form a declared root is a set of objects like any other; take-out writes it
to a folder the person names.

**Default extractors**, chosen from the extraction test (`proto/extract/`):

| Input | Default | Fallback, or for other languages |
|---|---|---|
| Images | Apple Vision: 0.2 s and 67 MB per page; CER 0.000 on clean text and phone photos | tesseract `eng+hun` (Vision has no Hungarian). Vision splits receipt columns, so line boxes decide the layout |
| PDFs | The text layer, when a page has 40 or more characters | OCR per page |
| Speech | whisper.cpp large-v3-turbo: WER 0.006 on English and 0.17 on Hungarian, real-time factor 0.1–0.2 | Apple's on-device speech for fast English (WER 0.006, real-time factor 0.017). It has no Hungarian |
| Web pages | readability | The raw HTML kept as the original |
| Video | Platform captions when present, captured and sealed | The audio through speech to text, as derived `## Transcript` with line anchors (`^t0072`) |
| Vision language models (qwen3-vl:4b) | Opt-in provider only | 7 s and 5 GB per page, and it silently dropped every price on a receipt |

On iOS, a capture keeps the original and extracts on the device only in languages Apple supports. The node or the
desktop extracts the rest after the record arrives.

**One workflow, every level.** The pipeline is also the acceptance test for module boundaries (§13): a phone captures
a PDF; Core stores its exact bytes; an extractor produces a derived note; the person edits the transcript; a second
extraction keeps the edit. Then the vault moves to the other storage form and the same steps run again.

### 6.9 Connectors

Calendar, email, X bookmarks and readers are modules with a remote or format provider. They:
- create records with deterministic ids from their `external_ids` ([Files §12](../spec/pkf-0.16-files.md)), so
  re-running, or two offline devices importing the same item, never duplicates;
- keep cursors as durable state;
- write through plans;
- never transmit (outbound actions produce drafts).

## 7. The sync module

[Capabilities §2](../spec/pkf-0.16-capabilities.md) defines `replication`: what copies record and agree on. The
sync module moves and verifies it. **Only carrier mode is on the milestone path** (M4). Managed mode is an
experimental capability with no milestone (R132); its design and evidence are kept at the end of this section as its
entry conditions.

**Carrier mode.** A carrier (Obsidian Sync, iCloud Drive, Git, Syncthing, Dropbox) owns note and asset paths and
bytes, and the files under `plainkeep/`: proposals and their outcome records are files, carried like any other. The
feature log (Appendix C) carries only what files cannot carry safely: identity holds and resolutions, explicit delete
confirmations for known ids, module requests and revocations, membership, and the applying member's role and term.
A receiving peer reads Markdown changes from the carrier; it never applies a Markdown mutation from the feature log.
Peers check delivered segment and checkpoint hashes, wait for gaps, and apply each operation uid once.

**Verified delivery.** A carrier has verified delivery only when a fresh peer with no local engine state has rebuilt
the expected state from what that carrier delivered: the feature-log segments and checkpoints, and the proposal and
outcome files under `plainkeep/proposals/`. Compare the rebuilt feature state with the expected operation coverage,
and the proposal files with the expected set. Record the carrier and the settings used. A visible directory, an
upload indicator, or publication on the author cannot pass that check. File delivery (a note's bytes) and
feature-state delivery are verified separately: one proves nothing about the other.

**Identity and attention.** A readable header supplies identity. A duplicate observed in readable headers or reported
by a verified hold fences affected action targets immediately. Keep the contest if one copy disappears. Scan counts
can delay a notification but do not release its hold. Assigning writers retain receipts so they can report a lost id
after sync. Similarity, previous bindings and iCloud's hidden versions are repair evidence. A placeholder stays
unavailable. Use current header evidence at the write boundary. [Files §12.3](../spec/pkf-0.16-files.md) defines the
one surviving unobserved-copy case.

**Resolution.** A checked repair binds the id and observed exact bytes to each candidate. Emit the resolution only for
the checked header outcomes. A peer keeps a hold until it has both the accepted operation and verified matching
headers, in either order. Handle a changed candidate or reused path by holding the resolution. Receiving a resolution
never replays a Markdown edit. A saved reference known to name a split candidate stays held until a person repairs
that reference. An explicit delete confirmation of an id records intent and can hold an apparent reappearance. It
never removes a carrier file on a peer.

**Transport and custody.** In carrier mode the carrier delivers the log segments with the files. A node may also
exchange segments over SSH or `plainkeep serve`. Fence forks. Repair segments by requesting verified copies from
peers. Pruning and membership checks follow [Capabilities §2](../spec/pkf-0.16-capabilities.md) and
Appendix C. A phone never counts as a checkpoint custodian.

**Git.** Bind branch context to `branch.<name>.plainkeepContext` (§3.1). Wait while `index.lock` exists. Before
checkout or a pull that changes the tree, check the index, source tree and destination tree for collisions
([Files §8](../spec/pkf-0.16-files.md)). A source case collision deleted the other branch's note in the earlier APFS
experiment. A path missing after a Git operation is a local observation. A Git merge policy must preserve conflicts
that need a person's review: `merge=union` can hide a header conflict by putting the second header in the body. A
complete conflict block in a body is reported as `conflict-markers`. Git used to keep a vault's history on a node is
not a carrier (§8.3).

**Earlier measurements.** The six carrier models in `proto/review6/carrier/` had zero scan
writes or automatic id rewrites in 4,200 histories. A byte-identical path replacement passed
the old hash-only precondition in 12 of 12 cases. On 300 adversarial histories the four-scan
policy let 23 references follow a copy. Holding immediately reduced that count to 5, all in
the unobserved-copy class, and increased attention items by 420. These are simulation counts.
See [Page 27](../pages/27-review-response.md) for the round-seven tests and live carrier work.

**Managed mode (experimental).** In managed mode the engine itself carries explicitly admitted records through the log
and an object transport ([Capabilities §2](../spec/pkf-0.16-capabilities.md)). It is not built until a real carrier
trial shows that carrier mode plus proposals plus the objects store cannot meet a need. Its design so far:
- Require explicit admission and a verified id before carrying a record. An id assignment or a feature activation is
  not admission. Bundles are not admissible. Use the existing causal log and content-addressed file bytes. Only
  explicit deletion may create a tombstone.
- An admitted note's moves use the `former` chain. Measured (`proto/review5/sync/`): plain moves under 0.9's rules
  left 15 silent duplicate ids for 5 late edits; with the `former` chain, 200 random histories had 0 violations and 0
  silent duplicates.
- **Entry conditions** (the round-ten findings it must answer first): a monotonic role generation and exact accepted
  frontier for every role transfer; checkpoints that include pending and terminal proposal uids, per-step outcomes,
  the owner term and the frontier; a fence on a lost member that holds while it is unreachable, and a way to learn
  which proposals it applied before a successor is promoted (faster failover of the applying member, §15); and the
  merge rules for headers, coupled units, canvases and append-only sections, tested against carriers that reorder,
  duplicate, rewind and drop.

Moving from carrier mode to managed mode is an explicit change of mode with its own admission, never a side effect of
adding a node or a service.

## 8. Transfer, backups and history

Tables and transitions are gone (R131): there is no `vault.sqlite` of authoritative rows, no guard function, no
`pk_inbox`, no `tables/2` verification and no cohort transitions. What r15 used them for is now a transfer between
storage forms ([Storage §§7–8](../spec/pkf-0.16-storage.md)), and dense data waits for the `records` capability.

### 8.1 Transfer, import, export and take-out

A **transfer** moves a whole vault between two encodings (folder ⇄ objects, folder ⇄ folder, objects ⇄ objects, or
to an archive) so that the destination's tree hash equals the source's ([Storage §7](../spec/pkf-0.16-storage.md)).
Storage defines what survives, what may differ and what is refused ([Storage §8](../spec/pkf-0.16-storage.md)). Core
carries it out with a **transfer journal** in device state, so every step can be resumed after a crash:

1. **Pin the source.** In the folder form, pin after the index has caught up, as for a backup (§8.2), recording the
   raw hash of every entry and the `pkf-tree/2` manifest. In the objects form, the pin is the current head's
   manifest. Retention cannot release anything the pin reaches.
2. **Preflight.** Compute the refusal list before copying anything: symbolic links, special files, unrepresentable
   names, unhydrated placeholders, case collisions on a case-insensitive destination, missing objects, and
   `external-unavailable` references. Each is a precise diagnostic; nothing is approximated. A transfer with
   refusals can proceed only as a partial transfer the person accepts with the list in hand, and the result is
   labelled incomplete.
3. **Verify every object** as it is read: its bytes hash to the manifest's raw hash. Declared external roots
   (§6.8) are captured as objects and their portable names recorded.
4. **Stage into a fresh destination**: a new folder (created with no-replace), or new objects and a new manifest under
   a staging head that no reader follows. Nothing is staged into a destination that already holds a vault.
5. **Verify the full inventory** at the destination: every path, kind and raw hash; the tree hash equals the
   source's, or, where the destination cannot record modes, is reported `unverifiable` with the reason, never
   recomputed with invented modes ([Storage §3](../spec/pkf-0.16-storage.md)). No id is minted anywhere.
6. **Switch write authority with fencing.** The destination's head (or the folder's owner registration) is set under
   a new term; the source gets a fence record and its store refuses every swap under the old term. A folder source
   cannot be fenced against an editor (a disconnected Mac, Obsidian left open): its later edits are detected at
   acceptance by comparing the source with its pin, and offered as `source-changed` proposals against the
   destination, never dropped.
7. **Keep the source until accepted.** The person (or, for a scheduled backup-style transfer, the policy they set)
   accepts the destination; only then can the source be released, and never automatically deleted.

**Import** (A0–A4 → A5) is a transfer from a folder, a Git repository or an archive into an objects store. The
preview shows the refusal list, the size, the declared roots and what the service will and will not carry
(`.plainkeep/` device state never; dot-folders such as `.obsidian/` only as the opt-in host-state set Storage defines).
**Export** and **take-out** (A5 → A0) are transfers from the objects store to a folder, a Git repository or an archive
(the folder plus its `pkf-tree/2` manifest), verified against the tree hash. Take-out is available to every
organisation at any time without a support request, and the archive can be verified with the kit's `pkf` script alone,
so it does not depend on the service once it is in hand. Take-out carries actors, never access control.

**The independence test** ([Storage §6](../spec/pkf-0.16-storage.md)) is an acceptance test of Core, run at M1 and in
production at M3: with Core stopped, an independent program edits the folder form, and reads the objects form and
publishes a new head from the published layout; restarting Core picks up both edits through §4.5 without loss.

### 8.2 Backups

A backup is a pinned, verified read ([Storage §9](../spec/pkf-0.16-storage.md)): it changes nothing shared.
1. **Pin** after the engine has caught up (its queue of observed changes drained), recording the index's raw hash of
   every file and the feature-log frontier. Log pruning, custody release and retention wait while the pin exists.
2. **Capture** every file, then verify each capture **against the pinned raw hash**, not against the file's size and
   timestamps: an in-place edit that kept the size and restored the modification time passed 0.7's checks, and so did
   an append. Captures are content-addressed, so a retry reuses every capture whose hash the new pin still names and
   re-reads only what drifted. Clones (`clonefile` on APFS) make capture of large files instant; they are not a
   snapshot of the whole set. In the objects form the pinned manifest is already a verified snapshot; a backup copies
   its objects elsewhere and verifies them.
3. A bounded number of retries, then **a loud failure**. Never a silently inconsistent backup: in the test, 240
   backups under adversarial writers gave 209 consistent restores, 31 loud failures and 0 silent inconsistencies,
   against 27 silent ones in 120 under 0.7's signature check. A vault with a constant external writer needs that
   writer paused, or a volume snapshot, to back up. **A capture with unavailable files is a failed backup**, reported
   with the files it could not hold; it is never presented as a complete one.
4. **A finished backup is published like a segment** (W33): every captured file and directory fsynced, the attempt
   folder renamed to its final name, the parent fsynced. Without the flushes, a returned backup was missing after a
   simulated power cut in 27 of 272 states, once present under its final name without verifying; with them, in none
   of 861.
5. The backup's manifest separates user data, recoverable local state and machine credentials, with a checksummed
   inventory in the manner of BagIt (RFC 8493). **A restore verifies the manifest first, starts a new member
   identity, and restores no credentials.**

`clonefile` is no faster than a copy for notes (1.03 s against 1.00 s for 10,000) and 27 times faster for large
files.

**Device state is backed up separately**, because the vault does not hold it: the plan journal, receipts, drafts,
unfinished custody, transfer journals and connector cursors (§6.4). **The applying member has its own verified
backup** of this state, on its own schedule: a node's backup of the vault cannot reconstruct a receipt the Mac had not
yet published. Without it the recommended topology does not qualify (§11.2, step 5). A restore of device state never
reopens it in place: it is imported as evidence, and the member rejoins as new and asks peers for the outcomes it
recorded before it applies anything.

### 8.3 History

Git history of a vault is separate from Git as a carrier ([Storage §9](../spec/pkf-0.16-storage.md)). With a carrier
other than Git, the node keeps the vault's history; with the objects store, the service can keep it, and the
`git-bridge` module (§6.6) can push it. The history writer:
- keeps its Git directory **outside the carried folder**; a `.git` folder inside a folder that iCloud or a sync
  service carries is not supported;
- **only records**: it never checks out, resets, pulls into or merges into the carried folder. Restoring content
  from history is a plan that writes the chosen bytes through the write route. Membership, the log and device state
  are restored by the backup protocol (§8.2), never from history;
- commits from a **pinned capture** (§8.2's pin, capture and verify steps), building the Git tree from verified
  captures with a temporary index outside the carried folder, never by staging the live folder, so a carrier write
  between two files cannot produce a commit that mixes two states;
- **records local observations**: the message says "observed on <member> at <pin>". A file the complete scan finds
  missing is removed from the next tree. An unavailable file that history already holds keeps its previous blob,
  listed in the message as carried forward with the commit it came from; one that history never held is absent and
  listed as unavailable. Unavailable files never make a commit fail; this is where history differs from a backup;
- **attributes only an unambiguous receipt chain.** Observed carrier changes are committed first, without a run
  trailer. Then each finished run's changes get `PKF-Run` and `PKF-Actor` trailers, but only where a
  chain runs from the prior bytes through each receipt (target, base raw hash, result raw hash) to the captured bytes,
  with the run finished inside the capture interval. If two runs touched one path before a capture, or anything else
  breaks the chain, the change is recorded as observed. Only the last commit of such a sequence represents the pin;
- commits at most every few minutes and at the end of each agent run, and never while a plan is partial;
- respects `ignore` globs and never commits device state.

**Pushing history is a transmission.** The person configures and approves the remote once. Before each push the
writer checks every commit and blob the remote would receive, earlier versions and feature-log payloads included,
against the egress policy (§5), and refuses the push with the path and commit if any is withheld. The approval is
bound to the exact ref update it covers. History is not a backup: the backup also captures the log frontier, the
applying member's receipts and recoverable device state (§8.2).

## 9. The Obsidian host and plugin

**The plugin is a bridge.** It hooks nothing, renames nothing and post-processes nothing: Obsidian names, creates,
renames and links notes as it always does, and plainkeep observes the results. The plugin does three things:
1. **it is the write owner** (§4.6): every change the engine, an agent or the scheduler wants is applied through
   the safe write route, or becomes a proposal;
2. **it shows what only the engine knows**: the attention queue and proposals, diagnostics (*Check vault*:
   non-portable names, collisions, same-name pairs, contested ids, disputed headers, broken typed relations, `.base`
   links a rename left behind);
3. **it offers commands**: *New record* (type and title; the type's template, folder, name and id rule), *Check
   vault*, *Activate features*, and the engine's actions on the current note (cite, retype, run a module).

**One desktop bridge path in M1.** So that the first agent edit runs while the person is actually editing, M1 ships
a minimal desktop plugin: it registers as the owner and carries out the safe write route for single-file `update`
requests (rebaseable narrow edits and body replacements) with the precondition checked inside `Vault.process`;
everything else (renames, creates, bundle writes) becomes a proposal. Its exit test is live two-pane typing during an
agent submission (§14). The full plugin follows in M2.

The plugin tests each combination of app version, installer version and platform before it
enables the corresponding host write. Browsing, validation and export still work outside those
combinations. Earlier fixtures exercised Obsidian 1.14.4 and 1.15.1 on macOS with installer 1.14.4.
The iPhone 1.15.1 fixture measured file publication. See Page 27 for round-seven evidence; the format-level
observations are recorded in the Obsidian host profile ([Hosts §2](../spec/pkf-0.16-hosts.md)).

| Situation | Rule | Evidence |
|---|---|---|
| A note is open, possibly with unsaved text, or in a second pane | The safe write route (§4.6): save every open view, then check target, exact bytes (or the narrow edit's precondition) and available instance inside a single host transaction. A changed exact base is a refusal or proposal with the draft. The native engine never writes an open note directly | Obsidian's plain route moved unsaved typing into another paragraph 10 of 10; the r11 route refused 20 overlapping edits and applied 20 other edits with the old precondition on 1.15.1; 0.9: 30 of 30 garbled, 40 of 40 refused, 40 of 40 applied (1.14) |
| A new note (Cmd+N, a click on a link to a page not yet written, the quick switcher, a template, a daily note) | **Nothing.** It is a note, named and placed by Obsidian (Files §13.2). The plugin never intercepts a click and never renames | `proto/review6/bridge/`: `Kitchen plan.md` created by the click and left as is; 0.10's link-click hook (10 of 10) and arrival rule are gone |
| A rename made in Obsidian | Obsidian owns the inbound writes with *Automatically update internal links* on. The plugin observes and waits until the new path appears in `resolvedLinks` and no file has been written for 600 ms (Canvas saves about 500 ms after a rename), then proposes repairs for references Obsidian leaves, including `.base` files | 12 of 12 renames; every `.base` left behind |
| A rename plainkeep makes (a command, an agent) | With link updates on, through `FileManager.renameFile`, so the result is Obsidian's own (Files §13.5), then the same verification. With link updates off, Obsidian would stop at its *Update links?* dialog and queue every later rename behind it, so the rename is a **proposal** | `renameFile` updated every link form in 4–19 ms; with updates off it did not return while the dialog waited (4+ minutes) (`proto/review5/obsidian-linkfirst/`) |
| Properties, Bases cells, Linter, Templater, DataviewJS, another sync plugin rewrite a file | External writers. A same-content-hash header can have different bytes. Keep those bytes and invalidate any earlier raw-hash precondition. A removed or duplicated `id`, a coerced value, a moved anchor or a changed sealed section keeps the incoming bytes and raises a diagnostic naming the writer's rule; **an id changed under a known note** (a Templater template carrying an id) becomes `id-contested` and a proposal to restore it. DataviewJS and Templater scripts are host code outside any module sandbox (W5, W7). Obsidian's `processFrontMatter` turns flow lists into block lists and can drop comments even on a no-op, so the bridge's narrow writes do not use it ([Hosts §2](../spec/pkf-0.16-hosts.md)) | Properties and Bases changed only the edited value, 7 of 7; Templater replaced an id and was caught; Dataview wrote nothing |
| Canvas, Excalidraw, Bases | Canvas is a whole-document value: **opening one rewrites its bytes**, moving a node reorders it, unknown keys survive. It stays an asset with an optional JSON reader ([Files §10](../spec/pkf-0.16-files.md)). An Excalidraw rename is complete when the scene reopens with the new link. `.base` files are the host's; Query level 1 compiles to a Bases filter but plainkeep does not evaluate the Bases dialect | Excalidraw 5 of 5 |
| The phone suspends | `visibilitychange: hidden` (it fires after blur; `pagehide` and `freeze` never fire on iOS) starts writing pending proposals at once; the save status shown is the awaited one; unsaved drafts are shown explicitly (W17) | An 8 MB segment was done 199 ms after hidden |
| The plugin is disabled, re-enabled, uninstalled; Obsidian updates | On unload, listeners, intervals, workers, commands and explorer styling are removed. **Proposals, drafts and recovery state live outside the plugin folder**: proposals under `plainkeep/proposals/`, drafts and recovery state in device state (W9). A new Obsidian version is untrusted until the capability tests pass. While the plugin is off and Obsidian is open or ownership is uncertain, writes become proposals (§4.6) | Five earlier lifecycle cycles. Round seven disabled a loaded bridge in the isolated app. The stale listener refused and the file's SHA-256 stayed unchanged |
| `plainkeep/` is hidden | A reversible, CSS-only preference with a reveal command; Excluded files only with consent: search and the graph drop the folder, the switcher demotes it, link suggestions and resolution are unchanged (W10) | Verified both ways |
| Settings | The plugin recommends *Automatically update internal links: on*, the link form the manifest declares (wikilinks by default, Markdown links for `links: markdown`), shortest links, and the Templates and Daily notes configuration ([Hosts §2](../spec/pkf-0.16-hosts.md)); it changes none without consent, and shows which differ | — |

The round-seven CLI test driver submitted to the bridge's listener in isolated Obsidian 1.14.4.
A current request applied once and both panes agreed with disk. After saving started, one
input in the edited paragraph and one input in a different paragraph each yielded a proposal.
Both markers stayed in their intended paragraphs. A fresh request that read the saved typing
applied once and kept it. A byte-identical path replacement changed the session-local file
instance and held the edit. Obsidian rewrote a dirty inbound Markdown link and kept the user's
typing. The competing bridge request held and the `.base` reference stayed unchanged.

The session-local Obsidian file token is evidence for the tested session. The driver measured
the listener and checked string identity, bytes and instance in the host. The native engine
lease and affirmative closed-vault evidence are modeled in `proto/review7/write/`. See the
[review response](../pages/27-review-response.md) for the bridge fixture, UI observations and
remaining host tests. Rebaseable narrow edits through the bridge have not yet run against a live host; they are
`staged` until the M1 test.

**New record and Obsidian's own templates.** A person can make a typed record with Obsidian alone: name a note, run
*Insert template*, or open today's daily note; ordinary core Templates set only `type` and the journal `kind` when
applicable. Inserting a template uses Obsidian's merge behaviour ([Types §7](../spec/pkf-0.16-types.md)). *New record*
adds what Obsidian cannot: the type's folder, its `name_format`, a portable free name and an initial payload in the
canonical serialisation with the written status of Types §5's creation order and any required id.

**On a phone**: the plugin reads through Obsidian's own file list and an in-memory, read-only SQLite index (WebAssembly,
inlined in the plugin) built from the files' bytes. **The index image has a budget**, checked before it is built:
about 2.5–3.5 KB per record with FTS5 (about 100 MB for 30,000 records), 35 MB without; above the budget the phone
searches without FTS5 (W18). SQLite with FTS5 loads on the phone from a copy shipped with the plugin (W19). Single
Markdown edits go through `Vault.process` with the narrow edit's precondition; plans with dependent steps become
proposal files written aside (§4.2); a save is shown as *written* or *received*, never *durable*; nothing relies on
IndexedDB or OPFS surviving.

Human input methods during a host transaction, other sync plugins as competing writers,
Windows and Linux desktops, Android, and the phone bridge remain acceptance tests. The owner phone
script is recorded on [Page 27](../pages/27-review-response.md).

## 10. Cross-cutting engineering

| Concern | Decision |
|---|---|
| Configuration | Shared, in `plainkeep/` (only once a feature is enabled): the manifest, type notes, module requests, members, proposals, mirrors ([Files §3](../spec/pkf-0.16-files.md)). Device-only: grants, providers, credential references, and the revocation memory, which lives outside the vault. In the cloud, the device-only part is the organisation's service policy |
| Persistence | Device state placement is Core's choice, explained at the first write (§3.1); never on FAT32 or exFAT; never a database in a replicated folder. Whether a folder is replicated is asked of the system |
| Errors | A **refusal** (a rule was broken), a **failure** (something broke), and **contested**, **held**, **partial** or **unknown** outcomes (kept and reported) are never mixed; every surface returns them in the Operations result envelope with registered diagnostic codes ([Suite §3.3](../spec/pkf-0.16.md)) |
| Observability | Vault changes go to the journal, one human line per agent run. Machine detail goes to device-local JSONL run logs with rotation, which withhold private text when they are written (0 of 112 private texts reached disk in the test) |
| Security | Requests in the vault, grants on each device (or in the service policy) checked at dispatch, scope applied before traversal, remote instances see only what egress allows, kernel-assigned provenance, effects fenced by term, publish and push from a pinned snapshot, credentials outside the vault |
| Testing | The PKF kit's vectors and runner, and Core's claim document; differential corpora; crash tests on four file systems and interrupted head swaps; carrier histories; round trips in both directions and the independence test; the Obsidian oracle; extraction fixtures (§13) |

## 11. Hosts

Each host embeds the same engine, so search, links and write checks behave identically everywhere. Apps are hosts,
not forks.

| Host | Level | Supplies | Notes |
|---|---|---|---|
| CLI (`plainkeep`) and its terminal UI | A2 | Native store with custody, watcher and queue, `flock`, rusqlite, holder evidence | Every module available. Today's verbs keep their names and call the engine (below) |
| MCP server | A2, A4, A5 | Through the CLI or a binding; submits to the write owner when one is registered (§4.6). Local over stdio; on a node, over SSH or HTTPS behind tokens (§11.3); in the cloud over HTTPS | Exposes the operations of §11.1, one tool each; tool input schemas come from the Types JSON Schema projection |
| Editor app (Tauri) | A3, later | The same as the CLI, in the backend | One engine; windows are views |
| Obsidian plugin | A2–A4 | `Vault.process`, Obsidian's events; the native engine as a child process on desktop | The bridge (§9). Mobile: read-only in-memory index; writes are single checked edits or proposal files |
| **Node** | A4 | The CLI host on an always-on machine (Mac mini, VPS) holding a full copy of the vault: watcher, scheduler, history (§8.3), backups (§8.2) and the remote surface (§11.3) | A member of kind `server` ([Capabilities §2](../spec/pkf-0.16-capabilities.md)). Owns no person's editor: it writes its own records and proposes every other edit (§4.6) |
| **Cloud service** | A5 | The objects store (§4.2) for each vault, the service database, the scheduler, the remote surface over HTTPS | Multi-tenant; the write owner and applying member of its vaults (§11.2) |
| **Web app** | A5 | A browser client of the cloud service. A local browser cache uses SQLite WebAssembly (the official build, 3.54.1 or later, FTS5 included) on OPFS: the `opfs-sahpool` VFS needs no cross-origin isolation but lets one tab own the database (0.34 ms per small commit in Safari 27.2); the `opfs` VFS needs COOP same-origin and COEP require-corp (7 ms per commit). The host asks `navigator.storage.persist()` and shows the answer | Safari 27.2 answered false, so OPFS is best-effort storage there and never the only copy. Opening a local folder directly needs `showDirectoryPicker`, in Chromium-based browsers only; Safari can import a folder read-only through `<input webkitdirectory>`, and export (W51). Either way a folder enters the cloud only by import (§8.1) |
| A1 repository tools | A1 | The kit's `pkf` script and CI check; no Core | Level-1 checked writes; Core treats its writes as outside edits (§4.5) |
| Agent with nothing installed | A0 | — | Reads `AGENTS.md` and the PKF skill; edits files directly following Essentials, or writes a proposal file under `plainkeep/proposals/` |
| Scheduler | A4, A5 | — | The `schedule` module's timetable (§6.3), run by the node or the service |

**Today's verbs on Core.** Each current `plainkeep` verb keeps its name where it makes sense; what changes is that it
calls the engine instead of writing files itself, and every write it makes is one Operations request.

| Today | New home | How | Milestone |
|---|---|---|---|
| `search`, `open` | full-text-search (+ semantic-search); `navigate`/`target` | The same index in every host and on the node | M1 (full text), M4 (semantic) |
| `vault`, `setup`, `doctor` | CLI host and activation | Opening writes nothing; activation previews first; `doctor` explains device-state placement | M1 |
| `status`, `orient`, `ui`, `complete` | CLI host and attention queue | Read-only views over the engine | M1 |
| `index` | kernel index | Incremental, rebuildable, never authoritative | M1 |
| `capture`, `triage` | capture module; ai-assist and the attention queue | A note in the inbox folder; proposals accepted or rejected on any device | M2 (capture as a plain create), M4 (pipeline) |
| `task` | types (`task`) and action | Status is a property; recurrence makes exactly one successor; folders decide nothing | M2 |
| `wiki new`, `backlinks` | types and the kernel graph | Create from the type's template; backlinks from the index | M2 |
| `organize` | knowledge operations | Extend, confirm, supersede, link: as proposals | M2 |
| `wiki stale`, `orphans`, `consolidate` | knowledge (freshness) | A nightly job writes proposals, never edits | M4 |
| `start`, `close`, `week` | schedule, journal and action | Jobs on the node; edits to the person's entries are proposals | M4 |
| `job` | schedule module and scheduler host | Budgets, receipts, fencing, timezone and missed-run rules | M4 |
| `bookmark`, `files ingest`, `files extract`, `files distill`, `enrich` | capture, media, extractors, ai-assist (§6.8) | Original kept and sealed in the vault or a declared root; derived text with provenance; concept notes as proposals | M4 |
| `wiki canvas` | media part readers | Canvas and drawings readable by search and links | M4 |
| x-bookmarks archive | connectors | Vault records with deterministic ids | M4 |
| `models` | providers, per machine | Configured outside the vault; egress-checked | M4 |
| `backup` | backups and history (§§8.2–8.3) | Verified capture, egress-checked push, rehearsed restore; the applying member's own backup | M4 |
| `share` | interop export and the node or service | A filtered export from a pinned snapshot | later |
| `plugin`, `new`, `repo`, `archive`, `sweep`, `invoice`, `clone-client` | the owner's own modules, behind a manifest and grants | Outside PKF; they touch `~/work` and `~/files`, not the note format. Invoices and messages stay drafts | first-party in M4; third-party ABI later |

### 11.1 Surfaces: one operation, one verb, one tool, one endpoint

Every [Operations](../spec/pkf-0.16-operations.md) request maps one-to-one to a CLI verb, an MCP tool and an HTTP
endpoint, and at A1 to the kit's `pkf` script where level 1 covers it ([Operations §8](../spec/pkf-0.16-operations.md)).
Each takes the same JSON request and returns the same result envelope `{valid, outcome, result, diagnostics}`. A
preview is the same request with `dry_run: true`. Friendly verbs (`plainkeep task done`, `plainkeep capture`) are
compositions that print a preview and send exactly one of these requests; their help says which.

The names are fixed by the surfaces table in [Operations §8](../spec/pkf-0.16-operations.md), which Core implements
as written: CLI verbs `plainkeep read`, `create`, `update`, `rename`, `delete`, `submit`, `status`, `proposals …`; MCP
tools `pkf_read`, `pkf_snapshot`, `pkf_preview`, `pkf_submit`, `pkf_create`, `pkf_update`, `pkf_rename`, `pkf_delete`,
`pkf_status`, `pkf_describe`, `pkf_proposals`, `pkf_withdraw`; HTTP under `/pkf/v1/vaults/{vault}/…`. Accepting or
rejecting a proposal (`plainkeep proposals accept|reject <uid>`, `POST …/proposals/{uid}/accept|reject`) is open only
to a person's session holding the role on the applying member; there is deliberately no MCP tool for it.

Calls beyond Operations, which Core adds for hosts and agents (same three surfaces, same envelope):

| Call | Meaning |
|---|---|
| `query(filter, order, page)` | [Query](../spec/pkf-0.16-query.md) level 1: notes, paginated by a cursor bound to its snapshot, with one captured instant and time zone |
| `search(text, filter?)` | Ranked full-text (and, when enabled, semantic) search, filtered by scope |
| `navigate(link, from)` | What Obsidian opens for this link ([Files §9.2](../spec/pkf-0.16-files.md)): a path, or for a tie the candidates in Obsidian's ranking (its choice among them changes per launch) |
| `target(link, from)` | What plainkeep may act on ([Files §9.3](../spec/pkf-0.16-files.md)): a verified file target, `ambiguous` with candidates, or `missing` with a reason. Every write an agent derives from a link goes through `target`, never `navigate` |
| `context(scope, token_budget)` | Chunks (§4.7) for an agent: sections with their selectors, paths, ids where present and token estimates, and a context token (§6.7) |
| `subscribe(since)` | A resumable stream, ordered per note, with a `gap` event and a handoff from a snapshot. For outside consumers it will use CloudEvents as its envelope (later) |
| `reference(path)` | A durable reference to a note: its id, or a plan that first gives it one through the write route, verified ([Files §12.2](../spec/pkf-0.16-files.md)). Agents call it before saving a reference they will use later |
| `retype(path, type, kind?, status?)` | An `update` of `type` (and `kind`, `status`); nothing moves; held for a record with an active freeze ([Types §9](../spec/pkf-0.16-types.md)) |
| `check(scope?)` | Diagnostics on request: non-portable names, collisions, same-name pairs, contested ids, unreadable or disputed headers, broken typed relations, links a rename left behind |
| `activate(features, preview_token?)` | [Files §4](../spec/pkf-0.16-files.md): preview new interpretations, configuration roles, collisions, writes and device-state placement (§3.1); apply only the approved activation with current inputs |
| `attention(filter?)`, `act(item, action)` | The queue (§4.8): items with their class, evidence, actions and default |
| `types()`, `check_type(type note)` | Every type note with its `## Meaning`, `## Not this`, template path, JSON Schema projection and record count; the [Types §9](../spec/pkf-0.16-types.md) checks for a new or changed type, with the records it would leave invalid |
| `library()`, `install(type)` | The catalogue's types and packs; installing one into `plainkeep/types/` and the templates folder with its lock entry ([Types §10](../spec/pkf-0.16-types.md)); an upstream change as a three-way diff |
| `runs()`, `revert(run)` | Agent runs with their derived status; revert as a compensating plan (§4.4) |
| `conflicts(path or id)`, `resolve_conflict(…, value, seen)` | Carrier conflict files and contested ids, and the explicit resolution |
| `transfer(source, destination, preview_token?)`, `import(…)`, `export(…)` | §8.1: the refusal list and the plan first; then the staged, verified transfer; acceptance |
| `backup(destination)`, `restore(backup)` | §8.2 |
| `mirror(profile, preview_token?)` | Preview, then apply, a host profile's mirror (§6.6) |
| `capabilities()` | What this host, store and volume can promise, including whether Obsidian is open and the bridge answers, and whether a multi-entry swap is atomic |

- **Tokens** bind the target and its read precondition to the store, the manifest or file instance, and the term. A
  file token carries the exact raw hash and observable instance. Plans also carry the owner and their dependent
  checks.
- **Idempotency keys** are scoped to a principal and an operation; across devices, deterministic ids prevent
  duplicate creates of journal entries and imported objects.
- A job has one owner. A caller timeout leaves its current state `unknown`. Cancellation reports the recorded outcome.
- An agent's skill (M2) carries one executable walkthrough: search, read the type, `target`, preview the exact edit,
  submit, read the receipt; including an ambiguous link and a stale edit, so the agent learns what a hold looks like.

### 11.2 Topologies

A person or organisation picks one. Each states how files move, where history and backups live, and how agents
reach the vault. The vault is the same in all of them; moving from one to another is a change of hosts or a transfer
(§8.1), never a change of the vault.

| Topology | Level | Copies | Files move by | History | Backup | Agents reach it by |
|---|---|---|---|---|---|---|
| **Git home** | A0–A1 (A2 optional) | an organisation's repository and every clone | Git | the repository | the remote, plus §8.2 where Core runs | `AGENTS.md` and the skill, the `pkf` script, pull requests; local CLI and MCP where installed |
| **Laptop: solo** | A2/A3 | one computer | — | optional local Git (§8.3), or Git as the only copy | §8.2 to a local disk, device state included | the local CLI and MCP |
| **Laptop: personal** | A2/A3 | computer + phone | iCloud or Obsidian Sync | none, or a node later | §8.2 on the computer | the local CLI and MCP on the computer |
| **Node** (recommended once qualified, below) | A4 | computer + phone + an always-on node | iCloud, Obsidian Sync or Syncthing, with the node as one more copy; or Git with the node as hub remote | Git on the node, pushed to a private remote the person approved | §8.2 on the node, to a second disk or remote; the applying member's own backup on the computer | remote MCP and CLI on the node (§11.3); local tools on the computer |
| **Cloud** | A5 | the service's objects store; optionally a Git remote through `git-bridge` | the service (and Git, through the bridge) | the service's retained manifests; Git through the bridge | the service's backups; take-out at any time | remote MCP and HTTP with tokens; the web app |
| **Managed** (experimental) | — | several people or many devices | plainkeep managed mode | Git on the node | §8.2 on the node | as above |

**Where each part runs** in the node topology. One engine, three places:

| Place | Role | What runs there |
|---|---|---|
| Computer (MacBook) | Editor; the applying member | Obsidian with the plugin as the bridge; the editor app (later); the CLI and terminal UI; local MCP for coding agents; applies proposals from the node and phone once the person accepts them; heavy local models when the node has none (Vision OCR, whisper) |
| Phone (iPhone) | Capture, read, light edits | Obsidian mobile (single checked edits, proposals as files); share sheet and Shortcuts (URL, text, photo, voice memo) to capture; on-device OCR and speech in the languages Apple supports; the web app or a remote MCP client to ask and search through the node |
| Node | Always on; member of kind `server` | A Mac mini or VPS with a full copy; the CLI host plus the scheduler; `plainkeep serve` (MCP over HTTPS and SSH, scoped tokens); jobs (daily runs, connectors, extraction, enrichment, index, embeddings); Git history from verified captures; backups to a second place; writes its own records and proposes every edit to the person's notes |

Files move between the three by the carrier (a Linux node cannot use iCloud). Agents and capture reach the node over
a private network (Tailscale or SSH), never a public port, each with a named, revocable token. Proposals travel as
files; the computer applies them after the person accepts, and the outcome travels back, so nothing applies twice.

**What the node does.** It runs the scheduler and the agent jobs, keeps the index warm, commits history, runs
backups, and serves the remote surface. It is a member of kind `server`, never a checkpoint custodian by default,
and is retired like any member.

| Job | Owner |
|---|---|
| Applying proposals to the person's notes, Obsidian writes | the applying member (the computer), through its bridge (§4.6) |
| Scheduled workflows, agent runs, connectors | the node |
| History commits and pushes, vault backups | the node |
| The applying member's device-state backup | the computer (§8.2) |
| Phone edits | Obsidian on the phone, over the carrier; agents on the phone reach the vault through the node |

**Bootstrap and restore.** The node joins as a new member sponsored by the computer
([Capabilities §2](../spec/pkf-0.16-capabilities.md)), then rebuilds its index from the carried files and its feature
state from the log. It reports itself ready only after an empty-peer rebuild has verified delivery for its carrier
route (§7). A node restored from backup rejoins as a new member; its history repository is kept, and its first commit
after restore says so.

**Freshness.** The node reports, per carrier route, the time of the last verified delivery (an operation or a
probe file it saw arrive from each other member) and how many files it holds as placeholders. Agents and the
person see "phone route last verified at …", never just "synced". A node that cannot verify a route serves its
copy marked stale.

**Qualifying a topology.** A topology is recommended for a carrier combination only after one acceptance run on that
combination passes every check below. File delivery and feature-state delivery are measured separately: a probe that
arrives in the log proves nothing about a note's bytes. Each route is classified first: **direct** (the phone's
carrier reaches the node without the computer, for example Syncthing or Obsidian Sync with the node as a client) or
**relayed** (the phone's edits reach the node only through the computer, for example iCloud with a Linux node).

| Step | Passes when |
|---|---|
| 1. Computer asleep; the phone edits a note | **Direct route:** the node holds the phone's bytes, verified by raw hash before the computer wakes, and reports the route current. **Relayed route:** the node reports the phone route stale, never "current", and does not serve the phone's edit as present; its raw hash for the note is still the pre-edit one before the computer wakes |
| 2. The computer wakes | The note converges on every copy with the phone's bytes, and the freshness report clears |
| 3. An offline phone edit and a node proposal for the same note, in both arrival orders | The applying member records exactly one **terminal** decision for the proposal (`stale` when the phone's bytes arrived first and the step was a whole-file write; `applied` after a recomputation when a narrow edit's precondition still held; otherwise the person's acceptance or rejection); an interim `held` is allowed. Both edits stay recoverable as versions. No bytes are lost |
| 4. Empty-peer rebuild of the node (§7) | The rebuilt feature state equals the expected coverage, and the proposal files equal the expected set |
| 5. Restore the node from an independent backup, computer offline | The restore uses a **verified-complete** backup; a capture attempt with unavailable files is reported as a failed backup and is never the restore source. The node serves the restored copy **read-only** and reports its frontier. It writes only after the computer sponsors it as a new member. The report names what the node's backup cannot hold, and the run checks that the computer's own device-state backup (§8.2) holds it: the applying member's receipts and its other device state; credentials are restored by neither |
| 6. A history commit and push under a live carrier write | The commit is a verified capture with attribution only along unambiguous receipt chains; the push passes the egress check |

**iCloud and the node.** A Linux node cannot be an iCloud client. With iCloud as the carrier, the node is a Mac. A
Linux node needs Syncthing (or Git) between it and the computer. iCloud can still serve the phone, but then the
phone's route to the node is relayed: with the computer asleep the node serves older bytes, and the freshness report
shows it. Moving from carrier to managed replication is an explicit change of mode with its own admission, never a
side effect of adding a node.

**The cloud (A5).** The hosted service runs Core over the objects store for every vault it holds.
- **Tenancy.** The service is multi-tenant. A vault belongs to a person or an organisation. Each vault is its own
  objects store: a key prefix in a bucket and its own `pkf-store/1` tables, never rows mixed with another vault's in
  one table without a vault key that every query carries. Isolation, per-tenant encryption keys and noisy-neighbour
  limits are service policy (§15).
- **Organisations, members and roles are service policy**, never written into the vault ([Suite §2](../spec/pkf-0.16.md)).
  A role maps onto the access levels of §11.3: a reader `read`, a contributor `propose`, an editor `apply`, an
  administrator manages members, tokens, roots and the bucket. Writes carry the member as an actor (attribution);
  take-out carries actors, never roles.
- **The write owner** of a cloud vault is the service. The web app and every API client submit Operations requests;
  concurrent editors of one note are reconciled by rebaseable narrow edits and per-entry swaps; a body replacement on
  stale bytes is a proposal. Live co-editing of one body is open (§15). The service is also the applying member:
  proposals from agents, the Git bridge or members with `propose` are accepted in the web app by a member whose role
  allows it, with the consent binding of §4.6.
- **Bring your own bucket and database.** An organisation may give the service an S3-compatible bucket and a SQL
  database it owns and controls; the service then keeps nothing of the vault elsewhere except caches and its own
  journal. This, and take-out, is how A5 meets the interoperable.md rule that a user chooses where working data
  lives ([Storage §6](../spec/pkf-0.16-storage.md)).
- **Import and take-out** are the transfers of §8.1, offered in the web app and the API with the preview and the
  refusal list. Take-out is always available, complete, verified against the tree hash, and needs no support request.
- **The independence test** runs against a bring-your-own store in the service's acceptance suite: with the service
  stopped for that vault, an independent program reads the objects form, writes a new object and manifest and
  advances the head; the service picks the edit up on restart.
- **Agents** reach a cloud vault through remote MCP and HTTP with tokens under §11.3's scope rules; the egress policy
  is the organisation's.
- **A cloud vault and a laptop folder** are not both live on the milestone path: one holds write authority, the other
  is a take-out copy or a `git-bridge` mirror whose changes arrive as checked plans or proposals. Two live forms
  accepting disconnected changes need managed replication (experimental).

### 11.3 Remote access

The node (and the cloud) serves remote callers through **one authorization layer**, `plainkeep serve`. MCP over HTTPS
and the CLI over SSH both reach it.

**SSH forced command.** An agent's SSH key is restricted to a forced command, with forwarding and terminals disabled:
`command="plainkeep serve --key <name>",restrict` in `authorized_keys` (so no port, agent or X11 forwarding and no
PTY). The key name is chosen by the node's administrator when the line is written; `plainkeep serve` binds the
**server-selected principal** for that key name from the node's own table and uses it throughout the session. It
never takes a principal, a token or a scope from the client: `SSH_ORIGINAL_COMMAND` is parsed only as the request,
and environment variables the client sends are ignored. The `authorized_keys` file and the key-to-principal table are
writable only by the administrator, not by the account the agents log into. A general shell account on the node is
the person's own and outside what tokens guarantee.

**Tokens.**
- Named and revocable by the person, stored hashed on the node only, never in the vault.
- Sent only inside an encrypted channel: SSH, TLS, or a private WireGuard network such as Tailscale. Plain HTTP is
  accepted only on the loopback interface. The node's listener never binds a public address.
- Bound to an actor ([Files §14](../spec/pkf-0.16-files.md)). Writes carry that actor, and runs record the token's
  name. To every other copy the actor is attribution; the node's authentication grants nothing on another member.
- May carry an **operation allowlist** (`ops`). A capture-only token for the browser extension or a Shortcut is
  `ops: [create]` with `apply` on its inbox folder and nothing else.

**Scope.** Deny by default. A token lists entries, each naming a folder (a path prefix), a type or an id, and a
**level**. The levels are ordered: `none` < `read` < `propose` < `apply`. `none` is a level like any other, so an
entry can withhold a folder inside a granted one.

The effective level of a record is decided in this order:
1. **Deny first.** If any matching entry has level `none`, the level is `none`.
2. **An id entry decides.** If an entry names the record's id, its level applies; an id names exactly one record.
3. **Otherwise, the most specific entry per dimension, then the least access across dimensions.** For folders, the
   matching entry with the longest prefix (by path components) applies; for types, the entry for the record's
   `type`. If both a folder entry and a type entry match, the effective level is the **lower** of the two. Ties
   always resolve to the least access.
4. **No matching entry**: `none`.

Then:
- The effective scope is the intersection of that level and the egress policy (§5) for the token's actor.
- Every result is filtered by it, and scope is applied before link traversal, aggregates and counts (§6.2): search
  hits, backlinks, context chunks, error messages, job output, attention items and subscription events. A result
  that would reveal a withheld path says only that something was withheld.
- Every plan step is checked, including both the source and the destination of a move and every file a step
  derives from; a step whose source and destination resolve to different levels gets the lower.
- `apply` on the node applies only to the node's own records (§4.6). Edits of the person's notes are always
  `propose`, whatever the token says. Whether a proposal is applied is decided only by the person on the applying
  member (§4.6), never by a grant on the node and never by accepting a draft through the node.

| Token entries | Record | Effective level |
|---|---|---|
| `Work/: read`, `type task: apply` | `Work/Roof.md`, `type: task` | `read` (both dimensions match; the lower wins) |
| `Work/: apply`, `Work/Private/: none` | `Work/Private/Salary.md` | `none` (deny first) |
| `Work/: propose`, `id pk_…: apply` | that note, in `Work/` | `apply` (an id entry decides), then the node rule: a person's note is `propose` |
| `Inbox/: apply`, `ops: [create]` | a new note in `Inbox/` | a create only |
| (no entry) | any record | `none` |

**When authority is checked.** At submission, at dispatch of a queued job, at commit, and again before each
response. Revocation is serialized with publication: the check before each irreversible step runs under the writer
lease. Revoking a token fails its queued and in-flight writes at their next check with `authority-revoked`, stops its
subscriptions, and is recorded in the node's journal. Steps of a plan that committed before the revocation stay
committed; the receipt is `partial` with the recovery details. A job never outlives the authority it was started
under.

Tokens are issued only on the node's own terminal or through the plugin with the person present, and every new
token, scope change and revocation is a line in the node's journal. A new agent's default token is `read` plus
`propose` on the folders the person names. In the cloud, tokens are issued by members whose role allows it, under
the same grammar, and recorded in the organisation's audit log.

## 12. Names and packaging

| Name | What it is |
|---|---|
| Plainkeep Format (PKF) | The suite and its parts ([PKF 0.16](../spec/pkf-0.16.md)) |
| PKF kit (`pkf-kit`) | The publishable unit: the suite text, vectors per part, the runner, the claim schema, the diagnostics registry, the reference `pkf` script, templates and the starter vault ([Suite §4](../spec/pkf-0.16.md)); designed to live in its own repository |
| `pkf` | The kit's reference script for A1: one file, Python standard library only |
| plainkeep-core | The Rust project: codec, kernel, both stores, and first-party modules as features |
| plainkeep-codec | The codec as its own crate, so an implementer can use it without the kernel |
| libplainkeep | The compiled C library |
| plainkeep-core (PyPI), @plainkeep/core (npm) | Bindings; npm ships native and WebAssembly builds |
| plainkeep (`plainkeep-cli`), plainkeep-mcp, plainkeep-skill, plainkeep-obsidian | Products (A2) |
| plainkeep-server | The node's `plainkeep serve` (A4) |
| plainkeep-cloud | The hosted service and its web app (A5) |
| plainkeep-app | The editor application (A3, later) |

## 13. Correctness

Correctness checks:
- **The PKF kit is the contract** ([Suite §4](../spec/pkf-0.16.md)). Its runner drives every implementation through
  the same JSON protocol and writes the evidence block of a claim: the Rust codec and core, the Python reference,
  the clean-room reader (`proto/review7/cleanroom/`) and the `pkf` script. A generated differential corpus
  (160,000 documents and 30,000 row forms in r15; the row forms are retired with tables) runs beside it. It found the
  character-rule disagreements that the 24 hand-written vectors had missed. Core publishes a claim document with
  each release, and a claim without runner evidence says so.
- **The fence matrix** (Files App. H): standalone `...`, `...` then `---`, `--- `, `---\t`, `----`, `---x`, no closer,
  a BOM, a lone CR, a closer at end of file with no newline; read through both PKF readers and through Obsidian's
  metadata cache, Properties view, `processFrontMatter` and a Base, recording the body offset. The two readers
  disagreed on `---\nx: y\n...\nbody\n` in round eleven; the vector now has one expected answer (`...` does not
  close). The host column is `staged` until it runs.
- **Crash tests** kill a real process at every checkpoint of a plan, on APFS, HFS+, ext4, XFS, btrfs, FAT32 and exFAT,
  and interrupt the objects store's publication before and after the head swap: every result reopens at the old head
  or the complete new one.
- **Round trips** ([Storage §10](../spec/pkf-0.16-storage.md)): folder → objects → fresh folder, comparing every
  included path and raw hash before opening an editor; objects → folder → fresh objects, comparing manifests,
  reachable objects and declared feature state, then decoded records and link targets. The fixture vault holds an
  id-less note, two notes with one contested id, YAML comments and CRLF line endings, a BOM, a sealed PDF, an empty
  bundle directory, an executable script, an unknown control file under `plainkeep/`, a declared external root, and a
  missing object (refused). A real edit is made in each form with Core stopped (the independence test). The owner's
  real vault runs the same round trip before M3 exits.
- **The checked-commit matrix** covers same-byte replacement, byte-only change, target holds, owner
  changes, view-host failures, native rename side effects and idempotent retry, and now **rebaseable narrow edits**
  (a key patch while the body changes: applied; the key's prior value changed: proposal; a list add whose item
  appeared: applied as a no-op with a diagnostic; a disputed header: held; three consecutive races: held) and **stale
  terms** (refused at the objects store, at the bridge, at the effect gateway and by outcome receivers). Count
  wrong-target, fallback or duplicate writes as failures. Compare the policy model in `proto/review7/write/` with
  real bridge capability tests.
- **Carrier histories** run randomized multi-member histories with carriers that reorder, duplicate, rewind and
  drop, with branch switches, restores and retirement, and check convergence, that no write is lost, that nothing is
  deleted without a delete operation, and that a proposal is applied at most once (`proto/review6/carrier/`,
  ported to Rust in M4). Managed-mode and transition histories are kept as a record.
- **Remote authority vectors**: scope precedence (folder against type, `none` inside a granted folder, an id entry,
  a move between two levels, no entry), the forced command with a client-supplied principal and environment
  (ignored), and revocation during a queued write.
- **The fixtures carried from rounds eight to ten, updated**: `pkf-tree/2` vectors (empty directories, execute bits,
  byte-order sorting with `SKILL.md` before `scripts`, a comment-only change to the main file, a mode-less
  destination reported `unverifiable`, special entries refused); bundle proposals (a member edit applied with both
  preconditions, a whole-folder move verified after the person makes it); activation previews with member ids and
  inbound references; Obsidian navigation, suggestions and folder rename with several `SKILL.md` files and
  same-named member notes; default precedence, `set`, `email` and inverse namespace vectors; a proposal delivered
  twice, to two members, before and after its bytes, and after a restore of the applying member; a handoff with work
  in flight; token revocation during a queued write; a history commit under a live carrier write with two runs on one
  path.
- **One workflow across every boundary** (§6.8): capture a PDF from the phone, keep its exact bytes, extract a
  derived note, edit the transcript, extract again and keep the edit; then move the vault to the other storage form
  and repeat.
- **The Obsidian oracle** compares both link functions, the header value model, the fence matrix, list-style writes
  and Bases result sets with the real app, on every Obsidian version the plugin supports; a new version is untrusted
  until it passes.

**Codes Core reports.** Core is not a part and owns no diagnostic. These are the codes this design uses; each must be
registered by the part named ([Suite §3.3](../spec/pkf-0.16.md)):

| Code | Severity | Effect | Meaning | Registered by |
|---|---|---|---|---|
| `fence-disputed` | warning | hold | A host would close the header differently; structured edits held | Files |
| `became-ambiguous`, `retargeted`, `id-path-mismatch` | warning | report | A link's binding changed | Files |
| `overwritten-after-apply` | warning | report | An editor overwrote a change the engine had applied | Operations |
| `deadline-expired` | error | refuse | The submission's deadline passed before commit | Operations |
| `term-stale` | error | refuse | The writer presented a term older than the role's current term | Operations |
| `rebase-exhausted` | warning | hold | A rebaseable narrow edit raced three times; held for review | Operations |
| `authority-revoked` | error | refuse | The token's authority was revoked before this step | Operations |
| `object-missing` | error | refuse | A manifest names an object the bucket lacks | Storage |
| `external-unavailable` | error | refuse | A reference outside every declared root cannot be carried | Storage |
| `source-changed` | warning | hold | The transfer source changed after its pin | Storage |
| `conflict-markers` | warning | report | A complete Git conflict block in a body | Hosts (`git`) |
| `git-change` | info | report | An absence caused by a Git operation, shown for review | Hosts (`git`) |

## 14. Build plan

One developer with agents. Each milestone ends with tests that must pass, not with a feature list. Bundles stay
read-only, managed replication stays experimental, and nothing in a milestone depends on a later one.

| # | Milestone | Deliverables | Exit tests | Prototype status |
|---|---|---|---|---|
| **M0** | PKF kit and codec | The kit skeleton: the suite parts, `vectors/<part>/` migrated from `proto/review*`, the runner and its JSON protocol, `claim.schema.json`, `diagnostics.yaml`. The codec: exact fences and `fence-disputed`, the header value model, the three hashes, the canonical serialiser, the narrow writer keeping list style, names, both link functions, sections, ids. Rust codec with Python and WebAssembly bindings. The reference `pkf` script. Core's first claim document (`files-read`, `files-write`) | The Rust codec, the Python reference and the clean-room reader agree on every vector and on the differential corpus. The fence matrix has one expected answer per case, run against both readers and Obsidian. List-style fixtures (flow and block lists with `,`, `]`, `#`, `: `, quotes, empty strings, quoted wikilinks, inline and adjacent comments, CRLF, empty lists) keep every untouched byte. Canonical-serialisation and `pkf-tree/2` vectors pass. Link and name vectors (duplicate basenames, dotted attachments, Unicode collisions, code spans, whole-value `_` links) match the recorded Obsidian fixtures, and `target` refuses unsafe actions. The `pkf` script passes the runner for `files-read` and `checked-write` level 1. The runner writes the claim's evidence block | Python references in `proto/review6/` and `proto/review7/`; the 0.10 Rust codec needs the value model, exact fences and the three hashes |
| **M1** | Kernel, CLI and MCP | Both stores (native, objects); Operations level 1 and 2 with rebaseable narrow edits, proposals, receipts and terms; plans, custody and recovery; the index on `pkf-store/1` tables; Files validation; full-text search; the CLI (`read`, `snapshot`, `create`, `update`, `rename`, `delete`, `batch`, `status`, `propose`, `search`, `context`, `navigate`, `target`, `check`) and local MCP; transfer between the folder and objects forms in both directions; **one desktop bridge path** (§9) | Opening a folder writes nothing. A kill at every journal boundary on four file systems, recovered twice and retried with the same request, with no duplicate effect. Same-byte replacement refused; occupied destination contested; uncertain ownership proposed; late writes retained. After a watcher gap the index equals a rebuild. The 10k-note benchmark of §4.7. The rebaseable-edit matrix (§13). The objects store: interrupted publication before and after the head swap; a stale term refused. The round trip in both directions on the fixture vault (§13), and an independent script's edit of each form picked up on restart. The bridge path: an agent's `update` while the person types in two panes keeps the typing and applies or proposes, never garbles | The Rust prototype meets every §4.7 target and passes the crash tests; the objects store is new |
| **M2** | Types, Query, read-only bundles, starter vault, skill, first field trial | The `types` module (type notes, datatypes and value grammar, defaults and inverses, the JSON Schema projection, templates, collections, the library and its lock); read-only bundles and bundle proposals; Query level 1 (SQL, and compilation to Bases and CEL); `knowledge` operations and `action` validation; the full desktop plugin (attention view, *New record*, *Check vault*, activation); MCP tool schemas from the projection; the starter vault from the kit; the skill with its walkthrough (§11.1) | Types vectors: `set(café, work)`, duplicate declarations refused, inverse namespace in both arrival orders and after an empty rebuild, defaults resolved before the file name is allocated and links validated at the final path. Query vectors: total order, missing and null, pagination stable under concurrent writes, the captured clock and time zone. Records created by Obsidian's own Templates validate. The starter vault opens in Obsidian and a second Markdown editor and renders on GitHub with `links: markdown`. pk2's behavioural tests. **The first field trial**: one vault that is a Git repository with the kit's CI check, edited in Obsidian; a typed note made with native Templates; an agent working through MCP on the laptop and another through the `pkf` script on a second clone; an ambiguous link refused; a stale edit proposed; the CI check green | The library's checks (`proto/review6/library/`, the 0.11 baseline); pk2's tests |
| **M3** | Storage in production | Transfer, import, export and take-out with the preview and refusal list; declared external roots; retention and garbage collection of objects; the `git-bridge` module with pull requests as proposals; the independence test as a standing acceptance test | Storage §10 round trips in both directions, on the fixture vault and the owner's real vault. Each refused class gives its diagnostic. A source edited after its pin gives `source-changed` proposals. A take-out archive verifies with the `pkf` script alone, Core absent. Git bridge: an inbound commit whose base matches applies; a mismatched one is proposed; a force-push is refused; a merged pull request records `applied` and a closed one `rejected`; a withheld blob stops the push with its path and commit. The independence test passes on both forms | New |
| **M4** | Node, carrier sync, backup, first-party modules | `sync` in carrier mode with verified delivery; `plainkeep serve` with tokens and the scope grammar; proposals across copies with one applying member, terms, handoff and drafts; backups of the vault and of the applying member's device state; history; the first-party modules (schedule, journal, capture, media and extractors, connectors, ai-assist, semantic-search, knowledge freshness, action jobs); the mobile plugin | The carrier histories ported to Rust. The topology qualification run (§11.2) on a real carrier with a real phone, every route classified direct or relayed, all six steps. The remote-authority vectors (§13). A proposal delivered twice, to two members, before and after its bytes, and after a restore of the applying member; a handoff with work in flight; an outcome under a stale term refused. Effect receipts: a kill at any point of the 30-case grid gives at most one effect; a stale job lease is refused at the gateway. The ingestion workflow (§6.8) end to end, then on the objects form. The extraction suite and the media fit suite | Two real machines converge in 13 scenarios (r6); carrier simulation in `proto/review6/carrier/`; the extraction suite |
| **M5** | Cloud | The multi-tenant service on the objects store; organisations, members and roles; the web app; remote MCP and HTTP; bring-your-own bucket and database; import and take-out flows; the Git bridge per vault | Tenant isolation tests. The independence test on a bring-your-own store. The owner's vault imported, edited in the web app and by an agent, then taken out to a folder whose tree hash matches and that opens in Obsidian and as a Git repository; the archive verified after the service is stopped. Concurrent editors of one note reconciled by narrow edits or turned into proposals, never lost. Proposals accepted in the web app with the consent binding | — |
| **M6** | Editor app | The Tauri app: one engine, windows as views | The M1–M2 tests through the app's host | — |
| Later | — | The mdbase mirror (any time after M2); Query level 2 (CEL, view records); contracts (`implements:`, first in the mdbase mirror); managed replication; dense `records`; writable bundles; third-party modules (WebAssembly ABI); `evidence`; presentation mirrors; CloudEvents for `subscribe`; a durable workflow runtime; authenticated members | Each with a named consumer, a failure fixture and its own claim. The mdbase mirror: a generic mdbase reader validates the vault offline, and an edited mirror file becomes a type-change proposal | wasmtime prototype passes 15 tests; managed-mode histories in `proto/review5/sync/` |

## 15. Open questions

| Question | Kind |
|---|---|
| Where the objects store's head lives: a conditional write in the bucket (an independent program needs only bucket access, but conditional-write support differs between providers) or a row in the database (one transaction with the index rows, but an independent program needs database access). Storage allows both; the cloud needs one default | design, M1 |
| Cloud tenancy: one bucket prefix and table set per vault or shared tables with a vault key; per-tenant encryption keys; noisy-neighbour limits; how a bring-your-own database is migrated when `pkf-store/1` changes | design, M5 |
| Live co-editing of one body in the web app: whether it needs anything beyond rebaseable narrow edits and per-entry swaps, and what an editor shows while a body replacement is a proposal | design, M5 |
| Where external-id tombstones live now that `tables/2` and `pk_external` are retired ([Files §12.4](../spec/pkf-0.16-files.md)): they cannot be rebuilt from note bytes, so they must travel as a file under `plainkeep/` (candidate: one append-only `plainkeep/tombstones.md` per vault) or be lost on transfer | design, M2 |
| Whether Git history still leaves out paths that `ignore` globs exclude, now that ignored paths are in the physical inventory ([Storage §9](../spec/pkf-0.16-storage.md)) | design, M3 |
| `store_receipts` rows for held, refused and proposed requests cannot be rebuilt from the bucket ([Storage App. S](../spec/pkf-0.16-storage.md)): back them up with the database (§8.2) or write them to the bucket as receipt records | design, M3 |
| Retention and garbage collection of objects: how long old manifests stay as snapshots, and how pins from transfers, runs and backups interact | design, M3 |
| How the `pkf` script at A1 establishes the owner check: whether a lock file or the Obsidian workspace file is enough evidence that no host is editing, or whether level 1 must always ask the person | design, M0 |
| The rebase retry limit (three) and whether a section append should rebase across a heading rename | measurement, M1 |
| Whether carriers deliver create-only proposal files without conflict copies, and how fast, on iCloud, Obsidian Sync and Syncthing | test, M4 |
| The first-id race on real carriers: a laptop and an offline phone each giving one note an id, over iCloud and over Obsidian Sync (simulated in `proto/review6/carrier/`) | test |
| Positive closed-vault evidence across platforms, and proposal routing when Obsidian runs without its bridge (§4.6) | test |
| Obsidian's link resolution and header reading across future versions: each release needs the fixtures (the fence matrix included) rerun before the plugin trusts it; how often the tie order changes | measurement |
| Names written in NFD by other tools on macOS: how common, and whether Obsidian ever shows two notes for one name | test |
| Whether APFS and HFS+ need the directory syncs Linux needs; power loss on real disks, on macOS and on a phone | test |
| A change or delete arriving from another device through iCloud Drive; Obsidian Sync, Syncthing and Dropbox as carriers | test |
| Windows (`ReplaceFileW`, NTFS change time, sharing modes) and Android | test |
| Human-speed typing, input methods and mouse edits in Obsidian; other sync plugins as competing writers | test with a person |
| Desktop bridge capability across installer versions, load order against restored views and Windows named pipes | test |
| Git LFS in the Git bridge and the Git profile: pointers are unavailable files today; whether the bridge should fetch them as objects | design |
| Safari quit, private windows and WebKit's seven-day eviction for the web app's local cache; the web app on iOS | test |
| A 100,000-note vault in Rust on both stores, with a cold cache | measurement |
| Authenticated members (keys in member records), which would let an applying member verify who made a proposal and apply under a grant without asking; node tokens cover only remote callers (§11.3) | design |
| Faster failover of a lost applying member: today it is retired, application is frozen until a successor holds a new term, and its unknown outcomes are reconciled by hand. A faster route needs a fence on the old member that holds while it is unreachable and a way to learn which proposals it applied; it belongs to experimental managed mode (§7) | design, experimental |
| Whether each carrier delivers a custody round trip (a delete then a create) as a move, without loss (§4.3); an entry condition for writable bundles | test |
| Which hosts give an atomic no-replace directory rename inside a carried folder (iCloud, Syncthing, Obsidian Sync), and a host-backed exclusion for whole-folder writes | test |
| Tolaria's profile on a real install: title and link resolution, property writer, type notes, Git with a carrier ([Hosts §4](../spec/pkf-0.16-hosts.md)) | test |
| A Mac node with iCloud versus a Linux node with Syncthing: delivery and history commits under the carrier tests | test |
| Cross-copy proposals under live typing at the applying member: proposal arrives before and after the bytes it read | test |
| A gentler retirement for a lost phone when other members are offline | design |
| When `subscribe` is offered to outside consumers, which CloudEvents attributes it carries and how a gap is signalled | design, later |

## 16. Changes from r15

[Core r15](core-r15.md) records earlier changes. [Page 34](../pages/34-review-response.md) records the decisions for
this revision, answering round eleven and the open round-ten findings ([Page 32](../pages/32-advisor-review.md)).

**Changed**

| Decision | Change | Sections |
|---|---|---|
| R98, R100 | Core implements the PKF 0.16 parts and publishes a claim document; references point to the parts instead of PKF 0.15 sections | §1, throughout |
| R99 | Layers and hosts are restated around the adoption levels A2–A5; Core is one way to run PKF; A0–A1 need no Core | §§1–2, 11 |
| R102 | The codec uses exact `---` fences and reports `fence-disputed`; a disputed header holds structured edits | §§4.1, 4.6, 13 |
| R103 | Three hashes: raw (preconditions, storage, transfer), content (change detection, index), tree (`pkf-tree/2`) | §§4.1, 4.4, 4.7, 8 |
| R104–R105 | New notes use the canonical serialisation; narrow writes keep list style; the bridge does not use `processFrontMatter` for them | §§4.4, 4.6, 9 |
| R115, R119 | The write path implements PKF Operations; the editor API becomes surfaces that map each operation one-to-one to a CLI verb, an MCP tool and an HTTP endpoint (and the `pkf` script at A1), all returning the result envelope | §§4.4, 4.6, 11.1 |
| R116 | Rebaseable narrow edits carry their own precondition and are recomputed at commit | §4.6 |
| R118 | Proposals are files under `plainkeep/proposals/`; outcomes are canonical records written by the applying member | §§4.6, 7, App. C |
| R120 | The index is `pkf-store/1`'s index tables; Core's own tables carry the `core_` prefix | §4.7 |
| R123 | Originals may live in declared external roots, carried by transfer | §6.8 |
| R126, R138 | Backups follow Storage §9; device state, including the applying member's receipts, has its own verified backup; a capture with unavailable files is a failed backup | §8.2 |
| R132 | Sync is carrier mode only on the milestone path; managed mode is experimental, with the round-ten findings as entry conditions | §7 |
| R133 | First-party modules keep scoped grants, effect receipts and `unknown`; scope is applied before traversal, aggregates, counts and dispatch; grants are pinned to the field view and the PKF behaviour they rely on | §§6.1–6.2 |
| R135 | `Store` has two implementations from M1, native and objects; the kernel's generic path assumes only compare-and-swap on a manifest entry | §4.2 |
| R136 | Topologies: Git home, laptop (A2/A3), node (A4), cloud (A5: tenancy, organisations, roles as service policy, bring-your-own bucket and database, import, take-out, the independence test) | §11.2 |
| R137 | Effects are fenced at the point of effect by terms: writer lease, store authority, applying member, job lease | §§4.6, 6.3 |
| R138 | Device-state placement moved here from PKF and is chosen and explained by Core at the first write | §3.1 |
| R138 | Remote scope: deny first, an id entry decides, least access across dimensions, `none` is a level; the forced command binds the server-selected principal; node-side draft acceptance cannot apply a person's note | §11.3, §4.6 |
| R138 | The qualification run distinguishes direct and relayed routes, requires one terminal outcome with interim `held` allowed, and restores only from a verified-complete backup | §11.2 |
| R139 | The build plan is M0 kit and codec, M1 kernel/CLI/MCP with both stores and one bridge path, M2 types and field trial, M3 storage in production, M4 node and modules, M5 cloud, M6 app; each with exit tests | §14 |
| Round ten | Carried acceptance binds consent to uid, target, preimages and plan; per-step outcomes are recorded as they commit; handoff drains in-flight work and names the next term and frontier; loss freezes application | §4.6 |
| Round ten | History attributes only an unambiguous receipt chain; push approval is bound to the exact ref update | §8.3 |

**New**

| Decision | What | Sections |
|---|---|---|
| R101, R139 | The PKF kit and the `pkf` script as M0 deliverables; Core's claim document | §§12, 14 |
| R120–R122 | The objects store; transfer, import, export and take-out with a journal, preflight refusals, fencing and source-changed detection; the independence test as a Core acceptance test | §§4.2, 8.1 |
| R128 | The mdbase mirror in `interop`, after M2 | §6.6 |
| R136 | The `git-bridge` module: push and pull with checked plans, pull requests as proposals | §6.6 |
| Page 33 | The ingestion pipeline, the node's timetable, where each part runs, and today's verbs on Core | §§6.3, 6.8, 11, 11.2 |
| — | Codes Core reports and the parts that must register them | §13 |

**Removed**

| Decision | What | Was |
|---|---|---|
| R131 | The `tables` capability: the table store, the coordinator across two stores, row preconditions, the guard function, `pk_inbox` and `pk_status`, Appendix B verification and repair, table views in the plugin, rows on the phone, row ordering in plans (r15 §4.4 step 3), measured inbox and guard results | r15 §§4.3, 4.4, 4.5, 8, 9, 11 |
| R131 | Transitions (files ↔ rows, format upgrades): lineage, admission, cohorts, succession, cutover; their measured histories kept only as a record | r15 §8 |
| R132 | Managed mode from the milestone path (now experimental), and the M5 prototype of applying-member failover | r15 §§7, 14, 15 |
| R133 | The third-party WebAssembly ABI as a milestone (r15 M7); presentation mirrors (`.base` views from display hints, Tolaria type notes) | r15 §§6.5, 6.6, 14 |
| R114 | Writable bundles through private custody on the milestone path (kept as the capability's entry condition) | r15 §4.3 |
| R120 | The `bridge` module that kept an external Postgres database in step | r15 §6.6 |
| R135 | The single host `mutate(step)` contract with POSIX assumptions in the generic path | r15 §4.2 |

## Appendix C. Canonical JSON and the feature-log wire format, version 1

Canonical JSON (pinned in revision 10) is still used beyond the log: **proposals, per-step outcomes and receipts**
([Operations §6](../spec/pkf-0.16-operations.md)) are canonical JSON records, and their uids are computed by the
rule below. The rest of the appendix is the feature log of `replication` in carrier mode
([Capabilities §2](../spec/pkf-0.16-capabilities.md)); the checkpoint row applies to experimental managed mode as
well.

| Item | Rule |
|---|---|
| Canonical JSON | RFC 8785 (the JSON Canonicalization Scheme): UTF-8, no insignificant whitespace, object members sorted by their UTF-16 code units, numbers in the ECMAScript shortest form. PKF numbers in record values travel as strings, so no record value is passed through a binary float |
| Record uid | `<author>:<counter>:` + the first 16 hex characters of SHA-256 of the record's canonical bytes. For a log operation the author is the member; for a proposal it is the proposing member or, without replication, the proposing context |
| Proposal and outcome records | Defined by Operations §6 and written in canonical JSON. A proposal file is created once with no-replace and never rewritten. Per-step outcomes and the terminal decision name the proposal uid, the applying member and its term |
| Operation | One JSON object in canonical form: vault id, context id, member, counter, kind, record id, parts, causal context (uids), depth. Its uid follows the record-uid rule. The `epoch` field of r15 is gone with transitions |
| Carrier identity hold | A `contest` operation names the contested record id. Its parts include the paths, ids and exact raw hashes of the observed readable candidates. A peer holds the id on receipt. An unavailable placeholder alone supplies no identity evidence |
| Carrier identity resolution | A `resolve` operation names the contested id, keeper path and each candidate's path plus its before and after ids and raw hashes. Its causal context names the holds and competing resolutions it addresses. Apply the feature state by uid. Recheck it against all named readable postimages. A receiver never makes the checked Markdown changes on the resolving writer's behalf |
| Role and term | A member-record operation that moves the applying-member role names the successor, the next term and the exact accepted frontier (the last outcome uid). Receivers refuse an outcome whose term is older than the current one, and an outcome under the current term beyond a retired member's frontier; both are kept as evidence |
| Segment name | `<counter-start>-<counter-end>-<hash8>.pkj`, in `plainkeep/log/<member-id>/` |
| Segment body | JSON lines, one operation each, at most 1 MiB per operation and 8 MiB per segment, then a trailer `{"count", "sha256", "prev"}` where `prev` is the SHA-256 of the member's previous segment |
| Writing | As `<name>.part`: written, fsynced, renamed, and **its directory fsynced** before the segment counts as published and its outbox entries are marked. A host that cannot sync a directory, or a FAT32 or exFAT volume, writes the segment but does not call it durable. A reader ignores `.part` files and any segment whose trailer or name hash fails, and never stops on one; recovery deletes such a file and republishes it from the outbox under the same name. Without the directory sync, acknowledged segments were missing after simulated power cuts in 79 of 111 (ext4), 34 of 50 (XFS) and 93 of 124 (btrfs) states; with it, in none of 401 (W32) |
| Counters | Contiguous per member, starting at 1; a gap is requested from peers; two different operations for one counter are a fork |
| Checkpoint | A manifest (hash, coverage as counter ranges per member, chunk list) and chunks of at most 4 MB decoded, each a list of live feature state: membership, the applying-member role, term and frontier, revocations, identity holds and their resolution evidence, delete confirmations, and the uids of pending and terminal proposals; in managed mode also live values, removal context and tombstones |
| Acknowledgement | `plainkeep/log/<member-id>/ack.json`: per member, the highest contiguous counter received, and the checkpoint hashes this member holds in custody |
