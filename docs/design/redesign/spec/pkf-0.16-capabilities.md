---
doc: pkf-0.16-capabilities
title: "PKF 0.16 · Capabilities"
kind: spec
status: superseded
superseded_by: pkf-0.17-capabilities
supersedes: pkf-0.15
date: 2026-12-10
---
# PKF 0.16 · Capabilities

**Status:** superseded by [Capabilities 0.17](pkf-0.17-capabilities.md) · **Date:** 10 Dec 2026 · **Part of:** [PKF 0.16](pkf-0.16.md) · **Replaces:** [PKF 0.15](pkf-0.15.md) §§28–30 (Part IV) and Appendix B

**See also:** [PKF Essentials 0.16](pkf-essentials-0.16.md) · [Core r16](../engine/core-r16.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Page 32 · Round-ten review](../pages/32-advisor-review.md) · [Files](pkf-0.16-files.md) · [Operations](pkf-0.16-operations.md) · [Storage](pkf-0.16-storage.md) · [Hosts](pkf-0.16-hosts.md)

This part defines what changes how a vault is **carried between copies** or **stored beyond files**: `replication`
(carrier mode, supported; managed mode, experimental), and two reserved capabilities, `records` (dense data) and
writable bundles. It is for implementers of the `replication` claim (adoption level A4, an always-on node with sync),
and for anyone deciding whether a vault needs more than a carrier. An ordinary vault needs none of it: a carrier
(Obsidian Sync, iCloud, Git, Syncthing) moves its files, and every level from A0 to A5 reads and writes the same
logical vault ([Storage §2](pkf-0.16-storage.md)). MUST, SHOULD and MAY follow RFC 2119.

## 1. What a capability is

### 1.1 Capabilities and the write fence

A **capability** changes how a vault is stored or carried. A vault lists the capabilities it uses in its manifest's
`features` ([Files §4](pkf-0.16-files.md)). An implementation that does not implement a listed capability opens the
vault **read-only** and says why (Files §4's write fence). A reserved capability (§§3–4) has no specification in 0.16,
so no implementation can implement it: a vault that lists one is read-only everywhere until the capability is
specified.

A capability never changes what a note is, never mints ids by itself, and never weakens a rule of
[Files](pkf-0.16-files.md) or [Operations](pkf-0.16-operations.md). Every move between adoption levels stays a lossless
transfer ([Storage §7](pkf-0.16-storage.md)), whatever capability a vault uses.

### 1.2 Terms

| Term | Meaning |
|---|---|
| Carrier | A program that moves a vault's files between copies and owns their paths and bytes: Obsidian Sync, iCloud Drive, Git, Syncthing, Dropbox (§2.5) |
| Member | One copy of the vault that takes part in replication: a device, or a server (§2.2) |
| Node | An always-on member of kind `server` that agents reach ([Core r16 §11.2](../engine/core-r16.md)) |
| Applying member | The one member that applies carried proposals to the person's notes (§2.3) |
| Operation | One recorded change of feature state (carrier mode) or of a record (managed mode) in a member's log (§2.4) |
| Frontier | The last accepted operation of a member, agreed by the others (§2.2) |

### 1.3 Claims and diagnostics

| Claim | Part | Meaning |
|---|---|---|
| `replication` | Capabilities | Carrier mode (§2.5) with members, the applying member, the feature log and delivery verification. A claim that also states `mode: managed` implements §2.6 and says it is experimental |

`records` and writable bundles have no claim while they are reserved.

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `replication-fork` | error | refuse | A member id has two valid segments for one counter, valid segments it never wrote, or a peer acknowledging more of its log than it has; the id is fenced and the device rejoins as a new member (§2.4) |
| `state-restored` | error | refuse | Device state was restored or copied from another member (the machine-local marker disagrees); it is not opened, and the copy rejoins as a new member (§2.2) |
| `segment-invalid` | warning | report | A segment's trailer or name hash fails; it is ignored, deleted on recovery and republished from the outbox (§2.4) |
| `beyond-frontier` | warning | refuse | An operation of a retired member lies beyond its agreed frontier; it is kept as evidence (§2.2) |
| `delivery-unverified` | info | report | Feature-log delivery over this carrier route has not been verified by an empty-peer rebuild (§2.5) |
| `applier-contested` | error | hold | Two members claim the applying role; proposal application is fenced until a person chooses (§2.3) |
| `outcome-unauthorised` | warning | refuse | A proposal outcome was recorded by a member that was not the applying member for that term; it is kept as evidence (§2.3) |
| `bundle-not-admissible` | warning | refuse | Managed mode: a bundle cannot be admitted (§2.6.2) |
| `conflict-copy` | info | report | Managed mode: a sibling value is shown as a conflict copy beside the note (§2.6.5) |
| `tombstone-reappeared` | warning | hold | Managed mode: an old copy reappeared under a live tombstone (§2.6.3) |
| `copy-unexplained` | warning | hold | Managed mode: a copy the log does not explain (§2.6.7) |

`conflict-markers` (a Git conflict block in a note) is owned by [Hosts §3](pkf-0.16-hosts.md); `id-contested` and
identity holds by [Files §12](pkf-0.16-files.md).

## 2. `replication`

Copies of a vault (two machines, a phone, a node) converge. This capability fixes **what** copies record and agree
on. How they move it is the engine's ([Core r16 §7](../engine/core-r16.md)).

### 2.1 Two modes

| Mode | Manifest | Status | Who moves note and asset bytes |
|---|---|---|---|
| **Carrier mode** | `files_sync: carrier` (the default) | **Supported**; used at A4 | The carrier, which **owns** their paths and bytes. Plainkeep's log carries only feature state that files cannot carry (§2.5) |
| **Managed mode** | `files_sync: plainkeep` | **Experimental**, no milestone | The engine carries explicitly admitted records through its log and an object transport (§2.6) |

The manifest keys this capability defines ([Files §4](pkf-0.16-files.md)): `files_sync` (`carrier` by default,
`plainkeep` for managed mode), and `retire_after`, the days after which a member not heard from may be retired (§2.2;
default 90).

**One write authority between storage forms.** The folder encoding and the objects encoding
([Storage §§4–5](pkf-0.16-storage.md)) are not replicas of each other in 0.16. A vault has one live form at a time; a
transfer pins the source, verifies the destination and switches write authority with fencing
([Storage §7](pkf-0.16-storage.md)). A folder and an objects store that both accept disconnected changes would need
managed mode. Carrier mode plus proposals ([Operations §6](pkf-0.16-operations.md)) plus the objects store cover the
adoption levels A0–A5.

Device-state placement for each carrier (inside the vault only where every replicating service is known to exclude it;
outside it for iCloud; in the Git directory for a Git checkout) is Core's ([Core r16 §3](../engine/core-r16.md)).

### 2.2 Members

Each copy that replicates is a **member**, recorded in `plainkeep/members/<member-id>.md` with its kind (`device`,
`server`; an always-on server that agents reach is a node), its portable context id and its state, `active` or
`retired`.

- A member id is drawn from a random source when the copy joins. A join counts only if the sponsoring member's `join`
  operation is within that sponsor's accepted operations.
- **Retiring a member is a ceremony**: every other active member must be reachable and in sync, so all of them agree on
  the retiree's last accepted operation (its **frontier**). Operations beyond the frontier are refused everywhere and
  kept as evidence (`beyond-frontier`). With two members, retirement is unilateral; two devices retiring each other is
  a **fork** that halts both until a person chooses.
- A retired member, a member whose log forked (§2.4), and a member whose state was restored or rolled back all
  **rejoin as a new member**; their unpublished operations are imported as candidates, and the copy rebuilds its view
  of the vault. A copy of device state made by another member (copied by a service, or restored from a backup) is never
  opened: a machine-local marker kept outside the vault records the last counter this member used, so a restored state
  is caught before it reuses one (`state-restored`).

### 2.3 The applying member

Exactly one active member is the **applying member** at a time: the one that applies carried proposals
([Operations §6](pkf-0.16-operations.md)) to the person's notes, through its bridge when Obsidian is open
([Core r16 §4.6](../engine/core-r16.md)). Its member record says `applies_proposals: true` and carries the role's
**term**, a counter that increases by one on every change of applying member.

- **Proposals and outcomes are files** under `plainkeep/proposals/` (Operations §6), carried like any other file. An
  outcome names the member that recorded it and the term it held. An outcome from a member that was not the applying
  member for that term is refused and kept as evidence (`outcome-unauthorised`).
- Two members that both claim the role fence proposal application until a person chooses (`applier-contested`).
- **Changing the applying member** is a handoff: the current applying member stops applying, records the outcomes it
  has, and writes a member-record operation that names its successor, the new term and its last outcome. The successor
  starts only after it holds that operation and every outcome up to it. The successor presents the new term at every
  write, and a store, bridge or provider that has seen the new term refuses the old one
  ([Core r16 §§4.6, 6.3](../engine/core-r16.md)).
- **A member that is lost cannot hand off.** It is retired by the ceremony of §2.2, which fixes its frontier. Its
  proposals without an outcome within that frontier are **held** for a person to reconcile against the files, and are
  never applied again automatically. Faster failover is not offered in 0.16: it is part of managed mode's entry
  conditions (§2.6.1).

Carried acceptance (who accepted which reviewed plan, bound to the proposal's uid, targets, preimages and exact plan)
is defined by [Operations §6](pkf-0.16-operations.md).

### 2.4 Operations, segments and forks

Each logged change is an **operation** in its author's log, `plainkeep/log/<member-id>/`. The operations are:

| Operation | Mode | Records |
|---|---|---|
| `join`, `retire` | both | Membership (§2.2) |
| `role` | both | A member-record change: the applying member and its term (§2.3) |
| `contest`, `resolve` | both | An identity hold and its resolution ([Files §12](pkf-0.16-files.md)); `resolve` also ends a managed conflict (§2.6.5) |
| `delete` | both | In carrier mode, an explicit delete confirmation for a known id; in managed mode, a delete of an admitted record |
| `request`, `revoke` | both | Module requests, grants and revocations ([Files §14](pkf-0.16-files.md), [Core r16 §6.2](../engine/core-r16.md)) |
| `create`, `put`, `move`, `restore`, `revert` | managed | Record values (§2.6) |

- **An operation is identified by its uid: its dot `(member, counter)` and the hash of its canonical bytes.** Causal
  contexts name operations by uid. Identifying them by dot alone, as in 0.7, made two operations that shared a dot
  indistinguishable after a fork: two copies diverged while their digests reported agreement.
- Every operation carries its **causal context**: the uids of the values it supersedes. A save, and a revert, supersede
  only the value they were made from. An identity resolution names the accepted hold evidence it addresses and the
  candidates it resolves (Files §12). Concurrent incompatible resolutions remain held until an explicit decision covers
  the competing choices.
- **The wire format is versioned** ([Core r16 Appendix C](../engine/core-r16.md)): canonical bytes (RFC 8785), maximum
  operation size (1 MiB) and segment size (8 MiB), counter ranges, and segments
  `<counter-start>-<counter-end>-<hash8>.pkj` written aside as `.part`, flushed where the host can flush, renamed, and
  ending in a trailer with the count, the SHA-256 and the hash of the member's previous segment. Naming a segment by its
  counter range makes republication idempotent. A reader ignores `.part` files and any segment whose trailer or name
  hash fails (`segment-invalid`), and never stops on one.
- **Peer repair**: any member that applied a verified segment may republish it verbatim into the author's folder; the
  bytes are identical, so a carrier has nothing to resolve.
- **Forks.** A member that finds two valid segments for one of its dots, valid segments under its own id that it never
  wrote, or a peer acknowledging more of its log than it has, **fences** that member id (`replication-fork`): both
  branches are kept as evidence, the id writes no more, and the device rejoins as a new member. The machine-local
  marker (§2.2) catches a restored state before it can reuse a counter; a restored virtual machine, whose marker was
  restored too, is caught by the fork rule.

### 2.5 Carrier mode (supported)

**The carrier owns note and asset paths and bytes.** It delivers creates, edits, moves and deletes. Plainkeep's log
carries only feature state: identity holds and resolutions, explicit delete confirmations for known ids, module
requests and revocations, membership, and the applying member's role. Proposals and their outcomes travel as files
(§2.3). A receiving peer reads Markdown changes from the carrier. It does not apply Markdown mutations from the
feature log.

Carriers: Obsidian Sync, iCloud Drive, Syncthing, Dropbox and Git (as a carrier when every copy is a clone; its rules
are in [Hosts §3.10](pkf-0.16-hosts.md)). Which carrier combinations are qualified for a topology, and the acceptance
run that qualifies one, are Core's ([Core r16 §11.2](../engine/core-r16.md)).

**Absence.** A complete local scan can establish that a path is missing on this device. It cannot establish deletion
or absence elsewhere. A placeholder gives no evidence of the current header, id or deletion. A remembered id may hold a
local action while the file is unavailable; it cannot serve as the second observed header in a shared contest. An
unreadable file is present and unreadable. A foreign file with the same id remains a candidate in a contest.
Conflicting or late carrier bytes remain as delivered until the person makes a checked repair. Nothing is deleted
because it is missing somewhere: only an explicit delete deletes.

**Identity holds.** An identity hold persists through local absence. On receiving a resolution before its checked
header changes, keep the hold and wait for those headers. On receiving the headers first, keep the hold until the
resolution arrives. Require all named postimages and a single current keeper. A mismatch, an unhydrated candidate or a
reused path keeps the hold open. An unlisted duplicate that arrives after confirmation reopens the hold. An explicit
delete confirmation reports the observed intent, never global removal: it cannot authorise deletion of a file on a
receiving peer.

**Verified delivery.** A carrier has verified feature-log delivery only when a fresh peer with no local engine state
has rebuilt the expected state using segments and checkpoints obtained through that carrier: compare the applied
operation ids and the resulting feature state. Publication on the first peer and a visible shared directory do not
establish delivery. An omitted or unhydrated segment leaves delivery unverified (`delivery-unverified`). File delivery
and feature-log delivery are measured separately: the carrier may deliver a note while its feature state is still
missing, and a probe that arrives in the log proves nothing about a note's bytes. A Markdown citation is carried with
its containing file and can be lost in a carrier conflict.

**History** kept by Git on a node under another carrier is not a carrier ([Storage §9](pkf-0.16-storage.md),
[Hosts §3.10](pkf-0.16-hosts.md)).

### 2.6 Managed mode (experimental)

**Status.** Managed mode is an experimental capability with **no milestone**. No implementation is expected to claim
it in 0.16. Its rules are kept complete enough to resume the work, with the measurements that shaped them. A person
moves from carrier to managed mode only by an explicit change of mode with its own admission (§2.6.2), never as a side
effect of adding a node.

#### 2.6.1 Entry conditions

Managed mode is not built until each of these holds, with a fixture:

1. **Role generation and frontier.** Every change of applying member carries a monotonic term and the exact accepted
   frontier; receivers validate old outcomes against them, so a delayed outcome of a former applier that arrives after
   a handoff is refused.
2. **Canonical records for proposals, per-step outcomes and role transfers.** Checkpoints hold pending and terminal
   proposal uids, per-step receipts, the owner's term and the frontier; in-flight work is drained at handoff. A crash
   after step one of a two-step plan leaves a recorded partial outcome, never a silent one.
3. **Loss of the applying member.** Proposal application freezes until the old member is **effectively fenced** and
   its uncertain effects are reconciled; a successor is promoted only after the fence holds. A partitioned former
   applier can otherwise still publish Markdown through a carrier.
4. **Fencing at the point of effect.** Every writer presents its term, and the store, the bridge and every provider
   refuse a stale term ([Core r16 §§4.6, 6.3](../engine/core-r16.md)). A lease on the node cannot stop a disconnected
   Mac.
5. **Bound acceptance.** A carried proposal's acceptance is bound to its uid, the reviewed targets, the preimages and
   the exact plan; any change needs fresh consent ([Operations §6](pkf-0.16-operations.md)).
6. **Authenticated members**: keys in member records, so an applying member can verify who made a proposal.
7. **Demand.** The carrier-mode field trial ([Core r16 §§11.2, 14](../engine/core-r16.md)) has run and shows a need
   that carrier mode, proposals and the objects store do not meet.
8. **Its own claim and vectors**: the managed-mode histories (`proto/review5/sync/`, `proto/review4/`) migrated to the
   kit, and the merge-strategy names of mdbase's concurrent-edits profile (`max`, `min`, `union`, `conflict`)
   considered for header keys.

#### 2.6.2 Who carries what

In `files_sync: plainkeep` the engine carries operations and active file bytes through the log and an object
transport.

- **Admission is explicit.** A person approves which records enter the managed profile. Bundles are not admissible
  (`bundle-not-admissible`); they stay carrier files. A preview lists the records and assigns required ids where needed
  ([Files §12](pkf-0.16-files.md)). An existing or newly assigned id alone leaves the note outside the managed profile
  until approval. An admitted record has a verified id.
- **A causal base only from a writer that knew it.** A `put` carries the value it supersedes only when the engine or
  the bridge actually read that value. Finder, vim, Git and every other writer that is not integrated never carry a
  base: their bytes become a sibling, never an overwrite. Looser rules ("the last bytes the engine saw") lost writes
  when a stale editor buffer saved, in 4 to 9 of 300 test histories.
- **Assets** travel as content-addressed objects: a file not yet fetched is *unavailable*, and is verified by size and
  digest when it is.

#### 2.6.3 Absence

The first managed profile logs a delete only for explicit intent: a checked delete command or a bridge-confirmed user
delete supplies the admitted id and the observed causal bases. An id outside the approved managed set cannot produce a
managed tombstone. A stable absence, a missing folder and a placeholder cannot create a tombstone. An old copy that
reappears under a live tombstone stays held for inspection (`tombstone-reappeared`); restore or delete it through a
checked operation.

#### 2.6.4 How values combine

| Part | Combines as |
|---|---|
| A header key | Keeps every concurrent value; a value whose context covers them replaces them all |
| A **coupled unit** | One register: `kind` with the properties scoped to kinds; each sealed section with `sha256`; `file` with `file_sha256`, `media_type` and `bytes` ([Conventions §5](pkf-0.16-conventions.md)) |
| The body | Concurrent bodies are all kept |
| An `append_only` section | The union of its lines, each identified by its trailing ` ^id`, ordered by leading date or time, then id |
| **A canvas, a drawing** (JSON Canvas, Excalidraw) | **One whole-document value**; concurrent versions are siblings. Per-node merging produced 1,017 invalid canvases in 2,500 random histories (215 dangling edges); whole documents produced none, and ended with 2 to 4 siblings in most of them, which a person resolves |
| Existence | `create`, `put` and `move` keep a note alive; a `delete` removes the values it names; a value it did not see survives it; a `restore` supersedes the delete it names |
| An owned file | Its bytes behave like a body |

After combining, the record is **validated**; a combined record that would be invalid is a record-level conflict.

#### 2.6.5 What a copy shows, and how conflicts end

What a copy shows is a pure function of the combined values, identical on every copy.

- **Each value has a depth**: one more than the deepest value it supersedes. A copy shows the deepest, and among
  equals the greatest by canonical rendering (header keys) or by SHA-256 (bodies), so a person who fixes a typo in the
  shown version keeps seeing their edit.
- Every other value is a **sibling**, shown as a conflict copy beside the note (`conflict-copy`), named
  `<name> (conflict <sid>)`, with `conflict_of: "[[<name>]]"`, the id `<id>--<sid>`, and `conflict_from: <member>`
  **only** when an authoring dot establishes where it came from (a carrier's conflict file never gets one, and device
  names are not written into shared metadata). `sid` is the first 16 hex characters of the value's SHA-256, extended
  by 4 while it collides. The conflict name must be portable ([Files §8](pkf-0.16-files.md)).
- **Saving resolves nothing.** A conflict ends only through `resolve`, which names the siblings the person saw.
  Deleting a conflict copy through the engine is a resolve; a conflict file removed by a cleaner or a sync exclusion
  is not.

#### 2.6.6 Checkpoints and pruning

- A **checkpoint** is a set of chunks of at most 4 MB **decoded**, applied value by value as they decompress, with a
  manifest naming each chunk's hash and its coverage: the uids it contains. A checkpoint holds live values, removal
  context, tombstones, membership, revocations, and identity holds with pending or verified resolution evidence.
- **The loaded image** of a copy is the newest verified checkpoint of each member, plus every retained operation
  outside its coverage.
- **Custody.** A member takes custody of a checkpoint when it holds it durably, and releases custody of one only when
  it holds a newer checkpoint that covers it. **Segments are pruned once a checkpoint that covers them is in the
  custody of one durable, active peer**; members that lag behind fill their gaps from that checkpoint. A phone never
  counts as a custodian, so a vault of phones alone never prunes. In 0.7, pruning waited for receipts from every
  member, which almost never happened (16 compactions in 3,000 histories), and a receipt from a phone that then lost
  its snapshot lost 250 of 250 rows; with custody, compaction ran tens of thousands of times and lost nothing.
- **A save has four states**: *written*, *durable*, *received* by a peer, and *checkpointed* (inside a checkpoint in a
  durable peer's custody). *Durable* means the file's bytes **and its name** reached the medium: on Linux the file and
  the directories its rename touched were fsynced (on btrfs a file fsync does not make a rename durable: acknowledged
  steps came back after simulated power cuts until the directories were synced); on macOS a full flush
  (`F_FULLFSYNC`) and the same directory syncs. A host without a flush (Obsidian's mobile adapter has none) promises
  *written*, and says so, as does any vault on FAT32 or exFAT, which lost acknowledged data under every variant of the
  power-loss test. Without the directory sync, acknowledged segments were missing after simulated power cuts in 79 of
  111 (ext4), 34 of 50 (XFS) and 93 of 124 (btrfs) states; with it, in none of 401.
- **Segments and checkpoint chunks are written as `<name>.part`** and renamed; readers never open a `.part` file. On an
  iPhone, 23 kills (8 in the middle of a write) never tore a final name.
- **Agreement**: copies exchange a digest of their causal state, tombstones included; a mismatch triggers an exchange
  of checkpoints.
- A retired member's segments are removed under the same custody rule.

#### 2.6.7 Moves and late edits

A move is a value in the log, like any other. A folder renamed by the person is one plan of verified moves; nothing
waits for a phone in a drawer. What makes it safe is that every carried note has an id and every move remembers where
the note was (tested in `proto/review5/sync/`; S1, S3 and S4 name the amendments the tests made).

**The `former` chain** (S1). Every move of a note carries `former`: the note's earlier paths, each with the SHA-256 of
the bytes moved away from it (at most 16, oldest dropped first), copied forward by every later move and kept in
checkpoints. A file whose id names a live note and that sits at a path in its `former`, or at the destination of a
concurrent move, is judged against the note's copy at its current path:

- bytes equal to the hash recorded **for that path**, or to the current copy: a **stray** (an old copy came back);
- otherwise, when the current copy still has the bytes recorded for that path: an **edit** of the note, applied at its
  current path (an offline device saved the old file after the move);
- otherwise: a **sibling** (§2.6.5), because both sides changed.

In every case the stray path is cleared through custody. The base is the hash recorded for that path, not the note's
current base, or an edit made between two moves would be overwritten. Measured: 50 notes moved from `docs/` to
`wiki/` while a phone held 5 offline edits at `docs/`: without `former`, every edited note twice on every replica; with
it, 0 duplicates, 0 old paths, 0 lost; A→B→C offline, four months offline with compaction, and concurrent renames in
both directions were all clean. 0.9's rules applied to plain moves left 15 silent duplicate ids for 5 late edits; with
the `former` chain, 200 random histories had 0 violations and 0 silent duplicates. **Concurrent moves of one note** are
combined like any other value (§2.6.5): the shown location wins, the other path is cleared.

A copy the log does not explain is held (`copy-unexplained`). Authenticated move evidence can identify a managed
stray under the rules above. Scan counts and attention display are Core policy.

**Size** (S4). A plan's outbox spans as many consecutive segments as it needs, and a peer may apply part of a move
plan before the rest; each move is judged per note. A delete lists the hashes of the note's last 32 values and its
live siblings, not every hash ever seen.

#### 2.6.8 Defaults that age out

Closing an attention item is engine policy. It changes no file, identity hold or replica state. Each resolution or
delete still requires its own explicit operation.

### 2.7 Evidence

Carrier histories (`proto/review6/carrier/`: 15 scenarios and 14 batches of 300 random histories over six modelled
carriers; round-seven checks in `proto/review7/carrier/`), operation logs with forks, rewinds, carrier exclusions,
phone kills and compaction (`proto/review4/`), and the managed-mode histories (`proto/review5/sync/`) are the vectors
of this capability. They migrate to the kit's `vectors/capabilities/replication/`; the managed-mode ones stay
non-normative while managed mode is experimental. Live carrier verification needs a fresh peer (§2.5).

## 3. `records` (reserved)

### 3.1 What is reserved

The capability name `records` is reserved for **dense data**: large sets of records that are imported or generated and
queried as data (saved posts, transactions, measurements, logs), where editing each one in a Markdown editor is
secondary. In 0.16 every record is a note ([Files §5](pkf-0.16-files.md)), and SQLite is Core's rebuildable index
([Core r16 §8](../engine/core-r16.md)), never an authority. A vault that lists `records` is read-only (§1.1).

### 3.2 The candidate

The candidate design is **sharded JSONL in the vault, with SQLite as an index**:

- a type that opts in keeps its records in shard files inside the vault (for example one shard per month or per key
  prefix), one record per line, each line the canonical JSON (RFC 8785) of the record's key, header and body, lines
  sorted by key;
- shards are ordinary files: the carrier moves them, Git versions them, a person can open one in any editor, and
  Storage transfers them byte for byte ([Storage §7](pkf-0.16-storage.md));
- the engine's SQLite index is rebuilt from the shards, like every index.

Open questions the candidate must answer: a carrier's conflict copy of a shard needs a **line-level merge by key**
that keeps both lines of a conflicting record; each line's key must come from the data (an external id or a
deterministic id, [Files §12](pkf-0.16-files.md)), since no storage step may mint an id; and a link into a shard record
is not something Obsidian can open, so how a note refers to one is undecided.

### 3.3 How it will be decided

`records` is specified only against a **measured workload**, with a named consumer: the number of records, their
write rate, the queries they need and their latency budget, and how the same set behaves as notes plus an index (file
count in Obsidian and the carrier, scan and rebuild time) against shards. It must keep every guarantee of the suite: A0
readability, the independence test ([Storage §6](pkf-0.16-storage.md)), lossless transfer, no minted ids, refusal
rather than guessing. It gets its own claim, its own vectors and a failure fixture for a carrier conflict on a shard.

### 3.4 Why 0.15's tables were retired

0.15 had a `tables` capability: records of a type with `storage: table` were authoritative rows in a device-only SQLite
database (`vault.sqlite`), with the `tables/2` schema of Appendix B, a write guard, an inbox for other tools, and
transitions to move a type between files and rows. All of it is retired:

- **`tables/2` could not be the database side of a round trip.** Every row needed a `pk_` id, so storing a folder in it
  would mint ids; and it stored the header as canonical JSON and a canonical body, losing comments, quoting, key order,
  BOMs and line endings. The objects encoding and its index schema `pkf-store/1` ([Storage §5](pkf-0.16-storage.md),
  App. S) replace it: the bucket holds the bytes, the database is an index with a nullable id.
- **Authoritative rows in a hidden device-only database** were PKF's least interoperable part: invisible to Obsidian and
  every editor, shared between copies only as `.pkj` log segments, readable by another program only through a guarded
  schema.
- **The guard** (triggers calling `write_through_pk_inbox()`, an innocuous function only the engine registered) and the
  schema verification and repair it needed stopped accidents, not tampering, and existed only because the database was
  authoritative.
- **The inbox** (`pk_inbox`, `pk_tokens`, `pk_status`) needed an engine to drain it, with intake off by default.
- **Transitions** needed a cohort of members to promise, a coordinator and its successor, and a vault epoch; in carrier
  mode a conversion hid the type's notes from editors during its cutover, and a type moved to rows left Obsidian's link
  inventory (`row-target-in-link`).

What carries forward: SQLite as Core's index; exact decimals never passed through a binary float in any database
projection (in 0.7, `json_extract` turned `12345678901234567890` into a float; SQLite 3.42 could return NULL for an
exact number under a key with an embedded double quote); external ids ([Files §12](pkf-0.16-files.md)) without the
`pk_external` table; format upgrades as previewed plans ([Suite §6](pkf-0.16.md)) instead of transitions; renaming and
merging types, retyping and moving notes as plans ([Types §9](pkf-0.16-types.md)), as in 0.15. The retired work's
evidence stays for reference: `proto/review7/tables/` (the executable `tables/2` DDL and views; 24 inbox vectors with no
wrong result; revision and id vectors identical in Python and Node; every tampering case refused at open;
`SQLITE_INNOCUOUS` working in Rust with `trusted_schema` off) and `proto/review4/transitions/` (1,000 random histories,
333 abort-heavy and 480 with crashes at all 12 phases, 0 violations; the cutover-first conversion converted 45 of 45
under a steady writer).

## 4. Writable bundles (reserved)

### 4.1 Bundles in 0.16

A bundle is a folder whose main file (`SKILL.md`) makes it one record ([Types §8](pkf-0.16-types.md)). In 0.16 bundles
are **recognised read-only** from M2: an implementation identifies them, computes their tree hash
(`pkf-tree/2`, [Storage §3](pkf-0.16-storage.md)), keeps their members out of record targeting, and carries them in
transfers like any entries. **Every bundle move, rename, archive, delete or member edit an implementation would make is
a proposal** ([Operations §6](pkf-0.16-operations.md)) that a person carries out in a host (Finder, Obsidian, Git); the
implementation then observes and re-verifies the result. Bundles are not admissible to managed mode (§2.6.2).

### 4.2 What the capability would add

Whole-folder writes (move, rename, archive, delete) and member edits made by an implementation itself, under a
tree-hash precondition, through private same-volume custody: the folder is renamed into custody, verified there, and
published to its destination (0.15 §19.1, Core r15 §4.3).

### 4.3 Entry conditions

Writable bundles are not specified until each of these holds, with a fixture on every platform claimed:

1. **Exclusion of competing writers.** A process can write through an open descriptor, a memory mapping or an external
   hard link after custody verification, and a script can change after verification and before publication; a negative
   holder scan cannot prove exclusivity. A whole-folder write needs a host-backed exclusion or an immutable, verified
   publication route; otherwise the move stays a proposal.
2. **Custody verification.** Check the captured root instance and hidden bytes, hold external aliases (hard links),
   and journal identities across both renames.
3. **The destination recheck** dropped in r15 is restored: recheck the destination before publication, and recheck
   after publication, keeping any late change as contested evidence.
4. **Recovery** verifies the root instance and contents before declaring a destination complete.
5. **Portable mode evidence**: the execute bit comes from the pinned manifest, and a destination that cannot record
   modes reports the tree hash unverifiable ([Storage §3](pkf-0.16-storage.md)).
6. **Approval persistence and scope** for bundling and unbundling are specified, so a fresh peer reaches the same
   classification as a peer that saw the approval.
7. **Obsidian-open bundles**: a move while Obsidian has the vault open stays a proposal until the bridge proves the
   checks above inside the host ([Core r16 §9](../engine/core-r16.md)).
8. **Its own claim and vectors**: bundle eligibility (forbidden, competing, nested, pending), main-file targeting, and
   custody crash and race histories.

## 5. Changes from 0.15

**Changed**

- Part IV is this part; §28 is §2 (R98).
- Carrier mode is the supported mode, used at A4; its feature log no longer carries table rows or transitions (R131,
  R132).
- Managed mode (0.15 §§28.4–28.10, now §2.6) is experimental with no milestone; its rules are kept, condensed, with the
  round-ten failover and fencing findings as entry conditions (§2.6.1) (R132, R137).
- Proposals and outcomes are files under `plainkeep/proposals/`, not `propose` and `outcome` log operations; the
  applying member carries a term and an outcome names it (R118, R137).
- The vault-level relation between the folder and objects encodings: one live form, transfer with fencing (R120, R122).
- Git's carrier rules (branch switches, preflight, merge policy) moved to Hosts §3.10; history on a node to Storage §9
  and Core §7; device-state placement per carrier to Core §3 (R98, R127).
- `conflict-markers` is owned by Hosts §3 (R127).
- Bundles: read-only recognition in Types §8; writable bundles reserved with the round-ten custody rule as entry
  condition (§4) (R114).

**New**

- Diagnostics registered with codes: `replication-fork`, `state-restored`, `segment-invalid`, `beyond-frontier`,
  `delivery-unverified`, `applier-contested`, `outcome-unauthorised`, `conflict-copy`, `tombstone-reappeared`,
  `copy-unexplained`; `bundle-not-admissible` keeps its 0.15 meaning (R100).
- `records` reserved, with its candidate design and how it will be decided (R131).
- Reserved capabilities make a vault read-only everywhere (R131, R114).

**Removed**

- 0.15 §29 `tables` in full: `storage: table`; `vault.sqlite` as an authoritative store; §29.1 schema (`records`,
  `pk_folders`, `pk_external`, `pkf_meta`, generated `type`/`kind`/`status` columns); §29.2 the guard
  (`write_through_pk_inbox()`, `SQLITE_INNOCUOUS`, `trusted_schema`) and the inbox (`pk_inbox`, `pk_status`, intake
  policy, idempotency per principal); §29.3 tokens (`pkt2.t`, the `pkf-row-precondition/1` row byte hash); §29.4
  verification and repair (R131).
- Appendix B `tables/2` in full: the DDL, the guard triggers, `pk_tokens`, `pk_status`, `pk_fields`, `pk_fields_exact`,
  the generated `t_<type>` and `t_<type>_exact` views and their naming rules, `application_id` `PKF1` (R120, R131).
- 0.15 §30 transitions in full: transition records in `plainkeep/transitions/`, the `transition` operation, the vault
  `epoch` and its manifest key, one lineage per vault, cohorts and promises, coordinator succession, phases, abort, the
  carrier-mode conversion, `format: migrating`, `row-target-in-link` (R131).
- Part IV's terms Encoding, Epoch and Transition (R131).
- From §28: table rows in carrier-mode logs and checkpoints; the `propose` and `outcome` operations (R118, R131).
- Table vectors and transition histories as normative conformance vectors; they remain as archived evidence (R101,
  R131).
