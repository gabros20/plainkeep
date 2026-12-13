---
doc: replica-1
title: "Replica 1 · folder replicas, watchers and the merge engine"
kind: engine
status: current
date: 2026-12-13
---
# Replica 1 · folder replicas, watchers and the merge engine

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [Core r18](core-r18.md) · **New in r18**; takes over
change detection and the outside-edit table from [Core r17 §§4.5, 4.7](core-r17.md), carrier mode and the carrier
evidence from [Core r17 §7.1](core-r17.md) and [Capabilities 0.17 §§2.4–2.5, 2.7](../spec/pkf-0.17-capabilities.md)

**See also:** [PKF Essentials 0.18](../spec/pkf-essentials-0.18.md) · [Core r18](core-r18.md) ·
[Page 39 · Decisions](../pages/39-review-response.md) · [Page 39 · Reviews](../pages/39-advisor-review.md) ·
[Replication](../spec/pkf-0.18-replication.md) · [Collaboration](../spec/pkf-0.18-collaboration.md) ·
[Inventory](../spec/pkf-0.18-inventory.md) · [Hosts](../spec/pkf-0.18-hosts.md) ·
[Storage adapters 1](storage-adapters-1.md) · [Live 1](live-1.md) · [Deployments 1](deployments-1.md)

A **folder replica** is an ordinary folder of files, edited by any program, that Core keeps reconciled with a store
held elsewhere: a personal node's database, a hosted vault. [Replication](../spec/pkf-0.18-replication.md) says what
a replica records and decides. This document is how `plainkeep-replica` does it: the state store, the watchers and
full reconciliations, the evaluation of candidate bases, the merge engine, what real carriers do and how each is
recognised, and the test plan.

**Decisions.** R225 (folder replication as its own protocol), R228 (whole-file inputs to collaborative documents go
through Replication), R198 (capture consistency), R204 (path terms), R230 (restores and stale peers), R234 (live
replication cut) and R242 (M8) of [Page 39](../pages/39-review-response.md).

**What has run.** The change-detection measurements (§3), the carrier measurements and the two-machine prototype
(`proto/sync2/`, §5) ran in earlier rounds against r17's carrier mode and managed mode. The state store, the
candidate-base evaluation and the merge engine have not run: they are `staged` until M8
([Core r18 §18](core-r18.md)); the merge engine is exercised earlier by spike C ([Live 1 §7](live-1.md)).

---

## 1. Scope

| Question | Owner |
|---|---|
| Registration, replica state (fields), store-side state, members, the feature log, watchers as hints and the triggers of a full reconciliation, observing a file, engine-originated writes, base evidence and save records, the decision table, the candidate base set, the three-way merge and its validation, publication of a merge, echoes, unknown outcomes, whole-file inputs to collaborative documents, renames, deletes, incarnations, proposals, bootstrap, carriers, and the `replica-*`, `merge-*` and other codes of its §9 | [Replication](../spec/pkf-0.18-replication.md) |
| The topology acceptance run for carrier combinations | [Core r18 §14](core-r18.md) |
| Header syntax, collision keys, selectors | [Files](../spec/pkf-0.18-files.md), [Records §8](../spec/pkf-0.18-records.md) |
| What editors and Git were measured to do | [Hosts](../spec/pkf-0.18-hosts.md) |
| **The state store (DDL), the watcher implementation and stable inventories, candidate evaluation, the merge engine's implementation, carrier profiles (conflict-copy patterns, scratch names, signals), freshness, the test plan** | **This document** |

**The rule that carries the design:** no base is inferred from the nearest bytes and no echo is recognised by
equality. The engine gives Replication's table only evidence it holds durably: its own write records, the base a
writer declared, the path history it recorded. Where that evidence does not settle ancestry, the outcome is a version
proposal that keeps every version.

**Where it runs.** `plainkeep-replica` is an optional service ([Core r18 §4](core-r18.md)) on the device that holds the
folder: a laptop beside Obsidian, a node holding a folder for a Git remote, a desktop app. Its store is reached
through the kernel's interfaces locally or the application API's `replicate` group remotely
([Application API 1 §2](application-api-1.md)). Its state is `operational-recovery` device state in `replica.sqlite`
([Core r18 §3](core-r18.md)), never in the folder.

**The folder profile reuses §3.** A vault stored as a folder has no store to reconcile with, but it needs the same
change detection: the folder adapter's `ChangeSource` is §3's watchers, observations and full reconciliations, without
§§2 and 4 ([Storage adapters 1 §2](storage-adapters-1.md)).

---

## 2. Replica state store

### 2.1 Tables

The fields of [Replication §2](../spec/pkf-0.18-replication.md), as SQLite tables in `replica.sqlite`: WAL mode,
`synchronous=FULL`, foreign keys on, never in a replicated folder and never on FAT32 or exFAT
([Core r18 §3](core-r18.md)).

```sql
CREATE TABLE x_core_replica (                  -- exactly one row
  one_row        INTEGER PRIMARY KEY CHECK (one_row = 1),
  replica        TEXT NOT NULL,                -- 'r-' + 32 lowercase hex; never reused after a restore
  vault          TEXT NOT NULL,
  store_id       TEXT NOT NULL,
  generation     INTEGER NOT NULL,             -- the store generation this state belongs to
  store_location TEXT NOT NULL,                -- how the store is reached: local context or API endpoint
  carrier_group  TEXT,                         -- JSON {"carrier","id"} or NULL
  marker_counter INTEGER NOT NULL,             -- must equal the machine-local marker (Replication §2), else state-restored
  folder_root    TEXT NOT NULL,
  folder_volume  TEXT NOT NULL,                -- device and volume id: a moved folder is noticed
  state          TEXT NOT NULL CHECK (state IN ('bootstrapping','active','quarantined','retired')),
  acked_revision TEXT,                         -- 'rev:<store_id>/<generation>/<sequence>'
  feed_cursor    TEXT,                         -- the store's ChangeSource cursor
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL
);

CREATE TABLE x_core_replica_paths (            -- per path: base, state, identity evidence
  path           BLOB PRIMARY KEY,             -- exact bytes
  incarnation    TEXT NOT NULL,                -- 'i-' + 32 hex, assigned by the store
  base_raw_hash  BLOB,                         -- B; NULL while the path has no base
  base_revision  TEXT,
  state          TEXT NOT NULL CHECK (state IN ('synced','pending','diverged','absent','delete-pending')),
  kind           TEXT NOT NULL CHECK (kind IN ('text','other')),
  dev INTEGER, file_id INTEGER, size INTEGER,  -- identity evidence of the last observation
  mtime_ns INTEGER, ctime_ns INTEGER,
  observed_raw_hash BLOB,
  hashed_at      TEXT,                         -- every file is hashed again at least every 7 days
  unavailable    INTEGER NOT NULL DEFAULT 0    -- a dataless placeholder (§3.4)
);

CREATE TABLE x_core_replica_history (          -- the path history of Replication §2: bounded, 16 states and 30 days
  path           BLOB NOT NULL,
  seq            INTEGER NOT NULL,
  incarnation    TEXT NOT NULL,
  raw_hash       BLOB NOT NULL,
  origin         TEXT NOT NULL CHECK (origin IN ('delivery','local')),
  delivery       TEXT,                         -- the revision id a delivery carried out
  at             TEXT NOT NULL,
  PRIMARY KEY (path, seq)
);

CREATE TABLE x_core_replica_blobs (            -- base bytes of text paths, content-addressed
  raw_hash       BLOB PRIMARY KEY,
  size           INTEGER NOT NULL,
  data           BLOB NOT NULL,                -- text eligible only: at most 8 MiB
  last_used_at   TEXT NOT NULL
);

CREATE TABLE x_core_replica_writes (           -- write records (Replication §3)
  write_id       TEXT PRIMARY KEY,
  path           BLOB NOT NULL,
  incarnation    TEXT NOT NULL,
  pre            BLOB,                         -- raw hash the file must hold now; NULL = absent
  post           BLOB,                         -- raw hash it will hold; NULL = removal
  carries        TEXT NOT NULL,                -- the delivery's revision id, or an operation id
  state          TEXT NOT NULL CHECK (state IN ('intended','written','consumed','unknown')),
  -- instance evidence read back after the write
  dev INTEGER, file_id INTEGER, ctime_ns INTEGER,
  at             TEXT NOT NULL
);
CREATE INDEX x_core_replica_writes_open ON x_core_replica_writes (path) WHERE state IN ('intended','written');

CREATE TABLE x_core_replica_versions (         -- pending local versions
  version_id     TEXT PRIMARY KEY,
  path           BLOB NOT NULL,
  incarnation    TEXT,
  raw_hash       BLOB,                         -- NULL for an absence
  size           INTEGER,
  evidence       TEXT NOT NULL CHECK (evidence IN ('declared','replica','none')),
  declared_base  BLOB,                         -- with 'declared'
  declared_by    TEXT,                         -- 'save-record', 'git-parent', 'sql-read-revision', 'request'
  op_id          TEXT NOT NULL UNIQUE,         -- the submission's operation id
  state          TEXT NOT NULL CHECK (state IN
                   ('observed','submitted','published','acknowledged','proposed','superseded','discarded')),
  proposal       TEXT,                         -- the version proposal's id (one open per path)
  outcome        TEXT,
  observed_at    TEXT NOT NULL,
  updated_at     TEXT NOT NULL
);
CREATE UNIQUE INDEX x_core_replica_versions_open ON x_core_replica_versions (path)
  WHERE state IN ('observed','submitted','proposed');

CREATE TABLE x_core_replica_saves (            -- save records received from a bridge, not yet matched
  path           BLOB NOT NULL,
  loaded         BLOB NOT NULL,
  saved          BLOB NOT NULL,
  editor         TEXT NOT NULL,
  at             TEXT NOT NULL,
  PRIMARY KEY (path, saved)
);

CREATE TABLE x_core_replica_renames (          -- confirmed renames only
  incarnation    TEXT NOT NULL,
  from_path      BLOB NOT NULL,
  to_path        BLOB NOT NULL,
  evidence       TEXT NOT NULL CHECK (evidence IN ('plainkeep','bridge','verified-id')),
  op_id          TEXT NOT NULL,
  state          TEXT NOT NULL CHECK (state IN ('pending','submitted','acknowledged','contested')),
  at             TEXT NOT NULL,
  PRIMARY KEY (incarnation, op_id)
);

CREATE TABLE x_core_replica_deletions (
  incarnation    TEXT PRIMARY KEY,
  path           BLOB NOT NULL,
  revision       TEXT,
  origin         TEXT NOT NULL CHECK (origin IN ('local','delivery')),   -- decides §5.5 of Replication
  last_raw_hash  BLOB,
  settled        INTEGER NOT NULL DEFAULT 0,
  at             TEXT NOT NULL
);

CREATE TABLE x_core_replica_hints (            -- the dirty-path queue watchers feed
  path           BLOB PRIMARY KEY,
  first_seen     TEXT NOT NULL,
  last_seen      TEXT NOT NULL,
  stable_since   TEXT                          -- two equal observations at least the stability interval apart
);

CREATE TABLE x_core_replica_scans (            -- full reconciliations
  scan_id        TEXT PRIMARY KEY,
  trigger        TEXT NOT NULL,                -- Replication §3's triggers
  started_at     TEXT NOT NULL,
  finished_at    TEXT,
  git_hint_start TEXT, git_hint_end TEXT,
  stable         INTEGER,                      -- 1 when the inventory counted (§3.3)
  entries INTEGER, changed INTEGER, unavailable INTEGER
);

CREATE TABLE x_core_replica_routes (           -- freshness per carrier route (§5.4)
  route          TEXT PRIMARY KEY,             -- e.g. 'phone→node:syncthing'
  kind           TEXT NOT NULL CHECK (kind IN ('direct','relayed')),
  expected_interval_s INTEGER NOT NULL,
  last_verified_at TEXT,
  last_probe     TEXT,
  placeholders   INTEGER NOT NULL DEFAULT 0
);
```

### 2.2 Write records and echoes

Every write the replica makes into its folder follows Replication's order (journal, write, mark written), with two
implementation details:
- **The write** goes through the folder adapter's custody ([Storage adapters 1 §4](storage-adapters-1.md)): a new path
  with an exclusive rename (`renamex_np` with `RENAME_EXCL`, `renameat2` with `RENAME_NOREPLACE`); a changed path only
  while the file still holds `pre`, checked inside custody; a removal likewise. When an editor holds the folder open
  through the Obsidian bridge, the bridge writes instead ([Hosts §2](../spec/pkf-0.18-hosts.md)).
- **Read-back.** After the write, the replica reads back the file's device, file id and `ctime` into the write record.
  The next observation that finds `post` consumes the record (`consumed`) and appends nothing new to the path history:
  that is the echo. An observation that finds `post` in another file id after an intervening observation of other
  bytes is not an echo: the record was already consumed or marked `unknown`.

At restart, a record still `intended` is settled by Replication's rule (the file holds `pre`, `post`, or other bytes,
whose candidates are {`pre`, `post`}).

### 2.3 Lifecycle

| Event | What the engine does |
|---|---|
| **New replica** | Mint `r-` + 32 hex from the operating system's random source; register; bootstrap by [Replication §7](../spec/pkf-0.18-replication.md); `state = 'active'` |
| **State restored or copied** | `marker_counter` differs from the machine-local marker: the state is not opened (`state-restored`); it is read only as evidence for unresolved versions, a new replica id is minted, and the replica bootstraps |
| **Store generation changed** | Seen in the feed or a revision: stop writing, `quarantined`, keep every open version, bootstrap against the new generation |
| **Feed cursor expired** | `CursorExpired` from `changes_since` ([Storage adapters 1 §2](storage-adapters-1.md)): bootstrap, keeping every unresolved local version |
| **Folder moved or volume changed** | Detected from `folder_volume` and file ids: a full reconciliation with every base kept and identity evidence reset |

**Blob retention.** `x_core_replica_blobs` keeps the bytes of every text state named by the path history, by an open
version, or by a write record not yet consumed; nothing else. A state that falls out of the path history (16 states,
30 days) loses its blob unless something else names it; Replication then treats a candidate whose bytes are gone as
`base-expired` unless the store still retains them by hash (its replica pin).

---

## 3. Watchers and full reconciliation

### 3.1 Watchers

The watcher is `notify` 9.0.0 (crates.io, 21 Nov 2026): FSEvents on macOS, inotify on Linux, `ReadDirectoryChangesW`
on Windows. An event only inserts its path into `x_core_replica_hints`; observation (§3.4) decides. The replica keeps
the last FSEvents event id and resumes from it after a restart where the platform allows.

**How each of Replication's triggers is detected:**

| Trigger | Detection |
|---|---|
| Start or crash recovery | Always at start; a crash is known from write records still `intended` |
| Watcher overflow, error or restart | inotify `IN_Q_OVERFLOW`; an FSEvents `MustScanSubDirs` flag or a gap in event ids; a `ReadDirectoryChangesW` buffer overflow; any error `notify` reports |
| Sleep and wake; clock jump | The platform's wake notification where available; otherwise the monotonic and wall clocks diverging by more than 5 s between two ticks |
| A Git operation | The Git hint (§3.3) changed |
| Reconnection to the store | Any disconnection longer than the feed's heartbeat |
| A carrier's completed batch | Where the carrier exposes one (`staged`: Syncthing's REST event stream; iCloud's metadata query finishing a gathering pass); otherwise not used |
| Backstop | Every 24 hours (Replication's default) |

Each full reconciliation is a `x_core_replica_scans` row and is reported `reconcile-forced` with its trigger.

### 3.2 Debounce and stability

A hinted path is observed after 500 ms of quiet (`staged`), and taken in only after two equal observations at least
Replication's stability interval (2 s) apart. Editors that replace files in two steps (Typora's `name~.md`, vim's
`.swp` and backup files, Syncthing's `.syncthing.<name>.tmp`) produce scratch names that are never notes; their
patterns are part of the carrier and host profiles (§5.1). An empty or missing file is observed again after the
stability interval before anything is decided (W47).

### 3.3 Stable inventories

A full reconciliation inventories the whole folder. **An inventory counts only if it is stable** (W39): no
`index.lock` in the worktree's Git directory when it starts, and the same context and the same **Git hint** at its
start and its end. The Git hint is: `HEAD`, the commit it resolves to, the index checksum (the index file's last 20
bytes), `refs/stash`, and the presence of `MERGE_HEAD`, `CHERRY_PICK_HEAD`, `REVERT_HEAD`, `rebase-merge/`,
`rebase-apply/` and `sequencer/`. `HEAD` alone misses `reset --hard` on the same commit (3 of 3), `stash -u` (4 of 4)
and a non-cone sparse checkout (5 of 5). An unstable inventory is discarded and repeated after 1 s, and reported
`inventory-unstable`. Without this rule, scans during a checkout read 5 half-written files and made three times the
review items (113 against 37 over 23 scenarios). `git clean` takes no lock and changes no hint; its removals are
ordinary absence observations.

### 3.4 Observing a file

Replication's rules, implemented:
- **Compare, then hash.** `(size, mtime_ns, ctime_ns, file id)` against `x_core_replica_paths`; any difference, or
  `hashed_at` older than 7 days, or a volume without a change time (FAT32, exFAT), means the file is hashed. In the
  test, 100 of 1,000 edits made during a gap kept their size and modification time and were caught only by `ctime`.
  After catch-up the replica's view equalled a rebuild.
- **Rewrites are not moves.** A path whose file id changed is the same path rewritten (Git always writes a new file;
  vim never does). A file id seen at a new path is at most supporting evidence for a rename
  ([Replication §5](../spec/pkf-0.18-replication.md)); id-less notes that vanish at one path while identical bytes
  appear at another produce `rename-suggested`, never a rename (W40).
- **Placeholders** (W25). The scanner runs with dataless materialisation off
  (`setiopolicy_np(IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES, IOPOL_SCOPE_THREAD, IOPOL_MATERIALIZE_DATALESS_FILES_OFF)`;
  a read then fails at once with `EDEADLK`). A file with `SF_DATALESS` is **unavailable**: listed, never absent, never
  hashed, never a change. While its size and file id match the last observation it keeps its last raw hash as repair
  evidence. Eviction and download change `ctime`, so a dataless transition alone never schedules a hash. Reading an
  unavailable file is an explicit per-file request (about 1 s each, measured), made only when an operation needs its
  bytes, with the policy switched on for that thread only; the process default also refused reads in the test. Under
  0.8's "hash on any difference", every evicted file would have been downloaded.
- **Opening is not editing.** Typora adds `com.apple.lastuseddate#PS` when it opens a file, which changes `ctime` but
  not bytes; the hash finds no change (W50).
- **Names.** Composed and decomposed spellings and case variants are compared through Files' collision keys: on APFS 16
  of 16 probe pairs mapped to one file (`proto/review6/names/`), and `proto/sync2/` saw NFC and NFD spellings of one
  name arrive from two machines. A collision is reported, never resolved by renaming.

**Measured at 100,000 records** (70,000 files and 30,000 rows, before tables were retired; Python, so upper bounds; a
cold disk cache could not be produced without administrator rights):

| Measure | Result |
|---|---|
| Warm open | 2–9 ms |
| Full inventory | 0.3–0.75 s |
| Catch-up after a watcher gap | 1.1–3.6 s; equal to a rebuild |
| Rename linked from 4,290 files and 1,000 rows | 2.4 s, 0 post-validation problems |
| Chunk index | 321,597 chunks in 16–42 s |
| Phone memory, checkpoint applied row by row | 60 MB peak (104 MB if a 4 MB chunk is decoded whole) |

Earlier Rust measurements at 10,000 notes: first index 1.31 s, warm start 42 ms, reindex 2.1 ms, durable commit
10.1 ms, FTS5 search 6 ms.

### 3.5 Who writes a folder, and what evidence each leaves

The replica cannot stop another program writing; a folder fences cooperating writers only. It takes each in with the
strongest evidence available ([Replication §3](../spec/pkf-0.18-replication.md)):

| Writer | How it is seen | Evidence |
|---|---|---|
| Obsidian with the plainkeep bridge | The bridge hands each save record (`loaded`, `saved`) to the replica over local IPC; in carrier mode it travels as a `save` operation | `declared` (the loaded base) when a save record's `saved` equals the observed bytes |
| Obsidian without the bridge, VS Code family, Finder, vim, other editors | Watcher hint, then observation | `replica`: the candidate base set |
| Obsidian rewriting a whole header (every write path does; big integers lose digits, `proto/obsidian/REPORT.md`) | Observation | `replica`; validation catches a header that no longer reads |
| Typora (replaces the file; overwrote an external change made less than about a second before its save) | Observation; the applied-change check of [Storage adapters 1 §4](storage-adapters-1.md) | `replica`; an overwritten delivery is reported, its bytes stay in the path history |
| `git pull`, `merge`, `checkout`, `reset`, `stash`, `rebase` | The Git hint; scans wait while `index.lock` exists | `declared` with the commit's parent blob as base, when the parent blob is known; otherwise `replica` |
| An independent SQL publication at the store | Its read revision | `declared` |
| A carrier delivering a file (§5) | Observation; conflict copies by name pattern | `replica`, or `none` for a conflict copy |
| A carrier removing or evicting a file | A missing path in a complete stable inventory; a dataless flag | An absence observation, or unavailable |
| The kit's `pkf` script and other level-1 writers | Observation | `replica` |

---

## 4. The merge engine

[Replication §4](../spec/pkf-0.18-replication.md) owns the conservative three-way text merge, its eligibility, its
validation and the vectors that pin its outcomes. This section is its implementation, `plainkeep-replica::merge`, which
depends only on `pkf-codec`. It serves every whole-file three-way merge in Core: replica reconciliation, whole-file
inputs to collaborative documents ([Live 1 §3](live-1.md)), and Git-style merges at a store.

### 4.1 Interface

```rust
pub enum MergeOutcome {
    Clean(Vec<u8>),                          // M, validated
    Conflict(Vec<ConflictHunk>),             // merge-conflict: base ranges and both sides' tokens
    Invalid(ValidationCheck),                // merge-invalid: header | anchor | terminators | bom | size
    Ineligible(IneligibleReason),            // row 9: not-utf8 | nul | too-large | not-text
}
pub fn merge3(base: &[u8], ours: &[u8], theirs: &[u8], ctx: &MergeContext) -> MergeOutcome;

pub enum Ancestry { Settled { base: RawHash, outcome: MergeOutcome }, Uncertain(Vec<Candidate>), Unknown(Reason) }
pub fn evaluate(candidates: &[CandidateBase], local: &[u8], current: &[u8], ctx: &MergeContext) -> Ancestry;
```

`MergeContext` carries the note's kind (Markdown note or text asset), the annotation selectors of the file
([Records §8](../spec/pkf-0.18-records.md)) for the `anchor` check, and the size limit.

### 4.2 Tokens

1. Check eligibility first: valid UTF-8 (the codec's decoder), no U+0000, each input at most 8 MiB.
2. An optional leading `EF BB BF` is one token. Then lines: scan bytes for `\n` and `\r`; a token ends after `\n`,
   after `\r\n`, or after a `\r` not followed by `\n`; the final bytes without a terminator are the last token. A token
   includes its terminator, so concatenating the tokens gives the input back byte for byte, and no UTF-8 sequence is
   split (LF and CR never occur inside one).
3. Tokens are interned to `u32` ids by their bytes, across all three inputs, so equal lines compare as equal ids.

### 4.3 Diffs and hunks

- **Algorithm.** `imara-diff` 0.2.0 (crates.io, 14 Jun 2025), `Diff::compute_with(Algorithm::Myers, …)` on the
  interned ids, followed by `postprocess_lines` with its indentation heuristic, for base → ours and base → theirs.
  imara-diff's Myers *"closely matches the behaviour of gnu-diff and git"* and its indentation heuristic follows git's
  slider rule ([imara-diff docs](https://docs.rs/imara-diff/0.2.0/imara_diff/)). Replication requires the outcomes of
  Myers with git's default tie-breaking; whether imara-diff reproduces them on every vector is checked by the
  differential test of §6.3 (`staged`). `similar` 3.3.0 is the fallback.
- **Hunks.** Each diff becomes a list of hunks `(base_start, base_end, replacement ids)`; an insertion has
  `base_start == base_end`.
- **Walk.** Merge the two hunk lists by base position:

  ```
  for each maximal group of hunks whose base ranges overlap or touch:
      if the group holds hunks of one side only:   take that side's tokens
      elif it is exactly one hunk per side with the same base range and identical ids:   take them once
      else:                                        conflict (record the group)
  copy every base token outside all groups
  ```

  Two hunks **touch** when no unchanged base token separates them, including two insertions at one point, so adjacency
  is a conflict as Replication requires. A conflict anywhere ends the merge with `Conflict`; there is no partial
  result and nothing is ever written with conflict markers.

### 4.4 Validation

A clean result is checked in this order; the first failure is the `Invalid` check.

| Check | Implementation |
|---|---|
| `size` | M within 8 MiB |
| `bom` | Replication's rule from three booleans: base, ours and theirs begin with `EF BB BF` |
| `terminators` | Classify ours and theirs: uniform LF, uniform CRLF, uniform CR, mixed, or none. If both are uniform and agree, every line of M must use that terminator. If both are uniform and differ, the merge is a `Conflict`, not `Invalid` (Replication) |
| `header` | The codec reads base, ours, theirs and M ([Files](../spec/pkf-0.18-files.md), App. H). If the three inputs read without an edit-holding diagnostic, M must too; M has a header if ours and theirs both have one; for every top-level key, M's parsed value equals the value on the side that changed it relative to the base (the base's when neither did). A line-disjoint merge inside one block list or multi-line scalar is caught here |
| `anchor` | Heading anchors and block ids from the codec's section index: each present in both ours and theirs is present in M exactly once; none occurs in M more often than in ours or theirs; every selector of a portable annotation of this file that resolves in both resolves in M |

### 4.5 Candidate evaluation

[Replication §4](../spec/pkf-0.18-replication.md) defines the candidate base set C(p) and when ancestry is settled.
`evaluate` implements it:
1. **Build C(p).** With a save record, a Git parent blob, an SQL read revision or a request precondition: the declared
   base alone. Otherwise read `x_core_replica_history` for the path: the newest `local` row (the local anchor) and every
   row after it; the last is B. If no `local` row is retained, or the history was trimmed past the anchor, ancestry is
   `Unknown(base-expired)`.
2. **Fetch bytes.** For each candidate: `x_core_replica_blobs`, else the store by hash through `SnapshotReader::read`
   under the replica pin ([Storage adapters 1 §2](storage-adapters-1.md)). A candidate whose bytes cannot be read makes
   ancestry `Unknown(base-expired)`.
3. **Compute O(c)** for every candidate with `merge3(c, L, R)` (rows 2–9 of the decision table; `L = c` or `R = c`
   short-cut to the one-sided rows). Candidates are evaluated newest first; evaluation stops at the first outcome that
   differs from the first, because ancestry is then uncertain.
4. **Settled** when every outcome is the same variant with the same bytes; otherwise `Uncertain`, with each candidate's
   outcome and result hash for the version proposal ([Replication §6](../spec/pkf-0.18-replication.md)).

**Cost.** At most 16 candidates per path (the history bound), each one merge of at most 8 MiB per input. The engine
records merge time and candidate count per path in its metrics ([Core r18 §16](core-r18.md)). In the ordinary case
(an edit after reloading the latest delivery) C(p) has one member and costs one merge.

**Collaborative documents.** When the store's state for the path is an open collaborative document, the replica
service hands the owner a whole-file input with the settled base and the merge result, or an uncertain base with its
candidates ([Replication §4](../spec/pkf-0.18-replication.md), [Collaboration §8](../spec/pkf-0.18-collaboration.md));
the owner never merges a file snapshot itself.

---

## 5. Carriers in practice

A **carrier** moves a folder's files between devices: iCloud Drive, Obsidian Sync, Syncthing, Dropbox, or Git when
every copy is a clone. [Replication §8](../spec/pkf-0.18-replication.md) owns what a replica may assume about a
carrier, verified delivery and carrier groups. This section is each carrier's **profile**: how the engine recognises
its conflict copies and scratch files, where device state may live beside it, which signals it gives, and what was
measured.

### 5.1 Carrier profiles

| Carrier | Conflict copies (pattern recognised) | Scratch names ignored | Device state beside it | Measured and documented behaviour |
|---|---|---|---|---|
| **Syncthing** | `<stem>.sync-conflict-<YYYYMMDD>-<HHMMSS>-<modifiedBy><.ext>`: `^(.+)\.sync-conflict-(\d{8})-(\d{6})-([A-Z0-9]+)(\.[^./]+)?$`; the original is `<stem><.ext>`. Conflict copies then propagate as ordinary files ([Syncthing: Understanding Synchronization](https://docs.syncthing.net/users/syncing.html)) | `.syncthing.<name>.tmp`, `~syncthing~<name>.tmp`, `.syncthing.<hash>.tmp` | `.plainkeep/` only with an evaluable `.stignore` line ([Core r18 §3](core-r18.md)) | Its watcher accumulates changes for 10 s and delays deletions by 1 min; full scans hourly by default; it rescans on modification time, size or permission changes. A deletion that wins a conflict against a modification renames the modified file to a conflict copy |
| **Obsidian Sync** | With **Create conflict file** (Obsidian 1.9.7+): `<name> (Conflicted copy <device> <YYYYMMDDHHMM>).md`: `^(.+) \(Conflicted copy (.+) (\d{12})\)\.md$` ([Obsidian Help: Troubleshoot Obsidian Sync](https://help.obsidian.md/sync/troubleshoot)) | — | `.plainkeep/`: it never syncs dot-folders | Default: Markdown conflicts merged with diff-match-patch, other files last-modified-wins, settings JSON merged key by key; a note created locally and a remote version arriving within a couple of minutes keeps the remote version without merging (same source). Recommended setting for a folder that is also a replica: **Create conflict file**, on every device (the setting is per device) |
| **Dropbox** | The editor's name, "conflicted copy" and the date added to the name ([Dropbox Help](https://help.dropbox.com/organize/conflicted-copy)); recognised as `^(.+) \((.+)'s conflicted copy (\d{4}-\d{2}-\d{2})(?: \(\d+\))?\)(\.[^./]+)?$` (`staged`: the exact form is not documented; the first run records it) | `.dropbox`, `.dropbox.attr`, `.dropbox.cache/` | `.plainkeep/` only with `com.dropbox.ignored` (or File Provider `com.apple.fileprovider.ignore#P`) set on it | "The last version saved will always appear as the conflicted copy" (same source) |
| **iCloud Drive** | None in the folder: conflicts are kept as alternative versions only the operating system shows (the item's unresolved-conflicts flag). They are repair evidence, never read as bytes | `.<name>.icloud` placeholders on systems without File Provider dataless files | Always outside the vault | Uploads dot-folders; exclusions work only if set before the first upload, and excluding an uploaded folder deleted it from every device (3 of 3). `-wal` and `-shm` uploaded separately, the `-wal` in the middle of an append. Upload state lags a write by up to 0.26 s and is never an acknowledgement. An atomic exchange works (8 of 8) because the provider follows the document id. Hard links make both names non-evictable. Eviction and download change `ctime`; a download shifted mtime by about 100 ns. Placeholders are `SF_DATALESS` (`proto/real/icloud/`). A Linux machine cannot be an iCloud client |
| **Git** | A file containing a complete conflict block is Hosts' `conflict-markers`, never a version | `index.lock`; `.git/` | `<git-dir>/plainkeep/` | A pulled file's parent blob is a declared base ([Replication §8](../spec/pkf-0.18-replication.md)). `merge=union` can hide a header conflict by putting the second header in the body. A source case collision deleted the other branch's note in the APFS experiment; collisions are checked before checkout or pull |

A conflict copy whose original exists is reported `carrier-conflict-copy` and becomes a version proposal on the
original ([Replication §8](../spec/pkf-0.18-replication.md)); the patterns above are matched on the file name only,
case-sensitively, after Files' name rules. A pattern that matches a name whose original does not exist is an ordinary
file.

**Obsidian itself** (`proto/obsidian/REPORT.md`, Obsidian 1.14.4): every write path rewrites the whole header; big
integers lose digits; `vault.process` merged 4 of 4 concurrent edits; `vault.modify` after a stale read overwrote; an
external write lost a race with Obsidian 1 time in 5. The bridge therefore writes through `vault.process` with the
precondition inside the callback and sends a save record for every save ([Hosts §2](../spec/pkf-0.18-hosts.md)).
Obsidian's command-line interface serves as an oracle in tests.

### 5.2 Two machines (`proto/sync2/REPORT.md`)

Two machines over a private network, 13 scenarios, all passing against r17's protocol:
- scenario 11: 160 rounds of concurrent edits, **0 lost writes**;
- restoring one side without starting a fresh session caused a **silent loss**. Hence every reconciliation ends with a
  digest comparison of the two sides, and a restored state is never reopened (§2.3);
- NFC and NFD spellings of one name arrived from APFS (§3.4);
- materialising a batch needs a crash journal: the write records of §2.1 are that journal;
- 1,000 records reconciled in 1.4 s, 10,000 in 13.1 s; an incremental edit cost about 1 KB on the wire.

The simulated carrier histories (4,200 histories without a scan write or an automatic id rewrite; 12 of 12
byte-identical replacements passing a hash-only precondition; 23 → 5 references following a copy, +420 attention
items) and the feature-log durability figures are [Replication §§2, 8](../spec/pkf-0.18-replication.md)'s evidence.

### 5.3 Verifying delivery

[Replication §8](../spec/pkf-0.18-replication.md) defines verified delivery: a fresh peer with no engine state
rebuilds the expected state from what a carrier delivered. The engine's probe, `plainkeep doctor --verify-delivery`
(`staged`):
1. On the source device, write a probe through ordinary checked writes: one note `plainkeep/probes/<probe-id>.md` with
   a random body and one proposal file naming it; record their raw hashes and the counter of the source member's newest
   durable feature-log segment.
2. On the target device, start an empty engine in a temporary directory against the carried folder, with no device
   state; wait until the probe note, the proposal file and that segment are present and hydrated, or until the route's
   expected interval passes.
3. Rebuild: apply the feature log, compare the applied operation ids and feature state with the expected coverage,
   list the proposals, hash the probe note. File delivery and feature-state delivery are recorded separately; a missing
   or unhydrated artefact leaves the route `delivery-unverified`.
4. Remove the probe through ordinary checked writes.

### 5.4 Route freshness

For each route the replica records the time of the last verified delivery (a probe, or an operation it saw arrive
from that device) and how many files it holds as placeholders (`x_core_replica_routes`). Agents and the person see
"phone route last verified at …", never just "synced". A route whose last verification is older than its expected
interval (default: 15 minutes for a direct route, 24 hours for a relayed one, `staged`) is reported `route-stale`,
and the copy is served marked stale. The topology acceptance run that qualifies a carrier combination is
[Core r18 §14](core-r18.md)'s; [Deployments 1 §3](deployments-1.md) automates it with §5.3's probe and these records.

**Diagnostics owned by this document**

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `inventory-unstable` | info | report | An inventory was discarded because `index.lock`, the context or the Git hint changed while it ran; it is repeated (§3.3) |
| `route-stale` | warning | report | A carrier route's last verified delivery is older than its expected interval; the copy is served marked stale (§5.4) |

---

## 6. Testing

### 6.1 Replication's fixtures

Every fixture of [Replication §9](../spec/pkf-0.18-replication.md) runs on a real folder with a real store (SQLite
and PostgreSQL), with the replica killed at every durable transition (each write-record state, each version state,
each acknowledgement) and recovered twice. Pass for all: **zero lost versions, zero silently discarded versions, zero
duplicated text, zero deletions from absence**. The round-13 findings map onto them:

| Finding | Fixture | What must hold |
|---|---|---|
| Fable C1, delayed save | `delayed-save`, three variants | Without a save record: C(p) = {F5, F9}, outcomes differ, a version proposal with both bases; with the bridge's save record: the clean merge against F5; after a reload: settled, submitted without review |
| Fable C2, deliberate restore | `deliberate-restore` through Git, SQL and a file copy | Never an echo (no write record matches); merged against the declared or single base, or a proposal; never overwritten by the next delivery |
| Astra C6, re-created file | `recreated-identical` and its reappearance variant | A new incarnation for a local create; `file-reappeared` and a proposal for a redelivered copy; nothing removed |
| Fable M1, crash after publication | `crash-after-publication` | C(p) = {pre, post}; no insertion applied twice |
| Carrier redelivery | `stale-redelivery` | A proposal, never a silent revert |

### 6.2 Engine tests

| Id | Scenario | Pass |
|---|---|---|
| W1 | Watcher overflow injected (a 16-entry inotify queue; FSEvents with `MustScanSubDirs` forced) during 1,000 edits | `reconcile-forced`; the result equals a rebuild |
| W2 | Sleep for an hour while a carrier delivers 500 files | Wake triggers a full reconciliation; equals a rebuild |
| W3 | `git checkout` of another branch, `reset --hard`, `stash -u` and a sparse change, each during a scan | `inventory-unstable`; the scan repeats; no half-written file becomes a version |
| W4 | In-place edits keeping size and restoring mtime | Caught by `ctime` (`size-mtime-trap`) |
| P1 | 1,000 evicted iCloud files | No download, no hash, no absence; all listed unavailable |
| N1 | NFC and NFD spellings of one name from two machines; case variants on APFS | A collision reported; no rename; nothing lost |
| S1 | A copied `replica.sqlite` opened on another machine | `state-restored`; not opened; a new replica id; every version kept |
| K1 | Kill between every two steps of a write record | Settlement by `pre` / `post` / other bytes; never a duplicated insertion |
| C1–C3 | Each carrier's conflict copy (Syncthing, Obsidian Sync with conflict files, Dropbox) | `carrier-conflict-copy`; a version proposal on the original; not published as a new note |

### 6.3 Merge engine tests

- **Vectors.** Every case of `vectors/replication/merge/` (the outcomes Replication pins: clean bytes, conflict, or
  the failing check), including `adjacent-insertions`, `header-block-list`, `terminators` and `bom`.
- **Properties**, on generated text with astral characters, combining marks, CRLF, lone CR, BOM and no final newline:
  `merge3(O, A, O) = A`; `merge3(O, O, B) = B`; `merge3(O, A, A) = A`; concatenated tokens return each input exactly; a
  clean result is valid UTF-8, contains only tokens of the inputs, and copies every byte outside changed hunks.
- **Differential**, against `git merge-file -p --diff-algorithm=myers` on a corpus of real note histories (Git
  repositories of notes; the benchmark vault's history): where git reports no conflict and the result passes
  validation, the bytes must be identical; where git reports a conflict, the engine must too; every disagreement is
  examined and either fixed or added as a vector. This test decides whether imara-diff stays (§4.3).
- **Spike C** ([Live 1 §7](live-1.md)): 1,000 histories with unique tokens through a lagging carrier; zero lost and
  zero duplicated.

### 6.4 Real carriers and the milestone proof

- **Real runs** on each carrier of §5.1 on two machines over a private network, repeating `proto/sync2/`'s 13
  scenarios against the replica protocol, and the topology acceptance run of [Core r18 §14](core-r18.md) for each
  recommended combination.
- **Model checking**: the write-record, version and bootstrap or quarantine state machines are model-checked with the
  kernel's ([Core r18 §17](core-r18.md)).
- **M8's proof**: delayed saves, deliberate historical restores, disappearing files, divergent binaries and expired
  cursors preserve every unresolved version; step 11 of the benchmark vault's journey ("resolve a delayed outside
  save") passes without loss.

---

## Changes from Core r17

**Changed**
- Carrier mode (r17 §7.1) becomes folder replication with its own state store (§2) and Replication's protocol; carriers
  are services a replica coexists with (§5), not the sync mechanism (R225).
- Outside edits at a live path merged against an inferred base (r17 §7.6) become evidence-driven reconciliation with
  the candidate base set (§4.5, R225, R228; fixes C1).
- Echoes are recognised by write records alone, never by byte equality (§2.2; fixes C2).
- A re-created file's identity comes from incarnations, never from equal bytes (§2.1; fixes C6).
- r17 §4.7's change detection keeps every measured rule (`ctime`, the Git hint, placeholders, scratch names) and
  feeds Replication's triggers (§3).

**New**
- The state store DDL (§2.1). The merge engine on imara-diff with Replication's validation (§4). Carrier profiles
  with conflict-copy patterns (§5.1). The delivery probe and route freshness (§§5.3–5.4). The test plan (§6). The
  codes `inventory-unstable` and `route-stale`.

**Removed**
- Live-document replication between members (r17 §7.10, R234), member locations and known states.
- Nearest-state base selection and the stale-save heuristic (R225).
- The topology qualification table (r17 §11.2) moves to [Core r18 §14](core-r18.md).
