---
doc: storage-adapters-1
title: "Storage adapters 1 · capability interfaces, guarantees and qualification"
kind: engine
status: current
date: 2026-12-13
---
# Storage adapters 1 · capability interfaces, guarantees and qualification

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [Core r18](core-r18.md) · **New in r18**; takes over the
host store interface, the native and database stores, custody, durability and volume probes from
[Core r17 §§4.2, 4.4](core-r17.md), and the engine side of [Storage 0.17 §§5.7–5.14](../spec/pkf-0.17-storage.md)

**See also:** [PKF Essentials 0.18](../spec/pkf-essentials-0.18.md) · [Core r18](core-r18.md) ·
[Page 39 · Decisions](../pages/39-review-response.md) · [Storage](../spec/pkf-0.18-storage.md) ·
[Store-SQL](../spec/pkf-0.18-store-sql.md) · [Inventory](../spec/pkf-0.18-inventory.md) ·
[Transfer](../spec/pkf-0.18-transfer.md) · [Conformance](../spec/pkf-0.18-conformance.md) ·
[Replica 1](replica-1.md) · [Deployments 1](deployments-1.md) · [Runtime 1](runtime-1.md)

A **storage adapter** is the trusted Rust component that stores one vault in one physical profile and offers the
kernel five capability interfaces. This document says what those interfaces are, how each adapter declares what it can
promise, how the first adapters keep those promises on real file systems, databases and object stores, and the suite
an adapter must pass before it may publish.

**Decisions.** R193 (profiles and limits), R194 (the adapter contract), R195 (publication), R196 (collection), R198
(capture consistency), R200 (SQLite snapshots through the backup API), R203 (`pkf-store/3` hardening), R204 (path
terms), R206 (hosting reservations), R208 (the edge profile), R214 (model-checked state machines) and R242 (build
order) of [Page 39](../pages/39-review-response.md).

**What has run.** The volume probes, custody and durability measurements, power-loss replays and kill tests cited in
§4, and the `pkf-store/2` exercises on SQLite 3.54.0 and PostgreSQL 17.11 cited in §5, ran in earlier rounds. The
interfaces, the guarantee record, the object-store and edge adapters and the qualification suite have not run: they
are `staged` until M1 (folder, `sqlite-directory`), M7 (`postgres-object`) and M11 (`edge-object`)
([Core r18 §18](core-r18.md)). Library and platform facts are cited from their documentation as of 13 Dec 2026.

---

## 1. Scope

**Who owns what.** This document owns how adapters are built and qualified. It owns no rule about what a publication
means, which bytes go where, or what a reader may trust.

| Question | Owner |
|---|---|
| What a revision, a publication, a pin, a term and collection mean; the placement rule; profiles; the independence test | [Storage §§2–9](../spec/pkf-0.18-storage.md) |
| The `pkf-store/3` tables, constraints, procedures, object layout, public views and backend limits | [Store-SQL §§2–6](../spec/pkf-0.18-store-sql.md) |
| Capture consistency of a folder (snapshot, quiescence, observed inventory) | [Inventory §6](../spec/pkf-0.18-inventory.md) |
| What a mutation promises, the outcomes, plans and fencing at level 2 | [Operations §§5, 7](../spec/pkf-0.18-operations.md) |
| Copy, move, snapshots, backups and restore | [Transfer §§2–7](../spec/pkf-0.18-transfer.md) |
| The kernel's own interfaces, the publication protocol and terms | [Core r18 §§4, 5](core-r18.md) |
| Watchers and full reconciliation of a folder | [Replica 1 §3](replica-1.md) |
| Where a deployment runs which adapter | [Deployments 1](deployments-1.md) |

**The adapters.** Five profiles ([Storage §3](../spec/pkf-0.18-storage.md)), four Rust crates or modules:

| Profile | Adapter id | Crate | Writable | First milestone |
|---|---|---|---|---|
| `folder` | `org.plainkeep.store.fs` | `plainkeep-store-fs` | Yes, single-entry steps under custody | M1 |
| `sqlite-directory` | `org.plainkeep.store.sqlite` | `plainkeep-store-sql` (feature `sqlite`) | Yes, multi-entry transactions | M1 |
| `sqlite-snapshot` | `org.plainkeep.store.sqlite-snapshot` | `plainkeep-store-sql` (feature `sqlite`) | No: one immutable artifact | M1 (export, [Transfer §4](../spec/pkf-0.18-transfer.md)) |
| `postgres-object` | `org.plainkeep.store.postgres` | `plainkeep-store-sql` (feature `postgres`) | Yes, multi-entry transactions | M1 investigation, M7 production |
| `edge-object` (experimental) | `org.plainkeep.store.edge` | `plainkeep-store-sql` (module `edge`, a Workers build) | Yes, after qualification | Investigation after M1, M11 |

**One rule carries the design** (R194): **the kernel never manufactures stronger consistency than the host gives.**
An adapter declares what it can promise (§3). The kernel reads the declaration and either uses the guarantee, refuses
the operation that needs it (`adapter-guarantee-missing`), or reports the weaker promise in the outcome. A folder
adapter never pretends to publish two files atomically; a database adapter never pretends that a folder copy of its
bytes is a snapshot.

---

## 2. Capability interfaces

r17's single `Store` interface (`inventory`, `read`, `stat`, `swap(changes, term)`) assumed a per-entry
compare-and-swap. That expressed neither a transaction that publishes many entries at once nor a folder in which any
program can write at any time. R194 replaces it with five interfaces. An adapter implements every interface its
profile supports; a read-only profile implements `SnapshotReader` and `ContentStore::verify` only.

### 2.1 The traits

The sketch fixes responsibilities, not final signatures. Error types, async boundaries and versioning follow
[Application API §§2–3](application-api-1.md). Every call runs inside a scope with an owner, a deadline and a
cancellation route ([Runtime §2](runtime-1.md)).

```rust
/// One adapter instance serves one store (one vault, one generation at a time).
pub trait StorageAdapter:
    SnapshotReader + ContentStore + Publisher + Recovery + ChangeSource + Send + Sync
{
    fn store(&self) -> StoreRef;                  // store_id, generation, profile, profile_version
    fn guarantees(&self) -> &GuaranteeRecord;     // §3; fixed for the life of the instance
}

pub trait SnapshotReader {
    /// Pins a consistent read. The pin is durable where the profile has durable pins (a pin row),
    /// and records how consistent the read is (R198).
    fn pin(&self, sel: Selection, reason: PinReason, until: Option<Timestamp>) -> Result<Pin>;
    /// One page of the pinned inventory in path order, from `cursor`.
    fn inventory(&self, pin: &Pin, prefix: &PathPrefix, cursor: Option<InventoryCursor>, limit: u32)
        -> Result<InventoryPage>;
    /// Streams the bytes of one entry or a range of them. The stream ends with a verification of the
    /// whole entry's SHA-256 and length when the range is the whole entry; a partial range is verified
    /// against chunk digests where the profile has them, otherwise marked unverified.
    fn read(&self, pin: &Pin, entry: &EntryRef, range: ByteRange) -> Result<ByteStream>;
    /// Verifies the pinned manifests and, at `VerifyDepth::Bytes`, every byte they reach.
    fn verify(&self, pin: &Pin, depth: VerifyDepth) -> Result<VerifyReport>;
    fn release(&self, pin: Pin) -> Result<()>;
}

pub trait ContentStore {
    /// Durably reserves a digest so that collection cannot remove it (R196). Idempotent per owner.
    fn reserve(&self, digest: Sha256, len: u64, owner: ReservationOwner, ttl: Duration) -> Result<Reservation>;
    /// Streams bytes to the location the placement rule gives. A no-op when the bytes are present.
    fn stage(&self, r: &Reservation, bytes: ByteStream) -> Result<Staged>;
    /// Re-reads or checksums the staged bytes at their location: SHA-256 and length.
    fn verify(&self, s: &Staged) -> Result<Verified>;
    /// Registers a durable reference beyond publication (a recovery artifact, a backup, history).
    fn retain(&self, v: &Verified, by: DurableRef) -> Result<()>;
    fn release(&self, r: Reservation) -> Result<()>;
}

pub trait Publisher {
    /// The current head: revision, writer term pair (generation, term), state.
    fn current(&self) -> Result<Head>;
    /// Binds a validated plan to its full read set and its verified payloads. Writes the intent
    /// durably where the profile journals (folder) and checks nothing that can change before publish.
    fn prepare(&self, plan: &ValidatedPlan, read_set: ReadSet) -> Result<Prepared>;
    /// Publishes, checking generation, writer authority, session ownership and every read-set item
    /// at the point of effect (Core r18 §5).
    fn publish(&self, p: Prepared, expected: &Revision, authority: &AuthorityProof) -> PublishOutcome;
    /// What happened to a publication whose outcome the caller did not receive.
    fn status(&self, id: PublicationId) -> Result<PublicationStatus>;
}

pub enum PublishOutcome {
    Published(Receipt),                          // the head, the receipt and the change envelope committed
    Contended { head: Head },                    // the head moved; nothing in the read set changed (yet unknown)
    Conflict { changed: Vec<ReadSetItem> },      // an input changed: a semantic conflict
    Fenced { current: TermPair },                // stale generation or term (writer or path term)
    Partial(PartialReceipt),                     // only adapters without atomic multi-entry publication
    Failed(AdapterError),
    Unknown(PublicationId),                      // the commit was sent and its effect is not known
}

pub trait Recovery {
    /// Publications with an intent and no outcome, custody not settled, staging without a
    /// publication, transfers in progress.
    fn inspect_incomplete(&self) -> Result<Vec<Incomplete>>;
    /// Settles one publication from durable evidence: Published, NotPublished, or Held(evidence).
    fn settle(&self, id: PublicationId) -> Result<Settled>;
    fn resume(&self, transfer: TransferId) -> Result<TransferState>;
}

pub trait ChangeSource {
    /// Change envelopes after `cursor`, in publication order. A cursor from another generation,
    /// or older than the feed's retention, is `Err(CursorExpired)`: the caller bootstraps.
    fn changes_since(&self, cursor: &Cursor, limit: u32) -> Result<ChangeBatch>;
    fn acknowledge(&self, consumer: ConsumerId, cursor: &Cursor) -> Result<()>;
    /// A pinned snapshot and the cursor positioned at its revision.
    fn bootstrap(&self) -> Result<Bootstrap>;
}
```

**Types the sketch names.**

| Type | Holds |
|---|---|
| `Selection` | `Current`; `Revision(rev)`; `Fresh { scope, min_freshness }` (the kernel's freshness watermark, [Core r18 §4](core-r18.md)) |
| `Pin` | The revision `rev:<store_id>/<generation>/<sequence>` and `publication_id` ([Core r18 §3](core-r18.md)), the vault, host and root trees, the pin id where durable, and `consistency`: `transactional`, `filesystem-snapshot`, `controlled-quiescence` or `observed-inventory` ([Inventory §6](../spec/pkf-0.18-inventory.md)) |
| `ReadSet` | Every input the plan read: per entry the path, the raw hash or *absent*, the instance evidence where the profile has it; plus the semantic inputs Operations names (target resolution, occupancy) |
| `AuthorityProof` | The principal, the request and step ids, the writer term pair `(generation, term)`, the path session terms the plan presents (R204), the approval digest where one binds |
| `Receipt` | The new revision, the publication id, the per-step outcomes, the change envelope's cursor ([Core r18 §5](core-r18.md)) |
| `Reservation` | Digest, length, owner (a plan, a transfer, a backup, a live document), expiry; durable in the store |

### 2.2 How the kernel uses them

The kernel's publication protocol ([Core r18 §5](core-r18.md), R195) maps onto the interfaces one to one:

| R195 step | Call |
|---|---|
| Read the head and the full read set | `Publisher::current`, `SnapshotReader::pin`, `read` |
| Reserve every new or reused object | `ContentStore::reserve` |
| Stage and verify bytes | `ContentStore::stage`, `verify` |
| Begin; check generation, writer authority, session ownership and preconditions; install bytes and references; publish head, receipt and change notification together; commit | `Publisher::prepare`, then `publish` (one call; inside it the adapter's own transaction or journaled custody) |
| Acknowledge, release reservations | `ContentStore::release` after `Published` |
| Update asynchronous projections | `ChangeSource::changes_since` read by the index ([Core r18 §8](core-r18.md)) |

**Contention is not conflict** (R195). On `Contended` the kernel re-reads the head, re-checks only the read set, and
calls `publish` again with the new expected revision, reusing its reservations and staged bytes. Only `Conflict` (an
input actually changed) is a semantic conflict, reported with Operations' outcome. Head-only losses do not count
toward any retry bound; the bound is the request's deadline (fixes Fable M8 and Astra M13). When contention outlasts
the deadline, nothing was published and the kernel knows it: the outcome is Operations' `deadline-expired`, never
`unknown` and never `contested`.

**`Unknown` is settled, never guessed.** The kernel calls `status`, then `Recovery::settle`. The database adapters
answer from the receipt row committed in the publication's own transaction; the folder adapter answers from the plan
journal and the custody evidence (§4.4). A settle that cannot decide returns `Held` with its evidence, and the
request stays `unknown` until a person or a later observation decides ([Operations §5](../spec/pkf-0.18-operations.md)).

### 2.3 What each profile does with each interface

| Interface | `folder` | `sqlite-directory` | `postgres-object` | `edge-object` | `sqlite-snapshot` |
|---|---|---|---|---|---|
| `SnapshotReader::pin` | Records an observed inventory with instance evidence, or takes a file-system snapshot where one is available and authorised (§4.6) | A `store_pins` row in one write transaction; reads use one WAL read transaction or the immutable manifests | A `store_pins` row; reads from immutable manifests, or `REPEATABLE READ` for mutable tables | A pin row in the vault's Durable Object | The artifact is the pin |
| `read` | The file, verified against the pinned raw hash; drift is reported, never served | `contents` row or object file, verified | `contents` row or S3 object, verified | Chunk rows or R2 object, verified | Chunk rows, verified |
| `ContentStore` | Payload files written aside in the plan's staging area | Object directory, create-only; `contents` rows inside the transaction | S3, create-only conditional put | R2, create-only conditional put; chunk rows inside the commit | Verify only |
| `Publisher::publish` | Journaled custody steps under the writer lease (§4.4); may end `Partial` | One `BEGIN IMMEDIATE` transaction | One `READ COMMITTED` transaction with the head compare-and-swap | One synchronous Durable Object transaction (§7) | Not offered |
| `Recovery` | Plan journal, custody, `.part` and temporaries (§4.5) | Receipt rows; orphan staging | Receipt rows; orphan staging | Receipt rows; orphan R2 objects | Not offered |
| `ChangeSource` | Watchers plus full reconciliation ([Replica 1 §3](replica-1.md)) | Head sequence | Head sequence; `LISTEN/NOTIFY` as a wake-up only | Outbox sequence | None |

---

## 3. Declared guarantees

Every adapter publishes a **guarantee record**: a canonical JSON document (RFC 8785, as every Core record) that says
what this adapter, on this environment, promises. The kernel reads it at open; the claim record of a release
([Conformance §2](../spec/pkf-0.18-conformance.md)) embeds one per profile it claims; `plainkeep doctor` prints it.

### 3.1 The record

Record type `org.plainkeep.adapter-guarantees`, version 1. Example: the folder adapter on an APFS volume.

```json
{
  "record": "org.plainkeep.adapter-guarantees", "version": 1,
  "adapter": "org.plainkeep.store.fs", "adapter_version": "0.1.0",
  "profile": "folder", "profile_version": 1, "placement": null,
  "environment": {"os": "macos", "fs": "apfs", "file_provider": false, "probed_at": "2026-12-13T10:00:00Z"},
  "guarantees": {
    "atomic_publication": "single-entry",
    "instance_evidence": "dev-inode-birth",
    "external_writer_exclusion": "cooperative",
    "snapshot_consistency": ["observed-inventory", "controlled-quiescence"],
    "durability": "durable",
    "conditional": {"create": "no-replace-rename", "replace": "custody-exchange", "delete": "custody-rename"},
    "streaming": {"read_range": true, "write": "whole-file-aside"},
    "fencing": "lease-term-cooperative",
    "recoverable_receipts": "plan-journal",
    "change_feed": {"resumable": true, "cursor": "fsevents-event-id", "gap": "full-reconciliation"},
    "independent_read": true,
    "independent_publish": true,
    "object_checksum": "none"
  },
  "limits": {
    "max_path_bytes": 1023, "max_name_bytes": 255, "max_content_row": null, "max_chunk": null,
    "max_object": null, "max_manifest_row": null, "max_publication_entries": 100000,
    "max_publication_bytes": null, "max_decode_input": 8388608, "max_decoded_text": 8388608,
    "max_key_bytes": null
  },
  "qualification": {"suite": "org.plainkeep.qualify.storage", "suite_version": 1,
                    "report": "sha256:…", "passed": ["identity", "placement", "independence", "publication",
                    "recovery", "retention", "limits", "transfer", "restore", "projection"], "at": "…"}
}
```

| Member | Values | Meaning |
|---|---|---|
| `atomic_publication` | `multi-entry`, `single-entry` | Whether one publication installs every entry or none |
| `instance_evidence` | `dev-inode-generation`, `dev-inode-birth`, `inode-only`, `revision`, `none` | How the adapter tells one instance of a file from another at the same path (§4.3) |
| `external_writer_exclusion` | `enforced`, `cooperative`, `none` | `enforced`: every writer goes through the head compare-and-swap, including an independent publisher ([Storage §9](../spec/pkf-0.18-storage.md)); `cooperative`: writers that take the lease are fenced, other programs are not and are detected (R198); `none`: not even detected |
| `snapshot_consistency` | `transactional`, `filesystem-snapshot`, `controlled-quiescence`, `observed-inventory` | The consistency kinds the adapter can give a pin ([Inventory §6](../spec/pkf-0.18-inventory.md)) |
| `durability` | `durable`, `written` | `durable`: acknowledged bytes and names survive power loss; `written`: they survive a process kill only (FAT32, exFAT, Obsidian mobile) |
| `conditional` | per operation | How create, replace and delete are made conditional |
| `streaming` | `read_range`; `write` is `multipart`, `chunked`, `whole-file-aside` | Whether huge entries stream ([Inventory §5](../spec/pkf-0.18-inventory.md)) |
| `fencing` | `generation-term-at-commit`, `lease-term-cooperative` | Where a stale writer is stopped (§§4.2, 5) |
| `recoverable_receipts` | `receipt-row`, `plan-journal`, `none` | Where `status` finds an outcome |
| `change_feed` | `resumable`, `cursor`, `gap`, `retention` | What a consumer can resume and what a gap costs |
| `independent_read`, `independent_publish` | booleans | Whether the independence test's reader and exclusive publisher pass ([Storage §9](../spec/pkf-0.18-storage.md)) |
| `object_checksum` | `provider-sha256-full-object`, `none` | Whether the object store computes and verifies a full-object SHA-256 on write, so that `verify` MAY use the returned full-object checksum instead of a read-back. Optional; `staged` until confirmed per service (§6) |
| `limits` | bytes or counts, `null` for none | Every limit the adapter enforces, under Storage's names ([Storage §3](../spec/pkf-0.18-storage.md): `max_path_bytes`, `max_name_bytes`, `max_content_row`, `max_chunk`, `max_object`, `max_manifest_row`, `max_publication_entries`, `max_publication_bytes`, `max_decode_input`, `max_decoded_text`, `max_key_bytes`); each is tested at its boundary (§8, family *Limits*) |
| `qualification` | suite, version, report digest, families passed | §8. A record without a passing report is not usable for writing (`adapter-unqualified`) |

**Limits** are declared, never assumed. An operation that would exceed one is refused before staging with
Storage's `limit-exceeded` ([Storage §11](../spec/pkf-0.18-storage.md)), naming the limit, its value and the observed
value. The numeric limits of the SQL profiles are
[Store-SQL §6](../spec/pkf-0.18-store-sql.md)'s; an adapter declares those values, and where an adapter's record and
Store-SQL differ, Store-SQL is right and the adapter is a defect. The platform facts behind them are in §§5–7.

### 3.2 The first adapters' guarantees

| Guarantee | `folder` (APFS, ext4, XFS, btrfs) | `folder` (FAT32, exFAT) | `folder` (Obsidian mobile) | `sqlite-directory` | `postgres-object` | `edge-object` |
|---|---|---|---|---|---|---|
| `atomic_publication` | `single-entry` | `single-entry` | `single-entry` | `multi-entry` | `multi-entry` | `multi-entry` (`staged`) |
| `instance_evidence` | `dev-inode-birth` (APFS), `dev-inode-generation` (Linux) | `none` | `none` | `revision` | `revision` | `revision` |
| `external_writer_exclusion` | `cooperative` | `cooperative` | `cooperative` | `enforced` | `enforced` | `enforced` |
| `snapshot_consistency` | `observed-inventory`, `controlled-quiescence`; `filesystem-snapshot` where authorised | `observed-inventory` | `observed-inventory` | `transactional` | `transactional` | `transactional` |
| `durability` | `durable` | **`written`** | **`written`** | `durable` | `durable` | `durable` (platform) |
| `fencing` | `lease-term-cooperative` | `lease-term-cooperative` | in-process | `generation-term-at-commit` | `generation-term-at-commit` | `generation-term-at-commit` |
| `change_feed.gap` | full reconciliation | full reconciliation | full reconciliation | manifest diff | manifest diff | manifest diff |
| `independent_publish` | yes (any program writes files) | yes | yes | yes (exclusive procedure) | yes (exclusive procedure) | not offered |

**What the kernel does with a weaker guarantee.**
- `single-entry`: a plan that needs all-or-nothing on the folder profile is refused with `adapter-guarantee-missing`
  unless Operations allows it to end `partial` ([Operations §7](../spec/pkf-0.18-operations.md)); the folder
  adapter never claims an atomic batch.
- `cooperative`: preconditions are checked again at the point of effect, and an outside write after publication is
  caught afterwards (*applied but unconfirmed*, [Core r18 §5](core-r18.md)).
- `written`: every receipt and outcome says *written*, never *durable*; device state never lives on the volume (§4.2).
- `observed-inventory`: a capture receipt says so; a backup or export from it never claims a point in time
  ([Transfer §6](../spec/pkf-0.18-transfer.md)).

---

## 4. Native filesystem adapter

`plainkeep-store-fs` implements the `folder` profile ([Storage §3](../spec/pkf-0.18-storage.md)): the vault's own
directory, or a Git working tree, with Core's device state beside it ([Core r18 §3](core-r18.md)). It has no
multi-entry atomicity and no way to stop another program writing. It therefore implements a **journaled plan and
custody protocol**: every step is prepared aside, journaled, committed by a compare step that takes the old file into
custody, and recovered from the journal.

### 4.1 What the adapter owns

Everything POSIX-specific lives here and nowhere else: custody, inodes and birth times, `flock`, holder evidence,
volume probes, `F_FULLFSYNC`, `RENAME_EXCL`, File Provider and placeholder detection. The kernel sees only the five
interfaces and the guarantee record. The `Processes` host interface (`holders(paths)`, [Core r18 §4](core-r18.md))
is implemented by this adapter and offered only on this profile.

| Concern | How |
|---|---|
| Lease and term | `flock` on `<device state>/engine/<context>/writer.lock`; the term pair `(generation, term)` is kept in device state beside it and raised by every new holder ([Runtime §3](runtime-1.md)) |
| Path session terms | In the lease state, checked under the lease lock ([Core r18 §5](core-r18.md), R204) |
| Journal | `plans.sqlite` in device state: plan intents, step outcomes, receipts and the outbox, in one transaction per step |
| Custody | `<device state>/engine/<context>/custody/`, on the vault's volume (§4.4) |
| Staging | `<device state>/engine/<context>/staging/<plan>/`, on the vault's volume |

### 4.2 Volume capabilities

What the adapter can promise depends on the file system. A zero-write open reads only existing capability evidence;
active probes and the setup of device state wait until an authorised operation needs them
([Core r18 §3](core-r18.md)). Measured with disk images on macOS, with loop devices on Linux 7.2
(`proto/real/linux/`), and in an iCloud Drive folder (`proto/real/icloud/`); Windows (`ReplaceFileW`, `MoveFileEx`,
sharing modes) is from documentation and untested.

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

- **Custody lives on the vault's volume**, outside every replicated folder: an exchange from another volume fails with
  `EXDEV`, and replace then falls back to two renames (W21).
- Two more probes run when an operation first needs them: whether the vault is in a **File Provider domain**
  (`NSURLIsUbiquitousItemKey`) and whether **placeholders** are possible there (the domain, or any `SF_DATALESS` file
  seen). Placeholder handling is [Replica 1 §3](replica-1.md)'s.

**Weak volumes.** On macOS, FAT32 and exFAT have no no-replace rename onto a free name and no hard links, and no file
id can prove a file is the engine's own there: an empty file's id is synthetic and reassigned at every mount, and a
re-created file got the same id in 20 of 20 tests. So a create writes its payload with one `write()` after `O_EXCL`;
**recovery never extends a file in place**. If recovery sees the payload at the destination but cannot establish that
the plan created it, it records the matching bytes and holds dependent changes, keeping both the observation and the
staged payload for explicit repair. On Linux they have no-replace rename and take the ordinary path. On both, **no FAT
volume survives a power cut**: `sync(2)` and `syncfs` send no cache flush, and cuts left files that read EIO, SQLite
reporting I/O errors, and on exFAT a record at neither path (W34). The adapter never keeps engine state on FAT32 or
exFAT; a vault there declares `durability: written` and the kernel reports `volume-weak` once per open.

**Obsidian mobile** (an in-process folder adapter inside the plugin, `proto/ios-probe/`, `proto/real/iphone/`, iPhone
13 mini, Obsidian 1.15.1). It never rewrites a file in place:
- Obsidian's adapter writes in place; `writeBinary` of 5 MB or more truncates the file and then appends 1 MB pieces.
  Under SIGKILL, an in-place rewrite tore 4 of 4 times, and so did a new file written directly under its final name
  (W13);
- a rename over an existing file is delete-then-move in Capacitor's file plugin, and `copy` overwrites silently;
- iOS gives an app about five seconds after it is backgrounded, then suspends or kills it;
- IndexedDB and OPFS storage is best-effort and can be evicted; OPFS is not persisted;
- a 50 MB `writeBinary` hangs on Android.

So **a new file the phone writes (a proposal, a log segment, a captured original) is written as `<name>.part`, then
renamed onto its free final name.** In 23 kills (20 SIGKILL and 3 force-quits, 8 of them in the middle of a `.part`
write), no final name was ever torn; what remained was a torn `.part`, or a whole `.part` never renamed. Recovery
deletes a `.part` whose trailer or declared hash fails, renames one that verifies if its final name is free, and
deletes it otherwise; a reader never opens a `.part` file (W14). The mobile file APIs have no flush at all (none in
Obsidian 1.15.1's adapter or its native plugin), so the phone declares `durability: written`: a kill does not lose
written data, and power loss on a phone is untested (W15). Files in a visible folder fire two Obsidian file events
each (the `.part` create and the rename); the plugin filters events for its own files, and device-only state fires
none (W16). The phone runs **no plan with dependent steps**: such plans become proposals for a desktop, written as
files under `plainkeep/proposals/` ([Operations §6](../spec/pkf-0.18-operations.md)).

### 4.3 Instance evidence

A **file instance** is one life of a file at a path. The adapter records, for every entry it reads, evidence the host
can verify: (device, inode, generation) on Linux where the file system reports a generation, or (device, inode, birth
time) on APFS and where `statx` reports a birth time. **Inode alone is weak evidence**: ext4 gave a re-created file the
same inode in 20 of 20 cases (W28). A replacement test per volume (create, remove, re-create, compare) sets
`instance_evidence` in the guarantee record; a volume that fails it declares `inode-only`, and then a custody compare
also compares the raw hash and the size, never the inode alone.

### 4.4 Custody, publication and durability

**Publication and custody are Core's protocol.** The journaled plan, the custody operations (replace, remove,
verified move, create), retention of custody files and the *applied but unconfirmed* check are
[Core r18 · Publication in the folder profile: custody](core-r18.md) (§5). This adapter supplies the primitives that
protocol calls, and nothing else:

| Protocol primitive | Implementation |
|---|---|
| Stage a payload | Write into `<device state>/engine/<context>/staging/<plan>/`, fsync, hash |
| Exchange (replace) | `renamex_np(…, RENAME_SWAP)` on macOS, `renameat2(…, RENAME_EXCHANGE)` on Linux, where §4.2 found it; otherwise two renames (old into custody, then new into place with no-replace) |
| No-replace rename (create, place) | `renamex_np(…, RENAME_EXCL)` on macOS, `renameat2(…, RENAME_NOREPLACE)` on Linux, or `link()` then `unlink()`; on weak volumes the `O_EXCL` single-write create of §4.2 |
| Take into custody | A rename into `<device state>/engine/<context>/custody/` on the vault's volume (an exchange across volumes fails with `EXDEV`, W21) |
| The custody compare | Target, exact raw hash, size, and the instance evidence of §4.3 |
| Holder evidence for a release | §4.2's per-platform inspection of descriptors **and memory mappings**, matched by inode number on Linux. Evidence is a reason to keep a file, never proof that releasing it is safe: a writable mapping outlived its descriptor and wrote into a released file, losing 5 of 5 writes in 0.7; descriptors alone lost 5 of 5 on every Linux file system, mappings matched by inode lost none (W29). When any process could not be inspected, the release reports `holder-evidence-incomplete` |
| Publishing a file into a directory used as a bucket (a manifest, a snapshot's `head.json`, a segment, a proposal) | Write a temporary file beside the final name, fsync it, rename it onto the final name with no replace, then fsync the directory; a directory on FAT32 or exFAT is refused for this. Without the flushes a returned backup was missing after a simulated power cut in 27 of 272 states; with them in none of 861 (W33, §6) |
| A step on a path owned by a collaborative document | Routed to its owner ([Live 1 §3](live-1.md)) |

**Durability.** A step is durable when its bytes **and its name** are (W30, W31):
- every payload and custody file is fsynced **before** it is renamed: renaming a file whose data was not flushed left
  an empty or zero-filled file after a simulated power cut on ext4, XFS and btrfs, even with its directory fsynced;
- every rename, exchange, link or unlink is followed by an fsync of **the directories it touched, the source first**,
  before the journal records the step. ext4 and XFS make an earlier rename durable through any later fsync, because
  their journals are ordered; btrfs does not: without directory syncs, acknowledged removes and plans came back after a
  cut in 28 of 118, 85 of 243 and 60 of 389 crash states, and with them in none of 1,056; syncing the destination
  directory first left a file at both names;
- one full flush per plan, on the journal, then covers the receipts; a bulk plan writes every file aside, flushes each,
  renames, then syncs each touched directory once (per-file full flushes cost 27–46 s for 4,290 files on macOS);
- on macOS `fsync()` does not flush the drive's cache and `F_FULLFSYNC` does, at about 3 ms; on Linux `fsync()` is the
  full flush (a FLUSH and a FUA write, measured). **Whether APFS needs the directory syncs is untested; the rule
  applies there too** (W36).

### 4.5 Recovery

`inspect_incomplete` reads the plan journal: plans with an intent and no outcome, custody files not released, staging
directories without a plan, `.part` files. `settle` decides each step from durable evidence: the path's current raw
hash and instance against the journaled precondition and payload hash, and the custody file. A step whose payload is
at the path with the instance the step created is published; a step whose precondition is still at the path and whose
custody is empty did not run; anything else is `Held` with both observations, never guessed.

**Recovery treats unreadable engine files as evidence**, never as fatal: torn custody metadata, payloads or segments
are kept and reported, and only the adapter's own temporaries (`*.pkc.json.w`, `*.part`) are removed (W35). The
prototype's recovery crashed on such files under simulated power loss on FAT.

**Tested.** The plan-level kill-point evidence (586 kill points over 11 plan and volume combinations, 1,173 SIGKILL
points on six Linux file systems) is Core's ([Core r18 §5](core-r18.md)). The power-loss evidence behind the durability
rules above is this adapter's: replayed through a block-level write log at every flush point, every write and random
reorderings of unflushed writes on ext4, XFS and btrfs (`proto/real/linux/`), 3,946 crash states of custody steps,
mixed plans, segments and backups under these rules, none failed, fsck clean. Both ran against r17's `swap`
interface; the same protocol behind `Publisher` is `staged` until the M1 qualification run (§8).

### 4.6 External writers and capture consistency

A folder **fences cooperating writers only** (R198). Every plainkeep process that writes the folder takes the lease,
and a stale one is refused at its next step. Any other program (Obsidian, an editor, Git, a sync service, the kit's
`pkf` script) can write at any moment; the adapter declares `external_writer_exclusion: cooperative` and catches such
writes afterwards through its change source ([Replica 1 §3](replica-1.md)) and through the compare step of custody.
How each outside writer is caught is the outside-edit table of [Replica 1 §3](replica-1.md).

`pin` gives the strongest consistency the host allows, and says which ([Inventory §6](../spec/pkf-0.18-inventory.md)):

| Kind | How the adapter makes it | Available |
|---|---|---|
| `filesystem-snapshot` | A read-only snapshot of the volume (APFS local snapshot, btrfs or ZFS snapshot), read through its mount | Only where the person authorised it and the platform allows an unprivileged process to make one; untested, `staged` |
| `controlled-quiescence` | Every cooperating writer is paused under the lease, the known outside writers are paused by their bridges (the Obsidian plugin), an inventory is taken twice with equal results and an equal Git hint | When every writer that touched the scope in the last interval is a cooperating writer |
| `observed-inventory` | An inventory with raw hashes and instance evidence; every capture is verified against it | Always; a backup verified this way gave 209 consistent restores, 31 loud failures and 0 silent inconsistencies in 240 runs under adversarial writers (`proto/review4/transitions/`) |

---

## 5. SQL adapters

`plainkeep-store-sql` implements `pkf-store/3` ([Store-SQL](../spec/pkf-0.18-store-sql.md)) on SQLite
(`sqlite-directory`, `sqlite-snapshot`) and PostgreSQL (`postgres-object`). Store-SQL owns the tables, constraints and
procedures; this section is how the adapter drives them. Clients: `rusqlite` 0.44.0 (crates.io, 10 Dec 2026) and
`tokio-postgres` 0.7.19 (crates.io, 3 Dec 2026), pinned per release.

### 5.1 Transactions and isolation

**SQLite.**
- WAL mode with `synchronous=FULL`, `foreign_keys=ON`, a busy timeout, and one writer connection per store.
- A publication opens with `BEGIN IMMEDIATE`. *"IMMEDIATE causes the database connection to start a new write
  immediately, without waiting for a write statement. The BEGIN IMMEDIATE might fail with SQLITE_BUSY if another write
  transaction is already active on another database connection"*
  ([SQLite transactions](https://www.sqlite.org/lang_transaction.html)). Writers therefore queue on the database lock,
  and the head compare-and-swap runs first inside the transaction ([Store-SQL §4](../spec/pkf-0.18-store-sql.md)).
- A reader of mutable tables uses one read transaction in WAL mode, which is a snapshot; a reader that works from the
  immutable manifests needs no isolation at all ([Storage §8](../spec/pkf-0.18-storage.md)).
- Byte columns are `BLOB`, never `BYTEA`: a column declared `BYTEA` on SQLite has numeric affinity, and the text
  `'0012'` was stored as the integer 12; under `BLOB` it stayed `'0012'` (10 Dec 2026, SQLite 3.54.0). The adapter
  validates the storage class of every byte value it reads (`typeof(data) = 'blob'`, R203).
- Placement: never in a replicated folder, never on FAT32 or exFAT ([Core r18 §3](core-r18.md)). On iCloud, `-wal`
  and `-shm` were uploaded as separate files, the `-wal` as snapshots taken in the middle of an append, and a hot
  rollback journal reached the server while its transaction was open.

**PostgreSQL.**
- A publication runs in `READ COMMITTED`, the default. A second writer's head `UPDATE` waits and re-checks: *"the
  would-be updater will wait for the first updating transaction to commit or roll back … If the first updater commits
  … The search condition of the command (the WHERE clause) is re-evaluated to see if the updated version of the row
  still matches the search condition"* ([PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)).
  So the compare-and-swap is exact without `SERIALIZABLE`.
- A reader of mutable tables uses `REPEATABLE READ` or `SERIALIZABLE`; otherwise it can see rows of two heads.
- `synchronous_commit` is on for the vault's database; a publication is durable when `COMMIT` returns.
- The database uses the `C` collation. The probe `SELECT CASE WHEN 'B' < 'a' THEN 1 ELSE 0 END` returns 1 under `C`;
  any other result is Store-SQL's `collation-not-c` and the adapter does not write (this round: 1 under `C`, 0 under
  `en_US.utf8`).
- Before writing, the adapter compares the live schema with the one Store-SQL defines; a difference is Store-SQL's
  `schema-mismatch`, and the store is not written until it is repaired or migrated
  ([Deployments 1 §6](deployments-1.md)).
- The adapter connects as a role that does **not** own the vault's tables. *"Superusers and roles with the BYPASSRLS
  attribute always bypass the row security system when accessing a table. Table owners normally bypass row security as
  well, though a table owner can choose to be subject to row security with ALTER TABLE ... FORCE ROW LEVEL SECURITY"*
  ([PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)). This matters only for
  shared tables ([Deployments 1 §4](deployments-1.md)); with one schema per vault, the role is simply scoped to that
  schema.
- `LISTEN/NOTIFY` may wake a change-feed consumer early; the head sequence is the truth.

**Measured** (10 Dec 2026, SQLite 3.54.0 and PostgreSQL 17.11, `SCRATCH/r12/storage/`): two writers racing for one
head. SQLite, `BEGIN IMMEDIATE` and a busy timeout: the second waited 2.0 s for the first to commit, then its
compare-and-swap returned no row. PostgreSQL, `READ COMMITTED`: the second `UPDATE` waited 2.1 s, re-checked and
updated no row. The head was the first writer's on both. That run used `pkf-store/2` and a stand-in decoder; the
`pkf-store/3` run is M1's.

### 5.2 Publication

`prepare` reserves and stages every new byte string (§6), computes the new manifest and the locations
([Storage §3](../spec/pkf-0.18-storage.md)), and holds no transaction open. `publish` opens one transaction and runs
Store-SQL's publication procedure ([Store-SQL §4](../spec/pkf-0.18-store-sql.md)): the head compare-and-swap with the
writer term pair, the path-term check (R204), the read-set check, the byte and inventory inserts, the head record, the
receipt and the change envelope in the outbox, and the decoded rows where Core publishes them. Any failed check rolls
the whole transaction back and maps to `Contended`, `Conflict` or `Fenced` (§2.1).

- **No long awaits inside the transaction.** Object staging and verification finish before `BEGIN`; the transaction
  touches only the database. A transaction that would exceed the profile's transaction limit is refused at `prepare`
  with Storage's `limit-exceeded`.
- **Deadline.** Staging and the transaction finish within the store's grace window ([Storage §6](../spec/pkf-0.18-storage.md));
  otherwise the adapter restarts from the head read and re-verifies its objects. Reservations (R196) keep its objects
  from collection meanwhile.
- **`Unknown`.** A lost connection after `COMMIT` was sent: `status` reads the receipt row by publication id.

### 5.3 Pins, reservations and collection

Pins and reservations are rows ([Store-SQL §2](../spec/pkf-0.18-store-sql.md)), inserted and removed in their own short
transactions. Collection follows R196's states (unreferenced, eligible after retention, deletion reserved, rechecked,
deleted, completed) and, in the first storage milestone, runs **only as bounded manual collection on a quiescent
store**: the adapter refuses to start it unless it holds the writer lease, no reservation, pin or prepared publication
is open, and the head has not moved for the grace window. A collection that cannot establish quiescence raises a
`retention` attention item ([Core r18 §4](core-r18.md)). Concurrent collection is cut until the interleaving test of
§8 (family *Retention*) and a model check pass ([Core r18 §17](core-r18.md)).

### 5.4 Limits

The adapter declares Store-SQL's limits (§3.1). The platform ceilings behind them:

| Platform | Ceiling | Source |
|---|---|---|
| SQLite string or BLOB | 1,000,000,000 bytes by default (`SQLITE_MAX_LENGTH`), at most 2,147,483,645 | [SQLite limits](https://sqlite.org/limits.html) |
| SQLite SQL statement | 1,000,000,000 bytes by default; the adapter binds every value as a parameter | [SQLite limits](https://sqlite.org/limits.html) |
| SQLite host parameters | 32,766 since 3.32.0 | [SQLite limits](https://sqlite.org/limits.html) |
| PostgreSQL field | 1 GB | [PostgreSQL limits](https://www.postgresql.org/docs/current/limits.html) |
| PostgreSQL query parameters | 65,535 | [PostgreSQL limits](https://www.postgresql.org/docs/current/limits.html) |
| PostgreSQL B-tree index entry | *"approximately one-third of a page (after TOAST compression, if applicable)"*; 2,704 bytes measured on an 8 KiB page (Store-SQL §6), so a path in an indexed key has a byte limit (`max_key_bytes`) | [PostgreSQL B-tree](https://www.postgresql.org/docs/current/btree.html), [Store-SQL §6](../spec/pkf-0.18-store-sql.md) |
| PostgreSQL identifier | 63 bytes (schema names per vault are derived, never the vault's name) | [PostgreSQL limits](https://www.postgresql.org/docs/current/limits.html) |

A note larger than the database-located size of the placement rule lives in the object store, and its decoded body may
exceed a field limit: the decoded rows then carry Store-SQL's partial-decoding state instead of failing the
publication (R203, Astra M14).

### 5.5 Snapshots and backups

- **`sqlite-snapshot`** is made through the SQLite online backup API ([SQLite backup](https://www.sqlite.org/backup.html),
  R200), never by copying a live file, from a pinned revision, followed by `PRAGMA integrity_check` and a full verify
  of every chunk against the manifest. Its procedure is [Transfer §4](../spec/pkf-0.18-transfer.md)'s.
- **Service recovery backups** of a database profile (the whole vault database including `x_core_` tables, plus the
  objects the pinned manifests reach, verified by restoring into a fresh database) are
  [Transfer §6](../spec/pkf-0.18-transfer.md) and [Deployments 1 §6](deployments-1.md). Measured on `pkf-store/2`:
  SQLite `VACUUM INTO` copy, `integrity_check` ok, rows equal; `pg_dump -n` of the schema restored into a fresh `C`
  database, rows equal.

### 5.6 Turso and libSQL

Turso was evaluated as a SQLite replacement (`proto/turso/results/SUMMARY.md`, Turso 0.8.4 against rusqlite and SQLite
3.54) and is **not qualified**:
- default features did not compile on Rust 1.100; schema needs `experimental_generated_columns`; 42 of 49 probes
  identical (T1);
- 20,000 rows round-tripped with 0 mismatches, but Turso converts the database to WAL (T2);
- 90 + 45 `kill -9` runs, 0 torn (T3);
- `multiprocess_wal` mixed with SQLite gave corruption or a panic 6 of 6; an MVCC file is unreadable by SQLite (T4);
- change data capture is per connection (T5);
- compare-and-swap 0.24 ms against 0.01–0.04 ms; a `NOCASE` lookup 14–16 ms against 3 µs; RSS 2–3.4 times (T6);
- FTS only in 0.9.0-pre.6, p95 0.8 ms, after which SQLite cannot open the file (T7);
- the Wasm build is 11.6 MB and needs SharedArrayBuffer with COOP (T8).

A file that SQLite cannot always open fails the independence test by construction. Turso may be re-evaluated as a
separate adapter with its own guarantee record; it is never a drop-in for `sqlite-directory`.

---

## 6. Object stores

The object store holds every byte string the placement rule puts outside the database, keyed by raw SHA-256 under the
layout [Store-SQL §2](../spec/pkf-0.18-store-sql.md) publishes. Objects are immutable: a key is written once with the
bytes its name hashes to. The adapter's `ContentStore` is the only writer.

### 6.1 One protocol for every object store

| Step | What the adapter does |
|---|---|
| `reserve` | Inserts a reservation row in the store's database (in its own transaction). From then on collection cannot remove the digest (R196) |
| `stage` | A **create-only** put: `If-None-Match: *` on S3 and R2; exclusive create or `link()` of an fsynced temporary on a directory. "Already exists" is success, followed by `verify` |
| `verify` | Recomputes SHA-256 and length at the location: by a streaming read-back, or from a full-object SHA-256 checksum the service computed and returned for this put. A multipart upload is verified by read-back |
| `retain` | Registers a durable reference (a backup, history, a recovery artifact) in the database |
| `release` | Deletes the reservation row after `Published`, or after the plan is abandoned |
| Collection | Only through R196's states, on a quiescent store (§5.3), with a conditional delete where the service has one |

Never: a listing of the bucket to find the vault (hashes come from manifests), a rename, a suffix, or an overwrite of
an existing key.

### 6.2 Amazon S3 and S3-compatible services

Facts, from AWS documentation as of 13 Dec 2026:

| Fact | Consequence for the adapter | Source |
|---|---|---|
| *"Amazon S3 provides strong read-after-write consistency for PUT and DELETE requests of objects in your Amazon S3 bucket in all AWS Regions"*, and metadata reads (HEAD) are strongly consistent | A verify by read-back right after the put sees the put's bytes | [What is S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html) |
| `PutObject` with `If-None-Match: *` fails with 412 if the key exists; with `If-Match: <ETag>` fails with 412 on a mismatch; a concurrent conflicting operation can return `409 ConditionalRequestConflict`, which is retried | Create-only staging; 412 means "present, verify it"; 409 is retried with backoff | [Conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) |
| `If-None-Match` applies to the current version in a versioned bucket | A delete marker makes the key "absent" for a create-only put | [Conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) |
| Conditional deletes: `If-Match: *` (exists) or `If-Match: <ETag>` (unchanged); *"Conditional delete evaluations only apply to the current version of the object"* | The collector deletes with the ETag it rechecked | [Conditional deletes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-deletes.html) |
| Versioning keeps prior versions; a delete adds a delete marker | Recommended on: an object deleted by mistake stays recoverable until a lifecycle rule expires noncurrent versions; the expiry is set longer than the grace window | [Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html) |
| A single PUT holds up to 5 GB; multipart up to 50 TB, parts from 5 MB | Objects over 5 GB stream as multipart; the `max_object` limit is declared | [Uploading objects](https://docs.aws.amazon.com/AmazonS3/latest/userguide/upload-objects.html) |
| SHA-256 is a supported checksum algorithm; for multipart uploads a full-object checksum type exists | The adapter sends `x-amz-checksum-sha256` on single puts and checks the returned value; for multipart it verifies by read-back until the full-object type is confirmed for SHA-256 (`staged`) | [Checking object integrity](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity.html) |

S3-compatible services (MinIO, Ceph, R2's S3 API, others) are qualified one by one: a service that ignores
`If-None-Match` fails the *Publication* family's create-only case and is not used. The Rust client is chosen at M7;
`object_store` 0.14.2 (crates.io, 15 Sep 2026) is the candidate, its conditional-put support to be confirmed against
each service.

**Why reservations still matter with conditional writes.** C4 (Astra): a collector decides an old object is
unreachable; a writer re-puts and verifies identical bytes; the collector deletes the key on its earlier decision; the
writer publishes a head that names missing bytes. A conditional delete cannot help, because the re-put bytes and ETag
are identical. The durable reservation is what serialises them, and versioning is the safety net.

### 6.3 Cloudflare R2

From [R2 consistency](https://developers.cloudflare.com/r2/reference/consistency/) (modified 10 Nov 2026) and
[R2 limits](https://developers.cloudflare.com/r2/platform/limits/) (updated 8 Dec 2026):
- read-after-write, metadata, delete and list operations are strongly consistent; concurrent writes to one key are
  last-writer-wins;
- `If-Match` and `If-None-Match` on `PutObject` are evaluated atomically against committed state: of concurrent
  `If-None-Match: *` writes at most one succeeds and the others receive 412; the same holds for
  `CompleteMultipartUpload`;
- a negative read does not prove that an in-flight write failed: the adapter retries a write it is unsure of with
  `If-None-Match: *`, and never treats "not found" as "never written";
- object size up to 5 TiB, single upload up to 5 GiB, multipart up to 4.995 TiB with at most 10,000 parts; key length
  1,024 bytes;
- **at most one concurrent write per second to the same key**. Content addressing makes duplicate puts of the same
  key likely (two plans adding the same image); create-only puts turn them into fast 412s instead of throttled writes.

R2 behind the S3 API is qualified like any S3-compatible service. The Workers binding's conditional put is used by the
edge adapter (§7); its exact semantics for "create only" are `staged` until confirmed against the binding's
documentation.

### 6.4 A directory as the object store

`sqlite-directory` keeps objects in a local directory with the same layout. A create-only put is an exclusive create
(`O_CREAT | O_EXCL`) or a `link()` of a fully written and fsynced temporary file onto the final name; a manifest file
or a snapshot's `head.json` is published by writing a temporary file, fsyncing it, renaming it with no replace, then
fsyncing the directory. The durability rules of §4.4 apply; a directory on FAT32 or exFAT is refused. **Publishing like
a segment** (W33): without the flushes a returned backup was missing after a simulated power cut in 27 of 272 states,
once present under its final name without verifying; with them, in none of 861.

---

## 7. Edge adapter (experimental)

The `edge-object` profile (R208) runs the store on Cloudflare: **one SQLite-backed Durable Object per vault** owns the
head, chunked note bytes, publication records and the outbox; **R2** holds the other objects; **D1** may hold a
derived projection. It is not required for the first hosted release. Nothing here has run: the profile is an
investigation after M1 and a qualified adapter only at M11 ([Core r18 §18](core-r18.md)). The deployment shape is
[Deployments 1 §5](deployments-1.md).

### 7.1 Platform facts

| Fact | Source |
|---|---|
| SQLite-backed Durable Object: 10 GB per object; string, BLOB or row at most 8 MB; key plus value at most 8 MB; SQL statement 100 KB; 100 bound parameters; `SQLITE_FULL` at the storage limit | [Durable Objects limits](https://developers.cloudflare.com/durable-objects/platform/limits/) (modified 13 Nov 2026) |
| CPU per request 30 s by default, configurable up to 5 minutes; a soft limit of about 1,000 requests per second per object; WebSocket received message up to 32 MiB | same |
| `ctx.storage.transactionSync(callback)`: the callback must be synchronous and rolls back if it throws. Writes with no intervening `await` are automatically atomic; input and output gates hold other events and outgoing messages until writes are durable | [SQLite storage API](https://developers.cloudflare.com/durable-objects/api/sqlite-storage-api/) |
| Point-in-time recovery to any time in the last 30 days (`getBookmarkForTime`, `onNextSessionRestoreBookmark`) | same |
| D1: 10 GB per database; string, BLOB or row at most 2,000,000 bytes; statement 100 KB; 100 bound parameters; 30 s per query; single-threaded, backed by one Durable Object; Time Travel 30 days | [D1 limits](https://developers.cloudflare.com/d1/platform/limits/) (modified 30 Nov 2026) |
| D1 rejects `BEGIN`, `COMMIT` and `SAVEPOINT` in SQL; the statements of one `batch()` run as a transaction that rolls back entirely if one fails | [D1 database API](https://developers.cloudflare.com/d1/worker-api/d1-database/), [D1 SQL statements](https://developers.cloudflare.com/d1/sql-api/sql-statements/) |
| R2 consistency and conditional writes | §6.3 |

### 7.2 Design

- **The Durable Object owns the head.** Its SQLite holds `pkf-store/3`'s head, head records, manifests, receipts,
  reservations, pins and the outbox, and the database-located bytes **chunked**: a byte string is stored as ordered
  chunk rows of at most 1,048,576 bytes each, keyed by (raw SHA-256, chunk index), with the raw digest and length
  independent of chunk boundaries (R193). An 8 MiB note row cannot be assumed to fit an 8 MB row limit with its
  overhead, so no byte string is ever one row. Manifests are chunked the same way.
- **No transaction spans R2 and the Durable Object** (R208). A publication puts and verifies its R2 objects first
  (create-only, §6.3), then runs the whole check-and-install in one `transactionSync` callback: generation, writer
  term, path terms, read set, chunk inserts, inventory, manifest, head, receipt, outbox. Objects staged for a
  publication that then fails are orphans: reserved, never referenced, collected later under R196.
- **Recheck in the local commit.** Every `await` (an R2 put, a fetch) lets other requests into the object. So nothing
  checked before an `await` is trusted: the synchronous commit re-reads the head and the read set and decides there.
  A prepared publication whose head moved returns `Contended`.
- **D1 is a projection only.** It receives envelopes from the outbox and builds query tables. D1 and the Durable
  Object never both own the head; D1 is never read to decide a publication. A D1 row holds at most 2,000,000 bytes, so
  decoded bodies longer than the projection's limit are stored partially with Store-SQL's partial-decoding state.
- **Collaborative document owners and work queues** live in their own Durable Objects, never in the vault object, so
  the vault object serialises publication and nothing else ([Deployments 1 §5](deployments-1.md)).

### 7.3 What must be proven before the profile is qualified

| Question | Test |
|---|---|
| Does `transactionSync` give an exact compare-and-swap of the head under concurrent requests, with input gates? | *Publication* family, two writers through two Worker invocations |
| What is the largest publication that fits one transaction within 30 s of CPU, 100 KB statements and 100 parameters? | *Limits* family: 1, 100, 10,000-entry publications; the 10,000-entry manifest of Fable's spike B |
| Do chunked byte strings and chunked manifests round-trip exactly at 8,388,608 and 8,388,609 bytes and at chunk boundaries? | *Identity* and *Placement* families |
| What happens at `SQLITE_FULL` near 10 GB? | *Limits*, quota exhaustion |
| Can an independent reader read the vault without the Worker? | *Independence*: an export of the object's tables (or PITR into a fresh object) plus R2 reads; until it passes, `independent_read` is `false` and the profile cannot serve A5's `independent-read` claim |
| Does a 30-day PITR restore start a fresh generation and quarantine stale peers? | *Restore* family |

**Diagnostics owned by this document**

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `adapter-unqualified` | error | refuse | A writable adapter is asked to publish and its guarantee record has no passing qualification report for this environment (§8) |
| `adapter-guarantee-missing` | error | refuse | An operation needs a guarantee the adapter does not declare (§3); `details` names the guarantee |
| `volume-weak` | warning | report | The vault's volume promises only `written` (FAT32, exFAT, a host without a flush) (§4) |
| `holder-evidence-incomplete` | info | report | A custody release ran while some processes could not be inspected (§4) |

A value over a declared limit is Storage's `limit-exceeded` ([Storage §11](../spec/pkf-0.18-storage.md)), with
`details` naming the limit, its declared value and the observed value (§3).

---

## 8. Qualification suite

Every writable adapter passes one black-box suite before it may publish (Astra 13c §4.8). The suite runs through the
kit's runner protocol ([Conformance §5](../spec/pkf-0.18-conformance.md)) against the five interfaces, never against an
adapter's internals, so a third-party adapter is qualified the same way. Its output is a report whose digest goes into
the guarantee record (§3.1). Fixtures live in the kit's `vectors/storage/` and the heterogeneous benchmark vault
([Core r18 §18](core-r18.md)).

**Who must pass what.** Every writable profile passes every family. `sqlite-snapshot` passes *Identity*, *Placement*,
*Independence* (read), *Limits* and *Projection*. A family that does not apply to a profile is recorded as not
applicable with the reason (a folder has no bucket object to lose), never skipped silently. A guarantee is declared
only after the cases that test it pass.

| Family | Required proof | Concrete cases |
|---|---|---|
| **Identity** | Exact inventory and byte round trip, including untyped and undecodable files | Astra 13b §6's fixture of 15–20 entries: an id-less note with BOM, CRLF, comments, unusual YAML quoting and no final newline; two notes sharing an id; a linked note and its target with a heading; invalid UTF-8 and NUL-containing `.md` files; an ignored note, a `.base` file, a canvas and an unknown binary; one binary at two paths; a zero-length file, an executable script and an empty directory; composed and decomposed Unicode spellings; `.md` files of exactly 8,388,608 and 8,388,609 bytes; selected `.obsidian/` state, a nested dot path and an excluded dot file; one declared-root attachment. Pass: zero unexplained byte differences, zero missing entries, the tree hashes of [Inventory §3](../spec/pkf-0.18-inventory.md) equal |
| **Placement** | Boundary sizes, location changes, duplicate content, cross-location renames | The location vectors (`Notes.MD`, `Scan.MD`, a small `notes.txt`, `board.canvas`, `plainkeep/x.json`, `plainkeep/example.bin`, `views.base`, ignored `Archive/old.md`, 8,388,608 and 8,388,609 bytes); host and root files; a note growing across the threshold and shrinking back; two paths with one digest in different locations; a rename that moves an entry from database to object store; chunk boundaries (edge profile: 1,048,575, 1,048,576 and 1,048,577 bytes). Pass: every entry at the location the profile's placement rule gives; relocation changes no manifest or head |
| **Independence** | Outside reader and exclusive outside publisher where claimed | With plainkeep stopped: an independent program reads every entry with SQL, object reads and SHA-256 alone; publishes a changed note, an added PDF and a deletion with Store-SQL's procedure; repeats with a stale head and must see a full rollback; plainkeep restarts and sees exactly that edit, and dropped and rebuilt decoded rows equal. Folder: an outside edit, rename and delete with Finder and Git are caught. Pass: Astra 13b §6 steps 3, 5, 6 |
| **Publication** | Two writers, stale operations, missing receipts, changed read sets | Two writers race one head (both engines); a stale writer term; a stale path term after release (Astra M1: a delayed session publication must find no matching holder); a writer from the previous generation; an unrelated concurrent publication (must revalidate and retry, not contest, R195); a changed input (must conflict); a lost acknowledgement settled by `status`; a create-only object put racing an identical put; a 409 or 412 from the object store. Pass: no silent overwrite, no duplicate effect, no stale-authority publication |
| **Recovery** | Kill before and after each durable transition, recover twice | A kill at every step of `prepare` and `publish` (folder: every custody step; SQL: before staging, after staging, before `COMMIT`, after `COMMIT` before acknowledgement); simulated power loss through a block-level write log on ext4, XFS and btrfs for the folder and directory object store; each recovered twice and retried with the same request id. Pass: exactly the old or the complete new revision; recovery is idempotent; unreadable engine files are kept as evidence |
| **Retention** | Concurrent pin, reuse, collection and abandoned staging | Manual collection refused on a non-quiescent store; collection with a pin taken during the live-set computation; C4: a writer reusing a digest the collector has marked (must wait or establish a fresh version, R196); staging abandoned by a killed writer (orphan collected only after the grace window); reservation expiry; S3 versioning restores a wrongly deleted object. Concurrent collection: the interleaving test that must pass before it is enabled. Pass: no published head ever names missing bytes |
| **Limits** | Path length, enormous notes and manifests, quota exhaustion, partial reads | Paths at and one byte over `max_path_bytes` and `max_name_bytes`; a decode input at and over `max_decode_input`; an indexed key at and over `max_key_bytes`; a 1 GB file streamed (no whole-file buffer); a 100,000-entry manifest; a publication at `max_publication_entries`; a full disk, `SQLITE_FULL`, an S3 quota error; a range read across a chunk boundary; a truncated object. Pass: a declared refusal (Storage's `limit-exceeded`) or the exact bytes; never a partial publication |
| **Transfer** | Every supported source/destination pair, interrupted copy and move | Folder ⇄ `sqlite-directory` ⇄ `postgres-object` in both directions and folder ⇄ folder; a kill at every transfer step; a move's `frozen` source with an unreachable destination (stays frozen); a destination activation whose acknowledgement is lost (Astra C3). Pass: [Transfer §9](../spec/pkf-0.18-transfer.md)'s round-trip proof |
| **Restore** | Independent restore, fresh generation, stale peer reconnect, missing bucket object | Restore a backup made by another implementation; restore a database beside newer snapshots (must start a fresh generation, isolate the snapshot namespace and refuse cursors, receipts and terms of the old generation); a replica and a collaborative client of the old generation reconnecting (quarantined); a manifest naming a missing object (named refusal, Storage's `object-missing`). Pass: no sequence reuse, no replay of later text |
| **Projection** | Incremental rebuild equals complete rebuild, including unchanged inbound links | A heading change in `B.md` that invalidates `[[B#old]]` in unchanged `A.md` (Astra M7); an added target that resolves a link in an unchanged note; an identity contest; a decoded `body` edited with an unchanged `raw_hash` (must be detected, R205); the 13-step journey's projections compared after each step. Pass: incremental rows equal a full rebuild, column by column |

**Measures recorded with every run**, beside pass or fail: elapsed time, memory, stored bytes, write amplification,
object requests, and for publication the cost of the full-inventory SHA-256 per new tree (delta manifests reduce
stored bytes but not that cost, Astra 13b §2.3).

**Model checking.** The publication, move, lease and collection state machines are model-checked as well as tested
([Core r18 §17](core-r18.md), R214); a qualification report lists the model versions it was checked against.

---

## Changes from Core r17

**Changed**
- r17's `Store` interface (`inventory`, `read`, `stat`, `swap`) is replaced by five capability interfaces with
  declared guarantees (§§2–3, R194). `swap`'s outcomes `applied`, `contested`, `fenced`, `failed` become
  `PublishOutcome`, which separates head contention from semantic conflict (R195).
- The native store is the `folder` profile; the database store splits into `sqlite-directory`, `sqlite-snapshot` and
  `postgres-object`, and `edge-object` is added as experimental (R193, R208).
- `capabilities()` becomes the guarantee record, with limits and a qualification report (§3, R193).
- Fencing compares the generation-qualified term pair (R204, [Core r18 §3](core-r18.md)).
- Collection is manual and quiescent only (§5.3, R196); the reservation protocol replaces "unconditional puts plus a
  grace window" as the guard against the collector race (§6.2, fixes C4).
- Object staging uses create-only conditional puts and verifies by read-back or a returned SHA-256 (§6).
- A folder pin states its capture consistency (§4.6, R198).

**New**
- The qualification suite with its ten families (§8). The edge adapter design (§7). The diagnostics `adapter-unqualified`,
  `adapter-guarantee-missing`, `volume-weak`, `holder-evidence-incomplete`; limits use Storage's `limit-exceeded`.
- The Turso evaluation is recorded as not qualified (§5.6).

**Removed**
- r17's `Database` host interface: no service receives a raw connection ([Core r18 §4](core-r18.md)).
- The snapshot job's period as Core policy: snapshots are [Transfer §5](../spec/pkf-0.18-transfer.md)'s.
- The PostgreSQL-only notification channel as a source of truth; it is a wake-up only.
