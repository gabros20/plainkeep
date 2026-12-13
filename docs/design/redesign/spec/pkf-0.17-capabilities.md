---
doc: pkf-0.17-capabilities
title: "PKF 0.17 · Capabilities"
kind: spec
status: superseded
superseded_by: pkf-0.18
supersedes: pkf-0.16-capabilities
date: 2026-12-10
---
# PKF 0.17 · Capabilities

**Status:** retired in [PKF 0.18](pkf-0.18.md); its rules moved to [Records](pkf-0.18-records.md), [Replication](pkf-0.18-replication.md) and [Collaboration](pkf-0.18-collaboration.md) · **Date:** 10 Dec 2026 · **Part of:** [PKF 0.17](pkf-0.17.md) · **Replaces:** [Capabilities 0.16](pkf-0.16-capabilities.md)

**See also:** [PKF Essentials 0.17](pkf-essentials-0.17.md) · [Core r17](../engine/core-r17.md) · [Page 37 · Decisions](../pages/37-live-editing-decisions.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Files](pkf-0.17-files.md) · [Operations](pkf-0.17-operations.md) · [Storage](pkf-0.17-storage.md) · [Hosts](pkf-0.17-hosts.md)

This part defines what changes how a vault is **carried between copies** or **stored beyond files**: `replication`
(carrier mode, supported; live-document replication, experimental), and two reserved capabilities, `records` (dense
data) and writable bundles. It is for implementers of the `replication` and `live-replication` claims (adoption level
A4, an always-on node with sync, and A5, the hosted service with members that keep their own copies), and for anyone
deciding whether a vault needs more than a carrier. An ordinary vault needs none of it: a carrier (Obsidian Sync,
iCloud, Git, Syncthing) moves its files, and every level from A0 to A5 reads and writes the same logical vault
([Storage §2](pkf-0.17-storage.md)). MUST, SHOULD and MAY follow RFC 2119.

## 1. What a capability is

### 1.1 Capabilities and the write fence

A **capability** changes how a vault is stored or carried. A vault lists the capabilities it uses in its manifest's
`features` ([Files §4](pkf-0.17-files.md)). An implementation that does not implement a listed capability opens the
vault **read-only** and says why (Files §4's write fence). A reserved capability (§§3–4) has no specification in 0.17,
so no implementation can implement it: a vault that lists one is read-only everywhere until the capability is
specified.

The write fence binds PKF implementations, which read the manifest. Hosts that do not read it (Obsidian without the
plugin, any Markdown editor, Git) keep editing files; under live-document replication their saves are **outside
edits** that a member merges (§2.6.6), and in carrier mode they are carrier changes (§2.5).

A capability never changes what a note is, never mints ids by itself, never writes CRDT data or document ids into a
note, and never weakens a rule of [Files](pkf-0.17-files.md) or [Operations](pkf-0.17-operations.md). Every move
between adoption levels stays a lossless transfer ([Storage §7](pkf-0.17-storage.md)), whatever capability a vault
uses.

### 1.2 Terms

| Term | Meaning |
|---|---|
| Carrier | A program that moves a vault's files between copies and owns their paths and bytes: Obsidian Sync, iCloud Drive, Git, Syncthing, Dropbox (§2.5) |
| Member | One copy of the vault that takes part in replication: a device, or a server (§2.2) |
| Node | An always-on member of kind `server` that agents reach ([Core r17 §11.2](../engine/core-r17.md)) |
| Applying member | The one member that applies carried proposals to the person's notes and, under live-document replication, the only member that flushes (§2.3) |
| Operation | One recorded change of feature state in a member's log (§2.4). Not to be confused with a request of [Operations](pkf-0.17-operations.md) |
| Frontier | The last accepted operation of a member, agreed by the others (§2.2) |
| Live document | The Automerge document that holds one live note's whole file text ([Operations §8](pkf-0.17-operations.md)) |
| Session, flush | A live document is *open* while it has a participant or unflushed changes; a **flush** writes its merged text back as ordinary note bytes through the checked write (Operations §8) |
| Live member | A member that keeps live documents and syncs them with other live members (§2.6.2) |
| Participant | A client attached to a live document through a live member or the sync server: an editor view, a web app tab, an agent. A participant materialises no folder |
| Location | The folder (or database store) one live member materialises; each location belongs to exactly one live member (§2.6.2) |
| Known state | A pair (raw hash, Automerge heads) such that the document's text at those heads, encoded as UTF-8, has that raw hash (§2.6.2) |
| Flusher | The applying member, in its role of flushing live documents (§2.6.4) |
| Carrier group | A set of folders joined by one file carrier; under live-document replication it contains at most one location (§2.6.10) |

### 1.3 Claims and diagnostics

| Claim | Part | Meaning |
|---|---|---|
| `replication` | Capabilities | Carrier mode (§2.5) with members, the applying member, the feature log and delivery verification. Supported |
| `live-replication` | Capabilities | Live-document replication (§2.6) between live members. **Experimental** until its exit evidence (§2.6.13) holds; a claim states `experimental: true`. Requires the `replication` claim for membership, the applying member and the feature log (§§2.2–2.4), and the `live-session` claim of [Operations §8](pkf-0.17-operations.md) |

`records` and writable bundles have no claim while they are reserved.

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `replication-fork` | error | refuse | A member id has two valid segments for one counter, valid segments it never wrote, or a peer acknowledging more of its log than it has; the id is fenced and the device rejoins as a new member (§2.4) |
| `state-restored` | error | refuse | Device state was restored or copied from another member (the machine-local marker disagrees); it is not opened, and the copy rejoins as a new member (§2.2) |
| `segment-invalid` | warning | report | A segment's trailer or name hash fails; it is ignored, deleted on recovery and republished from the outbox (§2.4) |
| `beyond-frontier` | warning | refuse | An operation of a retired member lies beyond its agreed frontier; it is kept as evidence (§2.2) |
| `delivery-unverified` | info | report | Feature-log delivery over this carrier route has not been verified by an empty-peer rebuild (§2.5) |
| `outcome-unauthorised` | warning | refuse | A proposal outcome was recorded by a member that was not the applying member for that term; it is kept as evidence (§2.3) |
| `flush-unauthorised` | warning | refuse | A flush record in a live document names a member that was not the applying member for its term, or a term below the one in force beyond the handoff frontier; members do not materialise it, and it is kept as evidence (§2.6.4) |
| `carrier-overlap` | error | hold | Two locations are in one carrier group: a file carrier joins the folders of two live members, so one outside edit could enter twice. Outside-edit intake from both locations holds until a person removes the overlap (§2.6.10) |
| `outside-edit-unbased` | warning | hold | Changed bytes at a live note's path cannot be merged three-way: no retained known state is their base, the save may have overwritten newer text, or the bytes cannot be a live document. They are carried as a branch proposal for a person (§2.6.6) |
| `live-document-unavailable` | info | report | This member has no copy of the note's live document and cannot fetch one now; the path is edited as a plain file here, and its changes merge on reconnect (§2.6.8) |
| `live-document-duplicate` | warning | report | Two live documents claim one path; the binding recorded by the flusher stays, and the other's text is offered as a branch proposal (§2.6.8) |

`conflict-markers` (a Git conflict block in a note) is owned by [Hosts §3](pkf-0.17-hosts.md); `id-contested` and
identity holds by [Files §12](pkf-0.17-files.md); `term-stale`, `applier-conflict` and `applier-lost` by
[Operations §10](pkf-0.17-operations.md); `live-ineligible`, `merge-coarse`, `outside-edit-merged` and
`header-merge-invalid` by Operations §10; `feature-unsupported` by Files §4. Codes retired with managed mode
(§2.8) are never reused.

## 2. `replication`

Copies of a vault (two machines, a phone, a node, the hosted service) converge. This capability fixes **what** copies
record and agree on. How they move it is the engine's ([Core r17 §7](../engine/core-r17.md)).

### 2.1 Two modes

| Mode | Manifest | Status | Who moves note and asset bytes |
|---|---|---|---|
| **Carrier mode** | `files_sync: carrier` (the default) | **Supported**; used at A4 | The carrier, which **owns** their paths and bytes. Plainkeep's log carries only feature state that files cannot carry (§2.5) |
| **Live-document replication** | `files_sync: live` | **Experimental** until M5 proves it (§2.6.13) | Live members: live notes travel as live documents over the automerge-repo sync protocol, every other entry by hash; each member's folder is materialised from flushed states, and the applying member is the only flusher (§2.6) |

The manifest keys this capability defines ([Files §4](pkf-0.17-files.md)): `files_sync` (`carrier` by default, `live`
for live-document replication), and `retire_after`, the days after which a member not heard from may be retired (§2.2;
default 90). Managed mode (`files_sync: plainkeep`) is retired (§2.8): a manifest with that value names a mode no
implementation implements, so the vault opens read-only and the value is reported once as `feature-unsupported`
(Files §4).

**One write authority between storage forms.** The folder encoding and the database encoding
([Storage §§4–5](pkf-0.17-storage.md)) are not replicas of each other. A vault has one authoritative form at a time; a
transfer pins the source, verifies the destination and switches write authority with fencing
([Storage §7](pkf-0.17-storage.md)). Under live-document replication, the authority is the applying member's store
(a node's folder, or the hosted database); every other member's folder is a **materialised copy**: each write to it is
either a flushed state the member materialises or an outside edit it feeds back (§§2.6.5–2.6.6), never a second
authority. Carrier mode plus proposals ([Operations §6](pkf-0.17-operations.md)) plus the database store cover the
adoption levels A0–A5; live-document replication adds co-editing between members.

Device-state placement for each carrier (inside the vault only where every replicating service is known to exclude it;
outside it for iCloud; in the Git directory for a Git checkout) is Core's ([Core r17 §3](../engine/core-r17.md)).

### 2.2 Members

Each copy that replicates is a **member**, recorded in `plainkeep/members/<member-id>.md` with its kind (`device`,
`server`; an always-on server that agents reach is a node; the hosted service is a `server`), its portable context id
and its state, `active` or `retired`. Under live-document replication a member record also says `live: true` when the
member is a live member (§2.6.2), and `live_service: true` when it runs a live service and can therefore hold the
applying role (§2.3).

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
- Under live-document replication, a rejoining member's live-document changes are not lost with its id: its local
  copies of live documents are Automerge documents, and their changes merge like any other once it syncs as the new
  member (§2.6.7). Only its feature-log operations are re-imported as candidates.

### 2.3 The applying member

Exactly one active member is the **applying member** at a time: the one that applies carried proposals
([Operations §6](pkf-0.17-operations.md)) to the person's notes, through its bridge when Obsidian is open
([Core r17 §4.6](../engine/core-r17.md)). Its member record says `applies_proposals: true` and carries the role's
**term** (`applier_term`, [Operations §7.9](pkf-0.17-operations.md)), a counter that increases by one on every change of
applying member.

- **Proposals and outcomes are files** under `plainkeep/proposals/` (Operations §6), carried like any other file. An
  outcome names the member that recorded it and the term it held. An outcome from a member that was not the applying
  member for that term is refused and kept as evidence (`outcome-unauthorised`).
- Two members that both claim the role fence proposal application until a person chooses (`applier-conflict`, [Operations §10](pkf-0.17-operations.md)).
- **Under live-document replication the applying member is also the only flusher** (§2.6.4). It MUST be a member with
  `live_service: true`; a member without a live service cannot take the role while `files_sync: live`. Two members
  that both claim the role also fence flushing (`applier-conflict`, [Operations §10](pkf-0.17-operations.md)): live editing continues on every member, and
  files stay at their last flushed states until a person chooses.
- **Changing the applying member** is a handoff: the current applying member stops applying, records the outcomes it
  has, and writes a member-record operation that names its successor, the new term and its last outcome. Under
  live-document replication it first **flushes every open live document**, stops flushing, and the handoff operation
  also names, for each live document it flushed under its term, the heads and raw hash of its last flush (the **flush
  frontier**). The successor starts only after it holds that operation and every outcome up to it. The successor
  presents the new term at every write and every flush, and a store, bridge or provider that has seen the new term
  refuses the old one ([Core r17 §§4.6, 6.3](../engine/core-r17.md)). Live-document changes need no draining: they
  are already in every member's copy or reach the successor by sync; only the authority to flush moves.
- **A member that is lost cannot hand off.** It is retired by the ceremony of §2.2, which fixes its frontier. Its
  proposals without an outcome within that frontier are **held** for a person to reconcile against the files, and are
  never applied again automatically. Under live-document replication, nothing flushes until a successor is promoted:
  people and agents keep editing their copies, and the changes merge when the successor flushes; a flush record of the
  lost member beyond its frontier is refused (`flush-unauthorised`). Faster failover is not offered in 0.17.

Carried acceptance (who accepted which reviewed plan, bound to the proposal's uid, targets, preimages and exact plan)
is defined by [Operations §6](pkf-0.17-operations.md).

### 2.4 Operations, segments and forks

Each logged change is an **operation** in its author's log, `plainkeep/log/<member-id>/`. The log carries feature
state in both modes; it never carries note bytes or live-document changes. The operations are:

| Operation | Mode | Records |
|---|---|---|
| `join`, `retire` | both | Membership (§2.2) |
| `role` | both | A member-record change: the applying member, its term and, under live-document replication, its flush frontier (§2.3) |
| `contest`, `resolve` | both | An identity hold and its resolution ([Files §12](pkf-0.17-files.md)) |
| `delete` | carrier | An explicit delete confirmation for a known id (§2.5). Under live-document replication a delete is a checked `delete` request applied by the applying member (§2.6.9) |
| `request`, `revoke` | both | Module requests, grants and revocations ([Files §14](pkf-0.17-files.md), [Core r17 §6.2](../engine/core-r17.md)) |

- **An operation is identified by its uid: its dot `(member, counter)` and the hash of its canonical bytes.** Causal
  contexts name operations by uid. Identifying them by dot alone, as in 0.7, made two operations that shared a dot
  indistinguishable after a fork: two copies diverged while their digests reported agreement.
- Every operation carries its **causal context**: the uids of the operations it supersedes. An identity resolution
  names the accepted hold evidence it addresses and the candidates it resolves (Files §12). Concurrent incompatible
  resolutions remain held until an explicit decision covers the competing choices.
- **The wire format is versioned** ([Core r17 Appendix C](../engine/core-r17.md)): canonical bytes (RFC 8785), maximum
  operation size (1 MiB) and segment size (8 MiB), counter ranges, and segments
  `<counter-start>-<counter-end>-<hash8>.pkj` written aside as `.part`, flushed where the host can flush, renamed, and
  ending in a trailer with the count, the SHA-256 and the hash of the member's previous segment. Naming a segment by its
  counter range makes republication idempotent. A reader ignores `.part` files and any segment whose trailer or name
  hash fails (`segment-invalid`), and never stops on one.
- **Transport.** In carrier mode the carrier delivers segments with the files. Under live-document replication
  segments travel between live members through the sync server as content-addressed objects, by hash, like binaries
  (§2.6.3); a member MAY also keep them under `plainkeep/log/` for a carrier group (§2.6.10).
- **Peer repair**: any member that applied a verified segment may republish it verbatim into the author's folder; the
  bytes are identical, so a carrier has nothing to resolve.
- **Forks.** A member that finds two valid segments for one of its dots, valid segments under its own id that it never
  wrote, or a peer acknowledging more of its log than it has, **fences** that member id (`replication-fork`): both
  branches are kept as evidence, the id writes no more, and the device rejoins as a new member. The machine-local
  marker (§2.2) catches a restored state before it can reuse a counter; a restored virtual machine, whose marker was
  restored too, is caught by the fork rule.

**Checkpoints and pruning** (both modes):

- A **checkpoint** of the feature log is a set of chunks of at most 4 MB **decoded**, applied operation by operation as
  they decompress, with a manifest naming each chunk's hash and its coverage: the uids it contains. A checkpoint holds
  membership, the applying member's role, term and flush frontier, revocations, explicit delete confirmations, and
  identity holds with pending or verified resolution evidence.
- **The loaded image** of a copy is the newest verified checkpoint of each member, plus every retained operation
  outside its coverage.
- **Custody.** A member takes custody of a checkpoint when it holds it durably, and releases custody of one only when
  it holds a newer checkpoint that covers it. **Segments are pruned once a checkpoint that covers them is in the
  custody of one durable, active peer**; members that lag behind fill their gaps from that checkpoint. A phone never
  counts as a custodian, so a vault of phones alone never prunes. In 0.7, pruning waited for receipts from every
  member, which almost never happened (16 compactions in 3,000 histories), and a receipt from a phone that then lost
  its snapshot lost 250 of 250 rows; with custody, compaction ran tens of thousands of times and lost nothing.
- **A segment write has four states**: *written*, *durable*, *received* by a peer, and *checkpointed* (inside a
  checkpoint in a durable peer's custody). *Durable* means the file's bytes **and its name** reached the medium: on
  Linux the file and the directories its rename touched were fsynced (on btrfs a file fsync does not make a rename
  durable: acknowledged steps came back after simulated power cuts until the directories were synced); on macOS a full
  flush (`F_FULLFSYNC`) and the same directory syncs. A host without a flush (Obsidian's mobile adapter has none)
  promises *written*, and says so, as does any vault on FAT32 or exFAT, which lost acknowledged data under every
  variant of the power-loss test. Without the directory sync, acknowledged segments were missing after simulated power
  cuts in 79 of 111 (ext4), 34 of 50 (XFS) and 93 of 124 (btrfs) states; with it, in none of 401.
- **Segments and checkpoint chunks are written as `<name>.part`** and renamed; readers never open a `.part` file. On an
  iPhone, 23 kills (8 in the middle of a write) never tore a final name.
- **Agreement**: copies exchange a digest of their causal state, delete confirmations included; a mismatch triggers an
  exchange of checkpoints.
- A retired member's segments are removed under the same custody rule.

### 2.5 Carrier mode (supported)

**The carrier owns note and asset paths and bytes.** It delivers creates, edits, moves and deletes. Plainkeep's log
carries only feature state: identity holds and resolutions, explicit delete confirmations for known ids, module
requests and revocations, membership, and the applying member's role. Proposals and their outcomes travel as files
(§2.3). A receiving peer reads Markdown changes from the carrier. It does not apply Markdown mutations from the
feature log.

Carriers: Obsidian Sync, iCloud Drive, Syncthing, Dropbox and Git (as a carrier when every copy is a clone; its rules
are in [Hosts §3.10](pkf-0.17-hosts.md)). Which carrier combinations are qualified for a topology, and the acceptance
run that qualifies one, are Core's ([Core r17 §11.2](../engine/core-r17.md)).

**Live sessions in carrier mode.** A vault in carrier mode MAY still have live sessions on one member (Operations §8):
for example the node, where agents and a web view edit a note together. Only that member flushes; every other copy
receives the flushed bytes through the carrier, and an edit that arrives from the carrier while a session is open is
an outside edit, merged by Operations §8 with the last flushed state as its base. Two members with live sessions on
one carrier-mode vault are not supported: that is live-document replication (§2.6).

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

**History** kept by Git on a node under another carrier is not a carrier ([Storage §9](pkf-0.17-storage.md),
[Hosts §3.10](pkf-0.17-hosts.md)).

### 2.6 Live-document replication (experimental)

#### 2.6.1 Status and what it is

Live-document replication is **experimental until M5 proves it** ([Core r17 §14](../engine/core-r17.md)); it ships no
earlier than M5 and its claim states `experimental: true` until every item of §2.6.13 holds. Nothing in it has run
against a real implementation: every rule of §2.6 is **staged**. A person moves a vault from carrier mode to live
mode only by an explicit change of `files_sync` with a preview, never as a side effect of adding a node or connecting
to the hosted service.

Under live-document replication, several **live members** (the app at A3, a node at A4, the hosted service at A5, a
desktop whose Obsidian plugin joined live sessions, [Hosts §2.5](pkf-0.17-hosts.md)) keep copies of the vault's live
documents and sync them with the **automerge-repo protocol**, as Operations §8 defines live documents and sessions:

- people and agents edit any member's copy, online or offline; their changes merge as Automerge changes;
- exactly one member, the **applying member**, flushes: it turns each live document's merged text into ordinary note
  bytes through the checked write, under its term (§2.6.4);
- every member's folder is **materialised only from flushed states** (§2.6.5), so a carrier, a Git commit, a backup
  or a person opening the folder in any editor sees whole, coherent files of the same format as at A0;
- what files cannot hold as live documents (assets and other binaries, notes that are not eligible, structure:
  creates, renames, deletes) goes through the applying member's checked writes, as in 0.16 (§2.6.9).

The format does not change: no CRDT data and no document id is ever written into a note
([Operations §8](pkf-0.17-operations.md)). A0 and A1 never see live documents.

#### 2.6.2 Live members, locations and known states

- A **live member** is a member (§2.2) with `live: true` that keeps a durable local copy of each live document it has
  fetched, syncs those copies with the automerge-repo protocol (through a sync server: a node or the hosted service),
  and **materialises one location**: a folder, or for the hosted service its database store
  ([Storage §5](pkf-0.17-storage.md)). A participant (an editor view, a web app tab, an agent) is not a member: it
  materialises nothing, and its changes reach the flusher through a member or the sync server.
- **Each location belongs to exactly one live member**, and every write to it is made by that member: a materialised
  flushed state (§2.6.5), or, for a folder a host edits, an outside edit observed there (§2.6.6). The applying
  member's location is the vault's store itself: for it, flushing is how live notes reach its location.
- A **known state** of a live note is a pair (raw hash, heads) such that the document's `source` text at those heads,
  encoded as UTF-8, has that raw hash. Its kinds:

  | Kind | Made by | Recorded where |
  |---|---|---|
  | `flush` | The flusher, at every flush | The document's flush record (`pkf`, Operations §8), so every member that holds the document knows it |
  | `materialised` | A member writing a flushed state into its location | The member's device state |
  | `bound-save` | A host editor bound to the document saving its current text to the file ([Hosts §2.5](pkf-0.17-hosts.md)) | The member's device state, and sent to the sync server with the member's changes so other members recognise the bytes |
  | `merged` | A member that merged an outside edit: the heads of the fork that holds exactly the outside bytes (§2.6.6) | The member's device state |

- For each path of its location a member keeps the **location state**: the last known state it wrote or observed
  there (`last`) and the one before it (`previous`). The location state is how a member tells an echo of a state it
  already has from a real outside edit, and which base an outside edit has.
- A known state can serve as a base only while the document still holds the changes its heads name (§2.6.11).

#### 2.6.3 What travels how

| What | How it travels between live members | Who may change it |
|---|---|---|
| A live note's text | Its live document, synced with the automerge-repo protocol ([Core r17 §7](../engine/core-r17.md)) | Any principal with `apply` on the main document; with `propose`, on a branch (§2.6.12) |
| A flushed state of a live note | Its flush record in the document; its bytes in the store's next published head | The flusher only (§2.6.4) |
| The mapping path ↔ document (the **live map**) | Kept by the flusher, served to members by the sync server; its wire format is Core's (Core r17 §7, `staged`) | The flusher only (§2.6.8) |
| Assets, binaries, and any other entry | By raw hash from the store or the bucket ([Storage §5](pkf-0.17-storage.md)); verified by size and hash on arrival; an entry not yet fetched is **unavailable** on that member | Checked writes of the applying member (§2.6.9) |
| Notes that are not live (ineligible, or with no document) | Their bytes, by hash, as in the row above | Checked writes of the applying member (§2.6.9) |
| Structure: create, rename, delete | Operations requests submitted to the applying member; the result appears in the next published head | The applying member's checked writes (§2.6.9) |
| The published head (manifest) | From the store, through the sync server, by hash | The store's commit protocol (Storage §5) |
| Feature-log segments and checkpoints | Through the sync server, by hash (§2.4) | Their author |
| Proposals and outcomes | As files under `plainkeep/proposals/`, entries like any other | Operations §6; branch proposals on live notes also as Automerge branches (Operations §6) |

#### 2.6.4 The flusher

**Only the applying member flushes.** The applying member holding the vault's applier term (§2.3) is the only member
that writes a live document's text back as note bytes. For each path it flushes, its live service is the path's
**session writer** and holds the path's write term ([Operations §8](pkf-0.17-operations.md)), acquired under its
applier term. Every other member's edits reach the flusher by sync. When it flushes, and what a flush writes in the
database form, are Operations §8 and [Storage §5](pkf-0.17-storage.md): after 2 s idle, at least every 30 s while edits
arrive, when the last participant leaves, and before any transfer, backup or Git-bridge pin.

- **Fencing.** A flush is a checked write with the document's last flushed raw hash as its precondition, presenting
  the path's write term; the store refuses a stale term (`term-stale`, Operations §7.8). A member that lost the role
  cannot publish a flush to the store.
- **The flush record.** Each flush writes into the document's `pkf` map the flushed raw hash, the heads it flushed,
  the flusher's member id and its applier term (Operations §8 defines the map). Members accept a flush record only
  when the named member held the applying role for that term and the record lies within the frontier a handoff or
  retirement fixed for it (§2.3); otherwise the record is `flush-unauthorised`: kept as evidence, never materialised.
  When two accepted records conflict in the map (a handoff race), the one with the higher term wins; Automerge keeps
  the losing value as a conflict, which the next flush overwrites.
- **Members never flush.** A live member that is not the applying member writes flushed states into its own location
  (§2.6.5), which is materialisation, not a flush: it publishes nothing to the store.
- **Handoff and loss** are §2.3's. Because every member keeps the documents, a handoff loses no edit: the successor
  starts flushing from the documents it holds, with the old flush frontier as its first precondition.

#### 2.6.5 Materialising a location

A live member keeps its location equal to the store's published head, except for paths with pending outside edits and
paths a host editor holds bound ([Hosts §2.5](pkf-0.17-hosts.md)). For each published head `M` it receives, in head
order, and for each entry `e` of `M` that differs from its location:

1. **Bound path.** If a host editor on this member holds `e`'s path bound to its live document, skip it: the editor's
   own saves carry the text, and the member writes the flushed state when the binding ends (Hosts §2.5).
2. **Check the location.** Read the path's current bytes. If they differ from the location state `last`, run the
   outside-edit intake (§2.6.6) first, and materialise this path again from a later head.
3. **Get the bytes.** For a live note, the document's text at the flushed heads, encoded as UTF-8, when the member
   holds those changes; otherwise, and for every other entry, the bytes by raw hash from the store. Verify the raw hash
   against `M`. A binary not yet fetched stays unavailable; nothing is derived from its absence.
4. **Write** through the member's checked write route ([Operations §§2, 5](pkf-0.17-operations.md); through the bridge
   when Obsidian has the folder open, Hosts §2.4): a new path with no-replace; a changed path with the raw-hash
   precondition `last`; a path absent from `M` is removed only while its bytes equal `last`. A move is the write of the
   new path and the removal of the old one under the same rules.
5. **Record** the written state as the location state (kind `materialised`, with the flushed heads for a live note).

A member never writes an unflushed state of a live document into its location. When no outside edit is pending and no
path is bound, the location's tree hash ([Storage §3](pkf-0.17-storage.md)) equals the head's: that is the
member's materialisation check, run after each head and reported by `status`.

**A file that reappears** at a path the member last materialised as moved or deleted is judged against the location
state it had there, through the live map's rename history: bytes equal to that state are a stray copy and are removed
again; other bytes of a live note are an edit of the document made at the old path, taken in by §2.6.6 with that state
as base and applied at the note's current path. This replaces 0.16's `former` chain for live notes (§2.8): the live
document is the note's identity across moves. The same file for a note that is not live is a proposal (§2.6.9).

#### 2.6.6 Outside edits at a member

An **outside edit** is a change to a live note's bytes in a location that the member did not write: a host editor
without a binding, a carrier delivering a save from another copy of its carrier group (§2.6.10), a Git pull, a script.
The member that owns the location observes it (on a scan or a file event, after the bytes have been stable for two
equal observations; a host's own rules for partial saves and scratch files are in [Hosts](pkf-0.17-hosts.md)) and
decides its base. Operations §8 defines the merge itself; this section fixes which base it uses across members.

Given a path `p` of the location with new bytes `Y`, location state `last` = (h_K, H_K), and `previous`:

1. **No change.** `raw_hash(Y) = h_K`: nothing.
2. **Echo.** `Y` is a retained known state of the document (any kind, from any member: a flush, a bound save another
   member registered, a merged state): record it as `last`; nothing is merged. This is how a carrier's delivery of a
   state the documents already contain never duplicates text.
3. **Not mergeable.** `Y` is not valid UTF-8, contains NUL or is larger than 2 MiB (it could not be a live document,
   Operations §8): `outside-edit-unbased` with reason `ineligible-bytes`; `Y` is carried as a whole-file proposal.
4. **Base gone.** H_K is no longer retained (§2.6.11): `outside-edit-unbased`, reason `base-compacted`.
5. **Stale save.** `last` was written by materialisation from `previous`, and the text diff `last → Y` deletes or
   replaces any character that the diff `previous → last` inserted. An editor that saved its buffer over a newer file
   without reloading produces exactly this; merging it would undo the newer edits. `outside-edit-unbased`, reason
   `stale-save`.
6. **Merge.** Otherwise the member forks the document at H_K, applies the text diff `text(H_K) → Y` on the fork as the
   actor `outside:<source>` (Operations §8), and merges the fork. The member does this itself, on its own copy: the
   merge is ordinary Automerge changes, so an outside edit observed offline merges on reconnect like any other edit.
   It records `Y` as `last` with the fork's heads (kind `merged`). The flusher reports `outside-edit-merged` with the
   flush that contains it, and `header-merge-invalid` when the merged header no longer reads (Operations §8).

**Unbased edits** (`outside-edit-unbased`) are never merged and never dropped. The member keeps `Y` in its location
(it does not materialise over it), and submits a **branch proposal** on the live document: a fork at the current heads
carrying the text diff from the current text to `Y` (for reason `ineligible-bytes`, a whole-file proposal of
Operations §6). A person merges it whole or by hunk, or discards it ([Operations §6](pkf-0.17-operations.md)); then
the member materialises the next flushed state over `Y` through the rule of §2.6.5, step 2, which now finds `Y` taken
in.

**Notes that are not live** keep 0.16's rule: the member submits a whole-file `update` to the applying member with the
raw-hash precondition `last`. If the store's bytes changed meanwhile, the step is `contested`, the store keeps its
bytes, the location keeps `Y`, and a person makes a checked repair.

#### 2.6.7 Offline edits and reconnecting

A live member that loses its connection to the sync server keeps working on its own copies:

- its participants keep editing the live documents it holds; the changes are stored durably in its copy and carry
  their actors (Operations §8);
- outside edits in its location are taken in by §2.6.6 against its own copy;
- requests that need the applying member (creates, renames, deletes, edits of notes that are not live) are kept as
  level-2 submissions with their idempotency keys and preconditions ([Operations §7](pkf-0.17-operations.md)) and
  submitted on reconnect; their preconditions decide whether they apply or are `contested`;
- its location stays at the last flushed states it materialised, plus bound saves and outside edits.

On reconnect the automerge-repo sync exchanges the changes both ways; the flusher's next flush of each document
contains them; the member then materialises the new heads. **Offline edits are never `contested` because of
concurrent live edits**: concurrent text edits merge. Concurrent edits of one header value merge as text, which can
make the header unreadable; that holds structured edits (`header-merge-invalid`) until a person fixes it, while text
editing and flushing continue (Operations §8).

A member offline for longer than the retention period of §2.6.11 may find that bases it holds are gone; its own
changes still merge (they carry their own history), and only outside edits based on discarded heads become
`outside-edit-unbased`.

#### 2.6.8 Documents a member has never seen

**Who creates a document.** Only the flusher creates a live document for an existing note: when a note first becomes
live (a participant opens it, or a request targets it, Operations §8), it creates the document from the note's
current flushed bytes and records the path in the live map. A live member that creates a new note while offline MAY
create a **provisional document** for it and edit it live; the `create` request it submits on reconnect names that
document, and the flusher records it in the live map when the create applies.

**A member that has never seen a note's document** (a new member, a note made live while it was away, or a document
it has not fetched):

1. **It learns the mapping** from the live map on its next contact with the sync server. Until then the path is not
   live on that member: its location holds the flushed bytes it materialised, and the member edits it as a plain file.
2. **It fetches the document** when a participant opens the note there, or eagerly for every live document (Core's
   policy). With automerge-repo, finding a document loads it locally or from the network and fails if it cannot be
   loaded ([automerge-repo](https://github.com/automerge/automerge-repo), `Repo.find`); a failure is
   `live-document-unavailable`: the note stays a plain file on this member and is opened without a live binding.
3. **Edits made meanwhile** to the file are outside edits: once the document arrives, §2.6.6 takes them in with the
   location state as base, which is a known state because the member materialised it from a flush.
4. **A file whose base is unknown** (bytes that came into the location from outside the vault, a copy restored from
   elsewhere) has no location state; once the document arrives, its bytes are `outside-edit-unbased` (reason
   `base-unknown`) unless they are an echo.

**Two documents for one path** (a provisional document whose create collides with an existing live note, or a
document created under a stale term) are `live-document-duplicate`: the live map's binding, recorded by the flusher,
stays; the other document's current text is offered as a branch proposal on the bound document (§2.6.6).

#### 2.6.9 Notes that are not live, assets and structure

Everything that is not a live document replicates as it did in 0.16, through the applying member's checked writes:

- **Notes that are not live**: a note that is ineligible (`live-ineligible`: not valid UTF-8, a NUL, larger than
  2 MiB, or a bundle member, Operations §8), or that has no document yet. Edits are submitted to the applying member
  as checked writes with raw-hash preconditions (Operations §§4–5) and arrive on other members in the next head.
- **Assets and binaries**, including canvases and drawings, which are whole-document values (§2.8 keeps the
  measurement): checked whole-file writes; bytes travel by hash.
- **Creates, renames and deletes**, of any entry: requests to the applying member. A rename of a live note moves the
  document with it (the live map follows renames, Operations §8). A rename or delete a host made in a location is
  submitted by the location's member as a `rename` with the observed path pair, or a `delete` only when the host
  confirmed a person's delete through its bridge; a path merely missing from a location is absence, never a delete
  (§2.5's rule), and the member materialises it again. Concurrent structural requests from two members are decided by
  their preconditions at the applying member: the first applies, the other is `contested`.
- **Bundles** stay read-only and are never live (§4); a bundle change is a
  proposal ([Operations §6](pkf-0.17-operations.md)).

#### 2.6.10 Coexisting with a file carrier

A vault in live mode MAY also use file carriers, under one rule: **a carrier group contains at most one location.**

- A **carrier group** is a set of folders that one file carrier keeps in step: the folders of one Obsidian Sync
  vault, one iCloud Drive folder on several devices, one Syncthing folder, the clones that pull from one Git remote.
- A location MAY be in a carrier group with **copies that are not live members**: a phone's Obsidian without the
  plugin, a second computer that only edits files, a Git clone. Their saves reach the location through the carrier and
  are outside edits there (§2.6.6), based on the location state. Because the member registers its bound saves and
  records what it materialised, a copy that edits a state the location already held merges without duplicating text,
  and the carrier's delivery of a state the documents contain is an echo.
- **Two locations in one carrier group** (two live members whose folders one carrier joins, or the Git bridge's remote
  that a member's folder also pulls from) are `carrier-overlap`: one outside edit would enter twice, once at each
  location, and merge twice. A member detects it when its location receives a `bound-save` or `merged` state that
  another member registered at the same path, or when two member records declare the same carrier group. Outside-edit
  intake from both locations holds (echoes are still recognised); live editing and flushing continue; a person removes
  the overlap (turns the carrier off on one of the two devices, or makes one of them a non-member copy).
- The carrier also carries `plainkeep/` (member records, proposals, and log segments if the member writes them there,
  §2.4); the location's member reads them like any other file.

Where the carrier is Obsidian Sync and the location's member is a desktop running the plugin, the host's rules are
[Hosts §2.5](pkf-0.17-hosts.md); for Git, [Hosts §3.10](pkf-0.17-hosts.md).

#### 2.6.11 History, compaction and retention

Keystroke-level history is engine state; after a retention period it is compacted to flushes
([Core r17 §7](../engine/core-r17.md), [Storage §§8–9](pkf-0.17-storage.md)). How compaction is done, and its
retention period, are Core's and an open risk ([Core r17 §15](../engine/core-r17.md)). Replication requires only this:

- every flush state stays a usable base for at least the retention period, and the last flush of each document always
  does;
- a `materialised`, `bound-save` or `merged` known state stops being a base when compaction discards the changes its
  heads name; an outside edit on such a base is `outside-edit-unbased` (reason `base-compacted`), never a merge against
  a guessed base;
- a member's own unsynced changes are never discarded by another member's compaction: they merge on reconnect or, if
  the documents can no longer accept them, arrive as a branch proposal built from the member's last flushed state.

Take-out MAY include the history as `.automerge` files in an opt-in host-state set
([Storage §9](pkf-0.17-storage.md)); a member's device state is never part of the logical vault.

#### 2.6.12 Access

Live access follows the vault's policy, enforced by the sync server (a node or the hosted service), which can read the
documents ([Core r17 §§11.3, 15](../engine/core-r17.md)). The roles map as Core r17 §11.3 says: `read` can watch a
live note; `propose` can edit only on a branch; `apply` edits the main document. A live member is a principal like any
other: a member whose principal holds `read` or `propose` keeps copies and materialises its location, but its edits
and the outside edits it observes become branch proposals, never main-document changes. Refusing a main-document change
from a principal without `apply` is the sync server's job (`staged`: automerge-repo itself decides which peers receive
a document, not which changes are accepted). End-to-end encryption and local-first access control (Keyhive) are
watched; nothing here depends on them.

#### 2.6.13 Evidence needed to leave experimental

`live-replication` leaves experimental only when each of these holds, with a fixture in the kit's
`vectors/capabilities/live-replication/` and a run on the M5 field trial:

1. **No lost and no duplicated text.** Random histories over three live members and a carrier group, with offline
   periods, reconnects in every order, outside edits at each location and agent submissions: every edit made is in the
   final flushed text exactly once, or is an open branch proposal; never silently lost, never duplicated.
2. **Echoes.** A bound save carried by a file carrier to a copy, edited there and carried back, merges the copy's edit
   once and duplicates nothing; a flushed state carried back is an echo.
3. **Stale saves.** An editor that saves an old buffer over a newer materialised file (the Typora race of
   [Hosts §4.2](pkf-0.17-hosts.md)) produces `outside-edit-unbased`, and the newer text survives.
4. **One flusher.** Handoff under load, loss of the applying member with a partition, and a returning former applier:
   no flush from a stale term reaches the store or is materialised; `flush-unauthorised` is reported; no edit is lost
   across the change of flusher.
5. **Never-seen documents and provisional documents**, including a provisional document whose create collides.
6. **Carrier overlap** detected from bound-save evidence on Obsidian Sync and iCloud, and held.
7. **Text index units**: the same edits applied through the JS client and through `samod` (Rust) give byte-identical
   flushed text on notes with characters outside the Basic Multilingual Plane, combining sequences and CRLF line
   endings (an open risk, Core r17 §15).
8. **Compaction**: a member offline past retention reconnects; its changes merge or arrive as a proposal; no outside
   edit merges against a discarded base.
9. **Materialisation check**: after quiescence every member's location tree hash equals the head's
   ([Storage §3](pkf-0.17-storage.md)), and a take-out from any member equals a take-out from the store.
10. **Demand**: the carrier-mode field trial and the M5 field trial show co-editing between members that a single
    session on the node or the hosted service, plus carriers, does not serve.

### 2.7 Evidence

Carrier histories (`proto/review6/carrier/`: 15 scenarios and 14 batches of 300 random histories over six modelled
carriers; round-seven checks in `proto/review7/carrier/`) and operation logs with forks, rewinds, carrier exclusions,
phone kills and compaction (`proto/review4/`) are the vectors of carrier mode. They migrate to the kit's
`vectors/capabilities/replication/`. Live-document replication has no evidence yet: its fixtures are §2.6.13's. The
managed-mode histories (`proto/review5/sync/`) stay as archived evidence (§2.8). Live carrier verification needs a
fresh peer (§2.5).

### 2.8 Managed mode (retired)

0.16 kept **managed mode** (`files_sync: plainkeep`) as an experimental capability with no milestone: the engine
carried explicitly admitted records through its log and an object transport, combined concurrent values per header
key, kept concurrent bodies as **siblings** shown as conflict copies, tracked moves with a **`former` chain** of
earlier paths and hashes, and pruned its log with value **checkpoints**. 0.17 retires it. Why:

- **Live documents do its job better for notes.** Managed mode kept concurrent bodies whole and asked a person to pick
  between siblings; a live document merges concurrent text edits character by character and keeps who made each.
  Outside edits are three-way merged against a known flushed state instead of becoming siblings.
- **The live document is the identity across moves.** The `former` chain existed so a late edit at an old path could
  be recognised; the live map follows renames and the location state names the base (§2.6.5).
- **Its hardest entry conditions are inherited by the applying member.** Role terms, frontiers and fencing at the point
  of effect (§2.3, Operations §7.8) now guard flushing; a lost flusher costs file freshness, not edits.
- No implementation was expected to claim it, and no vault uses it.

What carries forward: the feature log's checkpoints, custody, durability states and `.part` writes (now in §2.4);
assets as content-addressed objects verified by size and hash (§2.6.3); deletes only from explicit intent (§§2.5,
2.6.9); and the canvas measurement, which still decides how canvases replicate: **a canvas or drawing (JSON Canvas,
Excalidraw) is one whole-document value**, written whole under a raw-hash precondition and never merged node by node.
Per-node merging produced 1,017 invalid canvases in 2,500 random histories (215 dangling edges); whole documents
produced none, and ended with 2 to 4 concurrent versions in most of them, which a person resolves
(`proto/review5/sync/`). Canvases are assets, not notes, so they are never live documents (§2.6.9).

The managed-mode design text is kept in [Capabilities 0.16 §2.6](pkf-0.16-capabilities.md) for reference.

## 3. `records` (reserved)

### 3.1 What is reserved

The capability name `records` is reserved for **dense data**: large sets of records that are imported or generated and
queried as data (saved posts, transactions, measurements, logs), where editing each one in a Markdown editor is
secondary. In 0.17 every record is a note ([Files §5](pkf-0.17-files.md)), and SQLite is Core's rebuildable index
([Core r17 §8](../engine/core-r17.md)), never an authority for decoded records. A vault that lists `records` is
read-only (§1.1).

### 3.2 The candidate

The candidate design is **sharded JSONL in the vault, with SQLite as an index**:

- a type that opts in keeps its records in shard files inside the vault (for example one shard per month or per key
  prefix), one record per line, each line the canonical JSON (RFC 8785) of the record's key, header and body, lines
  sorted by key;
- shards are ordinary files: the carrier moves them, Git versions them, a person can open one in any editor, and
  Storage transfers them byte for byte ([Storage §7](pkf-0.17-storage.md));
- the engine's SQLite index is rebuilt from the shards, like every index.

Open questions the candidate must answer: a carrier's conflict copy of a shard needs a **line-level merge by key**
that keeps both lines of a conflicting record; each line's key must come from the data (an external id or a
deterministic id, [Files §12](pkf-0.17-files.md)), since no storage step may mint an id; and a link into a shard record
is not something Obsidian can open, so how a note refers to one is undecided. A shard is not a note, so it is never a
live document; whether a shard of dense data should be edited live is a further question for the candidate.

### 3.3 How it will be decided

`records` is specified only against a **measured workload**, with a named consumer: the number of records, their
write rate, the queries they need and their latency budget, and how the same set behaves as notes plus an index (file
count in Obsidian and the carrier, scan and rebuild time) against shards. It must keep every guarantee of the suite: A0
readability, the independence test ([Storage §6](pkf-0.17-storage.md)), lossless transfer, no minted ids, refusal
rather than guessing. It gets its own claim, its own vectors and a failure fixture for a carrier conflict on a shard.

### 3.4 Why 0.15's tables were retired

0.15 had a `tables` capability: records of a type with `storage: table` were authoritative rows in a device-only SQLite
database (`vault.sqlite`), with the `tables/2` schema of Appendix B, a write guard, an inbox for other tools, and
transitions to move a type between files and rows. All of it is retired:

- **`tables/2` could not be the database side of a round trip.** Every row needed a `pk_` id, so storing a folder in it
  would mint ids; and it stored the header as canonical JSON and a canonical body, losing comments, quoting, key order,
  BOMs and line endings. The database encoding and its schema `pkf-store/2` ([Storage §5](pkf-0.17-storage.md),
  App. S) replace it: the database holds every note's **exact bytes** in a content-addressed `contents` table, binaries
  live in the bucket, ids stay optional, and the decoded rows are an index rebuilt from the bytes.
- **Authoritative rows in a hidden device-only database** were PKF's least interoperable part: invisible to Obsidian and
  every editor, shared between copies only as `.pkj` log segments, readable by another program only through a guarded
  schema. The 0.17 database form is authoritative too, but it is not hidden or device-only: its layout is published,
  an independent program with SQL access can read every entry and publish an edit by a documented procedure (the
  independence test, Storage §6), and take-out to a folder is always available.
- **The guard** (triggers calling `write_through_pk_inbox()`, an innocuous function only the engine registered) and the
  schema verification and repair it needed stopped accidents, not tampering, and existed only because the decoded rows
  were authoritative.
- **The inbox** (`pk_inbox`, `pk_tokens`, `pk_status`) needed an engine to drain it, with intake off by default.
- **Transitions** needed a cohort of members to promise, a coordinator and its successor, and a vault epoch; in carrier
  mode a conversion hid the type's notes from editors during its cutover, and a type moved to rows left Obsidian's link
  inventory (`row-target-in-link`).

What carries forward: SQLite as Core's index; exact decimals never passed through a binary float in any database
projection (in 0.7, `json_extract` turned `12345678901234567890` into a float; SQLite 3.42 could return NULL for an
exact number under a key with an embedded double quote); external ids ([Files §12](pkf-0.17-files.md)) without the
`pk_external` table; format upgrades as previewed plans ([Suite §6](pkf-0.17.md)) instead of transitions; renaming and
merging types, retyping and moving notes as plans ([Types §9](pkf-0.16-types.md)), as in 0.15. The retired work's
evidence stays for reference: `proto/review7/tables/` (the executable `tables/2` DDL and views; 24 inbox vectors with no
wrong result; revision and id vectors identical in Python and Node; every tampering case refused at open;
`SQLITE_INNOCUOUS` working in Rust with `trusted_schema` off) and `proto/review4/transitions/` (1,000 random histories,
333 abort-heavy and 480 with crashes at all 12 phases, 0 violations; the cutover-first conversion converted 45 of 45
under a steady writer).

## 4. Writable bundles (reserved)

### 4.1 Bundles in 0.17

A bundle is a folder whose main file (`SKILL.md`) makes it one record ([Types §8](pkf-0.16-types.md)). In 0.17 bundles
are **recognised read-only** from M2: an implementation identifies them, computes their tree hash
(`pkf-tree/2`, [Storage §3](pkf-0.17-storage.md)), keeps their members out of record targeting, and carries them in
transfers like any entries. **Every bundle move, rename, archive, delete or member edit an implementation would make is
a proposal** ([Operations §6](pkf-0.17-operations.md)) that a person carries out in a host (Finder, Obsidian, Git); the
implementation then observes and re-verifies the result. Bundle members are never live documents
([Operations §8](pkf-0.17-operations.md)); under live-document replication a bundle replicates as ordinary entries by
hash (§2.6.9).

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
   modes reports the tree hash unverifiable ([Storage §3](pkf-0.17-storage.md)).
6. **Approval persistence and scope** for bundling and unbundling are specified, so a fresh peer reaches the same
   classification as a peer that saw the approval.
7. **Obsidian-open bundles**: a move while Obsidian has the vault open stays a proposal until the bridge proves the
   checks above inside the host ([Core r17 §9](../engine/core-r17.md)).
8. **Its own claim and vectors**: bundle eligibility (forbidden, competing, nested, pending), main-file targeting, and
   custody crash and race histories.

## 5. Changes from 0.16

**Changed**

- §2.1: the two modes are carrier mode (supported) and live-document replication (experimental), selected by
  `files_sync: carrier | live`; `files_sync: plainkeep` now opens a vault read-only (R154).
- §2.1: "one write authority" names the folder and **database** encodings; members' folders under live replication
  are materialised copies, not authorities (R140, R141, R154).
- §2.2: member records gain `live` and `live_service`; a rejoining member's live-document changes merge rather than
  being re-imported (R154).
- §2.3: the applying member is the **only flusher** under live-document replication; it must run a live service; a
  handoff first flushes every open document and records the flush frontier; a lost applier stops flushing while
  editing continues; `applier-conflict` ([Operations §10](pkf-0.17-operations.md)) also fences flushing (R146, R147, R154).
- §2.4: the feature log carries feature state only in both modes; the managed-only operations are gone; `delete` is a
  carrier-mode operation; under live replication segments travel through the sync server by hash. Checkpoints,
  custody, pruning, the four write states and `.part` writes, kept from 0.16's §2.6.6, now apply to the feature log in
  both modes (R154).
- §2.5: carrier mode may keep live sessions on one member, whose flushes the carrier carries; edits arriving from the
  carrier are outside edits (R146, R148, R154).
- §3.4: the retired tables are contrasted with the database encoding and `pkf-store/2` instead of the objects
  encoding and `pkf-store/1` (R140, R141).
- §4.1: bundle members are never live documents; "not admissible to managed mode" is gone with managed mode (R145,
  R154).
- References updated to Operations 0.17 (§8 live documents, §10 diagnostics), Storage 0.17 (§5 database encoding),
  Hosts 0.17 and Core r17.

**New**

- §2.6 live-document replication (experimental): live members, locations and known states; what travels how; the
  flusher and flush records; materialising a location from flushed states only; outside edits at a member, with base
  selection, echo recognition, the stale-save guard and unbased edits as branch proposals; offline edits; documents a
  member has never seen, provisional documents and the live map; non-live notes, assets and structure through the
  applying member; coexistence with file carriers (carrier groups); history and compaction; access; the evidence that
  ends the experiment (R144–R152, R154, R155).
- Claim `live-replication` (experimental) (R154).
- Diagnostics: `flush-unauthorised`, `carrier-overlap`, `outside-edit-unbased`, `live-document-unavailable`,
  `live-document-duplicate` (R148, R154).
- Terms: live document, session, flush, live member, participant, location, known state, flusher, carrier group
  (R144, R146, R154).
- §2.8 records why managed mode was retired and what carries forward (R154).

**Removed**

- Managed mode (0.16 §2.6) in full (R154): `files_sync: plainkeep`; its status and entry conditions (§2.6.1);
  admission, causal bases only from a writer that knew them, and assets as managed objects (§2.6.2); managed absence
  and tombstones (§2.6.3); the value-combination table: header keys keeping every concurrent value, coupled units as
  one register, concurrent bodies all kept, `append_only` unions (§2.6.4); depth, siblings, conflict copies named
  `<name> (conflict <sid>)` with `conflict_of`, `conflict_from` and the `<id>--<sid>` id, and `resolve` as the only end
  of a conflict (§2.6.5); value checkpoints with live values, removal context and tombstones (§2.6.6, the feature-log
  parts kept in §2.4); the `former` chain, stray and late-edit rules for managed moves, `copy-unexplained` and the plan
  size rules (§2.6.7); defaults that age out (§2.6.8).
- The managed-only log operations `create`, `put`, `move`, `restore`, `revert`, and `resolve` ending a managed
  conflict (R154).
- Diagnostics `bundle-not-admissible`, `conflict-copy`, `tombstone-reappeared` and `copy-unexplained`; their codes are
  retired and never reused (R154).
- The managed-mode histories as non-normative vectors of this capability; they remain archived evidence (R154).
- Diagnostic `applier-contested`: it named the same situation as Operations' `applier-conflict`, which is now the one
  code for two members claiming the applying role ([Operations §10](pkf-0.17-operations.md)); `applier-contested` is
  retired and never reused (R154).
