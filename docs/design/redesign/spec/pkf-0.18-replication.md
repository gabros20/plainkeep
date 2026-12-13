---
doc: pkf-0.18-replication
title: "PKF 0.18 · Replication"
kind: spec
status: current
date: 2026-12-13
---
# PKF 0.18 · Replication

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **New in 0.18**; takes over replication from [Capabilities 0.17 §2](pkf-0.17-capabilities.md) and outside edits from [Operations 0.17 §8.8](pkf-0.17-operations.md)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Replica 1](../engine/replica-1.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Storage](pkf-0.18-storage.md) · [Transfer](pkf-0.18-transfer.md) · [Collaboration](pkf-0.18-collaboration.md) · [Operations](pkf-0.18-operations.md) · [Records](pkf-0.18-records.md) · [Hosts](pkf-0.18-hosts.md)

This part says how **independent changes to files** made in several copies of one vault are reconciled without
silently losing a version. It covers a **folder replica** of a store (a laptop folder of a node or hosted vault,
edited with any editor), **carrier mode** (Syncthing, iCloud Drive, Obsidian Sync, Dropbox or Git moving the files),
and writes a folder store did not make itself. It works with a plain editor when no collaborative document exists;
live co-editing is [Collaboration](pkf-0.18-collaboration.md)'s and builds on this part for whole-file inputs. It is
for implementers of the claims `replica-folder` and `replica-history`. MUST, SHOULD and MAY follow RFC 2119.

Nothing in this part has run against an implementation. Every rule is `staged`, except the carrier-mode rules whose
evidence §8.7 names.

## 1. Scope

### 1.1 What this part owns, and what it does not

| Owned here | Owned elsewhere |
|---|---|
| Replica state, change detection, reconciliation, the three-way text merge, renames, deletes, path incarnations, version proposals, bootstrap, carriers, members and the feature log | Revisions, publication and the change envelope: [Storage §§2, 4, 7](pkf-0.18-storage.md) and [Core r18 §8](../engine/core-r18.md) |
| Which base a whole-file input has, and whether it can be merged | Applying a merged result to a collaborative document: [Collaboration §8](pkf-0.18-collaboration.md) |
| | The checked write, preconditions, proposals as files, idempotency: [Operations §§2, 5, 6](pkf-0.18-operations.md) |
| | Moving a vault, restore and generations: [Transfer §§3, 7](pkf-0.18-transfer.md) |
| | Identity, ids, tombstones and resolutions as portable state: [Records §§4, 11](pkf-0.18-records.md) |
| | How Core runs a replica (state store, watchers, merge engine): [Replica 1](../engine/replica-1.md), [Core r18 §11](../engine/core-r18.md) |

### 1.2 Terms

| Term | Meaning |
|---|---|
| Store | The single authority that publishes revisions of a vault lineage ([Storage §2](pkf-0.18-storage.md)): a folder store, a database store, a node, a hosted service |
| Replica | A folder that holds a working copy of a store's published revisions, accepts independent writes from any program, and is reconciled with the store by this part. It is run by a **replica agent** (an engine process on the same machine) |
| Carrier | A program that moves a vault's files between folders and owns their paths and bytes: Syncthing, iCloud Drive, Obsidian Sync, Dropbox, Git (§8) |
| Carrier group | A set of folders one carrier keeps in step |
| Member | A copy with an engine identity recorded in `plainkeep/members/` that takes part in a feature log (§2.4) |
| Applying member | The one member that applies carried proposals to the person's notes in carrier mode (§2.5) |
| Operation | One recorded change of feature state in a member's log (§2.6). Not a request of Operations |
| Revision id | `<store_id>/<generation>/<sequence>` of a published revision |
| Delivery | One application of a revision's change to one path of a replica, identified by its **delivery id**: the revision id and the path |
| Write record | The replica agent's durable record of a write it makes into its folder (§3.3) |
| Base (B) | For a path, the bytes of the last state the replica and the store are both known to agree on (§2.2) |
| Local candidate (L) | The bytes now at a path in the replica, when they differ from B |
| Remote (R) | The store's current accepted bytes for the path: its newest published revision, or the accepted state of an open collaborative document ([Collaboration §2](pkf-0.18-collaboration.md)) |
| Candidate base set C(p) | The states a local candidate at path p may have been derived from (§4.2) |
| Incarnation | One continuous existence of a file at a path, from its creation to its deletion, following confirmed renames (§5) |
| Version proposal | A proposal ([Operations §6](pkf-0.18-operations.md)) that preserves an unresolved version with its likely bases (§6) |

### 1.3 Arrangements

| Arrangement | Who moves file bytes | What reconciles them | Claims |
|---|---|---|---|
| **Folder replica of a store** | The replica agent, through the store's change feed and submissions | §4, at the replica | `replica-folder` (replica side), `replica-history` (store side) |
| **Carrier mode** | The carrier | The carrier's own rules; plainkeep adds the feature log, recognition of carrier conflict copies, the absence rule and identity holds (§8) | `replica-folder` with the limit "carrier mode only" |
| **Writes into a folder store** | People, editors, a carrier delivering into the store's own folder | §4, at the store: the store's folder is reconciled with its own accepted state | `replica-folder` |

**One authority per lineage.** The folder encoding and the database encoding ([Inventory §4](pkf-0.18-inventory.md),
[Storage §3](pkf-0.18-storage.md)) are not replicas of each other. A vault lineage has exactly one store publishing
its revisions at a time; a transfer hands that authority over ([Transfer §3](pkf-0.18-transfer.md)). There can be
many independently written replicas. A change in a replica becomes a new revision only through §4.

**What changed from 0.17.** Folder replication is its own protocol, separate from collaboration. It does not infer a
base from the nearest historical bytes, and it does not decide that bytes are an echo because they equal a retained
state: echoes are recognised by delivery ids and causal acknowledgements (§4.5). Cross-member live-document
replication and managed mode are not part of 0.18 (§10).

## 2. Replicas and replica state

### 2.1 Registration

A replica registers with its store through the operation catalog's `replicate` group
([Application API §2](../engine/application-api-1.md)):

```json
{"pkf_replica": 1, "op": "register", "replica": "r-5c0e…", "principal": "…",
 "store_id": "…", "generation": 7, "carrier_group": {"carrier": "icloud", "id": "…"} | null,
 "base_revision": "<revision id>" | null}
```

- A replica id is `r-` followed by 32 lowercase hex digits from a random source, chosen when the replica is created.
- The store answers with its current revision and generation, and records the registration (§2.3). A replica whose
  state was restored or copied from another device never reuses its id (§2.4 `state-restored`); it registers anew
  and bootstraps (§7).
- The replica's principal bounds what it may read and submit ([Policy §2](../engine/policy-1.md)). A full-folder
  replica cannot enforce per-note privileges; a selective replica receives a scoped manifest and is reconciled only
  over the paths in scope.

### 2.2 Durable replica state

The replica agent keeps this state durably on the replica's device, outside the replicated folder
([Core r18 §3](../engine/core-r18.md) places it per carrier). It is `operational-recovery` state: never part of the
vault, never carried by a transfer.

| Field | Content |
|---|---|
| Identity | Replica id; the store's `store_id`, `generation` and location; the machine-local marker of §2.4 |
| Acknowledged revision | The newest revision whose changes the replica has applied, recorded and acknowledged (§4.5) |
| Per path | Path (exact bytes); incarnation id (§5); **base**: raw hash, the revision it came from, and access to the base bytes (a local content-addressed copy for text notes; for other files, the store's retained bytes by hash, §2.3); state: `synced`, `pending`, `diverged`, `absent`, `delete-pending`; **path history**: the states the replica wrote into or observed at the path, each with raw hash, origin (`delivery` with its delivery id, or `local`) and time, bounded (default 16 states and 30 days, `staged`); identity evidence (device, file id, size, modification and change times) |
| Pending local versions | Version id; path; incarnation; raw hash and bytes; base evidence (§3.4); operation id; submission state; outcome |
| Confirmed renames | Incarnation, from, to, and the evidence that confirmed it (§5.2) |
| Deletion records | Incarnation, path, revision, origin; kept until the store acknowledges them as settled |
| Write records | Every write the agent makes into its folder (§3.3) |

### 2.3 Store-side replica state

A store that serves replicas keeps, per registered replica, as `operational-recovery` state:

| Field | Content |
|---|---|
| Registration | Replica id, principal, generation registered under, carrier group, last contact |
| Acknowledgement frontier | The newest revision the replica acknowledged |
| Change feed | Revisions after the frontier, served as change envelopes ([Core r18 §8](../engine/core-r18.md)) through the storage adapter's `ChangeSource` (`changes_since`, `acknowledge`, `bootstrap`; [Storage adapters §2](../engine/storage-adapters-1.md)), each change carrying its delivery id |
| Base retention | A **replica pin** on the acknowledged revision ([Storage §6](pkf-0.18-storage.md)), so the bytes a replica's bases name stay readable by hash |
| Deletion records | Every deletion published after the frontier: path, incarnation, revision, actor. Retained until every registered replica has acknowledged a revision at or after it, or has been expired and must bootstrap |
| Submissions | Every submission by operation id, with its outcome, idempotent by principal, vault and operation id ([Operations §3](pkf-0.18-operations.md)) |
| Incarnations | The current incarnation id of every path any registered replica holds |

A registration not heard from for `retire_after` days (a vault setting; default 90) MAY be expired: its pin and the
deletion records only it was waiting for are released, and the replica bootstraps when it returns (§7). Expiry is
reported to the replica's principal.

### 2.4 Members

A **member** is a copy with an engine identity, recorded in `plainkeep/members/<member-id>.md` with its kind
(`device`, `server`; an always-on server that agents reach is a node; the hosted service is a `server`), its portable
context id and its state, `active` or `retired`. Members exist for the feature log (§2.6), which carrier mode needs; a
replica of a store is registered with the store (§2.1) and is a member only if it also takes part in a feature log.

- A member id is drawn from a random source when the copy joins. A join counts only if the sponsoring member's `join`
  operation is within that sponsor's accepted operations.
- **Retiring a member is a ceremony**: every other active member must be reachable and in sync, so all of them agree on
  the retiree's last accepted operation (its **frontier**). Operations beyond the frontier are refused everywhere and
  kept as evidence (`beyond-frontier`). With two members, retirement is unilateral; two devices retiring each other is
  a **fork** that halts both until a person chooses.
- A retired member, a member whose log forked (§2.6) and a member whose state was restored or rolled back all
  **rejoin as a new member**; their unpublished operations are imported as candidates, and the copy rebuilds its view
  of the vault. A copy of device state made by another member (copied by a service, or restored from a backup) is never
  opened: a **machine-local marker** kept outside the vault records the last counter this member used, so a restored
  state is caught before it reuses one (`state-restored`). The same marker protects a replica's state (§2.2).

### 2.5 The applying member

In carrier mode, exactly one active member is the **applying member** at a time: the one that applies carried
proposals ([Operations §6](pkf-0.18-operations.md)) to the person's notes, through its bridge when Obsidian is open
([Hosts §2](pkf-0.18-hosts.md)). Its member record says `applies_proposals: true` and carries the role's **term**
(`applier_term`), a counter that increases by one on every change of applying member. With a store, the store applies
proposals and this role does not exist.

- **Proposals and outcomes are files** under `plainkeep/proposals/`, carried like any other file. An outcome names
  the member that recorded it and the term it held. An outcome from a member that was not the applying member for that
  term is refused and kept as evidence (`outcome-unauthorised`).
- Two members that both claim the role fence proposal application until a person chooses (`applier-conflict`,
  [Operations §10](pkf-0.18-operations.md)).
- **Changing the applying member** is a handoff: the current applying member stops applying, records the outcomes it
  has, and writes a `role` operation that names its successor, the new term and its last outcome. The successor
  starts only after it holds that operation and every outcome up to it, and presents the new term at every write; a
  store, bridge or provider that has seen the new term refuses the old one.
- **A member that is lost cannot hand off.** It is retired by the ceremony of §2.4, which fixes its frontier. Its
  proposals without an outcome within that frontier are **held** for a person to reconcile against the files, and are
  never applied again automatically.

Carried acceptance (who accepted which reviewed plan, bound to the proposal's uid, targets, preimages and exact plan)
is [Operations §6](pkf-0.18-operations.md)'s.

### 2.6 The feature log: operations, segments, forks and checkpoints

Each logged change is an **operation** in its author's log, `plainkeep/log/<member-id>/`, an ordinary portable folder
([Records §11](pkf-0.18-records.md)). The log carries feature state that files cannot carry safely; it never carries
note bytes.

| Operation | Records |
|---|---|
| `join`, `retire` | Membership (§2.4) |
| `role` | The applying member and its term (§2.5) |
| `contest`, `resolve` | An identity hold and its resolution ([Records §4](pkf-0.18-records.md)); the resolution itself is also a file under `plainkeep/identity/resolutions/` |
| `delete` | An explicit delete confirmation for a known id or incarnation (§5.4) |
| `request`, `revoke` | Module requests, grants and revocations ([Module SDK §4](../engine/module-sdk-1.md)) |
| `save` | **New.** Save evidence from an editor bridge (§3.4): path, the raw hash the editor buffer was loaded from, the raw hash saved. Evidence, not state: excluded from checkpoints and prunable 7 days after it was written, without custody |

- **An operation is identified by its uid: its dot `(member, counter)` and the hash of its canonical bytes.** Causal
  contexts name operations by uid. Identifying them by dot alone made two operations that shared a dot
  indistinguishable after a fork: two copies diverged while their digests reported agreement.
- Every operation carries its **causal context**: the uids of the operations it supersedes. An identity resolution
  names the accepted hold evidence it addresses and the candidates it resolves. Concurrent incompatible resolutions
  remain held until an explicit decision covers the competing choices.
- **The wire format is versioned** ([Core r18 · Appendix C](../engine/core-r18.md)): canonical bytes (RFC 8785),
  maximum operation size (1 MiB) and segment size (8 MiB), counter ranges, and segments
  `<counter-start>-<counter-end>-<hash8>.pkj` written aside as `.part`, flushed where the host can flush, renamed, and
  ending in a trailer with the count, the SHA-256 and the hash of the member's previous segment. Naming a segment by
  its counter range makes republication idempotent. A reader ignores `.part` files and any segment whose trailer or
  name hash fails (`segment-invalid`), and never stops on one.
- **Transport.** In carrier mode the carrier delivers segments with the files. A node MAY also exchange them over SSH
  or the node's serve endpoint. With a store, segments travel through the store as content-addressed objects.
- **Peer repair**: any member that applied a verified segment may republish it verbatim into the author's folder; the
  bytes are identical, so a carrier has nothing to resolve.
- **Forks.** A member that finds two valid segments for one of its dots, valid segments under its own id that it never
  wrote, or a peer acknowledging more of its log than it has, **fences** that member id (`replication-fork`): both
  branches are kept as evidence, the id writes no more, and the device rejoins as a new member. The machine-local
  marker catches a restored state before it can reuse a counter; a restored virtual machine, whose marker was restored
  too, is caught by the fork rule.

**Checkpoints and pruning:**

- A **checkpoint** is a set of chunks of at most 4 MB **decoded**, applied operation by operation as they decompress,
  with a manifest naming each chunk's hash and its coverage (the uids it contains). A checkpoint holds membership, the
  applying member's role and term, revocations, explicit delete confirmations, and identity holds with pending or
  verified resolution evidence.
- **The loaded image** of a copy is the newest verified checkpoint of each member plus every retained operation outside
  its coverage.
- **Custody.** A member takes custody of a checkpoint when it holds it durably, and releases custody of one only when
  it holds a newer checkpoint that covers it. **Segments are pruned once a checkpoint that covers them is in the
  custody of one durable, active peer**; members that lag fill their gaps from that checkpoint. A phone never counts
  as a custodian, so a vault of phones alone never prunes. In 0.7, pruning waited for receipts from every member,
  which almost never happened (16 compactions in 3,000 histories), and a receipt from a phone that then lost its
  snapshot lost 250 of 250 rows; with custody, compaction ran tens of thousands of times and lost nothing.
- **A segment write has four states**: *written*, *durable*, *received* by a peer, and *checkpointed*. *Durable* means
  the file's bytes **and its name** reached the medium: on Linux the file and the directories its rename touched were
  fsynced (on btrfs a file fsync does not make a rename durable); on macOS a full flush (`F_FULLFSYNC`) and the same
  directory syncs. A host without a flush (Obsidian's mobile adapter has none) promises *written*, and says so, as does
  any vault on FAT32 or exFAT, which lost acknowledged data under every variant of the power-loss test. Without the
  directory sync, acknowledged segments were missing after simulated power cuts in 79 of 111 (ext4), 34 of 50 (XFS)
  and 93 of 124 (btrfs) states; with it, in none of 401.
- **Segments and checkpoint chunks are written as `<name>.part`** and renamed; readers never open a `.part` file. On
  an iPhone, 23 kills (8 in the middle of a write) never tore a final name.
- **Agreement**: copies exchange a digest of their causal state, delete confirmations included; a mismatch triggers an
  exchange of checkpoints.
- A retired member's segments are removed under the same custody rule.

## 3. Change detection

### 3.1 Watchers are hints

A file-system watcher (FSEvents, inotify, ReadDirectoryChangesW, a host's own events) only **schedules an
observation** of a path. It never proves that a file changed, did not change, or is absent.

A **full reconciliation** walks the whole replica, observes every path by §3.2 and compares the result with the replica
state. It MUST run:

| Trigger | Why |
|---|---|
| The agent starts, or recovers after a crash | Events were missed |
| Watcher overflow, error or restart | Events were dropped |
| The system wakes from sleep; a clock jump | Events and timestamps are unreliable across it |
| A Git checkout, pull, merge, rebase, reset or stash in the folder (its `HEAD` or index changed) | Many files changed at once, some without events |
| Reconnection to the store after a disconnection | Deliveries and local changes both accumulated |
| A carrier reporting a completed sync batch, where the carrier exposes it | The carrier may have replaced files while the agent was not watching |
| At least once every 24 hours (vault setting, `staged`) | A backstop |

A full reconciliation is reported (`reconcile-forced`, info) with its trigger.

### 3.2 Observing a file

- **Never trust modification time and size alone.** A file may be taken as unchanged without reading it only when its
  size, modification time, change time (`ctime`, which an ordinary program cannot set) and file id are all unchanged
  since the last hash, on a file system whose timestamps have sub-second resolution; and every file is hashed again at
  least every 7 days (`staged`). On a file system without a change time (FAT32, exFAT), every observation hashes. An
  in-place edit that kept the size and restored the modification time passed 0.7's size-and-time check; the change
  time catches it.
- **Stability.** A changed file is taken in after two equal observations at least the stability interval apart
  (default 2 s, `staged`). A host's rules for partial saves and scratch files (Typora's transient `name~.md`, vim's
  `.swp`) are [Hosts](pkf-0.18-hosts.md)'s; dot names are never notes ([Files §3](pkf-0.18-files.md)).
- **Placeholders.** An unhydrated placeholder (an evicted iCloud file) is present and unavailable: not an edit, not an
  absence. The agent waits for bytes.
- **Absence.** A path missing from a complete local walk is an **absence observation** (§5.3), never a deletion.

### 3.3 Engine-originated writes

Every write the replica agent makes into its folder (applying a delivery, writing a merged result, writing a resolved
version) follows this order:

1. **Journal a write record**: write id, path, incarnation, the raw hash the file must hold now (`pre`, or "absent"),
   the raw hash it will hold (`post`), and the delivery id or operation id it carries out.
2. **Write** through the checked local write: a new path with no-replace; a changed path only while the file still
   holds `pre`; a removal only while the file still holds `pre` ([Inventory §4](pkf-0.18-inventory.md); through the
   host bridge when an editor holds the folder open, [Hosts §2](pkf-0.18-hosts.md)).
3. **Mark the record written**, and append `post` to the path history with origin `delivery`.

The first observation of the path that finds `post` **consumes** the record: it is the agent's own write coming back,
an **echo**, and nothing is taken in. That is the only echo test: an echo is recognised by the agent's own write
record, never by the bytes equalling some retained state. A carrier delivering an older state, a person restoring an
earlier version and an editor saving a stale buffer all produce bytes that may equal a retained state, and none of
them is an echo.

If the agent crashes after step 1, recovery observes the file: it holds `pre` (the write did not land; retry), `post`
(it landed; mark it written), or other bytes (the outcome is unknown; §4.6).

### 3.4 Base evidence

Every local candidate is reconciled with the strongest evidence of its base that exists.

| Evidence | Source | Base it gives |
|---|---|---|
| `declared` | A program that produced the change states the exact bytes it started from: an editor bridge's save record (below); a Git commit's parent blob ([Hosts §3](pkf-0.18-hosts.md)); an Operations request's precondition; an independent SQL publication's read revision ([Storage §9](pkf-0.18-storage.md)); a replica's submission naming its base | That base alone, if its bytes are retrievable |
| `replica` | The replica's own state for the path: B and its path history | The candidate base set of §4.2 |
| `none` | No state for the path: a new or restored replica, bytes copied in from outside the vault | None: ancestry unknown |

**Save records.** An editor bridge (the Obsidian plugin, [Hosts §2](pkf-0.18-hosts.md)) SHOULD record, for each save
of a note whose file changed on disk from outside while the editor held it, and MAY record for every save:

```json
{"pkf_save": 1, "replica": "r-…" | null, "member": "m-…" | null, "path": "Projects/Roof.md",
 "loaded": "sha256:…", "saved": "sha256:…", "editor": "obsidian", "at": "2026-12-13T09:14:03Z"}
```

`loaded` is the raw hash of the bytes the editor's buffer was last loaded or reloaded from. With a replica agent the
bridge hands the record to the agent directly; in carrier mode it travels as a `save` operation of the feature log
(§2.6). A local candidate whose raw hash equals a save record's `saved` has `declared` evidence with base `loaded`.
Save evidence that arrives later than the bytes (a carrier delivered the file before the log segment) is applied when
it arrives: a version still pending or proposed is reconciled again with it.

New writes should come with an actual editor-loaded base whenever one is available. External editors that provide no
such evidence will sometimes need review. That is an unavoidable limit of taking writes from arbitrary programs: the
bytes alone cannot tell an old buffer that added text from a new buffer that removed text (§4.8, scenario 1).

## 4. Reconciliation

### 4.1 The decision table

For each path p whose local bytes differ from its base, or whose store version changed, with B the base, L the local
bytes and R the store's current accepted bytes:

| # | Situation | Outcome |
|---|---|---|
| 1 | L = B and R = B | Nothing |
| 2 | L = B, R ≠ B (only the store changed) | **Deliver** R: a checked local write with `pre` = B (§3.3); B := R |
| 3 | L ≠ B, R = B (only the replica changed) | **Submit** L with its base, if its ancestry is settled (§4.2); otherwise a version proposal (§6) |
| 4 | L = R ≠ B (the same result reached independently) | **Acknowledge**; B := R |
| 5 | L ≠ B, R ≠ B, L ≠ R; text eligible (§4.3); ancestry settled; the merge is clean and valid | **Merge**: publish the merged result M with precondition R; then deliver M to the replica with `pre` = L (§4.4) |
| 6 | As 5, but the merge conflicts (overlapping or adjacent changes, both sides changed one header entry) | Version proposal, `merge-conflict` |
| 7 | As 5, but the clean merge fails validation | Version proposal, `merge-invalid` |
| 8 | Ancestry not settled, or no base | Version proposal showing the likely bases, `outside-edit-unbased` |
| 9 | Both changed and the file is not text eligible (binary, canvas, invalid UTF-8, NUL, over the size limit) | **Both versions kept**: the store keeps R, the replica keeps L, a version proposal holds L (`versions-kept`) |
| 10 | Delete against edit (either way round) | Both kept: the edit stays where it was made, the deletion intent is recorded, a proposal asks (`delete-edit-conflict`, §5.4) |
| 11 | A confirmed rename (§5.2) | Follow the incarnation to its new path; reconcile its bytes there by rows 1–9; revalidate links ([Records §4](pkf-0.18-records.md)) |
| 12 | A possible rename | Suggest the association (`rename-suggested`); meanwhile each path is reconciled on its own |
| 13 | Absence of a path at the replica | Never a deletion: an absence observation and a delete proposal (§5.3) |
| 14 | History needed for reconciliation has expired | Bootstrap, keeping every unresolved local version (§7) |

Every outcome is a checked write ([Operations §5](pkf-0.18-operations.md)) or a proposal. No outcome overwrites bytes
that no one has seen: a delivery writes only over B, a merge writes only over L, and a publication writes only over R.

### 4.2 Ancestry: the candidate base set

A three-way merge is only as good as its base. A clean merge against the wrong base can delete more than a visible
conflict would. So the base is never guessed.

**With `declared` evidence**, C(p) is the declared base alone.

**With `replica` evidence**, C(p) is the path's newest **local anchor** together with every state the path history
records after it; B is the last of them. The local anchor is the newest state the replica took in as a local change.
When the retained path history no longer holds the anchor (it fell outside the bound, or the replica never recorded
one), the candidate set is incomplete: ancestry is **unknown** (reason `base-expired`) and the version becomes a
proposal. Agreement among the states that happen to be retained is never enough, because the editor's real base may
be one that was dropped. These are the states the file held since
the last time a local editor is known to have had the file's current content. An editor that saves its buffer
derived it from one of them. When no delivery followed the anchor, C(p) = {B}.

**Settled ancestry.** For every c in C(p), compute the outcome O(c) of rows 2–9 with c as the base (for text, the merge
of §4.3). Ancestry is **settled** when every O(c) is the same outcome with the same bytes. The result then does not
depend on which candidate the editor really started from, and the replica proceeds with it. Otherwise ancestry is
**uncertain**: the version goes into a proposal that shows each candidate as a likely base, with what merging against
it would give (§6).

- When C(p) has one member, ancestry is settled by construction.
- When the replica has no state for the path, ancestry is **unknown** (`outside-edit-unbased`, reason
  `base-unknown`).
- A candidate whose bytes are no longer retrievable (neither in the replica's base copy nor retained by the store)
  makes ancestry unknown (reason `base-expired`), never settled by its omission.
- An ordinary edit made after the editor reloaded the latest delivery settles: against an older candidate, the
  changes between that candidate and B appear identically on both sides and are taken once (§4.3 rule 2). It becomes
  a proposal only when the edit touches, or is adjacent to, text that changed within the window.

**Limit.** The rule assumes that an editor's buffer came from a state the file held within the window: after the
local anchor and within the path history's bound (16 states, 30 days). A buffer loaded before the local anchor (two
editors open on one file, one of them stale) or older than the bound is outside that assumption. A host bridge's save
record removes it; without one, the limit is stated, not hidden ([Hosts §4](pkf-0.18-hosts.md) names the editors
measured).

### 4.3 The conservative three-way text merge

This algorithm is the one merge of whole-file text in PKF. Collaboration applies its result to a collaborative
document ([Collaboration §8](pkf-0.18-collaboration.md)); Git-style merges of whole files at a store use it too.

**Eligibility.** All inputs (the base, L and R) are text: a note or a text asset by [Files §§5, 10](pkf-0.18-files.md),
valid UTF-8, without U+0000, each at most 8 MiB (`staged`). Canvases and drawings (JSON Canvas, Excalidraw) are
whole-document values and are never merged: per-node merging produced 1,017 invalid canvases in 2,500 random histories
(215 dangling edges), whole documents produced none (`proto/review5/sync/`). Bundle members merge as the files they
are; datasets are whole files. Anything else follows row 9.

**Tokens.** Each input is split into tokens: an optional leading byte-order mark (`EF BB BF`) as its own token, then
**lines**, each the shortest byte run ending in LF, CRLF or a lone CR (a CR not followed by LF), or the final bytes
without a terminator. A line token includes its terminator, and tokens compare by bytes. A UTF-8 sequence is never
split, because LF and CR are single ASCII bytes that cannot occur inside one.

**Diff.** Compute the line diff base → L and base → R with the Myers algorithm (a minimal edit script; ties broken as
`git diff` breaks them by default). A **hunk** is a maximal run of changed base tokens, or an insertion point, with its
replacement tokens.

**Merge.** Walk the base:
1. A region changed by one side only takes that side's tokens.
2. A region changed by both sides with the **same base range and identical replacement tokens** takes them once.
3. Two hunks of different sides **conflict** when their base ranges overlap, when they are **adjacent** (no unchanged
   base token separates them, two insertions at one point included), or when both change one header entry (below),
   unless rule 2 applies.
4. Any conflict stops the merge: there is no result. **Conflict markers are never written**, into YAML or anywhere.

**Validation.** A clean result M is accepted only when every check holds; otherwise the outcome is `merge-invalid`
with the failing check as its reason:

| Check | Rule |
|---|---|
| `header` | If the base, L and R each read with no header diagnostic that holds edits ([Files · App. H](pkf-0.18-files.md)), so does M; M has a header if L and R both have one; and for every top-level header key, M's parsed value equals the value of the side that changed it relative to the base (the base's when neither changed it). A line-disjoint merge that splices a block list or a multi-line scalar is caught here |
| `anchor` | Every heading anchor and block id present in both L and R is present in M exactly once; no block id occurs in M more often than in L or R; every selector in a portable annotation of this file that resolves in both L and R resolves in M ([Records §8](pkf-0.18-records.md)) |
| `terminators` | If L and R each use one line-terminator style and the styles agree, every line of M uses it. If they use different uniform styles, the merge is a conflict, not a choice |
| `bom` | M begins with a byte-order mark if L and R both do, or if exactly one side changed its presence relative to the base and that side has one |
| `size` | M is within the eligibility limit |

M's bytes are its tokens concatenated: every line keeps the exact terminator, trailing spaces and spelling of the side
it came from. Nothing is normalised.

The algorithm is deterministic. The kit's `vectors/replication/merge/` pins its outcomes (clean bytes, or the conflict
or failed check) for every case of this section; an implementation's diff may differ internally only if it gives the
same outcomes on every vector (`staged`).

### 4.4 Publication of a merge or submission

1. **Submit** to the store with a fresh precondition: the raw hash of R the merge was computed against, the path's
   incarnation, the replica's acknowledged revision, the base evidence and an operation id
   ([Operations §§3, 5](pkf-0.18-operations.md)). The publication is a checked write; type and contract validation run
   as for any write ([Contracts §5](pkf-0.18-contracts.md)).
2. If the store's bytes moved on (R changed), the submission is contested; the replica reconciles again against the new
   R, at most 3 rounds (`staged`), then makes a version proposal.
3. When the store publishes, the replica **delivers** the published bytes into its folder by §3.3 with `pre` = L. If
   the file changed meanwhile, the new bytes are a new local candidate and are reconciled in turn.
4. The receipt reports `merged-three-way` (info) with the base and both sides' raw hashes for a merge.

A retried submission carries the same operation id and returns the recorded outcome; the store never applies one
submission twice.

### 4.5 Deliveries, echoes and acknowledgements

- **Delivery ids.** Every change the store sends carries its revision id; the replica's write record (§3.3) names it.
- **Echoes** at the replica are the agent's own writes coming back (§3.3). At the store, a resubmission is recognised by
  its operation id. **No byte equality with a retained or historical state makes anything an echo**, at either end.
- **Causal acknowledgement.** After applying every change of a revision (writing it, or deciding to keep a pending
  version instead), the replica acknowledges that revision. An acknowledgement says: "every path I hold is reconciled
  with this revision, and my base for each synced path is its bytes there". The store advances the replica's frontier,
  moves its replica pin, and may release deletion records every replica has acknowledged.
- A replica that kept a pending or diverged version of a path still acknowledges the revision; its base for that path
  stays where it was, and the proposal records the store's newer R.

### 4.6 Outcomes of unknown completion

A write whose outcome is unknown when the writer restarts (a replica's write record still `intended`, or a folder
store's publication into its own folder interrupted before its outcome was journaled) is settled from durable
evidence:

- The file holds `pre`: the write did not land. Retry it.
- The file holds `post`: it landed. Complete its record and, for a store, its receipt, even when the publication turned
  out to change nothing.
- The file holds other bytes Y: someone wrote after or instead of it. C(p) = {`pre`, `post`}; reconcile Y by §4.2. If
  both candidates give the same outcome, apply it; otherwise a version proposal (`outside-edit-unbased`, reason
  `outcome-ambiguous`). Y is never merged on `pre` alone: that would apply the changes from `pre` to `post` a second
  time.

### 4.7 Whole-file inputs to a collaborative document

When the store's accepted state for a path is an open collaborative document, R is that document's current text and
the publication of row 3 or row 5 is not a plain write. Replication decides the base and hands Collaboration either a
proven base with the local bytes, or nothing:

| Replication's finding | Collaboration's action ([Collaboration §8](pkf-0.18-collaboration.md)) |
|---|---|
| Ancestry settled, merge clean and valid against the document's current text | Applied as one checked live change |
| Uncertain or unknown ancestry | A proposal; the document is untouched |
| Conflict, invalid merge, ineligible bytes | A proposal with both versions; the document is untouched |

Collaboration never infers causality for a file snapshot.

### 4.8 Worked scenarios

The texts are short; each line ends with LF.

**Scenario 1 — a delayed save (Fable C1).** A node holds `Projects/Roof.md`. Anna edits it in the web view, and its
collaborative document publishes revisions F5 … F9. Ben's laptop folder is a replica.

```
F5                         F9                          Y (Ben's save)
# Roof                     # Roof                      # Roof
- tiles: order             - tiles: order              - tiles: order
- scaffold: booked         - scaffold: booked          - scaffold: booked
                           - gutters: Thursday
                           - budget: 4,200
Notes: call Kovács.        Notes: call Kovács.         Notes: call Kovács on Monday.
(blank line before Notes in all three)
```

The agent delivered F5, then later F9, into Ben's file. Ben's editor kept the buffer it loaded from F5, he changed the
last line, and it saved Y over F9 without reloading.

- **0.17**: the node took Y as an outside edit on its last state F9 and applied diff(F9 → Y), deleting Anna's two
  lines, reported as `outside-edit-merged` (info).
- **0.18, no save record**: B = F9. Ben had not saved the note before F5 arrived, and F5 replaced the agent's earlier
  delivery, so the window holds F5 and F9: C(p) = {F5, F9}.
  O(F9) = merge(F9, Y, F9) = Y, which drops Anna's lines. O(F5) = merge(F5, Y, F9) = F9 with Ben's last line (the two
  changes are separated by the blank line). The outcomes differ: **ancestry uncertain**. Y stays in Ben's file; the
  store keeps F9; a version proposal (`outside-edit-unbased`, `ancestry-uncertain`) shows both likely bases and the
  clean merge each gives. Ben (or anyone with the right) picks "based on F5"; the merge is published. Nothing is lost.
- **0.18, with the Obsidian bridge**: its save record says `loaded` = F5. Evidence is `declared`, C(p) = {F5}; the
  merge is clean and valid; with the document open it is applied as one live change (§4.7). `merged-three-way`.
- **0.18, Ben's editor had reloaded F9 first** (Y′ = F9 with Ben's last line): O(F9) = Y′; O(F5) = merge(F5, Y′, F9):
  both sides inserted Anna's two lines identically (rule 2), Ben's line is separate, so the result is Y′. The outcomes
  agree: settled. Y′ is submitted without a proposal. The ordinary case costs no review.

**Scenario 2 — a deliberate restore (Fable C2).** The store holds F10 = F9 with the last line changed to
`Notes: call Kovács. Bring drawings.` by live typing. Someone restores F5's bytes.

- **0.17**: F5 equalled a retained known state, so it was an echo; nothing merged, and the next flush wrote the current
  text back over it. The restore vanished without a diagnostic.
- **0.18, through Git** (`git revert` in a clone; the inbound commit's parent blob is F9, so evidence is `declared`):
  merge(F9, F5, F10) removes Anna's two lines and keeps the typed last line (the two changes are separated by the blank
  line). The result is published as a new revision (or one live change). The restore is a change, not an echo, and no
  later publication undoes it: the document now contains it.
- **0.18, through an independent SQL publication** whose read revision is F9: the same, with F9 as the declared base.
- **0.18, a file copied over the replica's file**: the agent's last write record for the path is F9's, so F5 is not an
  echo. If the agent delivered only F9 since Ben's last save, C(p) = {F9}: merge(F9, F5, F10) as above, settled; the
  restore is published. If it had also delivered F7, the outcomes for F7 and F9 differ, and a version proposal asks
  "restore this older version?" with both likely bases. In neither case is the restore discarded.

**Scenario 3 — a re-created file with identical bytes (Astra C6).** Two replicas, A and B, hold `Inbox/Idea.md` with
bytes X, incarnation i1.

1. On A, the person deletes it through the Obsidian bridge: an explicit delete (§5.4). The store publishes the deletion
   of i1 and records it. B receives it, finds its file still holding X (its base), removes it, and records the deletion
   of i1.
2. On A, the person later pastes the same text back into a new `Inbox/Idea.md`: bytes X again. A's state for the path
   is `absent` after a deletion **A originated**; a new file there is a local create. A submits a create; the store has
   no entry at the path, publishes it and assigns incarnation i2. B delivers it as a new file (no-replace). Nobody
   decides by bytes that X is "the old file": i2 is a new incarnation, and the deletion of i1 does not apply to it.
3. Variant: B's folder is also carried by Dropbox, which re-delivers the old X to B just after B removed it. B's state
   for the path is `absent` after a deletion **B applied as a delivery**, and the new bytes equal i1's last bytes:
   `file-reappeared`. The file stays on B's disk and becomes a version proposal ("restore the deleted file?"); it is not
   published and not removed. When i2's create reaches B, L = R: B acknowledges, binds the path to i2, and the
   proposal closes as superseded.

0.17 judged the reappeared file against its old location state, decided that equal bytes were a stray copy, and
removed it again.

**Scenario 4 — a crash between a publication and its record (Fable M1).** A folder store publishes N over X into its
own folder; the process dies before journaling the outcome; a carrier then writes Y over N. On restart the write
record is `intended`, the file holds Y. C(p) = {X, N}. If Y = N plus an edit e apart from the text that changed
between X and N, then merge(X, Y, N) = N + e = Y (the change from X to N appears identically on both sides and is
taken once), so the outcomes agree and Y is applied; N's receipt completes. If Y = X plus e, the outcomes differ, and Y becomes a version proposal. 0.17 merged diff(X → Y) and
inserted the text from X to N a second time.

## 5. Renames, deletes and incarnations

### 5.1 Incarnations

An **incarnation** is one continuous existence of a file: it begins when the store publishes a create at a path, it
follows confirmed renames, and it ends with a deletion. Its id is `i-` followed by 32 lowercase hex digits, assigned by
the store at the create and kept in store-side and replica state, never in the file. A path that is deleted and later
created again has a new incarnation, **whatever its bytes**. Identical bytes never establish identity
([Records §4](pkf-0.18-records.md)).

### 5.2 Renames

| Evidence | Result |
|---|---|
| A rename through plainkeep: an Operations `rename`, a bridge's rename event (Obsidian reports one), a store publication | **Confirmed**: the incarnation moves to the new path |
| A unique, verified, uncontested note id ([Records §4](pkf-0.18-records.md)) in the header of a new path, whose old path became absent in the same reconciliation | **Confirmed** |
| The same file id on one file system, with the old path absent and the new one new | Supporting evidence only: **possible** |
| Similar or identical bytes; a Git rename detected by similarity | **Possible** |

A confirmed rename is submitted as a `rename` with the incarnation, the old and new paths, the base raw hash at the old
path and the precondition that the new path is free at the store. An edit made with it is reconciled at the new path
with the same base. A **possible** rename is never applied as one: each path is reconciled on its own (the new path as
a create, the old one as an absence), and a proposal suggests the association (`rename-suggested`); accepting it turns
the pair into a rename and keeps the incarnation.

Two different confirmed renames of one incarnation, or a rename onto an occupied path, meet at the store's
preconditions: the first applies, the second is contested and becomes a proposal (`rename-conflict`); the replica's
file stays where its person put it until the proposal is decided. A rename that changes only the case or Unicode
normalisation of a name on a replica whose file system cannot hold both spellings follows the collision keys of
[Files §8](pkf-0.18-files.md).

### 5.3 Absence is not deletion

A path missing from the replica can mean a person deleted it, a carrier excluded or has not yet delivered it, an
operating system evicted it, or a program moved it aside. Absence alone never deletes anything anywhere.

- The replica records an **absence observation** (`absence-observed`, info), sets the path to `absent`, and submits a
  **delete proposal** naming the incarnation and its base raw hash. A host presents such proposals in one batch.
- While the delete proposal is pending, the agent does not write the path back (it respects the person's local
  intent) and does not remove it anywhere else.
- If the proposal is accepted, the store publishes the deletion of that incarnation. If it is declined, the replica
  writes the store's bytes back by §3.3.

### 5.4 Explicit deletes and deletion records

A deletion is published only from an explicit intent: an Operations `delete`; a delete a host bridge confirmed as a
person's act; an accepted delete proposal. In carrier mode, an explicit delete confirmation for a known id travels as
a `delete` operation of the feature log (§2.6); it records the observed intent and **never removes a carrier file on a
receiving peer**.

At a replica, a delivered deletion of incarnation i at path p is applied only while the file still holds i's base
bytes (`pre` = B). If the person changed the file meanwhile (L ≠ B), it is delete against edit: the file stays, its
version becomes a proposal ("restore the deleted note with these changes?"), and the deletion stays published
(`delete-edit-conflict`). Symmetrically, an edit delivered for an incarnation the replica holds as `delete-pending`
keeps the deletion intent in its proposal and the edit at the store.

The store retains each deletion record until every registered replica has acknowledged a revision at or after it, or
has been expired (§2.3). A replica that returns after its deletion records were released bootstraps (§7).

### 5.5 A file reappears

A file that appears at a path whose last incarnation the replica holds as deleted is:

- a **local create** (a new incarnation) when the deletion originated at this replica or when its bytes differ from the
  deleted incarnation's last bytes;
- a **reappearance** (`file-reappeared`, warning, hold) when the deletion was applied here as a delivery and the bytes
  equal the deleted incarnation's last bytes: a carrier redelivering an old copy and a person restoring the file look
  the same. The file stays; a version proposal asks whether to restore it. It is neither published nor removed.

## 6. Unresolved versions and proposals

Every version this part cannot settle is preserved as a **version proposal**: a proposal of
[Operations §6](pkf-0.18-operations.md) whose payload is the whole version's bytes, with these fields:

```json
{"pkf_version_proposal": 1, "replica": "r-…", "path": "Projects/Roof.md", "incarnation": "i-…",
 "version": "sha256:…", "reason": {"code": "outside-edit-unbased", "reason": "ancestry-uncertain"},
 "current": {"revision": "<revision id>", "raw_hash": "sha256:…"},
 "candidates": [
   {"base": "sha256:…", "origin": {"delivery": "<revision id>"}, "outcome": "clean", "result": "sha256:…"},
   {"base": "sha256:…", "origin": {"delivery": "<revision id>"}, "outcome": "conflict"}],
 "evidence": "declared" | "replica" | "none", "observed_at": "…"}
```

- **Likely bases** are the candidates, newest first, each with the outcome a merge against it gives. A reviewer sees
  which base gives a clean merge and what it would publish.
- The local file keeps the version. The path is `diverged`: deliveries for it update `current` in the proposal and are
  not written over the version. Further local edits update the same proposal (one open version proposal per replica
  and path), never a new one per save.
- **Resolution** is a checked publication chosen by a person: publish the version, publish a candidate's merge, keep
  the store's bytes, or publish an edited result. Its precondition is the proposal's `current`. Then the replica
  delivers the decided bytes over its version with `pre` = the version's raw hash.
- Discarding a version is an explicit decision recorded in the proposal's outcome. Until then, the replica keeps its
  bytes even if the person's editor no longer shows them.
- A replica offline when it finds an unresolved version keeps it as a pending local version and submits the proposal
  on reconnect.

## 7. Bootstrap and expired history

A replica **bootstraps** when it has no usable state for its store: a new replica; state lost or restored
(`state-restored`); its acknowledged revision no longer served by the store (history expired, registration expired);
the store's generation changed (a restore, [Transfer §7](pkf-0.18-transfer.md)); the store moved
([Transfer §3](pkf-0.18-transfer.md)). It is reported `replica-bootstrap` (info) with the reason.

1. **Register** (§2.1), with a new replica id when its state was restored or lost. The store answers with its current
   revision R* and generation.
2. **Pin** R* for the bootstrap.
3. **Reconcile every path** of the local folder and of R*:

   | Local | R* | Surviving replica state for the path | Outcome |
   |---|---|---|---|
   | bytes = R*'s | present | any | Bind: B := R*, `synced` |
   | absent | present | any | Deliver (no-replace) |
   | present | absent | a pending local version never submitted | Submit it as a create |
   | present | absent | synced at a revision of the current generation, with a deletion record available | §5.4 |
   | present | absent | anything else | Keep the file; a version proposal asks whether to keep or delete it |
   | bytes ≠ R*'s | present | a base B whose bytes the replica holds and whose revision is in the current generation | Reconcile normally by §4 |
   | bytes ≠ R*'s | present | a base from a retired generation | Keep the file; version proposal, `outside-edit-unbased`, reason `generation-retired`, with the retired base shown as a likely base ([Transfer §7](pkf-0.18-transfer.md)) |
   | bytes ≠ R*'s | present | none | Keep the file; version proposal, `outside-edit-unbased`, reason `base-unknown` |

4. **Acknowledge** R*.

A bootstrap **never overwrites a local file merely because its cursor expired**, never deletes a local file, and keeps
every unresolved local version. Pending submissions whose preconditions name a retired generation are quarantined by
[Transfer · Quarantine of returning changes](pkf-0.18-transfer.md) and become proposals here.

## 8. Carriers

### 8.1 Carrier mode

**The carrier owns note and asset paths and bytes.** It delivers creates, edits, moves and deletes. Plainkeep's feature
log carries only feature state: identity holds and resolutions, explicit delete confirmations for known ids, module
requests and revocations, membership, the applying member's role, and save evidence. Proposals and their outcomes
travel as files. A receiving peer reads Markdown changes from the carrier; it never applies a Markdown mutation from
the feature log.

**Absence.** A complete local scan can establish that a path is missing on this device. It cannot establish deletion or
absence elsewhere. A placeholder gives no evidence of the current header, id or deletion. A remembered id may hold a
local action while the file is unavailable; it cannot serve as the second observed header in a shared contest. An
unreadable file is present and unreadable. A foreign file with the same id remains a candidate in a contest.
Conflicting or late carrier bytes remain as delivered until the person makes a checked repair. Nothing is deleted
because it is missing somewhere: only an explicit delete deletes.

**Identity holds.** An identity hold persists through local absence. On receiving a resolution before its checked
header changes, keep the hold and wait for those headers. On receiving the headers first, keep the hold until the
resolution arrives. Require all named postimages and a single current keeper. A mismatch, an unhydrated candidate or a
reused path keeps the hold open. An unlisted duplicate that arrives after confirmation reopens the hold.

**A folder store under a carrier.** When the carrier also delivers into a store's own folder (a node in the node
topology, [Core r18 §14](../engine/core-r18.md)), those deliveries are writes the store did not make. The store
reconciles them by §4, with its own publications into the folder as its write records (§3.3) and its current accepted
state as R. With an open collaborative document, §4.7 applies. This is how a carrier round trip that lags a
publication is caught (scenario 1).

### 8.2 Carriers in practice

| Carrier | What it delivers | Its own conflict handling | What plainkeep assumes |
|---|---|---|---|
| **Syncthing** | Whole files between devices directly | When two devices changed a file with different content, one is renamed to `<filename>.sync-conflict-<date>-<time>-<modifiedBy>.<ext>`; conflict copies then propagate as ordinary files ([Syncthing: Understanding Synchronization](https://docs.syncthing.net/users/syncing.html)) | A conflict copy is an unresolved version of its original path (§8.4) |
| **iCloud Drive** | Whole files; evicts files to dataless placeholders | Keeps alternative versions that only the operating system shows; they are repair evidence, never a source of bytes plainkeep reads | Placeholders are present and unavailable (§3.2). A Linux node cannot be an iCloud client. Device state lives outside the folder; no database in a replicated folder (`proto/real/icloud/`) |
| **Obsidian Sync** | Whole files between Obsidian copies | Markdown merged with Google's diff-match-patch; other files: last modified wins; an option creates separate conflict files instead ([Obsidian Help: Troubleshoot Obsidian Sync](https://help.obsidian.md/sync/troubleshoot)) | Its merged bytes are a carrier delivery with no evidence of a base; never treated as a proven merge. Recommend the conflict-file option for a folder that is also a replica |
| **Dropbox** | Whole files | A conflicted copy, its name extended with the editor's name, "conflicted copy" and the date ([Dropbox Help: What's a conflicted copy?](https://help.dropbox.com/organize/conflicted-copy)) | As Syncthing (§8.4) |
| **Git** | Commits; pull, merge, checkout, reset | Three-way merge with conflict blocks | §8.6 |

Which carrier combinations are qualified for a topology, and the acceptance run that qualifies one, are
[Core r18 §14](../engine/core-r18.md)'s.

### 8.3 Verified delivery

A carrier has verified feature-log delivery only when a fresh peer with no local engine state has rebuilt the expected
state from what that carrier delivered: the feature-log segments and checkpoints, and the proposal and outcome files
under `plainkeep/proposals/`. Compare the applied operation ids and the resulting feature state with the expected
coverage, and the proposal files with the expected set. Record the carrier and the settings used. Publication on the
first peer, a visible shared directory or an upload indicator do not establish delivery. An omitted or unhydrated
segment leaves delivery unverified (`delivery-unverified`). File delivery and feature-log delivery are measured
separately: the carrier may deliver a note while its feature state is still missing, and a probe that arrives in the
log proves nothing about a note's bytes. A Markdown citation is carried with its containing file and can be lost in a
carrier conflict.

### 8.4 Carrier conflict copies

A file whose name matches a carrier's conflict-copy pattern (§8.2; the patterns are part of each carrier profile in
[Replica 1 §5](../engine/replica-1.md)), and whose original path exists, is recognised as an **unresolved version of the
original** (`carrier-conflict-copy`, info): at a replica or a folder store it becomes a version proposal on the
original path with evidence `none`, and is not published as a new note. The conflict-copy file stays in the folder
until the proposal is decided; then the agent removes it only while it still holds the proposed bytes. A conflict copy
whose original does not exist is an ordinary new file.

### 8.5 Carrier groups and overlap

A **carrier group** is a set of folders one carrier keeps in step: the folders of one Obsidian Sync vault, one iCloud
Drive folder on several devices, one Syncthing folder, one Dropbox folder, the clones that pull from one Git remote.

- A replica or a folder store MAY share a carrier group with copies that are not replicas of the same store (a phone's
  Obsidian, a second computer that only edits files, a Git clone). Their saves arrive as local changes and are
  reconciled by §4.
- **Two replicas of one store in one carrier group**, or a store's own folder and one of its replicas in one group, are
  `replica-overlap` (warning, hold): one local change enters through two replicas. Detected when two registrations
  declare the same carrier group, or when the store finds a submission equal to a version another replica of the same
  group submitted. While it lasts, deliveries, acknowledgements and settled single-side submissions (rows 2–4) continue,
  and every merge (row 5) from the overlapping replicas becomes a proposal. A person removes the overlap: turn the
  carrier off on one device, or make one copy a non-replica.

### 8.6 Git as carrier

When every copy is a clone, Git is the carrier, with the rules of [Hosts §3](pkf-0.18-hosts.md):

- A Git merge policy must preserve conflicts that need a person's review: `merge=union` can hide a header conflict by
  putting the second header in the body. A note with a complete conflict block is `conflict-markers`
  ([Hosts §3](pkf-0.18-hosts.md)), and structured edits to it hold until a person resolves it.
- A pull, merge, checkout or reset in a replica or folder store triggers a full reconciliation (§3.1). Each changed file
  whose commit's parent blob is known has `declared` evidence (that blob is its base).
- A path missing after a Git operation is a local observation (§5.3). Before a checkout or a pull that changes the tree,
  the engine checks the index, the source tree and the destination tree for collisions ([Files §8](pkf-0.18-files.md)):
  a source case collision deleted the other branch's note in an earlier APFS experiment.
- **Git as history** under another carrier is not a carrier ([Transfer · Recording history in Git](pkf-0.18-transfer.md)). Device state never
  lives in the working tree ([Hosts §3](pkf-0.18-hosts.md)).

### 8.7 Evidence

| Rule | Evidence |
|---|---|
| Carrier histories | `proto/review6/carrier/`: 15 scenarios and 14 batches of 300 random histories over six modelled carriers; zero scan writes or automatic id rewrites in 4,200 histories; round-seven checks in `proto/review7/carrier/` |
| Byte-identical replacement | A byte-identical path replacement passed the old hash-only precondition in 12 of 12 cases: hashes alone do not establish incarnations (§5) |
| Holds and copies | On 300 adversarial histories, a four-scan policy let 23 references follow a copy; holding immediately reduced that to 5, all in the unobserved-copy class, and raised attention items by 420 (simulation counts) |
| Feature log | `proto/review4/`: forks, rewinds, carrier exclusions, phone kills and compaction; the custody and durability figures of §2.6 |
| Canvases | `proto/review5/sync/`: whole-document values (§4.3) |

These migrate to the kit's `vectors/replication/`. The folder replica protocol of §§2–7 has no evidence yet; its
fixtures are listed in §9.2.

## 9. Claims and diagnostics

### 9.1 Claims

| Claim | Requires | Limits a claim may name |
|---|---|---|
| `replica-folder` | At a replica or folder store: the state of §2.2 with the machine-local marker; §3 detection, write records and base evidence; §4 reconciliation with the candidate-base check, the merge and its validation, and the vectors of `vectors/replication/merge/`; §5; §6; §7; §8 recognition of the carriers it names; members and the feature log (§§2.4–2.6) when it claims carrier mode; the fixtures of §9.2 | Carrier mode only (no store-attached replica); text merge off (rows 5–7 become proposals); the carriers recognised |
| `replica-history` | At a store: registration, the change feed with delivery ids, causal acknowledgements, replica pins, deletion records retained until acknowledged, incarnations, idempotent submissions, bootstrap, generation reporting (§§2.1, 2.3, 4.4–4.5, 5.4, 7) | Maximum registered replicas; `retire_after` |

### 9.2 Fixtures

Each is `staged`, in `vectors/replication/`:

| Fixture | Expected |
|---|---|
| `delayed-save` | Scenario 1, with and without a save record, and with a reloaded buffer: a proposal, a clean merge, a plain submission |
| `deliberate-restore` | Scenario 2 through Git, SQL and a file copy: never discarded; never an echo |
| `recreated-identical` | Scenario 3: a new incarnation; the reappearance variant a proposal; nothing removed |
| `crash-after-publication` | Scenario 4: no duplicated text |
| `stale-redelivery` | A carrier redelivers an older state into a replica: a proposal, never a silent revert |
| `adjacent-insertions` | Two insertions at one point: a conflict, never an interleaving |
| `header-block-list` | Line-disjoint edits inside one YAML block list: `merge-invalid` (`header`) |
| `terminators` | CRLF on one side, LF on the other: a conflict; mixed-terminator input preserved byte for byte when clean |
| `bom` | One side adds a BOM: kept once |
| `binary-both-changed` | Both versions kept |
| `delete-edit` | Both orders: the edit and the deletion intent both kept |
| `absence` | A file evicted or excluded by a carrier: an absence observation; nothing deleted elsewhere |
| `rename-id` | A confirmed rename by unique id; a possible rename by similarity, suggested |
| `rename-concurrent` | Two renames of one incarnation: one applies, the other a proposal |
| `conflict-copy` | Syncthing and Dropbox conflict copies recognised as versions of their originals |
| `watcher-overflow` | Events dropped during a burst: the full reconciliation finds every change |
| `size-mtime-trap` | An in-place edit keeping size and modification time: detected by change time or hash |
| `bootstrap-expired` | A replica returns after its history and deletion records expired: every local version kept |
| `bootstrap-generation` | The store was restored: pending versions `generation-retired`, shown with their retired base |
| `replica-overlap` | Two replicas in one Syncthing folder: merges become proposals; nothing enters twice |
| `idempotent-submit` | A submission retried after a lost answer: applied once |

### 9.3 Diagnostics

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `outside-edit-unbased` | warning | hold | A version's ancestry is not proven: `base-unknown`, `base-expired`, `ancestry-uncertain`, `outcome-ambiguous`, `generation-retired` or `ineligible-bytes`. It is kept as a version proposal showing its likely bases (§§4.2, 4.6, 6, 7) |
| `merge-conflict` | warning | hold | Both sides changed overlapping or adjacent text, or one header entry; a version proposal (§4.3) |
| `merge-invalid` | warning | hold | A clean merge failed validation (`header`, `anchor`, `terminators`, `bom`, `size`); a version proposal (§4.3) |
| `merged-three-way` | info | report | A merge was published, with its base and both sides' raw hashes (§4.4) |
| `versions-kept` | warning | hold | Both sides changed a file that is not text eligible; both versions kept (§4.1 row 9) |
| `delete-edit-conflict` | warning | hold | A deletion met an edit; both kept (§5.4) |
| `absence-observed` | info | report | A path is missing locally; a delete proposal was raised, nothing deleted (§5.3) |
| `rename-suggested` | info | report | A possible rename; the association is proposed (§5.2) |
| `rename-conflict` | warning | hold | Concurrent renames of one incarnation, or a rename onto an occupied path (§5.2) |
| `file-reappeared` | warning | hold | A file deleted here by a delivery reappeared with identical bytes; kept as a proposal (§5.5) |
| `replica-bootstrap` | info | report | The replica bootstrapped (`new`, `state-restored`, `history-expired`, `registration-expired`, `generation-changed`, `store-moved`); unresolved versions kept (§7) |
| `replica-unknown` | error | refuse | A submission from a replica id the store has not registered, or has expired (§2.3) |
| `reconcile-forced` | info | report | A full reconciliation ran, with its trigger (§3.1) |
| `carrier-conflict-copy` | info | report | A carrier's conflict copy was recognised as a version of its original (§8.4) |
| `replica-overlap` | warning | hold | Two replicas of one store, or a store and its replica, are in one carrier group; merges become proposals (§8.5) |
| `delivery-unverified` | info | report | Feature-log delivery over this carrier route has not been verified by an empty-peer rebuild (§8.3) |
| `replication-fork` | error | refuse | A member id has two valid segments for one counter, valid segments it never wrote, or a peer acknowledging more of its log than it has; the id is fenced and the device rejoins as a new member (§2.6) |
| `state-restored` | error | refuse | Device or replica state was restored or copied from another device (the machine-local marker disagrees); it is not opened, and the copy rejoins or re-registers as new (§2.4) |
| `segment-invalid` | warning | report | A segment's trailer or name hash fails; it is ignored, deleted on recovery and republished from the outbox (§2.6) |
| `beyond-frontier` | warning | refuse | An operation of a retired member lies beyond its agreed frontier; it is kept as evidence (§2.4) |
| `outcome-unauthorised` | warning | refuse | A proposal outcome was recorded by a member that was not the applying member for that term; it is kept as evidence (§2.5) |

Codes this part uses and does not own: `applier-conflict`, `conflict-markers` ([Operations §10](pkf-0.18-operations.md),
[Hosts §3](pkf-0.18-hosts.md)); `generation-retired` as a hold of returning changes ([Transfer §10](pkf-0.18-transfer.md));
`outside-edit-merged`, `header-merge-invalid` and `merge-overlap` for collaborative documents
([Collaboration §13](pkf-0.18-collaboration.md)); `id-contested` and identity holds ([Records §12](pkf-0.18-records.md)).

## 10. Changes from 0.17

**Changed**
- Replication is its own part, separate from collaboration, and works with a plain editor when no collaborative
  document exists (R225, R191).
- Outside edits are reconciled by one protocol (§4), owned here: Operations 0.17 §8.8, Capabilities 0.17 §2.6.6 and
  Core r17 §7.6 are replaced (R225; fixes Fable C1, C2, M1, Astra C1, C2).
- A base is never inferred from the nearest retained bytes; a version whose ancestry depends on which candidate base was
  real is a proposal showing its likely bases (§4.2) (R225).
- Echoes are recognised only by the agent's own write records and by operation ids; equality with a retained state
  makes nothing an echo (§§3.3, 4.5) (R225; fixes Fable C2, Astra C2).
- Merging a whole file is the conservative three-way text merge of §4.3 on line tokens with byte-exact terminators and
  BOM, adjacency as conflict, no conflict markers, and header, anchor and terminator validation. Collaboration applies
  its result to a collaborative document (R225, R228).
- Path incarnations and explicit, acknowledged deletion records replace location states; a re-created file with
  identical bytes is a new incarnation (§5) (R225; fixes Astra C6).
- Outcomes of unknown completion are settled from write records (§4.6) (R230; fixes Fable M1, Astra M10).
- `outside-edit-unbased` keeps its name with new reasons. Two replicas of one store in one carrier group are the new code `replica-overlap` (§8.5).
- The claims `replication` and `live-replication` are replaced by `replica-folder` and `replica-history` (R167).

**New**
- §2.1 registration; §2.2 durable replica state; §2.3 store-side state with replica pins and retained deletion records
  (R225).
- §3 change detection: watchers as hints, full reconciliation triggers, the change-time rule, write records, base
  evidence and save records; the `save` operation of the feature log (R225).
- §6 version proposals with likely bases; §7 bootstrap that keeps every local version, including across a restore
  (R225, R201).
- §8.2 carriers in practice, §8.4 conflict-copy recognition (R225).
- §4.8 the worked scenarios for Fable C1 and C2 and Astra C6.
- Diagnostics `merge-conflict`, `merge-invalid`, `merged-three-way`, `versions-kept`, `delete-edit-conflict`,
  `absence-observed`, `rename-suggested`, `rename-conflict`, `file-reappeared`, `replica-bootstrap`, `replica-unknown`,
  `reconcile-forced`, `carrier-conflict-copy`, `replica-overlap`.

**Removed**
- **Cross-member live-document replication** (Capabilities 0.17 §2.6, Core r17 §7.10, `files_sync: live`, the claim
  `live-replication`, live members, locations, known states, the flusher role of the applying member, the live map
  side channel). It is kept as a research note with its fixtures: [Capabilities 0.17 §2.6](pkf-0.17-capabilities.md)
  and its exit criteria §2.6.13 remain the record (R234).
- **Managed mode** stays retired ([Capabilities 0.16 §2.6](pkf-0.16-capabilities.md) keeps its text); a manifest with
  `files_sync: plainkeep` opens read-only with `feature-unsupported` ([Files §4](pkf-0.18-files.md)) (R234).
- The 0.17 echo rule (a retained known state of any kind is an echo), the stale-save heuristic, and the nearest-state
  base (R225).
- The 0.17 rule that a file reappearing with bytes equal to its old location state is a stray copy and is removed
  (R225).
- Diagnostics `flush-unauthorised` and `live-document-duplicate`, retired with cross-member live replication and never
  reused (R234). `carrier-overlap` (0.17: two live members' locations in one carrier group, so one outside edit could enter
  twice) is retired with them and never reused (R234). `live-document-unavailable` leaves this part: Collaboration keeps it for a live client that never
  fetched a document and shows the note as its published file ([Collaboration §13](pkf-0.18-collaboration.md)).
- The manifest key `files_sync` keeps only `carrier`; `live` is retired with live replication (R234).
