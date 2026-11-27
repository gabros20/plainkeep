---
doc: page-17r
title: "Page 17 · Response to the third review"
kind: decision
status: record
folded_into: [pkf-0.7, core-r7]
date: 2026-11-27
---
# Page 17 · Response to the third review

**Status:** record, folded into [PKF 0.7](../spec/pkf-0.7.md) and [Core r7](../engine/core-r7.md) · **Date:** 27 Nov 2026

**See also:** [Page 17 · Third review (Codex, verbatim)](17-codex-review.md)

The third review found that 12 of the 13 fixes from the second round were only partly right, and it
reproduced new losses: an edit lost through a file held open across a relocation, a table index that
refuses names the format allows, a migration that overwrote an occupied path, and a schema upgrade
that fails. Read together, the findings do not point at thirteen separate holes. They point at five
places where 0.6 patched a symptom instead of fixing a mechanism. This round redesigns those
mechanisms. Nothing from 0.6 is kept because it already exists; several 0.6 mechanisms are removed.

Each decision below was tested in `proto/review3/` after the reviewer's failure was reproduced; the
result, and what each test changed, is recorded under the decision and in the table at the end.

Findings are cited as **S1–S13** (the second pass on the earlier thirteen, review §0) and **N1–N10**
(the new findings, review §2).

## Root causes

| # | Root cause in 0.6 | Findings it explains | Redesign |
|---|---|---|---|
| 1 | **Observations were treated as intent.** A missing file became a replicated deletion; old bytes were judged by equality; the shown body depended on a history nobody stored | N3, S4, S6, part of N1 | R1: one operation log with causal context; absence is an observation |
| 2 | **Each kind of file change had its own protocol.** Replace was an exchange, remove an unlink, create `O_EXCL`, relocation a trash folder, and a changeset applied its parts independently | N2, S1, S2 | R2: one custody protocol for every file mutation, and plans as dependency graphs |
| 3 | **Every bulk change had its own mechanism.** Relocation, type renames, format migrations and backups each coordinated (or failed to coordinate) on their own | N1, N4, S2, S12 | R3: one transition mechanism with epochs, inventories and acknowledged retirement |
| 4 | **Rows accepted outside writes and then tried to detect them.** `dirty`, `seq` and a trigger chased edits the schema could have refused; names were keyed by a SQLite collation the format does not use | N9, S8, S11, the `seq` upgrade failure | R5: an identity-first schema, engine-only writes, and an inbox for other tools |
| 5 | **Names, links and evidence were resolved by text.** A move, a reused name or a re-extraction could make a link or a citation point somewhere new | N6, N7, S9 | R6, R7: everything a plan or a citation depends on is held by id |

Two more decisions follow from the review without a shared root cause: privacy enforced where data
leaves (R8), and the phone's guarantees stated against what its host can do (R4). R9–R12 reshape the
standard, the information design and the editor API.

## What we keep, against the review

- **Placement by type stays the default.** The review proposes making type-based placement opt-in
  (N10, §3). That gives up the opinionated core: one predictable home per record is what lets a
  person, an agent and the engine agree on where a thing is. Instead, R10 adds the two escapes the
  review's scenarios need: packages that own member records (a manuscript with its chapters and
  figures), and adopted folders whose records are typed but never moved.
- **`.plainkeep/` stays inside the vault folder.** The review suggests runtime state outside the
  vault (§3). A vault folder that carries its own device state is what makes "copy the folder" a
  complete backup, and the location was a deliberate decision in 0.5. The part of the advice that
  holds is taken: state is keyed by **context** (worktree and branch), so a branch switch never
  reads another branch's state (R1).
- **The plugin hides `plainkeep/`.** The review now agrees, as a reversible preference.
- **Stock SQLite stays,** and text CRDTs stay deferred, as the review advises.

## Decisions

### R1 · One operation log; absence is an observation (N3, S4, S6, part of N1)

0.6 had three replicated structures (segments for rows, a ledger for deletions, files carried by a
service) and two ways of inferring intent (a missing file is a delete; old bytes are a revert). Both
inferences failed in the review: a branch switch logs real tombstones, and a legitimate restore of
old bytes matches an old ledger entry.

**The redesign.**
- **Every intent is an operation** in one append-only, per-replica **operation log**
  `plainkeep/log/<replica-id>/`: `put` (record parts), `create`, `move`, `delete`, `restore`,
  `resolve`, `revert` and `transition` (R3). The deletion ledger and the row segments are folded into
  it; there is one log, not two.
- **Every operation carries a dot and its causal context**: the dots of the values it supersedes.
  A delete names the revisions it deletes. A restore names the delete it undoes, so restoring the
  exact old bytes is unambiguous: it supersedes the tombstone, and every replica sees why.
- **Who carries what is unchanged in spirit** (D3 of round two held): in `files_sync: carrier`
  mode the service carries Markdown and asset bytes, and the log carries the intent operations
  (delete, restore, move, resolve, transition) for file records plus every operation for rows.
- **Absence is an observation, not an operation.** A file that is gone becomes a `delete` only when:
  1. the **context is stable**: the same worktree and branch (`.git/HEAD` unchanged), the volume
     mounted, and no placeholder or unavailable file for that record;
  2. the record's **id** is missing from a **complete inventory** of the vault (so a move delivered
     late by a carrier is a move, not a delete);
  3. the absence has **settled** across two scans and a settle period;
  4. it is not part of a **mass absence** (more than 20 records or 2% of the vault in one scan),
     which becomes one review item instead of many deletes.
  Otherwise the absence is shown as "missing" and nothing replicates.
- **Context.** Device state in `.plainkeep/` is keyed by context: the worktree folder, and the
  branch when the vault is a git repository. The log lives in the tree, so each branch carries its
  own log, and switching branch switches the log with it. A branch switch is a context change, never
  a batch of deletes.
- **The log is verifiable.** Segments are immutable, written aside and renamed (round two held), and
  each segment carries the hash of the replica's previous segment. A carrier that rewinds or drops a
  segment is detected, and the replica republishes it from its own state.
- **What a copy shows is computable.** Each value records its **depth**: one more than the deepest
  value it supersedes. A body with several concurrent values shows the deepest, and the greatest hash
  among equals. A person who fixes a typo in the shown version made a value one deeper than the
  version they saw, so they keep seeing their edit; no stored history of past choices is needed.

### R2 · One custody protocol for every file mutation; plans are graphs (N2, S1, S2)

0.6 gave each kind of change its own protocol and so left holes between them: deletes destroyed
bytes, `O_EXCL` exposed partial files, relocation removed a trash folder that a held file descriptor
was still writing into, and a changeset could apply link rewrites after the rename they depended on
was refused.

**The redesign.**
- **The engine never destroys a file it did not create in this operation.** Every replace, remove
  and move first takes the old file into **custody**: it is renamed into
  `.plainkeep/engine/custody/<operation>/` on the same volume, never unlinked. Where the volume has an
  atomic exchange (APFS, Linux), replace uses it and the displaced file goes into custody; elsewhere
  replace is two renames (old file into custody, then the new file into place with
  **no-replace**). Both give the same guarantee: **nothing is lost on any file system**. Only the
  visibility differs: without exchange, a reader can see the path absent for an instant.
- **Late writes are imported, not swept.** A file in custody is watched by signature
  `(size, mtime_ns, ctime_ns)`. It is released only when it has been unchanged for the retention
  period *and* its bytes still equal what the engine expected. If a held descriptor wrote into it
  after custody, the new bytes are imported as a **late write**: a candidate value against the
  revision it was based on. This is what closes the reviewer's lost edit during relocation.
- **Creating a file never exposes a partial file**: the bytes are written to a temporary, then
  renamed into place with no-replace (`renamex_np(RENAME_EXCL)`, `renameat2(RENAME_NOREPLACE)`,
  `MoveFileEx` without replace), or linked where hard links exist.
- **A changeset is a plan graph.** Each step names the steps it depends on (rewrite the links in X
  depends on "rename alpha to beta"). A rewrite stores the **id** of the record its link must reach,
  and is rendered at apply time. When a step is contested (its base moved, or its destination now
  exists), every step that depends on it is **suspended**, not applied; independent steps proceed;
  the plan is marked partial with a review item.
- **Post-validation.** After apply and after any recovery, the engine resolves every link the plan
  touched and checks it reaches the intended id. A link that would resolve to a different record is
  reported, never left silently retargeted.
- **One host-level mutation interface**, `mutate(plan)`, replaces `replace_if` and `remove_if`.
  Hosts that cannot keep custody (the mobile plugin, a WebAssembly build without a native file
  system) cannot apply plans with dependent steps: they submit them as proposals.

### R3 · One transition mechanism (N1, N4, S2, S12)

Relocating a collection, renaming a type, upgrading the format and taking a backup all change many
records' location or meaning at once. 0.6 coordinated each differently, and none of them across
replicas: a carrier could deliver a file's removal before the rows that replaced it, and an offline
old device kept writing through a migration.

**The redesign: a transition.**
- A transition is a record in `plainkeep/transitions/<id>.md` plus `transition` operations in the
  log. It carries: the new **epoch** of the vault, the **inventory** (every object the transition
  creates, with its hash), the **preconditions** (every source and every destination, with the
  revision or absence expected), and the **mapping** from old ids and paths to new ones.
- **Phases.**
  1. **Plan**: scan every reference, check every precondition (a destination that exists is a
     refusal before anything moves).
  2. **Stage**: write the new objects. Nothing is visible yet.
  3. **Activate on each replica independently**, only when every object in the inventory is present
     and verified there. Until then that replica keeps serving the old view.
  4. **Retire the old projection** only after every member replica has acknowledged activation.
     Until then, old files stay in place (a reader can still open them), and an edit made to them
     after activation is a **late edit**, imported through the mapping as a candidate against its
     base.
- **Projection removal is not deletion.** The paths a transition retires are listed in its
  inventory; a replica that sees them disappear knows it is not a delete (R1).
- **Writers are fenced by epoch.** Every operation carries the epoch it was made under. Operations
  from an older epoch that arrive after activation are late edits, mapped and imported; they never
  overwrite.
- **No clobber, rollback that never deletes.** Destinations are created with no-replace (R2);
  rollback restores sources from custody and removes only what the transition created.
- **Backup is a transition with no mapping.** It pins one epoch and one inventory covering files,
  rows, the log and the device state, so a restore recovers one consistent generation.
- **Encoding switches in carrier mode use the same phases.** The review asked for them to be
  disabled until a handoff existed; acknowledged retirement *is* the handoff. Until the tests below
  pass on a real carrier, the engine offers relocation in carrier mode only as an explicit
  conversion.

### R4 · The phone's guarantees match its host (N5, S5)

- **Snapshots are bounded chunks** (at most 4 MB each) with a manifest that lists each chunk's hash
  and the **coverage**: the set of dots the snapshot contains. A phone never writes one large file,
  which avoids Android's large-write hang and the carriers' file-size limits.
- **The loaded image** is the snapshot plus **every retained operation outside its coverage**, not
  only this device's unacknowledged ones. Peer receipt says nothing about what the loaded image
  contains; coverage does.
- **Four distinct states of a save**: written (renamed into place), durable (flushed, where the host
  can flush), received by a peer, covered by an acknowledged snapshot. The mobile plugin's adapter
  has no documented flush, so on a phone the engine promises "written", and says so.
- **Membership is explicit.** Members are listed in `plainkeep/members/`. Retirement is an operation.
  A retired replica that comes back bootstraps as a new member and imports its unpublished local
  operations as candidates.
- **Causal context** (R1) lets the phone tell a sequential overwrite from a concurrent sibling, so
  it no longer needs last-writer-wins.

### R5 · Tables: identity first, engine-only writes, an inbox (N9, S8, S11)

0.6 let any tool write rows and then tried to notice: `dirty`, `seq` and a trigger. The review
showed a key change that left `dirty = 0`, a global `NOCASE` index that rejected allowed names, and
an upgrade that failed on `seq`.

**The redesign.**
- **Identity is enforced by the schema.** `CHECK (json_extract(header, '$.id') = id)`, and the id of
  a row never changes.
- **Names are keyed by the engine**, not by a collation: `name_key` holds the NFC, full-case-folded
  slug (Unicode 15.0), `scope_key` holds the scope (empty for vault-unique types, the folder for
  folder-scoped ones), and the unique index is `(scope_key, name_key)`.
- **Only the engine writes `records`.** The triggers call a function that only the engine's
  connection registers. Any other connection can read everything, but its writes to `records` fail
  ("write through pk_inbox"). Other tools write by inserting into **`pk_inbox`**, which the engine
  validates and applies like any changeset, writing the result back to the inbox row.
- `dirty`, `seq` and the external-edit trigger are removed. There is nothing left to detect.
- **Records from other systems get deterministic ids**: an id derived from the vault id and the
  `system:id` pair. Two offline devices that import the same email create the same record, which
  then merges like any concurrent edit, instead of two records that each satisfy local uniqueness.
- **External side effects have one owner.** plainkeep only drafts outbound actions; a module that
  executes one (later) runs it on one designated replica, with a provider-issued deduplication key.
  Retry keys are scoped to a principal and an operation.

### R6 · Names, assets and links resolve to ids (N6, S8)

- **Each type declares its name scope**: `names: vault` (the default) or `names: folder`, replacing
  `qualified_names`. Links to folder-scoped records carry their path.
- **Assets follow their owner's scope.** Twins of a folder-scoped record are scoped to its folder,
  so `api/index.png` and `infra/index.png` coexist; links to them carry the path. Unowned assets in
  `attachments/` stay vault-unique.
- **Two resolution results.** PKF resolution returns one target, `ambiguous` or `missing`. The
  Obsidian profile additionally reports which file Obsidian would show. Conformance is judged on the
  PKF result; the difference is documented, not contradicted.
- **Plans hold ids** (R2), so a rename, a relocation or a collision can never silently retarget a
  link. A relocation collision is a precondition failure (R3), never a silent rename.
- **Aliases are released only after every member has acknowledged** that no link uses them, the same
  gate as snapshot compaction.

### R7 · Citations by id and selector; reviews as attestations (N7, S9)

- **A citation names its target three ways**: the wikilink (readable, rewritten on rename), the
  target's **id** (survives anything the wikilink does not), and a **selector**: the hash of the
  section's own text, plus an optional exact quote. The section's own text is defined once, with
  vectors, and the prototype and the spec compute it identically (they did not in 0.6).
- **Reviews are attestations**: append-only lines in `## Reviews`,
  `- 2026-11-27 · human:tamas · reviewed · vp1:3f2a9c1e5b7d0a42 ^r1a2b3`. The digest is over the
  **verification projection v1**, which is defined exactly: the canonical record without its
  append-only sections, without `## Reviews`, and without the keys the projection lists. A record is
  "reviewed" when its newest attestation's digest equals the current projection. `verified_rev`,
  `verified_by` and `verified_at` are removed.
- **Evidence can be corrected without editing a line**: a new line with `corrects:^id` or
  `redacts:^id` supersedes the display of the line it names. Lines still merge as a union.

### R8 · Privacy is enforced where data leaves (N8, S7)

- **Grants are checked at dispatch**, when a provider call actually runs, not when a job is queued.
  Every grant has an epoch; a revocation raises it, and queued calls made under an older epoch fail
  closed.
- **The kernel records provenance.** Every value a module writes (state, derived sections,
  embeddings) is tagged with the records the module read to produce it, so "derived from a private
  record" is a fact the kernel knows, not a claim the module makes.
- **Publishing computes the dependency closure**: embeds, assets, canvas backgrounds, transclusions
  and cached summaries. Anything private in the closure is refused with the path that reached it.
- **No row drafts in the shared tree.** The native-editor checkout in `plainkeep/open/` is removed:
  rows are edited in the plugin's own editor view, so draft bytes never reach a carrier.
- **Shared-vault privacy needs membership and actors** (R4's member list is the start). Until a
  managed replication with authenticated members exists, the spec says plainly that a
  carrier-synced vault is as private as its carrier.

### R9 · A smaller normative core

- The spec is reorganised as **PKF Files** (normative and small: layout, the header grammar, the
  canonical form, identity, the link grammar and resolver, conformance) plus **profiles**: Tables,
  Replication, Obsidian compatibility (versioned against an Obsidian version, with its fixture
  differences), knowledge, media and work.
- **The header grammar is PKF's own**, closed and listed, rather than "a strict subset of YAML":
  bare wikilinks in a header are not YAML. Canonical output stays valid YAML 1.2.
- **CommonMark is pinned** to 0.31.2.

### R10 · Placement: opinionated, with two escapes (N10, partly)

- **Packages own members.** A package type (`path: "{slug}/MAIN"`) may list `members: [chapter,
  scene]`; member records live inside the package folder at their own type's path, with their twins.
  A manuscript keeps its chapters, scenes and figures together and every record is still typed.
- **Adopted folders.** The manifest's `adopted` globs name folders whose Markdown is read as records
  (typed when the header has a type), validated and linked, but never moved or renamed by placement
  rules. Names there are folder-scoped. `unmanaged` stays for Markdown that is not records at all.
- **Paths use only stable properties.** A path template may use `{kind}` only when the contract
  declares the kind fixed; a status edit never moves a file.

### R11 · Large vaults: a dirty queue, freshness on request

- Reconcile works from a durable **dirty-path queue** and a commit cursor, with bounded full
  inventories only after a gap (watcher overflow, a context change, a restart without a resume
  token).
- The editor API's `snapshot(scope, min_freshness)` lets an agent require that the scope it plans
  over is fully reconciled; plans carry the snapshot token and are refused if the scope changed.
- A 100,000-record mixed vault is an acceptance test, measured cold, warm, after a gap and with
  concurrent writers.

### R12 · The editor API, specified

- **Write tokens**: every read returns, and every write takes, an opaque token holding the id, the
  revision, the placement and the epoch. One token replaces the separate revision, path and
  generation checks.
- **Snapshot tokens** for pagination; cursors live as long as their snapshot.
- **Idempotency keys are scoped** to a principal and an operation.
- **Subscriptions** are ordered per record, with a `gap` event; cancellation reports whether the
  operation ran, did not run, or is unknown.

## Tests and what they changed

Five prototypes in `proto/review3/`, each reproducing the reviewer's failures on copied 0.6 code
before testing the redesign. Every redesign held. Every one also failed somewhere as first written,
and the correction is now the rule: 69 amendments in all (9 + 12 + 13 + 16 + 19), listed in each folder's `RESULTS.txt` and
folded into PKF 0.7 and Core r7.

| Decision | Folder | Reproduced on 0.6 | Result | What the test changed |
|---|---|---|---|---|
| R1 operation log | `causal/` | A branch switch logged 100 tombstones; a late rename lost 50 of 50 notes; a restore of old bytes was blocked 50 of 50; a typo fix went to a conflict copy in 67 of 200 | 0 tombstones, 120 of 120 notes kept; restores honoured; the typo fix stays shown in 200 of 200; 3,000 random histories (half in carrier mode) with 0 violations | **In carrier mode an absence becomes a delete only after every other member has scanned and acknowledged**, not after a settle time (as written, a late rename still lost 3 of 3). A vanished folder is one review item. The mass guard needs a floor. Any replica may republish a verified segment. Segments carry their branch. Carrier mode logs `create` |
| R4 phone | `causal/` | After a peer's acknowledgement the phone missed edits in 200 of 200 runs | 0 missed; kills at 151 write points and 600 double kills lose nothing | A device that finds its own log went backwards (power lost before a flush) continues as a new member |
| R2 custody | `mutation/` | A held-descriptor edit vanished in 8 of 10 relocations; 5 of 5 rewritten links reached the wrong record; removal lost 233 and 391 of 1,500 editor saves; `O_EXCL` showed 18,331 empty reads | 0 of 10 lost; no silently retargeted link; 0 of 1,500 lost; 0 partial reads on APFS and HFS+; kill tests pass at every checkpoint on APFS, HFS+, FAT32 and exFAT | **Release needs a third condition: no process has the file open** (time and bytes alone lost 24 of 24 late writes). The hash, not the signature, is the gate. On FAT32 and exFAT nothing can be both lossless and free of partial reads: lossless wins, writes are in place, and the volume says so. A rewrite contested after its move is rebased on the current text, not suspended. Moves need no custody. `._*` files are ignored |
| R3 transitions | `transitions/` | An occupied destination was overwritten and rollback deleted it; the 0.5→0.6 upgrade failed on `NEW.seq`; a carrier relocation lost 3 of 3 offline edits and logged 5 false deletes; 300 of 300 random histories broke an invariant | Refused before anything moved; the upgrade works; 0 lost edits and 0 false deletes; 2,640 random histories and 300 aborts with 0 violations, rollback byte-identical; a backup restores one consistent generation in 25 of 25 (a file copy plus SQLite backup: 0 of 25) | **A late edit that arrives as file bytes has no knowable base**: it is imported as a sibling that supersedes nothing. Activation counts an object as present by id, not only by exact hash (48 of 300 deadlocked). Abort is itself a transition. Acknowledged retirement is the rule that matters (18 of 300 broke without it). Live relocation in carrier mode is safe in the model only with a carrier that keeps concurrent versions and every member on an R3 engine |
| R5, R6, R10, R12 tables and names | `tables/` | The `NOCASE` index refused two `index` pages but accepted `straße`/`strasse`; a key change left `dirty = 0`; two imports of one email made two records | Both index pages accepted, `ß`/`ss` refused; every foreign write fails before it runs; one record from two devices; 24 collision pairs agree with the Mac's disk; the inbox round trip with 7 rejection codes | **The id check as written accepted a missing id**: corrected to `json_type(header,'$.id') IS 'text'`. The guard covers every engine table and stops accidents, not tampering, so a schema check stays. One name registry for rows, files, aliases and assets. A bare link never reaches a folder-scoped record. Package members are scoped to their package. Adopted files get warnings, not refusals |
| R7 citations, reviews | `evidence/` | The prototype and the spec hashed one section differently; a record went stale the moment it was verified | Two independent implementations agree on 6,000 random documents; a review digest is stable when its own line is added; 17 researcher cases classified correctly (0.6 misjudged 4) | **Block anchors are identity, not text** (Obsidian's own block links drifted every citation). The projection's exclusions are fixed by version, never by a contract. `redacts:` drops the bytes at merge. An optional evidence digest reports when a review's sources moved |
| R8 egress | `evidence/` | A queued call ran after a revocation from another device; publishing leaked a canvas background's name, a chart and a summary | Refused at dispatch; the extended grant table (30,720 rows) passes; publishing refuses all five private items with the path that reached them | An epoch closes the gap only once the revocation arrives; an opt-in heartbeat lease narrows it. Taint is per module instance, not per call (per-call taint leaked through memory). **Publish is all or nothing by default**; the closure alone still leaked a file name through an allowed canvas |

Measured for R11 (Python, warm cache, so upper bounds): a full signature scan of 100,000 files in
259 ms, catching up 1,000 changed files from a queue in 19 ms, hashing every file in 2.1 s. The
write guard on tables costs 0.9 s per 100,000 inserts and nothing on reads.

**Still untested:** real power loss; Linux and Windows file systems and network shares (from
documentation); real carriers (Obsidian Sync, iCloud, Syncthing, Dropbox) running the log and
transitions; a real iPhone and Android running R4; real editors and memory-mapped writers against
custody; the real Obsidian app for the new resolution rules; a real wasmtime host enforcing
per-instance taint; cold-cache scans and the Rust scanner at 100,000 records; two engines at once on
one vault; actor authentication.
