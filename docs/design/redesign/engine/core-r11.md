---
doc: core-r11
title: "Core r11 · plainkeep-core engine design"
kind: engine
status: superseded
superseded_by: core-r12
supersedes: core-r10
date: 2026-11-29
---
# Core r11 · plainkeep-core engine design

**Status:** superseded by [Core r12](core-r12.md) · **Date:** 29 Nov 2026 · **Supersedes:** [Core r10](core-r10.md)

**See also:** [PKF 0.11](../spec/pkf-0.11.md) · [Page 25 · The Obsidian-native format: decisions](../pages/25-plan-response.md) · [Page 26 · Format 0.11](https://claude.ai/artifact/3P1vzcWBdCsVUfNXR6qGC8)

- Revision 3 answered the [first review](../pages/10-codex-review.md); revision 4 folded in the
  [verification run](../pages/11-verification-run.md); revision 5 moved every engine file into
  `plainkeep/` and `.plainkeep/`; revision 6 answered the [second review](../pages/15-codex-review.md);
  revision 7 redesigned writes, sync, transitions and tables after the [third](../pages/17-codex-review.md);
  revision 8 narrowed every promise after the [fourth](../pages/19-codex-review.md); revision 9 folded in
  the [real-world test run](../pages/21-real-world-tests.md); revision 10 answered the
  [fifth review round](../pages/23-review-response.md).
- This revision implements [PKF 0.11](../spec/pkf-0.11.md), **the Obsidian-native format**
  ([Page 25](../pages/25-plan-response.md)). The engine stops translating between its own idea of a vault and
  Obsidian's: it no longer names, enrolls, places or moves notes, and it resolves links as Obsidian does. What is
  left is what only an engine can do well:
  - **reading any folder without writing to it** (§4.5): every Markdown file is a note; ids, types and the
    manifest appear only when a feature or a durable reference needs them;
  - **the safe write route** (§4.6): while Obsidian has the vault open, every write from the CLI, MCP or the
    scheduler goes through the plugin, which saves the open views and checks the precondition inside one
    `Vault.process`; Obsidian's plain route moved unsaved typing into another paragraph 10 of 10 times;
  - **two link functions** (§4.7, §11.1): `navigate`, what Obsidian opens, and `target`, what plainkeep may act on;
  - **durable references** (§4.4): a citation or a saved agent reference gives its target an id first, as a
    verified step of the same plan;
  - **a smaller kernel**: the arrival rule, the name registry, slugs, placement and folder claiming are gone, and
    types move into a `types` module (§2);
  - **a plugin that is a bridge** (§9): no hooks, no renames, no post-processing.
  §16 lists every change with the test behind it (`proto/review6/`).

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
route, egress policy, the module host and the attention queue. **What moved out in this revision**: Typed
validation, contracts, templates and the behaviour keys, now the **`types` module** (PKF Part II is a feature);
and what is gone altogether: arrivals and enrollment, the name registry and name scopes, slugs, placement,
folder claiming and misplaced reports, aliases as link targets, PKF's own resolver (PKF §9 is Obsidian's), and
the canonical rewrite of headers. Earlier revisions moved the journal writer, Canvas parsing, knowledge
operations and gates, freshness, review and workflows into modules. The kernel's write API is generic: plans of
`put`, `create`, `delete`, `move` and `put_file` steps (§4.4).

## 3. Context

- **Obsidian is a host, not a dependency.** Its CLI needs the app running and is closed source, so
  the engine never depends on it. The engine uses it in tests, as the oracle for link resolution and the header
  value model: PKF 0.11 follows Obsidian, and the conformance vectors record what each tested version does (§9).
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
| Codec | PKF §6–7: the header value model (YAML as Obsidian reads it), the content hash over values, the revision, and narrow header writes that keep untouched bytes. It must pass the shared vectors; it is contract-independent |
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
| `Store` | `list(prefix)`, `read(path)`, `stat(path)`, and **`mutate(step)`**: one step of a plan (§4.4): `replace`, `remove`, `move` or `create`, each against an expected base, returning *applied*, *contested* (with what it found) or *failed* |
| `Events` | Created, changed, deleted and renamed, at least once, in order per path, with a resume token where the platform has one (FSEvents event ids) |
| `Clock` | `now()`. The kernel never reads system time itself, so every run replays in tests |
| `Lock` | `acquire()` and `release()` of the vault's single writer lease, one per context, and the exclusive create of the owner registration (§4.6) |
| `Database` | `open(path)`: a SQLite handle on `.plainkeep/vault.sqlite` and on `.plainkeep/engine/<context>/` state |
| `Processes` | `holders(paths)`: which processes hold these files open or mapped, where the host can tell; evidence, never proof (§4.4) |

How each host implements them:

| Host | `mutate` | `Lock` | `Database` |
|---|---|---|---|
| CLI, own app (native) | Custody and the plan state machine (§4.4) | `flock` on `.plainkeep/engine/<context>/writer.lock` | rusqlite, with the guard function registered (PKF §29.2) |
| Obsidian desktop | The native engine as a child process. Files open in Obsidian's editor are written through `Vault.process`, atomic with the editor | The native engine's lock | The native engine's |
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

**Capabilities per volume.** What the engine can promise depends on the file system, so the engine
probes each vault's volume on open and records the result. Measured with disk images on macOS, with loop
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

- **A file instance** is (device, inode, generation) or (device, inode, birth time), never (device, inode):
  ext4 gave a re-created file the same inode number 20 of 20 times (W28).
- **Custody lives on the vault's volume**, outside every replicated folder: an exchange from another volume
  fails with `EXDEV`, and replace then falls back to two renames (W21).
- Two more probes run on open: whether the vault is in a **File Provider domain** (`NSURLIsUbiquitousItemKey`)
  and whether **placeholders** are possible there (the domain, or any `SF_DATALESS` file seen).

**Weak volumes.** On macOS, FAT32 and exFAT have no no-replace rename onto a free name and no hard links,
and no file id can prove a file is the engine's own there: an empty file's id is synthetic and reassigned at
every mount, and a re-created file got the same id in 20 of 20 tests. So a create writes its payload with one
`write()` after `O_EXCL`; **recovery never extends a file in place**; a file at the path equal to the payload
is accepted, and anything else is contested with what was found, the payload kept, and the repair offered as
an explicit action. On Linux they have no-replace rename and take the ordinary path. On both, **no FAT volume
survives a power cut**: `sync(2)` and `syncfs` send no cache flush, and cuts left files that read EIO, SQLite
reporting I/O errors, and on exFAT a record at neither path (W34). The engine never keeps its own state or
`vault.sqlite` on FAT32 or exFAT; a vault there promises *written*, like a phone.

### 4.3 Record stores

One interface, two implementations: `scan()`, `get(id)`, `token(id or path)`, and `apply(step)` that
returns *applied*, *contested* or *failed*.

- **Files.** One canonical Markdown file per record, changed only through custody.
- **Table.** One row per record in `vault.sqlite`, written only by the engine's connection (PKF §29.2),
  every change checked against its token. Other tools' writes arrive through `pk_inbox` and become plans.
- **Exactly one authority per record.** `pkf_meta` decides which store holds a type's records. The same id
  in both stores outside a transition is `duplicate-id`, never silently merged.

### 4.4 Plans, custody and runs

Every change, from a person, an agent, the inbox, a module or a transition, is a **plan**: a graph of
steps. Each step is one record or file operation with the token it was planned against, and names the
steps it depends on. A link rewrite means "every link in this file that reaches id X names X"; it records
the id, not the text.

**Id steps.** A plan that creates a durable reference (a citation, a saved agent reference, a row linked to a note;
PKF §12.2) to a note without an id includes, before the reference, a step that writes the id into the target
through the write route; the reference step depends on it and runs only after the id step was verified by
re-reading the file. If the id step is refused (the note changed, the bridge is silent), nothing is written.

**The plan state machine.** One journal (`plans.sqlite`) drives every plan through the same states, and
recovery replays it idempotently.
1. **Lock** the writer lease for this context, and **recover** any unfinished plan.
2. **Validate** the plan on its result in memory: the Files and Typed faults it **introduces**, on the
   records it writes and on any other record's typed relations (PKF §13.3), the gates of enabled modules, every
   token. Faults already in the vault never refuse a plan; a body link of another record that the plan would
   make ambiguous or point elsewhere is added to the plan as a rewrite to its old target's path form. A failure is a *refusal* and nothing is written. A stale inbox token is refused at
   submission, with a receipt.
3. **Order.** A plan's row changes commit in **one** SQLite transaction. A file step may be upstream of the
   rows (the rows depend on it) or downstream (it depends on the rows), never both, because that would
   need a row visible while a later file step can still be contested. Such a plan is refused, and the
   caller splits it.
4. **Render and persist payloads before acknowledging.** Every file payload is rendered against the
   *predicted* index (the plan's own moves applied in memory), written aside, hashed and journaled. A
   payload that later fails its hash is contested, never written.
5. **Apply upstream file steps**, each through custody (below).
6. **Commit the rows**, the inbox receipt and the **replication outbox** in one SQLite transaction. Rows
   whose file dependency was contested are suspended; the rest commit, and the plan is *partial*.
7. **Apply downstream file steps.** A link rewrite whose file changed after the plan was acknowledged is
   **rebased**: re-derived from the file's current bytes, written aside, hashed and journaled, then
   written. Only a rewrite that cannot be rebased is contested.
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
  custody file is hashed, and if it is not the expected base, it is put back and the step is contested.
- **Remove**: rename into custody, then hash, as above.
- **Move** is **verified**: the source is captured into custody, its header id is read and checked against
  the plan, and only then placed at the destination with no-replace. Between capture and place the record
  is at neither path; on a weak volume the capture precedes the copy, and recovery puts the source back
  when the copy is unproven. In 0.7 a different record that had taken the source path was moved and the
  plan said `done`.
- **Create**: write aside, then no-replace rename or link; on weak volumes as above.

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

| Who | How it is caught | Outcome |
|---|---|---|
| Obsidian's editor, with a note open | The plugin saves every open view of the file, then runs one `Vault.process` whose precondition is checked inside the callback (§9) | A token mismatch is a refusal with a sibling draft; without saving first, overlapping edits were garbled 30 of 30 times |
| Obsidian re-serialising a header | Content hash unchanged | No change; the file is not rewritten back |
| A rename made in Obsidian | Obsidian's rename event, through the bridge; or, without it, the same `id` at a new path, or for a note without an id the same content hash in one inventory (a suggestion, never an identity) | Obsidian has already rewritten the links (PKF §13.5); the `.base` links it leaves are proposed after its writes have settled (§9) |
| **Typora** (replaces the file on save; overwrites an external change made less than about a second before its save) | Index update from bytes; the applied-change check (§4.4) | An engine change Typora overwrote is an `overwritten-after-apply` review item, never silent |
| **VS Code family** (saves in place; refuses to save over a newer file) | Index update; an empty read is re-read after a settle interval | A conflict the person resolves in the editor; the engine sees the result as an ordinary edit, or `overwritten-after-apply` if *Overwrite* was chosen |
| Finder, vim, other editors | Index update from the file's bytes, **from stable inventories only** (§4.7) | In carrier mode the carrier owns the bytes; a concurrent value becomes a sibling, never an overwrite; a vim save over a plan's payload imports the payload as a candidate and the plan is `partial` |
| A writer holding a file open after custody | The retained file changes | Imported as a candidate value |
| A SQL tool writing a row | The guard refuses it before it runs | The tool writes through `pk_inbox` |
| A tool that changes the schema | Verification against the engine's own Appendix B | Read-only until repair |
| `git checkout`, `reset`, `stash`, `rebase`, `merge`, `sparse-checkout`, `clean` | The context id, then the git hint (§4.7); scans wait while `index.lock` exists | Absences are review items labelled `git-change`; nothing is deleted. `git clean` takes no lock and changes no hint, so its removals are ordinary absences |
| A sync service removing a file | Carrier mode: an observation (PKF §28.3); managed mode: PKF §28.5 | Never a delete in carrier mode; durable references to it become `missing` |
| iCloud keeping a conflict as a hidden version | The item's unresolved-conflicts flag on an attribute change (§7) | Offered as a conflict to look at; marked resolved only after the person chose |
| A note appearing (Obsidian, a script, an agent, a sync) | Index update from bytes | Nothing: it is a note. No id, no rename, no move, no attention item (PKF §13.2) |

### 4.6 The write owner and the safe write route

Any number of processes may embed the engine and read. **Writes in a context have one owner at a time**, because
only an editor host can see unsaved text.

**The safe write route.** While Obsidian has the vault open, the owner is the plugin, and every write to a note
goes the same way: **save the open views of the file in every registered host, then run one `Vault.process`
transform that checks the step's precondition inside the callback**, and refuse when it does not hold. A
precondition is the note's revision when the plan read it, or, for a narrow edit, that the text the step replaces
still occurs exactly once. Measured in real Obsidian 1.15.1 (`proto/review6/bridge/`):

| Unsaved typing, then a program's edit | Obsidian's plain `Vault.process` | The safe route |
|---|---|---|
| Inside the text the edit replaces | Applied, and the typed text **moved into another paragraph**, 10 of 10, silently | Refused (`target-changed`), typing kept, 20 of 20 |
| Elsewhere in the note | — | Applied, typing kept, disk equal to the editor, 20 of 20 |

(0.9's test on 1.14 garbled overlapping edits 30 of 30 without saving first; an independent engine writing while
Obsidian held unsaved text garbled 163 of 300 trials, and 0 routed through the plugin, `proto/review5/sync/`.)

The plugin never uses `vault.modify` after a read, and never `processFrontMatter` on a note whose header holds a
value Obsidian would change (a large number, a comment, a value outside the value model): header writes are
narrow line edits inside the transform (PKF §7).

**Registration and submitting.** An editor host (the Obsidian plugin on desktop) registers as the owner by an
**exclusive create**, made while holding the writer lease, of a registration in device state naming its local
socket. The listener lives in the editor host itself, not in its engine child process. A second editor host
registers as a **view host**. Every other engine (CLI, MCP server, scheduler, a second window) submits plans to the
owner over the socket and reads freely.

**Liveness** (S5). A refused connection means there is no owner: the engine, holding the writer lease, checks
again, removes the registration and proceeds by itself. An owner that accepts the connection but does not answer
within the wait is **silent**: the plan becomes a proposal. A heartbeat only says how long to wait. **Deadlines and
idempotency** (S6, S7): a submitted plan carries a deadline, and an owner that reaches it later drops it and answers
`expired`; requests carry an idempotency id journaled with the plan, so a resubmission never applies twice. Tested
in `proto/review5/sync/`, 300 trials per case: 0 garbled, 0 lost, 0 applied twice, for a healthy owner, a crash, a
hang, a registration race and an owner that exits mid-plan.

**Obsidian open without the bridge.** When no owner is registered but Obsidian is running with the vault open (the
plugin disabled, not installed, or not answering), the engine cannot see unsaved text, so **every write to a note
becomes a proposal** the person applies from the bridge or after closing the note; reads, search and proposals keep
working. The engine detects the case from Obsidian's process and its `workspace.json`, which lists the open notes.
(Untested in the real app.)

**No editor host.** An engine takes the writer lease itself and applies the plan through custody (§4.4). On a phone
there is one process, the plugin, which is always the owner.

### 4.7 Index

- A projection in the context's `index.sqlite`: notes, links with both results (`navigate`, with the candidates
  where it is host-dependent, and `target`), bindings, ids, properties, collision keys, full-text rows and the
  **chunk index**. It can always be rebuilt.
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
  size and inode match the index it keeps its last hash; otherwise it is marked changed-unavailable.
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
  scope newer than the request; plans carry the snapshot token, and a commit re-checks every precondition
  the plan depends on, including names that had to stay free or ambiguous.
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
| `id` | `id-contested` after its settle hold, `id-reappeared`, `id-left-note`, `id-competing` (PKF §12.3) | None: references stay held until a person chooses; the resolution travels in the log |
| `missing` | A note that a durable reference or a typed relation reaches is gone (PKF §28.3); in managed mode, PKF §28.5's absences | After 30 days unanswered the item closes and logs nothing; the reference stays `missing` |
| `conflict` | Managed-mode siblings (PKF §28.7), carrier conflict files that hold an id, iCloud hidden versions with a competing id, `overwritten-after-apply` (§4.4) | After 30 days unanswered the item closes and logs nothing; no default logs a `resolve` |
| `link` | `became-ambiguous`, `retargeted` on a typed relation or citation (PKF §9.4); `.base` links a rename left behind | The path-form repair, as a proposal |
| `fault` | Typed faults a plan did not introduce but the person asked to see; `changed-after-<status>`, `append-only-changed`, `duplicate-<key>`; `header-in-body` | A repair preview where one exists |
| `plan` | Partial and contested plans, expired submissions, proposals (the bridge silent, Obsidian open without it, link updates off; §4.6, §9) | None |
| `retention` | Custody past its policy, unverified releases (§4.4) | None |

Measured over 300 adversarial carrier histories per carrier (`proto/review6/carrier/`, upper bounds: the person is a model
that answers slowly): with a four-scan settle hold, 174 contests settled with no item; without the hold, 420 more items.
0.10's `candidate` class (arrivals, bursts, stray files) and its 30-day *stays deleted* default for absences are gone with
arrivals and with Markdown intent in the carrier log. A module never keeps a review list of its own; it raises items here.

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
| knowledge | The `knowledge` convention: operations (extend, confirm, supersede, link, add to a hub), claims and their gates, citations and drift, freshness, the LLM-wiki recipe (PKF §23.3), themes | none (semantic gate when semantic-search is on) | propose or apply | rebuildable |
| evidence | The `evidence` convention: reviews and their projections, corrections, redactions, purge (PKF §24) | none | propose | rebuildable |
| media | The `media` convention: seals, captured files, derived data with provenance and the re-extraction rule (PKF §25), previews, part readers (tldraw, Excalidraw JSON, SQLite schema, EPUB, STL) | extractor | propose | rebuildable |
| capture | Turns a bundle from a share sheet or extension (URL, HTML, selection, files) into a source record with twins | extractor | apply (new records only) | none |
| action | The `action` convention: recurrence, periods, due and overdue (PKF §26) | none | apply | none |
| journal | One line per run in the day's entry (PKF §26); optional | none | apply (the day's entry only) | none |
| full-text-search | Ranked search over both stores, part text included, with property facets | none | no | rebuildable |
| semantic-search | Vector search blended with full text, including images | embedding | no | rebuildable |
| ai-assist | Distil, triage, describe, summarise | language model | propose | none |
| schedule | Due workflows and the agent queue | none | propose | durable |
| sync | The `replication` capability across copies (§7) | remote | apply | durable |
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
- create records with deterministic ids from their `external_ids` (PKF §12.4), so re-running, or two
  offline devices importing the same item, never duplicates;
- keep cursors as durable state;
- write through plans;
- never transmit (outbound actions produce drafts).

## 7. The sync module

PKF's `replication` capability fixes what copies record and how operations combine (PKF §28). This module moves them.

- **Carrier mode** (`files_sync: carrier`, the default): the carrier owns note bytes and paths (PKF §28.3). The module
  writes **no Markdown operation** to the log and replays none; it reads what the carrier delivers like any editor. The log
  carries table rows and feature state: id holds and their resolutions, confirmed deletes with the ids they removed, module
  requests and revocations, members and transitions. The identity rules E1–E8 (PKF §12.3) run on every device: ids are
  resolved by reading headers; two paths with one id settle for four scans, then are contested; the engine remembers the
  ids it wrote and checks them after each sync; a remembered id of an evicted placeholder expires when its metadata
  changes.
- **Managed mode** (`files_sync: plainkeep`): one causal log for everything, file bytes as content-addressed objects,
  every carried note with an id (assigned in one previewed plan when the mode is enabled), moves with the `former` chain
  (PKF §28.9), absences that may become deletes under PKF §28.5.
- **Operations by uid** (dot plus content hash), segments in the versioned wire format of Appendix C, idempotent
  republication, peer repair. **Forks** are fenced, never merged. **Checkpoints and custody**: a member holds a checkpoint
  durably before it takes custody, releases one only when it holds a newer one that covers it, and prunes segments once one
  durable active peer has custody of a covering checkpoint; phones never act as custodians. **Membership**: joins fenced by
  the sponsor's accepted operations; retirement as a ceremony; rejoin as a new member after a fork, a restore or a
  retirement. **Context**: the portable context id lives where PKF §3.2 says.
- **Transports**: SSH or a plainkeep server; the log folder itself carried by the carrier the person already has.
- **iCloud Drive**: no carrier adapter exists (no actor on file events, no readable index). When an attribute-change event
  arrives, the module reads *has unresolved conflicts* (each hidden version is read for a competing id, never imported),
  *excluded from sync* (warn: on other devices this is a deletion) and *dataless*.
- **git**: the portable context id in `branch.<name>.plainkeepContext`; scans wait while `index.lock` exists; **before a
  checkout or pull the module checks the target tree for name collisions** (PKF §8.2), because on a case-insensitive disk
  switching away from a branch with a case-only pair deleted the other branch's note from the folder.

**Tested** (`proto/review6/carrier/`, six modelled carriers: Syncthing, Dropbox, Obsidian Sync with conflict files,
Obsidian Sync merging, iCloud, git; 15 scenarios and 14 batches of 300 random histories):

| Invariant | Result |
|---|---|
| No delete because a file is absent | 0 engine deletes, 0 file changes during scans, 0 automatic id rewrites in 4,200 histories |
| Rename and offline edit on two devices | 0 misdirects in the scenarios; both files kept and held as contested on file carriers; git follows the rename |
| References by id never reach another note | 23 of 13,063 in adversarial histories, all a note copied and its original deleted outside plainkeep (indistinguishable from a rename); 0 in ordinary histories |
| First-id race | the losing reference never misdirected (0 of 360); held on every device with detection; no race when the record gets its id at creation |
| Path reuse | a write by path and revision refused 24 of 24 with different bytes; **landed in the new note 12 of 12 with identical bytes**, so path references never outlive one operation |
| Contested ids | both files kept, 0 rewrites; a template with an id reported |
| Table rows | each operation reached a fresh peer exactly once under duplicated, shuffled and evicted segments; no Markdown operation in the log |

The managed-mode results of revision 10 stand (`proto/review4/sync/`, `proto/review5/sync/`): 3,000 random histories with
0 violations; the `former` chain with 0 silent duplicates in 200 histories.

## 8. Tables, transitions and backups

**Tables** follow PKF §29 and PKF Appendix B. The engine verifies the schema against its own copy of
that appendix on open (before registering `write_through_pk_inbox` as an innocuous function) and whenever
`schema_version` moves during a write; repair builds a fresh database and raises the epoch. The inbox is
drained as plans under the local intake policy (off by default); results go to the same row and to
`pk_status`. Measured: 6 reproduced 0.7 failures, then 24 inbox vectors with no wrong result, revision
and id vectors identical in Python and Node, all tampering cases refused at open, and `SQLITE_INNOCUOUS`
working in Rust with `trusted_schema` off. The database lives outside any folder a sync service replicates
(PKF §3.2) and uses WAL.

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
renames and links notes as it always does, and PKF 0.11 agrees with all of it. The plugin does three things:
1. **it is the write owner** (§4.6): every change the engine, an agent or the scheduler wants is applied through
   the safe write route, or becomes a proposal;
2. **it shows what only the engine knows**: the attention queue, diagnostics (*Check vault*: non-portable names,
   collisions, same-name pairs, contested ids, broken typed relations, `.base` links a rename left behind), and
   table records, which Obsidian's core cannot show;
3. **it offers commands**: *New record* (type and title; the type's template, folder, name and id rule), *Check
   vault*, *Convert from 0.10*, and the engine's actions on the current note (cite, retype, run a module).

**The safety contract**, verified in the real app (`proto/review6/bridge/`, `proto/real/obsidian-mac/`,
`proto/real/iphone/`) on **Obsidian 1.14.4 and 1.15.1, both on installer 1.14.4, macOS desktop**, and on Obsidian
1.15.1 on an iPhone. The plugin pins its capability tests to the **app version, the installer version and the
platform**; on any other combination it keeps browsing, validation and export working and **gates writes** until the
tests pass (W12).

| Situation | Rule | Evidence |
|---|---|---|
| A note is open, possibly with unsaved text, or in a second pane | The safe write route (§4.6): save every open view of the file, then one narrow `Vault.process` whose precondition is checked inside the callback. A failed precondition is a refusal with a sibling draft. The native engine never writes an open note directly | Obsidian's plain route moved unsaved typing into another paragraph 10 of 10; the safe route refused 20 of 20 overlapping and applied 20 of 20 others, typing kept (1.15.1); 0.9: 30 of 30 garbled, 40 of 40 refused, 40 of 40 applied (1.14) |
| A new note (Cmd+N, a click on a link to a page not yet written, the quick switcher, a template, a daily note) | **Nothing.** It is a note, named and placed by Obsidian (PKF §13.2). The plugin never intercepts a click and never renames | `proto/review6/bridge/`: `Kitchen plan.md` created by the click and left as is; 0.10's link-click hook (10 of 10) and arrival rule are gone |
| A rename made in Obsidian | Obsidian rewrites the links (with *Automatically update internal links* on). The plugin verifies only after the new path appears in `resolvedLinks` and no file has been written for 600 ms (Canvas saves about 500 ms after a rename), then proposes the rest: `.base` files, which Obsidian leaves (W3) | 12 of 12 renames; every `.base` left behind |
| A rename plainkeep makes (a command, an agent) | With link updates on, through `FileManager.renameFile`, so the result is Obsidian's own (PKF §13.5), then the same verification. With link updates off, Obsidian would stop at its *Update links?* dialog and queue every later rename behind it, so the rename is a **proposal** | `renameFile` updated every link form in 4–19 ms; with updates off it did not return while the dialog waited (4+ minutes) (`proto/review5/obsidian-linkfirst/`) |
| Properties, Bases cells, Linter, Templater, DataviewJS, another sync plugin rewrite a file | External writers. A same-hash header is no change and is never written back. A removed or duplicated `id`, a coerced value, a moved anchor or a changed sealed section keeps the incoming bytes and raises a diagnostic naming the writer's rule; **an id changed under a known note** (a Templater template carrying an id) becomes `id-contested` and a proposal to restore it. DataviewJS and Templater scripts are host code outside the module sandbox (W5, W7) | Properties and Bases changed only the edited value, 7 of 7; Templater replaced an id and was caught; Dataview wrote nothing |
| Canvas, Excalidraw, Bases | Canvas is a whole-document value: **opening one rewrites its bytes**, moving a node reorders it, unknown keys survive. An Excalidraw rename is complete when the scene reopens with the new link. Bases evaluated in the portable subset only, other views left native (W8) | Excalidraw 5 of 5 |
| The phone suspends | `visibilitychange: hidden` (it fires after blur; `pagehide` and `freeze` never fire on iOS) starts the checkpoint at once; the save status shown is the awaited one; unsaved drafts are shown explicitly (W17) | An 8 MB segment was done 199 ms after hidden |
| The plugin is disabled, re-enabled, uninstalled; Obsidian updates | On unload, listeners, intervals, workers, commands and explorer styling are removed. **Proposals, drafts and recovery state live outside the plugin folder**, in device state (W9). A new Obsidian version is untrusted until the capability tests pass. While the plugin is off and Obsidian is open, the engine makes every write a proposal (§4.6) | 5 cycles, nothing left behind |
| `plainkeep/` is hidden | A reversible, CSS-only preference with a reveal command; Excluded files only with consent: search and the graph drop the folder, the switcher demotes it, link suggestions and resolution are unchanged (W10) | Verified both ways |
| Settings | The plugin recommends *Automatically update internal links: on*, wikilinks and shortest links, and the Templates and Daily notes configuration (PKF §27); it changes none without consent, and shows which differ | — |

**New record and Obsidian's own templates.** A person can make a typed record with Obsidian alone: name a note, run
*Insert template*, or open today's daily note; the type's template is an ordinary core-Templates file with only `type`
set, so inserting it into an existing note is a retype and overwrites nothing (PKF §18). *New record* adds what Obsidian
cannot: the type's folder, its `name_format`, a portable free name, and an id when the type requires one.

**Table records**, invisible to Obsidian's core, get record, grid, table and board views, search and a switcher
covering both encodings, and a backlinks panel from the engine's graph. Rows are edited only in the plugin's own
editor view.

**On a phone**: rows are read from an in-memory SQLite built from checkpoint chunks applied row by row plus every
retained operation outside their coverage. **The image has a row budget**, checked before it is built: about
2.5–3.5 KB per row with FTS5 (about 100 MB for 30,000 rows), 35 MB without; above the budget the phone searches
without FTS5 (W18). SQLite with FTS5 loads on the phone from a copy shipped with the plugin (W19). Edits become log
segments written aside (§4.2); a save is shown as *written*, *received* or *checkpointed*, never *durable*; plans
with dependent steps become proposals for a desktop; nothing relies on IndexedDB or OPFS surviving.

**Still to verify with a person**: human-speed typing and input methods (CJK composition) during a save-then-process,
mouse edits in Canvas and the Properties panel, other sync plugins as competing writers, Windows and Linux desktops,
Android, and the bridge on a phone.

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
| MCP server | Through the CLI or a binding; submits plans to the write owner when one is registered (§4.6) | Search, context, navigate and target, create, retype, rename, reference, plan, validate, check, attention, runs, types (list, check, install, propose) |
| Agent with nothing installed | — | Writes plan JSON, or a `pk_inbox` row |
| Scheduler | — | Calls the CLI's due-workflow command |

### 11.1 The editor API

| Call | Meaning |
|---|---|
| `snapshot(scope?, min_freshness?)` | A consistent read view with its token and watermark; with `min_freshness`, it waits for an inventory of the scope newer than the request (§4.7). During a partial plan it shows only the committed steps, and the plan's state |
| `navigate(link, from)` | What Obsidian opens for this link (PKF §9.2): a path, or for a tie the candidates in Obsidian's ranking (its choice among them changes per launch) |
| `target(link, from)` | What plainkeep may act on (PKF §9.3): one path (and its id, if it has one), `ambiguous` with candidates, or `missing` with a reason. Every write an agent derives from a link goes through `target`, never `navigate` |
| `query(filter, page)` | Notes and rows, paginated by a cursor bound to its snapshot |
| `context(scope, token_budget)` | Chunks (§4.7) for an agent: sections with their selectors, paths, ids where present and token estimates |
| `subscribe(since)` | A resumable stream, ordered per note, with a `gap` event and a handoff from a snapshot |
| `create(type?, title, body?, fields?)` | PKF §13.2: the type's folder, template and `name_format`, a portable free name (PKF §8.3), an id only if the type requires one. Without a type, a plain note where the person's settings put new notes |
| `reference(path)` | A durable reference to a note: its id, or a plan that first gives it one through the write route, verified (PKF §12.2). Agents call it before saving a reference they will use later |
| `rename(path, name)`, `move(path, folder)` | PKF §13.5: through the bridge when Obsidian is open (Obsidian's own rename and link update), a proposal when its link updates are off, a verified headless rewrite otherwise |
| `retype(path, type, kind?, status?)` | PKF §13.4: one edit; nothing moves; refused for a record in a frozen status |
| `check(scope?)` | Diagnostics on request (PKF §13.1): non-portable names, collisions, same-name pairs, contested ids, unreadable headers, broken typed relations, links a rename left behind |
| `convert(preview_token?)` | PKF §34.1: without a token, a pure preview of what a 0.10 vault needs; with it, the conversion as one plan |
| `attention(filter?)`, `act(item, action)` | The queue (§4.8): items with their class, evidence, actions and default |
| `library()`, `install(type)` | The catalogue's types and packs, and installing one: its contract into `plainkeep/types/` and its template into the templates folder (PKF §22); an upstream change as a diff |
| `preview(plan)` | The effect of a plan before it runs, including which steps could be contested and the rendered payloads |
| `commit(plan, run?)` | Applies a plan; returns `done`, `partial` (persisted, with recovery details), `proposed` (the write route could not apply it) or a refusal |
| `status(operation)` | The persistent outcome of an operation: applied, proposed, refused or unknown (the inbox's `pk_status` is the same lookup for SQL tools) |
| `runs()`, `revert(run)` | Agent runs with their derived status; revert as a compensating plan |
| `conflicts(path or id)`, `resolve_conflict(…, value, seen)` | Siblings (managed mode), carrier conflict files and contested ids, and the explicit resolution |
| `capabilities()` | What this host and volume can promise, including whether Obsidian is open and the bridge answers |
| `types()` | Every contract in the vault, with its `## Meaning`, `## Not this`, its template's path and the number of records it has: what an agent reads before choosing a type or proposing one |
| `check_type(contract)` | The PKF §21 checks for a new or changed contract: errors (a unique name, shared property datatypes, the template exists, has `type` and no `id`, `name_format` placeholders, behaviour keys) and warnings (absent types and neighbours, near-duplicates), and for a change, the records it would leave invalid |

- **Tokens** carry the path, revision and epoch (and the id where there is one); a plan's preconditions include the
  causal bases and the targets it depends on.
- **Idempotency keys** are scoped to a principal and an operation; across devices, deterministic ids prevent
  duplicate creates of journal entries and imported objects.
- A job has one owner; a caller's timeout does not stop it; cancellation reports ran, not run, or unknown.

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
- **The Obsidian oracle** compares both link functions, the header value model and Bases result sets with the
  real app, on every Obsidian version the plugin supports; a new version is untrusted until it passes.

## 14. Build plan

One developer with agents. Each milestone ends with tests that must pass, not with a feature list.

| # | Milestone | Exit tests | Prototype status |
|---|---|---|---|
| M0 | PKF 0.11 Files and its vectors; Rust codec (header value model, content hash) with Python and WebAssembly builds | Codecs agree on every vector and the generated corpus; the header value model and both link functions match the recorded Obsidian fixtures (`proto/review6/props/`, `links/`) | Python references for both in `proto/review6/`; the 0.10 Rust codec needs the value model in place of the grammar |
| M1 | Kernel on files: custody store, plans, index with the dirty queue, Files validation, CLI (search, context, navigate, target, plan, apply, check) | Crash tests at every checkpoint on four file systems; editor-race and held-descriptor tests; the 10k-note benchmark of §4.7; opening a folder writes nothing | Rust prototype meets every §4.7 target and passes the crash tests |
| M2 | `types` module and the library; `knowledge` (port of pk2), skill and MCP | The library's checks (`proto/review6/library/`); records created by Obsidian's own Templates validate; pk2's behavioural tests | Python references done |
| M3 | Obsidian plugin as a bridge, desktop and mobile (§9) | The safe write route under live typing; renames through Obsidian verified after settling; `.base` repairs proposed; with the bridge disabled, writes become proposals; the oracle on every supported version | Bridge prototype passes the route tests on 1.15.1 (`proto/review6/bridge/`) |
| M4 | Optional capability: table store (`tables/2`) with the guard and inbox, transitions, SQL views, table views in the plugin | Transition histories and crash tests; foreign writes refused; 100k-record mixed-vault acceptance test | Rust: 100k rows index in 1.96 s |
| M5 | Sync: carrier mode (rows and feature state in the log), then managed mode with the `former` chain | The carrier histories (`proto/review6/carrier/`) and the log histories ported to Rust; a real carrier and a real phone | Two real machines converge in 13 scenarios (r6); carrier simulation in `proto/review6/carrier/` |
| M6 | `media` and `capture` modules, extractors, previews | The media fit suite against real files; the extraction suite | Extraction suite built |
| M7 | Module ABI: first-party modules behind grants, then WebAssembly third-party | Over-budget and out-of-grant fixture modules are stopped while a commit completes | wasmtime prototype passes 15 tests |

## 15. Open questions

| Question | Kind |
|---|---|
| The first-id race on real carriers: a laptop and an offline phone each giving one note an id, over iCloud and over Obsidian Sync (simulated in `proto/review6/carrier/`) | test |
| Obsidian open with the bridge disabled: detecting it reliably from `workspace.json` and the process, on macOS, Windows and Linux (§4.6) | test |
| Obsidian's link resolution across future versions: each release needs the fixtures rerun before the plugin trusts it; how often the tie order changes | measurement |
| Names written in NFD by other tools on macOS: how common, and whether Obsidian ever shows two notes for one name | test |
| Whether APFS and HFS+ need the directory syncs Linux needs; power loss on real disks and on macOS | test |
| A change or delete arriving from another device through iCloud Drive; Obsidian Sync, Syncthing and Dropbox as carriers | test |
| Windows (`ReplaceFileW`, NTFS change time, sharing modes) and Android | test |
| Human-speed typing, input methods and mouse edits in Obsidian; other sync plugins as competing writers | test with a person |
| The plugin as write owner in the real app: a socket in Obsidian's desktop Node, its load order against restored views, Windows named pipes | test |
| A git carrier adapter for pulls and merges on one branch | design |
| Safari quit, private windows and WebKit's seven-day eviction for the web host; the web host on iOS | test |
| A 100,000-note mixed vault in Rust, with a cold cache | measurement |
| Authenticated members and actors | design |
| A gentler retirement for a lost phone when other members are offline | design |

Answered since revision 10: Obsidian's link-first and quick-switcher flows need no hook (0.11 accepts their names);
`FileManager.renameFile` updates every link form, and stalls behind a dialog when link updates are off; the safe
write route holds on 1.15.1; Obsidian's own Templates and Daily notes create typed records with no plugin.

## 16. Changes from revision 10

All follow the Obsidian-native format ([Page 25](../pages/25-plan-response.md), decisions R40–R50); the evidence is in
`proto/review6/`.

| Change | Why |
|---|---|
| **No arrivals, no enrollment, no naming, no placement** in the kernel; opening a folder writes nothing (§4.5; R43, R45, R46) | Every Markdown file is a note; the arrival pipeline existed to translate Obsidian's names into slugs |
| **The `types` module** owns contracts, templates, Typed validation and the behaviour keys (§2; R44) | Types are a feature of the format, not every vault's |
| **Two link functions**, `navigate` and `target`, with bindings; the index stores both (§4.7, §11.1; R41) | Obsidian's tie order changed per launch; agents must act only on a target Obsidian also opens |
| **The codec reads YAML as Obsidian does** and hashes values; header writes are narrow line edits, never `processFrontMatter` (§4.1, §4.6; R42) | 0 disagreements with Obsidian on 184 headers and 3,134 probes; `processFrontMatter` rewrote 81 of 162 headers on a no-op call |
| **Id steps and durable references**: `reference(path)`, an id written as a verified step before the reference (§4.4, §11.1; R43) | Path and revision landed an agent's write in the wrong note 12 of 12 times when another note took the path with identical bytes |
| **Identity rules E1–E8** in the sync module; holds, resolutions and confirmed deletes in the log (§7; R48) | 611 misdirected references when ids were resolved from bindings; 31 instead of 23 misdirects with device-local holds |
| **Carrier mode carries no Markdown operations** (§7; R48) | The carrier already moved the files |
| **The safe write route** named and measured on 1.15.1; Obsidian open without the bridge makes writes proposals (§4.6; R49) | Obsidian's plain route moved unsaved typing into another paragraph 10 of 10 |
| **The plugin is a bridge**: no hooks, renames through Obsidian, proposals when link updates are off (§9; R47) | `renameFile` stalled behind a dialog for minutes with link updates off |
| **Attention** without the `candidate` class and the absence default; `id` and `missing` classes (§4.8) | No arrivals; no Markdown deletes in the carrier log |
| **API**: `navigate`, `target`, `reference`, `rename`, `move`, `check`, `convert`; `create` takes a type and a title; `enroll` and `resolve` are gone (§11.1) | — |
| **git checkouts are checked for name collisions** first (§7) | A case-only pair made a branch switch delete a note on a case-insensitive Mac |

## Changes from revision 9 (in revision 10)

All answer the [fifth review round](../pages/23-review-response.md); the decisions (R26–R39) and the
amendments (F, S, L) are on Page 23 and in `proto/review5/`.

| Change | Why |
|---|---|
| **The write owner** (§4.6): exclusive registration, plans submitted over a local socket, open views saved in every host, refused-connection vs silent, deadlines, idempotency ids; view hosts (R34, S5–S7) | An independent engine garbled 163 of 300 trials under unsaved text; with the owner, 0 in every case |
| **Attention** (§4.8): one queue, classes, defaults that never log what nobody saw (R36, S8, S9) | A year of ordinary use raises about 26 items a month; the staged 30-day default deleted a record one device had only excluded |
| **The life of a record** in the API: `create`, `enroll`, `retype`, arrivals in core validation; `library()` and `install()` (R26, R31) | Sol 1, Fable F1, F6 |
| **Validation judges what a plan introduces**, and rewrites the body links it would retarget (R29, F13) | An unrelated draft link refused filing a source |
| **The graph uses PKF's resolver with bindings**; Obsidian's choice is a diagnostic (R28, R35) | Sol 4; r9 said the graph used Obsidian's rule |
| **Path changes are plans** with the `former` chain (§7, §8; R33, S1–S4) | 15 silent duplicates for 5 late edits under 0.9's rules; 0 in 200 histories with the chain |
| **A smaller kernel**: the `journal` module, one line per run; Canvas parsing in `media`; `evidence` a module of its own (R35, R37) | The kernel wrote a line per change into the file most likely to be open |
| **Egress**: area rules follow `projects` transitively; every MCP consumer is a destination, local or remote; scoped `apply` grants (R31, R38, R39) | Fable F7, Sol 7 |
| Appendix C: canonical JSON is RFC 8785 (JCS) (R39) | Sol: "canonical form" was named but not defined |
| The plugin's new-note row and owner row (§9) | PKF §12.4, §26 |

## Changes from revision 8 (in revision 9)

All come from the [real-world test run](../pages/21-real-world-tests.md) (`proto/real/`); the W-numbers
name the findings.

| Change | Why |
|---|---|
| **Directory syncs after every rename, source first; payloads fsynced before rename**; recovery tolerates torn engine files (W30, W31, W35, W36) | On btrfs acknowledged steps came back after power cuts (up to 85 of 243 states); with the rule, 0 of 3,946 |
| A Linux and an iCloud column in the capability table; file instances by inode plus generation or birth time; custody on the vault's volume; never link in a File Provider domain (W20, W21, W28) | Measured on Linux 7.2 and iCloud Drive |
| Holder evidence matches mappings by inode number; hidden processes noted (W29) | btrfs maps report another device; descriptors alone lost 5 of 5 |
| No engine state on FAT32 or exFAT, on any OS (W34) | Every power-loss variant lost acknowledged data there |
| `.part` recovery rule; event filtering for own segments; mobile write facts (W13–W16) | 23 kills on an iPhone never tore a final name |
| **Applied but unconfirmed**: `overwritten-after-apply` (W45, W48) | Typora overwrote engine changes 24 of 24; vim 454 of 675 |
| **Stable inventories** keyed on the git hint; inode changes are rewrites, not moves; placeholders scanned without download; scratch names and empty reads (W25, W39, W40, W47, W50) | Unguarded scans read half-written files and tripled review items; hashing would download every evicted file |
| The plugin's safety contract as verified: **save open views before `Vault.process`**; rename ownership with a 600 ms settle; `Vault.rename` for plainkeep renames; restore-id proposals; state outside the plugin folder; version gating on app, installer and platform; the phone's checkpoint on `visibilitychange` and its row budget (W1–W12, W17–W19) | Rule 1 as written garbled overlapping edits 30 of 30 |
| No iCloud adapter; iCloud's hidden conflict versions as siblings; git context in git's config; republication waits for git (W26, W27, W38, W43) | Measured on iCloud Drive and git |
| Backups published with flushes and verified on restore (W33) | 27 of 272 crash states lost a returned backup |
| The web host: `opfs-sahpool`, persistence shown, folder writes only in Chromium-based browsers, read-only import in Safari (W51) | Safari 27.2 |
| The Obsidian-profile resolver implements Obsidian's measured algorithm (W11) | 41 of 70 fixtures agree with PKF; the rest are now predicted |
| Privacy as engine policy: the **egress policy** (§5) replaces PKF's `sensitivity` key; the `work` module and profile renamed `action` (folded in on 28 Nov) | PKF 0.9 no longer classifies records; the policy matches any property, type or area link |
| `types()` and `check_type()`; agents and modules propose contract changes, a person applies them (folded in on 28 Nov with PKF 0.9's completed type library) | `proto/library/`: the §8.6 checks reproduced 8 collisions in the first 0.9 library and catch a copied type, a reused property with another datatype, a taken folder and a shadowed core key |

## Changes from revision 7 (in revision 8)

All answer the [fourth review](../pages/19-codex-review.md), as decided and tested in the
[response](../pages/19-review-response.md) and `proto/review4/`.

| Change | Why |
|---|---|
| **Retention by default**; holder evidence includes memory mappings; cleanup is a command; weak volumes never extend a file in place | A mapping wrote into a released file (5 of 5 lost); recovery on FAT mixed two writers' bytes |
| **Verified moves** and **post-validation by re-reading** touched files and names | A plan moved the wrong record and reported `done` |
| **One plan state machine across stores**: one row transaction, upstream or downstream file steps, payloads before acknowledgement, an outbox published as idempotent segments | A row committed while its file step was contested |
| **Agent runs** with receipts, derived status and revert | The other assistant's proposal, adopted |
| **Carrier mode owns bytes**; deletes from intent or adapters; operation uids; fork fencing; custody-based pruning | A one-file exclusion tombstoned everywhere; copied state made two chains; pruning lost a phone's rows |
| **Transition lineage**, retirement ceremony, successor, live transitions in managed mode only; **backups as pinned reads** | Offline rivals both activated; 27 of 120 backups were silently inconsistent |
| **Tables**: verification against the engine's own schema, repair, intake policy, status lookup, exact views, state outside replicated folders | No SQL client could use 0.7's inbox; a dropped guard survived recovery |
| **Public-only remote instances**, revocation memory outside the vault, side-effect receipts, schedules across daylight saving | A fresh instance leaked private text; a restore revived a revoked grant; a provider was called twice |
| The plugin's **safety contract**, version-gated; Excluded files only with consent | The real-app oracle covered less than r7 claimed |
| A **web host**; `context()`, `status()`, `runs()` in the editor API; a chunk index | The other assistant's proposals and the review's API gaps |

## Changes from revision 6 (in revision 7)

All answer the [third review](../pages/17-codex-review.md), as decided and tested in the
[response](../pages/17-review-response.md) and `proto/review3/`.

| Change | Why |
|---|---|
| **One custody protocol** for replace, remove, move and create; custody released only when unchanged, re-hashed, and held open by no process; late writes imported | An edit through a descriptor held across a relocation was lost in 8 of 10 cases; removal lost up to 391 of 1,500 saves; release by time lost 24 of 24 late writes |
| **Plans as dependency graphs**: rewrites held by id, suspension of dependents, rebase after a move, post-validation, *partial* outcomes | Link rewrites reached the wrong record in 5 of 5 cases, and the moved record lost its id |
| `mutate(step)` replaces `replace_if` and `remove_if`; a `Processes` host interface; the probe tests no-replace onto a free name; FAT32 and exFAT write in place and say so | Two fallbacks destroyed editor saves on FAT (up to 90 of 500); nothing can be both lossless and free of partial reads there |
| **The operation log** replaces the ledger and row segments; observation rules for absences; context from `.git/HEAD`; peer repair; membership and rejoin | A branch switch logged 100 tombstones; a late rename lost 50 of 50 notes; 35 of 1,000 histories diverged without peer repair |
| **Transitions** for relocation, renames, upgrades and backups, with per-member activation and acknowledged retirement | 0.6's random histories broke an invariant in 300 of 300; r7's in 0 of 2,640 |
| **Engine-only table writes**, the inbox, tokens, the name registry, the schema fingerprint; `dirty` and `seq` removed | A key change went unnoticed; the `NOCASE` index got names wrong both ways |
| **Grants at dispatch**, epochs computed from the log, provider configuration digests, an opt-in lease, taint per instance | A queued call ran after a revocation; per-call taint leaked through instance memory |
| Row editing only in the plugin's view; the phone promises *written*; plans with dependencies are proposals on a phone | Draft bytes reached every device through the carrier; the mobile adapter cannot flush or keep custody |
| Device state keyed by context; a dirty-path queue; freshness on request; the editor API with tokens, partial outcomes and scoped idempotency | The review's large-vault and editor findings |
| Text corrected where r6 contradicted itself: §4.4 no longer says "atomic rename", §7 no longer says "greatest body", §10 no longer calls requests grants, §6.1 no longer lets modules write under `plainkeep/` | The review's second pass |

## Changes from revision 5 (in revision 6)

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

## Changes from revision 4 (in revision 5)

| Change | Why |
|---|---|
| Every engine file moves: `vault.sqlite` to `.plainkeep/vault.sqlite`, `.pk/` to `.plainkeep/engine/`, `_sync/` to `plainkeep/sync/`, `_open/` to `plainkeep/open/` | PKF 0.5 §3: shared files in `plainkeep/`, device files in `.plainkeep/`, nothing else at the root |
| Module approvals become records in `plainkeep/modules/`; vault-wide settings stay in `plainkeep/vault.md` | Every copy, the phone included, must enforce the same grants; records merge like any other |
| Device id in `.plainkeep/engine/`; a foreign `.plainkeep/` is set aside and rebuilt | iCloud and Dropbox copy dot-folders; reusing another device's change counters loses data silently (PKF §18) |
| The knowledge module's linking type is `hub` (`hubs/`); its operation is "add to a hub" | PKF 0.5 renamed `map` to free the word for geographic maps |
| The plugin hides `plainkeep/`, excludes it from search, and opens Home on start | Obsidian has no setting that keeps a folder out of its explorer, and lists folders before files |

## Changes from revision 3 (in revision 4)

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

## Appendix C. The log wire format, version 1 (canonical JSON pinned in revision 10)

| Item | Rule |
|---|---|
| Canonical JSON | RFC 8785 (the JSON Canonicalization Scheme): UTF-8, no insignificant whitespace, object members sorted by their UTF-16 code units, numbers in the ECMAScript shortest form. PKF numbers in record values travel as strings, so no record value is passed through a binary float |
| Operation | One JSON object in canonical form (above): vault id, context id, member, counter, epoch, kind, record id, parts, causal context (uids), depth. Its uid is `member:counter:` + the first 16 hex characters of SHA-256 of its canonical bytes |
| Segment name | `<counter-start>-<counter-end>-<hash8>.pkj`, in `plainkeep/log/<member-id>/` |
| Segment body | JSON lines, one operation each, at most 1 MiB per operation and 8 MiB per segment, then a trailer `{"count", "sha256", "prev"}` where `prev` is the SHA-256 of the member's previous segment |
| Writing | As `<name>.part`: written, fsynced, renamed, and **its directory fsynced** before the segment counts as published and its outbox rows are marked. A host that cannot sync a directory, or a FAT32 or exFAT volume, writes the segment but does not call it durable. A reader ignores `.part` files and any segment whose trailer or name hash fails, and never stops on one; recovery deletes such a file and republishes it from the outbox under the same name. Without the directory sync, acknowledged segments were missing after simulated power cuts in 79 of 111 (ext4), 34 of 50 (XFS) and 93 of 124 (btrfs) states; with it, in none of 401 (W32) |
| Counters | Contiguous per member, starting at 1; a gap is requested from peers; two different operations for one counter are a fork |
| Checkpoint | A manifest (hash, coverage as counter ranges per member, chunk list) and chunks of at most 4 MB decoded, each a list of live values, removal context, tombstones, membership and revocations |
| Acknowledgement | `plainkeep/log/<member-id>/ack.json`: per member, the highest contiguous counter received, and the checkpoint hashes this member holds in custody |
