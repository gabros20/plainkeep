---
doc: core-r15
title: "Core r15 · plainkeep-core engine design"
kind: engine
status: superseded
superseded_by: core-r16
supersedes: core-r14
date: 2026-12-05
---
# Core r15 · plainkeep-core engine design

**Status:** superseded by [Core r16](core-r16.md) · **Date:** 5 Dec 2026 · **Supersedes:** [Core r14](core-r14.md)

**See also:** [PKF 0.15](../spec/pkf-0.15.md) · [PKF Essentials 0.15](../spec/pkf-essentials-0.15.md) · [Page 30 · Decisions](../pages/30-review-response.md) · [Page 30 · Review](../pages/30-codex-review.md)

The kernel opens ordinary vaults for browsing and search. The types, conventions and stores activate
through explicit plans. The checked write contract has three inputs: the target, the exact read
precondition, and the owner that can commit. The bridge owns note writes while Obsidian has the
vault open. Uncertain ownership yields a proposal. Native renames and their inbound writes belong
to Obsidian. An always-on **node** (§11.2) runs agents and keeps history and backups; it reaches the person's
notes only through proposals that the person accepts on the applying member (§4.6).

r15 answers the round-nine review: bundle writes go through private custody (§4.3), every carried proposal needs the
person's acceptance (§4.6), `plainkeep serve` pins SSH restrictions, overlapping scopes and partial revocation
(§11.3), and the topology run has pass conditions (§11.2). Failover of a lost applying member is open (§15). Read §16
for the changes and [Core r14](core-r14.md) for earlier revisions.

Prototypes:

| Folder | Covers |
|---|---|
| `proto/kernel/`, `proto/rust/` | Python reference; Rust codec, kernel and benchmarks |
| `proto/sandbox/` | wasmtime modules, 15 tests |
| `proto/obsidian/` | The real-Obsidian oracle (1.14.4) |
| `proto/sync2/`, `proto/extract/` | Two machines; OCR and speech |
| `proto/review3/` | Custody and plans, the operation log and phone, transitions, tables and names, citations and egress (round three) |
| `proto/review4/` | Retention and verified plans, carrier-mode sync and forks, transition lineage and backups, the Files grammar and kit, the tables contract and 100k scale, projections and policy (round four) |
| `proto/real/` | The real-world run: Obsidian on macOS and iOS, iCloud Drive, Linux file systems and power loss, git and vim, Typora, Cursor and Safari |
| `proto/review5/` | Records from bytes, arrivals, naming, resolution without precedence and the plan gate (`files/`); path plans, the write owner and attention counts (`sync/`); the library and behaviour keys (`library/`); the link-click and rename experiments that led to 0.11 (`obsidian-linkfirst/`) |
| `proto/review7/` | 0.12: checked write and bridge, action targets and names, codec and independent check, carrier model, activation and lifecycle, and table views |
| `proto/review6/` | 0.11: both link functions and the header value model against real Obsidian (`links/`, `props/`), the library with Obsidian's own Templates and Daily notes (`library/`), identity and carrier mode (`carrier/`), portable names and git (`names/`), the plugin as a bridge and the safe write route (`bridge/`) |

## 1. Purpose

One engine that every host embeds: the CLI, the Obsidian plugin, your own multi-window app, agents
(through the CLI or MCP) and the scheduler. It reads, validates, indexes, searches and changes a
vault, in Markdown files (and, with the `tables` capability, SQLite rows), and keeps copies of a vault in step. Hosts supply file
mutations, events, a clock, a lock, a database handle and, where they can, who holds a file open. Everything else is the engine's.

## 2. Layers

```
format (Files + features, with test vectors)
   │ implemented by
kernel ── record stores · commit coordinator · index · graph · core validation · module host · jobs
   ▲ used by                                     │ supplied by
modules ── types · knowledge · evidence · media · action · journal · capture · search · semantic · ai-assist · schedule · sync · tables · bridge · interop
   │ use                                         host interface: Store · Events · Clock · Lock · Database · Processes
providers ── embedding · language model · remote · format · extractor
```

Dependency rules:
- The kernel imports nothing but the host interface.
- Modules use only the kernel's public API, never each other; dependencies are declared and served
  through the kernel.
- Providers know nothing about vaults.
- Hosts and products sit outside all of it.

**What the kernel owns** is what every vault needs, including a vault with no manifest: the header value model
and the content hash, the record stores, plans and custody, the index with both link functions and their
bindings, id lookup, snapshots, **Files** validation (headers, portable names and collisions, ids), the safe write
route, egress policy, the module host and the attention queue. The `types` module implements
validation, contracts, templates and behavior keys. First-party modules implement journal writing,
Canvas parsing, knowledge operations, freshness, review and workflows. The kernel's write API is generic: plans of
`put`, `create`, `delete`, `move` and `put_file` steps (§4.4).

## 3. Context

- **Obsidian is a host, not a dependency.** Its CLI needs the app running and is closed source, so
  the engine never depends on it. The engine uses it in tests, as the oracle for link resolution and the header
  value model: PKF follows Obsidian for navigation and properties, and the conformance vectors record what each tested version does (§9).
  - Its CLI is `Obsidian.app/Contents/MacOS/obsidian-cli`, enabled in Settings → General →
    Advanced.
  - It reports `links`, `backlinks` and `unresolved` as JSON, returns `base:query` result sets, and
    runs JavaScript in the app with `eval code=`. All of these were used in the verification run.
- **Obsidian's speed comes from its metadata cache:** parse once, persist, update one file per
  event. The kernel keeps an incremental index.
- **The language is Rust:**
  - PyO3, napi-rs and wasm-bindgen give one core for Python, Node and the browser or Obsidian;
  - comrak parses Markdown, `notify` watches files, rusqlite gives SQLite with FTS5 for full-text
    search (§4.7);
  - wasmtime runs third-party modules.

## 4. Kernel

### 4.1 Responsibilities

| Component | Does |
|---|---|
| Codec | PKF §6–7: the YAML value model, semantic content hash, semantic revision, full-file byte hash and narrow header writes. It must pass the shared vectors; it is contract-independent |
| Record stores | `files`, and with the `tables` capability `table`, behind one interface (§4.3) |
| Commit coordinator | The writer lock, plans, custody, recovery (§4.4) |
| Index | The metadata cache: a projection of both stores, rebuildable, never authoritative (§4.7) |
| Graph and lookup | Both link functions (PKF §9): `navigate`, what Obsidian opens, and `target`, what plainkeep may act on; **bindings** (each link's last target), so a change that makes a link ambiguous or point elsewhere is reported (`became-ambiguous`, `retargeted`); id lookup; backlinks, relation inverses, part links from module readers |
| Files validation | PKF Files conformance, incrementally: readable headers, portable names and collisions, contested ids. A plan is judged by the faults it introduces (PKF §13.3). Typed validation comes from the `types` module, convention rules from the modules that implement them |
| Module host and jobs | Loads modules, enforces their grants, runs bounded, cancellable, idempotent jobs (§6) |
| Write route | One owner per context while an editor host is open, and the safe route through it (§4.6) |
| Attention | One queue for everything that waits for a person, with classes, default actions and safe age-outs (§4.8) |

### 4.2 Host interface

| Interface | Contract |
|---|---|
| `Store` | `list(prefix)`, `read(path)`, `stat(path)`, and **`mutate(step)`**: one step of a plan (§4.4): `replace`, `remove`, `move` or `create`, carrying the target, read precondition and owner (§4.6). It returns *applied*, *contested* (with evidence), *proposed* or *failed* |
| `Events` | Created, changed, deleted and renamed, at least once, in order per path, with a resume token where the platform has one (FSEvents event ids) |
| `Clock` | `now()`. The kernel never reads system time itself, so every run replays in tests |
| `Lock` | `acquire()` and `release()` of the vault's single writer lease, one per context, and the exclusive create of the owner registration (§4.6) |
| `Database` | `open(path)`: a SQLite handle on `.plainkeep/vault.sqlite` and on `.plainkeep/engine/<context>/` state |
| `Processes` | `holders(paths)`: which processes hold these files open or mapped, where the host can tell; evidence, never proof (§4.4) |

How each host implements them:

| Host | `mutate` | `Lock` | `Database` |
|---|---|---|---|
| CLI, own app (native) | Custody and the plan state machine (§4.4) | `flock` on `.plainkeep/engine/<context>/writer.lock` | rusqlite, with the guard function registered (PKF §29.2) |
| Obsidian desktop | The native engine as a child process. The bridge commits Markdown edits through the checked host route (§4.6). Obsidian owns native rename side effects | The native engine's lock | The native engine's |
| Obsidian mobile | `Vault.process` for single Markdown edits; **no plans with dependent steps** (they become proposals for a desktop) | In-process (one process) | **Read-only** in-memory SQLite (WebAssembly, inlined in the plugin) built from snapshot chunks and the log. Writes are new log segments only |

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

**A segment is written as `<name>.part`, then renamed onto its free final name.** In 23 kills (20 SIGKILL
and 3 force-quits, 8 of them in the middle of a `.part` write), no final name was ever torn; what remained
was a torn `.part`, or a whole `.part` never renamed. **Recovery** deletes a `.part` whose trailer fails,
renames one whose trailer verifies if its final name is free, and deletes it otherwise; a reader never
opens a `.part` file (W14). The mobile file APIs have no flush at all (none in Obsidian 1.15.1's adapter
or its native plugin), so a phone promises a save is *written*, not *durable* (PKF §28.8): a kill does not
lose written data, and power loss on a phone is untested (W15). Segments in a visible folder fire two
Obsidian file events each (the `.part` create and the rename); the plugin filters events for its own
segments, and device-only state fires none (W16).

**Capabilities per volume.** What the engine can promise depends on the file system. A zero-write
open can read existing capability evidence. Defer active volume probes and setup of device state
until an authorized operation needs them. Measured with disk images on macOS, with loop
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
- Two more probes run on open: whether the vault is in a **File Provider domain** (`NSURLIsUbiquitousItemKey`)
  and whether **placeholders** are possible there (the domain, or any `SF_DATALESS` file seen).

**Weak volumes.** On macOS, FAT32 and exFAT have no no-replace rename onto a free name and no hard links,
and no file id can prove a file is the engine's own there: an empty file's id is synthetic and reassigned at
every mount, and a re-created file got the same id in 20 of 20 tests. So a create writes its payload with one
`write()` after `O_EXCL`; **recovery never extends a file in place**; If recovery sees the payload at the destination but cannot establish that the plan created it,
it records the matching bytes and holds dependent changes. Keep both the observation and the staged payload for explicit repair. On Linux they have no-replace rename and take the ordinary path. On both, **no FAT volume
survives a power cut**: `sync(2)` and `syncfs` send no cache flush, and cuts left files that read EIO, SQLite
reporting I/O errors, and on exFAT a record at neither path (W34). The engine never keeps its own state or
`vault.sqlite` on FAT32 or exFAT; a vault there promises *written*, like a phone.

### 4.3 Record stores

The kernel reads files and table rows through a common record interface. A file target has an
observed path and may have an id. A row target is engine-only and carries an id. The row's logical
path is an occupancy key and eventual export path. Obsidian opens file targets.

One commit coordinator resolves storage. It reads the active type's recorded storage placement,
defaulting to files, and the authorized transition state where applicable. The coordinator holds
the writer lease and checks both stores before it admits a create, move, inbox request or
transition. It applies the PKF collision key to both inventories, including folder components.
An occupied destination, unresolved collision or changed inventory is contested. This check keeps
row SQL constraints and the on-disk inventory in the same decision. If both stores contain the same
id outside a transition, keep both and report `duplicate-id`. No second store repairs a collision
by itself.

**Bundles** (PKF §19.1) are one record in the files store. The inventory keys a bundle by its folder; member
notes stay in the navigation inventory but never in the record index. The collision check applies to the folder
name.

A whole-folder write (move, rename, archive, delete) goes through **private custody**, never straight from source to
destination:
1. **Hold** if the bundle is forbidden, competing, nested, pending or unrepresentable (PKF §19.1), if the inventory is
   incomplete (placeholders), or if it contains a symbolic link, a reparse point, a mount or an ignored descendant.
2. **Journal** the plan, then rename the source folder, with no-replace, into this context's custody directory: a
   directory on the **same volume** that no carrier, editor or other process writes (under `.plainkeep/engine/` when
   `.plainkeep/` lies outside every carried folder, otherwise the engine's data directory on that volume). Where no
   such directory exists on the volume, the write is a proposal.
3. **Verify in custody**: the `pkf-tree/1` hash against the plan's precondition, every entry's instance where the host
   can tell, and the physical inventory including dot entries. Nothing else can reach the folder there, so what is
   verified is what will be published.
4. **Publish** with one no-replace directory rename from custody to the destination (`renamex_np` with
   `RENAME_EXCL` on macOS, `renameat2` with `RENAME_NOREPLACE` on Linux, `MoveFileExW` without replace on Windows).
   For a delete, the folder stays in custody and is released under §4.4's cleanup rules, after the plan settles and
   no process holds a descriptor on any of its files.
5. **On a mismatch at step 3**, the folder goes back to the source with no-replace and the plan is contested. If the
   source is occupied by then, the folder stays in custody and an attention item names both.

The journal records each boundary, so recovery knows where the folder is: at the source (nothing happened), in custody
(verify again, then publish or return), or at the destination (done). A carrier sees a delete followed by a create.
Carrier tests (PKF §28.3) must show that the carrier delivers this as a move, or at least without loss, before bundle
moves are enabled on it.

While Obsidian has the vault open, a bundle move is a **proposal** that the person carries out in Obsidian, which then
updates links itself (§4.6). The bridge may do it instead only once the host tests show it can make the step-3 check
at commit through Obsidian's own folder rename. Plainkeep's own link repairs are separate checked steps after the host
writes settle. An edit to one member is an ordinary file edit with that member's byte precondition plus the tree
hash.

Files commit through the write owner (§4.6). Rows commit in one guarded SQLite transaction, with
the row's exact read precondition checked there. Every other SQL connection uses the inbox
(PKF §29).

### 4.4 Plans, custody and runs

Every change, from a person, an agent, the inbox, a module or a transition, is a **plan**: a graph of
steps. Each step carries its target, read precondition and owner (§4.6) and names its dependencies.
A link rewrite names the intended id or a verified explicit target and the occurrences it changes.

**Id steps.** A plan that creates a durable reference (a citation, a saved agent reference, a row linked to a note;
PKF §12.2) to a note without an id includes, before the reference, a step that writes the id into the target
through the write route; the reference step depends on it and runs only after the id step was verified by
re-reading the file. If the id step is refused or proposed, its dependent reference is held. A plainkeep
create that requires an id renders it before the first write. An id namespace that has not been
activated needs the PKF §4 preview before this step can commit.

**The plan state machine.** One journal (`plans.sqlite`) drives every plan through the same states, and
recovery replays it idempotently.
1. **Lock** the writer lease for this context, and **recover** any unfinished plan.
2. **Validate** the plan on its predicted result. Check introduced Files and Typed faults, gates,
   targets, read preconditions and placement. On ordinary creation, report typed relations whose
   resolution changed and offer their repair as a separate action. The create never inserts a body rewrite of
   another note. Existing faults are diagnostics. A stale inbox token is refused with a receipt.
3. **Order.** A plan's row changes commit in **one** SQLite transaction. A file step may be upstream of the
   rows (the rows depend on it) or downstream (it depends on the rows), never both, because that would
   need a row visible while a later file step can still be contested. Such a plan is refused, and the
   caller splits it.
4. **Render and persist payloads before acknowledging.** Every file payload is rendered against the
   *predicted* index (the plan's own moves applied in memory), written aside, hashed and journaled. A
   payload that later fails its hash is contested, never written.
5. **Apply upstream file steps** through the checked write owner (§4.6). The headless route uses custody.
6. **Commit the rows**, the inbox receipt and the **replication outbox** in one SQLite transaction. Rows
   whose file dependency was contested are suspended; the rest commit, and the plan is *partial*.
7. **Apply downstream file steps** through the same owner and exact checks. A stale payload
   cannot publish. An explicitly authorized link rewrite can be recomputed from newly read bytes
   when they establish the same target and affected occurrences. Journal the fresh precondition.
   When the new bytes leave intent uncertain, hold the edit for review. Wait for native inbound
   rewrites to finish before preparing repairs.
8. **Publish the outbox** as log segments named by their outbox range, so publishing twice writes the same
   bytes under the same name; recovery marks rows it finds in published segments.
9. **Post-validate by re-reading.** Every touched file is read again and its actual link occurrences
   parsed: the plan's own occurrences must reach their intended ids, and any new occurrence of a name the
   plan touched (the old and new names of every moved record) must still reach what it reached before. A
   changed occurrence is contested. 0.7 checked the links the plan *meant* to write, and reported `done`
   while `[[alpha]]` on disk reached another record.
10. **Result**: `done`, `partial` (with the suspended and contested steps and their recovery details,
    persisted), or a refusal. A plan with problems is never reported as `done`.

**Custody.** The engine never destroys a file it did not create in the same plan.
- **Replace**: exchange where the volume has it, the displaced file into custody; otherwise rename the old
  file into custody, then the new one into place with no-replace. Taking custody is the compare step: the
  custody file is checked for target, exact byte hash and observable instance. A mismatch restores custody
  only safely and contests the step.
- **Remove**: rename into custody, then check the exact precondition, as above.
- **Move** is **verified**: the source is captured into custody, its target and byte precondition are checked,
  and only then it is placed at the destination with no-replace. Between capture and place the record
  is at neither path; on a weak volume the capture precedes the copy, and recovery puts the source back
  when the copy is unproven. In 0.7 a different record that had taken the source path was moved and the
  plan said `done`.
- **Create**: render the full initial payload, including required id and initial status. Write it aside, then use a no-replace rename or link; on weak volumes as above.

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
after the engine applies a change to a file-encoded record, it keeps that change's base and payload until
an observation shows the payload or a descendant of it. If the next bytes at the path do not contain the
payload's change (a three-way diff against the kept base), the engine records **`overwritten-after-apply`**
with both values, shows it for review, does not re-apply, and reports the plan `partial`, never `done`
(W45, W48).


**Agent runs.** A plan can carry a **run id**. A run records receipts: the steps applied, their bases, the
resulting values and any side effects. Its status is derived from the receipts (*unfinished*, *done*,
*partial*, *refused*, *reverted*, with the number of review items). **Revert** is a plan of its own, with
its own run id, idempotent by the key `revert:<run>`: text is merged three ways line by line (a person's
change that overlaps the run's change is a conflict, kept with a review item), rows field by field, a move
only if the record is still where the run put it and the source path is free, a create only if
unchanged. Custody that a revertible run's receipts refer to is pinned until the run is released. In the
test, reverting a run after a person had edited its results met all 9 expectations, kept every edit, and
left 3 conflicts for review.

**Durability.** A step is durable when its bytes **and its name** are (W30, W31):
- every payload and custody file is fsynced **before** it is renamed: renaming a file whose data was not
  flushed left an empty or zero-filled file after a simulated power cut on ext4, XFS and btrfs, even with
  its directory fsynced;
- every rename, exchange, link or unlink is followed by an fsync of **the directories it touched, the
  source first**, before the journal records the step. ext4 and XFS make an earlier rename durable through
  any later fsync, because their journals are ordered; btrfs does not: without directory syncs,
  acknowledged removes and plans came back after a cut in 28 of 118, 85 of 243 and 60 of 389 crash states,
  and with them in none of 1,056; syncing the destination directory first left a file at both names;
- one full flush per plan, on the journal, then covers the rows; a bulk plan writes every file aside,
  flushes each, renames, then syncs each touched directory once (per-file full flushes cost 27–46 s for
  4,290 files on macOS);
- on macOS `fsync()` does not flush the drive's cache and `F_FULLFSYNC` does, at about 3 ms; on Linux
  `fsync()` is the full flush (a FLUSH and a FUA write, measured). **Whether APFS needs the directory syncs
  is untested; the rule applies there too** (W36).

**Recovery treats unreadable engine files as evidence**, never as fatal: torn custody metadata, payloads
or segments are kept and reported, and only the engine's own temporaries (`*.pkc.json.w`, `*.part`) are
removed (W35). The prototype's recovery crashed on such files under simulated power loss on FAT.

**Tested.** `proto/review4/mutation/`: a kill at every step of 11 plan and volume combinations (586 kill
points), each recovered twice and retried with the same request, no failure; three deliberately injected
bugs caught; the held-descriptor grid, 0 lost. `proto/real/linux/`: 1,173 SIGKILL points on six Linux
file systems, no failure; **power loss**, replayed through a block-level write log at every flush point,
every write and random reorderings of unflushed writes on ext4, XFS and btrfs: 3,946 crash states of
custody steps, mixed plans, segments and backups under the rules above, none failed, fsck clean.

### 4.5 Edits from outside the engine

Opening an ordinary vault can inventory it in memory. Feature activation starts with a read-only
preview. Confirm its current inventory and exact inputs before taking any write step. Create new
paths with no-replace semantics. Publish the manifest after checking the prerequisite files.
The manifest records activation. A partial plan leaves its receipts and recovery evidence (§4.4).

| Who | How it is caught | Outcome |
|---|---|---|
| Obsidian's editor, with a note open | The plugin saves every open view of the file, then runs one `Vault.process` whose precondition is checked inside the callback (§9) | A token mismatch is a refusal with a sibling draft; without saving first, overlapping edits were garbled 30 of 30 times |
| Obsidian reserializing a header | Compare semantic content hash and exact bytes | A byte-only change invalidates a pending byte precondition. Leave the host bytes in place. |
| A rename made in Obsidian | Obsidian's rename event, through the bridge; or, without it, the same `id` at a new path, or for a note without an id the same content hash in one inventory (a suggestion, never an identity) | Obsidian has already rewritten the links (PKF §13.5); the `.base` links it leaves are proposed after its writes have settled (§9) |
| **Typora** (replaces the file on save; overwrites an external change made less than about a second before its save) | Index update from bytes; the applied-change check (§4.4) | An engine change Typora overwrote is an `overwritten-after-apply` review item, never silent |
| **VS Code family** (saves in place; refuses to save over a newer file) | Index update; an empty read is re-read after a settle interval | A conflict the person resolves in the editor; the engine sees the result as an ordinary edit, or `overwritten-after-apply` if *Overwrite* was chosen |
| Finder, vim, other editors | Index update from the file's bytes, **from stable inventories only** (§4.7) | In carrier mode the carrier owns the bytes; a concurrent value becomes a sibling, never an overwrite; a vim save over a plan's payload imports the payload as a candidate and the plan is `partial` |
| A writer holding a file open after custody | The retained file changes | Imported as a candidate value |
| A SQL tool writing a row | The guard refuses it before it runs | The tool writes through `pk_inbox` |
| A tool that changes the schema | Verification against the engine's own Appendix B | Read-only until repair |
| `git checkout`, `reset`, `stash`, `rebase`, `merge`, `sparse-checkout`, `clean` | The context id, then the git hint (§4.7); scans wait while `index.lock` exists | Absences are review items labelled `git-change`; nothing is deleted. `git clean` takes no lock and changes no hint, so its removals are ordinary absences |
| A sync service removing a file | A local absence in a complete inventory (PKF §§28.3, 28.5) | A reference stays unresolved while its header is absent or unavailable. Only explicit intent can delete a managed note. |
| iCloud keeping a conflict as a hidden version | The item's unresolved-conflicts flag on an attribute change (§7) | Offered as a conflict to look at; marked resolved only after the person chose |
| A note appearing (Obsidian, a script, an agent, a sync) | Index update from bytes | Preserve the note as written. Report new conflicts for existing typed relations and offer a repair (PKF §13.2). |

### 4.6 The write owner and the safe write route

A vault context has one owner for plainkeep file commits at a time. Readers can run in any process.
The kernel passes three fields on each mutation.

| Field | Checked at commit |
|---|---|
| Target | Unique id from the current header, or a path explicitly allowed for this operation. Check scope, current binding and destination occupancy. An edit whose rendering depends on path must also verify that path dependency. An id held by replication or an ambiguous link yields a hold. |
| Read precondition | SHA-256 of the exact file bytes used to calculate the edit, plus file instance where the host can tell. The host checks both when available. A create checks a free destination. A row uses its exact store precondition inside the SQLite transaction. |
| Write owner | Bridge for an open Obsidian vault. Engine under its lease when it can establish that no editor host owns the context. Validate the owner for this vault and lease at publish. |

The semantic content hash and revision support indexing and change detection. Commit uses the byte
precondition. A unique old-text match provides no evidence that the same instance or exact base
survived. If available evidence cannot establish the target, bytes or owner, hold the edit as a
proposal.

**Desktop registration.** The editor host registers its local listener by exclusive create while
holding the context lease. Keep the listener in the editor host. Additional cooperating views
register as view hosts. CLI, MCP and scheduler submit to the owner. Bind a request to the current
registration and lease. A refused connection, silence, bridge disabled, stale registration or
workspace file yields a proposal when it leaves ownership uncertain. A heartbeat can guide a
timeout. It does not prove who has the vault open.

**Headless custody.** Under the lease, the engine can publish only with fresh affirmative
evidence that no editor host owns this context. A host release is useful while its scope and
liveness still hold. Recheck before publish. A previous release alone cannot rule out a subsequent
unobserved reopen. A host whose capability cannot establish the absence of an editor makes a
proposal. The native write follows custody (§4.4).

**Obsidian edit.** Save all open views of the note in registered hosts. Use a single host
transaction, with target id or path, exact read bytes and observable instance checked inside the
transform before returning the replacement. After saving, compare each open editor to the
checked disk text. If view bytes or identity changed, or if the host cannot establish editor
safety, keep the typing and hold the edit. The
bridge uses narrow header edits. It leaves the other bytes untouched. Core §9 records what was
measured for this route.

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
- it **proposes** every edit of an existing note: a `propose` operation (PKF §28.2) with the target id, the exact byte
  hash it read, the plan, the actor and the token it acted under (§11.3). A target without an id, or whose id is
  contested, becomes a proposal that asks the person to choose the target; it is never applied unattended.

**One applying member.** Exactly one member, normally the person's main computer, has `applies_proposals: true`
(PKF §28.2). Only it applies proposals, and only through its own write owner with a fresh R51 check: the current
target, the exact bytes now on disk, and the owner. Then:
- **the person accepts every carried proposal** on that member. An actor name in a proposal is attribution (PKF
  §14.1), so it cannot select a grant; a proposal carries a grant identifier only for audit. Automatic apply of
  carried proposals waits for authenticated members (§15). The node's own records need no proposal (above);
- an acceptance re-runs the fresh check;
- a byte mismatch is `stale` and is never rebased silently. A mismatch cannot tell whether this copy is ahead or
  behind, so the proposal is shown with both hashes. A rebased plan the person accepts is a new proposal with a new
  uid; `stale` is final for the old one;
- `held` is not final: the proposal returns to the queue when its reason clears (bytes arrive, a contest resolves);
- before mutating, the member journals "applying <uid>" with the plan (§4.4). Recovery finds that entry and either
  completes the plan or records the outcome it reached. The member journals the `outcome` operation before
  acknowledging and replicates it. A retry, a restart or a second delivery returns the recorded outcome. These
  receipts are durable state: §8's backup captures them, and a restored member rejoins as new (PKF §28.1) and asks for
  outcomes before it applies anything;
- the role moves only by the handoff of PKF §28.2. A lost applying member is retired, and its proposals with unknown
  outcomes are reconciled by the person against the files.

Proposals travel only over a carrier whose feature-log delivery has been verified (PKF §28.3). Until then the node
keeps them as **drafts** that the person reads and accepts through the node (§11.3), and nothing crosses copies on
its own.

**Receipts.** Every submission carries a deadline and an idempotency id. If the deadline passes before commit,
return `expired`. Journal the result before acknowledging it. The same request returns its recorded
outcome on retry. Refuse reuse of the same id for a different request. A failed precondition or an uncertain commit owner is
a visible result. Include the target, observed check and proposal or recovery path in the
receipt. Include the request id, owner and lease, checked precondition, target and store. An
applied receipt includes the new byte hash. A contested or proposed result includes the observation
that blocked the commit.

### 4.7 Index

- A projection in the context's `index.sqlite`: notes, links with both results (`navigate`, with the candidates
  where it is host-dependent, and `target`), bindings, ids, properties, collision keys, full-text rows and the
  **chunk index**. It can always be rebuilt. Bindings are diagnostic history. A rebuild never
  removes a current bare-name ambiguity or authorizes an action by old path.
- **Staying correct.** Watcher events feed a durable dirty-path queue with a commit cursor. After a gap
  (an overflow, a context change, a restart without a resume token) a full inventory runs; it compares
  `(size, mtime_ns, ctime_ns, inode)` and hashes on any difference: in the test, 100 of 1,000 edits made
  during a gap kept their size and modification time and were caught only by `ctime`. After catch-up, the
  index must equal a rebuild.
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
  size and inode match the index it keeps its last hash as repair evidence; otherwise mark it changed-unavailable. An unavailable
  file supplies no current target evidence.
  Eviction and download change ctime, so a dataless transition alone never schedules a hash. Reading an
  unavailable file is an explicit per-file request (about 1 s each, measured), made only when an
  operation needs its bytes; the engine sets the policy on for that read, never to its default, which
  also refused reads in the test. Under 0.8's "hash on any difference", every evicted file would have
  been downloaded.
- **Scratch files and empty reads.** Editor scratch names (`*.md.sb-*`, `*~.md`, `.*.md.swp`) are never
  indexed as notes; an empty or missing file is re-read after a settle interval before any decision
  (PKF §15, W47).
- **Opening is not editing.** Opening a file in Typora adds `com.apple.lastuseddate#PS`, which changes
  ctime but not bytes; the re-hash finds no change (W50).

- **Freshness** is a watermark: `snapshot(scope, min_freshness)` returns only after an inventory of the
  scope newer than the request; plans carry the snapshot token. At commit, recheck target, exact bytes, owner and dependent occupancy.
  A snapshot watermark cannot authorize a mutation by itself.
- **Chunks** (one per section, plus text before the first heading; keyed by target id, revision and
  sequence; UTF-8 byte offsets into the canonical body; the section's selector; a token estimate) serve
  `context()` for agents (§11.1).
- **Measured at 100,000 records** (70,000 files and 30,000 rows, Python, so upper bounds; a cold disk
  cache could not be produced without administrator rights):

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
`act(item, action)` in the editor API (§11.1), the plugin's attention view and the CLI's `review`. Each item has a
**class**, a subject (notes, paths, ids, a plan or a run), the evidence, the actions it allows and a **default action**.
**An ordinary note raises nothing**: no item exists for a new note, a renamed note, a missing note nobody references, a
non-portable name or a same-name pair; those are diagnostics, shown on request (PKF §13.1).

| Class | Raised by | Default |
|---|---|---|
| `id` | `id-contested` for an observed duplicate, `id-reappeared`, `id-left-note`, `id-competing` (PKF §12.3) | None: references stay held until a person chooses; the resolution travels in the log |
| `missing` | A durable or typed target is missing in a complete local inventory (PKF §§28.3, 28.5) | After 30 days unanswered the item closes and logs nothing; the reference stays `missing` |
| `conflict` | Managed-mode siblings (PKF §28.7), carrier conflict files that hold an id, iCloud hidden versions with a competing id, `overwritten-after-apply` (§4.4) | After 30 days unanswered the item closes and logs nothing; no default logs a `resolve` |
| `link` | `became-ambiguous`, `retargeted` or `id-path-mismatch` (PKF §§9.4, 23.1). `.base` links a rename left behind | The path-form repair, as a proposal |
| `fault` | Typed faults a plan did not introduce but the person asked to see; `changed-after-<status>`, `append-only-changed`, `duplicate-<key>`; `header-in-body` | A repair preview where one exists |
| `plan` | Partial and contested plans, expired submissions, proposals (the bridge silent, Obsidian open without it, link updates off; §4.6, §9) | None |
| `retention` | Custody past its policy, unverified releases (§4.4) | None |

Queue timing is engine policy. It can coalesce notices while the identity remains held. It cannot
resolve an id, remove a file or record a tombstone. Modules raise these items through the kernel.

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
- **Data leaves the machine only through a grant checked at dispatch** (§6.2), and only what the
  **egress policy** allows. The policy belongs to the engine, not the format (PKF §14.2): rules a person
  sets, kept with the grants, that withhold records by any property, type, area link or path (for
  example everything linked to `health`, or tagged `private`). **An area rule follows `projects` links
  transitively**: a project that names `health` as its area, and its tasks, are withheld with it (PKF §26).
  A withheld record is never sent to a provider marked remote, and neither is anything derived from it.
  **Every consumer is a destination**: an MCP client is registered as local or remote, and what reaches a
  remote one (a hosted model behind a local MCP socket) passes the same policy.

## 6. Modules

### 6.1 What a module can do

- read through the kernel;
- subscribe to events;
- answer queries;
- propose or apply plans through the commit protocol;
- run jobs;
- contribute validators for a convention;
- contribute part readers (link and text extraction for a file format);
- keep device state in `.plainkeep/engine/<context>/<module>/`, and state every copy needs as records
  of the module's own types, or as operations in the log. **Nothing else goes under `plainkeep/`**
  (PKF §3.1);
- use providers.

A module never writes files or rows itself. Every record it writes carries `generated_by` and
`derived_from`, written by the kernel from what the module actually read (PKF §14.1).

### 6.2 Manifest and grants

```yaml
name: semantic-search
version: 0.1.0
kernel_api: ">=1,<2"
implements_features: []
reads: [note, source]                  # types; "*" needs explicit approval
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

**Types are proposed, not applied.** A module or agent that adds or changes a contract in `types/` does
so as a proposal: a plan whose preview shows the contract, the result of `check_type` (§11.1) and every
record the change would move. A person applies it, unless that person granted the module `apply` on
`types/`. A change that moves records is a path plan (PKF §21), previewed, whoever makes it. A person editing
`types/` by hand is an outside edit (§4.5): the contract is checked, and used only if it passes.

**Scoped apply.** A person may grant a module or an agent `apply` for one scope instead of proposing: the
records a hub links (an LLM wiki's index, PKF §23.3), one type's records, or one project's records. Everything
outside the scope stays a proposal.

**Requests sync; grants do not.** `plainkeep/modules/<name>.md` is a request every copy sees; it grants
nothing (PKF §14.3). An effective grant lives in the context's `grants.sqlite`, is made by a local person
(or, later, a signed team policy), and is bound to the module artifact's SHA-256, the capability, and the
provider's local configuration digest (endpoint, model, whether it is remote).

**Checked when the call runs.** A provider call is checked at dispatch, not when its job was queued. A
grant's epoch is the number of matching revocations this device has applied. **Every revocation the
device has seen, and how far it had read each member's log, is remembered outside the vault**, so
restoring an old log together with an old grant database cannot bring a revoked grant back (in 0.7 it did
in 7 of 250 random restore sequences), and a rewound log is detected. A revocation made on another member
takes effect when it arrives; a vault may opt in to a lease that requires a recent heartbeat from every
active member before any remote call.

**Remote-capable instances get only what the egress policy allows.** A module instance that can send
data to a remote provider receives only policy-allowed data on every input path: record reads, query results, job arguments and
progress, and local-provider results are filtered before they reach it. 0.7 offered "fresh instances" for
modules that read private data; one leaked private text through its job progress and another through its
queries. A module that needs withheld data runs local-only.

**Provenance** is assigned by the kernel to everything a module writes: records, state, caches,
attachments, logs and provider requests. The egress policy follows it to every exit: anything derived
from a withheld record is withheld too, exports and publishing included (PKF §32).

### 6.3 Jobs

Long work (embedding a thousand notes, transcribing an hour of audio, an agent loop) runs as jobs:
- **bounded**: a budget of time, calls and tokens;
- **cancellable**, and cancellation reports whether the work ran, did not run, or is unknown;
- **resumable**: progress lives in module state;
- **one owner** per job.

**Side effects have receipts.** Before a provider call with an effect, the job writes a durable *pending*
receipt; after it, the result. A crash between the two leaves `unknown`, never a silent retry: the job
retries only when the provider offers a deduplication key, and otherwise asks. A provider timeout is
`unknown`, not failed. In 0.7 a call that succeeded just before the worker died was made again; now a
kill at any point of the 30-case grid gives at most one effect.

**Schedules** name a timezone and say what happens across daylight-saving changes and missed runs: a
daily slot that does not exist on the spring change day runs at the next valid time, an hourly schedule
has 23 or 25 slots on change days, and missed runs are either collapsed into one or skipped, as the
workflow declares. Tested for Europe/Budapest.

An agent loop's writes are plans, applied only through the plan state machine under the module's
`writes` grant (propose by default), grouped in a run (§4.4).

### 6.4 State

| Class | Meaning | Example | Losing it costs |
|---|---|---|---|
| Rebuildable | Derived from the vault | Index, vectors, thumbnails | Time |
| Durable | Information the vault does not hold | The plan journal, run receipts, sync state, the scheduler's last runs, connector cursors | See the module's own entry; each must name its fallback |

Durable state lives in SQLite with synchronous writes. Related updates (appending a queue item and
recording a run) are one transaction. It SHOULD be backed up.

### 6.5 Sandboxing third-party modules

**Optional, for third parties only.** First-party modules are compiled in as features and run under grants
(§6.2); nothing an ordinary vault uses needs the sandbox. Third-party modules run as WebAssembly components
(WIT interface) under wasmtime. The prototype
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

So per-record module hooks during indexing are affordable.

First-party modules compile into the engine as optional features, under the same grants.

### 6.6 First-party modules

| Module | Purpose | Providers | Writes | State |
|---|---|---|---|---|
| types | Type activation, validation, templates and protection checks (PKF Part II) | none | through a checked plan | kernel receipts for freeze evidence |
| knowledge | The `knowledge` convention: operations (extend, confirm, supersede, link, add to a hub), claims and their gates, citations and drift, freshness, the LLM-wiki recipe (PKF §23.3), themes | none (semantic gate when semantic-search is on) | propose or apply | rebuildable |
| evidence | The `evidence` convention: reviews and their projections, corrections, redactions, purge (PKF §24) | none | propose | rebuildable |
| media | The `media` convention: seals, captured files, derived data with provenance and the re-extraction rule (PKF §25), previews, part readers (tldraw, Excalidraw JSON, SQLite schema, EPUB, STL) | extractor | propose | rebuildable |
| capture | Turns a bundle from a share sheet or extension (URL, HTML, selection, files) into a source record with twins | extractor | apply (new records only) | none |
| action | The `action` convention: recurrence, periods, due and overdue (PKF §26) | none | apply | none |
| journal | One line per run in the day's entry (PKF §26); optional. On the node, lines go to the node's own log note, or to the day's entry as a proposal (§4.6) | none | apply (the day's entry on the applying member; the node's own log note on the node) | none |
| full-text-search | Ranked search over both stores, part text included, with property facets | none | no | rebuildable |
| semantic-search | Vector search blended with full text, including images | embedding | no | rebuildable |
| ai-assist | Distil, triage, describe, summarise | language model | propose | none |
| schedule | Due workflows and the agent queue | none | propose | durable |
| sync | The `replication` capability across copies (§7) | remote | apply | durable |
| bridge | Keeps an external database in step (Postgres for a server or other apps) | remote | apply when both ways | durable |
| interop | Host profiles (PKF §27.1): mirrors of contracts into a host's own settings (Tolaria type notes in `plainkeep/mirrors/tolaria/`, Obsidian `.base` views from a type's `display`); projections of bundles into tool folders (`.claude/skills/`, Codex); import and export: JSONL, zip bundles, and Craft, Notion and Anytype conversions with a receipt | format, extractor | propose mirrors and projections; apply on import | durable (last generated bytes) |

**Lifecycle.** Compute the display default from the current type contract. Run an effect only
from explicit valid status. Check transitions against the stored prior state. Preserve freeze
evidence in checked receipts across an index rebuild. A backward status step carries that evidence
forward. An explicit unfreeze is a checked plan that names the record and protection it releases.
When an imported record lacks the evidence needed to validate a protected edit, hold it and ask.
Keep external bytes and report a violation when the prior protected value is known. The action
module creates one successor for each checked task-note completion, keyed by the completion receipt.
The Tasks plugin owns repeating checkboxes.

**Mirrors and projections are derived.**
- A mirror is keyed by the contract `name`, never by its label, and written only under `plainkeep/mirrors/<host>/`
  or, for a generated `.base`, to a path the person chose in a checked preview. It is created with no-replace.
- The module keeps the bytes it last generated for each mirror. It regenerates a mirror only while the file still
  has those bytes; otherwise it shows the person's edit as a diff and, where the host field maps to a contract key,
  as a proposed contract change. `generated_by` in a file never authorizes replacing it.
- A mirror for a profile whose rows are documented but not measured (PKF §27.2) is preview-only.
- A projection outside the vault is a **copy** by default, made through a checked preview of its destination and
  checked against the layout the tool accepts. A symbolic link is offered only on request, with the warning that a
  tool writing through it edits the vault. A projection that drifted is reported, never merged back.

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
- create records with deterministic ids from their `external_ids` (PKF §12.4), so re-running, or two
  offline devices importing the same item, never duplicates;
- keep cursors as durable state;
- write through plans;
- never transmit (outbound actions produce drafts).

## 7. The sync module

PKF §28 defines the replicated state and merge rules. The sync module moves and verifies it.

**Carrier mode.** The module reads carrier Markdown and logs only rows and feature state. Peers
check delivered segment and checkpoint hashes, wait for gaps, and apply each operation uid once.
The support check for feature-log delivery starts with an empty peer. Compare the rebuilt row and
feature state with the expected operation coverage. Record the carrier and the settings used. A
visible directory, upload indicator, or log publication on the author cannot pass that check.

**Identity and attention.** A readable header supplies identity. A duplicate observed in readable headers or reported by a verified hold fences affected action
targets immediately. Keep the contest if one
copy disappears. Scan counts can delay a notification but do not release its hold. Assigning
writers retain receipts so they can report a lost id after sync. Similarity, previous bindings
and iCloud's hidden versions are repair evidence. A placeholder stays unavailable. Use current
header evidence at the write boundary. PKF §12.3 defines the one surviving unobserved-copy case.

**Resolution.** A checked repair binds the id and observed exact bytes to each candidate. Emit
the resolution only for the checked header outcomes. A peer keeps a hold until it has both the
accepted operation and verified matching headers, in either order. Handle a changed candidate
or reused path by holding the resolution. Receiving a resolution never replays a Markdown edit.
A saved reference known to name a split candidate stays held until a person repairs that
reference. An explicit delete confirmation of an id records intent and can hold an apparent
reappearance. It never removes a carrier file on a peer.

**Managed mode.** Require explicit admission and a verified id before carrying a record.
An id assignment or a feature activation is not admission. Use the existing causal log and
content-addressed file bytes. Only explicit deletion may create a tombstone. An admitted note's moves may use the `former` chain in PKF §28.9.

**Transport and custody.** Exchange segments over SSH, a plainkeep server, or a verified carrier
under the relevant mode. Fence forks. Repair segments by requesting verified copies from peers.
Pruning, custody, membership, and epoch checks follow PKF §§28, 30 and Appendix C. A phone
never counts as a checkpoint custodian.

**Git.** Bind branch context to `branch.<name>.plainkeepContext`. Wait while `index.lock`
exists. Before checkout or a pull that changes the tree, check the index, source tree and
destination tree for collisions (PKF §8.2). A source case collision deleted the other branch's
note in the earlier APFS experiment. A path missing after a Git operation is a local observation.

**History on the node.** With a carrier other than Git, the node keeps the vault's history (PKF §32.2). The `sync`
module:
- commits from a **pinned capture** (§8's pin, capture and verify steps), building the Git tree from verified
  captures with a temporary index outside the carried folder, never by staging the live folder;
- commits observed carrier changes first, without a run trailer, then each finished run's receipt-matched changes
  with `Plainkeep-Run` and `Plainkeep-Actor` trailers;
- keeps unavailable files at their previous version and lists them in the message;
- commits at most every few minutes and at the end of each agent run, and never while a plan is partial;
- never checks out into the carried folder: a restore is a plan through the write route.

Pushing history is a transmission. The person configures and approves the remote once. Before each push the module
checks every commit and blob the remote would receive, including earlier versions and log payloads, against the
egress policy (§5), and refuses the push with the path and commit if any is withheld. History is not a backup (§8):
the backup also captures the log frontier, the applying member's receipts and recoverable device state.

**Earlier measurements.** The six carrier models in `proto/review6/carrier/` had zero scan
writes or automatic id rewrites in 4,200 histories. A byte-identical path replacement passed
the old hash-only precondition in 12 of 12 cases. On 300 adversarial histories the four-scan
policy let 23 references follow a copy. Holding immediately reduced that count to 5, all in
the unobserved-copy class, and increased attention items by 420. These are simulation counts.
See [Page 27](../pages/27-review-response.md) for the round-seven tests and live carrier work.

## 8. Tables, transitions and backups

**Tables** follow PKF §29 and PKF Appendix B. The engine verifies the schema against its own copy of
that appendix on open (before registering `write_through_pk_inbox` as an innocuous function) and whenever
`schema_version` moves during a write; repair builds a fresh database and raises the epoch. The inbox is
drained as plans under the local intake policy (off by default); results go to the same row and to
`pk_status`. Measured: 6 reproduced 0.7 failures, then 24 inbox vectors with no wrong result, revision
and id vectors identical in Python and Node, all tampering cases refused at open, and `SQLITE_INNOCUOUS`
working in Rust with `trusted_schema` off. The database lives outside any folder a sync service replicates
(PKF §3.2) and uses WAL. Query every generated tables/2 view in conformance. The coordinator
checks row and file occupancy before writes (§4.3). An engine-only row target is distinct
from an Obsidian link.

**Moves are plans**, not transitions, and in carrier mode they are the carrier's (PKF §28.9 in managed mode).
Measured for managed mode (`proto/review5/sync/`): 0.9's rules applied to plain moves left 15 silent duplicate
ids for 5 late edits; with the `former` chain, 200 random histories had 0 violations and 0 silent duplicates.

**Transitions** (files ↔ rows, format upgrades) follow PKF §30: one lineage per vault, admission by promises read back from each member's
log, the tie rule (admitted first, then the lower id), a successor (the lowest-named cohort member) after a
retirement ceremony, activation by recomputing the target state from the operations up to the frontier,
so live transitions run in managed mode only. In carrier mode the engine converts: exclusive cutover,
then export and verify, then the new projection. Measured (`proto/review4/transitions/`): 1,000 random
histories, 333 abort-heavy ones and 480 with crashes at all 12 phases had 0 violations, where 0.7's rules
broke 154 of 300; the cutover-first conversion converted 45 of 45 under a steady writer with nothing lost.

**Backups** follow PKF §32.1: a pin after catch-up, captures verified against the pinned index hash,
content-addressed retries, a loud failure after a bounded number of retries, and a new member identity on
restore. Measured: 240 backups under adversarial writers gave 209 consistent restores, 31 loud failures
and 0 silent inconsistencies, against 27 silent ones in 120 under 0.7's signature check. `clonefile` is
no faster than a copy for notes (1.03 s against 1.00 s for 10,000) and 27 times faster for large files. **A finished backup is published like a segment** (W33): every captured file and directory
fsynced, the attempt folder renamed to its final name, the parent fsynced; without the flushes, a returned
backup was missing after a simulated power cut in 27 of 272 states, once present under its final name
without verifying; with them, in none of 861. A restore verifies the manifest before trusting a backup.

## 9. The Obsidian host and plugin

**The plugin is a bridge.** It hooks nothing, renames nothing and post-processes nothing: Obsidian names, creates,
renames and links notes as it always does, and plainkeep observes the results. The plugin does three things:
1. **it is the write owner** (§4.6): every change the engine, an agent or the scheduler wants is applied through
   the safe write route, or becomes a proposal;
2. **it shows what only the engine knows**: the attention queue, diagnostics (*Check vault*: non-portable names,
   collisions, same-name pairs, contested ids, broken typed relations, `.base` links a rename left behind), and
   table records, which Obsidian's core cannot show;
3. **it offers commands**: *New record* (type and title; the type's template, folder, name and id rule), *Check
   vault*, *Activate features*, and the engine's actions on the current note (cite, retype, run a module).

The plugin tests each combination of app version, installer version and platform before it
enables the corresponding host write. Browsing, validation and export still work outside those
combinations. Earlier fixtures exercised Obsidian 1.14.4 and 1.15.1 on macOS with installer 1.14.4.
The iPhone 1.15.1 fixture measured segment publication. See Page 27 for round-seven evidence.

| Situation | Rule | Evidence |
|---|---|---|
| A note is open, possibly with unsaved text, or in a second pane | The safe write route (§4.6): save every open view, then check target, exact bytes and available instance inside a single host transaction. A changed exact base is a refusal or proposal with the draft. The native engine never writes an open note directly | Obsidian's plain route moved unsaved typing into another paragraph 10 of 10; the r11 route refused 20 overlapping edits and applied 20 other edits with the old precondition on 1.15.1; 0.9: 30 of 30 garbled, 40 of 40 refused, 40 of 40 applied (1.14) |
| A new note (Cmd+N, a click on a link to a page not yet written, the quick switcher, a template, a daily note) | **Nothing.** It is a note, named and placed by Obsidian (PKF §13.2). The plugin never intercepts a click and never renames | `proto/review6/bridge/`: `Kitchen plan.md` created by the click and left as is; 0.10's link-click hook (10 of 10) and arrival rule are gone |
| A rename made in Obsidian | Obsidian owns the inbound writes with *Automatically update internal links* on. The plugin observes and waits until the new path appears in `resolvedLinks` and no file has been written for 600 ms (Canvas saves about 500 ms after a rename), then proposes repairs for references Obsidian leaves, including `.base` files | 12 of 12 renames; every `.base` left behind |
| A rename plainkeep makes (a command, an agent) | With link updates on, through `FileManager.renameFile`, so the result is Obsidian's own (PKF §13.5), then the same verification. With link updates off, Obsidian would stop at its *Update links?* dialog and queue every later rename behind it, so the rename is a **proposal** | `renameFile` updated every link form in 4–19 ms; with updates off it did not return while the dialog waited (4+ minutes) (`proto/review5/obsidian-linkfirst/`) |
| Properties, Bases cells, Linter, Templater, DataviewJS, another sync plugin rewrite a file | External writers. A same-hash header can have different bytes. Keep those bytes and invalidate any earlier byte precondition. A removed or duplicated `id`, a coerced value, a moved anchor or a changed sealed section keeps the incoming bytes and raises a diagnostic naming the writer's rule; **an id changed under a known note** (a Templater template carrying an id) becomes `id-contested` and a proposal to restore it. DataviewJS and Templater scripts are host code outside the module sandbox (W5, W7) | Properties and Bases changed only the edited value, 7 of 7; Templater replaced an id and was caught; Dataview wrote nothing |
| Canvas, Excalidraw, Bases | Canvas is a whole-document value: **opening one rewrites its bytes**, moving a node reorders it, unknown keys survive. An Excalidraw rename is complete when the scene reopens with the new link. Bases evaluated in the portable subset only, other views left native (W8) | Excalidraw 5 of 5 |
| The phone suspends | `visibilitychange: hidden` (it fires after blur; `pagehide` and `freeze` never fire on iOS) starts the checkpoint at once; the save status shown is the awaited one; unsaved drafts are shown explicitly (W17) | An 8 MB segment was done 199 ms after hidden |
| The plugin is disabled, re-enabled, uninstalled; Obsidian updates | On unload, listeners, intervals, workers, commands and explorer styling are removed. **Proposals, drafts and recovery state live outside the plugin folder**, in device state (W9). A new Obsidian version is untrusted until the capability tests pass. While the plugin is off and Obsidian is open or ownership is uncertain, writes become proposals (§4.6) | Five earlier lifecycle cycles. Round seven disabled a loaded bridge in the isolated app. The stale listener refused and the file's SHA-256 stayed unchanged. |
| `plainkeep/` is hidden | A reversible, CSS-only preference with a reveal command; Excluded files only with consent: search and the graph drop the folder, the switcher demotes it, link suggestions and resolution are unchanged (W10) | Verified both ways |
| Settings | The plugin recommends *Automatically update internal links: on*, wikilinks and shortest links, and the Templates and Daily notes configuration (PKF §27); it changes none without consent, and shows which differ | — |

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
remaining host tests.

**New record and Obsidian's own templates.** A person can make a typed record with Obsidian alone: name a note, run
*Insert template*, or open today's daily note; ordinary core Templates set only `type` and the journal `kind` when applicable. Inserting a template
uses Obsidian’s merge behavior (PKF §18). *New record* adds what Obsidian
cannot: the type's folder, its `name_format`, a portable free name and an initial payload with the status of PKF §16's creation order and any required id.

**Table records**, invisible to Obsidian's core, get record, grid, table and board views, search and a switcher
covering both encodings, and a backlinks panel from the engine's graph. Rows are edited only in the plugin's own
editor view.

**On a phone**: rows are read from an in-memory SQLite built from checkpoint chunks applied row by row plus every
retained operation outside their coverage. **The image has a row budget**, checked before it is built: about
2.5–3.5 KB per row with FTS5 (about 100 MB for 30,000 rows), 35 MB without; above the budget the phone searches
without FTS5 (W18). SQLite with FTS5 loads on the phone from a copy shipped with the plugin (W19). Edits become log
segments written aside (§4.2); a save is shown as *written*, *received* or *checkpointed*, never *durable*; plans
with dependent steps become proposals for a desktop; nothing relies on IndexedDB or OPFS surviving.

Human input methods during a host transaction, other sync plugins as competing writers,
Windows and Linux desktops, Android, and the phone bridge remain acceptance tests. The owner phone
script is recorded on [Page 27](../pages/27-review-response.md).

## 10. Cross-cutting engineering

| Concern | Decision |
|---|---|
| Configuration | Shared, in `plainkeep/` (only once a feature is enabled): the manifest, contracts, module requests, members and transitions. Device-only: grants, providers, credential references, and the revocation memory, which lives outside the vault |
| Persistence | Device state (PKF §3.2): in `<git-dir>/plainkeep/` in a git checkout; inside the vault only where every carrier excludes it; otherwise under Application Support on the vault's volume, keyed by vault id, context id and local key; never on FAT32 or exFAT. Whether a folder is replicated is asked of the system |
| Errors | A **refusal** (a rule was broken), a **failure** (something broke), and **contested** or **partial** outcomes (kept and reported) are never mixed |
| Observability | Vault changes go to the journal, one human line per agent run. Machine detail goes to device-local JSONL run logs with rotation, which withhold private text when they are written (0 of 112 private texts reached disk in the test) |
| Security | Requests in the vault, grants on each device checked at dispatch, public-only remote instances, kernel-assigned provenance, publish from a pinned snapshot, credentials outside the vault |
| Testing | The Files conformance kit and differential corpora; crash tests on four file systems; operation-log, transition and backup histories; the Obsidian oracle; sandbox fixtures; the extraction suite |

## 11. Hosts

| Host | Supplies | Notes |
|---|---|---|
| CLI | Native store with custody, watcher and queue, `flock`, rusqlite with innocuous functions, holder evidence | Every module available |
| Own app (Tauri) | The same, in the backend | One engine; windows are views |
| Obsidian plugin | `Vault.process`, Obsidian's events; the native engine as a child process on desktop | Mobile: read-only in-memory SQLite; writes are log segments |
| **Web app** | SQLite WebAssembly (the official build, 3.54.1 or later, FTS5 included) on OPFS: the `opfs-sahpool` VFS needs no cross-origin isolation but lets one tab own the database (0.34 ms per small commit in Safari 27.2); the `opfs` VFS needs COOP same-origin and COEP require-corp (7 ms per commit). The host asks `navigator.storage.persist()` and shows the answer | Safari 27.2 answered false, so OPFS is best-effort storage there and never the only copy. Direct folder writes need `showDirectoryPicker`, in Chromium-based browsers only; Safari can import a folder read-only through `<input webkitdirectory>`, and export (W51) |
| **Node** | The CLI host on an always-on machine (Mac mini, VPS) holding a full copy of the vault: watcher, scheduler, history (§7), backups (§8) and the remote surface (§11.3) | A member of kind `server` (PKF §28.1). Owns no person's editor: it writes its own records and proposes every other edit (§4.6) |
| MCP server | Through the CLI or a binding; submits plans to the write owner when one is registered (§4.6). Local over stdio; on a node, over HTTP behind tokens (§11.3) | Search, context, navigate and target, create, retype, rename, reference, plan, validate, check, attention, runs, types (list, check, install, propose) |
| Agent with nothing installed | — | Writes plan JSON, or a `pk_inbox` row |
| Scheduler | — | Calls the CLI's due-workflow command |

### 11.1 The editor API

| Call | Meaning |
|---|---|
| `snapshot(scope?, min_freshness?)` | A consistent read view with its token and watermark; with `min_freshness`, it waits for an inventory of the scope newer than the request (§4.7). During a partial plan it shows only the committed steps, and the plan's state |
| `navigate(link, from)` | What Obsidian opens for this link (PKF §9.2): a path, or for a tie the candidates in Obsidian's ranking (its choice among them changes per launch) |
| `target(link, from)` | What plainkeep may act on (PKF §9.3): a verified file target, `ambiguous` with candidates, or `missing` with a reason. Engine id lookup can also return a distinct row target. Every write an agent derives from a link goes through `target`, never `navigate` |
| `query(filter, page)` | Notes and rows, paginated by a cursor bound to its snapshot |
| `context(scope, token_budget)` | Chunks (§4.7) for an agent: sections with their selectors, paths, ids where present and token estimates |
| `subscribe(since)` | A resumable stream, ordered per note, with a `gap` event and a handoff from a snapshot |
| `create(type?, title, body?, fields?)` | PKF §13.2: the type's folder, template and `name_format`, a portable free name (PKF §8.3), the status of PKF §16's creation order and any required id in the initial bytes. Without a type, a plain note where the person's settings put new notes |
| `reference(path)` | A durable reference to a note: its id, or a plan that first gives it one through the write route, verified (PKF §12.2). Agents call it before saving a reference they will use later |
| `rename(path, name)`, `move(path, folder)` | PKF §13.5: through the bridge when Obsidian is open (Obsidian's own rename and link update), a proposal when its link updates are off, a verified headless rewrite otherwise |
| `retype(path, type, kind?, status?)` | PKF §13.4: one edit; nothing moves; held for a record with an active freeze (PKF §20) |
| `check(scope?)` | Diagnostics on request (PKF §13.1): non-portable names, collisions, same-name pairs, contested ids, unreadable headers, broken typed relations, links a rename left behind |
| `activate(features, preview_token?)` | PKF §4. Preview new interpretations, configuration roles, collisions and writes. Apply only the approved activation with current inputs. |
| `attention(filter?)`, `act(item, action)` | The queue (§4.8): items with their class, evidence, actions and default |
| `library()`, `install(type)` | The catalogue's types and packs, and installing one: its contract into `plainkeep/types/` and its template into the templates folder (PKF §22); an upstream change as a diff |
| `preview(plan)` | The effect of a plan before it runs, including which steps could be contested and the rendered payloads |
| `commit(plan, run?)` | Applies a plan; returns `done`, `partial` (persisted, with recovery details), `proposed` (the write route could not apply it) or a refusal |
| `status(operation)` | The persistent outcome of an operation: applied, proposed, refused or unknown (the inbox's `pk_status` is the same lookup for SQL tools) |
| `runs()`, `revert(run)` | Agent runs with their derived status; revert as a compensating plan |
| `conflicts(path or id)`, `resolve_conflict(…, value, seen)` | Siblings (managed mode), carrier conflict files and contested ids, and the explicit resolution |
| `capabilities()` | What this host and volume can promise, including whether Obsidian is open and the bridge answers |
| `types()` | Every contract in the vault, with its `## Meaning`, `## Not this`, its template's path and the number of records it has: what an agent reads before choosing a type or proposing one |
| `mirror(profile, preview_token?)` | Preview, then apply, a host profile's mirrors (§6.6): which host files it would create or change, and which mirror edits differ from the contracts |
| `check_type(contract)` | The PKF §21 checks for a new or changed contract: errors (a unique name, shared property datatypes, the template exists, has `type` and no `id`, `name_format` placeholders, behaviour keys) and warnings (absent types and neighbours, near-duplicates), and for a change, the records it would leave invalid |

- **Tokens** bind the target and its read precondition to the store, placement and epoch. A file token carries
  the exact byte hash and observable instance. Plans also carry the owner and their dependent checks.
- **Idempotency keys** are scoped to a principal and an operation; across devices, deterministic ids prevent
  duplicate creates of journal entries and imported objects.
- A job has one owner. A caller timeout leaves its current state unknown. Cancellation reports the recorded outcome.

### 11.2 Topologies

A person picks one. Each states how files move, where history and backups live, and how agents reach the vault.
The format is the same in all of them; moving from one to another is a change of hosts, not of the vault.

| Topology | Copies | Files move by | History | Backup | Agents reach it by |
|---|---|---|---|---|---|
| **Solo** | one computer | — | optional local Git (PKF §32.2, or Git as the only copy) | §8 to a local disk | the local CLI and MCP |
| **Personal** | computer + phone | iCloud or Obsidian Sync | none, or a node later | §8 on the computer | the local CLI and MCP on the computer |
| **Personal + node** (recommended once qualified, below) | computer + phone + an always-on node | iCloud, Obsidian Sync or Syncthing, with the node as one more copy | Git on the node, pushed to a private remote the person approved | §8 on the node, to a second disk or remote | remote MCP and CLI on the node (§11.3); local tools on the computer |
| **Git** | computers that all clone | Git (the node is the hub remote) | the same repository | §8 on the node | as above |
| **Managed** | several people or many devices | plainkeep managed mode (PKF §28.4) | Git on the node | §8 on the node | as above |

**What the node does.** It runs the scheduler and the agent jobs, keeps the index warm, commits history, runs
backups, and serves the remote surface. It is a member of kind `server`, never a checkpoint custodian by default,
and is retired like any member.

| Job | Owner |
|---|---|
| Applying proposals to the person's notes, Obsidian writes | the applying member (the computer), through its bridge (§4.6) |
| Scheduled workflows, agent runs, connectors | the node |
| History commits and pushes, backups | the node |
| Phone edits | Obsidian on the phone, over the carrier; agents on the phone reach the vault through the node |

**Bootstrap and restore.** The node joins as a new member sponsored by the computer (PKF §28.1), then rebuilds its
index from the carried files and its feature state from the log. It reports itself ready only after an empty-peer
rebuild has verified feature-log delivery for its carrier route (PKF §28.3). A node restored from backup rejoins as a
new member; its history repository is kept, and its first commit after restore says so.

**Freshness.** The node reports, per carrier route, the time of the last verified delivery (an operation or a
probe file it saw arrive from each other member) and how many files it holds as placeholders. Agents and the
person see "phone route last verified at …", never just "synced". A node that cannot verify a route serves its
copy marked stale.

**Qualifying a topology.** A topology is recommended for a carrier combination only after one acceptance run on that
combination passes every check below. File delivery and feature-log delivery are measured separately: a probe that
arrives in the log proves nothing about a note's bytes.

| Step | Passes when |
|---|---|
| 1. Computer asleep; the phone edits a note | The node reports the phone route stale, never "current", and does not serve the phone's edit as present. The phone's bytes are compared at the node before the computer wakes, so a stale relay is told apart from direct delivery |
| 2. The computer wakes | The note converges on every copy with the phone's bytes, and the freshness report clears |
| 3. An offline phone edit and a node proposal for the same note, in both arrival orders | The applying member records exactly one outcome: `stale` when the phone's bytes arrived first, otherwise the person's acceptance or rejection. No bytes are lost |
| 4. Empty-peer rebuild of the node (PKF §28.3) | The rebuilt rows and feature state equal the expected coverage |
| 5. Restore the node from an independent backup, computer offline | The node serves the restored copy **read-only** and reports its frontier and the files that were unavailable at capture. It writes only after the computer sponsors it as a new member. The report names what the backup could not hold: the applying member's receipts and other device state of the computer |
| 6. A history commit and push under a live carrier write | The commit is a verified capture; the push passes the egress check |

**iCloud and the node.** A Linux node cannot be an iCloud client. With iCloud as the carrier, the node is a Mac. A
Linux node needs Syncthing (or Git) between it and the computer. iCloud can still serve the phone, but then the
phone's edits reach the node only through the computer: with the computer asleep the node serves older bytes, and
the freshness report shows it. Moving from carrier to managed replication is an explicit change of mode with its
own admission (PKF §28.4), never a side effect of adding a node.

### 11.3 Remote access

The node serves remote callers through **one authorization layer**, `plainkeep serve`. MCP over HTTP and the CLI
over SSH both reach it: an agent's SSH key is restricted to a forced command that runs `plainkeep serve` with that
key's token, with forwarding and terminals disabled
(`command="plainkeep serve --key <name>",restrict` in `authorized_keys`, so no port, agent or X11 forwarding and no
PTY). Each key is bound on the node to one token and its principal. A general shell account on the node is the
person's own and outside what tokens guarantee.

**Tokens.**
- Named and revocable by the person, stored hashed on the node only, never in the vault.
- Sent only inside an encrypted channel: SSH, TLS, or a private WireGuard network such as Tailscale. Plain HTTP is
  accepted only on the loopback interface. The listener never binds a public address.
- Bound to an actor (PKF §14.1). Writes carry that actor, and runs record the token's name. To every other copy the
  actor is attribution (PKF §14.1); the node's authentication grants nothing on another member.

**Scope.** Deny by default. A token lists folders, types or ids, each with a level: `read`, `propose` or `apply`.
- The effective scope is the intersection of the token's scope and the egress policy (§5) for its actor.
- Where entries overlap, a `none` entry wins; otherwise the most specific entry applies (an id over a type, a longer
  folder path over a shorter one).
- Every result is filtered by it: search hits, backlinks, context chunks, error messages, job output, attention
  items and subscription events. A result that would reveal a withheld path says only that something was withheld.
- Every plan step is checked, including both the source and the destination of a move and every file a step
  derives from.
- `apply` on the node applies only to the node's own records (§4.6). Edits of the person's notes are always
  `propose`, whatever the token says; whether they apply is decided by the applying member's own grants.

**When authority is checked.** At submission, at dispatch of a queued job, at commit, and again before each
response. Revocation is serialized with publication: the check before each irreversible step runs under the writer lease.
Revoking a token fails its queued and in-flight writes at their next check with `revoked`, stops its
subscriptions, and is recorded in the node's journal. Steps of a plan that committed before the revocation stay
committed; the receipt is `partial` with the recovery details of §11.1. A job never outlives the authority it was started under.

Tokens are issued only on the node's own terminal or through the plugin with the person present, and every new
token, scope change and revocation is a line in the node's journal. A new agent's default token is `read` plus
`propose` on the folders the person names.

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

Correctness checks:
- **The conformance suite** (PKF §33) is the contract, with the Files kit and its two independent
  implementations. Every implementation runs it: the Rust
  core, the Python prototype, and the JavaScript codec check. A generated differential corpus
  (160,000 documents and 30,000 row forms) runs beside it. It found the character-rule
  disagreements that the 24 hand-written vectors had missed.
- **Crash tests** kill a real process at every checkpoint of a plan and of a transition, on APFS,
  HFS+, FAT32 and exFAT.
- **The operation-log and transition histories** run randomized multi-member histories with
  carriers that reorder, duplicate, rewind and drop, with branch switches, restores, retirement and
  crashes, and check convergence, that no write is lost, that nothing is deleted without a delete
  operation, and that no record is ever visible twice.
- **The checked-commit matrix** covers same-byte replacement, byte-only change, target holds, owner
  changes, view-host failures, native rename side effects and idempotent retry. Count wrong-target,
  fallback or duplicate writes as failures. Compare the policy model in `proto/review7/write/`
  with real bridge capability tests.
- **The round-eight fixtures**: `pkf-tree/1` vectors (empty directories, execute bits, byte-order sorting, a
  comment-only change to the main file); bundle moves with a crash before and after the rename and a late write in
  between; activation previews with member ids and inbound references; Obsidian navigation, suggestions and folder
  rename with several `SKILL.md` files and same-named member notes; default precedence, `set`, `email` and inverse
  namespace vectors; a proposal delivered twice, to two members, before and after its bytes, and after a restore of
  the applying member; token revocation during a queued write; a history commit under a live carrier write.
- **The Obsidian oracle** compares both link functions, the header value model and Bases result sets with the
  real app, on every Obsidian version the plugin supports; a new version is untrusted until it passes.

## 14. Build plan

One developer with agents. Each milestone ends with tests that must pass, not with a feature list.

| # | Milestone | Exit tests | Prototype status |
|---|---|---|---|
| M0 | PKF 0.15 Files and its vectors; Rust codec (header value model, content hash) with Python and WebAssembly builds | Codecs agree on every vector and the generated corpus; the header value model and navigation match the recorded Obsidian fixtures and target refuses unsafe actions (`proto/review6/props/`, `links/`) | Python references for both in `proto/review6/`; the 0.10 Rust codec needs the value model in place of the grammar |
| M1 | Kernel on files: custody store, plans, index with the dirty queue, Files validation, CLI (search, context, navigate, target, plan, apply, check). Bundle writes stay behind the `types` feature fence until M2; live host writes need affirmative owner evidence (§4.6) | Crash tests at every checkpoint on four file systems; editor-race and held-descriptor tests; the 10k-note benchmark of §4.7; opening a folder writes nothing | Rust prototype meets every §4.7 target and passes the crash tests |
| M2 | `types` module and the library, with bundles, collections, presentation hints, defaults and inverses (PKF §§16–19); `knowledge` (port of pk2); PKF Essentials skill and a starter vault that opens in Obsidian and Tolaria; local MCP | The library's checks (`proto/review6/library/`, the 0.11 baseline) extended with the round-eight and round-nine vectors of PKF §33; the starter vault: a typed note created natively in Obsidian validates, an agent's checked edit applies, and Tolaria opens the same targets; the round-eight contract cases (`set`, `email`, inverse namespace, reserved defaults, `items`); bundle tree vectors, crash and activation fixtures (§13); records created by Obsidian's own Templates validate; pk2's behavioural tests | Python references done |
| M3 | Obsidian plugin as a bridge, desktop and mobile (§9) | The safe write route under live typing; renames through Obsidian verified after settling; `.base` repairs proposed; with the bridge disabled, writes become proposals; the oracle on every supported version | Round-seven CLI test driver exercised checked bridge edits on 1.14.4 (`proto/review7/bridge/`) |
| M4 | Optional capability: table store (`tables/2`) with the guard and inbox, transitions, SQL views, table views in the plugin | Transition histories and crash tests; foreign writes refused; 100k-record mixed-vault acceptance test | Rust: 100k rows index in 1.96 s |
| M5 | Carrier mode with verified feature-log delivery (PKF §28.3) first; then the node (§11.2): history, `plainkeep serve` with tokens (§11.3), proposals and outcomes with one applying member (§4.6), a prototype of applying-member failover (§15), and the topology qualification run; then managed mode with the `former` chain | The carrier histories (`proto/review6/carrier/`) and the log histories ported to Rust; a real carrier and a real phone | Two real machines converge in 13 scenarios (r6); carrier simulation in `proto/review6/carrier/` |
| M6 | `media` and `capture` modules, extractors, previews | The media fit suite against real files; the extraction suite | Extraction suite built |
| M7 | Module ABI: first-party modules behind grants, then WebAssembly third-party | Over-budget and out-of-grant fixture modules are stopped while a commit completes | wasmtime prototype passes 15 tests |

## 15. Open questions

| Question | Kind |
|---|---|
| The first-id race on real carriers: a laptop and an offline phone each giving one note an id, over iCloud and over Obsidian Sync (simulated in `proto/review6/carrier/`) | test |
| Positive closed-vault evidence across platforms, and proposal routing when Obsidian runs without its bridge (§4.6) | test |
| Obsidian's link resolution across future versions: each release needs the fixtures rerun before the plugin trusts it; how often the tie order changes | measurement |
| Names written in NFD by other tools on macOS: how common, and whether Obsidian ever shows two notes for one name | test |
| Whether APFS and HFS+ need the directory syncs Linux needs; power loss on real disks and on macOS | test |
| A change or delete arriving from another device through iCloud Drive; Obsidian Sync, Syncthing and Dropbox as carriers | test |
| Windows (`ReplaceFileW`, NTFS change time, sharing modes) and Android | test |
| Human-speed typing, input methods and mouse edits in Obsidian; other sync plugins as competing writers | test with a person |
| Desktop bridge capability across installer versions, load order against restored views and Windows named pipes | test |
| A git carrier adapter for pulls and merges on one branch | design |
| Safari quit, private windows and WebKit's seven-day eviction for the web host; the web host on iOS | test |
| A 100,000-note mixed vault in Rust, with a cold cache | measurement |
| Authenticated members (keys in member records), which would let an applying member verify who made a proposal and apply under a grant without asking; node tokens cover only remote callers (§11.3) | design |
| Failover of a lost applying member: today it is retired and its unknown outcomes are reconciled by hand (PKF §28.2). A faster route needs a fence on the old member that holds while it is unreachable, and a way to learn which proposals it applied | design, prototype in M5 |
| Whether each carrier delivers a custody round trip (a delete then a create) as a move, without loss (§4.3) | test |
| Tolaria's profile on a real install: title and link resolution, property writer, type notes, Git with a carrier (PKF §27.2) | test |
| A Mac node with iCloud versus a Linux node with Syncthing: delivery and history commits under the carrier tests | test |
| Cross-copy proposals under live typing at the applying member: proposal arrives before and after the bytes it read | test |
| Which hosts give an atomic no-replace directory rename inside a carried folder (iCloud, Syncthing, Obsidian Sync) | test |
| A gentler retirement for a lost phone when other members are offline | design |

## 16. Changes from r14

[Core r14](core-r14.md) records earlier changes. [Page 30](../pages/30-review-response.md) records the
decisions for this revision.

| Decision | Sections |
|---|---|
| R85. Every create API follows PKF §16's creation order. | §§9, 11.1 |
| R88. Bundle writes go through private same-volume custody, verified there; Obsidian-open bundle moves are proposals until the bridge proves the check. | §4.3 |
| R90. Every carried proposal needs the person's acceptance; uids are journaled before mutation; `held` resumes, `stale` is final; the role moves by handoff. | §4.6 |
| R95. `plainkeep serve`: SSH keys restricted and bound to a principal; overlapping scopes resolved; revocation serialized with publication, partial receipts. | §11.3 |
| R96. The topology run has pass conditions; a restored node is read-only until sponsored. | §11.2 |
| R97. Failover of a lost applying member is open and prototyped in M5. | §§14–15 |

## Appendix C. The log wire format, version 1 (canonical JSON pinned in revision 10)

| Item | Rule |
|---|---|
| Canonical JSON | RFC 8785 (the JSON Canonicalization Scheme): UTF-8, no insignificant whitespace, object members sorted by their UTF-16 code units, numbers in the ECMAScript shortest form. PKF numbers in record values travel as strings, so no record value is passed through a binary float |
| Operation | One JSON object in canonical form (above): vault id, context id, member, counter, epoch, kind, record id, parts, causal context (uids), depth. Its uid is `member:counter:` + the first 16 hex characters of SHA-256 of its canonical bytes |
| Carrier identity hold | A `contest` operation names the contested record id. Its parts include the paths, ids and exact byte hashes of the observed readable candidates. A peer holds the id on receipt. An unavailable placeholder alone supplies no identity evidence. |
| Carrier identity resolution | A `resolve` operation names the contested id, keeper path and each candidate's path plus its before/after ids and byte hashes. Its causal context names the holds and competing resolutions it addresses. Apply the feature state by uid. Recheck it against all named readable postimages. A receiver never makes the checked Markdown changes on the resolving writer's behalf. |
| Segment name | `<counter-start>-<counter-end>-<hash8>.pkj`, in `plainkeep/log/<member-id>/` |
| Segment body | JSON lines, one operation each, at most 1 MiB per operation and 8 MiB per segment, then a trailer `{"count", "sha256", "prev"}` where `prev` is the SHA-256 of the member's previous segment |
| Writing | As `<name>.part`: written, fsynced, renamed, and **its directory fsynced** before the segment counts as published and its outbox rows are marked. A host that cannot sync a directory, or a FAT32 or exFAT volume, writes the segment but does not call it durable. A reader ignores `.part` files and any segment whose trailer or name hash fails, and never stops on one; recovery deletes such a file and republishes it from the outbox under the same name. Without the directory sync, acknowledged segments were missing after simulated power cuts in 79 of 111 (ext4), 34 of 50 (XFS) and 93 of 124 (btrfs) states; with it, in none of 401 (W32) |
| Counters | Contiguous per member, starting at 1; a gap is requested from peers; two different operations for one counter are a fork |
| Checkpoint | A manifest (hash, coverage as counter ranges per member, chunk list) and chunks of at most 4 MB decoded, each a list of live values and rows, removal context, tombstones, membership, revocations, identity holds and their resolution evidence |
| Acknowledgement | `plainkeep/log/<member-id>/ack.json`: per member, the highest contiguous counter received, and the checkpoint hashes this member holds in custody |
