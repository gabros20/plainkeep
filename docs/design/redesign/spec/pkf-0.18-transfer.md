---
doc: pkf-0.18-transfer
title: "PKF 0.18 · Transfer"
kind: spec
status: current
date: 2026-12-13
---
# PKF 0.18 · Transfer

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **New in 0.18**; takes over copy, move, archives, exports, snapshots, backups, restore, history and the round-trip fixtures from [Storage 0.17 §§5.13, 7–10](pkf-0.17-storage.md)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Inventory](pkf-0.18-inventory.md) · [Storage](pkf-0.18-storage.md) · [Store-SQL](pkf-0.18-store-sql.md) · [Replication](pkf-0.18-replication.md) · [Collaboration](pkf-0.18-collaboration.md) · [Records](pkf-0.18-records.md) · [Conformance](pkf-0.18-conformance.md)

This part says how a vault leaves one place and arrives in another without losing a byte: a verified **copy**, a
**move** of write authority, **archives and exports**, **snapshots**, **backups**, **restore** into a fresh
generation, and what a take-out says about history, drafts and work still awaiting resolution. It is for
implementers of the claims `transfer-copy`, `transfer-move`, `backup-vault` and `recovery-service`, and for anyone
who must be able to leave a service with everything they own. MUST, SHOULD and MAY follow RFC 2119.

Nothing in this part has run against an implementation. Every rule is `staged` except where §9.3 names evidence
carried from earlier rounds.

## 1. Scope

### 1.1 What this part owns, and what it does not

| Owned here | Owned elsewhere |
|---|---|
| The copy pipeline and its preview binding (§2) | The logical vault, `pkf-tree/2`, the folder encoding, what a round trip keeps and the refusal set: [Inventory §§2–5](pkf-0.18-inventory.md) |
| The move state machine and its recovery (§3) | Capture consistency of a folder: [Inventory §6](pkf-0.18-inventory.md) |
| Archive containers, the SQLite snapshot export, exports that are not transfers (§4) | Revisions, lineage, generations as fields, placement, publication, pins and retention: [Storage §§2–6](pkf-0.18-storage.md) |
| Bucket snapshots: layout, publication, verification, recovery (§5) | The SQL of every transition, table and view: [Store-SQL §4](pkf-0.18-store-sql.md) |
| Vault backups, store backups, service recovery backups (§6) | Store integrity refusals (`content-missing` …): [Storage §11](pkf-0.18-storage.md) |
| Restore, generation claims and quarantine of returning changes (§7) | Reconciling a folder replica with a store: [Replication](pkf-0.18-replication.md) |
| History, drafts and unresolved work in a take-out; recording history in Git (§8) | Live documents, their publication and retirement: [Collaboration §§7, 10](pkf-0.18-collaboration.md) |
| Fixtures and the round-trip proof (§9) | Portable semantic state under `plainkeep/`: [Records §11](pkf-0.18-records.md) |

How Core carries these rules out (the transfer journal, the adapters, the coordinator process) is
[Core r18 §13](../engine/core-r18.md).

### 1.2 Terms

| Term | Meaning |
|---|---|
| Source, destination | Where a vault is read from and where it is materialised. Either is a folder, a database store ([Storage §3](pkf-0.18-storage.md) profiles), a bucket snapshot, an archive or a backup store |
| Revision | A published event of a lineage ([Storage §2](pkf-0.18-storage.md)): `store_id`, `generation`, `sequence`, `parent_revision`, `vault_tree`, `host_tree`, `root_trees`, `writer_term`, `publication_id`, `published_at`. A folder source has a **capture** instead (§2.2) |
| Selection | What a transfer carries: the vault inventory, the selected host overlay with its structural ancestors, the captured roots, and the optional packages of §8 ([Inventory §5](pkf-0.18-inventory.md) defines the first three) |
| Closure | The selection plus every byte its manifests name |
| Transfer id | A random 128-bit identifier, written `t-` and 32 lowercase hex digits, chosen once per transfer. Every durable record of a transfer names it; every step is idempotent by it |
| Transfer record | The coordinator's durable record of one transfer: id, kind, source, destination, selection, pinned revision or capture, preview digest, approval, step reached, diagnostics. Kept in the coordinator's device state or service database ([Core r18 §13](../engine/core-r18.md)); never in the vault |
| Preview digest | The SHA-256 of the canonical JSON of what the person is asked to approve (§2.4) |
| Receipt | The transfer's final, immutable account (§2.7) |
| Coordinator | The process that runs a transfer: the engine on one machine, or the service |
| Copy | A transfer that leaves the source authoritative. The destination is a verified snapshot |
| Move | A transfer that hands write authority from the source to the destination (§3) |
| Exact result | A destination whose manifests equal the pinned source's byte for byte |
| Incomplete result | A destination that carries less than the selection, with every omission named; never presented as exact (§2.8) |

### 1.3 Kinds of transfer

| Transfer | From → to | Kind |
|---|---|---|
| **Import** | a folder or Git working tree (A0–A4) → a database store | copy; a move when the person stops working in the folder |
| **Export** | a database store → a folder, Git or an archive | copy |
| **Take-out** | a hosted store → anything the owner chooses; MAY be served from a bucket snapshot (§5) | copy by default; a move when the owner leaves the service |
| **Migrate** | between two stores, two folders, two machines | move |
| **Backup**, **restore** | any → a backup store (§6); a backup or snapshot → a fresh destination (§7) | copy; a restore starts a fresh generation |

A copy and a move never create two independently writable authorities for one lineage. Keeping a folder and a store
both writable with their changes reconciled is replication ([Replication](pkf-0.18-replication.md)), not a transfer.
A **deliberate fork** (the person keeps writing in both) is allowed only as an explicit choice: the destination's
first revision names its origin and starts a new lineage, and nothing reconciles the two afterwards.

## 2. Copy

A verified copy in both directions (folder → store, store → folder, store → store, folder → folder, store → archive,
archive → folder) is the first transfer an implementation ships. Move (§3) is built on it and ships after it.

### 2.1 The pipeline

Every copy runs these steps in this order. A step that cannot complete stops the transfer with its diagnostic and
leaves the source as it was.

```
1. Capture        pin a revision of the source (§2.2)
2. Close          compute and check the selected closure; list every refusal at once (§2.3)
3. Bind           show the preview of the pinned closure; the approval binds its digest (§2.4)
4. Materialise    stage into a fresh destination (§2.5)
5. Verify         independently re-read every staged byte; manifests must equal the pinned ones (§2.6)
6. Record         write the receipt (§2.7); a copy destination becomes readable
```

The order is normative. A preview is never shown before the pin, and an approval never covers bytes other than
those it previewed (0.17 previewed first and pinned second; a publication between the two could change what was
approved).

### 2.2 Capture

| Source | Capture |
|---|---|
| A database store | Ask Collaboration to publish every open live document in scope ([Collaboration §7](pkf-0.18-collaboration.md)) and wait for those publications to commit; then read the current head and **pin** its revision ([Storage §6](pkf-0.18-storage.md)). A document whose publication is held or whose owner is unavailable is pinned at its last published bytes; the preview and receipt list it with the Collaboration code |
| A folder | The engine catches up (its queue of observed changes drained) and **no plan is partial**, or the step holds with `source-busy` ([Core r18 §5](../engine/core-r18.md)). Then a capture by [Inventory §6](pkf-0.18-inventory.md), which records the raw hash of every entry and states its **consistency**: `filesystem-snapshot`, `controlled-quiescence` or `observed-inventory`. Each file is captured and verified **against the pinned raw hash**, never against size and timestamps. A bounded number of retries (default 3) re-read only what drifted; then the transfer fails with `capture-drift` |
| A bucket snapshot | Its `head.json` and manifests, read and verified by §5.4 |
| An archive or backup store | Its descriptor and manifests, verified by §4.2 or §6.1 |

The capture names a **source revision**: the pinned revision of a store or snapshot, or, for a folder, the capture's
manifest hashes with its consistency and time. A folder capture whose consistency is `observed-inventory` is a
verified observed inventory: every file was read whole and hashed, but nothing proves the files coexisted at one
instant. The receipt says so; a person who needs a point-in-time copy of a folder with an active outside writer uses
a volume snapshot or pauses that writer.

A pin holds until the transfer's receipt is written and, for a move, until the source is `moved` or `active` again.
Retention never releases anything a pin reaches ([Storage §6](pkf-0.18-storage.md)).

### 2.3 The closure and the refusal set

From the capture, the coordinator computes the **closure**: the vault manifest, the host overlay manifest with its
structural ancestors, each captured root's manifest, each selected package's manifest (§8), and every byte any of
them names. It then checks, before any byte moves:

1. every refusal of [Inventory §5](pkf-0.18-inventory.md), for every path of the closure, against the destination's
   probes ([Inventory §4](pkf-0.18-inventory.md));
2. the **combined destination namespace**: the vault paths, the host overlay paths, generated package paths (§8.4)
   and remapped root paths together, under the destination's collision rules. A vault and a host overlay that each
   pass alone can collide together (`destination-collision`);
3. for a store source, every `contents` row and bucket object the manifests name is present
   ([Storage §11](pkf-0.18-storage.md): `content-missing`, `object-missing`, `manifest-missing`).

Every refusal is reported at once, each with its path. Nothing is approximated: a symbolic link is never replaced by
its target, a special file never dropped, a colliding name never renamed, an unknown mode never written as `f`.

### 2.4 The preview and its digest

The preview shows the pinned closure: the source revision and its consistency; entry counts and bytes for the vault,
the host overlay, each root and each package; the host entries found and which are selected (the others reported
`host-state-excluded`); unavailable references; the destination and its probes; whether modes will be `recorded`,
`evidenced` or `unverifiable`; every refusal; the live documents pinned at their last published bytes; and the
**unresolved-work report** of §8.5.

The **preview digest** is the SHA-256 of the RFC 8785 canonical JSON of:

```json
{"pkf_transfer_preview": 1,
 "transfer": "t-…", "kind": "copy" | "move",
 "source": {"revision": {…} | null, "capture": {"vault": "…", "host": "…" | null, "roots": {…},
            "consistency": "…"} | null},
 "selection": {"host": ["<glob>", …], "roots": {"<name>": "referenced" | "whole"},
               "packages": ["history" | "drafts" | "unresolved" | "host-held", …]},
 "manifests": {"vault": "<sha256>", "host": "<sha256>" | null, "roots": {"<name>": "<sha256>"},
               "packages": {"<name>": "<sha256>"}},
 "modes": "recorded" | "evidenced" | "unverifiable",
 "exclusions": [{"path": "…", "set": "vault" | "host" | "root:<name>" | "package:<name>", "code": "…"}],
 "destination": {"location": "…", "probes": {…}},
 "unresolved": "<sha256 of the unresolved-work report>"}
```

The person's **approval binds the preview digest**. The verified destination (§2.6) is checked against the same
digest; if any member differs (a new pin, a changed selection, a different probe, a changed unresolved report), the
approval is stale: `preview-stale`, and a fresh preview is shown. A scheduled copy (a policy-run backup) binds the
policy's standing approval to the selection rule, and its receipt records the digest it actually carried.

### 2.5 Materialise into a fresh destination

The destination MUST be fresh: a folder path that does not exist (created by the no-replace rule of
[Inventory §4](pkf-0.18-inventory.md)); a store with no head, no objects and no snapshots; an archive file that does
not exist. Otherwise `destination-not-fresh`.

- **Folder**: a staging directory beside the destination, written by [Inventory §4](pkf-0.18-inventory.md).
- **Store**: the profile's empty schema and object namespace ([Store-SQL §2](pkf-0.18-store-sql.md)); every byte goes
  where the profile's placement rule puts it ([Storage §3](pkf-0.18-storage.md)), manifests and decoded rows are
  staged, and **no head row exists** until §2.7 (a copy) or §3 (a move).
- **Archive**: §4.

Staging is idempotent by transfer id and by content: a resumed staging reuses every staged byte string whose hash the
pin still names. Nothing staged is readable as a vault before verification passes.

### 2.6 Verify every byte

Verification is an **independent read-back**: a fresh walk of the staged folder that hashes every file, or a fresh
reconstruction of the manifests from the staged store's rows followed by a hash of every `contents` row and every
object. It MUST NOT reuse the writer's in-memory buffers or its own hash results. It computes every manifest of the
closure; each MUST equal the pinned one byte for byte (`tree-mismatch` otherwise). Where the destination cannot record
modes, the tree hash is `evidenced` from the pinned manifest only if the preview said so and the person approved it;
otherwise `modes-unverifiable` ([Inventory §3](pkf-0.18-inventory.md)).

The verified destination's digest is the preview digest of §2.4 recomputed from what was read back. It MUST equal the
approved digest.

### 2.7 The receipt, and readability

A receipt is the RFC 8785 canonical JSON of:

```json
{"pkf_transfer_receipt": 1, "transfer": "t-…", "kind": "copy" | "move", "result": "exact" | "incomplete",
 "source": {"location": "…", "revision": {…} | null, "capture": {…} | null},
 "destination": {"location": "…", "store_id": "…" | null, "generation": 1 | null, "sequence": 1 | null},
 "manifests": {"vault": "…", "host": "…" | null, "roots": {…}, "packages": {…}},
 "modes": {"state": "recorded" | "evidenced" | "unverifiable", "evidence": "…" | null},
 "preview": "<preview digest>", "approved_by": "<actor>", "approved_at": "…",
 "live": {"published_before_pin": true, "pinned_at_last_publication": [{"path": "…", "code": "…"}]},
 "unresolved": "<sha256 of the report>",
 "exclusions": [ … ], "diagnostics": [ … ], "assertions": [ … ],
 "steps": [{"step": "…", "at": "…"}], "started": "…", "finished": "…"}
```

Locations carry no credentials. The receipt is kept by the coordinator, written into an archive as
`pkf-receipt.json` (§4.1), and named by a store destination's first revision. It **never enters the vault's
inventory**: writing it there would change the tree hash.

A **copy** destination becomes readable when its receipt is written. A store destination gets its first head in one
transaction, as a revision with `generation` 1, `sequence` 1, `parent_revision` null, cause `transfer-activation`
and an **origin** naming the source revision: `rev:<store_id>/<generation>/<sequence>` for a store or snapshot
source, `capture:<manifest hash>` for a folder source ([Storage §2](pkf-0.18-storage.md)). The source's vault tree is
the destination's first `vault_tree`, so the origin needs no tree of its own. Its writer
term is 1. Its head state is `active` only if the person chose a deliberate fork (§1.3). Otherwise the copy is
published read-only: its head is in state `frozen` with the copy's transfer id and no destination, so every write is
refused with `head-fenced`. It becomes writable only by a later deliberate fork, recorded as one, which reactivates it
under a new term.

**Keep the source until accepted.** No transfer deletes, overwrites or collects its source. A copy releases its pin
when the receipt is written; a move releases it when the source is `moved` and the person accepts the destination.
Deleting the source is a separate, explicit act.

An import places every entry by the destination profile's placement rule; an export writes every entry's exact bytes
wherever the store kept them. Neither changes a byte.

### 2.8 Exact and incomplete results

Core and Storage 0.17 disagreed on which refusals a partial transfer may pass. 0.18 has **one refusal set**
([Inventory §5](pkf-0.18-inventory.md)) and two result classes:

| Result | When | What it claims | Usable as |
|---|---|---|---|
| `exact` | Every manifest of the closure verified equal to the pinned one | The destination is the pinned selection, byte for byte, with the stated mode state | A copy, a move destination, a verified complete backup |
| `incomplete` | The person excluded named items **path by path** after seeing the refusals | The destination equals the pinned selection **minus the listed exclusions**; its manifests are recomputed and recorded; the receipt and the archive descriptor say `incomplete` and list every exclusion with its code | A copy or take-out only. **Never a move destination, never a verified complete backup** (`transfer-incomplete`) |

An incomplete result never approximates: an excluded symbolic link is absent, not dereferenced. The exclusions a
person may accept are: an unavailable or refused entry of the vault, the host overlay or a root; an unavailable
reference (a **vault-only** transfer); a package. Local fidelity and reference completeness are separate
([Inventory §5](pkf-0.18-inventory.md)): a broken reference never prevents taking out every locally held byte.

## 3. Move

A move hands write authority for one lineage from a source to a destination so that there is never a moment with two
authorities and never a moment with an accepted change that neither holds. It ships after copy and after its state
machine passed failure injection at every transition (§9.2).

### 3.1 States

| Side | State | Meaning |
|---|---|---|
| Source | `active` | Accepts writes |
| Source | `draining` | Accepts no new plans, sessions or replica submissions (`head-fenced`, reason `draining`); finishes work already accepted; live documents publish and turn read-only |
| Source | `frozen` | Fenced at the pinned revision under a higher term; records the transfer id and the source revision |
| Source | `moved` | Terminal for this lineage at this place; records the destination's `store_id` and `generation` |
| Source | `cancelled` | The move was cancelled with durable proof the destination can never activate |
| Destination | `staged` | Holds the staged closure for (transfer id, source revision); not readable as a vault |
| Destination | `verified` | §2.6 passed; still not readable |
| Destination | `active` | The new authority, at `generation` 1 of a new `store_id` (or a new generation, §7.3), first revision naming its origin |

The destination also holds a single **outcome slot** for the transfer id, written at most once, with the value
`active` or `abandoned`. Activation and abandonment compete for the same slot, so exactly one can ever win.
`abandoned` is a terminal marker of a staging that will never activate; it is not a fourth live state. Store-SQL
§4 implements the slot as a conditional write in the same transaction as activation; a folder destination implements
it by §3.4.

### 3.2 Transitions

| # | Transition | Precondition (all checked at the point of effect) | Effect |
|---|---|---|---|
| T1 | source `active → draining` | state `active`, writer term T, transfer id not set | state `draining`, transfer id recorded, term unchanged |
| T2 | source `draining → active` | state `draining`, same transfer id | back to `active`; allowed because no destination can activate without T4's proof |
| T3 | destination `staged → verified` | §2.6 passed for (transfer id, source revision P) | state `verified`, verified digest recorded |
| T4 | source `draining → frozen` | state `draining`, same transfer id, term T, head sequence = P's sequence | state `frozen(transfer id, P)`, term T+1. Every writer of the source under T is fenced, live document owners included |
| T5 | destination `verified → active` | state `verified` for (transfer id, P); outcome slot empty; the coordinator presents T4's frozen record for the same transfer id and P | outcome slot `active`; first head published (§2.7) with the origin P; state `active`. Idempotent: repeating T5 with the same transfer id returns the same head |
| T6 | source `frozen → moved` | state `frozen` with the same transfer id; destination outcome slot read as `active` | state `moved`, records the destination's `store_id` and `generation` |
| T7 | destination abandon | outcome slot empty | outcome slot `abandoned`; the staging is discarded |
| T8 | source `frozen → cancelled` | state `frozen` with the same transfer id; destination outcome slot read as `abandoned` | state `cancelled` |
| T9 | source `cancelled → active` | state `cancelled`, same transfer id | state `active`, term T+2, transfer id cleared |

A transition whose precondition fails changes nothing and reports which member failed. A move transition is never
implemented as one generic "set state" statement: each has its own expected state, term, sequence and transfer id
(0.17's single compare-and-swap requiring `state = 'active'` made `frozen → moved` and `frozen → active`
impossible). [Store-SQL §4](pkf-0.18-store-sql.md) gives each transition's SQL.

**What the transitions never do.** No timeout unfreezes a source: a lost acknowledgement is not evidence that
activation failed. A source never returns from `frozen` to `active` directly. A destination is never activated twice:
a second T5 with another transfer id finds the slot taken (`transfer-conflict`). A source in `draining`, `frozen` or
`cancelled` refuses a second transfer's T1 (`transfer-conflict`).

### 3.3 The move protocol

```
 1. Preflight      §2.3 on a provisional capture, so refusals appear before anything is fenced
 2. T1             source active → draining
 3. Drain          (a) refuse new plans, sessions and replica submissions with head-fenced (draining)
                   (b) finish plans already prepared; settle or hold their effects (Runtime)
                   (c) Collaboration: every open document turns read-only and publishes its accepted work
                   (d) Replication: settle submissions already received; registered replicas are told the
                       store is draining
                   (e) package what remains (§3.5)
 4. Pin            capture the final revision P (§2.2); no publication can follow it, because (a) holds
 5. Close, Bind    §§2.3–2.4 on P; the approval binds the digest
 6. Stage, Verify  §§2.5–2.6; T3
 7. T4             freeze, expecting P's sequence; if the head moved (an accepted publication landed after the
                   pin) the swap fails: re-pin, re-stage the changed entries, re-verify, and re-approve if the
                   digest changed
 8. T5             activate the destination with T4's frozen record
 9. T6             mark the source moved
10. Receipt        §2.7, with the steps reached
11. Afterwards     retire the source's live documents and replica registrations (§3.6); keep the source until
                   the person accepts the destination
```

**A folder source** fences cooperating plainkeep writers only ([Inventory §6](pkf-0.18-inventory.md)). Its states are
kept in the engine's device state for the folder's context, and the engine refuses its own writes in `draining`,
`frozen` and `moved`. Editors that plainkeep does not control cannot be fenced: at step 7 the folder is captured
again, and if its manifests differ from P's the move re-pins and re-stages (`source-changed`, warning), up to a
bounded number of rounds (default 3), then fails with `capture-drift`. After `moved`, an edit made in the folder is
`edited-after-move` (§3.6).

### 3.4 A folder destination

A folder destination is staged in a directory beside the final path. Its outcome slot is the final path itself:

- **T5** is the no-replace rename of the staging directory, which carries the transfer id in its device state, onto
  the final path. A rename that finds the path taken fails and activates nothing.
- **T7** is: record `abandon` in the coordinator's transfer record, then remove the staging directory. Once the
  staging directory is gone, nothing can be renamed onto the final path for this transfer.
- **Reading the slot**: the final path exists and its device state carries the transfer id → `active`; the staging
  directory is absent, the transfer record says `abandon`, and the final path does not carry the transfer id →
  `abandoned`; anything else → unknown.

### 3.5 Live inputs and remaining work

A move never strands accepted work (0.17 froze under a compare-and-swap that could succeed while edits accepted since
the last flush stayed in the source's live documents).

- **Live documents** drain before the final pin: Collaboration turns each open document read-only, publishes its
  accepted changes, and reports what it could not publish ([Collaboration §10](pkf-0.18-collaboration.md)).
- **What cannot be published** (held publications, an unavailable document owner, an open branch, a draft) is
  packaged explicitly as the **drafts** package of §8.3, carried to the destination beside the vault, and offered
  there as proposals ([Records §11](pkf-0.18-records.md) proposals under `plainkeep/proposals/`) once the
  destination is active. The preview lists every item; the approval covers the list.
- **Replica submissions** received before draining are settled (applied, contested or proposed) before the pin.
  Pending versions a replica still holds stay with that replica; after the move the replica re-registers with the
  destination by [Replication §7](pkf-0.18-replication.md), keeping every unresolved version.
- **Proposals, tombstones, resolutions** and every other portable semantic state are ordinary files under
  `plainkeep/` and travel as entries ([Records §11](pkf-0.18-records.md)).
- **Pending effects** (a job's external call of unknown completion) are never carried as work to redo: they are listed
  in the unresolved-work report (§8.5) with their effect ids and settled at the source or at the destination by
  [Runtime §9](../engine/runtime-1.md).

### 3.6 After the move

- The source's live documents are retired, and documents at the destination are created afresh at the next join
  ([Collaboration §10](pkf-0.18-collaboration.md)). A peer that reconnects to a retired document is quarantined there.
- Registered replicas of the source find it `moved` and bootstrap against the destination
  ([Replication §7](pkf-0.18-replication.md)).
- A folder source edited after the move is reported `edited-after-move` (warning) the next time the engine sees it.
  Because P's bytes are a known base for every path, those edits are offered to the destination as replica
  candidates with that base ([Replication §4](pkf-0.18-replication.md)), or the folder is attached as a replica of
  the destination with P as its bootstrap state. Nothing is lost silently and nothing is applied without
  reconciliation.

### 3.7 Recovery from every crash point

The coordinator journals each step before acting and reads both sides' durable state when it restarts. Recovery is
idempotent and may run any number of times.

| Crash after | What durable state shows | Recovery |
|---|---|---|
| Preflight, before T1 | Source `active`, no transfer id | Start again, or drop the transfer record |
| T1 | Source `draining` with the transfer id | Continue draining, or abandon with T2 |
| Drain, before the pin | Source `draining` | Repeat drain (each sub-step is idempotent), then pin |
| Pin, before staging | Pin row for P; source `draining` | Continue; the pin protects P |
| Part of staging | Destination partly staged (or nothing) | Resume staging (content-addressed), or T7 then T2 |
| Staging, before T3 | Destination staged | Repeat §2.6 from a fresh read |
| T3, before approval | Destination `verified` | Wait for approval; if the source sequence moved, re-pin and re-stage the difference |
| During T4 | Source `draining` (T4 rolled back) or `frozen` with the transfer id (T4 committed) | `draining`: repeat T4. `frozen`: continue at T5 |
| T4, before T5 | Source `frozen`; destination slot empty | Repeat T5, or decide to cancel: T7 then T8 then T9 |
| During T5, acknowledgement lost | Destination slot `active`, or empty, or unreadable | `active`: T6. Empty: repeat T5 (idempotent by transfer id) or T7. Unreadable: the source **stays frozen**, `move-uncertain`; retry reading the slot. Never T8 |
| T5, before T6 | Destination `active`; source `frozen` | T6 |
| During T7 | Slot `abandoned`, or `active` (T5 won), or empty | `abandoned`: T8, T9. `active`: T6 (the move completed). Empty: repeat T7 |
| T8, before T9 | Source `cancelled` | T9 |
| T6, before the receipt | Source `moved`; destination `active` | Write the receipt from the two records |
| The destination is destroyed after T5 | Source `frozen`, slot unreadable forever | The source stays frozen (`move-uncertain`); an administrator restores from the frozen source into a fresh generation by §7, which is an explicit, audited act. A cancel is refused with `cancel-unproven` |

### 3.8 What a move needs from each side

| Pair | Source fencing | Destination slot | Notes |
|---|---|---|---|
| store → store | T1, T4, T6, T8, T9 in the source store's transactions | Store-SQL outcome row | Both sides transactional; the full machine |
| folder → store | Engine device state; plainkeep writers only | Store-SQL outcome row | §3.3's re-capture covers outside editors |
| store → folder (take-out and leave) | Store transitions | §3.4 | The person leaves the service; the frozen source is `moved` once the folder is active |
| folder → folder | Engine device state | §3.4 | Two machines; the destination engine registers the context |
| any → archive | — | — | An archive is never a move destination: it holds no authority. Moving through an archive is a copy into the archive, then a move from the archive's verified unpacking, with the source drained and frozen across both |

## 4. Archives and exports

### 4.1 The archive

An archive carries a verified selection as one file: for a take-out, a hand-over or an air-gapped copy. It is a
transport for the folder encoding, not a third encoding.

```
pkf-archive.json              the descriptor (below)
pkf-receipt.json              the transfer receipt (§2.7)
pkf-tree.txt                  the vault manifest; its SHA-256 is "vault" in the descriptor
vault/…                       the vault inventory
host.pkf-tree.txt, host/…     the selected host overlay, when present
roots/<name>.pkf-tree.txt     each captured root's manifest
roots/<name>/…                each captured root's files
packages/<name>.pkf-tree.txt  each selected package's manifest (§8)
packages/<name>/…             each selected package's files
```

The descriptor is canonical JSON:

```json
{"pkf_archive": 2, "pkf": "0.18", "result": "exact" | "incomplete",
 "manifests": {"vault": "<sha256>", "host": "<sha256>" | null, "roots": {"<name>": "<sha256>"},
               "packages": {"<name>": "<sha256>"}},
 "modes": "recorded" | "evidenced" | "unverifiable",
 "source": {"revision": {…} | null, "capture": {"consistency": "…", "at": "…"} | null},
 "receipt": "<sha256 of pkf-receipt.json>", "created": "…"}
```

Containers:

- **tar**: POSIX pax format; pax headers carry every path whose bytes do not fit ustar, so paths are exact UTF-8;
  a directory entry for every `d`, empty ones included; regular files only; mode `0755` for `x` and `0644` for `f`.
- **zip**: the UTF-8 name flag (general-purpose bit 11) on every entry; a directory entry (`name/`) for every `d`;
  the Unix mode in the external attributes.
- **SQLite Archive** (`sqlar`): `name` the path, `mode` with the directory or regular-file type and `0755` or `0644`,
  `data` as `sqlar` stores it.

### 4.2 Unpacking and verifying an archive

Unpacking is a copy from the archive (§2): it stages into a fresh folder and verifies every set against its
`*.pkf-tree.txt`. An unpacker that drops modes (common with zip) gives `evidenced` modes from `pkf-tree.txt`. A
person can verify an archive with standard tools: hash each manifest, compare with the descriptor, then check each
line's hash against its file. An archive of a store holds the store's published bytes and nothing about where the
store kept them. Packages unpack beside the vault, never into it (§8.4).

### 4.3 The SQLite snapshot export

An optional, self-contained **SQLite snapshot**: one SQLite database file in the `sqlite-snapshot` physical profile
([Storage §3](pkf-0.18-storage.md), [Store-SQL §6](pkf-0.18-store-sql.md)) holding the pinned source revision,
every byte its closure names (bucket-located files included, chunked by the profile), the public read views
`pkf_v1_state`, `pkf_v1_files`, `pkf_v1_notes`, `pkf_v1_properties`, `pkf_v1_items`, `pkf_v1_links` and
`pkf_v1_diagnostics` ([Storage §8](pkf-0.18-storage.md)), and the decoded projection the views read, stamped with its
codec and resolver versions. It is for SQL users, researchers and offline applications.

1. Capture and close (§§2.2–2.4) as for any copy.
2. Build the snapshot in a **staging database** that only the exporter opens: the profile's tables, every byte
   (chunked as the profile says; the raw digest and length are independent of chunk boundaries), the source revision
   as its only head, the decoded projection, and the views.
3. Verify the staging database by §2.6: reconstruct every manifest from its rows and hash every byte.
4. Produce the artifact from the staging database with a mechanism that yields a transactionally consistent copy:
   the SQLite Online Backup API (`sqlite3_backup_init`, `sqlite3_backup_step`, `sqlite3_backup_finish`;
   [SQLite Backup API](https://www.sqlite.org/backup.html)) or `VACUUM INTO`. Copying the bytes of a database file
   that another connection has open is not a snapshot.
5. Reopen the artifact read-only, run `PRAGMA integrity_check`, and verify it by §2.6 again.
6. Write the receipt; the artifact's `pkf_v1_state` row names the source revision and the receipt digest.

A SQLite snapshot is read-only: it has no writer term and accepts no publication. Importing it into a writable store
is a copy from it (§2) like any other source. A store's live database file is never shipped as a snapshot, and
neither is a `pkf-store/3` schema without its objects.

### 4.4 Exports that are not transfers

These produce a different vault or a projection of one. They read published bytes from one pin, are previewed, are
never verified against the source's tree hash, and never switch authority:

- **Portable**: the notes as a plain Markdown tree, wikilinks optionally turned into relative Markdown links with
  percent-encoded paths (`Kitchen%20plan.md`), and Markdown links that Obsidian wrote by name made into real relative
  paths. It opens in any editor and renders on GitHub, MkDocs or Quartz. Clean or permanent URLs, when a site wants
  them, are the publisher's: assigned at export, checked for collisions there, never written back as file names. A
  bundle exports as its folder, unchanged ([Records §6](pkf-0.18-records.md)), so a tool that expects `SKILL.md`
  folders can read it. A vault that already declares `links: markdown` ([Files §9](pkf-0.18-files.md)) needs no
  conversion.
- **JSONL**: one note per line, `{"path": "...", "id": "..." | null, "header": {...}, "body": "..."}`, lines sorted
  by the bytes of `path`. The header is the canonical JSON of [Files · App. C](pkf-0.18-files.md) step 1; a note
  without a readable header has `"header": null` and its body is the whole text.
- **OKF** (v0.3): `type` maps to `type`; citations map to `sources`, with the target id; wikilinks become
  bundle-absolute Markdown links; `checked` and `volatility` map to `stale_after`. With the `evidence` convention
  enabled ([Conventions §4](pkf-0.18-conventions.md)), review attestations map to verification events with their
  projection digest, so a copied review is never presented as current for a changed record.
- **Publish**: a chosen subset, rendered from one pin. Its closure (embeds, assets, canvas nodes and backgrounds,
  transclusions, query results, header values, cached summaries) is the sharing closure of
  [Policy §6](../engine/policy-1.md), shown before publication. By default it is all or nothing: anything in the
  closure that policy withholds refuses the whole publish, with the path that reached it. Content that can emit
  references at render time (Dataview queries, Templater templates, iframes) refuses the publish unless it is
  resolved first.
- **Parquet** is deferred until an analytical consumer exists; when it comes, it is a derived export of the public
  views.

Portable, backup (§6) and publish each have a restore or render test in the kit (§9).

## 5. Snapshots

### 5.1 What a snapshot is

A manifest is one point in time. Inside a store, every revision a retained head record or a pin names is a
**snapshot**, cheap because unchanged contents and objects are shared ([Storage §6](pkf-0.18-storage.md)). A
**bucket snapshot** additionally exports a published revision into the store's object namespace in a layout that
needs neither the database nor plainkeep to read: with the bucket snapshots alone, a program restores the vault as it
was at each snapshot. A snapshot kept only in the database is lost with the database, and a bucket snapshot is lost
with the bucket: a bucket snapshot protects the vault against loss of the database, not against loss of both (§6).

### 5.2 Layout, per generation

Under the store's object root ([Storage §3](pkf-0.18-storage.md)):

```
snapshots/<generation>/<sequence>/head.json              the revision record, exactly as the store holds it
snapshots/<generation>/<sequence>/vault.pkf-tree         the vault manifest, whole; its SHA-256 is "vault_tree"
snapshots/<generation>/<sequence>/host.pkf-tree          the host manifest, when host_tree is not null
snapshots/<generation>/<sequence>/roots/<name>.pkf-tree  each declared root's manifest
snapshots/<generation>/<sequence>/packages/<name>.pkf-tree  each package captured with it (§8), when any
objects/sha256/<hex>                                     every file those manifests name, notes and configuration
                                                         included
```

`<generation>` and `<sequence>` are the revision's fields in 20 decimal digits, zero-padded. **Namespaces are per
generation**: a restore that starts generation 8 beside generation 7's snapshots can never write a key generation 7
used, so a sequence that generation 8 reuses never collides with an old snapshot. `head.json` also names the store's
`store_id`; a reader rejects a snapshot whose `store_id` differs from the descriptor's. Note contents are exported into
the shared `objects/sha256/` namespace, so snapshots share every unchanged byte string with each other and with the
store. Manifests are always whole in a snapshot, never deltas.

### 5.3 Publishing a snapshot

To snapshot revision N:

1. **Pin** N (reason `snapshot`, [Storage §6](pkf-0.18-storage.md)).
2. **Ensure every object.** For every file entry of every manifest of N's closure (vault, host, roots): put each
   database-located byte string not yet in `objects/sha256/`, then **read back and verify** it (length and SHA-256);
   read and verify every bucket-located object by its full SHA-256. A size check alone never verifies: an object of
   the right length with corrupt bytes refuses the snapshot (`object-corrupt`). An adapter that declares a
   provider-verified full-object SHA-256 ([Storage adapters §3](../engine/storage-adapters-1.md)) MAY use that
   checksum as the verification for an object it did not write in this step; the declaration and its test are part
   of the adapter's qualification (`staged`).
3. **Put each manifest file** with a create-only put, then read it back and verify its SHA-256 against the revision's
   tree hashes.
4. **Put `head.json` last**, with a create-only put. Its successful create publishes the snapshot.
5. **Register** the snapshot (the store's snapshot row, [Store-SQL §2](pkf-0.18-store-sql.md)) and release the pin
   in one transaction.

A directory used as a bucket publishes each file by writing a temporary file, flushing it, renaming it with no
replace and flushing the directory ([Storage adapters §4](../engine/storage-adapters-1.md)).

### 5.4 Reading a snapshot

List `snapshots/`; choose a generation (the newest the descriptor names as current, unless another is wanted), then
the greatest `<sequence>` under it that has `head.json`, or the one wanted. Read `head.json`; check its `store_id`.
Read `vault.pkf-tree`, verify its SHA-256 equals `vault_tree` and that it is valid
([Inventory §3](pkf-0.18-inventory.md)); do the same for `host.pkf-tree` against `host_tree` and each root manifest
against `root_trees`. Then fetch and verify, by full SHA-256, every object every one of those manifests names. This is
the whole procedure; it needs SHA-256, an object client and nothing of plainkeep. A take-out (§1.3) MAY be served
from it.

### 5.5 Recovery

| Found | Meaning | Recovery |
|---|---|---|
| A snapshot directory without `head.json` | Steps 1–3 ran, step 4 did not | Readers ignore it (`snapshot-incomplete`, info). Resume steps 2–4 if the pin still exists; otherwise a collector removes its manifest files after the retention grace ([Storage §6](pkf-0.18-storage.md)) |
| `head.json` present, no registration row | A crash between steps 4 and 5 | Verify the snapshot by §5.4; if it verifies, register it and release the pin; if it does not, deregister nothing, report `snapshot-invalid`, keep the files as evidence and never serve the snapshot |
| A registration row whose `head.json` is missing | The bucket lost or never kept the file | `snapshot-invalid`; the row is marked invalid and never served |
| `head.json` in a generation the store no longer considers current | A retired generation's snapshot (§7) | Served only when that generation is asked for by name, labelled with its generation; never chosen as "newest" |

Two exporters of the same revision write identical bytes, so a lost race is harmless.

### 5.6 Policy

The store's descriptor carries a `snapshots` policy ([Storage §3](pkf-0.18-storage.md)): `every_minutes` (export the
current revision when it changed and the newest snapshot is at least this old) and `keep_last`, `keep_days`,
`keep_every_minutes` with the meanings of Storage's retention rules applied to snapshots. A transfer, a take-out or a
backup MAY also export the revision it pins. A hosted service exports bucket snapshots by default: at most every 15
minutes while the vault changes, and before every take-out and transfer. Removing a snapshot deletes `head.json`
first, then its manifest files; its objects are then collected by [Storage §6](pkf-0.18-storage.md).

## 6. Backups and service recovery

Three different things are called backups. They protect against different losses and are never substituted for one
another.

| Product | Claim | Holds | Protects against | Restores into |
|---|---|---|---|---|
| **Vault backup** (§6.1) | `backup-vault` | The pinned logical vault: vault, host overlay, roots, optional packages | Loss of the store, a device or the service; leaving | A fresh destination (§7) |
| **Store backup** (§6.2) | `backup-vault` (store profile) | One store's database and objects, transactionally consistent | Loss or corruption of the database or bucket | A fresh store or a new generation of the same store (§7) |
| **Service recovery backup** (§6.3) | `recovery-service` | Coordination state, pending work, module recovery state, collaborative working state, replica registrations, reachable objects | Loss of the running service, with its work in flight | A fresh generation of the service (§7.5) |

A take-out archive is a vault backup at best; it is never a service recovery backup.

### 6.1 Vault backup

A vault backup is a **pinned, verified copy** of the selection into a **backup store**: a directory or a bucket
holding the bucket-snapshot layout of §5.2 and a descriptor `pkf-store.json` whose `database` is `null`. It is a copy
(§2) that never switches authority and changes nothing shared.

1. **Pin** by §2.2: after the engine has caught up, with live documents published and no plan partial, recording the
   raw hash of every entry and, with a feature log, its frontier ([Replication §2](pkf-0.18-replication.md)). Log
   pruning and checkpoint custody release wait while the pin exists.
2. **Capture** every file into `objects/sha256/` and verify each capture **against the pinned hash**, never against
   size and timestamps: an in-place edit that kept the size and restored the modification time passed 0.7's checks,
   and so did an append. Captures are content-addressed, so a retry reuses every capture whose hash the new pin still
   names and re-reads only what drifted, and a second backup into the same store uploads only new contents. Clones
   (`clonefile` on APFS) make capture of large files instant; they are not a snapshot of the whole set. From a store,
   capture copies `contents` rows and objects, which cannot drift: they are keyed by hash.
3. A bounded number of retries, then **a loud failure** (`capture-drift`). Never a silently inconsistent backup. A
   vault with a constant external writer needs that writer paused, or a volume snapshot.
4. **Publish like a segment**: every captured object and manifest flushed, then `head.json` created with no replace,
   then the parent directories flushed (§5.3 steps 3–4). On a bucket, the create-only put of `head.json` is the
   publication.
5. **Separate what is restored how.** `head.json` names the vault manifest (user data), the host manifest when host
   state was selected, the root manifests, and the package manifests. Credentials are never in a vault backup.
   Engine-managed credentials are excluded by construction; arbitrary file bytes the person selected (an editor's
   plugin settings, a CI workflow) are inspected and reported, never promised clean
   ([Inventory §5](pkf-0.18-inventory.md)).

**An incomplete capture is a failed backup.** A file unavailable at capture (`entry-unavailable`) fails the backup
loudly. The person may accept an incomplete backup instead: its result is `incomplete` (§2.8), it lists what it
lacks, and it is never reported as a verified complete backup.

### 6.2 Store backup

A database store holds the only copy of every note between snapshots, of its revision chain and of coordination
state no byte can rebuild. A store MUST have both:

1. **A database backup**: continuous archiving with point-in-time recovery (PostgreSQL), or periodic copies made by a
   consistent mechanism (`pg_dump` of the vault's schema in one transaction snapshot; the SQLite Online Backup API or
   `VACUUM INTO`). It covers the store's tables and, when they live in the same database, the engine's journals,
   receipts and collaborative working state.
2. **A backup of the objects**: bucket versioning or replication to a second bucket, or vault backups (§6.1) of the
   revisions the database backup can name.

A hosted service MUST run both, MUST state its recovery point objective, and SHOULD export bucket snapshots (§5),
which let a vault be restored with the database lost. A database backup is **verified** by restoring it into a fresh
database and checking schema verification ([Store-SQL §3](pkf-0.18-store-sql.md)), that the head's manifests
reconstruct and hash to its trees, and that every `contents` row and every object the head reaches hashes to its key.

### 6.3 Service recovery backup

A **service recovery backup** holds what a running service needs to continue after losing its machines, as opposed to
what an owner needs to leave. Its contents, each with its state class
([Module SDK §7](../engine/module-sdk-1.md)):

| Content | State class | Why it cannot be rebuilt from the vault |
|---|---|---|
| Request receipts, idempotency keys, plan journals, attention items | `operational-recovery` | They record what was accepted and promised |
| Pending and unknown effects, job attempts, leases' last terms | `operational-recovery` | An external call of unknown completion must be settled, never repeated blindly |
| Collaborative working state: accepted, unpublished changes; branches; publication records | `operational-recovery` | Acknowledged edits that are not yet in a revision ([Collaboration §2](pkf-0.18-collaboration.md)) |
| Replica registrations, acknowledgement frontiers, deletion records ([Replication §2](pkf-0.18-replication.md)) | `operational-recovery` | Replicas would otherwise lose their proven bases |
| Module durable state classified `operational-recovery` | `operational-recovery` | As declared by each module |
| Every object the above and the retained revisions reach | as referenced | Reachability is complete only with them ([Storage §6](pkf-0.18-storage.md)) |
| Credentials, signing keys, tokens | `authority-secret` | **Never in the backup.** Recovered from the secret store by its own procedure |
| Rebuildable projections (indexes, embeddings, previews) | `rebuildable` | Omitted; rebuilt |

It is taken from one consistent point (a database transaction snapshot plus the objects it reaches, verified), is
published like §6.1 step 4, and is restored only by §7.5.

### 6.4 Device state and the applying member

The engine's journals, receipts not yet published, connector cursors, transfer journals and replica state are device
state. They are backed up and restored by the engine, separately verified ([Core r18 §13](../engine/core-r18.md)).
The **applying member** ([Replication §2](pkf-0.18-replication.md)) keeps its own verified backup of this state on
its own schedule: a node's vault backup cannot reconstruct a receipt the computer had not yet published.
**A restore of device state never reopens it in place**: it is imported as evidence, and the member rejoins as new
and asks its peers for the outcomes it recorded before it applies anything (`state-restored`,
[Replication §9](pkf-0.18-replication.md)).

## 7. Restore and generations

### 7.1 What a restore is

A **restore** materialises a backup or snapshot into a fresh destination. It verifies first (the backup's
`head.json`, every manifest and every object by full SHA-256), then stages and verifies by §§2.5–2.6. It never writes
into the place it is replacing until verification passed, and it restores no credentials.

**Every restore starts a fresh generation.** The revisions issued after the backup point by the lineage being
replaced may exist elsewhere: in live clients, replicas, snapshots, Git remotes, take-outs. A restore must never
reissue their identities.

| Restore | Result |
|---|---|
| Into a fresh place (a new folder, a new store) | A new `store_id`; generation 1; the first revision's `origin` names the backup's revision |
| Over the same store (point-in-time recovery, rollback) | The same `store_id`, a **new generation** claimed by §7.3; the first revision's `parent_revision` is the backup's revision |

A restored node serves its copy read-only until sponsored ([Replication §2](pkf-0.18-replication.md)), and starts a
new member identity. A restored writer takes a new term before it publishes ([Storage §5](pkf-0.18-storage.md)).

### 7.2 Retired generations

When generation g+1 starts from revision (g, n₀), every revision (g, n) with n > n₀ is **retired**: it remains a fact
of history, but no further change is accepted on top of it. The store records the retirement: generation g, its last
retained sequence n₀, the restore's time and reason.

### 7.3 Claiming a generation

A store's generations are claimed with create-only records in its object namespace:

```
generations/<generation in 20 digits>.json
  {"pkf_generation": 1, "store_id": "…", "generation": 8,
   "parent_revision": {"generation": 7, "sequence": 5530, "vault_tree": "…"},
   "retires": {"generation": 7, "after_sequence": 5530}, "reason": "point-in-time-restore",
   "claimed_at": "…", "transfer": "t-…"}
```

The restore lists `generations/`, takes the greatest number plus one, and creates its record with a create-only put;
a lost race takes the next number. Its head transaction then names that generation, inserts its row in the store's
generation table (reason `restore` or `point-in-time-restore`, [Store-SQL §2](pkf-0.18-store-sql.md)), and writes a
`generation-start` change envelope plus one `retire` envelope per retired revision, so every consumer of the change
feed learns of the retirement ([Core r18 §8](../engine/core-r18.md)). The object record comes first because a
database restored from a backup cannot know generations claimed after the backup; the shared object namespace can.
Where the object namespace itself is lost, the restore is into a fresh place (a new `store_id`), never a reuse of the
old one.

### 7.4 Quarantine of returning changes

A change that arrives naming a retired revision, a retired generation's live document or a base the new generation
never published is **quarantined**: `generation-retired` (warning, hold). Quarantine keeps the change and applies
nothing automatically.

| Returning from | What it brings | Treatment |
|---|---|---|
| A collaborative client or peer of a retired document | Changes beyond the restore point | Collaboration retires documents at a restore and quarantines the peer ([Collaboration §10](pkf-0.18-collaboration.md)); its unpublished work becomes a draft proposal against the new generation |
| A registered replica whose acknowledged revision is retired | Pending local versions; base bytes from the retired generation | The replica bootstraps against the new generation ([Replication §7](pkf-0.18-replication.md)); each pending version becomes a proposal showing its retired base as a likely base |
| A request or plan whose preconditions name retired revisions | A checked write | Contested as stale ([Operations §5](pkf-0.18-operations.md)), with `generation-retired` in its details |
| A snapshot, archive or Git commit made from a retired revision | Bytes | Never chosen as current; importable only as an explicit copy (§2) |

Quarantined changes are listed in the unresolved-work report (§8.5) until a person resolves them.

### 7.5 Restoring a service

A service recovery backup (§6.3) restores into a fresh generation of each vault it holds:

1. Verify the backup and restore the database state into a fresh database; restore the objects it reaches.
2. Claim a new generation for each vault (§7.3); retire the old one.
3. **Settle before acting**: every effect whose completion is unknown stays `unknown` and is settled by
   [Runtime §9](../engine/runtime-1.md) before any job resumes (`recovery-unsettled` while any remains); leases are
   re-acquired under new terms; collaborative documents are retired and their accepted, unpublished changes offered
   as drafts ([Collaboration §10](pkf-0.18-collaboration.md)); replica registrations are kept, and each replica
   bootstraps against the new generation.
4. Recover secrets from the secret store; re-issue credentials whose exposure cannot be ruled out.
5. Serve read-only until an administrator confirms the recovery report.

## 8. History, drafts and unresolved work in a take-out

### 8.1 What a take-out carries by default

| Carried | By default | Opt-in | Consent |
|---|---|---|---|
| The vault at the pinned revision | yes | — | the take-out capability |
| The selected host overlay and captured roots | as selected | — | the take-out capability |
| The **unresolved-work report** (§8.5) | **always** | — | the take-out capability |
| The **drafts** package (§8.3) | yes, for drafts the requester may read | others' drafts by policy | the take-out capability; others' drafts by [Policy §6](../engine/policy-1.md) |
| The **unresolved** package (§8.5) | yes, for versions the requester may read | — | the take-out capability |
| The **history** package (§8.2) | no | yes | the separate **raw-history** capability ([Policy §3](../engine/policy-1.md)), granted explicitly for this take-out; `history-consent-missing` otherwise |
| The **host-held** package (§8.4) | yes, whenever selected host state includes executable host state and the destination is a folder | — | the take-out capability; placing it into the folder needs install approval ([Policy §5](../engine/policy-1.md)) |

Taking out raw history needs stronger consent than taking out the current vault because it carries text people
deleted, earlier versions of shared notes, and actors' timelines. Importing a history package never reconnects old
participants: documents seeded from it are new documents with new identities, and no actor gains access by
appearing in it.

### 8.2 The history package

| Content | Form |
|---|---|
| A store's revision chain | `history/heads.jsonl`: one revision record per retained revision, oldest first, plus the receipts they name (§8.6) |
| Git history | A Git bundle (`git bundle create … --all`) at `history/repository.bundle`, or a push to a remote, delivered beside the vault, never as host state |
| Collaborative document history | Generated `.automerge` files with their own pinned inventory (below) |

**Generated collaborative history** (`history/automerge/`):

- It has **its own manifest** `packages/history.pkf-tree.txt`, captured at the pin. It is never part of the host
  overlay and never part of the vault's tree hash.
- It holds one file per note that had a collaborative document at the pin: `automerge/<path>.automerge`, where
  `<path>` is the note's vault path (`automerge/Projects/Roof.md.automerge`). Each open branch is saved beside it as
  `automerge/<path>.branches/<branch id>.automerge`. Retired documents are not carried.
- **Declared frontier.** Each file is saved **at the frontier of the publication the pin includes**
  ([Collaboration §7](pkf-0.18-collaboration.md), the publication record's accepted change frontier), never as the
  document's whole current state: the exporter forks the document at the frontier heads and saves the fork. It MUST
  then load the saved bytes and check that their heads equal the declared frontier and that the text at those heads,
  encoded as UTF-8, has the raw hash of the note's exported bytes. A document for which either check fails is left
  out and listed (`history-document-omitted`, info). Automerge's `save()` includes the whole change history of the
  document it saves ([automerge-wasm README](https://github.com/automerge/automerge/blob/main/rust/automerge-wasm/README.md));
  whether a fork at given heads carries only their ancestors is checked by the load test above, not assumed
  (`staged`).
- The package's index `automerge/frontiers.json` lists each file with its note path, raw hash, frontier heads and
  document generation, and every omitted document with its reason.
- **Collision rules.** Package paths are a separate namespace. Unpacked into a folder, the package goes to a sibling
  directory, never into the vault. If a person chooses to place it as host state `.automerge/` in a folder that
  already has `.automerge/` entries, the combined-namespace check of §2.3 applies and the preview shows both; nothing
  is merged.
- Keystroke-level history that Collaboration already compacted is carried as it remains.

**Thinning marks intervals incomplete.** Retention may thin a revision chain ([Storage §6](pkf-0.18-storage.md)).
Exact per-change attribution is promised only between consecutive retained revisions that keep their receipts. Where
thinning removed revisions or receipts between two retained revisions, the exported interval is **incomplete**: its
record in `heads.jsonl` carries `"interval": "incomplete"` with the count of thinned revisions when known, a Git
export of it carries a `PKF-History: incomplete` trailer and lists every actor whose changes it is known to contain,
and the receipt reports `history-incomplete` (warning). An incomplete interval is never presented as exactly
attributed.

### 8.3 The drafts package

Work that was accepted somewhere but is not in the pinned revision: a collaborative document's accepted changes that
could not be published, an open branch, a held publication, a revoked participant's own unaccepted draft where policy
permits ([Collaboration §12](pkf-0.18-collaboration.md)). Each draft is carried as an ordinary text file
`drafts/<path>/<draft id>.md` with its bytes, plus `drafts/index.json` naming its note path, base revision and raw
hash, author actors, kind and reason. The drafts package is text only and needs no consent beyond the take-out
capability. A draft's collaborative history (a frontier-bounded `.automerge` save) is CRDT history: it travels only in
the history package, under the raw-history grant and the stronger consent of §8.1
([Collaboration §11](pkf-0.18-collaboration.md)). At a destination, drafts are offered as proposals; none is applied
automatically.

### 8.4 Packages beside the vault

Every package has its own `pkf-tree/2` manifest, is verified like the vault, and is materialised beside the vault:
`packages/<name>/` in an archive, a sibling directory `<destination>.packages/<name>/` for a folder, or the store's
package area for a store ([Store-SQL §2](pkf-0.18-store-sql.md)). A package never changes the vault's tree hash.

**The host-held package.** [Inventory §2](pkf-0.18-inventory.md) holds executable host state out of a folder
destination (`host-state-held`): `x` entries of the host overlay, and paths a host profile marks as code
(`.obsidian/plugins/**`, `.github/workflows/**`). The transfer carries those entries byte for byte, verified, as the
**host-held** package at `<destination>.packages/host-held/`, with paths relative to the vault root. The host overlay
manifest still names them, so the host tree hash is unchanged; only their placement differs. Moving them into the
folder is a separate act approved under [Policy §5](../engine/policy-1.md); until then they are inert. An archive
carries them in its host overlay (`host/`), and unpacking applies this rule. A store destination keeps them as
ordinary host state, which a store never executes.

### 8.5 The unresolved-work report

Every take-out, export and move carries an **unresolved-work report**: `unresolved.json`, canonical JSON, whose
digest the preview binds (§2.4). It lists, with paths, ids, actors and reasons:

- live documents pinned at their last published bytes, and drafts (§8.3);
- proposals pending under `plainkeep/proposals/` (they travel as entries; the report counts them);
- replica versions the store knows to be pending ([Replication §6](pkf-0.18-replication.md));
- quarantined changes (§7.4);
- effects of unknown completion and held plans, by effect id and plan id, without payloads;
- identity contests and resolutions in progress ([Records §11](pkf-0.18-records.md));
- every exclusion and its code.

The **unresolved package** carries the bytes of the replica versions and quarantined changes the requester may read,
as `unresolved/<path>/<version id>` with `unresolved/index.json`. The report itself is always carried. The goal is
that the owner can always leave with every published byte and an explicit account of every piece of work still
awaiting resolution.

### 8.6 The revision chain as history

In a database store each publication is one revision naming its receipt, its writer, its actors and the trees before
(`parent_revision`) and after. Between consecutive retained revisions with receipts, the chain is a history with
exact attribution: the change is exactly what the receipt applied. A revision published by an independent program
([Storage §9](pkf-0.18-storage.md)) has no receipt: its change is **observed** (`attribution-observed`, info). On
request, the chain exports to Git: one commit per retained revision, its tree written by
[Inventory §4](pkf-0.18-inventory.md), its author from the first actor, and trailers `Plainkeep-Revision`
(`<store_id>/<generation>/<sequence>`), `Plainkeep-Receipt` and one `PKF-Actor` per actor
([Files §14](pkf-0.18-files.md)). A store-to-store move may carry the retained chain; the destination's first
revision names the source in `origin`.

### 8.7 Recording history in Git

Git as history is separate from Git as a carrier ([Replication §8](pkf-0.18-replication.md)). When another carrier
moves the files, a Git repository MAY record the vault's history on one member or a node. That repository:

- keeps its Git directory **outside the carried folder** (a separate `--git-dir`, or a working copy only the node
  has). A `.git` folder inside a folder that a sync service carries is not supported: the carrier would move a lock
  and an object store that only Git may write;
- **only records**: it never checks out, resets, pulls into or merges into the carried folder. Restoring content from
  history is a plan that writes the chosen bytes through the checked write route
  ([Operations §2](pkf-0.18-operations.md)), and is therefore a new change, never an echo
  ([Replication §4](pkf-0.18-replication.md));
- **commits from a pinned capture**: §6.1 steps 1–3, then a Git tree built from the verified captures only (with a
  temporary index outside the carried folder), never by staging the live folder, so a carrier write between two files
  cannot produce a commit that mixes two states. Collaborative documents publish before the pin, so a commit holds
  **published states only**;
- **records local observations only**: the message says "observed on <member> at <capture>". A file the complete scan
  finds missing is removed from the next tree. An unavailable file that history already holds keeps its previous
  blob, listed as carried forward with the commit it came from (`history-carried-forward`, info). One history never
  held is absent from the tree and listed as unavailable (`history-never-held`, info). Unavailable files never make a
  commit fail: this is where history differs from a backup, which fails loudly;
- **attributes only a unique receipt chain.** For each path that differs between the parent commit's tree P and the
  captured tree C, the change is attributed to run R only when there is **exactly one** chain of receipts r₁ … rₖ,
  every one from run R and finished inside the capture interval, with r₁'s base equal to the path's bytes in P, each
  rᵢ₊₁'s base equal to rᵢ's result, and rₖ's result equal to the path's bytes in C (absence counts as a state, for
  creates and deletes). A chain that mixes runs is attributed run by run only when every intermediate result's bytes
  are available to commit; otherwise it is observed. Every other change is observed (`attribution-observed`).
  Observed changes are committed first, without a run trailer; then each run's attributed changes are committed with
  `PKF-Run` and `PKF-Actor` trailers. A publication receipt lists the actors whose changes it contains; a commit of
  such a change carries one `PKF-Actor` trailer per actor. Only the last commit of such a sequence represents the
  capture;
- commits at most every few minutes and at the end of each agent run, never while a plan is partial;
- respects `ignore` globs and never commits `.plainkeep/` or collaborative working state.

**Pushing history is egress.** Before a push, everything the remote would receive (every reachable commit and blob it
does not already have, earlier versions and feature-log payloads included) is checked against the egress policy
([Policy §4](../engine/policy-1.md)). If anything is withheld, the push is refused with the path and the commit that
reached it. An approval binds to **the exact ref update**: the remote, the ref, the old commit id and the new commit
id. Approving a remote's address does not approve its contents.

### 8.8 Proposals

A pending proposal is a file under `plainkeep/proposals/` ([Operations §6](pkf-0.18-operations.md)), so every
transfer, backup and snapshot carries it, and it stays pending at the destination. A proposal carried as a Git branch
and pull request ([Hosts §3](pkf-0.18-hosts.md)) is a Git object: it travels only with history. A proposal on a
collaborative branch has two parts: its file, which travels like any proposal, and the branch's changes, which travel
only in the history package; at a destination without them, the proposal is decided from the steps its file records.

## 9. Fixtures and the round-trip proof

### 9.1 The round-trip proof (milestone M1)

The proof that plainkeep can outlive its own implementation: a real temporary folder, SQLite with foreign keys on,
and a real directory bucket; **two independent programs**, one implementing the encoding, the other knowing only the
published specification ([Conformance §5](pkf-0.18-conformance.md)). The same suite then runs against PostgreSQL and a
real S3-compatible service before M7. `staged`.

**The fixture** (`fixtures/transfer/round-trip/`): twenty entries plus host and root state, each chosen to break a
naive encoder.

| # | Path | What it exercises |
|---|---|---|
| 1 | `plainkeep/vault.md` | The manifest; configuration placement |
| 2 | `Inbox/Raw note.md` | No `id`; UTF-8 BOM; CRLF; YAML comments; `'single'` and `"double"` quoting; a flow list `[a, b]`; no final newline |
| 3 | `People/Ana.md` | `id: p-ana` |
| 4 | `People/Ana again.md` | The same `id: p-ana` (contested; both carried, nothing repaired) |
| 5 | `Projects/Roof.md` | Links `[[Plan#Budget]]` and cites `root:files/scan.pdf` |
| 6 | `Projects/Plan.md` | Target with the heading `## Budget` |
| 7 | `Broken/latin1.md` | Invalid UTF-8 (a lone 0xE9) |
| 8 | `Broken/nul.md` | A NUL byte in the body |
| 9 | `Archive/old.md` | Matched by an `ignore` glob; still an entry |
| 10 | `views/Tasks.base` | A host configuration file |
| 11 | `Boards/Board.canvas` | A canvas |
| 12 | `Assets/blob.bin` | An unknown binary |
| 13 | `Assets/copy/blob.bin` | The same bytes at a second path |
| 14 | `Empty.md` | Zero length |
| 15 | `scripts/run.sh` | Executable (`x`) |
| 16 | `Empty folder/` | An empty directory (`d`) |
| 17 | `Names/Café.md` | NFC spelling (C3 A9) |
| 18 | `Names/Café.md` | NFD spelling (65 CC 81), on a filesystem that keeps both |
| 19 | `Large/exact.md` | Exactly 8,388,608 bytes (database-located by the default placement rule) |
| 20 | `Large/over.md` | 8,388,609 bytes (bucket-located) |
| host | `.obsidian/app.json` selected; `Projects/.settings/x.json` selected (a nested dot path with the structural ancestor `Projects/`); `.DS_Store` not selected | The host overlay and its ancestors |
| root | `root:files/scan.pdf` | One declared-root attachment, remapped on restore |

Separate negative fixtures: a symbolic link (`entry-symlink`), a destination collision (`Notes.md` and `notes.md`
exported to a case-insensitive volume), an unreadable file (`entry-unavailable`), a corrupt object
(`object-corrupt`), a missing `contents` row (`content-missing`).

**The steps**:

| Step | Required result |
|---|---|
| 1. Independently inventory the source | Exact paths, kinds, full bytes, lengths and raw hashes; separate vault, host and root manifests, produced by the independent program |
| 2. Import into SQLite and the directory bucket | Every entry where the placement rule puts it. No id created, no byte changed |
| 3. Stop the engine | The independent program reconstructs every manifest from SQL, object reads and SHA-256 alone; each equals step 1's |
| 4. Export to a fresh folder | The independent walker confirms byte equality of every canonical manifest and every regular file; every exclusion reported |
| 5. Independent SQL edit | Change a note, add a PDF, delete another file and publish the new revision by the published procedure ([Store-SQL §4](pkf-0.18-store-sql.md)). Repeat with the stale head: full rollback, head unchanged |
| 6. Restart and reconcile | The engine sees exactly the independent edit. Drop and rebuild every derived row; every column the public views expose equals the incremental result ([Storage §7](pkf-0.18-storage.md)) |
| 7. Edit the exported folder outside plainkeep | Rename a file, change a heading another note links to, alter only YAML formatting, replace a binary. Import into a fresh database; the independent program verifies the new revision |
| 8. Inject failures | Kill before and after each publication boundary and each move transition (§3.7): recovery yields exactly the old or the complete new revision. Corrupt or remove an object: a named refusal |
| 9. Independence from the service | Produce a bucket snapshot (§5), make the database unavailable, and reconstruct the same revision from the snapshot alone (§5.4) |

**Acceptance**: zero unexplained byte differences, zero missing entries, zero cross-revision mixtures, zero silently
discarded versions, zero divergent decoded rows. Record elapsed time, memory, stored bytes, write amplification and
object requests. The decisive demonstration: someone who has never installed plainkeep extracts the vault from the
database, edits it with ordinary tools, and returns it through the documented procedure without losing a byte or
silently changing its interpretation.

### 9.2 Fixtures

Each runs **folder → store → fresh folder** and **store → folder → fresh store** where it applies, compares every
manifest byte for byte and then the decoded rows. All are `staged`.

| Fixture | Content | Expected |
|---|---|---|
| `id-less-note` | A note with no header; one with a header and no `id` | Bytes equal both ways; no id written anywhere |
| `contested-ids` | Two notes carrying one `id` | Both carried, still contested; nothing repaired |
| `comments-crlf` | YAML comments, CRLF, `tags: [a, b]` | Bytes equal; a `status` patch at the store changes only that line (Files App. H5) |
| `bom` | A BOM before the opening fence | Bytes equal |
| `invalid-utf8-note` | A `.md` with 0xFF; one with a NUL | Bytes equal; decoding states reported, never repaired |
| `empty-bundle-dir` | A bundle (`SKILL.md`, `scripts/run.sh` as `x`, an empty `assets/`) | The empty directory and the `x` survive folder, Git and store; the bundle inventory equal |
| `unknown-control-file` | `plainkeep/unknown.json` | Carried byte for byte; never interpreted |
| `large-note` | 8,388,608 and 9 MiB `.md` files | Placed by the rule; bytes equal both ways |
| `content-missing`, `object-missing` | A row or object deleted under a retained manifest | Refused with path and hash; nothing staged becomes readable |
| `case-collision` | `Notes.md` and `notes.md` | To APFS: `destination-collision` before staging; to ext4: succeeds |
| `nfd-name` | A file named in NFD | Survives on ext4 and in a store; an HFS+ destination refuses `path-unrepresentable` |
| `exec-modeless` | An `x` script exported to exFAT | `modes-unverifiable` in preflight; with approval `evidenced`; a fresh reader with no evidence reports `unverifiable`, never `f` |
| `symlink` | A symbolic link in the vault | `entry-symlink`; nothing staged; with path-by-path exclusion an `incomplete` copy without it |
| `placeholder` | An evicted iCloud file | `entry-unavailable`; succeeds after a consented download |
| `external-root` | A note citing `root:files/a.pdf`; one with an absolute path | The root file captured and remapped; the absolute path `external-unavailable`; a vault-only copy is `incomplete` |
| `host-overlay` | `.obsidian/`, `.github/`, `Projects/.settings/x.json` | Excluded by default; when selected, the host manifest round-trips with its structural ancestors; the vault tree hash is the same either way |
| `combined-namespace` | A selected host path and a package path that collide on the destination | `destination-collision` before staging |
| `preview-before-pin` | A publication lands between a provisional preview and the pin | The approval is `preview-stale`; a fresh preview shows the new revision |
| `move-crash-<point>` | One fixture per row of §3.7 | Recovery reaches exactly one of `moved` or `active`/`cancelled→active`; never two authorities; a lost activation acknowledgement leaves the source frozen until the slot is read |
| `move-drain-live` | People type during a move | Every change accepted before T1 is in the destination's revision or in the drafts package; none is stranded |
| `move-folder-outside-edit` | A folder source edited during and after a move | `source-changed` during; `edited-after-move` after, offered with P as base |
| `snapshot-equal-length-corruption` | A bucket object replaced by corrupt bytes of the same length before a snapshot | `object-corrupt`; the snapshot is not published |
| `snapshot-crash-registration` | A crash between `head.json` and registration | Recovery verifies and registers it, or reports `snapshot-invalid` |
| `snapshot-host-root` | A snapshot with a host overlay and a root | §5.4 verifies host and root manifests and objects |
| `restore-generation` | A store restored to an older point beside newer snapshots and a live client | A new generation; no snapshot key reused; the client's later changes `generation-retired`, offered as drafts |
| `restore-replica` | A replica whose acknowledged revision is retired | Bootstrap; every pending version kept as a proposal with its retired base shown |
| `history-package` | Two collaborative notes, one with an open branch, taken out with history | Each `.automerge` loads; its heads equal the declared frontier; its text there equals the note's bytes; the vault tree hash equals a take-out without the package |
| `history-beyond-frontier` | Typing continues after the pin while the package is generated | The saved documents contain no change beyond the frontier, or are omitted with `history-document-omitted` |
| `history-thinned` | A chain thinned by retention, exported to Git | The thinned interval is marked incomplete; its actors listed |
| `history-consent` | A take-out requesting history without the raw-history grant | `history-consent-missing` |
| `sqlite-snapshot` | The §9.1 fixture exported as a SQLite snapshot | `integrity_check` ok; the public views read; every byte verifies; an import from it is exact |
| `pin-publication-held` | A take-out while a collaborative publication is held | The receipt lists the note; the archive holds its last published bytes; the drafts package holds the rest |
| `take-out-from-snapshot` | A take-out served from a bucket snapshot | The archive verifies against the snapshot's trees; the database is read only for the descriptor |

### 9.3 Evidence carried from earlier rounds

These measurements were made against earlier designs whose mechanisms 0.18 keeps. They migrate into the kit in M0
([Core r18 §18](../engine/core-r18.md)).

| Rule | Evidence |
|---|---|
| Backups verified against the pinned hash; loud failure | `proto/review4/transitions/` (`backup18.py`, `RESULTS.txt`): 240 backups under adversarial writers, 209 consistent restores, 31 loud failures, 0 silent inconsistencies, against 27 silent ones in 120 under 0.7's signature check |
| Publishing like a segment | `proto/real/linux/RESULTS.txt` (W33): a returned backup was missing after a simulated power cut in 27 of 272 states without the flushes (once present under its final name without verifying), in none of 861 with them |
| `clonefile` | No faster than a copy for notes (1.03 s against 1.00 s for 10,000 files), 27 times faster for large files |
| Case and normalisation collisions on APFS | `proto/review6/names/`: 16 of 16 probe pairs merged |
| Placeholders, dataless reads | `proto/real/icloud/` (W25) |
| Store backups | SQLite `VACUUM INTO`: `integrity_check` ok, rows equal; `pg_dump -n` of a `pkf-store/2` schema restored into a fresh `C` database: rows equal (10 Dec 2026, `pkf-store/2`; to be repeated on `pkf-store/3`) |
| Frozen-head transitions | 0.17's single compare-and-swap could not mark a frozen head moved or active again (reproduced by the round-13 review on SQLite 3.42.0); §3.2's separate transitions replace it and are untested |

## 10. Claims and diagnostics

### 10.1 Claims

| Claim | Requires | Limits a claim may name |
|---|---|---|
| `transfer-copy` | §2 for each source/destination pair it names, with the closure, the preview digest, independent verification, receipts and both result classes; archives (§§4.1–4.2); exports of §4.4 it names; snapshots (§5) when a store pair is claimed; packages and the unresolved-work report (§8); the fixtures of §9.2 for its pairs; passes §9.1 | Pairs and containers supported; no SQLite snapshot (§4.3); no history package |
| `transfer-move` | `transfer-copy` for the same pair, plus §3: every transition with its own preconditions, the outcome slot, draining with live inputs, remaining work packaged, the recovery table under fault injection at every row | Pairs supported; folder sources (which fence plainkeep writers only) named as such |
| `backup-vault` | §6.1 vault backups and, for a store profile, §6.2 store backups with verification; restore by §§7.1–7.4 with generation claims and quarantine | No bucket snapshots; directory backup stores only |
| `recovery-service` | §6.3 service recovery backups with every row of its table; restore by §7.5 with effect settlement, document retirement and replica bootstrap; a recovery drill evidenced in the claim record | Vaults per service; recovery point and time objectives stated |

### 10.2 Diagnostics

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `tree-mismatch` | error | refuse | A staged destination's manifest differs from the pinned source's (§2.6) |
| `capture-drift` | error | refuse | Captures kept drifting from the pin after the bounded retries (§2.2, §6.1) |
| `source-busy` | warning | hold | The source has a partial plan or has not caught up; the pin waits (§2.2) |
| `source-changed` | warning | hold | A folder source changed after the pin; the move re-pins and re-stages (§3.3) |
| `edited-after-move` | warning | report | A moved folder source was edited after the move; offered with the move's revision as base (§3.6) |
| `destination-not-fresh` | error | refuse | The destination exists, or a store destination already has a head, objects or snapshots (§2.5) |
| `transfer-incomplete` | warning | report | The result is `incomplete`: the person excluded named items; the receipt lists them (§2.8) |
| `transfer-conflict` | error | refuse | A second transfer met a source in `draining`, `frozen` or `cancelled`, or a destination outcome slot already taken by another transfer id (§3.2) |
| `move-uncertain` | error | hold | The destination's outcome slot cannot be read after activation was attempted; the source stays frozen (§3.7) |
| `cancel-unproven` | error | refuse | A cancel was requested without the destination's `abandoned` outcome (§3.2) |
| `snapshot-incomplete` | info | report | A snapshot directory without `head.json`; ignored by readers (§5.5) |
| `snapshot-invalid` | error | refuse | A published or registered snapshot fails verification or lacks `head.json`; never served (§5.5) |
| `generation-retired` | warning | hold | An input names a retired generation or a revision after its restore point; it is quarantined, never applied automatically (§7.4) |
| `recovery-unsettled` | warning | hold | A restored service has effects of unknown completion or retired documents not yet settled; jobs do not resume (§7.5) |
| `history-consent-missing` | error | refuse | A history package was requested without the raw-history grant (§8.1) |
| `history-incomplete` | warning | report | An exported history interval lost attribution to thinning (§8.2) |
| `history-document-omitted` | info | report | A collaborative document failed the frontier or text check and was left out of the history package (§8.2) |
| `attribution-observed` | info | report | A change in history has no unique receipt chain and is recorded as observed (§§8.6–8.7) |
| `history-carried-forward` | info | report | An unavailable file kept its previous blob in a history commit (§8.7) |
| `history-never-held` | info | report | An unavailable file that history never held is absent from the commit (§8.7) |

Codes this part uses and does not own: `preview-stale` ([Operations §10](pkf-0.18-operations.md)), for an approval
whose verified selection's digest differs from the approved preview (§2.4); the refusal set (`entry-symlink`, `entry-special`, `entry-other-volume`,
`entry-unavailable`, `path-unrepresentable`, `destination-collision`, `modes-unverifiable`, `hardlink-split`,
`host-state-excluded`, `external-unavailable`, `lfs-pointer`, `manifest-invalid`) is
[Inventory §7](pkf-0.18-inventory.md)'s; `content-missing`, `content-corrupt`, `object-missing`, `object-corrupt`,
`manifest-missing`, `head-fenced` and `head-stale` are [Storage §11](pkf-0.18-storage.md)'s; `state-restored` is
[Replication §9](pkf-0.18-replication.md)'s.

## 11. Changes from 0.17

**Changed**
- Transfer, archives, exports, snapshots, backups and history move out of Storage 0.17 §§5.13, 7–10 into this part;
  what survives and the refusal set move to Inventory (R191, R199).
- The pipeline is capture → close → bind → materialise → verify → receipt; the preview follows the pin and the
  approval binds a digest (R197; fixes Astra M2).
- One refusal set, and two result classes, `exact` and `incomplete`, with path-by-path exclusions; incomplete results
  are never move destinations or verified complete backups (R241; aligns Core and Storage).
- Switching authority is the move state machine of §3 with separate transitions, an outcome slot, draining of live
  inputs, packaged remaining work and a recovery table (R197; fixes Astra C3, Fable M2).
- A folder capture states its consistency (R198; fixes Astra M3).
- Bucket snapshots verify every byte by SHA-256 before publication, verify host and root manifests on reading, recover
  a crash between `head.json` and registration, and live in per-generation namespaces
  `snapshots/<generation>/<sequence>/` (R201; fixes Astra M4, M15).
- Every restore starts a fresh generation, claimed by a create-only record; returning changes are quarantined
  (R201, R230; fixes Astra M15, Fable M9).
- Backups are three products: vault backup, store backup, service recovery backup (R200).
- The history set becomes the history package with its own manifest, a declared frontier per document and an omitted
  document report; history needs the raw-history grant (R200, R207; fixes Astra M16).
- History holds published states only; a thinned interval is marked incomplete (R207).
- The archive descriptor is `pkf_archive: 2`, with packages and the receipt beside it.
- "Every flushed state of a live note must survive" is withdrawn: a transfer carries one revision (R197).
- Claim `transfer` splits into `transfer-copy` and `transfer-move`; `backup-vault` and `recovery-service` are new
  claims (R167).

**New**
- §2.4 the preview digest; §2.8 exact and incomplete results; §3 the move state machine with T1–T9 and the outcome
  slot; §3.7 the recovery table (R197).
- §4.3 the SQLite snapshot export through the SQLite backup API (R200).
- §6.3 the service recovery backup and §7.5 restoring a service (R200).
- §7.3 generation claims; §7.4 quarantine (R201, R230).
- §8.3 the drafts package, §8.5 the unresolved-work report and package (R197, R207).
- §9.1 the round-trip proof: Astra 13b §6's fixture and nine steps, now the M1 proof (R242).
- Diagnostics `preview-stale`, `transfer-conflict`, `move-uncertain`, `cancel-unproven`, `snapshot-incomplete`,
  `snapshot-invalid`, `generation-retired`, `recovery-unsettled`, `history-consent-missing`, `history-incomplete`,
  `history-document-omitted`.

**Removed**
- The single compare-and-swap of a frozen head, and unfreezing a source on a failed activation (R197).
- Snapshot verification by object size (R201).
- `.automerge/` as generated host state inside the host manifest (R200, R207).
- The variant of the independence test that runs an independent SQL edit during an open live session; it becomes a
  reconciliation test of Collaboration (R202, R228).
