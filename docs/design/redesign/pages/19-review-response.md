---
doc: page-19r
title: "Page 19 · Response to the fourth review"
kind: decision
status: record
folded_into: [pkf-0.8, core-r8]
date: 2026-11-27
---
# Page 19 · Response to the fourth review

**Status:** record, folded into [PKF 0.8](../spec/pkf-0.8.md) and [Core r8](../engine/core-r8.md) · **Date:** 27 Nov 2026

**See also:** [Page 19 · Fourth review (Codex, verbatim)](19-codex-review.md) · [PKF 0.7](../spec/pkf-0.7.md) · [Core r7](../engine/core-r7.md)

The decisions below were staged, then each was tested in `proto/review4/` after the reviewer's failure
was reproduced on copied 0.7 code, and folded into PKF 0.8 and Core r8. The results, and what each test
changed, are in "Tests and what they changed" at the end. One staged area, the Obsidian plugin's safety
contract (R24), needs the real app and is written into Core r8 §9 as requirements, gated until it is
verified.

## Verdict

The fourth review rates 0.7 at **7/10, up from 6**. Of the 23 earlier findings, 3 are fixed (S6, S10,
S11) and 20 are partly fixed; none regressed. Ratings rose for the standard, the engine, the editor
primitives, sync and data safety. The reviewer would approve **PKF Files** as the basis for an
interoperable vault, and withholds four claims: lossless mutation, consistent live backup, safe
carrier reconciliation, and independently implementable Tables and Replication.

It backs that with four new reproductions, each on copied prototypes:
1. a rename plan returned `done` while a touched link pointed at the wrong record;
2. a custody sweep released a file that a writable memory mapping could still write to;
3. a pinned backup passed its checksums and restored file and row values that disagree;
4. in the carrier model, a one-file sync exclusion produced a tombstone while two members still had
   the file.

All four hold. So do most of the fourteen gaps. The common thread is different from round three: the
mechanisms are now right in shape, but several **promise more than the host can prove** (custody
release, carrier acknowledgements, backups, post-validation, Obsidian safety), and **the standard is
not yet closed** enough for an independent implementation (grammar, resolver, tables interchange,
ids, vectors).

## What holds, and the staged decision for each

Numbering continues from round three (R1–R12).

### R13 · In carrier mode, absence never deletes (gap 4, S4, N3) · critical

**Holds.** An acknowledgement says a member scanned, not what it found, and Finder, git, Obsidian
with the plugin off, and the carrier itself all move bytes without logging anything first. Round
three's acknowledgement rule (R1, amendment A1) was the most complex rule in 0.7 and it still fails.

**Staged:** in `files_sync: carrier`, a missing file is a review item and nothing else. The carrier
already removes the file on every device, so nothing is left visible; what the log would add is only
resurrection protection, which a person confirms with one action. A replicated `delete` comes only
from explicit intent: a delete through the engine or the plugin (Obsidian's own delete event counts,
because the plugin sees it happen), or a carrier adapter that supplies authoritative per-file deletion
events. Context identity is split into a portable context id (shared) and a local lock key (worktree
path); `.git/HEAD` is a hint, not the definition. **This removes mechanism**: the probe and
acknowledgement protocol for absences goes.

### R14 · Custody is retention by default; cleanup is a separate, verified action (gap 1, S1) · critical

**Holds.** Descriptor enumeration does not see a writable mapping that outlived its descriptor, and
holder scan, hash and unlink are three separate moments. On FAT and exFAT, recovery completed a foreign
file whose bytes matched a prefix.

**Staged:** retained originals stay recoverable by default, under a visible retention policy (age
and size budget). Holder enumeration is evidence for keeping a file, never proof that releasing it is
safe. Automatic release is disabled where the host cannot establish its guarantees; cleanup is its own
command with its own report. An interrupted create on a weak volume is contested unless the engine
recorded the exact file instance (inode or file id) it created; a matching prefix proves nothing.

### R15 · A commit reports what actually happened (gap 2, N2) · critical

**Holds.** The prototype moved a different record that had taken the source path, and post-validation
checked the links the plan *meant* to write, not the ones on disk.

**Staged:** a move verifies the id of the object it actually captured (take into custody, read the
header, then place; or return a proposal where the host cannot). Post-validation re-reads every touched
file, parses the actual link occurrences, and checks destination ids and name invariants; a changed
occurrence is contested, and `partial` is persisted with its recovery details. Links rendered after a
refactor use the shortest form that is not ambiguous **and stays unambiguous under the names already
registered in its scope**; where folder-scoped names share it, the path form.

### R16 · One plan state machine across stores, with an outbox (gap 3) · critical

**Holds.** Core r7 §4.4 commits table steps first and file steps after, so a row that depends on a file
move can be visible before the move is contested, and the order of log, name registry, inbox result
and index cursor is undefined.

**Staged:** one recoverable plan state machine covering dependency order, durable payloads, per-step
effects and final publication. Row effects, inbox receipts and a **replication outbox** commit in one
SQLite transaction; file payloads are durable (written aside, hashed) before any acknowledgement. Plans
whose dependencies cross stores in an order the host cannot enforce are refused; mixed-store plans stay
inside the kernel and are not offered through the inbox. Crash tests between every pair of publication
points.

### R17 · One transition lineage per vault (gap 5) · high

**Holds.** Two disconnected members can each start an epoch-4 transition; a lost coordinator leaves no
safe decision.

**Staged:** transitions form one chain: each names its predecessor transition and source frontier, and a
vault-level fence admits one at a time. The acknowledgement cohort is frozen at planning, with takeover
rules if the coordinator is retired. Activation is defined by transition id plus verifiable target state.
Carrier conversion is quiesced: a complete verified export, an exclusive cutover, late edits imported
separately.

### R18 · Backups are pinned consistent reads, not transitions (gap 6) · critical

**Holds, and it corrects R3.** Round three called a backup "a transition with no mapping". The review
showed an in-place edit after the pin that kept size and mtime: the checksums verified a backup whose
file and rows disagree. A backup also does not need to advance a shared epoch.

**Staged:** a backup is a local consistent read. On APFS, file clones (`clonefile`) give each file an
instant copy-on-write capture; elsewhere, capture then re-verify every file against the pin and retry or
fail on drift. Log compaction and custody release are pinned for the duration. A restore starts a fresh
member identity. The manifest separates user data, recoverable local state and machine credentials.

### R19 · The log gets a wire contract, a fork rule and a checkpoint protocol (gap 7) · high

**Holds.** Copying `.plainkeep/` or rolling a member back lets two writers extend one head with the same
dot; republishing repairs a missing segment but decides nothing about forks; a phone's snapshot can be
acknowledged as *written* and then lost.

**Staged:** a versioned wire schema (canonical hashed bytes, size limits, counter ranges, head and fork
rules). On a fork, both branches are kept as evidence, the member id is fenced, and the member rejoins as
a new one. Pruning depends on an exact checkpoint hash that a peer has *accepted custody of*, not merely
received; a checkpoint keeps live values, removal context, tombstones, membership and revocations.
Exchanged digests cover causal state, tombstones included.

**And it fixes a contradiction:** Core r7 §7 said carrier arrivals are diffed and logged as `put`; PKF
§21.3 said carrier bytes have no knowable base. The base problem is general, so **in carrier mode the
carrier owns file bytes entirely**: arrivals update the index, not the log; the carrier's conflict files
are imported explicitly as siblings. A `put` carries a causal base only when the engine or an integrated
editor actually knows it.

### R20 · Close PKF Files as a standard (gap 8, gap 13) · high

**Holds.** Two independent readers can still disagree on header comments, quoting, link tokenisation,
adopted-file enrollment and profile boundaries, and the checked-in differential corpus encodes 0.3/0.4
rules.

**Staged:**
- a complete header grammar with whitespace, comment, escape, delimiter and error precedence, and a
  **purely lexical** canonical quoting rule (no reference to what "a YAML reader would type");
- an AST-based link resolver: source-relative Markdown URLs, percent-decoding, reference-style links,
  escaping, `..`, symlinks and paths that leave the vault; case and NFC order; alias precedence;
- adoption as a state: discovered (read-only preview), then enrolled by one explicit act that gives the
  file its id; glob precedence between `adopted` and `unmanaged`; explicit stable-path fields in the
  contract;
- **Part I shrinks again**: discovery, identity, header, opaque Markdown, path rules and link resolution.
  Rename rewriting of `.base` and Excalidraw, Canvas merging and review attestations move to profiles;
- a standalone **Files conformance kit**: 0.8 vectors with expected outputs as data, a minimal independent
  reader, mixed-case revisions, and the external-id formula;
- **"Safe to edit anywhere" gets a precise meaning**: bytes are preserved, nothing is deleted because a
  file failed to parse or left a scope, no id is silently reassigned, and every blocked operation is
  explained with a preview of any repair. Per-editor promises (Foam, iA Writer, Typora, Zettlr) are
  tested; Logseq, Bear and Ulysses are conversions with a receipt; GitHub, MkDocs and Quartz are
  targets of the portable export.

### R21 · Tables: a narrow opt-in with an exact interchange contract (gap 9) · high

**Holds**, including three prototype–spec disagreements: the inbox schema, the revision of a mixed-case
slug, and the deterministic-id formula (the spec and the prototype give `pk_i7d7…` and `pk_mvuj…` for
the same input). `json_extract` also turns large numbers into `REAL`.

**Staged:**
- **Files with a rebuildable SQLite index is the default for every collection.** Authoritative tables are
  a narrow opt-in for dense imported or generated collections (saved posts, transactions, measurements),
  with explicit conversion and a verified portable export. This agrees with the reviewer and with the
  other assistant's proposal;
- complete executable DDL that matches the reference implementation; a read view to acquire tokens;
  idempotency with payload-mismatch detection; bounded requests;
- exact-value views beside convenience views; decoding from the header text with exact decimals;
- the revision uses the slug as written (NFC), with vectors; package membership moves to placement
  metadata so converting between encodings never changes a hash;
- one domain-separated id formula with cross-implementation vectors, and the claiming pair pinned at
  ingestion;
- schema verification against the expected DDL per profile version, repair into a fresh database,
  `SQLITE_INNOCUOUS` required, and a feature probe for JSON, generated columns, `trusted_schema` and FTS5;
- **the database's location follows the carrier** (see "Where we changed our mind").

### R22 · Three named projections; whole-document siblings for Canvas (gap 10) · high

**Holds.** `vp1` excluded the whole `## Evidence` subtree, so a nested `### Claim` under it could change
without affecting the review digest; seals use yet another section span; per-node Canvas merging can
leave a dangling edge.

**Staged:** three projections, each named and defined once: *own text* (citations), *review* (`vp2`:
append-only sections excluded only line by line, for lines that match the profile's line grammar; any
other content under them is reviewed), and *seal*. `ev1` binds citation id, target id, selector and match
status. Redaction is defined as removal from the current projection; purging logs, snapshots, custody,
conflict copies and backups is a separate operation. **Canvas and Excalidraw drawings become
whole-document values**, with siblings on conflict, until an editor can supply operations that preserve
order, unknown fields and edge validity.

### R23 · One policy boundary for every exit; jobs with receipts (gap 11) · high

**Holds**, including a contradiction: Core r7 §6.2 allows fresh instances of a module that reads private
data to send remotely, while §6.5 forbids a remote-capable module from reading private data at all.

**Staged:** the structural rule wins: **a remote-capable module instance only ever receives public
input.** Kernel-assigned provenance and sensitivity travel through module state, caches, attachments,
logs, provider requests and every export. Revocations are remembered monotonically on the device, so a
restore cannot roll them back. Publish renders from a pinned snapshot. Side-effecting jobs get one owner,
a durable pending receipt, provider deduplication or an `unknown` outcome; scheduler slots get a timezone
and explicit daylight-saving and missed-run rules; host imports in the WASM sandbox are bounded.

### R24 · The Obsidian plugin's safety contract, set from real hosts (gap 12) · high

**Holds**, including two overclaims of ours: PKF 0.7 §20 says the profile was checked against Obsidian
1.15.1, but the oracle ran on 1.14.4; and Core r7 §9 says the plugin and the editor "never overwrite each
other", which the 1.14.4 oracle does not establish for a dirty buffer racing an external write.

**Staged** (each a real-app test on the supported desktop and mobile versions):
- the editor buffer and the saved file are distinct versions; mutations of an open note go through one
  narrowly scoped `Vault.process` transform against its current input, and anything else is a refusal or
  a sibling;
- **one rewrite owner per rename**: for a rename made in Obsidian, capture inbound ids first, let
  Obsidian rewrite, verify what it changed, then propose the rest; for a plainkeep rename, preflight open
  buffers and verify afterwards; never a second automatic rewrite pass;
- Linter, Templater, Properties, Bases cells, DataviewJS and other sync plugins are external writers: a
  presentation-only change causes no churn; a removed or duplicated `id`, a coerced property, a moved
  anchor or a changed sealed section keeps the incoming bytes and raises a diagnostic; templates get fresh
  ids at enrollment; one byte carrier per context;
- a supported Bases subset; Canvas preserved whole; Excalidraw renames verified by reopening the scene;
- disable, re-enable and uninstall leave no listeners, styling or lost drafts; on an Obsidian build the
  plugin has not verified, browse, validate and export work and automatic mutations are gated;
- hiding `plainkeep/` is reversible with a reveal command, and adding it to Excluded files needs consent.

### R25 · Freshness, status and the phone's memory (gap 14) · medium

**Holds.** **Staged:** freshness defined at an event or inventory watermark; tokens bound to the causal
bases and name-claim scopes a write depends on; a persistent operation-status lookup (applied, refused,
unknown); bounded snapshots with a snapshot-to-subscription handoff. Measured: cold and warm 100k mixed
vaults, missed watcher events, rename fan-out, concurrent commits, and peak memory on a phone.

## Where we changed our mind

| Our position | Now | Why |
|---|---|---|
| R3: one transition mechanism for everything, backups included | Transitions for format and encoding changes; backups are pinned reads; renames are checked plans | Shared machinery, not a shared protocol: coordination proportional to the operation (R17, R18) |
| R1 A1: carrier absences settle by all-member acknowledgement | Absence in carrier mode only ever raises a review item | Acknowledgement proved scanning, not absence (R13) |
| Core r7 §7: carrier arrivals become `put` operations | The carrier owns bytes; arrivals update the index | Carrier bytes have no knowable base outside transitions too (R19) |
| Canvas merged per node and edge | Whole-document siblings | Concurrent node delete and edge edit leave a dangling edge (R22) |
| `.plainkeep/` inside the vault in every case | Inside the vault where the carrier excludes it (Obsidian Sync, git, Syncthing with `.stignore`, Dropbox's ignore attribute); outside, keyed by vault id and context, where it cannot (iCloud Drive) | A rollback journal does not make a whole-file sync of a live database safe (R21). The default and the "copy the folder" backup stay for every carrier that can exclude |
| The plugin adds `plainkeep/` to Excluded files | Only with consent | Excluded files changes search, graph and switcher behaviour beyond hiding (R24) |
| Our proposal to adopt time-sortable ids (ULID) | Keep opaque random ids; a sortable key only inside the index if locality needs it | Time in a persistent id travels everywhere and misleads after imports and clock drift |

## What we keep, against the review

- **Bare links stay the normal form.** The review suggests preferring qualified link forms after any
  refactor. Vault-unique names are the default precisely so that `[[slug]]` is short, readable and
  stable; R15 uses the path form only where folder-scoped names make shadowing possible.
- **Placement by type, packages and adopted folders** stay as decided in round three; the review now
  rates information design 8/10 and asks only for precise enrollment rules (R20).
- **The operation log stays one log for managed replicas.** The review's advice to split by ownership
  is taken as R13 and R19 (carrier mode logs intents only), not as two separate sync systems.

## The other assistant's ideas, decided

| Idea | Decision | Where |
|---|---|---|
| Agent runs as a unit, "revert this run" | **Adopt.** A run id on plans; receipts of applied steps, bases, resulting dots and side effects; status derived from receipts; revert is a compensating plan against current state. Not part of Files conformance | Core r8 §4.4, §11.1 |
| Heading-path chunks with token estimates | **Adopt as a derived index**: target id, revision, heading path, offsets, selector, ancestor breadcrumb, text before the first heading. Token estimates belong to retrieval, not the record | Core r8 §4.7, editor API `context()` |
| Time-sortable ids | **Decline** (see above) | — |
| Device-local JSONL agent logs | **Adopt** with a run schema, rotation and sensitivity filtering; durable receipts stay in engine state; the journal keeps one human line per run | Core r8 §10 |
| Conflict copies naming their device | **Adopt as metadata, with limits**: `conflict_from` only when an authoring dot establishes it; no human device names in shared metadata by default | PKF 0.8 §16.6 |
| Web host (SQLite WASM, OPFS, File System Access) | **Adopt as a capability-limited host**: OPFS for projections and working state with visible recovery guarantees; direct folder writes only where the browser grants them; otherwise import/export or a managed replica | Core r8 §11 |
| Content-addressed assets, lazy fetch | **Adopt for transport and storage internals**; named twins stay in the visible tree; unfetched assets are *unavailable*, verified on hydration | Core r8 §7 |
| Date-bucketed attachment folders | **Optional** for unowned attachments with a stable capture date; never moved when a date is corrected | PKF 0.8 §10 |
| A `templates/` folder | **Already covered** by `## Template`; an adopted templates folder (Templater) is an enrollment input that mints fresh ids | PKF 0.8 §3.3 |
| `deleted_at` on disappearance; two-way server-version conflicts | **Decline**: the traps rounds two and three removed | — |
| Markdown always canonical, SQLite rebuildable | **Adopt as the default** (R21); authoritative tables stay as a narrow opt-in | PKF 0.8 §15 |

## The test round, as staged

Each area reproduces the reviewer's failure on copied 0.7 code first, in `proto/review4/`:

| Area | Decisions | Reproduce first | Then test |
|---|---|---|---|
| `mutation/` | R14, R15, R16, agent runs | The mmap release, the FAT prefix recovery, the wrong-record move, the post-validation of planned text | Retention and cleanup; verified moves; re-read post-validation; mixed-store crashes between every pair of publication points; run revert |
| `sync/` | R13, R19, content-addressed transport | The one-file exclusion tombstone; a forked head from a copied `.plainkeep/`; a lost phone checkpoint after pruning | Carrier-mode absence as review only; fork fencing; checkpoint custody; carrier bytes never logged as `put` |
| `transitions/` | R17, R18 | Two concurrent epoch-4 transitions; the in-place edit after a backup pin | Lineage and fencing; coordinator takeover; clone-based and verify-and-retry backups; restore as a new member |
| `files/` | R20 | Header and link cases on which two readers disagree; the 0.3/0.4 corpus against 0.7 rules | The grammar and resolver with two independent implementations; enrollment; a new differential corpus |
| `tables/` | R21 | The inbox schema mismatch, the mixed-case revision, the two id formulas, `json_extract` on large numbers | Executable DDL and vectors; exact views; id vectors; schema repair; the database location by carrier |
| `evidence/` | R22, R23, chunks | The nested claim hidden from `vp1`; a dangling Canvas edge; private data reaching a remote-capable instance | `vp2`; whole-document Canvas; public-only remote instances; job receipts; chunk index |
| `obsidian/` (real app) | R24 | Dirty-buffer races, rename double rewrites, Linter and Templater rewrites, disable and re-enable | The safety contract on the current desktop and mobile Obsidian |
| `scale/` | R25 | — | Cold and warm 100k mixed vaults; watcher gaps; rename fan-out; phone memory |

The Obsidian area needs the real app on this Mac and the test vault on the phone, as in the verification
run. Real carriers (Obsidian Sync, iCloud, Syncthing) remain the largest untested surface and are a
candidate for the same round.

## Tests and what they changed

Six prototypes in `proto/review4/`. Every staged decision held; every one was also corrected by its
test, about 70 amendments in all (each folder's `RESULTS.txt`), now in PKF 0.8 and Core r8.

| Decisions | Folder | Reproduced on 0.7 | Result | What the test changed |
|---|---|---|---|---|
| R14, R15, R16, agent runs | `mutation/` | A write through a mapping lost after release (5 of 5); FAT recovery "finished" foreign files (6 of 6); the wrong record moved and `done`; post-validation passed on planned text; a row committed over a contested file step | 0 lost; every case contested or partial and persisted; 586 kill points across 11 plan and volume combinations, recovered twice and retried, 0 failures; run revert met 9 of 9 expectations and kept every user edit | **Release is never automatic** on macOS (about 230 processes cannot be inspected), and holder evidence must include mappings. On FAT no file id proves ownership, so recovery never extends a file in place. Rows commit in one transaction with file steps strictly before or after. Payloads are rendered before acknowledgement. Post-validation must check every touched name, not only planned links |
| R13, R19, content-addressed assets | `sync/` | A one-file exclusion tombstoned everywhere; copied state made two chains that digests called equal; a lost phone checkpoint lost 250 of 250 rows; arrivals logged as `put` lost a value in 60 of 200 | 0 deletes, one review item; forks fenced, every write kept; 0 lost; 0 arrival operations; 3,000 random histories with 0 violations, 157 forks all fenced, compaction running constantly | **Operations are identified by dot plus content hash.** Forks are also detected by unknown own segments and by over-acknowledgement, with a machine-local marker. **Pruning needs one durable custodian of a covering checkpoint, not every member's receipt.** Non-integrated writers never carry a base. A delayed delete carries the context of when the absence was first seen. Carrier mode costs about 2.4 review items per history |
| R17, R18 | `transitions/` | Two offline epoch-4 transitions both activated; a lost coordinator left nobody able to decide; a foreign file satisfied an inventory; an in-place edit after a pin passed the checksums | One proposal wins; a successor decides from published state; the foreign file is a review item; 1,813 random histories with 0 violations (0.7's rules broke 154 of 300); 240 backups: 209 consistent, 31 loud failures, **0 silent** (0.7: 27 of 120 silent) | **Retirement is a ceremony** that fixes a frontier. Activation needs every operation up to the frontier, so **live transitions run in managed mode only**; carrier conversion cuts over first, then exports (45 of 45 converted under a steady writer). Backups verify against the pinned index hash, with content-addressed retries |
| R20 | `files/` | 19 header cases where 0.7 and its codec disagreed; 8 values written bare that YAML 1.1 misreads; 10 link cases without an answer; the old corpus off by thousands of cases | A grammar (now PKF Appendix A) and two independent implementations: **0 disagreements on 240,000 headers and 224,281 link cases**; a kit of 1,340 vectors passed by both and by a standalone reader; simulated edits from four editors kept bytes and ids | A lone CR is a line ending; a flow-list item starting with `#` is an error; package main files are named by their folder; scopes compare case-insensitively; a Markdown library's own case fold cannot be trusted, so the kit carries extraction vectors; headerless adopted files are valid |
| R21, R25, chunks | `tables/` | No SQL client could use 0.7's published inbox; two revisions for one record; two ids for one email; large numbers became floats; packages changed hashes; a dropped guard survived recovery | Appendix B as the complete schema; the `sqlite3` tool alone can create, put, move and delete; revision and id vectors identical in Python and Node; every tampering case refused at open; `SQLITE_INNOCUOUS` working in Rust; 100k mixed vault: warm open 2–9 ms, inventory under 0.75 s, a 5,290-link rename in 2.4 s, phone peak 60 MB | **Verification compares with a database the engine builds itself**, before trusting the schema. The external-id claim is named by the importer (`claim-required`). **Device state stays outside any folder a sync service cannot exclude**, `~/Documents` included. Phone memory is bounded by decoded size |
| R22, R23 | `evidence/` | A nested claim changed without un-reviewing; equal text from another source kept `ev1`; seals used another span; per-node canvas merges left dangling edges; a fresh instance leaked private text; a restore revived a revoked grant; a provider was called twice | `vp2` and `ev2` change exactly when they should (1,500 of 1,500 both ways); 2,500 canvas histories with 0 invalid results (0.7: 1,017); 3,000 module programs with 0 leaks; 0 rollbacks in 250 restore sequences; at most one provider effect in 30 crash cases; correct daylight-saving schedules | `vp2` drops blank lines and empty headings; `ev2` hashes the whole evidence line; a seal covers the section's subtree. **Whole-document canvases make conflicts common** (2 to 4 siblings in most histories). Purge needs payload digests in the log. Publish re-checks what it includes. A provider timeout is `unknown` |

**One decision settled between areas:** the external-id claim. The Files implementations first fell back
to "the smallest pair"; the tables test showed that gives two ids for one object, so the importer must
name the claim, and both areas share one set of vectors.

**Still untested:** the Obsidian plugin's safety contract in the real app (R24, round five); real
carriers; a real phone; Linux and Windows; power loss; real editors against custody; two engines at once;
a cold-cache 100,000-record vault in Rust; a gentler retirement for a lost phone while other members are
offline.
