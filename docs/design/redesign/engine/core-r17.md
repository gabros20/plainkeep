---
doc: core-r17
title: "Core r17 · plainkeep-core engine design"
kind: engine
status: superseded
superseded_by: core-r18
supersedes: core-r16
date: 2026-12-10
---
# Core r17 · plainkeep-core engine design

**Status:** superseded by [Core r18](core-r18.md) · **Date:** 10 Dec 2026 · **Implements:** [PKF 0.17](../spec/pkf-0.17.md) · **Replaces:** [Core r16](core-r16.md)

**See also:** [PKF Essentials 0.17](../spec/pkf-essentials-0.17.md) · [Page 37 · Decisions](../pages/37-live-editing-decisions.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Files](../spec/pkf-0.17-files.md) · [Types](../spec/pkf-0.16-types.md) · [Operations](../spec/pkf-0.17-operations.md) · [Query](../spec/pkf-0.17-query.md) · [Storage](../spec/pkf-0.17-storage.md) · [Conventions](../spec/pkf-0.17-conventions.md) · [Hosts](../spec/pkf-0.17-hosts.md) · [Capabilities](../spec/pkf-0.17-capabilities.md)

Core is plainkeep's engine: one Rust library that implements the PKF 0.17 parts and runs a vault at adoption levels
A2 to A5 ([Suite §2](../spec/pkf-0.17.md)). It is **one way to run PKF, not a requirement**: a vault at A0 (files
only) or A1 (files plus the kit's `pkf` script) needs no Core, and everything Core adds can be taken away again
without loss. The kernel opens an ordinary vault for browsing and search and writes nothing until a person activates
a feature through a preview. Every change goes through **PKF Operations**: read, preview, submit, receipt. Core
implements Operations levels 1 and 2 with three checks at commit: the target, the exact read precondition (or, for
a rebaseable narrow edit, the prior value it changes) and the owner that can commit. The bridge owns note writes
while Obsidian has the vault open. Uncertain ownership yields a proposal. Every effect is fenced at the point where
it happens by the term of the role that makes it.

Core stores a vault in one of two forms: the **folder** form on a local file system (the native store) and the
**database** form (the database store), in which a SQL database holds every note's exact bytes, the inventory and
the head, and a bucket holds binaries by hash. The database store runs on SQLite on a device and on PostgreSQL in
the hosted service (A5). Moving a vault between the two forms is a verified transfer, lossless in both directions
([Storage §7](../spec/pkf-0.17-storage.md)). An always-on **node** (§11.2) runs agents and keeps history and
backups; it reaches the person's notes only through proposals that the person accepts on the applying member (§4.6).

Several people and agents can edit one note at the same time. A note that is being edited together has a **live
document**: an [Automerge](https://automerge.org) document holding the note's whole file text, synced with the
automerge-repo protocol. While a live document is open, Core's `live` module is the path's **session writer**: it
merges every participant's edits and every Operations edit into the document, and **flushes** the merged text back
to ordinary note bytes through the checked write. Agents submit Operations or work on a **branch** that a person
merges. The Files format does not change: notes never contain CRDT data or document ids, and A0 and A1 never see a
live document (§7).

r17 folds in the decisions of [Page 37](../pages/37-live-editing-decisions.md): notes live in the
database and binaries in the bucket, and live co-editing in the local-first style of
[Ink & Switch](https://www.inkandswitch.com). The decisions of [Page 34](../pages/34-review-response.md)
and its adoption levels still bind. Read §16 for the changes and [Core r16](core-r16.md) for earlier revisions.

Prototypes. Their fixtures migrate into the PKF kit's `vectors/<part>/` in M0 (§14); until then the folders below
are the evidence this document cites. Nothing about the database store or live documents has run yet: every rule in
§§4.2 and 7 that rests on them is `staged` until M1 (database store) and M5 (live documents) test it.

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
record; those features are retired (§8, §16). The library facts §7 relies on (Automerge, automerge-repo, `samod`,
`@automerge/automerge-codemirror`) are cited where they are used; they come from the libraries' documentation, not
from a run.

## 1. Purpose

One engine that every plainkeep host embeds: the CLI and MCP server (A2), the editor application (A3, later), the
always-on node (A4), the hosted service (A5), the Obsidian plugin, agents (through the CLI, MCP or HTTP) and the
scheduler. It reads, validates, indexes, queries and changes a vault, stores it as a folder or in a database and
bucket, moves it between the two, keeps copies of a vault in step through a carrier, and lets several people and
agents edit one note at once through live documents. Hosts supply a store, events, a clock, a lease, a database
handle and, where they can, who holds a file open. Everything else is the engine's.

**What Core implements.** Each row is a PKF 0.17 part and the claim Core makes for it in its claim document
([Suite §3.2](../spec/pkf-0.17.md)), with the milestone that brings the evidence (§14).

| PKF part | Claim | What Core provides | Milestone |
|---|---|---|---|
| [Files](../spec/pkf-0.17-files.md) | `files-read`, `files-write` | The codec: header and value model, the three hashes (raw, content, tree), the canonical serialisation of a new note, narrow writes that keep list style, names, both link functions, sections, ids, diagnostics | M0 |
| [Operations](../spec/pkf-0.17-operations.md) | `checked-write` level 1 and level 2; `live-session` (optional) | Read, snapshot, preview, submit, status; the edit vocabulary; rebaseable narrow edits; the three checks; outcomes; proposals and receipts; plans, recovery and fencing. Live documents and sessions ([Operations §8](../spec/pkf-0.17-operations.md)): the session writer, flushes, outside-edit merges, branches as proposals (§7) | M1; `live-session` M5 |
| [Storage](../spec/pkf-0.17-storage.md) | `store-folder`, `store-database`, `transfer` | The native store (folder encoding) and the database store (`pkf-store/2` plus a bucket for binaries, [Storage §5](../spec/pkf-0.17-storage.md)); `pkf-tree/2`; transfer, import, export, take-out; snapshots to the bucket; the independence test | M1 (both stores on SQLite, round trip), M3 (production: PostgreSQL and a bucket) |
| [Types](../spec/pkf-0.16-types.md) | `types` | The `types` module: type notes, datatypes, defaults and inverses, the JSON Schema projection, templates, read-only bundles, collections, the library and its lock | M2 |
| [Query](../spec/pkf-0.17-query.md) | `query-1` | The level-1 filter, ordering and pagination, compiled to SQL over the index; compilation to a Bases filter and to CEL | M2 |
| [Hosts](../spec/pkf-0.17-hosts.md) | `obsidian`, `git`, later `mdbase` | The Obsidian bridge and its live join (§9), the Git rules (§7.1) and Git bridge module (§6.6), the mdbase mirror (§6.6, after M2) | M1–M3; live join M5–M6; mdbase later |
| [Conventions](../spec/pkf-0.17-conventions.md) | — (module behaviour) | `knowledge`, `action`, `media` as first-party modules (§6.6); `evidence` deferred | M2, M4 |
| [Capabilities](../spec/pkf-0.17-capabilities.md) | `replication` (carrier mode); live-document replication (experimental) | The `sync` module (carrier mode, §7.1) and the `live` module's replication between members (§7.10) | M4; live replication M5+, experimental |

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
kernel ── stores (native · database) · operations (plans · owner · receipts · proposals · fencing) · index (pkf-store/2
          tables) · graph · Files validation · transfer · module host and jobs · attention
   ▲ used by                                   │ supplied by
modules ── types · knowledge · action · media · journal · capture · full-text-search · semantic-search · ai-assist ·
           schedule · sync · live · git-bridge · interop    host interface: Store · Events · Clock · Lease · Database · Processes
providers ── embedding · language model · remote · format · extractor
hosts ── CLI and MCP (A2) · editor app (A3) · node and plainkeep serve (A4) · cloud service and web app (A5) · Obsidian plugin
```

| Level | Hosts | Store | Core components in use |
|---|---|---|---|
| **A0** Files | none (Obsidian, any editor, Git, agents with the skill) | the folder | none |
| **A1** Repo tools | the kit's `pkf` script, a CI check | the folder or Git working tree | none; the script makes level-1 checked writes (Operations §2) |
| **A2** CLI and MCP | `plainkeep` CLI, local MCP over stdio, the Obsidian bridge | native | codec, kernel, `types`, index, Operations level 2, transfer |
| **A3** App | the editor application (later); windows are views of one engine | native; a local copy of live documents (§7.3) | as A2, plus `live` as a client (M6) |
| **A4** Node | the CLI host on an always-on machine; `plainkeep serve` over SSH and HTTPS | native, carried by a carrier | as A2, plus `sync` (carrier mode), `schedule`, first-party modules, backup, history; `live` as a session writer when the person connects editors to the node (§7) |
| **A5** Cloud | the hosted service and its web app; remote MCP and HTTP | database (PostgreSQL plus a bucket for binaries) | as A2, with the database store as the only store; `live` (the sync server and session writer); transfer for import and take-out; `git-bridge` |

Dependency rules:
- The codec depends on nothing; it is the part of Core an independent implementer can replace (its claim is checked by
  the kit's runner, the same runner that checks theirs).
- The kernel imports nothing but the codec and the host interface.
- Modules use only the kernel's public API, never each other; dependencies are declared and served through the kernel.
  The `live` module is no exception: it reaches the store only through the kernel's checked write (§7.5).
- Providers know nothing about vaults.
- Hosts and products sit outside all of it.

**What the kernel owns** is what every vault needs, including a vault with no manifest: the codec's results, both
stores, plans and custody, the Operations engine (checks, outcomes, proposals, receipts, fencing), the index with both
link functions and their bindings, id lookup, snapshots, **Files** validation (headers including `fence-disputed`,
portable names and collisions, ids), transfer, egress policy, the module host and the attention queue. The `types`
module implements Types: validation, defaults, inverses, the JSON Schema projection, templates, bundles (read-only),
collections and behaviour keys. The `live` module implements live documents and sessions (§7). First-party modules
implement journal writing, Canvas parsing, knowledge operations, freshness, review, capture, extraction and
schedules. The kernel's write API is generic: Operations edits (`create`, `update`, `rename`, `delete`, `batch`)
compiled into plans of `put`, `create`, `delete` and `move` steps (§4.4).

## 3. Context

- **Obsidian is a host, not a dependency.** Its CLI needs the app running and is closed source, so
  the engine never depends on it. The engine uses it in tests, as the oracle for link resolution and the header
  value model: PKF follows Obsidian for navigation and properties, and the host profile records what each tested
  version does ([Hosts §2](../spec/pkf-0.17-hosts.md), §9).
  - Its CLI is `Obsidian.app/Contents/MacOS/obsidian-cli`, enabled in Settings → General → Advanced.
  - It reports `links`, `backlinks` and `unresolved` as JSON, returns `base:query` result sets, and
    runs JavaScript in the app with `eval code=`. All of these were used in the verification run.
- **Obsidian's speed comes from its metadata cache:** parse once, persist, update one file per
  event. The kernel keeps an incremental index (§4.7).
- **Git is a host too.** An organisation's wiki and procedures can live in a GitHub repository at A0 or A1 with no
  plainkeep at all ([Hosts §3](../spec/pkf-0.17-hosts.md)). Core reads such a repository as a folder, follows the
  Git rules of §7.1, and can mirror a vault to and from a Git remote with the `git-bridge` module (§6.6).
- **The language is Rust:**
  - PyO3, napi-rs and wasm-bindgen give one codec and core for Python, Node and the browser or Obsidian;
  - comrak parses Markdown, `notify` watches files, rusqlite gives SQLite with FTS5 for full-text
    search (§4.7), and a PostgreSQL client serves the database store in the cloud (§4.2);
  - [`samod`](https://github.com/alexjg/samod), a Rust implementation of automerge-repo that is wire-compatible
    with the JavaScript `@automerge/automerge-repo`, runs live documents (§7.3); browsers and Obsidian use the
    JavaScript automerge-repo against it;
  - wasmtime would run third-party modules; that ABI is deferred (§6.5).

### 3.1 Device state

**Device state** is every file the engine produces or uses only on this device: the index, the plan journal,
custody, receipts, caches, grants, the context id, the revocation memory and, where this device runs live documents,
the live store (§7.3). It is never replicated as files and is never part of a vault's inventory, a transfer or a
tree hash ([Storage §8](../spec/pkf-0.17-storage.md)). In the folder form it is called `.plainkeep/`
([Files §3](../spec/pkf-0.17-files.md)), wherever it physically lives. In the database form the engine keeps it in
the same database as the vault, in tables of its own beside and never inside the `pkf-store/2` tables (§4.7), so
that one database transaction can cover a flush, its receipt and its live bookkeeping (§7.5). The Obsidian plugin's
live copies, location state and bound-save states are device state too: IndexedDB in Obsidian's app storage, outside
the plugin folder, so disabling or updating the plugin loses none (§9).

```
.plainkeep/
  engine/<context>/   index.sqlite, plans.sqlite (journal and receipts), custody/, grants.sqlite, live.sqlite
                      (live documents, §7.3), caches, module state
  context-id          outside git only (below)
```

- **It is not all cache.** The index and caches can be rebuilt. The plan journal, receipts, unfinished custody,
  connector cursors, the scheduler's last runs and the live store's unflushed changes, branches and actor bindings
  cannot; they are durable state (§6.4), backed up separately (§8.2) and never deleted to "clean up".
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
| Codec | [Files §§6–8, 11, App. H and C](../spec/pkf-0.17-files.md): the YAML value model, the **raw hash** (SHA-256 of the file's bytes), the **content hash** (codec-versioned, semantic, independent of which editor is installed), the **tree hash** (`pkf-tree/2`, [Storage §3](../spec/pkf-0.17-storage.md)), the canonical serialisation of a new note, and narrow header writes that keep a changed list's flow or block style. It must pass the kit's vectors; it is contract-independent |
| Stores | The native store (folder form, POSIX or Windows file system) and the database store (`pkf-store/2` on SQLite or PostgreSQL, with a bucket for binaries), behind one interface whose generic path assumes only compare-and-swap on a manifest entry (§4.2) |
| Operations engine | [Operations](../spec/pkf-0.17-operations.md) level 2: requests, edits, rebaseable narrow edits, the three checks, outcomes, proposals, receipts; plans, custody, recovery (§4.4); fencing terms (§4.6); routing a step on a path with an open live session to its session writer (§§4.6, 7.4) |
| Index | The metadata cache: `pkf-store/2`'s decoded tables, in a local SQLite file (native) or beside the bytes in the vault's database (database store); rebuildable, never authoritative (§4.7) |
| Graph and lookup | Both link functions ([Files §9](../spec/pkf-0.17-files.md)): `navigate`, what Obsidian opens, and `target`, what plainkeep may act on; **bindings** (each link's last target), so a change that makes a link ambiguous or point elsewhere is reported (`became-ambiguous`, `retargeted`); id lookup; backlinks, relation inverses (suppressed while a contract that declares them is held, [Types §5](../spec/pkf-0.16-types.md)), part links from module readers |
| Files validation | Files conformance, incrementally: readable headers, `fence-disputed`, portable names and collisions, contested ids. A plan is judged by the faults it introduces ([Operations §5](../spec/pkf-0.17-operations.md)). Typed validation comes from the `types` module, convention rules from the modules that implement them |
| Transfer | [Storage §§7–8](../spec/pkf-0.17-storage.md): pin, verify, stage, verify, switch with fencing, keep the source until accepted; import, export and take-out are transfers (§8.1) |
| Module host and jobs | Loads modules, enforces their grants, runs bounded, cancellable, idempotent jobs with effect receipts and fencing (§6) |
| Write route | One owner per context while an editor host is open, and the safe route through it (§4.6) |
| Attention | One queue for everything that waits for a person, with classes, default actions and safe age-outs (§4.8) |

### 4.2 Host interface and stores

| Interface | Contract |
|---|---|
| `Store` | `inventory(prefix?)`: the entries (exact path, kind `d`/`f`/`x`, size, raw hash where known) with a version token; `read(path)`: bytes plus the evidence of which instance they came from; `stat(path)`; and **`swap(changes, term)`**: for each change a path, the expected current state (a raw hash, or *absent*) and the new state (exact bytes, or *absent*), presented under a fencing term (§4.6). It returns `applied`, `contested` (with the observed state), `fenced` (the term is stale) or `failed`. `capabilities()` says what the store can promise: whether a multi-entry swap is atomic, whether it has instance and holder evidence, whether it can record modes, and whether it can commit extra rows in the swap's own transaction (the database store can; a flush uses it, §7.5) |
| `Events` | Created, changed, deleted and renamed, at least once, in order per path, with a resume token where the platform has one (FSEvents event ids; the head sequence of the database store) |
| `Clock` | `now()`. The kernel never reads system time itself, so every run replays in tests |
| `Lease` | `acquire()` and `release()` of the vault's single writer lease, one per context; `acquire()` returns the lease's **term**, an integer that grows with every new holder. Also the exclusive create of the owner registration (§4.6) |
| `Database` | `open(name)`: a SQLite handle on the context's `index.sqlite`, `plans.sqlite`, `live.sqlite` and module state (native), or a connection to the vault's database (database store), where the engine's own tables sit beside `pkf-store/2`'s (§4.7) |
| `Processes` | `holders(paths)`: which processes hold these files open or mapped, where the host can tell; evidence, never proof (§4.4). Native store only |

**One generic path, two stores.** The kernel's plan machinery (§4.4) assumes only what every store offers: read an
entry with its raw hash, and compare-and-swap that entry under a term. Everything POSIX-specific (custody, inodes,
`flock`, holder evidence, volume probes) lives inside the native store; everything SQL-specific (transactions,
collation, the bucket) lives inside the database store. Both stores exist from M1, so the kernel cannot harden
around one of them.

| | Native store | Database store |
|---|---|---|
| Encoding | Folder ([Storage §4](../spec/pkf-0.17-storage.md)): the vault's own directory, or a Git working tree | Database ([Storage §5](../spec/pkf-0.17-storage.md), [App. S](../spec/pkf-0.17-storage.md) `pkf-store/2`): the exact bytes of every note and configuration file of at most 8 MiB in the content-addressed `contents` table; every other file (assets, binaries, larger files) in the bucket at `objects/sha256/<hex>`; `entries` records where each entry's bytes live (`db` or `bucket`); `pkf-tree/2` manifests; the head as a database row; decoded rows as the index |
| What is authoritative | The files | The database: the inventory, the note bytes, the manifests and the head. The bucket holds binaries and is addressed only by hash. Decoded rows (`notes`, `note_props`, `links` …) are an index: dropping them and rebuilding from `contents` gives the same rows |
| `swap` of one entry | Custody (§4.4): exchange or rename into custody, compare raw hash and instance, publish with no-replace | For a binary, put the object in the bucket and verify its hash **before** the transaction. Then **one database transaction**: insert the `contents` row if the hash is new (notes), update the entry, insert the new manifest, advance the head by compare-and-swap from the expected sequence, presenting the term, re-decode the changed notes' rows, and record the receipt. Any failed check rolls the whole transaction back |
| Multi-entry atomicity | No: steps are journaled and a plan can end `partial` (§4.4) | Yes: one transaction publishes every change of a plan or none |
| Instance evidence | (device, inode, generation) or (device, inode, birth time) where the volume has them | The head sequence and manifest hash the read came from |
| Holder evidence | `Processes.holders` (descriptors and mappings) | None needed: `contents` rows and bucket objects are immutable; a reader holds a head, not a file |
| Lease and term | `flock` on the context's `writer.lock`; the term is kept in device state beside it | A lease row in the vault's database; the term is part of the head row, and the head's compare-and-swap refuses a lower term, so a stale writer's swap is `fenced` |
| Outside writers | Any program that edits the folder (§4.5) | Any program with SQL access (and bucket access for binaries) that publishes an edit with Storage's single-transaction procedure ([Storage §6](../spec/pkf-0.17-storage.md)): insert the `contents` row, update `entries`, insert the manifest, advance the head. Seen as a head the engine did not publish (§4.5) |
| Events | `notify` (FSEvents, inotify, ReadDirectoryChangesW) and a scan after a gap | The head sequence: each head names its predecessor, so a gap is a missing sequence number and leads to a manifest diff. On PostgreSQL a notification channel may wake the engine early; the sequence is the truth |
| Engines | — | **SQLite** on a device (M1, tests, the independence test, a single machine that wants the database form): one file in device-state placement rules (§3.1), WAL, a local directory as the bucket. **PostgreSQL** in the cloud: one schema per vault, `C` collation ([Storage §5](../spec/pkf-0.17-storage.md)), an S3-compatible bucket |

How each host supplies the interface:

| Host | `Store` and the write route | `Lease` | `Database` |
|---|---|---|---|
| CLI, editor app, node (native) | Native store; custody and the plan state machine (§4.4); on a node that hosts live sessions, the session writer for open live paths (§7.4) | `flock` on `<device state>/engine/<context>/writer.lock` | rusqlite, WAL |
| Obsidian desktop | The native engine as a child process. The bridge commits Markdown edits through the checked host route (§4.6). Obsidian owns native rename side effects. With live join, a live note's file is written only from flushed states (§9) | The native engine's lease | The native engine's |
| Obsidian mobile | `Vault.process` for single Markdown edits; **no plans with dependent steps** (they become proposals for a desktop, written as files under `plainkeep/proposals/`) | In-process (one process) | **Read-only** in-memory SQLite (WebAssembly, inlined in the plugin) built from Obsidian's file list and the files' bytes (§9) |
| Cloud service (A5) | Database store on PostgreSQL; the service is the vault's write owner (§11.2) and, for an open live note, its session writer (§7.4) | A lease row per vault with its term | The vault's PostgreSQL schema: `pkf-store/2` tables, plus the engine's journal, receipt and live tables beside them (§§3.1, 4.7, 7.3) |
| Web app in a browser | Talks to the cloud service (A5); a local copy of the live documents it opened (IndexedDB) and a read cache (§11) | — | SQLite WebAssembly on OPFS for the read cache, best-effort (§11) |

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
([Capabilities §2](../spec/pkf-0.17-capabilities.md)): a kill does not lose written data, and power loss on a phone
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

**The database store** needs no volume probes. Its promises are those of the database and the bucket it is given:
a `contents` row and a bucket object are written once under their hash and never changed, so a reader can never see
torn bytes; a manifest is immutable too; only the head row changes, by compare-and-swap inside a transaction. The
head lives in the database; r16's choice between a bucket head and a database head is closed. Every byte the
engine reads is verified against its hash (`contents` rows and objects alike). Garbage collection removes a
`contents` row or a bucket object only when no retained manifest reaches it and no transfer, plan, backup or
snapshot pins it ([Storage §§5, 9](../spec/pkf-0.17-storage.md)). On SQLite the database file follows §3.1's
placement rules (never in a replicated folder, never on FAT32 or exFAT); on PostgreSQL the engine runs the collation
and schema probes Storage requires before it writes a row.

**Snapshots to the bucket.** A database store MAY export a published head to the bucket under
`snapshots/<seq>/`: the head's manifest plus every note's contents, so that the bucket alone is a complete,
self-describing copy of the vault ([Storage §§5, 9](../spec/pkf-0.17-storage.md)). Core's snapshot job exports at most
one head per period (default 15 minutes, the shortest period Storage §5.13 allows A5, and only when the head moved) and always the head a take-out or backup pins;
A5 runs it by default. A snapshot is written aside and published last, like a backup (§8.2), and verified by reading
it back. Take-out can be served from a snapshot without touching the database. The period is `staged` until M3
measures the cost.

### 4.3 Records and bundles

The kernel reads every store through one record interface. A record is a note at a path, which may have an id
([Files §12](../spec/pkf-0.17-files.md)); an asset is a file at a path. Obsidian opens records by path. There is one
store per vault at a time: tables, the second store of r15, are gone, and with them the coordinator that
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

**Writable bundles** are a reserved capability ([Capabilities §4](../spec/pkf-0.17-capabilities.md)). Its entry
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
carrier delivers this as a move, or at least without loss, before bundle moves are enabled on it (§15). In the database
store a bundle move is one transaction over every member entry and needs none of this; it still waits for the
capability. Bundle members are never live (§7.2).

### 4.4 Plans, custody and runs

[Operations](../spec/pkf-0.17-operations.md) defines what a caller sends and gets back: the requests (§3), the edit
vocabulary (§4), the three checks and the outcomes (§5), proposals and receipts (§6), level 2's plans, recovery
and fencing (§7), and live documents and sessions (§8). This section is how Core carries those out; where the two differ, Operations is right and this
section is a defect.

Every change, from a person, an agent, a module, a proposal being applied or a transfer, is a **plan**: a graph of
steps compiled from one Operations request (a single edit, or a `batch`). Each step carries its target, its read
precondition and its owner (§4.6) and names its dependencies. A link rewrite names the intended id or a verified
explicit target and the occurrences it changes.

**Id steps.** A plan that creates a durable reference (a citation, a saved agent reference; [Files §12.2](../spec/pkf-0.17-files.md))
to a note without an id includes, before the reference, a step that writes the id into the target through the write
route; the reference step depends on it and runs only after the id step was verified by re-reading the file. If the
id step is refused or proposed, its dependent reference is held. A plainkeep create that requires an id renders it
before the first write. An id namespace that has not been activated needs the Files §4 preview before this step can
commit. No transfer, import, export or storage operation ever plans an id step ([Storage §7](../spec/pkf-0.17-storage.md)).

**The plan state machine.** One journal (`plans.sqlite` in the native store, the engine's journal tables in the
vault's database in the database store) drives every plan through the same states, and recovery replays it idempotently.
1. **Lease** the writer lease for this context, which returns its current term, and **recover** any unfinished plan.
2. **Validate** the plan on its predicted result. Check introduced Files and typed faults, gates, targets,
   preconditions and destination occupancy. A `create` resolves scalar fields, `kind` and defaults first, then
   allocates the final path, then verifies relative links at that path ([Types §5](../spec/pkf-0.16-types.md)). On
   ordinary creation, report typed relations whose resolution changed and offer their repair as a separate action;
   a create never inserts a body rewrite of another note. Existing faults are diagnostics. A plan whose
   deadline has passed is refused with `deadline-expired`.
3. **Order.** Steps run in dependency order. In the database store every step of a plan is published by one
   transaction, so a plan is applied or not at all. In the native store each step commits on its own, so a plan can
   end `partial`; a caller who needs all-or-nothing in the folder form sends a `batch` whose steps are independent
   and reads the per-step outcomes. A step on a path with an open live session is routed to that session (§7.4); in
   the database store the plan's other steps then commit in the transaction of the flush that carries the live step
   (§7.5), so the plan stays all-or-nothing.
4. **Render and persist payloads before acknowledging.** Every payload is rendered against the *predicted* index
   (the plan's own moves applied in memory), with the canonical serialisation for new notes and the narrow writer
   for edits ([Files §13.2, App. H](../spec/pkf-0.17-files.md)), written aside, hashed and journaled. A payload that
   later fails its hash is contested, never written.
5. **Apply** the steps through the checked write owner (§4.6), presenting the term. The headless native route uses
   custody. A rebaseable narrow edit is recomputed against fresh bytes at commit (§4.6). For a live path the owner is
   the session writer, which computes the edit on the document's current text and applies it as splices; the step's
   receipt says `applied` with `flush: pending` until the flush that carries it commits ([Operations §8](../spec/pkf-0.17-operations.md)).
6. **Journal** each step's outcome and receipt in one transaction with the outbox of feature-log operations the plan
   produces (identity holds and resolutions, outcomes of proposals) when `replication` is on (§7.1).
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
10. **Result**: an outcome from [Operations §5](../spec/pkf-0.17-operations.md): `applied`, `proposed`, `held`,
    `contested`, `refused`, `partial` (with the suspended and contested steps and their recovery details, persisted)
    or `unknown` (the commit's effect could not be established, for example a lost connection to the database
    after the commit was sent). A plan with problems is never reported as `applied`.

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

In the database store, nothing is ever destroyed by a swap: the displaced `contents` row or bucket object stays
reachable from the previous manifest until retention releases it ([Storage §9](../spec/pkf-0.17-storage.md)).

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
unchanged. Custody (or, in the database store, the manifests) that a revertible run's receipts refer to is pinned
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

In the database store a step is durable when its transaction has committed (on SQLite in WAL mode with
`synchronous=FULL`; on PostgreSQL with synchronous commit on) and, for a binary, the bucket has acknowledged the
object; the engine reads a bucket object back by hash before the transaction that names it.

**Recovery treats unreadable engine files as evidence**, never as fatal: torn custody metadata, payloads
or segments are kept and reported, and only the engine's own temporaries (`*.pkc.json.w`, `*.part`) are
removed (W35). The prototype's recovery crashed on such files under simulated power loss on FAT.

**Tested.** `proto/review4/mutation/`: a kill at every step of 11 plan and volume combinations (586 kill
points), each recovered twice and retried with the same request, no failure; three deliberately injected
bugs caught; the held-descriptor grid, 0 lost. `proto/real/linux/`: 1,173 SIGKILL points on six Linux
file systems, no failure; **power loss**, replayed through a block-level write log at every flush point,
every write and random reorderings of unflushed writes on ext4, XFS and btrfs: 3,946 crash states of
custody steps, mixed plans, segments and backups under the rules above, none failed, fsck clean. The database
store's interrupted publication (a kill before, during and after the commit, on SQLite and PostgreSQL) and an
interrupted flush (§7.5) are M1 and M5 exit tests (§14).

### 4.5 Edits from outside the engine

Opening an ordinary vault can inventory it in memory. Feature activation starts with a read-only
preview ([Files §4](../spec/pkf-0.17-files.md)). Confirm its current inventory and exact inputs before taking any
write step. Create new paths with no-replace semantics. Publish the manifest after checking the prerequisite files.
The manifest records activation. A partial plan leaves its receipts and recovery evidence (§4.4).

**A path with a live document is different.** Every row below still decides how the change is *caught*. When the
changed path has a live document (in a session, or closed with a document the engine keeps, §7.4), the change is then
not only indexed: the session writer merges it into the document three ways from the store state, as actor
`outside:<source>`, and the next flush writes the merged text (§7.6, `outside-edit-merged`). Bytes equal to a retained
known state of the document are an echo, not an edit; bytes with no usable base are `outside-edit-unbased` and become a
branch proposal (§7.6).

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
| An independent program editing the **database form** with SQL ([Storage §6](../spec/pkf-0.17-storage.md)) | A head the engine did not publish: the sequence advanced with no receipt of the engine's, or the compare-and-swap of the engine's next transaction found another sequence | The engine diffs the new manifest against the one it indexed, **re-decodes every path whose decoded rows are older than its bytes**, and invalidates pending preconditions on the changed entries; the edit is kept as written. A binary the manifest names but the bucket lacks is `object-missing`, and a note whose `contents` row is missing or fails its hash is refused with Storage's code; either holds adoption of that head until repaired. A live path the edit changed is merged as above |
| An mdbase tool editing the mdbase mirror (§6.6) | The mirror file's bytes no longer match the bytes the module last generated | A **type-change proposal**, never a silent regeneration or merge |
| `git checkout`, `reset`, `stash`, `rebase`, `merge`, `pull`, `sparse-checkout`, `clean` | The context id, then the git hint (§4.7); scans wait while `index.lock` exists | Absences are review items labelled `git-change`; nothing is deleted. `git clean` takes no lock and changes no hint, so its removals are ordinary absences |
| The `git-bridge` module receiving commits (§6.6) | The commit's parent tree and the vault's current raw hashes | Changes whose base matches apply as a checked plan; the rest become proposals |
| A sync service removing a file | A local absence in a complete inventory ([Capabilities §2](../spec/pkf-0.17-capabilities.md)) | A reference stays unresolved while its header is absent or unavailable. Only explicit intent can delete a managed note |
| iCloud keeping a conflict as a hidden version | The item's unresolved-conflicts flag on an attribute change (§7.1) | Offered as a conflict to look at; marked resolved only after the person chose |
| A note appearing (Obsidian, a script, an agent, a sync, an import) | Index update from bytes | Preserve the note as written. Report new conflicts for existing typed relations and offer a repair (Files §13.2) |

### 4.6 The write owner and the safe write route

A vault context has one owner for plainkeep commits at a time. Readers can run in any process. The kernel passes
four fields on each mutation; the first three are Operations' three checks ([Operations §5](../spec/pkf-0.17-operations.md)).

| Field | Checked at commit |
|---|---|
| Target | Unique id from the current header, or a path explicitly allowed for this operation. Check scope, current binding and destination occupancy. An edit whose rendering depends on path must also verify that path dependency. An id held by replication, a `fence-disputed` header or an ambiguous link yields a hold |
| Read precondition | For a body replacement, a delete, a move or a whole-file write: the raw hash of the exact bytes used to calculate the edit, plus file instance where the host can tell; the host checks both when available. For a **rebaseable narrow edit**: the edit's own precondition (below). A create checks a free destination |
| Write owner | For a path with a session term held: **the session writer** (§7.4), whatever else is true. Otherwise: the bridge for an open Obsidian vault and a note no view has bound (§9); the engine under its lease when it can establish that no editor host owns the context; the cloud service for a database-form vault. Validate the owner for this vault and lease (and, for a live path, the path's session term) at publish |
| Term | The fencing term of the role the writer acts under (below). The store, the bridge or the provider refuses a stale term at the point of effect |

The content hash supports indexing and change detection. Commit uses the raw hash or the narrow edit's own
precondition. A unique old-text match provides no evidence that the same instance or exact base survived. If
available evidence cannot establish the target, bytes or owner, hold the edit as a proposal.

**Rebaseable narrow edits** ([Operations §4](../spec/pkf-0.17-operations.md)). An agent setting `status` must not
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
block style ([Files App. H5](../spec/pkf-0.17-files.md)); and applies the raw-hash check to the fresh bytes it
recomputed from (custody compare in the native store, inside the `Vault.process` callback in the bridge, the
head's compare-and-swap in the database store). If the fresh bytes change again between read and swap, the owner retries the
recomputation at most three times, then holds the edit. The receipt records both raw hashes: the one the caller read
and the one the edit was applied to. Target and owner checks are unchanged. A body replacement, a rename and a delete
keep the whole-file raw-hash precondition.

**On a live path** the same edits are rebased by construction ([Operations §8](../spec/pkf-0.17-operations.md)):
the session writer checks the edit's own precondition on the document's current text, has the codec compute the
narrow write on that text, and applies the changed byte ranges as splices, so a concurrent keystroke elsewhere in the
note never contests it and the three-retry limit does not apply. Any other edit on a live path is computed on the
state its raw-hash precondition names, found as Operations §8.6 says (the heads a caller names, the current text, a
state the session served within the last 10 minutes, or the last flush), and merged: the session applies the splices
on a fork at that state and merges the fork, so concurrent edits survive. A body or whole-document replacement is
merged the same way and is always reported `merge-coarse`, because a text diff merges less well than captured edits
(§7.4). A precondition that names no state the session can find is `contested` with `precondition-failed`, or a
proposal. A rename or delete of a live path flushes first and moves or retires the document (§7.4).

**Terms: fencing at the point of effect.** A lease on the node cannot stop a disconnected Mac. So every role whose
holder can cause an effect has a **term**, an integer that only grows and is raised each time the role changes
holder:

| Role | Where the term lives | Who refuses a stale term |
|---|---|---|
| A context's writer lease | Device state beside the lease (native); the head row (database store) | The native store's commit (a second process on the same device holding an old term); the database store's head compare-and-swap |
| A live path's session writer (§7.4): the path's **session term** ([Operations §8.4](../spec/pkf-0.17-operations.md)) | The store's commit record (database store) or the node's lease state (native store), mirrored in `x_core_live_docs`; raised when a session opens, when it closes and when a successor recovers it | The live service at every submit and splice batch; the store at every flush, which presents both the vault's writer term and the path's session term, so a stale session writer (a worker that lost its lease) cannot flush. Under live-document replication the session writer also holds the applying member's term (§7.10) |
| Write authority over a store after a transfer | The source's fence record and the destination's head (§8.1) | The source store (fenced: refuses every swap) and the destination (accepts only the new term) |
| The applying member (below) | Its member record ([Capabilities §2](../spec/pkf-0.17-capabilities.md)), changed only by handoff | Every receiver of an outcome: an outcome under a stale term is refused and kept as evidence |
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
([Operations §2](../spec/pkf-0.17-operations.md)): it refuses when the owner check is unknown and a host may be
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
- it **proposes** every edit of an existing note: a proposal ([Operations §6](../spec/pkf-0.17-operations.md)) with
  the target id, the exact raw hash it read (or the narrow edits with their own preconditions), the plan, the actor
  and the token name it acted under (§11.3). A target without an id, or whose id is contested, becomes a proposal
  that asks the person to choose the target; it is never applied unattended;
- on a note with a live document that the node's own live service hosts (the person connected their editors to the
  node, §7), its agents' edits go on **branches** (§7.7): a branch is how a proposal is carried on a live note, and
  the person merges it, in whole or by hunk, from a live editor.

**Proposals are files.** A proposal is a batch with a deferred outcome, written as a file under
`plainkeep/proposals/` in the canonical form Operations §6 defines, so it travels with the vault at every level: by
the carrier at A4, as an ordinary entry in a transfer, as a branch and pull request in a Git repository (§6.6). Each
proposal file is created once, with no-replace, by its author, and never rewritten. Its per-step outcomes and its
terminal decision are canonical records written by the applying member only (Appendix C gives the canonical JSON).

**One applying member.** Exactly one member, normally the person's main computer, has `applies_proposals: true` in its
member record ([Capabilities §2](../spec/pkf-0.17-capabilities.md)); in the cloud (A5) the service is the applying
member of its vaults. Only it applies proposals, and only through its own write owner with a fresh three-check:
the current target, the exact bytes now on disk (or each narrow edit's precondition), and the owner. Then:
- **the person accepts every carried proposal** on that member. **Consent is bound** to the proposal's uid, the
  target the person reviewed, the preimages (raw hashes or narrow preconditions) and the exact plan. If any of these
  changed since the person saw it (a held proposal whose target moved, a rebased plan), fresh consent is needed. An
  actor name in a proposal is attribution ([Files §14](../spec/pkf-0.17-files.md)), so it cannot select a grant; a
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
- **loss**: a lost applying member is retired ([Capabilities §2](../spec/pkf-0.17-capabilities.md)), which fixes its
  frontier. Proposal application is **frozen** until a successor is named under a new term; the old member's
  proposals with unknown outcomes are reconciled by the person against the files and never applied again
  automatically. Faster failover is not offered: managed mode, which would have carried it, is retired, and
live-document replication does not move the applying-member role (§§7.10, 15).

Proposals travel across copies only over a carrier whose delivery of `plainkeep/proposals/` and of the feature log
has been verified (§7.1). Until then the node keeps them as **drafts** in its own device state. A person can read a
draft through the node (§11.3) and **release** it, which writes it as a proposal file, or discard it. Accepting a
draft on the node never applies an edit to a person's note: application happens only on the applying member, with the
consent binding above.

**Receipts.** Every submission carries a deadline and an idempotency key ([Operations §§6–7](../spec/pkf-0.17-operations.md)).
If the deadline passes before commit, return `refused` with `deadline-expired`. Journal the result before acknowledging it.
The same request returns its recorded outcome on retry. Refuse reuse of the same key for a different request. A
failed precondition or an uncertain commit owner is a visible result. A receipt includes the request id, owner,
lease and term, the checked precondition (both raw hashes for a rebased narrow edit), target and store. An applied
receipt includes the new raw hash. A contested, held or proposed result includes the observation that blocked the
commit and the proposal or recovery path. A step on a live path is receipted twice over: at submit, `applied` with
`flush: pending` and the document heads that contain it; then the **flush receipt** (§7.8), which names the flushed
raw hash and the actors whose changes it carries; `status` on the first receipt reports the flush that carried it.
Every surface returns receipts in the Operations result envelope `{valid, outcome, result, diagnostics}`
([Operations §10](../spec/pkf-0.17-operations.md)).

### 4.7 Index

- **One schema, two places.** The index's tables are **`pkf-store/2`'s decoded tables**
  ([Storage App. S](../spec/pkf-0.17-storage.md)): the current inventory (entries with path, kind, size and raw
  hash), decoded headers and bodies, the content hash, links, and a nullable id. In the native store they live in
  the context's `index.sqlite`, created from Appendix S as a whole; the tables that hold authority in the database
  form (`contents`, the manifests and the head) stay empty there, because the files are authoritative. In the
  database store the same decoded tables sit beside the bytes in the vault's own database (SQLite or PostgreSQL), and
  a flush or plan updates them in its own transaction. So a query compiled for one runs on the other, and dropping
  the decoded rows and rebuilding them from the files or from `contents` gives the same rows. Core's engine-only
  tables, which `pkf-store/2` does not define, carry the prefix **`x_core_`** in both places (the `x_` prefix is the
  one Storage reserves for implementations): link results with both functions (`navigate`, with the candidates where
  it is host-dependent, and `target`), bindings, collision keys, full-text rows (FTS5 on SQLite; PostgreSQL's
  full-text search in the cloud, `staged` until M5 compares the two), the **chunk index**, the dirty-path queue, the
  plan journal and receipts in the database store, and the live tables (§7.3). The index can always be rebuilt.
  Bindings are diagnostic history. A rebuild never removes a current bare-name ambiguity or authorizes an action by
  old path.
- **No authoritative rows.** Nothing in the index is the only copy of anything. The tables store of r15 is retired
 ; dense data, if it returns, is the `records` capability, decided against a measured workload
  ([Capabilities §3](../spec/pkf-0.17-capabilities.md)).
- **Queries.** [Query](../spec/pkf-0.17-query.md) level 1 compiles to SQL over these tables: the structured filter,
  the total order with a final path tiebreak, the defined missing and null ordering, pagination by a cursor bound
  to its snapshot, and one captured instant and time zone per query.
- **Staying correct.** Watcher events feed a durable dirty-path queue with a commit cursor. After a gap
  (an overflow, a context change, a restart without a resume token) a full inventory runs; it compares
  `(size, mtime_ns, ctime_ns, inode)` and hashes on any difference: in the test, 100 of 1,000 edits made
  during a gap kept their size and modification time and were caught only by `ctime`. After catch-up, the
  index must equal a rebuild. In the database store a gap is a missing head sequence number, and catch-up is a
  manifest diff followed by re-decoding every path whose decoded rows are older than its bytes.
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
| `id` | `id-contested` for an observed duplicate, `id-reappeared`, `id-left-note`, `id-competing` ([Files §12.3](../spec/pkf-0.17-files.md)) | None: references stay held until a person chooses; the resolution travels in the log |
| `missing` | A durable or typed target is missing in a complete local inventory | After 30 days unanswered the item closes and logs nothing; the reference stays `missing` |
| `conflict` | Carrier conflict files that hold an id, iCloud hidden versions with a competing id, `overwritten-after-apply` (§4.4), outside edits that arrived under a stale term (§4.6); live changes that reached a retired document, or that a session could not flush before the note was deleted or became ineligible: a `live-retired` proposal (§7.4) | After 30 days unanswered the item closes and logs nothing; no default logs a `resolve` |
| `link` | `became-ambiguous`, `retargeted` or `id-path-mismatch` ([Files §9.4](../spec/pkf-0.17-files.md)). `.base` links a rename left behind | The path-form repair, as a proposal |
| `fault` | Typed faults a plan did not introduce but the person asked to see; `changed-after-<status>`, `append-only-changed`, `duplicate-<key>`; `header-in-body` | A repair preview where one exists |
| `plan` | Partial, contested and held plans, expired submissions, and **proposals** waiting for acceptance (the bridge silent, Obsidian open without it, link updates off, a node or agent edit, a bundle write, an agent's **branch** on a live note; §§4.3, 4.6, 7.7, 9) | None |
| `live` | A live note whose merged header no longer reads (`header-merge-invalid`): structured edits are held until a person fixes the text; held flushes (`flush-held`, §7.5); an outside edit that could not be merged (`outside-edit-unbased`, carried as a branch proposal, §7.6); two locations in one carrier group (`carrier-overlap`, §7.10); a flush record from the wrong member (`flush-unauthorised`); a change under an unknown or foreign actor (§7.8); a view Obsidian cannot bind (`live-bind-unsupported`, §9) | None: text editing and flushing continue where they can; `carrier-overlap` holds outside-edit intake until a person removes the overlap |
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

A bucket and a database are not providers: they are the database store (§4.2), and a vault moves into or out of
them only by a transfer (§8.1). The live sync server is not a provider either: it is the `live` module (§7.3).

Rules:
- Providers are configured per machine (or, in the cloud, per organisation), never in the vault.
- Credentials are references (an environment variable name or `op://…`).
- Results carry the provider's identity (`model_id`).
- A provider that fails fails its module's call, never the kernel.
- An effect a provider makes is fenced and receipted (§6.3).
- **Data leaves the machine only through a grant checked at dispatch** (§6.2), and only what the
  **egress policy** allows. The policy belongs to the engine or the service, not the format
  ([Files §14](../spec/pkf-0.17-files.md)): rules a person sets, kept with the grants, that withhold records by any
  property, type, area link or path (for example everything linked to `health`, or tagged `private`). **An area rule
  follows `projects` links transitively**: a project that names `health` as its area, and its tasks, are withheld with
  it ([Conventions §3](../spec/pkf-0.17-conventions.md)). A withheld record is never sent to a provider marked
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
  ([Files §3](../spec/pkf-0.17-files.md));
- use providers.

A module never writes files, objects or rows itself. Every record it writes carries `generated_by` and
`derived_from`, written by the kernel from what the module actually read ([Files §14](../spec/pkf-0.17-files.md)).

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
records a hub links (an LLM wiki's index, [Conventions §2](../spec/pkf-0.17-conventions.md)), one type's records, or
one project's records. Everything outside the scope stays a proposal.

**Requests sync; grants do not.** `plainkeep/modules/<name>.md` is a request every copy sees; it grants
nothing ([Files §14](../spec/pkf-0.17-files.md)). An effective grant lives in the context's `grants.sqlite` (or, in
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
([Storage §7](../spec/pkf-0.17-storage.md)).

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
| Durable | Information the vault does not hold | The plan journal, run and effect receipts, the applying member's outcomes before they are published, drafts, sync state, transfer journals, the scheduler's last runs, connector cursors, the live store (unflushed changes, branches, actor bindings, keystroke history within retention) | See the module's own entry; each must name its fallback. The live store's fallback is the last flush: losing it loses at most the changes since then (§7.5), open branches and keystroke-level history, never a flushed state |

Durable state lives in SQLite (or the service database) with synchronous writes. Related updates (appending a queue
item and recording a run) are one transaction. It is backed up separately from the vault (§8.2).

### 6.5 Sandboxing third-party modules (deferred)

**Deferred, and for third parties only**. First-party modules are compiled in as features and run under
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
| knowledge | The `knowledge` convention ([Conventions §2](../spec/pkf-0.17-conventions.md)): operations (extend, confirm, supersede, link, add to a hub), claims and their gates, citations and drift, freshness, the LLM-wiki recipe, themes | none (semantic gate when semantic-search is on) | propose or apply | rebuildable | M2 (operations), M4 (freshness jobs) |
| action | The `action` convention ([Conventions §3](../spec/pkf-0.17-conventions.md)): statuses, recurrence, periods, due and overdue | none | apply | none | M2 (validation), M4 (jobs) |
| media | The `media` convention ([Conventions §5](../spec/pkf-0.17-conventions.md)): seals, captured files, originals in declared external roots, derived data with provenance and the re-extraction rule, previews, part readers (tldraw, Excalidraw JSON, Canvas JSON, SQLite schema, EPUB, STL) | extractor | propose | rebuildable | M4 |
| capture | Turns a bundle from a share sheet, a Shortcut or the browser extension (URL, HTML, selection, files) into a new source record with twins (§6.8) | extractor | apply (new records only) | none | M4 |
| journal | One line per run in the day's entry ([Conventions §3](../spec/pkf-0.17-conventions.md)); optional. On the node, lines go to the node's own log note, or to the day's entry as a proposal (§4.6) | none | apply (the day's entry on the applying member; the node's own log note on the node) | none | M4 |
| full-text-search | Ranked search over the index, part text included, with property facets | none | no | rebuildable | M1 |
| semantic-search | Vector search blended with full text, including images | embedding | no | rebuildable | M4 |
| ai-assist | Distil, triage, describe, summarise | language model | propose | none | M4 |
| schedule | Due workflows and the agent queue (§6.3) | none | propose | durable | M4 |
| sync | The `replication` capability in carrier mode across copies (§7.1); history on the node (§8.3) | remote | apply | durable | M4 |
| live | Live documents and sessions ([Operations §8](../spec/pkf-0.17-operations.md)): the path ↔ document map, the sync server on `samod`, the session writer, flushes, outside-edit merges, branches as proposals, actor bindings and flush receipts, compaction, and live-document replication between members (§7.2–7.10) | none (the automerge-repo protocol is its own transport) | apply through the checked write (flushes); propose (branches) | durable (the live store) | M5 (cloud and web app, branches); M5–M6 (Obsidian desktop live join); M6 (app); replication M5+, experimental |
| git-bridge | Mirrors a vault to and from a Git remote; proposals as pull requests (below) | remote | apply when both ways; proposals otherwise | durable | M3 |
| interop | Host-profile mirrors (the mdbase mirror, below); projections of bundles into tool folders (`.claude/skills/`, Codex); conversions from Notion, Craft and Anytype exports, OKF and JSONL with a receipt | format, extractor | propose mirrors and projections; apply on conversion | durable (last generated bytes) | later (mdbase after M2) |
| evidence | The `evidence` convention: reviews and their projections, corrections, redactions, purge ([Conventions §4](../spec/pkf-0.17-conventions.md)) | none | propose | rebuildable | deferred |

r15's `bridge` module (keeping an external Postgres database in step) is retired: the database store and its
`pkf-store/2` schema are that database, published and independently writable.

**The `live` module** is first-party and optional. It compiles into the hosts that serve live documents (the cloud
service, the node, the editor app) and into the clients' bindings (the Obsidian plugin, the web app; §§9, 11). It
writes nothing on its own authority: every flush is a kernel checked write under the session writer's terms, every
agent edit arrives as an Operations request or on a branch, and every branch merge is a person's act. It keeps its
state in the live store (§7.3), which is durable state. A vault that never turns it on behaves exactly as in r16.
§7 describes it in full. Whole-vault import and export are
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
- A mirror for a profile whose rows are documented but not measured (Tolaria, [Hosts §4](../spec/pkf-0.17-hosts.md))
  is preview-only.
- A projection outside the vault is a **copy** by default, made through a checked preview of its destination and
  checked against the layout the tool accepts. A symbolic link is offered only on request, with the warning that a
  tool writing through it edits the vault. A projection that drifted is reported, never merged back.
- **Presentation mirrors** (Obsidian `.base` views generated from a type's display hints, Tolaria type notes) are
  deferred.

**The mdbase mirror** ([Hosts §5](../spec/pkf-0.17-hosts.md); after M2). So that a generic mdbase reader can read and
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
  database store, the capture is a manifest, so the commit tree is built from `contents` rows and bucket objects
  directly. **The bridge commits flushed states only**: before it pins, every open live session flushes (§7.5), and a
  live document's unflushed changes never reach Git. Runs are attributed with `PKF-Run`, `PKF-Actor` and
  `PKF-Request` trailers only along an unambiguous receipt chain (§8.3); a flush receipt is a link in that chain, and
  a commit that carries flushes gets one `PKF-Actor` trailer for each actor the flush receipts list (§7.8), in the
  receipts' order, one `PKF-Request` trailer for each request id they list, and one `PKF-Run` trailer for each run
  those requests belong to ([Operations §§8.11, 9](../spec/pkf-0.17-operations.md)).
- **Inbound.** Fetched commits on the tracked branch are verified (the Git host profile's rules: byte fidelity,
  `.gitattributes` `* -text`, case collisions, LFS pointers as unavailable files; [Hosts §3](../spec/pkf-0.17-hosts.md))
  and applied as a checked plan: a changed path whose base (its blob in the commit's parent) equals the vault's
  current raw hash is applied; any other change becomes a proposal. **On a live path** the change is an outside edit
  (§7.6) with source `git`: with a retained known state as its base it is merged into the live document as actor
  `outside:git` (`outside-edit-merged`) and the next flush carries it; with none it is `outside-edit-unbased` and
  becomes a branch proposal. The bridge's remote is a carrier group: a live member's folder that also pulls from it
  is `carrier-overlap` (§7.10). A force-push that rewrites published history is refused and reported; nothing is
  deleted because a remote forgot it.
- **Proposals as pull requests.** A proposal file can be carried as a branch `pkf/proposal/<uid>` and a pull
  request. The pull request's merge is the acceptance (Operations §6); the bridge sees the merge arrive inbound and
  records the terminal decision `applied` with the merge commit. A pull request closed unmerged records `rejected`.
  Opening a pull request is a transmission and needs the same one-time approval and egress check.
- **Writes from people on GitHub.** Commits and merged pull requests made directly on the Git host arrive as inbound
  changes; their author is recorded as the actor from the commit, as attribution only.
- When the vault's carrier is Git itself (every copy a clone), the bridge is not needed: §7.1's Git rules apply.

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
([Conventions §5](../spec/pkf-0.17-conventions.md)).

| Step | Module | What happens |
|---|---|---|
| 1. Arrive | sources | The browser extension, the iOS share sheet or a Shortcut, a connector (X bookmarks, readers), the CLI, Obsidian, a drag into the app, email and calendar (later). The extension and the phone post to `plainkeep serve` on the node with a capture-only token (§11.3); with no node, the extension reaches the desktop app through native messaging |
| 2. Capture | capture | A capture bundle (URL, HTML, selection, files) becomes one **new** source record through a plan, never an edit of an existing note. Its id is derived from its external id ([Files §12](../spec/pkf-0.17-files.md)), so a second clip, a rerun or two offline devices make one record |
| 3. Keep | media | The original (photo, PDF, recording) is kept as a file and sealed by `file_sha256`; an article snapshot or platform captions are sealed as `## Content` |
| 4. Extract | extractor providers | Images, PDFs, speech, web pages and video, by the defaults below |
| 5. Understand | ai-assist, semantic-search | Description, keywords and summary as derived text with provenance (`by=`, `model=`, its own hash); embeddings; concept notes and a hub or project link as proposals |
| 6. File | knowledge, attention | The person triages the proposals; accepted ones are linked from a hub and cited by notes. Re-extraction never overwrites an edit: if derived text was edited, a rerun writes beside it (for example `## Transcript (whisper)`) |

**Where originals live: declared external roots.** Large originals may stay outside the vault folder, as `~/files`
does today. The manifest declares such a root with a portable name (`roots: ["files: ~/files"]`), and a note refers to an
original as `root:files/<path>` ([Files §10](../spec/pkf-0.17-files.md)). A client's original under `in/` is
append-only: it is kept unchanged and sealed; work copies go elsewhere. A whole-vault transfer captures the
referenced files of declared roots as entries and remaps the root on restore ([Storage §7](../spec/pkf-0.17-storage.md));
an undeclared absolute path, a URL or a cloud placeholder cannot satisfy a complete transfer and is reported
`external-unavailable`. In the database form a declared root's files are stored like any other entry (binaries in
the bucket, by Storage's rule); take-out writes them to a folder the person names.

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
- create records with deterministic ids from their `external_ids` ([Files §12](../spec/pkf-0.17-files.md)), so
  re-running, or two offline devices importing the same item, never duplicates;
- keep cursors as durable state;
- write through plans;
- never transmit (outbound actions produce drafts).

## 7. Sync: carriers and live documents

Two mechanisms keep copies and editors in step, and they compose:
- **Carrier sync** (§7.1, the `sync` module) moves whole files between copies of a vault at A0–A4: Obsidian Sync,
  iCloud Drive, Git, Syncthing, Dropbox. [Capabilities §2](../spec/pkf-0.17-capabilities.md) defines what copies
  record and agree on; the carrier owns the bytes.
- **Live documents** (§§7.2–7.9, the `live` module) let several people and agents edit one note at the same time
  through a sync server, and write the merged result back as ordinary note bytes. Their normative rules (the
  document, eligibility, sessions and the session term, joining and roles, edits on a live note, flushing,
  outside-edit merges, branches, attribution) are [Operations §8](../spec/pkf-0.17-operations.md); this section is
  how Core carries them out. Where the two differ, Operations is right and this section is a defect.

The manifest key `files_sync` ([Capabilities §2.1](../spec/pkf-0.17-capabilities.md)) chooses between two ways of
using them:

| `files_sync` | Status | Live sessions | Who moves note bytes between copies |
|---|---|---|---|
| `carrier` (default) | Supported (M4) | On **one** member only: the node, or the cloud service (Capabilities §2.5). The Obsidian plugin does not join; it is the bridge of §9 | The carrier. The session's flushes are files like any other; Obsidian's saves reach the session through the carrier as outside edits (§7.6) |
| `live` | Experimental (claim `live-replication`, which requires `replication` and `live-session`; M5+) | On every **live member**: the app, a node, the cloud, a desktop whose plugin joined (§9). Only the applying member flushes | Live documents over the automerge-repo protocol; every other entry by hash; each member's folder materialised from flushed states (§7.10) |

A flush is an ordinary checked write, so a carrier carries flushed notes like any other file, and A0 and A1 never see
a live document. Managed mode (`files_sync: plainkeep`) is retired; the feature log's checkpoints, custody, durability
states and `.part` writes, which it shared with carrier mode, stay ([Capabilities §2.4](../spec/pkf-0.17-capabilities.md),
Appendix C).

Nothing in §§7.2–7.10 has run. The library facts are cited from the libraries' documentation; every rule that rests
on them is `staged` until M5. Automerge operations are named as in its JavaScript API (`fork`, `forkAt(heads)`,
`merge`, `splice`, `updateText`; [`automerge-wasm` README](https://github.com/automerge/automerge/blob/main/rust/automerge-wasm/README.md));
the service uses the Rust crate's equivalents.

### 7.1 Carrier mode

**Carrier mode is the supported mode** (M4). A carrier owns note and asset paths and bytes, and the files under
`plainkeep/`: proposals and their outcome records are files, carried like any other. The feature log (Appendix C)
carries only what files cannot carry safely: identity holds and resolutions, explicit delete confirmations for known
ids, module requests and revocations, membership, and the applying member's role and term. A receiving peer reads
Markdown changes from the carrier; it never applies a Markdown mutation from the feature log. Peers check delivered
segment and checkpoint hashes, wait for gaps, and apply each operation uid once.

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
unavailable. Use current header evidence at the write boundary. [Files §12.3](../spec/pkf-0.17-files.md) defines the
one surviving unobserved-copy case.

**Resolution.** A checked repair binds the id and observed exact bytes to each candidate. Emit the resolution only for
the checked header outcomes. A peer keeps a hold until it has both the accepted operation and verified matching
headers, in either order. Handle a changed candidate or reused path by holding the resolution. Receiving a resolution
never replays a Markdown edit. A saved reference known to name a split candidate stays held until a person repairs
that reference. An explicit delete confirmation of an id records intent and can hold an apparent reappearance. It
never removes a carrier file on a peer.

**Transport, checkpoints and custody.** In carrier mode the carrier delivers the log segments with the files. A node
may also exchange segments over SSH or `plainkeep serve`. Fence forks. Repair segments by requesting verified copies
from peers. Checkpoints, custody, pruning, the four write states and `.part` writes follow
[Capabilities §2.4](../spec/pkf-0.17-capabilities.md) and Appendix C. A phone never counts as a checkpoint custodian.

**Git.** Bind branch context to `branch.<name>.plainkeepContext` (§3.1). Wait while `index.lock` exists. Before
checkout or a pull that changes the tree, check the index, source tree and destination tree for collisions
([Files §8](../spec/pkf-0.17-files.md)). A source case collision deleted the other branch's note in the earlier APFS
experiment. A path missing after a Git operation is a local observation. A Git merge policy must preserve conflicts
that need a person's review: `merge=union` can hide a header conflict by putting the second header in the body. A
complete conflict block in a body is reported as `conflict-markers`. Git used to keep a vault's history on a node is
not a carrier (§8.3).

**A live session in carrier mode.** In the node topology (§11.2) the node may run live sessions for its web view and
its agents while the carrier keeps carrying every file. Only the node flushes; the laptop's and the phone's copies
receive the flushed bytes through the carrier, and their own saves of a live note arrive at the node as outside edits,
merged with the store state as base (§7.6). The plugin does not join in carrier mode (§9). A second member with its
own sessions on the same vault is live-document replication, not carrier mode.

**Earlier measurements.** The six carrier models in `proto/review6/carrier/` had zero scan
writes or automatic id rewrites in 4,200 histories. A byte-identical path replacement passed
the old hash-only precondition in 12 of 12 cases. On 300 adversarial histories the four-scan
policy let 23 references follow a copy. Holding immediately reduced that count to 5, all in
the unobserved-copy class, and increased attention items by 420. These are simulation counts.
See [Page 27](../pages/27-review-response.md) for the round-seven tests and live carrier work.

### 7.2 Live documents

A **live document** is one Automerge document for one note, as [Operations §8.2](../spec/pkf-0.17-operations.md)
defines it. Its root holds `source`, the note's whole file text as one collaborative string (header and body, a BOM as
U+FEFF, every CR and LF), and `pkf`, the flush record, which only the flusher writes:

```json
{"v": 1, "path": "Projects/Roof.md", "flushed_raw_hash": "sha256:77c3…02bd",
 "flushed_heads": ["0b8e4c…a1f2"], "flush_seq": 41,
 "flusher": "m-3f9c2a", "applier_term": 7}
```

`flusher` and `applier_term` are part of Operations' flush record ([Operations §8.2](../spec/pkf-0.17-operations.md)).
Under live-document replication they name the applying member and its term, and members accept a flush record only
from the applying member of that term ([Capabilities §2.6.4](../spec/pkf-0.17-capabilities.md)); without replication
they are the writer's context id and its owner term.

- **Text and bytes are the same thing.** The note's bytes are exactly the UTF-8 encoding of `source`. Working on the
  file text keeps every byte and keeps the Files format unchanged: the codec reads a flushed note exactly as it reads
  any other ([Files §§6–8](../spec/pkf-0.17-files.md)). No document id, heads or actor id is ever written into a note
  or a file under `plainkeep/`.
- **The live map** (Operations' term) is authoritative for which document a path has; `pkf` is a copy so that an
  `.automerge` file read alone says what it is. Core keeps the map in `x_core_live_docs` (§7.3) and publishes it to
  members in the wire format of §7.10. It follows renames once they are established (Operations §8.2): a rename the
  kernel plans moves the map entry in the rename's own commit; a rename observed from outside (§4.5) moves it once the
  kernel has matched the move by id, or by inode for a local rename (§4.7). A move matched only by content hash is a
  suggestion.
- **Eligibility** is [Operations §8.3](../spec/pkf-0.17-operations.md): valid UTF-8, no U+0000, at most 2 MiB, not a
  bundle member, a Markdown note, not under `plainkeep/`. Core checks it at `join`, `branch_open` and a `submit` with
  `branch`, and refuses with `live-ineligible` and the reason. Configuration files never become live.
- **Text index units.** The codec reports positions as UTF-8 byte offsets (§4.7's chunks too). Automerge counts text
  positions in a unit fixed per build: the Rust crate's `TextEncoding` is one of Unicode code point, UTF-8 code unit,
  UTF-16 code unit or grapheme cluster; its platform default is UTF-8 code units with the `utf8-indexing` feature,
  UTF-16 code units with `utf16-indexing` (as in the `automerge-wasm` build the JavaScript library uses), and code
  points otherwise ([`types.rs`, `text_value.rs`](https://github.com/automerge/automerge/tree/main/rust/automerge/src)).
  The live service builds with **UTF-8 code-unit indexing** and applies the codec's byte ranges as splices without
  conversion; it declares `index_units: "utf8"` in the `live-session` claim's `limits` and in `describe.live`
  ([Operations §§8.6, 10.5](../spec/pkf-0.17-operations.md)). JavaScript clients splice in UTF-16 code units. That
  both kinds of peer converge on byte-identical text (astral characters, combining marks, CRLF, a BOM) is the first
  live vector of M5 and is `staged` until then (§15).
- **What a live document is not.** It is not part of the logical vault: not an entry, not in a manifest, a tree hash,
  a transfer or a snapshot ([Storage §2](../spec/pkf-0.17-storage.md)). It is engine state in the live store.
  Take-out carries flushed bytes; it carries history only in the opt-in history set (§7.9).

### 7.3 The live service and the live store

**The live service** runs on [`samod`](https://github.com/alexjg/samod), a Rust implementation of automerge-repo
that is wire-compatible with the JavaScript `@automerge/automerge-repo`: its interoperability tests sync JavaScript
clients through a Rust server and the reverse (`samod/tests/js_interop/`). Core uses three of its seams:
- **The acceptor.** The service registers an acceptor for its WebSocket endpoint (`describe.live.sync`) and hands
  each upgraded connection to it together with the **peer id the service authenticated**
  (`AcceptorHandle::accept_axum(socket, Some(authenticated_peer_id))`). Without that argument samod trusts whatever
  peer id the remote claims in its handshake, so Core always passes it: the peer id is derived from the connection's
  principal under §11.3, never from the client.
- **The share policy**, decided per (document, peer) as a stream of decisions, latest wins
  (`RepoBuilder::with_share_policy`). A read-only peer receives the service's changes and its own are ignored; a peer
  whose stream yields no decision is denied. Updates cannot retract changes already accepted or messages already
  queued. Core's policy implements the roles of Operations §8.5 (§11.3). Samod applies a decision to the delivering
  connection, not to the change's author, so a peer allowed to write can deliver changes under any actor id; Operations
  §8.5 also requires refusing a change whose actor is not the one `join` assigned to the connection, and samod's
  documented seams do not show a point where the service can inspect and drop a single incoming change. Until one is
  found, Core enforces roles per connection and checks actors after the fact (§7.8): a change under a foreign actor is
  attributed to `outside:unknown` and raises a `live` attention item. Per-change enforcement is open (§15).
- **The storage trait**: `load(key)`, `load_range(prefix)`, `put(key, data)` and `delete(key)` over keys that are
  lists of strings none of which contains `/`. Samod assumes no ordering between calls and no exclusive access, and
  is designed so that several storage instances mutating one shared store lose no data (`samod/src/storage.rs`).

Beside the WebSocket endpoint the service offers one more transport, the **live side channel**, over HTTPS under the
same authentication (`{sync}/side/…`, §7.10): the live map, known-state registration, and content-addressed objects
(binaries, feature-log segments and checkpoint chunks). It is transport, not a fourth surface (§11.1).

**The live store** is Core's storage adapter plus Core's bookkeeping, in the **same database as the vault** in the
database store, and in `live.sqlite` in device state in the native store (§3.1). Its tables carry the `x_core_` prefix
(§4.7); they are engine state, never `pkf-store/2` tables and never part of the logical vault.

| Table | Holds |
|---|---|
| `x_core_live_chunks` | Samod's storage: `key` (the key's components joined with `/`, primary key) and `data` (bytes). `load_range(p)` selects `key = p OR (key >= p || '/' AND key < p || '0')`, a range scan that is exact because `/` (0x2F) and `0` (0x30) are adjacent and keys compare by byte (`C` collation on PostgreSQL). Each call is its own transaction |
| `x_core_live_docs` | The live map: one row per document with the current path, the document URL, its epoch (§7.9), the session state (§7.4), the path's session term, the session-writer instance, the store state (raw hash and heads, §7.6) and the flush seq |
| `x_core_live_flushes` | Every flush within the flush history window: document, flush seq, base and result raw hashes and heads, receipt id, actors, time. Bases for outside edits and submitted edits, and the input of compaction (§7.9) |
| `x_core_live_known` | Known states ([Capabilities §2.6.2](../spec/pkf-0.17-capabilities.md)) other than flushes: document, kind (`materialised`, `bound-save`, `merged`, `served`), raw hash, heads, the member and path that produced it, time. `served` holds the states the session writer returned to callers, kept at least 10 minutes (Operations §8.6) |
| `x_core_live_locations` | On a live member: per path of its location, the location state `last` and `previous` (kind, raw hash, heads) (§7.10) |
| `x_core_live_actors` | The actor map of Operations §8.11: Automerge actor id → PKF actor, principal, surface, `via`, created (§7.8) |
| `x_core_live_branches` | One row per branch: the branch document URL, the live document, base heads and raw hash, author, the proposal uid, the heads a person reviewed, and its state (§7.7) |
| `x_core_live_epochs` | Former document URLs of a note, each with its successor and the time its grace period ends (§7.9) |
| `x_core_live_map_versions`, `x_core_live_objects` | On a sync server: the published live-map versions by hash, and the index of side-channel objects (hash, size, kind, member, received) (§7.10) |

The live store is durable state (§6.4). Losing it costs the changes made since the last flush (at most about 30 s of
typing, §7.5), open branches and keystroke-level history; never a flushed state, which is in the store.

**Who runs a live service.** The cloud service for every A5 vault (M5); the node, at A4, for its web view and agents
in carrier mode, or as a live member under replication; the editor app, which embeds one for its local-first copy
(M6). The clients:

| Client | Library | Local copy |
|---|---|---|
| The web app (§11) | `@automerge/automerge-repo` with its WebSocket client adapter; `@automerge/automerge-codemirror` binds the CodeMirror 6 editor to `source` | IndexedDB (`IndexedDBStorageAdapter`), so offline edits merge on reconnect instead of returning `contested`. Browser storage is best-effort: the app shows "not yet synced" while changes exist only in the browser. A participant, not a member: it materialises nothing |
| The Obsidian plugin, desktop, under `files_sync: live` (§9) | Its own automerge-repo `Repo` with the WebSocket client adapter to the node or the cloud, and `@automerge/automerge-codemirror` registered as an editor extension ([Hosts §2.5.2](../spec/pkf-0.17-hosts.md)) | IndexedDB in Obsidian's app storage, outside the plugin folder; the device's location state and known states beside it. The device is a live member whose location is the vault folder |
| The editor app (M6) | Samod embedded in the app's engine | `live.sqlite` in device state; a live member |

The adapters named here are the ones automerge-repo's documentation shows
([automerge-repo README](https://github.com/automerge/automerge-repo): `Repo`, `WebSocketClientAdapter`,
`IndexedDBStorageAdapter`, `Repo.find`).

**The sync server can read every document**: it indexes flushed notes, runs agents, verifies known states and
enforces the vault's policy, so live documents are not end-to-end encrypted. Keyhive, Automerge's access-control and
end-to-end-encryption layer, is in alpha; Core watches it and nothing depends on it (§15).

### 7.4 Sessions and the session writer

A session is the period in which a live note's document is open; while it is, the live service is the path's
**session writer** and holds the path's **session term**. The states and transitions are
[Operations §8.4](../spec/pkf-0.17-operations.md)'s: `closed`, `opening`, `open`, `flushing`, `closing`,
`recovering`. Core records the state in `x_core_live_docs` and implements the transitions so:

- **Opening** (a `join`, a `branch_open`, a routed submit, late changes for a dormant document). In one transaction
  the service checks the vault writer term (the database store's head term, or the native lease), raises the path's
  session term in the store's commit record (database) or the lease state (native, under the lease lock), records it
  in `x_core_live_docs` with the session-writer instance, and sets `opening`. It then loads the document, or creates
  it from the store's bytes with one change by `process:plainkeep-live`, and **catches up**: bytes in the store whose
  raw hash is not the store state are an outside edit made while the session was closed, merged by §7.6 before any
  participant sees the document. Then `open`.
- **Joining** (Operations §8.5). The service checks eligibility (§7.2) and the caller's authority, grants the role
  (`watch`, `branch` or `edit`), mints a fresh Automerge actor id for the connection, records it in the actor map
  (§7.8), publishes the share-policy decision for (document, peer) (§11.3), and returns the document, the endpoint,
  the role, the actor id and the heads. A connection silent for 60 s is closed.
- **Routing.** From the commit that raised the session term, the kernel forwards every write of the path (a submit,
  an applier's step, a module's write) to the session writer. A writer that does not know of the session is refused
  at the store with `term-stale` and forwards.
- **Durability.** A change is stored in `x_core_live_chunks` (a samod `put` that has returned) before the service
  acknowledges the request that made it. The session's opening, every applied step with its request id and heads,
  every flush's intent and outcome, and its closing are journaled in the context's journal (§4.4).
- **Closing.** When the last participant leaves and no change follows the last flush's heads, the final flush runs
  (§7.5), the session term is released to the owner with a higher term, and the state is `closed`.
- **Recovering.** A session writer is a live-service instance holding the vault's writer lease (in the cloud, a
  worker; §11.2). If its lease lapses, a successor takes the lease under a higher term and acquires the path's session
  term with a higher term (`recovering`), so the store refuses the old instance's flushes. It loads the document from
  the shared `x_core_live_chunks` (samod tolerates several instances on one store), lets participants reconnect,
  settles an open flush intent from the journal against the store (Operations §8.4, step 3), and returns to `open`.
  Requests held with `session-unavailable` resume with fresh checks.

**Operations edits on an open document** follow Operations §8.6: the session writer finds the base's state (named
heads, the current text, a state it served in the last 10 minutes from `x_core_live_known`, or the last flush),
computes the edit with the codec on that state, turns the change into splices (header entries replaced whole, section
edits as whole lines, character diffs only inside replacements and `replace_range`), applies them in one Automerge
change under the requester's actor with the message `pkf-request:<request_id>` (on a fork at the base's state and
merged, when that state is not current), stores and journals the change, re-reads the text at the change's heads to
verify it, checks overlaps (`merge-overlap`) and the header (`header-merge-invalid`), and returns `applied` with
`flush: "pending"`. Body and whole-document replacements are always `merge-coarse`.

**A plan with a live step** (§4.4). In the database store, the plan's other steps are validated when the live step is
applied and committed in the transaction of the flush that carries it (§7.5, trigger `plan`); if that transaction
fails on another step's check, the session applies the inverse splices of the live step as one more change and the
plan is `contested`. In the native store the plan's steps commit one by one, as always.

**Renames and deletes** of a live path flush first (triggers `rename`, `delete`). A rename moves the live map entry
in the rename's commit and the session term with it; a delete retires the document (Operations §8.2). Late changes to
a retired document become a proposal with reason `live-retired`. A path that merely disappears holds flushes
(`flush-held`, reason `target-missing`) until the note reappears or a person decides.

### 7.5 Flushing

The triggers (`idle` 2 s, `max` 30 s, `leave`, `pin`, `plan`, `rename`, `delete`, `close`) and the procedure are
[Operations §8.7](../spec/pkf-0.17-operations.md)'s; Core reports `describe.live.flush_idle_ms: 2000` and
`flush_max_ms: 30000`. A pin (a transfer, a backup, a take-out, a snapshot export, a history capture or a Git-bridge
pin) waits until every open session in its scope has flushed, and reports `flush-held` for a note whose flushes are
held.

How Core writes a flush of text T at heads H, with N the UTF-8 bytes of T and X the store state's raw hash:
- **Database store**: **one transaction** inserts the `contents` row for N if its hash is new, updates the entry,
  inserts the manifest, advances the head by compare-and-swap presenting the vault writer term and the path's session
  term, re-decodes the note's rows, records the flush receipt in `store_receipts`, inserts the `x_core_live_flushes`
  row and updates `x_core_live_docs`, together with the other steps of any plan waiting on this flush (§7.4). All of
  it commits, or none.
- **Native store**: the intent is journaled in `plans.sqlite` with N's hash, the step is committed through the write
  route (custody under the lease on the node or in the app; §4.4), then the flush and document rows are written in
  `live.sqlite`. Recovery compares the path's raw hash with the journaled hash to learn whether the write landed.
- **After commit**, the service writes `pkf` (§7.2) as one change by `process:plainkeep-live`, and marks
  `flush: "done"` on the receipt of every step whose change H contains. `x_core_live_docs` is authoritative: recovery
  rewrites `pkf` from it when a crash fell between the commit and that change.
- **On `contested`** (the store holds Y ≠ X): merge Y as an outside edit (§7.6) and start again. **On `term-stale`**:
  this instance is no longer the session writer; it stops. A path that is missing holds flushes (`flush-held`,
  `target-missing`); a text with U+0000 holds them (`flush-held`, `nul`). A flush is never refused for validity: a
  merged header that no longer reads is flushed and reported (`header-merge-invalid`).

A crash before the commit publishes nothing; the changes are in the live store and the next flush writes them.

**Under live-document replication** only the applying member flushes (Capabilities §2.6.4): its live service is the
session writer of every path it flushes, acquires each path's session term under its applier term, and writes
`flusher` and `applier_term` into `pkf`. A member that is not the applying member never flushes; it materialises
(§7.10).

### 7.6 Outside edits and known states

**Where Core sees them.** At the store, the session writer sees an outside edit when the kernel catches a change to
the path (§4.5: a carrier delivery, a Git pull or the Git bridge, an independent SQL edit, a folder edit on the node, a
level-1 script), when a flush's precondition fails, or when a session opens. At a live member's location (§7.10), the
member sees one when the folder's bytes differ from the location state. Both use the same procedure; only the base
differs.

**Known states.** A known state is a pair (raw hash, heads) such that the document's text at those heads has that
raw hash ([Capabilities §2.6.2](../spec/pkf-0.17-capabilities.md)). Core keeps them by kind:

| Kind | Where Core finds it |
|---|---|
| `flush` | `x_core_live_flushes` at the flusher; on any member, the history of the document's `pkf` map, which every copy of the document carries |
| `materialised` | The member's `x_core_live_locations` and `x_core_live_known` |
| `bound-save` | The plugin's device state, and the sync server's `x_core_live_known` once registered (§7.10) |
| `merged` | The member's `x_core_live_known`; at the store, the store state after an outside-edit merge (Operations §8.8) |
| `served` | The session writer's `x_core_live_known`, at least 10 minutes (Operations §8.6); never an echo base, only a submit base |

A known state stops being usable when compaction discards the changes its heads name (§7.9). A flush stays usable
across an epoch switch through its raw hash, which the new epoch maps to new heads.

**The procedure**, for new bytes Y at a path with base state K = (h, H) (the store state at the store; the location
state `last` at a member), following [Capabilities §2.6.6](../spec/pkf-0.17-capabilities.md) and
[Operations §8.8](../spec/pkf-0.17-operations.md):
1. **No change**: raw hash of Y is h.
2. **Echo**: Y's raw hash is that of a retained known state of the document of any kind but `served`, from any
   member. Record it as the base (the store state, or the location's `last`); merge nothing. There is no time window:
   an echo is recognised while the state is retained, and a person who restores an older text that equals a retained
   state has written an echo, which the next materialisation or flush overwrites only if the document has moved on.
3. **Not mergeable**: Y is not valid UTF-8, contains U+0000 or exceeds 2 MiB: `outside-edit-unbased`, reason
   `ineligible-bytes` (at the store, Operations §8.3's rule instead: flushes held, document retired, a `live-retired`
   proposal when live changes were pending).
4. **Base gone**: H is no longer retained: `outside-edit-unbased`, reason `base-compacted`.
5. **Stale save** (at a member): `last` was materialised from `previous`, and the diff `last → Y` deletes or replaces
   text that the diff `previous → last` inserted: `outside-edit-unbased`, reason `stale-save`.
6. **Merge**: fork the document at H (`forkAt`); apply the splices for text(H) → Y on the fork in one change under the
   actor mapped to `outside:<source>`; merge the fork. Record Y with the fork's heads as kind `merged` (the store state
   at the store; `last` at a member). Check overlaps and the header. Report `outside-edit-merged` in the next flush
   receipt's outside list. At the store the next flush writes the merged text with precondition Y.

`<source>` is Operations §8.8's: `git`, `sql`, `folder`, `carrier`, `obsidian`, `script`, `store` or `unknown`, with
an optional detail (`outside:carrier.icloud`), chosen by how §4.5 caught the change.

**Unbased edits** are never merged and never dropped. Core keeps Y where it is (a member does not materialise over
it), and opens a **branch proposal** on the live document as the author `outside:<source>`: a branch at the current
heads carrying the splices from the current text to Y (§7.7), or, for reason `ineligible-bytes`, a whole-file
proposal (Operations §6). Once a person merges, merges by hunk or discards it, the member materialises the next
flushed state over Y, because Y is now the base of a known decision.

**Notes that are not live** keep 0.16's rule: at a member, a whole-file `update` to the applying member with the
precondition `last`; at the store, an ordinary change the kernel indexes.

| Other observations | What Core does |
|---|---|
| The note moved (matched by id or local inode, §4.7) | The live map follows it; the session continues at the new path |
| A file reappears at a path the member last materialised as moved or deleted | Judged against the location state it had there, through the live map's rename history: equal bytes are a stray copy and are removed again; other bytes are an edit at the old path, taken in with that state as base and applied at the note's current path (Capabilities §2.6.5) |
| An unavailable placeholder (§4.7) | Not an edit; Core waits for bytes |
| A closed document's path changed | Nothing until the next opening, whose catch-up merges it (§7.4) |

### 7.7 Branches and proposals

An agent never needs the CRDT: it submits Operations requests, and the session applies them. For a larger change,
and always for a caller whose role is `branch`, the work goes on a **branch** ([Operations §8.10](../spec/pkf-0.17-operations.md)),
in the manner of [Patchwork](https://www.inkandswitch.com/patchwork/notebook/): a fork of the live document that
people see as a diff in the editor and merge in whole, by hunk, or not at all.

- **Opening** (`branch_open`). The service creates the branch as a new Automerge document that shares the live
  document's history up to the base state (an automerge-repo clone at those heads, `staged` until M5), records it in
  `x_core_live_branches`, and returns its URL, base heads and base raw hash. A branch is engine state: never flushed,
  never in the vault. Its author has read-write access to it and read access to the live document; everyone with
  `read` on the note can see it.
- **Writing on it.** The author submits Operations edits naming the branch; the session applies them to the branch
  document as splices, exactly as on the live document (§7.4).
- **A branch is how a proposal is carried on a live note.** On `branch_propose`, Core writes the proposal file under
  `plainkeep/proposals/` (Operations §6.3), once, with no-replace. Its `branch` member records the document, the
  branch, the path, the base heads and raw hash, the heads bound for review, their text and the **hunks** (ids `h-`
  plus 16 base32 characters; applying all of them to the base text gives the text exactly); its `batch` holds the
  branch's changes as ordinary steps from the base raw hash. So the file is meaningful everywhere: on a live host it is merged as a branch; at A0, after a take-out, or on a host without live
  documents it is an ordinary proposal. Outside edits that cannot be merged become branch proposals the same way
  (§7.6).
- **Review.** The editor forks the live document at its current heads, merges the branch at the reviewed heads into
  the fork, and shows the diff as hunks. A branch proposal does not go stale when the note changes.
- **Merge in whole**: the branch at the reviewed heads is merged into the live document. **Merge by hunk**: the
  accepted hunks are applied as splices by a fresh actor mapped to the accepting person, with `via` the branch's
  author. **Discard**: nothing changes. In each case the applying member writes the outcome record (Operations §6),
  listing accepted and rejected hunks, and the overlap check runs. After any hunk has been merged, the rest can only
  be merged by hunk: a whole merge would insert the merged hunks' text a second time. Changes on the branch after the
  bound heads are left out and reported `branch-moved`; a branch or document that no longer exists makes a hunk
  acceptance `branch-unknown`, and the record's steps are applied as an ordinary proposal instead. `branch_discard`
  ends a branch its author no longer wants.
- **Consent is bound to the reviewed heads.** Changes the author made after those heads are not merged and need a
  new review (§4.6's consent binding, with heads in place of preimages).
- A branch blocks an epoch switch of its document (§7.9). After a terminal outcome it is kept for the retention
  period, then deleted.

### 7.8 Actors, receipts and attribution

**The actor map** ([Operations §8.11](../spec/pkf-0.17-operations.md)) is `x_core_live_actors`: each Automerge actor
id that changes a live document or a branch maps to exactly one PKF actor
([Files §14](../spec/pkf-0.17-files.md)), with the principal, the surface and `via`. Participants use the actor id
`join` assigned to their connection; the session writer mints one per PKF actor and instance for submitted edits, one
per source and instance for outside edits, a fresh one per hunk merge, and uses `process:plainkeep-live` for document
creation and `pkf` writes. Two writers never share an actor id.

Because samod's permissions apply to the delivering connection (§7.3), Core checks after the fact: a change whose
actor the map does not know, or that arrives on a connection other than the one its actor was assigned to, is
attributed to `outside:unknown` and raises a `live` attention item (§4.8). Attribution is a record, not proof, like
every PKF actor; proving authorship needs signed changes, which Keyhive may bring (§15).

**The flush receipt** (Operations §6.7) is a canonical record (Appendix C) in the store's receipts: path, document,
flush seq, base and result raw hashes and heads, the session term, the request ids and branch merges it carries, the
outside edits it contains, and **`actors`**: every PKF actor whose changes lie between the previous flush's heads and
its own, ordered by actor string (the changes are those the document holds beyond the previous
heads, which the Rust crate returns from `get_changes` given those heads). The Git bridge writes one `PKF-Actor`
trailer per listed actor that is not `outside:…` and one `PKF-Request` trailer per listed request id (§6.6); history treats a flush receipt as
one link of a receipt chain (§8.3). The head the flush publishes names the single actor when there is one and none
when there are several; the receipt is the full record.

### 7.9 History, retention and compaction

Keystroke-level history is engine state ([Operations §8.11](../spec/pkf-0.17-operations.md),
[Storage §§8–9](../spec/pkf-0.17-storage.md)). Core's defaults, all vault settings and all `staged`: **retention** of
keystroke-level history 30 days; a **flush history window** of 90 days; an epoch **grace period** of 30 days.

Automerge keeps every change, and automerge-repo's own compaction only rewrites storage: it saves the whole document
as one snapshot and deletes the chunks it replaces, and a load still reconstructs the full history
(`StorageSubsystem.ts` in [automerge-repo](https://github.com/automerge/automerge-repo)). So Core compacts by starting
a new **epoch**, a new document for the note:
1. **When**: the session is `closed`, no branch or pending branch proposal is based on the document, no request's
   flush is pending, its oldest change is older than the retention period, and its last flush equals the store's
   bytes.
2. **Build** a new document whose changes replay the flushes within the flush history window, one change per flush,
   each the splices from the previous flush's text, by `process:plainkeep-live`; the flush receipts keep the real
   actors. Record, per replayed flush, its raw hash with its new heads, so every retained flush stays a usable base
   (Capabilities §2.6.11) and the last flush always does. `materialised`, `bound-save` and `merged` states that equal
   no replayed flush stop being bases (`base-compacted`).
3. **Switch** in one transaction: the live map points the path at the new document, the old URL goes to
   `x_core_live_epochs` with its grace period, and a new live-map version announces the epoch (§7.10).
4. **During the grace period** a member or client that opens the old URL is told the new one. Changes that arrive on
   the old document beyond its final heads (a member that edited offline) are merged into the new document three
   ways like an outside edit, with the old epoch's last flush as base, under the changes' own mapped actors; if that
   base is gone they arrive as a branch proposal built from the member's last flushed state. A member's unsynced
   changes are never discarded.
5. **After the grace period** the old document's chunks are deleted.

**Take-out and history.** Take-out exports flushed bytes. If the person asks, it also exports each document's current
epoch and each open branch as an `.automerge` file (Automerge's saved form, readable by any Automerge tool) in the
opt-in history set ([Storage §9](../spec/pkf-0.17-storage.md)), never inside the vault's tree.

### 7.10 Live-document replication between members (experimental)

Under `files_sync: live` ([Capabilities §2.6](../spec/pkf-0.17-capabilities.md), claim `live-replication`,
experimental until its evidence of §2.6.13 holds), live members keep copies of the vault's live documents, sync them
with the automerge-repo protocol through a sync server (a node or the cloud), and materialise one **location** each.
Capabilities is normative; this is how Core carries it out.

**Members.** A live member's record carries `live: true`, and `live_service: true` when it runs a live service and can
hold the applying role. The applying member is the only flusher (§7.5); on handoff it flushes every open document,
stops, and names its **flush frontier** (per document, the heads and raw hash of its last flush) in the `role`
operation. Members refuse a flush record outside the frontier or from another member (`flush-unauthorised`); when two
records conflict in `pkf`, the higher term wins. A lost applying member stops flushing until a successor is promoted;
editing continues everywhere.

**Materialising a location** (Capabilities §2.6.5). For each published head received, in head order, and each entry
that differs from the location: skip a path a host editor holds bound (§9); if the path's bytes differ from `last`,
take them in first (§7.6); get the bytes (a live note's text at the flushed heads when the member holds those changes,
otherwise by raw hash through the side channel), verify the raw hash, and write through the member's checked route
(the bridge when Obsidian has the folder open) with `last` as precondition, no-replace for a new path; record the
state as `materialised`. A member never writes an unflushed state. After each head, when nothing is pending or bound,
it compares the location's tree hash with the head's and reports the result in `status`.

**The live side channel** (`{sync}/side/`, HTTPS, the same authentication as the WebSocket endpoint; all bodies
canonical JSON, Appendix C, except object bytes; `staged` until M5):

| Request | Body and rules |
|---|---|
| `GET map/head` | `{"live_map": 1, "seq": n, "hash": "sha256:…"}`: the newest map version |
| `GET map/sha256/<hex>` | A **live-map version** (below) |
| `POST known` | A **known-state batch** (below); the answer lists each state as `accepted` or `refused` with a reason |
| `GET known/<document>?raw_hash=sha256:…` | The retained known states of the document with that raw hash, from any member |
| `GET objects/sha256/<hex>`, `PUT objects/sha256/<hex>` | Content-addressed bytes: binaries and non-live entries, feature-log segments and checkpoint chunks. A `PUT` is accepted only if the body's SHA-256 is `<hex>`; a second `PUT` of the same hash is a no-op |
| `GET log/<member-id>` | `{"log_index": 1, "member": "<id>", "segments": [{"name", "hash", "size"}], "checkpoints": [{"manifest", "hash"}]}` |
| `POST log/<member-id>` | Announces a segment or checkpoint chunk already `PUT` by hash: `{"name": "<counter-start>-<counter-end>-<hash8>.pkj", "hash", "size"}`. Accepted only from the author's own connection and only when the object's trailer and name hash verify (`segment-invalid` otherwise) |

A **live-map version** is published by the flusher and chained by hash:

```json
{"live_map": 1, "vault": "v-8b2e…", "seq": 1042, "prev": "sha256:…", "flusher": "m-3f9c2a",
 "applier_term": 7, "head_seq": 5531, "full": false,
 "set":     [{"path": "Projects/Roof.md", "document": "automerge:2pWq…", "epoch": 2}],
 "moved":   [{"document": "automerge:2pWq…", "from": "Roof.md", "to": "Projects/Roof.md"}],
 "retired": [{"document": "automerge:9xYz…", "path": "Old.md", "reason": "deleted"}],
 "epochs":  [{"from": "automerge:7aBc…", "to": "automerge:2pWq…", "grace_until": "2027-01-09T00:00:00Z"}],
 "provisional": [{"document": "automerge:4KcN…", "create_request": "req-…", "outcome": "bound"}]}
```

- A version carries the changes since `prev`; every 1,000 versions, or when the deltas since the last full version
  exceed 8 MiB, the flusher publishes a version with `"full": true` and every current entry in `set`. A member
  starts from the newest full version and applies deltas in `seq` order; `head_seq` names the store head the version
  reflects, so a member applies a version only with that head. Members accept versions only from the applying member
  of `applier_term`, under the same frontier rule as flush records.
- The `moved` history, kept with the versions for the retention period, is how a member judges a file that reappears
  at an old path (§7.6). `provisional` records how a member's offline-created document was settled: `bound` (it became
  the note's document) or `duplicate` (`live-document-duplicate`: its text was offered as a branch proposal on the
  bound document).

A **known-state batch** registers a member's `bound-save`, `materialised` and `merged` states together with its
changes:

```json
{"known_states": 1, "member": "m-71d0e4", "states": [
  {"document": "automerge:2pWq…", "path": "Projects/Roof.md", "kind": "bound-save",
   "raw_hash": "sha256:5d1e…", "heads": ["c41f…", "0b8e…"], "at": "2026-12-10T09:14:03Z"}]}
```

The member sends a batch only after the automerge-repo sync has delivered every change its heads name (the sync
server has them when its document's heads include them). The server checks each state by computing the text at the
heads and its raw hash, which it can do because it reads documents (§7.3); a mismatch, or heads it does not hold yet,
is `refused` and resent after the next sync. Accepted states go to `x_core_live_known` and are served to every member
that asks about those bytes. An offline member keeps its batch and sends it on reconnect; until then only it knows
those states.

**Feature-log segments by hash.** Under live replication the feature log (Capabilities §2.4) travels through the side
channel: the author `PUT`s each segment and checkpoint chunk by hash and announces it; other members list the author's
log, fetch by hash, verify the trailer, the name hash and the previous-segment hash, and apply operations once by uid.
The sync server stores the objects in the bucket at A5 (`objects/sha256/<hex>`, indexed as log objects in
`x_core_live_objects`, never as entries of a manifest) or in its device state at A4. Custody and pruning are the same
as in carrier mode: the sync server, a durable active member, can take custody of a checkpoint; a segment's write state
`received` is the server's accepted announcement. A member that also keeps the files under `plainkeep/log/` for a
carrier group writes them beside its location; they are not entries of the store's head under live replication, so the
materialisation check leaves `plainkeep/log/` out (§15).

**Carrier groups.** A location may share a carrier group with copies that are not live members (a phone without the
plugin, a Git clone): their saves are outside edits at the location. **Two locations in one carrier group** are
`carrier-overlap` (error, hold): a member detects it when its location receives a `bound-save` or `merged` state that
another member registered at the same path (the `GET known` answer names the member), or when two member records
declare the same carrier group; outside-edit intake from both locations holds while echoes are still recognised, and
live editing and flushing continue until a person removes the overlap. The Git bridge's remote counts as a carrier
group (§6.6).

**Offline and never-seen documents** follow Capabilities §§2.6.7–2.6.8: an offline member keeps editing its copies,
takes outside edits in against its own copy, and keeps structural requests (creates, renames, deletes, edits of notes
that are not live) as level-2 submissions with their idempotency keys for reconnect. A member that has not fetched a
note's document edits the file as a plain file (`live-document-unavailable`) and takes its edits in once the
document arrives. A member creating a note offline may make a **provisional document**; its `create` names it, and the
flusher settles it in the next map version.

**Entry conditions** before replication leaves experimental are Capabilities §2.6.13's ten items, each a fixture in
`vectors/capabilities/live-replication/` (§13). Turning it on is an explicit change of `files_sync` with a preview,
never a side effect of adding a node, the app or the cloud.

## 8. Transfer, backups and history

Tables and transitions are gone: there is no `vault.sqlite` of authoritative rows, no guard function, no
`pk_inbox`, no `tables/2` verification and no cohort transitions. What r15 used them for is now a transfer between
storage forms ([Storage §§7–8](../spec/pkf-0.17-storage.md)), and dense data waits for the `records` capability.
Every transfer, backup, snapshot and history capture starts by **flushing every open live session** in its scope
(§7.5): nothing in this section ever reads a live document's unflushed state.

### 8.1 Transfer, import, export and take-out

A **transfer** moves a whole vault between two encodings (folder ⇄ database, folder ⇄ folder, database ⇄ database,
or to an archive) so that the destination's tree hash equals the source's ([Storage §7](../spec/pkf-0.17-storage.md)).
Storage defines what survives, what may differ and what is refused ([Storage §8](../spec/pkf-0.17-storage.md)). Core
carries it out with a **transfer journal** in device state, so every step can be resumed after a crash:

1. **Pin the source.** Flush open live sessions first. In the folder form, pin after the index has caught up, as for
   a backup (§8.2), recording the raw hash of every entry and the `pkf-tree/2` manifest. In the database form, the
   pin is the current head's manifest. Retention cannot release anything the pin reaches.
2. **Preflight.** Compute the refusal list before copying anything: symbolic links, special files, unrepresentable
   names, unhydrated placeholders, case collisions on a case-insensitive destination, missing bytes (a `contents`
   row or bucket object a manifest names but the store lacks), and `external-unavailable` references. Each is a
   precise diagnostic; nothing is approximated. A transfer with refusals can proceed only as a partial transfer the
   person accepts with the list in hand, and the result is labelled incomplete.
3. **Verify every entry's bytes** as they are read: they hash to the manifest's raw hash. Declared external roots
   (§6.8) are captured like any other entry and their portable names recorded.
4. **Stage into a fresh destination**: a new folder (created with no-replace), or a new database schema and bucket
   prefix whose head no reader follows yet. Into a database destination each entry goes where Storage puts it: the
   bytes of a note or configuration file of at most 8 MiB into `contents`, every other file into the bucket
   ([Storage §5](../spec/pkf-0.17-storage.md)). Nothing is staged into a destination that already holds a vault.
5. **Verify the full inventory** at the destination: every path, kind and raw hash; the tree hash equals the
   source's, or, where the destination cannot record modes, is reported `unverifiable` with the reason, never
   recomputed with invented modes ([Storage §3](../spec/pkf-0.17-storage.md)). No id is minted anywhere.
6. **Switch write authority with fencing.** The destination's head (or the folder's owner registration) is set under
   a new term; the source gets a fence record and its store refuses every swap under the old term. A folder source
   cannot be fenced against an editor (a disconnected Mac, Obsidian left open): its later edits are detected at
   acceptance by comparing the source with its pin, and offered as `source-changed` proposals against the
   destination, never dropped. Live documents do not move with a transfer: sessions on the source are closed before
   the switch, and the destination's live service creates documents afresh at the next join.
7. **Keep the source until accepted.** The person (or, for a scheduled backup-style transfer, the policy they set)
   accepts the destination; only then can the source be released, and never automatically deleted.

**Import** (A0–A4 → A5) is a transfer from a folder, a Git repository or an archive into a database store. The
preview shows the refusal list, the size, how much goes into the database and how much into the bucket, the declared
roots and what the service will and will not carry (`.plainkeep/` device state never; dot-folders such as
`.obsidian/` only as the opt-in host-state set Storage defines). **Export** and **take-out** (A5 → A0) are transfers
from the database store to a folder, a Git repository or an archive (the folder plus its `pkf-tree/2` manifest),
verified against the tree hash. Take-out may be served from a bucket snapshot of the pinned head (§4.2) without
reading the database. It exports flushed bytes; it adds live documents' history only as the opt-in history set, on
request (§7.9). Take-out is available to every organisation at any time without a support request, and the archive
can be verified with the kit's `pkf` script alone, so it does not depend on the service once it is in hand. Take-out
carries actors, never access control.

**The independence test** ([Storage §6](../spec/pkf-0.17-storage.md)) is an acceptance test of Core, run at M1 and in
production at M3. With Core stopped, an independent program with no plainkeep code edits the folder form, and,
with SQL access (and bucket access for binaries), reads every entry of the database form and publishes an edit with
Storage's single-transaction procedure: insert the new `contents` row, update `entries`, insert the manifest, advance
the head by compare-and-swap. Restarting Core picks up both edits through §4.5 without loss, re-decodes every path
whose decoded rows are older than its bytes, and its decoded rows then equal a rebuild. A variant runs the SQL edit
while a session on that note is open in a second Core instance that is not stopped, and passes when the edit arrives
as `outside-edit-merged` (§7.6).

### 8.2 Backups

A backup is a pinned, verified read ([Storage §9](../spec/pkf-0.17-storage.md)): it changes nothing shared.
1. **Pin** after the engine has caught up (its queue of observed changes drained) and every open live session in
   scope has flushed, recording the index's raw hash of every file and the feature-log frontier. Log pruning,
   custody release and retention wait while the pin exists.
2. **Capture** every file, then verify each capture **against the pinned raw hash**, not against the file's size and
   timestamps: an in-place edit that kept the size and restored the modification time passed 0.7's checks, and so did
   an append. Captures are content-addressed, so a retry reuses every capture whose hash the new pin still names and
   re-reads only what drifted. Clones (`clonefile` on APFS) make capture of large files instant; they are not a
   snapshot of the whole set.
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

**The database form is backed up as a database** ([Storage §9](../spec/pkf-0.17-storage.md) requires it). Because
the database is the source of truth for the note bytes, the inventory and the head, a copy of the bucket alone is not
a backup of a database store. A backup of a database store is:
- a **consistent copy of the whole vault database**, taken in one transaction snapshot (on PostgreSQL a logical dump
  of the vault's schema; on SQLite the online backup of the file), which includes the engine's journal, receipts
  (`store_receipts` among them) and live tables beside `pkf-store/2`;
- the **bucket objects** the pinned manifests reach, copied by hash and verified;
- and a **verification**: the copy is restored into a fresh database, its head's tree hash is recomputed from
  `contents` and the copied objects, and it must equal the pinned head's.

A bucket snapshot (§4.2) is the vault's self-describing copy for take-out and for an independent reader; it carries no
receipts, journal or live tables, so it complements the database backup and never replaces it.

**Device state is backed up separately**, because the vault does not hold it: the plan journal, receipts, drafts,
unfinished custody, transfer journals, connector cursors and the live store (§6.4). **The applying member has its own
verified backup** of this state, on its own schedule: a node's backup of the vault cannot reconstruct a receipt the
Mac had not yet published. Without it the recommended topology does not qualify (§11.2, step 5). A restore of device
state never reopens it in place: it is imported as evidence, and the member rejoins as new and asks peers for the
outcomes it recorded before it applies anything. A restored live store is not reopened either: its unflushed changes
are offered as drafts, and its documents start new epochs (§7.9).

### 8.3 History

Git history of a vault is separate from Git as a carrier ([Storage §9](../spec/pkf-0.17-storage.md)). With a carrier
other than Git, the node keeps the vault's history; with the database store, the service keeps the head chain and can
export it, and the `git-bridge` module (§6.6) can push it. The history writer:
- keeps its Git directory **outside the carried folder**; a `.git` folder inside a folder that iCloud or a sync
  service carries is not supported;
- **only records**: it never checks out, resets, pulls into or merges into the carried folder. Restoring content
  from history is a plan that writes the chosen bytes through the write route. Membership, the log and device state
  are restored by the backup protocol (§8.2), never from history;
- commits from a **pinned capture** (§8.2's pin, capture and verify steps), building the Git tree from verified
  captures with a temporary index outside the carried folder, never by staging the live folder, so a carrier write
  between two files cannot produce a commit that mixes two states. The pin flushes open live sessions first, so
  **history holds flushed states only**;
- **records local observations**: the message says "observed on <member> at <pin>". A file the complete scan finds
  missing is removed from the next tree. An unavailable file that history already holds keeps its previous blob,
  listed in the message as carried forward with the commit it came from; one that history never held is absent and
  listed as unavailable. Unavailable files never make a commit fail; this is where history differs from a backup;
- **attributes only an unambiguous receipt chain.** Observed carrier changes are committed first, without a run
  trailer. Then each finished run's changes get `PKF-Run` and `PKF-Actor` trailers, but only where a
  chain runs from the prior bytes through each receipt (target, base raw hash, result raw hash) to the captured bytes,
  with the run finished inside the capture interval. A flush receipt (§7.8) is a link like any other; a commit whose
  change is carried by flushes gets one `PKF-Actor` trailer for each actor those flush receipts list. If two runs
  touched one path before a capture, or anything else breaks the chain, the change is recorded as observed. Only the
  last commit of such a sequence represents the pin;
- commits at most every few minutes and at the end of each agent run, and never while a plan is partial;
- respects `ignore` globs and never commits device state.

**Pushing history is a transmission.** The person configures and approves the remote once. Before each push the
writer checks every commit and blob the remote would receive, earlier versions and feature-log payloads included,
against the egress policy (§5), and refuses the push with the path and commit if any is withheld. The approval is
bound to the exact ref update it covers. History is not a backup: the backup also captures the log frontier, the
applying member's receipts and recoverable device state (§8.2).

## 9. The Obsidian host and plugin

**The plugin is a bridge.** It hooks nothing, renames nothing and post-processes nothing: Obsidian names, creates,
renames and links notes as it always does, and plainkeep observes the results. The plugin does three things, and a
fourth when the vault is connected to a live service:
1. **it is the write owner** (§4.6) of every note no view has bound to a live document: every change the engine, an
   agent or the scheduler wants is applied through the safe write route, or becomes a proposal;
2. **it shows what only the engine knows**: the attention queue and proposals, diagnostics (*Check vault*:
   non-portable names, collisions, same-name pairs, contested ids, disputed headers, broken typed relations, `.base`
   links a rename left behind);
3. **it offers commands**: *New record* (type and title; the type's template, folder, name and id rule), *Check
   vault*, *Activate features*, and the engine's actions on the current note (cite, retype, run a module);
4. **it joins live sessions** (below) when the vault uses live-document replication and the person turned it on: it
   binds Obsidian's editor to a note's live document, so the person co-edits with others and with agents, and it
   writes the local file only from flushed states.

**One desktop bridge path in M1.** So that the first agent edit runs while the person is actually editing, M1 ships
a minimal desktop plugin: it registers as the owner and carries out the safe write route for single-file `update`
requests (rebaseable narrow edits and body replacements) with the precondition checked inside `Vault.process`;
everything else (renames, creates, bundle writes) becomes a proposal. Its exit test is live two-pane typing during an
agent submission (§14). The full plugin follows in M2.

The plugin tests each combination of app version, installer version and platform before it
enables the corresponding host write. Browsing, validation and export still work outside those
combinations. Earlier fixtures exercised Obsidian 1.14.4 and 1.15.1 on macOS with installer 1.14.4.
The iPhone 1.15.1 fixture measured file publication. See Page 27 for round-seven evidence; the format-level
observations are recorded in the Obsidian host profile ([Hosts §2](../spec/pkf-0.17-hosts.md)).

| Situation | Rule | Evidence |
|---|---|---|
| A note is open, possibly with unsaved text, or in a second pane | The safe write route (§4.6): save every open view, then check target, exact bytes (or the narrow edit's precondition) and available instance inside a single host transaction. A changed exact base is a refusal or proposal with the draft. The native engine never writes an open note directly | Obsidian's plain route moved unsaved typing into another paragraph 10 of 10; the r11 route refused 20 overlapping edits and applied 20 other edits with the old precondition on 1.15.1; 0.9: 30 of 30 garbled, 40 of 40 refused, 40 of 40 applied (1.14) |
| A new note (Cmd+N, a click on a link to a page not yet written, the quick switcher, a template, a daily note) | **Nothing.** It is a note, named and placed by Obsidian (Files §13.2). The plugin never intercepts a click and never renames | `proto/review6/bridge/`: `Kitchen plan.md` created by the click and left as is; 0.10's link-click hook (10 of 10) and arrival rule are gone |
| A rename made in Obsidian | Obsidian owns the inbound writes with *Automatically update internal links* on. The plugin observes and waits until the new path appears in `resolvedLinks` and no file has been written for 600 ms (Canvas saves about 500 ms after a rename), then proposes repairs for references Obsidian leaves, including `.base` files | 12 of 12 renames; every `.base` left behind |
| A rename plainkeep makes (a command, an agent) | With link updates on, through `FileManager.renameFile`, so the result is Obsidian's own (Files §13.5), then the same verification. With link updates off, Obsidian would stop at its *Update links?* dialog and queue every later rename behind it, so the rename is a **proposal** | `renameFile` updated every link form in 4–19 ms; with updates off it did not return while the dialog waited (4+ minutes) (`proto/review5/obsidian-linkfirst/`) |
| Properties, Bases cells, Linter, Templater, DataviewJS, another sync plugin rewrite a file | External writers. A same-content-hash header can have different bytes. Keep those bytes and invalidate any earlier raw-hash precondition. A removed or duplicated `id`, a coerced value, a moved anchor or a changed sealed section keeps the incoming bytes and raises a diagnostic naming the writer's rule; **an id changed under a known note** (a Templater template carrying an id) becomes `id-contested` and a proposal to restore it. DataviewJS and Templater scripts are host code outside any module sandbox (W5, W7). Obsidian's `processFrontMatter` turns flow lists into block lists and can drop comments even on a no-op, so the bridge's narrow writes do not use it ([Hosts §2](../spec/pkf-0.17-hosts.md)) | Properties and Bases changed only the edited value, 7 of 7; Templater replaced an id and was caught; Dataview wrote nothing |
| Canvas, Excalidraw, Bases | Canvas is a whole-document value: **opening one rewrites its bytes**, moving a node reorders it, unknown keys survive. It stays an asset with an optional JSON reader ([Files §10](../spec/pkf-0.17-files.md)). An Excalidraw rename is complete when the scene reopens with the new link. `.base` files are the host's; Query level 1 compiles to a Bases filter but plainkeep does not evaluate the Bases dialect | Excalidraw 5 of 5 |
| The phone suspends | `visibilitychange: hidden` (it fires after blur; `pagehide` and `freeze` never fire on iOS) starts writing pending proposals at once; the save status shown is the awaited one; unsaved drafts are shown explicitly (W17) | An 8 MB segment was done 199 ms after hidden |
| The plugin is disabled, re-enabled, uninstalled; Obsidian updates | On unload, listeners, intervals, workers, commands and explorer styling are removed. **Proposals, drafts and recovery state live outside the plugin folder**: proposals under `plainkeep/proposals/`, drafts and recovery state in device state (W9). A new Obsidian version is untrusted until the capability tests pass. While the plugin is off and Obsidian is open or ownership is uncertain, writes become proposals (§4.6) | Five earlier lifecycle cycles. Round seven disabled a loaded bridge in the isolated app. The stale listener refused and the file's SHA-256 stayed unchanged |
| `plainkeep/` is hidden | A reversible, CSS-only preference with a reveal command; Excluded files only with consent: search and the graph drop the folder, the switcher demotes it, link suggestions and resolution are unchanged (W10) | Verified both ways |
| Settings | The plugin recommends *Automatically update internal links: on*, the link form the manifest declares (wikilinks by default, Markdown links for `links: markdown`), shortest links, and the Templates and Daily notes configuration ([Hosts §2](../spec/pkf-0.17-hosts.md)); it changes none without consent, and shows which differ | — |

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

**Live join** (M5–M6, desktop first; [Hosts §2.5](../spec/pkf-0.17-hosts.md) is normative, and every rule that
depends on Obsidian's behaviour is `staged` until its fixtures of Hosts §2.5.9 run).

**When.** Only under `files_sync: live` (§7.10), with the vault connected to a node or the cloud that runs a live
service, on a desktop, after the person turned on *Join live sessions* for this device with a preview (it names the
server, what it reads, and that it reads the documents, §7.3), and when the folder shares no carrier group with
another location. The device then becomes a **live member** whose location is the folder Obsidian opens; its member
record says `live: true`. In carrier mode the plugin never joins: the node's sessions see this Obsidian's saves,
delivered by the carrier, as outside edits (§7.1).

**What the plugin runs.** Its own automerge-repo `Repo` with the WebSocket client adapter to the sync server and an
IndexedDB storage adapter for the device's copies (in Obsidian's app storage, outside the plugin folder), the
editor binding `automergeSyncPlugin({handle, path: ["source"]})` from `@automerge/automerge-codemirror`, registered
with `Plugin.registerEditorExtension` (Hosts §2.5.2), and the member's work of §7.10: the location state, known
states, materialisation and outside-edit intake, with the codec in WebAssembly for header checks. The native engine
is not needed for the join; when it runs on the same machine it is a separate member only if it has its own location.

| Moment | What the plugin does |
|---|---|
| A view opens a note | Looks the path up in the live map; checks it can bind: the text holds no CR and does not start with U+FEFF (CodeMirror 6 joins lines with LF), the app version, installer and platform have measured rows (`host-unmeasured` otherwise), and the principal holds `apply` (with `propose` the view stays unbound and each save becomes a branch proposal; with `read` it is read-only). Otherwise the view stays unbound with `live-bind-unsupported` and its saves are outside edits. It gets the document with `Repo.find` (`live-document-unavailable` if it cannot), takes the file in first if it differs from the location state (§7.6), aligns the view with one editor transaction marked remote, then attaches the binding |
| Editing | Every editor transaction (typing, editor commands, Templates or Templater inserting at the cursor, Linter on the editor, Properties editing the open view) becomes an Automerge change by the device's actor, the person. Remote changes, agents' edits and merged outside edits arrive as editor changes |
| Obsidian saves a bound view | A **bound save**. The plugin keeps the view's last 64 editor states with their heads; on Obsidian's `modify` event it hashes the file, and bytes equal to one of those states become the location state (kind `bound-save`) and are registered with the sync server in a known-state batch after the next sync (§7.10), so any member that later receives the same bytes recognises an echo. A bound save is never a flush. Bytes equal to none of them mean another writer wrote the file (next row) |
| Another writer writes the file of a bound view (`Vault.modify`, `Vault.process`, `processFrontMatter`, a Bases cell, the rename link updater, another sync plugin) | The plugin **unbinds** the view (`live-bind-unsupported`, reason `file-written`), takes the write in as an outside edit (§7.6: an echo, a merge, or an unbased branch proposal), and binds again by the first row. Until a fixture shows that Obsidian's reload of a changed file can be told apart from typing, this is the rule |
| A flush arrives for a note no view has bound | Materialised (§7.10): one `Vault.process` whose callback checks that the file still has the location state's bytes, then writes the flushed bytes. If they differ, the file is first taken in as an outside edit |
| A binding ends (the view closes or changes file, the role changes, the person leaves live sessions) | The plugin waits for a flush whose heads include the view's last heads, then writes it with the last bound save as precondition. Offline, the file keeps its last bound save until the flush arrives |
| Renames, creates and deletes in Obsidian | Requests to the applying member: a rename with the observed path pair after Obsidian's link updates settle; a create with its bytes; a delete only when Obsidian's delete command was used. A missing file is absence |
| Obsidian Sync or another carrier on the folder | Allowed only if no other joined device shares that carrier group; a second joined device is refused with `carrier-overlap` and shown the two ways out. Saves the carrier delivers from non-member copies (the phone) are outside edits |
| An agent's branch on this note | Shown as a proposal in the attention view; merging it needs a live editor that shows the branch's diff (the web app at M5). Showing branches inside Obsidian is open (§15) |
| The plugin is disabled, updated or Obsidian quits | Bindings end; unsynced changes stay in IndexedDB and sync at the next start; edits made meanwhile without a binding are outside edits. If the IndexedDB copies are lost, the file's last bound save reaches the document as an outside edit or, with no known base, a branch proposal |

The plugin never writes an unflushed text itself, never writes a document id or CRDT data into a file, and hooks no
Obsidian action: the binding is an editor extension registered through the public API.

**Mobile** joins later (Hosts §2.5.8): the mobile app has no flush, is suspended without notice, and its IndexedDB is
not relied on to survive, so live join on a phone is `staged`. Until then a phone is a non-member copy in the carrier
group of one joined desktop, whose saves are outside edits there, or uses the bridge in a vault in carrier mode.

**On a phone**: the plugin reads through Obsidian's own file list and an in-memory, read-only SQLite index (WebAssembly,
inlined in the plugin) built from the files' bytes. **The index image has a budget**, checked before it is built:
about 2.5–3.5 KB per record with FTS5 (about 100 MB for 30,000 records), 35 MB without; above the budget the phone
searches without FTS5 (W18). SQLite with FTS5 loads on the phone from a copy shipped with the plugin (W19). Single
Markdown edits go through `Vault.process` with the narrow edit's precondition; plans with dependent steps become
proposal files written aside (§4.2); a save is shown as *written* or *received*, never *durable*; nothing relies on
IndexedDB or OPFS surviving.

Human input methods during a host transaction, other sync plugins as competing writers,
Windows and Linux desktops, Android, the phone bridge, and the live join's editor binding remain acceptance tests. The owner phone
script is recorded on [Page 27](../pages/27-review-response.md).

## 10. Cross-cutting engineering

| Concern | Decision |
|---|---|
| Configuration | Shared, in `plainkeep/` (only once a feature is enabled): the manifest, type notes, module requests, members, proposals, mirrors ([Files §3](../spec/pkf-0.17-files.md)). Device-only: grants, providers, credential references, and the revocation memory, which lives outside the vault. In the cloud, the device-only part is the organisation's service policy |
| Persistence | Device state placement is Core's choice, explained at the first write (§3.1); never on FAT32 or exFAT; never a database in a replicated folder. Whether a folder is replicated is asked of the system. In the database form, the vault's database holds the vault, the engine's journal and the live store, and is backed up as a database (§8.2) |
| Errors | A **refusal** (a rule was broken), a **failure** (something broke), and **contested**, **held**, **partial** or **unknown** outcomes (kept and reported) are never mixed; every surface returns them in the Operations result envelope with registered diagnostic codes ([Suite §3.3](../spec/pkf-0.17.md)) |
| Observability | Vault changes go to the journal, one human line per agent run. Machine detail goes to device-local JSONL run logs with rotation, which withhold private text when they are written (0 of 112 private texts reached disk in the test) |
| Security | Requests in the vault, grants on each device (or in the service policy) checked at dispatch, scope applied before traversal, remote instances see only what egress allows, kernel-assigned provenance, effects fenced by term, publish and push from a pinned snapshot, credentials outside the vault. The live sync server authenticates every peer itself and passes the authenticated peer id to samod; access to a live document is the share policy derived from the same scope (§§7.3, 11.3); the server can read live documents (no end-to-end encryption, §15) |
| Testing | The PKF kit's vectors and runner, and Core's claim document; differential corpora; crash tests on four file systems, interrupted database commits and interrupted flushes; carrier histories; live convergence across JavaScript and Rust peers; round trips in both directions and the independence test; the Obsidian oracle; extraction fixtures (§13) |

## 11. Hosts

Each host embeds the same engine, so search, links and write checks behave identically everywhere. Apps are hosts,
not forks.

| Host | Level | Supplies | Notes |
|---|---|---|---|
| CLI (`plainkeep`) and its terminal UI | A2 | Native store with custody, watcher and queue, `flock`, rusqlite, holder evidence | Every module available. Today's verbs keep their names and call the engine (below) |
| MCP server | A2, A4, A5 | Through the CLI or a binding; submits to the write owner when one is registered (§4.6). Local over stdio; on a node, over SSH or HTTPS behind tokens (§11.3); in the cloud over HTTPS | Exposes the operations of §11.1, one tool each; tool input schemas come from the Types JSON Schema projection |
| Editor app (Tauri) | A3, later (M6) | The same as the CLI, in the backend, plus an embedded live service with its live store in device state (§7.3) | One engine; windows are views. **Local-first on live documents**: its editors are bound to live documents that sync with the node or the cloud when they are reachable and keep working offline |
| Obsidian plugin | A2–A5 | `Vault.process`, Obsidian's events; the native engine as a child process on desktop | The bridge (§9). Desktop live join with a node or the cloud under live-document replication (M5–M6). Mobile: read-only in-memory index; writes are single checked edits or proposal files; live join `staged` |
| **Node** | A4 | The CLI host on an always-on machine (Mac mini, VPS) holding a full copy of the vault: watcher, scheduler, history (§8.3), backups (§8.2), the remote surface (§11.3) and, when the person connects editors to it, the live service (§7) | A member of kind `server` ([Capabilities §2](../spec/pkf-0.17-capabilities.md)). Owns no person's editor: it writes its own records and proposes every other edit (§4.6); on a live note its agents work on branches (§7.7) |
| **Cloud service** | A5 | The database store (§4.2) for each vault on PostgreSQL, binaries in a bucket, the live sync server on samod, workers, the scheduler, the remote surface over HTTPS | Multi-tenant; the write owner, the session writer of open live notes, and the applying member of its vaults (§11.2) |
| **Web app** | A5 | A browser client of the cloud service. **The editor** is CodeMirror 6 bound to a note's live document with `@automerge/automerge-codemirror`, synced by `@automerge/automerge-repo` over a WebSocket to the cloud's live service, with a local copy of every document it opened in IndexedDB so edits made offline merge on reconnect instead of returning `contested`. **A read cache** for search and lists uses SQLite WebAssembly (the official build, 3.54.1 or later, FTS5 included) on OPFS: the `opfs-sahpool` VFS needs no cross-origin isolation but lets one tab own the database (0.34 ms per small commit in Safari 27.2); the `opfs` VFS needs COOP same-origin and COEP require-corp (7 ms per commit). The host asks `navigator.storage.persist()` and shows the answer | Safari 27.2 answered false, so OPFS and IndexedDB are best-effort storage there and never the only copy: the editor shows "not yet synced" while changes exist only in the browser. Branch review (diff, merge in whole or by hunk) lives here first (§7.7). Opening a local folder directly needs `showDirectoryPicker`, in Chromium-based browsers only; Safari can import a folder read-only through `<input webkitdirectory>`, and export (W51). Either way a folder enters the cloud only by import (§8.1) |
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

Every [Operations](../spec/pkf-0.17-operations.md) request maps one-to-one to a CLI verb, an MCP tool and an HTTP
endpoint, and at A1 to the kit's `pkf` script where level 1 covers it ([Operations §9](../spec/pkf-0.17-operations.md)).
Each takes the same JSON request and returns the same result envelope `{valid, outcome, result, diagnostics}`. A
preview is the same request with `dry_run: true`. Friendly verbs (`plainkeep task done`, `plainkeep capture`) are
compositions that print a preview and send exactly one of these requests; their help says which.

The names are fixed by the surfaces table in [Operations §9](../spec/pkf-0.17-operations.md), which Core implements
as written; where this document and that table disagree on a name, the table is right. The 0.16 names stay: CLI verbs `plainkeep read`, `create`, `update`, `rename`, `delete`, `submit`, `status`, `proposals …`; MCP
tools `pkf_read`, `pkf_snapshot`, `pkf_preview`, `pkf_submit`, `pkf_create`, `pkf_update`, `pkf_rename`, `pkf_delete`,
`pkf_status`, `pkf_describe`, `pkf_proposals`, `pkf_withdraw`; HTTP under `/pkf/v1/vaults/{vault}/…`. Accepting or
rejecting a proposal (`plainkeep proposals accept|reject <uid>`, `POST …/proposals/{uid}/accept|reject`) is open only
to a person's session holding the role on the applying member; there is deliberately no MCP tool for it.

**With `live-session`** (claim option `branches`; it builds on `checked-write` level 2) Core adds the live rows of
that table:

| Request | CLI | MCP | HTTP (`/pkf/v1/vaults/{vault}`) |
|---|---|---|---|
| `join` ([Operations §8.5](../spec/pkf-0.17-operations.md)) | `plainkeep live join <target> [--role edit\|branch\|watch]`, for an editor client | none: an agent never needs the CRDT | `POST …/live/join` |
| `read` of a live note or a branch | `plainkeep read <target> [--flushed] [--branch <id>]` | `pkf_read` with `view`, `branch` | `POST …/read` with `view`, `branch` |
| An edit on a branch; waiting for the flush | `--branch <id>`, `--flush wait` on any edit verb | `branch`, `flush` in `pkf_update`, `pkf_submit`, `pkf_preview` … | `branch`, `flush` in the body |
| `branch_open` (§8.10) | `plainkeep branch open <target> [--summary <text>]` | `pkf_branch_open` | `POST …/live/branches` |
| `branches` | `plainkeep branch list [<target>]`, `plainkeep branch show <id>` | `pkf_branches` | `GET …/live/branches`, `GET …/live/branches/{branch}` |
| `branch_propose` | `plainkeep branch propose <id>` | `pkf_branch_propose` | `POST …/live/branches/{branch}/propose` |
| `branch_discard` | `plainkeep branch discard <id>` | `pkf_branch_discard` | `POST …/live/branches/{branch}/discard` |
| Merge or discard a branch proposal, whole or by hunk (§6.5) | `plainkeep proposals accept\|reject <uid> [--hunk <id>]…` (a person at the terminal) | none | `POST …/proposals/{uid}/accept\|reject` with `hunks` (a person's session only) |

No MCP tool joins a session, merges a branch or accepts a hunk: merging is a person's act. `describe.live` reports
Core's values (§7.5, §7.2): `flush_idle_ms` 2000, `flush_max_ms` 30000, `max_bytes` 2097152, `sync`, `branches: true`
and `index_units: "utf8"`, the last also declared in the claim's `limits`.

Calls beyond Operations, which Core adds for hosts and agents (same three surfaces, same envelope):

| Call | Meaning |
|---|---|
| `query(filter, order, page)` | [Query](../spec/pkf-0.17-query.md) level 1: notes, paginated by a cursor bound to its snapshot, with one captured instant and time zone |
| `search(text, filter?)` | Ranked full-text (and, when enabled, semantic) search, filtered by scope |
| `navigate(link, from)` | What Obsidian opens for this link ([Files §9.2](../spec/pkf-0.17-files.md)): a path, or for a tie the candidates in Obsidian's ranking (its choice among them changes per launch) |
| `target(link, from)` | What plainkeep may act on ([Files §9.3](../spec/pkf-0.17-files.md)): a verified file target, `ambiguous` with candidates, or `missing` with a reason. Every write an agent derives from a link goes through `target`, never `navigate` |
| `context(scope, token_budget)` | Chunks (§4.7) for an agent: sections with their selectors, paths, ids where present and token estimates, and a context token (§6.7) |
| `subscribe(since)` | A resumable stream, ordered per note, with a `gap` event and a handoff from a snapshot. For outside consumers it will use CloudEvents as its envelope (later) |
| `reference(path)` | A durable reference to a note: its id, or a plan that first gives it one through the write route, verified ([Files §12.2](../spec/pkf-0.17-files.md)). Agents call it before saving a reference they will use later |
| `retype(path, type, kind?, status?)` | An `update` of `type` (and `kind`, `status`); nothing moves; held for a record with an active freeze ([Types §9](../spec/pkf-0.16-types.md)) |
| `check(scope?)` | Diagnostics on request: non-portable names, collisions, same-name pairs, contested ids, unreadable or disputed headers, broken typed relations, links a rename left behind |
| `activate(features, preview_token?)` | [Files §4](../spec/pkf-0.17-files.md): preview new interpretations, configuration roles, collisions, writes and device-state placement (§3.1); apply only the approved activation with current inputs |
| `attention(filter?)`, `act(item, action)` | The queue (§4.8): items with their class, evidence, actions and default |
| `types()`, `check_type(type note)` | Every type note with its `## Meaning`, `## Not this`, template path, JSON Schema projection and record count; the [Types §9](../spec/pkf-0.16-types.md) checks for a new or changed type, with the records it would leave invalid |
| `library()`, `install(type)` | The catalogue's types and packs; installing one into `plainkeep/types/` and the templates folder with its lock entry ([Types §10](../spec/pkf-0.16-types.md)); an upstream change as a three-way diff |
| `runs()`, `revert(run)` | Agent runs with their derived status; revert as a compensating plan (§4.4) |
| `conflicts(path or id)`, `resolve_conflict(…, value, seen)` | Carrier conflict files and contested ids, and the explicit resolution |
| `transfer(source, destination, preview_token?)`, `import(…)`, `export(…)` | §8.1: the refusal list and the plan first; then the staged, verified transfer; acceptance |
| `backup(destination)`, `restore(backup)` | §8.2 |
| `mirror(profile, preview_token?)` | Preview, then apply, a host profile's mirror (§6.6) |
| `capabilities()` | What this host, store and volume can promise, including whether Obsidian is open and the bridge answers, whether a multi-entry swap is atomic, and whether this host serves or joins live documents |
| `live_state(path or id)` | A note's live state for a host's display: eligibility, the document's state (§7.4), the last flush (raw hash, heads, time), unflushed changes, open branches. Read-only; for joining and editing, the Operations calls above |

- **Tokens** bind the target and its read precondition to the store, the manifest or file instance, and the term. A
  file token carries the exact raw hash and observable instance. Plans also carry the owner and their dependent
  checks.
- **Idempotency keys** are scoped to a principal and an operation; across devices, deterministic ids prevent
  duplicate creates of journal entries and imported objects.
- A job has one owner. A caller timeout leaves its current state `unknown`. Cancellation reports the recorded outcome.
- **The live sync endpoint** (`GET …/live/sync`, a WebSocket upgrade) is not a fourth surface and not an Operations
  request: it carries the automerge-repo protocol, authenticates like every other endpoint, and binds the connection
  to the document, role and actor id its `join` returned; it refuses a connection that did not join and closes one
  whose authority is revoked (§11.3). The live side channel (§7.10) is transport of the same kind. Every edit that is
  not a participant's typing (an agent's, a module's, a script's) arrives through the Operations surfaces above.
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
| **Node** (recommended once qualified, below) | A4 | computer + phone + an always-on node | iCloud, Obsidian Sync or Syncthing, with the node as one more copy; or Git with the node as hub remote | Git on the node, pushed to a private remote the person approved | §8.2 on the node, to a second disk or remote; the applying member's own backup on the computer | remote MCP and CLI on the node (§11.3); local tools on the computer. With editors connected to the node, people and agents co-edit live notes there (§7), agents on branches |
| **Cloud** | A5 | the service's database store (PostgreSQL and a bucket); optionally a Git remote through `git-bridge` | the service: live documents for notes being edited, Operations for everything else (and Git, through the bridge) | the service's retained heads and flush receipts; Git through the bridge | the service's database backups and bucket snapshots (§8.2); take-out at any time | remote MCP and HTTP with tokens; the web app; agents on branches of live notes |
| **Live replication** (experimental) | — | the app, a node and the cloud as members, without a carrier for notes | live-document replication (§7.10) | Git on the node or the service's heads | §8.2 on the member that holds the store | as above |

**Where each part runs** in the node topology. One engine, three places:

| Place | Role | What runs there |
|---|---|---|
| Computer (MacBook) | Editor; the applying member | Obsidian with the plugin as the bridge (in carrier mode its saves reach the node's sessions as outside edits; it joins live sessions only under live-document replication, §9); the editor app (later); the CLI and terminal UI; local MCP for coding agents; applies proposals from the node and phone once the person accepts them; heavy local models when the node has none (Vision OCR, whisper) |
| Phone (iPhone) | Capture, read, light edits | Obsidian mobile (single checked edits, proposals as files); share sheet and Shortcuts (URL, text, photo, voice memo) to capture; on-device OCR and speech in the languages Apple supports; the web app or a remote MCP client to ask and search through the node |
| Node | Always on; member of kind `server` | A Mac mini or VPS with a full copy; the CLI host plus the scheduler; `plainkeep serve` (MCP over HTTPS and SSH, scoped tokens); the live service when editors are connected (§7); jobs (daily runs, connectors, extraction, enrichment, index, embeddings); Git history from verified captures; backups to a second place; writes its own records and proposes every edit to the person's notes |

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
| Session writer and flusher of live notes edited in the node's web view or by its agents | the node's live service (§7.4); the carrier delivers the flushed bytes to the other copies, and their saves come back as outside edits (§7.1) |
| The applying member's device-state backup | the computer (§8.2) |
| Phone edits | Obsidian on the phone, over the carrier; agents on the phone reach the vault through the node |

**Bootstrap and restore.** The node joins as a new member sponsored by the computer
([Capabilities §2](../spec/pkf-0.17-capabilities.md)), then rebuilds its index from the carried files and its feature
state from the log. It reports itself ready only after an empty-peer rebuild has verified delivery for its carrier
route (§7.1). A node restored from backup rejoins as a new member; its history repository is kept, and its first commit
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
| 4. Empty-peer rebuild of the node (§7.1) | The rebuilt feature state equals the expected coverage, and the proposal files equal the expected set |
| 5. Restore the node from an independent backup, computer offline | The restore uses a **verified-complete** backup; a capture attempt with unavailable files is reported as a failed backup and is never the restore source. The node serves the restored copy **read-only** and reports its frontier. It writes only after the computer sponsors it as a new member. The report names what the node's backup cannot hold, and the run checks that the computer's own device-state backup (§8.2) holds it: the applying member's receipts and its other device state; credentials are restored by neither |
| 6. A history commit and push under a live carrier write | The commit is a verified capture with attribution only along unambiguous receipt chains; the push passes the egress check |

**iCloud and the node.** A Linux node cannot be an iCloud client. With iCloud as the carrier, the node is a Mac. A
Linux node needs Syncthing (or Git) between it and the computer. iCloud can still serve the phone, but then the
phone's route to the node is relayed: with the computer asleep the node serves older bytes, and the freshness report
shows it. Moving from carrier mode to live-document replication is an explicit change of mode with its own
admission, never a side effect of adding a node.

**The cloud (A5).** The hosted service runs Core over the database store for every vault it holds. Its parts:

| Part | What it is | Holds |
|---|---|---|
| **PostgreSQL** | One schema per vault: `pkf-store/2` (note bytes in `contents`, entries, manifests, the head, decoded rows) and, beside it, the engine's journal, receipts and live tables (§§4.7, 7.3) | The source of truth for notes, the inventory and the head; the live store |
| **Bucket** | S3-compatible; per vault a prefix with `objects/sha256/<hex>` for binaries and `snapshots/<seq>/` for snapshots (§4.2) | Binaries; self-describing snapshots |
| **Sync server** | The `live` module on `samod`, behind the service's authentication, one WebSocket endpoint (§7.3) | Nothing of its own: it stores through the live store in PostgreSQL |
| **Workers** | Stateless processes that take a vault's writer lease: the session writer and flusher of open live notes (§§7.4–7.5), the indexer (decoding, full text, embeddings), agents and scheduled jobs (§6.3), snapshots and Git-bridge runs | Leases and terms only; everything durable is in PostgreSQL or the bucket |

- **Tenancy.** The service is multi-tenant. A vault belongs to a person or an organisation. Each vault is its own
  database store: its own PostgreSQL schema and its own bucket prefix, never rows mixed with another vault's in one
  table without a vault key that every query carries. Isolation, per-tenant encryption keys, noisy-neighbour limits,
  and how the live tables' growth is accounted per tenant are service policy (§15).
- **Organisations, members and roles are service policy**, never written into the vault ([Suite §2](../spec/pkf-0.17.md)).
  A role maps onto the access levels of §11.3: a reader `read`, a contributor `propose`, an editor `apply`, an
  administrator manages members, tokens, roots and the bucket. The same levels decide live editing (§11.3). Writes
  carry the member as an actor (attribution); take-out carries actors, never roles.
- **The write owner** of a cloud vault is the service. Several people editing one note in the web app edit its live
  document, and the session writer merges and flushes (§7); an offline web app's edits merge on reconnect. API
  clients and agents submit Operations requests, which the session applies to an open note (rebased by
  construction) or commits to a closed one as before; a body replacement on a live note is merged
  (`merge-coarse`), and on a closed note with stale bytes is a proposal. The service is also the applying member:
  proposals from agents (on branches, for live notes), the Git bridge or members with `propose` are accepted in the
  web app by a member whose role allows it, with the consent binding of §4.6.
- **Bring your own bucket and database.** An organisation may give the service an S3-compatible bucket and a
  PostgreSQL database it owns and controls; the service then keeps nothing of the vault elsewhere except caches.
  The live tables live in that database too. This, and take-out, is how A5 meets the interoperable.md rule that a
  user chooses where working data lives ([Storage §6](../spec/pkf-0.17-storage.md)).
- **Import and take-out** are the transfers of §8.1, offered in the web app and the API with the preview and the
  refusal list. Take-out is always available, complete, verified against the tree hash, and needs no support
  request; it may be served from a bucket snapshot.
- **The independence test** runs against a bring-your-own store in the service's acceptance suite: with the
  service stopped for that vault, an independent program reads every entry with SQL and the bucket, and publishes
  an edit with Storage's single-transaction procedure; the service picks the edit up on restart (§8.1). A second run
  makes the same edit while a session on that note is open and expects `outside-edit-merged`.
- **Agents** reach a cloud vault through remote MCP and HTTP with tokens under §11.3's scope rules; the egress policy
  is the organisation's. The sync server can read every document so that workers can index and agents can act.
- **A cloud vault and a laptop folder.** One holds write authority. The other is a take-out copy, a `git-bridge`
  mirror whose changes arrive as checked plans, proposals or (on live notes) merged outside edits, or, with
  live-document replication (experimental, §7.10), a member that materialises flushed states. Obsidian's live join
  to a cloud vault (§9) is such a member, so it waits for replication.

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
- Bound to an actor ([Files §14](../spec/pkf-0.17-files.md)). Writes carry that actor, and runs record the token's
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

**Live editing uses the same levels**. The effective level of the note, computed as above, becomes the share
policy's decision for that (document, peer) pair (§7.3), and the level of the note's branches follows from it:

| Effective level | Live document | Branches |
|---|---|---|
| `none` | denied: no decision is yielded, so samod denies access, and the document is not even announced | none |
| `read` | role `watch`: read-only; the peer watches the live note; changes it sends are ignored | may read branches it can see |
| `propose` | role `branch`: read-only on the live document | read-write on its **own** branches only (§7.7); it edits through them |
| `apply` | role `edit`: read-write; it edits the live text | read-write on its own branches; a person can review and merge others' branch proposals |

The node rule holds here too: on the node, an agent's token never edits a person's live note directly, whatever it
says; its edits go on branches. A peer's identity for the share policy is the principal the service authenticated
(§7.3), never the peer id a client claims.

**When authority is checked.** At submission, at dispatch of a queued job, at commit, and again before each
response. Revocation is serialized with publication: the check before each irreversible step runs under the writer
lease. Revoking a token fails its queued and in-flight writes at their next check with `authority-revoked`, stops its
subscriptions, publishes a `none` decision to every live document and branch it had joined (the share policy's
latest decision wins, but it cannot retract changes already accepted, so those stay, attributed, §7.8), and is
recorded in the node's journal. Steps of a plan that committed before the revocation stay
committed; the receipt is `partial` with the recovery details. A job never outlives the authority it was started
under.

Tokens are issued only on the node's own terminal or through the plugin with the person present, and every new
token, scope change and revocation is a line in the node's journal. A new agent's default token is `read` plus
`propose` on the folders the person names. In the cloud, tokens are issued by members whose role allows it, under
the same grammar, and recorded in the organisation's audit log.

## 12. Names and packaging

| Name | What it is |
|---|---|
| Plainkeep Format (PKF) | The suite and its parts ([PKF 0.17](../spec/pkf-0.17.md)) |
| PKF kit (`pkf-kit`) | The publishable unit: the suite text, vectors per part, the runner, the claim schema, the diagnostics registry, the reference `pkf` script, templates and the starter vault ([Suite §4](../spec/pkf-0.17.md)); designed to live in its own repository |
| `pkf` | The kit's reference script for A1: one file, Python standard library only |
| plainkeep-core | The Rust project: codec, kernel, both stores, and first-party modules as features |
| plainkeep-codec | The codec as its own crate, so an implementer can use it without the kernel |
| libplainkeep | The compiled C library |
| plainkeep-core (PyPI), @plainkeep/core (npm) | Bindings; npm ships native and WebAssembly builds |
| plainkeep-live | The `live` module as its own crate: the samod storage adapter, sessions, flushes, merges, branches (§7) |
| @plainkeep/live (npm) | The client side for the web app and the Obsidian plugin: automerge-repo and the CodeMirror binding wired to plainkeep's endpoint and `pkf` field (§§7.3, 9, 11) |
| plainkeep (`plainkeep-cli`), plainkeep-mcp, plainkeep-skill, plainkeep-obsidian | Products (A2) |
| plainkeep-server | The node's `plainkeep serve` (A4) |
| plainkeep-cloud | The hosted service and its web app (A5) |
| plainkeep-app | The editor application (A3, later) |

## 13. Correctness

Correctness checks:
- **The PKF kit is the contract** ([Suite §4](../spec/pkf-0.17.md)). Its runner drives every implementation through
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
  and interrupt the database store's publication before, during and after the commit, on SQLite and on PostgreSQL,
  with a binary's bucket put before it: every result reopens at the old head or the complete new one, and a bucket
  object no head names is collected later, never served.
- **Round trips** ([Storage §10](../spec/pkf-0.17-storage.md)): folder → database → fresh folder, comparing every
  included path and raw hash before opening an editor; database → folder → fresh database, comparing manifests,
  `contents` rows, reachable bucket objects and declared feature state, then decoded records and link targets. A
  note of exactly 8 MiB goes to `contents` and one of 8 MiB plus one byte to the bucket. The fixture vault holds an
  id-less note, two notes with one contested id, YAML comments and CRLF line endings, a BOM, a sealed PDF, an empty
  bundle directory, an executable script, an unknown control file under `plainkeep/`, a declared external root, and a
  missing object (refused). A real edit is made in each form with Core stopped (the independence test). The owner's
  real vault runs the same round trip before M3 exits.
- **The checked-commit matrix** covers same-byte replacement, byte-only change, target holds, owner
  changes, view-host failures, native rename side effects and idempotent retry, and now **rebaseable narrow edits**
  (a key patch while the body changes: applied; the key's prior value changed: proposal; a list add whose item
  appeared: applied as a no-op with a diagnostic; a disputed header: held; three consecutive races: held) and **stale
  terms** (refused at the database store's head, at the bridge, at the effect gateway, by outcome receivers, and at a
  flush by a session writer that lost its lease). Count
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
- **Live documents** (M5; every item `staged` until it runs):
  - *convergence*: a JavaScript automerge-repo client and the samod service edit one document concurrently with
    astral characters, combining marks, CRLF, a lone CR and a BOM, through both servers' interop paths; every peer's
    text, and the flushed bytes, are byte-identical (§7.2);
  - *flush crash*: a kill at every step of §7.5 in both stores; after recovery the path holds either X or the flushed
    bytes, `pkf` agrees with `x_core_live_docs`, and no change is lost from the document;
  - *outside edits*: an outside edit on another line, on the same line, in the header (two YAML edits that merge into
    an unreadable header: `header-merge-invalid`, typing continues), a deletion of the path (`flush-held`), an
    ineligible result (`live-retired` proposal), an echo of a flush, of a bound save another member registered and
    of a merged state, a stale save (`outside-edit-unbased`, `stale-save`, newer text kept), a base lost to
    compaction, and a Git commit whose parent is an older flush (§7.6);
  - *Operations on a live note*: a narrow edit while three participants type (applied, no contest); a body
    replacement from a served state (`merge-coarse`, concurrent typing kept); one from a state never served
    (`contested`); an atomic batch with a live step and a failing non-live step (contested, live step reverted);
  - *branches*: `branch_open`, `branch_propose` and merge in whole and by hunk after the note changed under the
    branch (never stale), a whole merge refused after a hunk merge, a change by the author after review
    (`branch-moved`), a hunk acceptance after the document was retired (`branch-unknown`, steps applied as an
    ordinary proposal), a proposal file read at A0 after take-out;
  - *access*: a `watch` peer's changes ignored; a `branch` peer can write only its branch; a client claiming another
    peer id gets the authenticated one; a change under a foreign actor attributed `outside:unknown`; revocation
    mid-session;
  - *compaction*: an epoch change while an offline member holds changes on the old document; they arrive merged,
    attributed to their actors, and an outside edit on a discarded base is `base-compacted`;
  - *replication* (experimental): Capabilities §2.6.13's ten items in `vectors/capabilities/live-replication/`,
    including handoff under load with a stale flush refused (`flush-unauthorised`), a provisional document whose
    create collides (`live-document-duplicate`), the live-map and known-state wire formats (§7.10) with tampered
    versions and batches refused, and `carrier-overlap` detected from bound-save evidence;
  - *Obsidian live join*: Hosts §2.5.9's fixtures in `vectors/hosts/obsidian/live/`.
- **One workflow across every boundary** (§6.8): capture a PDF from the phone, keep its exact bytes, extract a
  derived note, edit the transcript, extract again and keep the edit; then move the vault to the other storage form
  and repeat.
- **The Obsidian oracle** compares both link functions, the header value model, the fence matrix, list-style writes
  and Bases result sets with the real app, on every Obsidian version the plugin supports; a new version is untrusted
  until it passes.

**Codes Core reports.** Core is not a part and owns no diagnostic. These are the codes this design uses; each must be
registered by the part named ([Suite §3.3](../spec/pkf-0.17.md)), and where a severity or effect here differs from
the registering part's, the part is right:

| Code | Severity | Effect | Meaning | Registered by |
|---|---|---|---|---|
| `fence-disputed` | warning | hold | A host would close the header differently; structured edits held | Files |
| `became-ambiguous`, `retargeted`, `id-path-mismatch` | warning | report | A link's binding changed | Files |
| `overwritten-after-apply` | warning | report | An editor overwrote a change the engine had applied | Operations |
| `deadline-expired` | error | refuse | The submission's deadline passed before commit | Operations |
| `term-stale` | error | refuse | The writer presented a term older than the role's current term | Operations |
| `rebase-exhausted` | warning | hold | A rebaseable narrow edit raced three times; held for review | Operations |
| `authority-revoked` | error | refuse | The token's authority was revoked before this step | Operations |
| `live-ineligible` | error | refuse | The note cannot be live (not UTF-8, a NUL, over 2 MiB, a bundle member, not a note, under `plainkeep/`) | Operations |
| `merge-coarse` | warning | report | A body or whole-document replacement was merged into a live note by text diff | Operations |
| `merge-overlap` | warning | report | A merged change and a concurrent one changed the same line | Operations |
| `outside-edit-merged` | info | report | An edit from outside the session was merged three ways into the live document | Operations |
| `header-merge-invalid` | warning | hold | A merge left a header that no longer reads; structured edits held, typing and flushing continue | Operations |
| `flush-held` | warning | hold | Flushes of a note are held (its path is missing, or its text has a U+0000) | Operations |
| `session-unavailable` | warning | hold | The session writer is being recovered; the request resumes with fresh checks | Operations |
| `live-retired` | — | — | A proposal reason: changes that reached a retired document | Operations |
| `branch-unknown`, `branch-moved` | error / info | refuse / report | No such branch (or it is gone); changes after the bound heads left out | Operations |
| `outside-edit-unbased`, `carrier-overlap` | warning / error | hold | An outside edit with no usable base, carried as a branch proposal; two locations in one carrier group | Capabilities |
| `flush-unauthorised`, `live-document-unavailable`, `live-document-duplicate` | warning / info / warning | refuse / report / report | A flush record from the wrong member or term; no copy of the document here; two documents for one path | Capabilities |
| `live-bind-unsupported`, `host-unmeasured` | info | report / hold | A live note not bound in Obsidian, with the reason; a write depending on an unmeasured host row | Hosts |
| `object-missing` | error | refuse | A manifest names a binary the bucket lacks | Storage |
| `external-unavailable` | error | refuse | A reference outside every declared root cannot be carried | Storage |
| `source-changed` | warning | hold | The transfer source changed after its pin | Storage |
| `conflict-markers` | warning | report | A complete Git conflict block in a body | Hosts (`git`) |
| `git-change` | info | report | An absence caused by a Git operation, shown for review | Hosts (`git`) |

## 14. Build plan

One developer with agents. Each milestone ends with tests that must pass, not with a feature list. Bundles stay
read-only, live-document replication stays experimental, and nothing in a milestone depends on a later one.

| # | Milestone | Deliverables | Exit tests | Prototype status |
|---|---|---|---|---|
| **M0** | PKF kit and codec | The kit skeleton: the suite parts, `vectors/<part>/` migrated from `proto/review*`, the runner and its JSON protocol, `claim.schema.json`, `diagnostics.yaml`. The codec: exact fences and `fence-disputed`, the header value model, the three hashes, the canonical serialiser, the narrow writer keeping list style, names, both link functions, sections, ids. Rust codec with Python and WebAssembly bindings. The reference `pkf` script. Core's first claim document (`files-read`, `files-write`) | The Rust codec, the Python reference and the clean-room reader agree on every vector and on the differential corpus. The fence matrix has one expected answer per case, run against both readers and Obsidian. List-style fixtures (flow and block lists with `,`, `]`, `#`, `: `, quotes, empty strings, quoted wikilinks, inline and adjacent comments, CRLF, empty lists) keep every untouched byte. Canonical-serialisation and `pkf-tree/2` vectors pass. Link and name vectors (duplicate basenames, dotted attachments, Unicode collisions, code spans, whole-value `_` links) match the recorded Obsidian fixtures, and `target` refuses unsafe actions. The `pkf` script passes the runner for `files-read` and `checked-write` level 1. The runner writes the claim's evidence block | Python references in `proto/review6/` and `proto/review7/`; the 0.10 Rust codec needs the value model, exact fences and the three hashes |
| **M1** | Kernel, CLI and MCP | Both stores: native, and the **database form** on SQLite with a local directory as the bucket (`pkf-store/2`, notes in `contents`, binaries by hash, the head as a row); Operations level 1 and 2 with rebaseable narrow edits, proposals, receipts and terms; plans, custody and recovery; the index on `pkf-store/2`'s decoded tables; Files validation; full-text search; the CLI (`read`, `snapshot`, `create`, `update`, `rename`, `delete`, `batch`, `status`, `propose`, `search`, `context`, `navigate`, `target`, `check`) and local MCP; transfer between the folder and database forms in both directions; **one desktop bridge path** (§9) | Opening a folder writes nothing. A kill at every journal boundary on four file systems, recovered twice and retried with the same request, with no duplicate effect. Same-byte replacement refused; occupied destination contested; uncertain ownership proposed; late writes retained. After a watcher gap the index equals a rebuild. The 10k-note benchmark of §4.7. The rebaseable-edit matrix (§13). The database store: a kill before, during and after the commit; a stale term refused at the head; dropping the decoded rows and rebuilding from `contents` gives identical rows. The round trip in both directions on the fixture vault (§13). **The independence test** on both forms (§8.1): an independent script's edit of the folder, and an independent SQL transaction on the database form, each picked up on restart with re-decoding. The bridge path: an agent's `update` while the person types in two panes keeps the typing and applies or proposes, never garbles | The Rust prototype meets every §4.7 target and passes the crash tests; the database store is new |
| **M2** | Types, Query, read-only bundles, starter vault, skill, first field trial | The `types` module (type notes, datatypes and value grammar, defaults and inverses, the JSON Schema projection, templates, collections, the library and its lock); read-only bundles and bundle proposals; Query level 1 (SQL, and compilation to Bases and CEL); `knowledge` operations and `action` validation; the full desktop plugin (attention view, *New record*, *Check vault*, activation); MCP tool schemas from the projection; the starter vault from the kit; the skill with its walkthrough (§11.1) | Types vectors: `set(café, work)`, duplicate declarations refused, inverse namespace in both arrival orders and after an empty rebuild, defaults resolved before the file name is allocated and links validated at the final path. Query vectors: total order, missing and null, pagination stable under concurrent writes, the captured clock and time zone, on SQLite and PostgreSQL. Records created by Obsidian's own Templates validate. The starter vault opens in Obsidian and a second Markdown editor and renders on GitHub with `links: markdown`. pk2's behavioural tests. **The first field trial**: one vault that is a Git repository with the kit's CI check, edited in Obsidian; a typed note made with native Templates; an agent working through MCP on the laptop and another through the `pkf` script on a second clone; an ambiguous link refused; a stale edit proposed; the CI check green | The library's checks (`proto/review6/library/`, the 0.11 baseline); pk2's tests |
| **M3** | Storage in production | **The database form in production**: PostgreSQL (collation and schema probes) and an S3-compatible bucket for binaries; snapshots to the bucket (§4.2); database backups (§8.2); **import and take-out** with the preview and refusal list; export; declared external roots; retention and garbage collection of `contents` rows and bucket objects; the `git-bridge` module with pull requests as proposals; the independence test as a standing acceptance test | Storage §10 round trips in both directions, on the fixture vault and the owner's real vault, into and out of PostgreSQL and a bucket. Each refused class gives its diagnostic. A source edited after its pin gives `source-changed` proposals. A take-out archive verifies with the `pkf` script alone, Core absent; a take-out served from a bucket snapshot equals one served from the database. A database backup restores into a fresh database whose head's tree hash equals the pinned one. Git bridge: an inbound commit whose base matches applies; a mismatched one is proposed; a force-push is refused; a merged pull request records `applied` and a closed one `rejected`; a withheld blob stops the push with its path and commit. The independence test passes on both forms, on PostgreSQL | New |
| **M4** | Node, carrier sync, backup, first-party modules | `sync` in carrier mode with verified delivery; `plainkeep serve` with tokens and the scope grammar; proposals across copies with one applying member, terms, handoff and drafts; backups of the vault and of the applying member's device state; history; the first-party modules (schedule, journal, capture, media and extractors, connectors, ai-assist, semantic-search, knowledge freshness, action jobs); the mobile plugin | The carrier histories ported to Rust. The topology qualification run (§11.2) on a real carrier with a real phone, every route classified direct or relayed, all six steps. The remote-authority vectors (§13). A proposal delivered twice, to two members, before and after its bytes, and after a restore of the applying member; a handoff with work in flight; an outcome under a stale term refused. Effect receipts: a kill at any point of the 30-case grid gives at most one effect; a stale job lease is refused at the gateway. The ingestion workflow (§6.8) end to end, then on the database form. The extraction suite and the media fit suite | Two real machines converge in 13 scenarios (r6); carrier simulation in `proto/review6/carrier/`; the extraction suite |
| **M5** | Cloud and live sessions | The multi-tenant service on the database store (PostgreSQL, bucket, workers); organisations, members and roles; remote MCP and HTTP; bring-your-own bucket and database; import and take-out flows; the Git bridge per vault. **The `live` module**: the samod sync server with the storage adapter in PostgreSQL, sessions and the session writer, flushes, outside-edit merges, actor bindings and flush receipts, compaction. **The web app** on CodeMirror 6 with `@automerge/automerge-codemirror` and `@automerge/automerge-repo`, IndexedDB local copies, and **branches for agents** with review and merge in whole or by hunk. Live-document replication between the cloud and a node begins, experimental | Tenant isolation tests. The independence test on a bring-your-own store, with and without an open session. The owner's vault imported, edited in the web app by two people at once and by an agent (an Operations edit and a branch), then taken out to a folder whose tree hash matches and that opens in Obsidian and as a Git repository; the archive verified after the service is stopped. The live vectors of §13: convergence across JavaScript and Rust, flush crashes, outside edits, Operations on a live note, branches, access, compaction. An offline web-app edit merges on reconnect, never `contested`. The Git bridge's commits hold flushed states with one `PKF-Actor` trailer per actor. Proposals and branches accepted in the web app with the consent binding | — |
| **M5–M6** | Obsidian live join, desktop | The plugin's live join under `files_sync: live` (§9, experimental with replication): its own repo and IndexedDB copies, the editor binding, bound saves registered as known states, materialisation from flushed states, unbinding on another writer's file write, outside-edit intake at the laptop's location | Hosts §2.5.9's fixtures on macOS, then Windows and Linux. Two people, one in Obsidian with the plugin and one in the web app, type in one note for ten minutes while an agent submits; the laptop's file only ever holds flushed states and bound saves; a bound save carried by Obsidian Sync to a phone, edited there and carried back merges once, and carried back unchanged is an echo; a second joined device on the same Sync vault is refused with `carrier-overlap`. Disabling the plugin mid-session loses nothing | — |
| **M6** | Editor app | The Tauri app: one engine, windows as views, **local-first on live documents** with its own live store | The M1–M2 tests through the app's host. An afternoon offline with edits in the app and in the web app on the same notes, then reconnect: every edit present, flushed, attributed | — |
| Later | — | The mdbase mirror (any time after M2); Query level 2 (CEL, view records); contracts (`implements:`, first in the mdbase mirror); live join on phones; live-document replication out of experimental (§7.10, M5+); dense `records`; writable bundles; third-party modules (WebAssembly ABI); `evidence`; presentation mirrors; CloudEvents for `subscribe`; a durable workflow runtime; authenticated members; Keyhive, if it matures | Each with a named consumer, a failure fixture and its own claim. The mdbase mirror: a generic mdbase reader validates the vault offline, and an edited mirror file becomes a type-change proposal | wasmtime prototype passes 15 tests; managed-mode histories in `proto/review5/sync/` kept as a record |

## 15. Open questions

r16's questions on where the head lives and on live co-editing are answered (§§4.2, 7). The live-document
risks come first.

| Question | Kind |
|---|---|
| **Very large notes.** The live limit is 2 MiB and the database limit 8 MiB. What a 2 MiB document with weeks of keystroke history costs in memory in samod, in a browser tab and in Obsidian, how long its first sync and a flush take, and whether the live limit must drop | measurement, M5 |
| **Text index units across JavaScript and Rust.** The service splices in UTF-8 code units, JavaScript clients in UTF-16 code units (§7.2). Whether peers whose builds count text in different units interoperate on one document and converge on byte-identical text for astral characters, combining marks, CRLF and a BOM, and whether a document's stored form is independent of the indexing a peer chose. If they do not, the service must build with UTF-16 indexing and convert the codec's byte ranges | test, M5 |
| **Merged YAML headers.** Two concurrent edits of one header can merge into text that no longer reads (`header-merge-invalid`). How often this happens with real editing, whether a header-aware merge (key by key, as revert does in §4.4) should replace the plain text merge for the header range, and how the editor helps a person fix it | design and measurement, M5 |
| **Showing branches inside Obsidian.** Review and merge of a branch need a diff view bound to two documents; the web app has it at M5. Whether the plugin can show it inline in Obsidian's editor, or hands the person to the web app; until then a person with `propose` edits unbound in Obsidian and each save becomes a branch proposal ([Hosts §2.5.3](../spec/pkf-0.17-hosts.md)) | design, M5–M6 |
| **Obsidian's saves and reloads of a bound view.** Bound saves are registered as known states (§9), so Obsidian may save whenever it likes. Open: whether and how soon Obsidian saves a view changed only by remote changes, whether 64 remembered editor states are enough, and whether the plugin can tell Obsidian's reload of a file another writer changed from typing, so that a file write need not unbind the view ([Hosts §§2.5.4, 2.5.6](../spec/pkf-0.17-hosts.md)) | test, M5–M6 |
| **Compaction.** Automerge keeps every change, and automerge-repo's compaction keeps the history (§7.9); whether Automerge's own compaction can keep chosen heads (the last flush, branch bases, pending requests' changes, Operations §8.11) is open, so Core compacts by epochs. The retention defaults (30 days of keystrokes, 90 days of flushes, 30 days of grace), the cost of rebuilding an epoch, members that return after the grace period, and whether a future Automerge history truncation would replace epochs | design and measurement, M5 |
| **Per-tenant storage.** The live tables grow with typing, not with notes: chunk counts and sizes per tenant, PostgreSQL bloat from samod's put-and-delete pattern, quotas and how a tenant is charged, and whether a busy tenant's flushes (one transaction per note every 30 s) slow its neighbours | design and measurement, M5 |
| **Dropping a peer's changes.** Operations §8.5 requires the sync server to refuse a change whose role or actor the connection does not allow. Samod's share policy is per (document, peer), and its documented seams show no point where the server can inspect and drop one incoming change (§7.3). Whether automerge-repo or samod offers one, or Core must filter the sync messages itself; until then Core enforces roles per connection and attributes a foreign actor's changes to `outside:unknown` after the fact (§7.8). Proving authorship needs signed changes; whether Keyhive provides them | design and test, M5 |
| **End-to-end encryption.** The sync server reads every document. Keyhive, in alpha, is the watched route to end-to-end encryption and local-first access control; what an encrypted vault would lose (server-side index, agents, flushes on the server) | design, watched |
| **The plugin's IndexedDB copies.** The desktop member keeps its unsynced changes, location state and bound-save states in IndexedDB inside Obsidian (Electron). Whether that storage survives app updates, profile resets and disk pressure as durable state should, or the plugin needs a file-backed adapter outside the plugin folder; the last bound save in the file is the fallback (§9) | test, M5–M6 |
| **Branches in automerge-repo and samod.** How a branch is created and kept (a clone that shares history, §7.7), whether samod exposes it the way the JavaScript repo does, and what a branch costs in storage | test, M5 |
| **Reverting a live step of a failed atomic batch.** Inverse splices are a new change that participants see appear and disappear (§7.4). Whether such batches should instead wait for a quiet moment, or refuse when the note is open | design, M5 |
| **One actor per head.** A flush with several actors publishes a head with no single actor (§7.8). Whether Storage's head record should carry a list, or the receipt is enough | design, M3 |
| **Flush load.** One transaction per open note every 30 s at most, plus re-decoding: the cost at a hundred open notes in one vault, and whether decoding should lag the bytes (index rows re-decoded asynchronously, as Storage allows) | measurement, M5 |
| **The live side channel.** The live map, known-state batches and objects travel over HTTPS beside the automerge-repo WebSocket (§7.10). Whether automerge-repo's own messages could carry them, how large a live map grows for 100,000 notes, and whether the 1,000-version or 8 MiB full-version rule is right | design and measurement, M5 |
| **Feature-log files and the materialisation check.** Under live replication log segments are objects, not entries; a member that also writes them under `plainkeep/log/` for a carrier group makes its folder's tree hash differ from the head's, so the check leaves `plainkeep/log/` out (§7.10). Capabilities §2.6.5 and Storage §3 should say so | design, M5 |
| **Known-state retention.** How long `bound-save`, `materialised` and `merged` states stay registered at the sync server, how many per document, and what that costs per tenant | measurement, M5 |
| **Live-document replication's entry conditions** (§7.10): write-term handoff between members, non-live entries without a carrier, and convergence | design, experimental |
| Cloud tenancy: one schema and bucket prefix per vault (the default, §11.2) against shared tables with a vault key; per-tenant encryption keys; noisy-neighbour limits; how a bring-your-own database is migrated when `pkf-store/2` changes | design, M5 |
| Where external-id tombstones live now that `tables/2` and `pk_external` are retired ([Files §12.4](../spec/pkf-0.17-files.md)): they cannot be rebuilt from note bytes, so they must travel as a file under `plainkeep/` (candidate: one append-only `plainkeep/tombstones.md` per vault) or be lost on transfer | design, M2 |
| Whether Git history still leaves out paths that `ignore` globs exclude, now that ignored paths are in the physical inventory ([Storage §9](../spec/pkf-0.17-storage.md)) | design, M3 |
| `store_receipts` rows for held, refused and proposed requests cannot be rebuilt from `contents` or the bucket ([Storage App. S](../spec/pkf-0.17-storage.md)). Storage 0.17 requires database backups, which carry them (§8.2); what remains open is whether a bucket snapshot should also carry them as receipt records, so that take-out from a snapshot keeps the history of refusals | design, M3 |
| Retention and garbage collection of `contents` rows and bucket objects: how long old manifests stay as snapshots, how bucket snapshots are retained, and how pins from transfers, runs, backups and snapshots interact | design, M3 |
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
| Git LFS in the Git bridge and the Git profile: pointers are unavailable files today; whether the bridge should fetch them as bucket objects | design |
| Safari quit, private windows and WebKit's seven-day eviction for the web app's local cache and its IndexedDB copies of live documents; the web app on iOS | test |
| PostgreSQL full-text search against SQLite FTS5: whether `search` ranks the same on both stores | measurement, M5 |
| A 100,000-note vault in Rust on both stores, with a cold cache | measurement |
| Authenticated members (keys in member records), which would let an applying member verify who made a proposal and apply under a grant without asking; node tokens cover only remote callers (§11.3) | design |
| Faster failover of a lost applying member: today it is retired, application is frozen until a successor holds a new term, and its unknown outcomes are reconciled by hand. Managed mode, which was to carry it, is retired; a faster route needs a fence on the old member that holds while it is unreachable and a way to learn which proposals it applied | design |
| Whether each carrier delivers a custody round trip (a delete then a create) as a move, without loss (§4.3); an entry condition for writable bundles | test |
| Which hosts give an atomic no-replace directory rename inside a carried folder (iCloud, Syncthing, Obsidian Sync), and a host-backed exclusion for whole-folder writes | test |
| Tolaria's profile on a real install: title and link resolution, property writer, type notes, Git with a carrier ([Hosts §4](../spec/pkf-0.17-hosts.md)) | test |
| A Mac node with iCloud versus a Linux node with Syncthing: delivery and history commits under the carrier tests | test |
| Cross-copy proposals under live typing at the applying member: proposal arrives before and after the bytes it read | test |
| A gentler retirement for a lost phone when other members are offline | design |
| When `subscribe` is offered to outside consumers, which CloudEvents attributes it carries and how a gap is signalled | design, later |

## 16. Changes from r16

[Core r16](core-r16.md) records earlier changes. [Page 37](../pages/37-live-editing-decisions.md) records the
decisions for this revision. References now point to the PKF 0.17 parts (Types stays 0.16); Operations' surfaces and
envelope sections are cited as §§9 and 10.

**Changed**

| Decision | Change | Sections |
|---|---|---|
| R140 | The objects store becomes the **database store** (claim `store-database`): note and configuration bytes up to 8 MiB in `contents`, binaries in the bucket by hash, `entries` recording where; SQLite on a device, PostgreSQL in the cloud | §§1, 2, 4.1, 4.2, 4.4, 8.1, 11.2, 14 |
| R141 | The database is the source of truth; the head is a database row advanced by compare-and-swap inside the commit's transaction; a swap, a plan and a flush are each one transaction; decoded rows are an index rebuilt from `contents`. The open question on where the head lives is closed | §§4.2, 4.4, 4.7, 15 |
| R142 | The independence test for the database form is an SQL transaction (with bucket access for binaries); Core re-decodes every path whose decoded rows are older than its bytes; a variant runs while a session is open | §§4.5, 4.7, 8.1, 11.2, 14 |
| R143 | Database stores may export heads to `snapshots/<seq>/` in the bucket; A5 does so by default; take-out may be served from a snapshot | §§4.2, 8.1, 11.2 |
| R146, R147 | The write owner of a path with an open live session is its session writer; Operations edits on a live note are applied as splices and receipted `applied` with `flush: pending`; a body replacement is merged (`merge-coarse`); a step on a live path in a database-store plan commits in the flush's transaction | §§4.1, 4.4, 4.6, 7.4 |
| R147, R156 | Backups, transfers, snapshots, history captures and Git-bridge pins flush open sessions first; nothing reads unflushed state; the Git bridge commits flushed states and take-out exports flushed bytes; the Files format is unchanged | §§6.6, 8 |
| R148 | Outside edits to a live note are merged three ways into its document; echoes of the session's own flushes are not edits | §§4.5, 6.6, 7.6 |
| R149 | On the node, agents' edits of a person's live note go on branches; a branch is how a proposal is carried on a live note | §§4.6, 7.7, 11.3 |
| R150 | Access levels decide live editing: `read` watches, `propose` edits only its branches, `apply` edits the live text; revocation publishes a `none` decision | §11.3 |
| R151 | Flush receipts list the actors whose changes they carry; the Git bridge and history write one `PKF-Actor` trailer per listed actor | §§4.6, 6.6, 7.8, 8.3 |
| R152 | The web app's editor is CodeMirror 6 bound to live documents with `@automerge/automerge-codemirror` and `@automerge/automerge-repo`, with IndexedDB local copies; the SQLite-on-OPFS cache stays for search and lists | §§4.2, 11 |
| R154 | §7 Sync is rewritten: carrier mode (§7.1) and live documents (§§7.2–7.10); managed mode's place is taken by live-document replication (experimental). The applying member's faster failover no longer points at managed mode | §§4.6, 7, 11.2, 15 |
| R157 | The build plan: M1 builds the database form on SQLite instead of the objects form; M3 brings PostgreSQL, the bucket, snapshots, database backups, import and take-out into production; M5 ships the cloud with live sessions in the web app and branches for agents; the plugin's desktop live join is M5–M6; the app (M6) is local-first on live documents; live replication is M5+, experimental | §14 |
| — | Core's engine-only tables carry the prefix `x_core_` everywhere (r16 used `core_` in the native index), inside the `x_` prefix Storage reserves for implementations | §4.7 |
| — | Database-form backups are database backups (a consistent copy of the vault's database plus the reachable bucket objects, verified by restore), as Storage 0.17 requires; the `store_receipts` question narrows accordingly | §§8.2, 15 |

**New**

| Decision | What | Sections |
|---|---|---|
| R144 | Live documents: one Automerge document per note, `source` holding the whole file text and `pkf` the last flush; document ids never in the note; the path ↔ document map follows renames; UTF-8 code-unit indexing on the service | §7.2 |
| R145 | Eligibility: role `note`, valid UTF-8 without NUL, at most 2 MiB, not a bundle member; configuration files never live; `live-ineligible` otherwise | §7.2 |
| R146 | Sessions with Operations §8.4's states, the path's session term as a fenced role, joining with roles and per-connection actor ids, routing, recovery by a successor instance, renames moving and deletes retiring the document | §§4.6, 7.4 |
| R147 | The flush pipeline: triggers, one database transaction (or a journaled checked write in the native store), retries, the `pkf` write after commit, crash behaviour | §7.5 |
| R148 | Outside edits and **known states** (flush, materialised, bound-save, merged, served): an echo is any retained known state, with no time window; the three-way merge from the store state or the location state; unbased and stale saves as `outside-edit-unbased` branch proposals | §§4.5, 7.6 |
| R149 | Branches as Patchwork-style Automerge forks; proposal files that record the branch and its equivalent ordinary steps; review by fork-and-merge; merge in whole or by hunk; consent bound to reviewed heads | §7.7 |
| R151 | Actor bindings for service and client changes; the flush receipt; compaction of keystroke history by epochs with a grace period for offline clients; the opt-in `.automerge` history set in take-out | §§7.8, 7.9, 8.1 |
| R152, R155 | The `live` module on `samod`: the authenticated acceptor, the share policy, the storage adapter on the vault's database (`x_core_live_*` tables), the clients and their local copies; the server reads documents; Keyhive watched | §§3, 3.1, 6.6, 7.3, 10, 12 |
| R153 | The Obsidian plugin's live join on desktop, only under `files_sync: live`: its own repo and IndexedDB copies, the binding, bound saves as known states, unbinding on another writer's file write, no binding for CR or BOM notes, `carrier-overlap` refusal; mobile `staged` | §§9, 11 |
| R154 | Live-document replication between members (experimental, `files_sync: live`, claim `live-replication`): the applying member as the only flusher with a flush frontier, materialisation, and the live side channel with its wire formats (the live map, known-state batches, feature-log segments by hash) | §7.10 |
| — | The `live` attention class; `live_state` as a read-only host call; the live endpoint as transport, not a surface; the cloud's four parts (PostgreSQL, bucket, sync server, workers) | §§4.8, 11.1, 11.2 |
| — | The live surface rows of Operations §9 (`join`, `branch_open`, `branches`, `branch_propose`, `branch_discard`, `--hunk`); `describe.live` and `index_units` in the claim's `limits`; the Git bridge's `PKF-Request` and `PKF-Run` trailers beside `PKF-Actor` | §§6.6, 11.1 |
| — | Live vectors in Correctness; the live codes of Operations (`live-ineligible`, `merge-coarse`, `merge-overlap`, `outside-edit-merged`, `header-merge-invalid`, `flush-held`, `session-unavailable`, `branch-unknown`, `branch-moved`), Capabilities (`outside-edit-unbased`, `carrier-overlap`, `flush-unauthorised`, `live-document-unavailable`, `live-document-duplicate`) and Hosts (`live-bind-unsupported`) in Core's code table; live open questions | §§13, 15 |

**Removed**

| Decision | What | Was |
|---|---|---|
| R140 | The objects store and the objects form: the bucket as the vault's source of truth, notes as bucket objects, the database as an index only | r16 §§4.2, 4.4, 4.7, 8, 11.2 |
| R141 | The bucket head option and the open question on where the head lives | r16 §§4.2, 15 |
| R154 | Managed mode itself (siblings, `former` chains, value checkpoints of note state, its entry conditions as a path to faster failover) and the experimental "Managed" topology. The feature log's checkpoints, custody, write states and `.part` writes stay, now in Capabilities §2.4 | r16 §§7, 11.2 |
| R144–R153 | The open question on live co-editing of one body, and the rule that concurrent editors in the cloud are reconciled only by narrow edits and per-entry swaps | r16 §§11.2, 15 |

## Appendix C. Canonical JSON and the feature-log wire format, version 1

Canonical JSON (pinned in revision 10) is still used beyond the log: **proposals, per-step outcomes and receipts**
([Operations §6](../spec/pkf-0.17-operations.md)), flush receipts among them (§7.8), are canonical JSON records, and
their uids are computed by the rule below. The rest of the appendix is the feature log of `replication` in carrier
mode ([Capabilities §2](../spec/pkf-0.17-capabilities.md)). Live documents never travel in the feature log: they
sync with the automerge-repo protocol (§7.3).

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
| Checkpoint | A manifest (hash, coverage as counter ranges per member, chunk list) and chunks of at most 4 MB decoded, each a list of current feature state: membership, the applying-member role, term and frontier, revocations, identity holds and their resolution evidence, delete confirmations, and the uids of pending and terminal proposals. (r16's managed-mode additions, live values, removal context and tombstones, are retired with managed mode) |
| Acknowledgement | `plainkeep/log/<member-id>/ack.json`: per member, the highest contiguous counter received, and the checkpoint hashes this member holds in custody |
