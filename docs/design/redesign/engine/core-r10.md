---
doc: core-r10
title: "Core r10 · plainkeep-core engine design"
kind: engine
status: superseded
superseded_by: core-r11
supersedes: core-r9
date: 2026-11-28
---
# Core r10 · plainkeep-core engine design

**Status:** superseded by [Core r11](core-r11.md) · **Date:** 28 Nov 2026 · **Supersedes:** [Core r9](core-r9.md)

**See also:** [PKF 0.10](../spec/pkf-0.10.md) · [Page 23 · Response to the fifth review](../pages/23-review-response.md) · [Page 24 · Format 0.10](https://claude.ai/artifact/S2JaVxqbJYks19rVGjJohR)

- Revision 3 answered the [first review](../pages/10-codex-review.md); revision 4 folded in the
  [verification run](../pages/11-verification-run.md); revision 5 moved every engine file into
  `plainkeep/` and `.plainkeep/`; revision 6 answered the [second review](../pages/15-codex-review.md);
  revision 7 redesigned writes, sync, transitions and tables after the [third](../pages/17-codex-review.md);
  revision 8 narrowed every promise after the [fourth](../pages/19-codex-review.md); revision 9 folded in
  the [real-world test run](../pages/21-real-world-tests.md).
- This revision answers the [fifth review round](../pages/23-review-response.md) and implements
  [PKF 0.10](../spec/pkf-0.10.md). Both reviewers judged the kernel–module–provider split the right
  foundation. What changes is what the kernel owns and how an ordinary day works:
  - **one write owner per context** (§4.6): while Obsidian runs with the plugin, every other engine (CLI,
    MCP, scheduler) submits its plans to the plugin, which alone can see unsaved text;
  - **the life of a record** (PKF §12) as engine calls: `create`, arrivals enrolled by one plan, `enroll`
    for batches, `retype` (§11.1);
  - **one attention queue** (§4.8) for everything that waits for a person, with defaults that never state what
    nobody saw;
  - **a path change is a plan** (§8), with the `former` chain, not a transition;
  - **a smaller kernel**: the journal becomes a module that writes one line per run; Canvas parsing moves to
    `media`; the graph uses one resolver, PKF's, with bindings (§4.1).
  §16 lists every change with the test behind it (`proto/review5/`).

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
| `proto/review5/` | Records from bytes, arrivals, naming, resolution without precedence and the plan gate (`files/`); path plans, the write owner and attention counts (`sync/`); the library and behaviour keys (`library/`) |

## 1. Purpose

One engine that every host embeds: the CLI, the Obsidian plugin, your own multi-window app, agents
(through the CLI or MCP) and the scheduler. It reads, validates, indexes, searches and changes a
vault, in Markdown files (and, with the `tables` capability, SQLite rows), and keeps copies of a vault in step. Hosts supply file
mutations, events, a clock, a lock, a database handle and, where they can, who holds a file open. Everything else is the engine's.

## 2. Layers

```
format (Core + profiles, with test vectors)
   │ implemented by
kernel ── record stores · commit coordinator · index · graph · core validation · module host · jobs
   ▲ used by                                     │ supplied by
modules ── knowledge · evidence · media · action · journal · capture · search · semantic · ai-assist · schedule · sync · bridge · interop
   │ use                                         host interface: Store · Events · Clock · Lock · Database · Processes
providers ── embedding · language model · remote · format · extractor
```

Dependency rules:
- The kernel imports nothing but the host interface.
- Modules use only the kernel's public API, never each other; dependencies are declared and served
  through the kernel.
- Providers know nothing about vaults.
- Hosts and products sit outside all of it.

**What the kernel owns** is what every vault needs: the codec, the record stores, plans and custody,
the index and graph, Files and Typed validation (PKF Parts I and II, including the behaviour keys and
arrivals), the module host, the write owner and the attention queue. **What moved out in this revision**:
the journal writer, now the `journal` module, which subscribes to committed plans and writes one line per
run (PKF §25); JSON Canvas parsing, now a `media` part reader (PKF §24); and Obsidian's resolver, now a
diagnostic of the `obsidian` convention: the kernel graph resolves by PKF alone (PKF §9). Earlier
revisions moved knowledge operations and gates, freshness and review into `knowledge` and workflows into
`schedule`. The kernel's write API is generic: plans of `put`, `create`, `delete`, `move` and `put_file`
steps (§4.4).

## 3. Context

- **Obsidian is a host, not a dependency.** Its CLI needs the app running and is closed source, so
  the engine never depends on it. The engine uses it in tests, as an oracle for link resolution (§9).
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
| Codec | PKF §6–7: the strict header grammar, the canonical form, the content hash and the revision. It must pass the shared vectors; it is contract-independent |
| Record stores | `files`, and with the `tables` capability `table`, behind one interface (§4.3) |
| Commit coordinator | The writer lock, plans, custody, recovery (§4.4) |
| Index | The metadata cache: a projection of both stores, rebuildable, never authoritative (§4.7) |
| Graph and lookup | Links by PKF's resolution (PKF §9), with **bindings**: each link's last target id, so a change that makes a link ambiguous or point elsewhere is reported (`became-ambiguous`, `retargeted`) with a repair; backlinks, relation inverses, part links from module readers |
| Core validation | PKF Files and Typed conformance, incrementally: membership from bytes, arrivals, contracts and their checks (`check_type`), the behaviour keys (PKF §19). A plan is judged by the faults it introduces (PKF §12.6). Convention rules come from the modules that implement them |
| Module host and jobs | Loads modules, enforces their grants, runs bounded, cancellable, idempotent jobs (§6) |
| Write owner | One per context: who may apply plans while an editor host is open (§4.6) |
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
| CLI, own app (native) | Custody and the plan state machine (§4.4) | `flock` on `.plainkeep/engine/<context>/writer.lock` | rusqlite, with the guard function registered (PKF §28.2) |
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
or its native plugin), so a phone promises a save is *written*, not *durable* (PKF §27.7): a kill does not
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
- **Table.** One row per record in `vault.sqlite`, written only by the engine's connection (PKF §28.2),
  every change checked against its token. Other tools' writes arrive through `pk_inbox` and become plans.
- **Exactly one authority per record.** `pkf_meta` decides which store holds a type's records. The same id
  in both stores outside a transition is `duplicate-id`, never silently merged.

### 4.4 Plans, custody and runs

Every change, from a person, an agent, the inbox, a module or a transition, is a **plan**: a graph of
steps. Each step is one record or file operation with the token it was planned against, and names the
steps it depends on. A link rewrite means "every link in this file that reaches id X names X"; it records
the id, not the text.

**The plan state machine.** One journal (`plans.sqlite`) drives every plan through the same states, and
recovery replays it idempotently.
1. **Lock** the writer lease for this context, and **recover** any unfinished plan.
2. **Validate** the plan on its result in memory: the Files and Typed faults it **introduces**, on the
   records it writes and on any other record's typed relations (PKF §12.6), the gates of enabled modules, every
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
| A rename made in Obsidian | Same `id` at a new path | A `move` from an integrated writer; the `.base` links Obsidian leaves are proposed after Obsidian's writes have settled (§9) |
| **Typora** (replaces the file on save; overwrites an external change made less than about a second before its save) | Index update from bytes; the applied-change check (§4.4) | An engine change Typora overwrote is an `overwritten-after-apply` review item, never silent |
| **VS Code family** (saves in place; refuses to save over a newer file) | Index update; an empty read is re-read after a settle interval | A conflict the person resolves in the editor; the engine sees the result as an ordinary edit, or `overwritten-after-apply` if *Overwrite* was chosen |
| Finder, vim, other editors | Index update from the file's bytes, **from stable inventories only** (§4.7) | In carrier mode the carrier owns the bytes; a concurrent value becomes a sibling, never an overwrite; a vim save over a plan's payload imports the payload as a candidate and the plan is `partial` |
| A writer holding a file open after custody | The retained file changes | Imported as a candidate value |
| A SQL tool writing a row | The guard refuses it before it runs | The tool writes through `pk_inbox` |
| A tool that changes the schema | Verification against the engine's own Appendix B | Read-only until repair |
| `git checkout`, `reset`, `stash`, `rebase`, `merge`, `sparse-checkout`, `clean` | The context id, then the git hint (§4.7); scans wait while `index.lock` exists | Absences are review items labelled `git-change`; nothing is deleted. `git clean` takes no lock and changes no hint, so its removals are ordinary absences |
| A sync service removing a file | Carrier mode: a review item; managed mode: PKF §27.4 | Never an inferred delete in carrier mode |
| iCloud keeping a conflict as a hidden version | The item's unresolved-conflicts flag on an attribute change (§7) | Imported as a sibling held in custody, then resolved |

### 4.6 The write owner

Any number of processes may embed the engine and read. **Writes in a context have one owner at a time**,
because only an editor host can see unsaved text: an independent engine writing through the writer lease
while Obsidian held unsaved text garbled 163 of 300 trials (every overlap); routed through the plugin, 0 (156
refused with a sibling draft, 144 applied). Tested in `proto/review5/sync/` (S5–S7), 300 trials per case:
0 garbled, 0 lost, 0 applied twice, for a healthy owner, a crash, a hang, a registration race and an owner
that exits mid-plan.
- **Registration.** An editor host (the Obsidian plugin on desktop) registers as the owner by an **exclusive
  create**, made while holding the writer lease, of a registration in device state naming its local socket.
  The listener lives in the editor host itself, not in its engine child process. A second editor host
  registers as a **view host**.
- **Submitting.** Every other engine (CLI, MCP server, scheduler, a second window) submits plans to the owner
  over the socket and reads freely. Before applying a step to a file, the owner saves the open views of that
  file in every registered host (PKF §26); a host that does not answer makes the step a proposal.
- **Liveness** (S5). A refused connection means there is no owner: the engine, holding the writer lease,
  checks again, removes the registration and proceeds by itself. An owner that accepts the connection but
  does not answer within the wait is **silent**: the plan becomes a proposal. A heartbeat only says how long to
  wait. (As first staged, "registered but silent" covered a crashed owner too, and every write became a
  proposal until Obsidian restarted; treating a stale heartbeat as "gone" let an engine write under a frozen
  Obsidian, 94 of 300 garbled.)
- **Deadlines and idempotency** (S6, S7). A submitted plan carries a deadline; an owner that reaches it later
  drops it and answers `expired`, and the proposal is the only outcome (as staged, an owner that woke up
  applied 55 plans that had already become proposals). Requests carry an idempotency id journaled with the
  plan: a client whose socket closes resubmits the same id, and whichever engine takes the lease next first
  recovers the unfinished plan from the shared journal (without it, a journal line was appended twice in 300
  of 300).
- **No owner.** An engine takes the writer lease itself and applies the plan through custody (§4.4). **Obsidian
  running without the plugin** is the gap this cannot close: the engine cannot see that Obsidian has a note
  open. As a mitigation (untested), with no owner registered an engine refuses direct writes to the files
  Obsidian's `workspace.json` lists as open, and makes them proposals.
- On a phone there is one process, the plugin, which is always the owner.

### 4.7 Index

- A projection in the context's `index.sqlite`: records, links (with PKF resolution results: `ambiguous`,
  `needs-path` and the rest), properties, full-text rows and the **chunk index**. It can always be rebuilt.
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
  id for renames that arrive through a carrier (W40).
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
  indexed as records; an empty or missing file is re-read after a settle interval before any decision
  (PKF §14, W47).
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

**One queue holds everything that waits for a person**, from every module and every host:
`attention(filter)` and `act(item, action)` in the editor API (§11.1), the plugin's attention view and the
CLI's `review`. Each item has a **class**, a subject (records, paths, a plan or a run), the evidence, the
actions it allows and a **default action**.

| Class | Raised by | Default |
|---|---|---|
| `absence` | A file missing in carrier mode (PKF §27.4) | After 30 days, *stays deleted*, only if no other member has reported the record present since; otherwise the item closes and logs nothing (PKF §27.9) |
| `conflict` | Siblings (PKF §27.6), `overwritten-after-apply` (§4.4) | After 30 days unanswered the item closes and logs nothing; the shown version stays shown, the sibling stays in custody. No default logs a `resolve` |
| `duplicate-id` | Two files with one id, after a hold of four scans (PKF §12.1, §27.8) | None: confirming gives the copies new ids |
| `candidate` | `stray-new`, `import-subfolder`, bursts, adopted files (PKF §12.4–12.5) | A previewed batch enrollment, applied only when the person accepts |
| `link` | `became-ambiguous`, `retargeted` (PKF §9) | The path-form repair, as a proposal |
| `fault` | `id-lost`, `unparseable`, `type-absent`, `misplaced`, `changed-after-<status>`, `append-only-changed`, `duplicate-<key>` | A repair preview where one exists |
| `plan` | Partial and contested plans, expired submissions, proposals from modules and agents (§4.4, §4.6) | None |
| `retention` | Custody past its policy, unverified releases (§4.4) | None |

Measured over a year of ordinary carrier use (`proto/review5/sync/`, about 400 records, a person answering
weekly), on the main desktop per month: 4.0 absences, 22.0 conflict items on 14.8 records, 0.1 duplicate
ids; with weekly answers the queue stays at 0–5 open. With nobody answering, the two safe defaults keep it at
3–5 absences and 5–40 conflicts instead of 41 and 163 by year end, and delete nothing a member still had.
A module never keeps a review list of its own; it raises items here.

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
  **egress policy** allows. The policy belongs to the engine, not the format (PKF §13.3): rules a person
  sets, kept with the grants, that withhold records by any property, type, area link or path (for
  example everything linked to `health`, or tagged `private`). **An area rule follows `projects` links
  transitively**: a project that names `health` as its area, and its tasks, are withheld with it (PKF §25).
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
- contribute validators for a profile;
- contribute part readers (link and text extraction for a file format);
- keep device state in `.plainkeep/engine/<context>/<module>/`, and state every copy needs as records
  of the module's own types, or as operations in the log. **Nothing else goes under `plainkeep/`**
  (PKF §3.1);
- use providers.

A module never writes files or rows itself. Every record it writes carries `generated_by` and
`derived_from`, written by the kernel from what the module actually read (PKF §13.1).

### 6.2 Manifest and grants

```yaml
name: semantic-search
version: 0.1.0
kernel_api: ">=1,<2"
implements_profiles: []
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
`types/`. A change that moves records is a path plan (PKF §20), previewed, whoever makes it. A person editing
`types/` by hand is an outside edit (§4.5): the contract is checked, and used only if it passes.

**Scoped apply.** A person may grant a module or an agent `apply` for one scope instead of proposing: the
records a hub links (an LLM wiki's index, PKF §22.3), one collection, or one project's records. Everything
outside the scope stays a proposal.

**Requests sync; grants do not.** `plainkeep/modules/<name>.md` is a request every copy sees; it grants
nothing (PKF §13.4). An effective grant lives in the context's `grants.sqlite`, is made by a local person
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
from a withheld record is withheld too, exports and publishing included (PKF §31).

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
| knowledge | The `knowledge` convention: operations (extend, confirm, supersede, link, add to a hub), claims and their gates, citations and drift, freshness, the LLM-wiki recipe (PKF §22.3), themes | none (semantic gate when semantic-search is on) | propose or apply | rebuildable |
| evidence | The `evidence` convention: reviews and their projections, corrections, redactions, purge (PKF §23) | none | propose | rebuildable |
| media | The `media` convention: seals, captured files, derived data with provenance and the re-extraction rule (PKF §24), previews, part readers (tldraw, Excalidraw JSON, SQLite schema, EPUB, STL) | extractor | propose | rebuildable |
| capture | Turns a bundle from a share sheet or extension (URL, HTML, selection, files) into a source record with twins | extractor | apply (new records only) | none |
| action | The `action` convention: recurrence, periods, due and overdue (PKF §25) | none | apply | none |
| journal | One line per run in the day's entry (PKF §25); optional | none | apply (the day's entry only) | none |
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
- create records with deterministic ids from their `external_ids` (PKF §13.2), so re-running, or two
  offline devices importing the same item, never duplicates;
- keep cursors as durable state;
- write through plans;
- never transmit (outbound actions produce drafts).

## 7. The sync module

PKF's `replication` profile fixes what copies record and how operations combine (PKF §27). This module
moves them and decides when an observation may become an operation.

- **Managed mode** (`files_sync: plainkeep`): one causal log for everything, and file bytes as
  content-addressed objects, fetched lazily and verified by size and digest. An absence can become a
  delete under PKF §27.4's managed rules, carrying the context of when it was first seen.
- **Carrier mode** (`files_sync: carrier`): the carrier owns file bytes. Arrivals update the index and
  never become log operations; the log carries intent and rows. A missing file is a review item. Deletes
  come from the engine, the plugin's view of Obsidian's own delete event, or a **carrier adapter** with
  authoritative deletion events (an adapter pairs rename halves, consults the carrier's own index before
  calling a removal a delete, and collapses a mass removal into one review item). Carrier conflict files
  become siblings held in custody.
- **Path plans** (PKF §27.8): every move carries the `former` chain; a late copy at a former path is a stray,
  an edit or a sibling by the hash recorded for that path; concurrent locations are resolved per collection;
  a copy the log does not explain yet is held four scans; a plan's outbox spans as many segments as it needs.
- **Operations by uid** (dot plus content hash), segments in the versioned wire format of Appendix C,
  idempotent republication, peer repair.
- **Forks** are fenced, never merged: two valid segments for one dot, segments under this member's id it
  never wrote, or a peer acknowledging more than this member has. The device rejoins as a new member and
  rebuilds its view. A machine-local marker outside the vault catches a restored state before it reuses
  a counter.
- **Checkpoints and custody**: a member holds a checkpoint durably before it takes custody, releases one
  only when it holds a newer one that covers it, and prunes segments once one durable active peer has
  custody of a covering checkpoint. Phones never act as custodians.
- **Membership**: joins fenced by the sponsor's accepted operations; retirement as a ceremony that fixes
  the retiree's frontier; rejoin as a new member after a fork, a restore or a retirement.
- **Context**: the portable context id travels in a small file that no carrier syncs; the lock key is the
  machine id plus the worktree path.
- **Transports**: SSH or a plainkeep server; the log folder itself carried by any sync service the user
  already has. The same folder is how the Obsidian plugin on a phone hands its operations to the others.
- **Losing sync state** costs no data: the device rejoins as a new member and rebuilds from the log,
  checkpoints and files.

- **iCloud Drive** (W26, W27): there is **no carrier adapter** for it. It exposes no authoritative per-file
  deletion events to an ordinary process (file events carry no actor, a metadata query over iCloud Drive
  returns nothing, and the system log is not an interface), so on iCloud every missing file is a review
  item, and a rename event alone (a Finder delete is a move into iCloud's trash) is never a delete. When an
  attribute-change event arrives for a record, the module reads three keys of the item: *has unresolved
  conflicts* (import each hidden version as a sibling held in custody, then mark it resolved),
  *excluded from sync* (warn: on other devices this is a deletion), and *dataless*.
- **git** (W38, W43): the portable context id lives where PKF §3.2 says (`branch.<name>.plainkeepContext`),
  and in a linked worktree the git directory is found through the `.git` file. Republishing a vanished own
  segment **waits while git may restore it**: a stash entry, or an operation in progress (republishing
  during `git stash -u` made `git stash pop` refuse). Open question: a git adapter that treats `D` entries
  of `git diff --name-status` between the old and new commit of the **same** branch (a pull, a merge) as
  authoritative deletions and `R` entries as moves, under the mass limit.
- **Tested against real hosts** (`proto/real/`): git as a carrier through 23 scenarios (branch switches,
  `reset --hard`, stash, rebase and merge conflicts, sparse and linked worktrees, `clean`, a second clone),
  with 0 replicated deletes, 0 reassigned ids and 0 bytes touched by scans; iCloud's capabilities,
  exclusions, placeholders and conflicts as in §4.2 and §4.7. A change or delete arriving from another
  device through iCloud was not observed.

**Tested** (`proto/review4/sync/`), each failure reproduced on 0.7 first:

| Case | 0.7 | r8 |
|---|---|---|
| One replica's carrier excludes one file | Tombstoned on all three replicas | 0 deletes; one review item on that replica |
| A copied or rolled-back `.plainkeep/` | Two valid chains under one dot; digests called them equal | Set aside, or the fork fenced and the device rejoined; every write kept |
| A phone's checkpoint lost after peers pruned | 250 of 250 rows lost | 0 lost with custody before pruning |
| Carrier arrivals logged as `put` | A value lost in 60 of 200 trials | 0 arrival operations, 0 values lost |
| 3,000 random histories, both modes (rewinds, power losses, phone kills, branch switches, git resets) | — | 0 violations; 157 forks, all fenced; tens of thousands of segments pruned (0.7's histories pruned 16) |

Reported, not hidden: values written but never received by any peer before their device was lost (117
and 91 in the two modes), and 13 and 9 losses that need two faults at once. Carrier mode's measured cost
is about 2.4 review items per history with four Finder deletes, and over a year of ordinary use about 26
attention items a month (§4.8).

## 8. Tables, transitions and backups

**Tables** follow PKF §28 and PKF Appendix B. The engine verifies the schema against its own copy of
that appendix on open (before registering `write_through_pk_inbox` as an innocuous function) and whenever
`schema_version` moves during a write; repair builds a fresh database and raises the epoch. The inbox is
drained as plans under the local intake policy (off by default); results go to the same row and to
`pk_status`. Measured: 6 reproduced 0.7 failures, then 24 inbox vectors with no wrong result, revision
and id vectors identical in Python and Node, all tampering cases refused at open, and `SQLITE_INNOCUOUS`
working in Rust with `trusted_schema` off. The database lives outside any folder a sync service replicates
(PKF §3.2) and uses WAL.

**Path changes are plans**, not transitions (PKF §20, §27.8). Measured (`proto/review5/sync/`): 0.9's
rules applied to plain moves left 15 silent duplicate ids for 5 late edits, and a transition with one silent
member stayed unadmitted for 300 of 300 rounds; with the `former` chain, 200 random histories had 0
violations, 0 silent duplicates and 0 misplaced records.

**Transitions** (files ↔ rows, format upgrades) follow PKF §29: one lineage per vault, admission by promises read back from each member's
log, the tie rule (admitted first, then the lower id), a successor (the lowest-named cohort member) after a
retirement ceremony, activation by recomputing the target state from the operations up to the frontier,
so live transitions run in managed mode only. In carrier mode the engine converts: exclusive cutover,
then export and verify, then the new projection. Measured (`proto/review4/transitions/`): 1,000 random
histories, 333 abort-heavy ones and 480 with crashes at all 12 phases had 0 violations, where 0.7's rules
broke 154 of 300; the cutover-first conversion converted 45 of 45 under a steady writer with nothing lost.

**Backups** follow PKF §31.1: a pin after catch-up, captures verified against the pinned index hash,
content-addressed retries, a loud failure after a bounded number of retries, and a new member identity on
restore. Measured: 240 backups under adversarial writers gave 209 consistent restores, 31 loud failures
and 0 silent inconsistencies, against 27 silent ones in 120 under 0.7's signature check. `clonefile` is
no faster than a copy for notes (1.03 s against 1.00 s for 10,000) and 27 times faster for large files. **A finished backup is published like a segment** (W33): every captured file and directory
fsynced, the attempt folder renamed to its final name, the parent fsynced; without the flushes, a returned
backup was missing after a simulated power cut in 27 of 272 states, once present under its final name
without verifying; with them, in none of 861. A restore verifies the manifest before trusting a backup.

## 9. The Obsidian host and plugin

**The safety contract**, verified in the real app (`proto/real/obsidian-mac/`, `proto/real/iphone/`) on
**Obsidian 1.14.4 and 1.15.1, both on installer 1.14.4, macOS desktop**, and on Obsidian 1.15.1 on an
iPhone. The plugin pins its capability tests to the **app version, the installer version and the
platform** (read from `apiVersion` and the installer's version); on any other combination it keeps
browsing, validation and export working and **gates automatic changes** until the tests pass (W12).

| Situation | Rule | Evidence |
|---|---|---|
| A note is open, possibly with unsaved text, or in a second pane | The editor buffer and the file on disk are two versions, and `Vault.process` reads the file, not the buffer; Obsidian then merges its result into a dirty editor. So a change to an open note **first saves every open view of that file** (`MarkdownView.save()`), then applies one narrowly scoped `Vault.process` transform that checks its precondition (the token) inside the callback, routed by the plugin itself. A failed precondition is a refusal with a sibling draft. The native engine never writes an open note directly. The plugin never uses `vault.modify` after a read, nor `processFrontMatter` on PKF records (W1, W2) | Without saving first, overlapping edits were garbled 30 of 30; with it, refused 40 of 40 and the others applied 40 of 40; `vault.modify` after a stale read lost the user's text 10 of 10 |
| A rename made in Obsidian | Capture inbound ids first and let Obsidian rewrite: it covers Markdown bodies, headers, canvases and Excalidraw text elements, not `.base` files. **Verify only after the new path appears in `resolvedLinks` and no file has been written for 600 ms** (Canvas saves about 500 ms after the rename), then propose the rest (`.base` files) (W3) | 12 of 12 renames; every `.base` left behind |
| A rename made by plainkeep | Check open buffers first; use `Vault.rename`, never `FileManager.renameFile` (which starts Obsidian's own rewrite); rewrite Markdown links with narrow transforms; leave canvas file nodes to Obsidian's Canvas, which updates them on every vault rename, and patch canvas text nodes only after that write has landed; verify afterwards. Never a second automatic rewrite of the same span, and no sibling draft for a refusal that only means the link is already correct (W4) | Canvases got two writers in 8 of 8 before this rule; a narrow rewrite kept a big number that a header rewrite would have corrupted, 12 of 12 |
| Properties, Bases cells, Linter, Templater, DataviewJS, another sync plugin rewrite a file | External writers. A presentation-only change causes no churn and no write-back. A removed or duplicated `id`, a coerced property, a moved anchor (compared by its own section's folded key) or a changed sealed section keeps the incoming bytes and raises a diagnostic naming the writer's rule; **an id changed under a known record** (a Templater insertion replaces it with the template's) **also becomes a proposal to restore it**; a writer that adds keys outside the key grammar (Linter's timestamp rule writes `date created:`) makes the record unreadable, and the diagnostic says so. Templates get fresh ids when the note is enrolled. DataviewJS and Templater scripts are host code outside the module sandbox. One byte carrier per context (W5, W7) | Properties and Bases changed only the edited value, 7 of 7; Templater replaced an id and was caught; fresh ids 3 of 3; Dataview wrote nothing |
| Canvas, Excalidraw, Bases | Canvas is a whole-document value: **opening one rewrites its bytes**, moving a node reorders it, unknown keys survive. An Excalidraw rename is complete when the scene reopens with the new link; patching `## Text Elements` is enough, because Excalidraw rebuilds its text elements from it on load. Bases evaluated in the portable subset only, other views left native (W8) | Excalidraw 5 of 5 |
| The phone suspends | `visibilitychange: hidden` (it fires after blur; `pagehide` and `freeze` never fire on iOS) starts the checkpoint at once; the save status shown is the awaited one; unsaved drafts are shown explicitly (W17) | An 8 MB segment was done 199 ms after hidden |
| The plugin is disabled, re-enabled, uninstalled; Obsidian updates | On unload, listeners, intervals, workers, commands and explorer styling are removed. **Proposals, drafts and recovery state live outside the plugin folder**, in device state, because uninstalling deletes that folder and its `data.json` (W9). A new Obsidian version is untrusted until the capability tests pass | 5 cycles, nothing left behind; uninstall deleted `data.json` |
| A new note (Cmd+N, a click on a link to a page not yet written) | The file **arrives** (PKF §12.4): the plugin holds it while it is open with a placeholder name, then enrolls it with its type, names it from its title, keeps the former name as an alias and rewrites the links that named it (`[[kitchen-plan\|Kitchen plan]]`). The plugin also offers **New record** (type, title, template), which needs no rename. `init`, with consent, sets the new-note location to the inbox folder, turns the inline title off and lists the template folder as unmanaged (PKF §26) | `proto/review5/files/`: 24 record tests; the real-app timing is untested |
| The plugin is the write owner | It registers as the context's owner and listens on a local socket; the CLI, the MCP server and the scheduler submit their plans to it, and it saves open views before each step (§4.6) | `proto/review5/sync/`: 0 garbled in 300 trials per case; a real socket in Obsidian is untested |
| `plainkeep/` is hidden | A reversible, CSS-only preference with a reveal command; Excluded files only with consent, and the plugin says what it does: search and the graph drop the folder, the switcher demotes it, link suggestions still offer it (W10); a hiding failure leaves a visible folder and changes nothing else | Verified both ways |

**Table collections**, invisible to Obsidian's core, get record, grid, table and board views, search and a
switcher covering both encodings, and a backlinks panel from the engine's graph. Rows are edited only in
the plugin's own editor view.

**On a phone**: rows are read from an in-memory SQLite built from checkpoint chunks applied row by row
plus every retained operation outside their coverage. **The image has a row budget**, checked before it
is built: about 2.5–3.5 KB per row with FTS5 (about 100 MB for 30,000 rows), 35 MB without; above the
budget the phone searches without FTS5 (W18). SQLite with FTS5 loads on the phone from a copy shipped with
the plugin (W19). Edits become log segments written aside (§4.2); the plugin filters the file events its
own segments cause; a save is shown as *written*, *received* or *checkpointed*, never *durable*; plans with
dependent steps become proposals for a desktop; a phone that finds its own log went backwards rejoins as a
new member; nothing relies on IndexedDB or OPFS surviving.

**Still to verify with a person**: human-speed typing and input methods (CJK composition) during a
save-then-process, mouse edits in Canvas and the Properties panel, other sync plugins as competing
writers, Windows and Linux desktops, Android.

## 10. Cross-cutting engineering

| Concern | Decision |
|---|---|
| Configuration | Shared, in `plainkeep/`: the manifest, module requests, members and transitions. Device-only: grants, providers, credential references, and the revocation memory, which lives outside the vault |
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
| MCP server | Through the CLI or a binding; submits plans to the write owner when one is registered (§4.6) | Search, context, create, retype, plan, validate, attention, runs, types (list, check, install, propose) |
| Agent with nothing installed | — | Writes plan JSON, or a `pk_inbox` row |
| Scheduler | — | Calls the CLI's due-workflow command |

### 11.1 The editor API

| Call | Meaning |
|---|---|
| `snapshot(scope?, min_freshness?)` | A consistent read view with its token and watermark; with `min_freshness`, it waits for an inventory of the scope newer than the request (§4.7). During a partial plan it shows only the committed steps, and the plan's state |
| `resolve(link, from)` | A target, `ambiguous` with candidates, or `missing` with a reason, plus warnings; under the `obsidian` profile, what Obsidian would show, computed with Obsidian's measured algorithm (PKF §26, W11) |
| `query(filter, page)` | Records and rows, paginated by a cursor bound to its snapshot |
| `context(scope, token_budget)` | Chunks (§4.7) for an agent: sections with their selectors, ids and token estimates |
| `subscribe(since)` | A resumable stream, ordered per record, with a `gap` event and a handoff from a snapshot |
| `create(type, title, body?, fields?)` | PKF §12.3: id, slug and path chosen by the engine, the template applied, required fields asked for |
| `enroll(paths, preview_tokens?)` | PKF §12.5: without tokens, a pure preview of the batch; with them, the batch, refused per file when its bytes changed |
| `retype(id, type, kind?, status?)` | PKF §12.7: one plan; refused for a record in a frozen status |
| `attention(filter?)`, `act(item, action)` | The queue (§4.8): items with their class, evidence, actions and default |
| `library()`, `install(type)` | The catalogue's types and packs, and installing one as the vault's own copy (PKF §21); an upstream change as a diff |
| `preview(plan)` | The effect of a plan before it runs, including which steps could be contested and the rendered payloads |
| `commit(plan, run?)` | Applies a plan; returns `done`, `partial` (persisted, with recovery details) or a refusal |
| `status(operation)` | The persistent outcome of an operation: applied, refused or unknown (the inbox's `pk_status` is the same lookup for SQL tools) |
| `runs()`, `revert(run)` | Agent runs with their derived status; revert as a compensating plan |
| `conflicts(id)`, `resolve_conflict(id, value, seen)` | Siblings and the explicit resolution |
| `capabilities()` | What this host and volume can promise |
| `types()` | Every contract in the vault, with its `## Meaning`, `## Not this` and `## Template` and the number of records it has: what an agent reads before choosing a type or proposing one |
| `check_type(contract)` | The PKF §20 checks for a new or changed contract: errors (collisions, shared property datatypes, paths, behaviour keys, a template with an id) and warnings (absent types and neighbours, near-duplicates), and for a change, the records it would move or leave invalid and whether its folder is free to activate |

- **Tokens** carry the id, revision, placement and epoch, and a plan's preconditions include the causal
  bases and name claims it depends on.
- **Idempotency keys** are scoped to a principal and an operation; across devices, deterministic ids
  prevent duplicate creates.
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
- **The conformance suite** (PKF §32) is the contract, with the Files kit and its two independent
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
- **The Obsidian oracle** compares link graphs and Bases result sets with the real app.

## 14. Build plan

One developer with agents. Each milestone ends with tests that must pass, not with a feature list.

| # | Milestone | Exit tests | Prototype status (verification run) | Estimate |
|---|---|---|---|---|
| M0 | Spec Core and vectors; Rust codec with Python and WebAssembly builds | Rust, Python and JavaScript codecs agree on every vector and on the generated corpus; seal and link-resolution vectors | Done as a prototype. After the PKF 0.4 character rules, all codecs agree on 34 vectors and 190,000 generated inputs with 0 disagreements: Rust native, WebAssembly (70 KB) and PyO3 (367 MB/s), and JavaScript | 1 week |
| M1 | Kernel on files: custody store, plans, index with the dirty queue, validation, CLI (search, context, plan, apply) | Crash tests at every checkpoint on four file systems, including across implementations; editor-race and held-descriptor tests; 10k-note benchmark meets §4.7 with the one-flush policy as the default | Rust prototype meets every §4.7 target and passes the crash tests. Left: contract validation, the CLI, the FSEvents watcher and platform locks | 4–5 weeks |
| M2 | `knowledge` module (port of pk2), skill and MCP | pk2's 27 behavioural tests as conformance cases; labeled gate evaluation recorded | Unchanged | 3–4 weeks |
| M3 | Obsidian plugin on files, desktop and mobile, with arrivals and the write owner (§4.6, §9) | Oracle: identical link graph and `base:query` results on the fixtures; Obsidian write fixtures parse with unchanged hashes; `.base` links fixed after an Obsidian rename; writes through `Vault.process` under a live editor; the mobile path writes only segments | Oracle harness built and run against the real app; 13 differences turned into spec rules | 4–5 weeks |
| M4 | Optional capability: table store with the guard and inbox, transitions, SQL views, table views in the plugin | Transition histories and crash tests; foreign writes refused; 100k-record mixed-vault acceptance test | Rust: 100k rows index in 1.96 s; relocation of 20k records takes 8.5 s and 5.9 s with hashes verified | 3 weeks |
| M5 | Sync: the operation log over SSH and through a carrier, two machines and a phone, then object storage | The log histories ported to Rust; the two-machine scenarios rerun on the log; a real carrier and a real phone | Two real machines converge in 13 scenarios; four bugs fixed; state needs SQLite | 5–6 weeks |
| M6 | `media` and `capture` modules, extractors, previews | The media fit suite against real files; the extraction suite (CER, WER, determinism) with Vision, tesseract and whisper | Extraction suite built: 34 fixtures with ground truth, all engines measured | 3–4 weeks |
| M7 | Module ABI: first-party modules behind grants, then WebAssembly third-party | Over-budget and out-of-grant fixture modules are stopped while a commit completes | wasmtime prototype passes 15 tests, including host-time budgets and the outer timeout | 4–6 weeks |

That puts M0 to M5, a usable synced vault in files and rows on desktop and phone, at roughly five
months. M6 and M7 follow. The verification run retired the technical unknowns it covered. What is
left is engineering, and the risks listed in §15.

## 15. Open questions

| Question | Kind |
|---|---|
| Whether APFS and HFS+ need the directory syncs Linux needs; power loss on real disks and on macOS (no block-level logger) | test |
| A change or delete arriving from another device through iCloud Drive; Obsidian Sync, Syncthing and Dropbox as carriers | test |
| Windows (`ReplaceFileW`, NTFS change time, sharing modes) and Android | test |
| Human-speed typing, input methods and mouse edits in Obsidian; other sync plugins as competing writers | test with a person |
| A git carrier adapter for pulls and merges on one branch (§7) | design |
| Safari quit, private windows and WebKit's seven-day eviction for the web host; the web host on iOS | test |
| Two engines writing one vault at once | test |
| A 100,000-record mixed vault in Rust, with a cold cache | measurement |
| Authenticated members and actors | design |
| A gentler retirement for a lost phone when other members are offline | design |
| The plugin as write owner in the real app: a socket in Obsidian's desktop Node, its load order against restored views, Windows named pipes; Obsidian running without the plugin (§4.6) | test |
| Arrivals in the real app: the inline-title rename against enrollment, localised placeholder names, the core Templates plugin, what Obsidian shows for an ambiguous name and for `[[/root/path]]` | test |
| Real carriers renaming 50 or more files (Syncthing's rename detection, iCloud's `name 2.md`); burst limits (3 files in 5 s) are guesses | test |
| The cost of resolution without precedence on real adopted wikis (0.6% of generated outcomes became ambiguous; common names may be more) | measurement |
| Two devices naming two arrivals of one title differently (ids converge, names may not) | design |

Answered by the real-world run: SQLite with FTS5 loads on an iPhone from a copy shipped with the plugin;
the plugin safety contract holds on Obsidian 1.14.4 and 1.15.1 with the §9 changes; iCloud cannot have a
deletion adapter; FAT32 and exFAT cannot hold engine state.

## 16. Changes from revision 9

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
