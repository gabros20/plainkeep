---
doc: page-15r
title: "Page 15 · Response to the second review"
kind: decision
status: record
folded_into: [pkf-0.6, core-r6]
date: 2026-11-27
---
# Page 15 · Response to the second review

**Status:** record, folded into [PKF 0.6](../spec/pkf-0.6.md) and [Core r6](../engine/core-r6.md) · **Date:** 27 Nov 2026

**See also:** [Page 15 · Second review (Codex, verbatim)](15-codex-review.md)

Each decision below was tested in `proto/review2/` after the finding was reproduced; the result of each test, and what it changed, is recorded under the decision.

## What we keep, against the review

- **The plugin hides `plainkeep/` from Obsidian's explorer.** A clean vault root is a stated goal.
  The review is right that Obsidian's Excluded files setting only lowers prominence; hiding is the
  plugin's job and is documented as such.
- **Vault-unique names stay the default.** They make Obsidian's short links reliable. They are
  relaxed where a type opts in (D8), not dropped.

## Decisions

### D1 · Writes are swaps that return the displaced bytes (finding 1)

r5 promised "never overwritten" while admitting an undetectable window between the last base check
and the rename. Replace the promise with **never lost**, and close the window where the operating
system allows it:
- Replacing an existing file is an **atomic exchange** that hands back what it replaced: macOS
  `renamex_np(RENAME_SWAP)`, Linux `renameat2(RENAME_EXCHANGE)`, Windows `ReplaceFileW` with a
  backup name. After the exchange the engine hashes the displaced file. If it equals the base, it is
  removed. If not, someone wrote in the window: the displaced bytes become a conflict sibling, and
  the user is told.
- New files are created with create-if-absent (`O_EXCL`, or `link()` from a temporary).
- Writers on one device take one lock, `.plainkeep/engine/writer.lock`. The desktop plugin runs the
  native engine, so it shares that lock. Files open in Obsidian are written through `Vault.process`.
- A **capability matrix** per host and file system says which guarantee holds. Where no exchange
  exists (exFAT, some network shares, Android storage access), the engine runs in a weaker mode:
  single changes still go through, and bulk changes become proposals the user applies.
- An editor that keeps a file descriptor open and writes in place after the exchange writes into the
  displaced file. The engine therefore keeps the displaced file for a grace period and re-checks it
  before removing it.

### D2 · Relocation is an authority transition with one active generation (finding 2)

Moving a collection between files and rows happens in three phases:
1. **Stage**: write every source record into the target, marked as staged and invisible.
2. **Verify**: re-read each source revision. A changed source is re-staged. If it keeps changing,
   the transition stops and the source stays authoritative.
3. **Publish**: one commit flips the contract's `storage`, makes the staged records live and deletes
   the sources by compare-and-swap. If any source delete fails, the whole publish rolls back and the
   transition stays pending.

Readers see the generation number, and so always see exactly one authority. Recovery after a crash
before publish discards the staged records. After publish, recovery finishes only if every source
still matches, and rolls back otherwise.

### D3 · One replication authority for each encoding (finding 3)

The manifest declares `files_sync: carrier | plainkeep`:
- **carrier** (the default whenever a file-sync service carries the vault): Obsidian Sync, iCloud,
  Syncthing, Dropbox or git owns Markdown files and assets. The engine writes no segments for file
  records, and treats what the carrier delivers as edits from outside.
- **plainkeep** (SSH, a plainkeep server, nothing else carrying the files): every device writes its
  own working files from the exchanged changes.
- **Table rows and the deletion ledger (D4) are always plainkeep's**, through segments, because no
  carrier can merge a database.

Two safeguards apply in both modes:
- **Echo detection.** A delivered file whose content hash equals a revision the engine already knows
  is not a new decision.
- **Carrier conflict files are recognised by name** (Syncthing `.sync-conflict-`, Dropbox
  `conflicted copy`, iCloud `name 2.md`, and others). If they carry the same id, they become PKF
  conflict siblings, never duplicate records.

### D4 · Deletions go in a shared ledger, and restore is its own operation (finding 4)

- **Deletion ledger**: `plainkeep/ledger/<replica-id>.jsonl`, append-only, one writer per file, so a
  carrier never has a conflict to resolve. Each line holds the record id, the delete's dot, the
  content hashes the deleting replica knew for that record, and the time. It travels with the vault:
  carrier, git and backups included. The journal stays human-readable and optional.
- **A file whose id is in the ledger**:
  - if its content hash is one the ledger lists, it is old bytes coming back from a restore or a git
    checkout. It is not resurrected; it goes to a device-local trash with a review item;
  - otherwise it was edited after the delete. It is kept (an edit wins) and flagged for review.
- **restore, fork, reconnect and import are explicit operations.** A restored replica starts a new
  session, marks scanned content as restored rather than as user intent, and compares with its
  peers before it emits any change. A retired replica must rebootstrap before it writes.

### D5 · The phone has a written state machine (finding 5)

States: fresh, bootstrapping, ready, compacting.
- **Bootstrap**: load the newest verified snapshot, then replay later segments. With no snapshot,
  build from files and segments.
- **Save**: write one segment with a trailer. That is **locally durable**. The edit has **reached a
  peer** when that peer's acknowledgement covers it.
- **Read your writes**: the in-memory database is the loaded image plus this device's own
  unacknowledged segments replayed on top. That replay also runs at every start.
- **Compaction** publishes a snapshot with the version vector it covers. Older segments are removed
  only when every known replica has acknowledged the snapshot. The previous verified generation is
  kept until the next one is verified.

### D6 · Conflicts are resolved on purpose, and coupled fields merge together (finding 6)

- **Saving does not resolve a conflict.** A save supersedes only the value it was made from; the
  other siblings remain. Resolution is an explicit operation that names the siblings the person saw,
  and it fails if a sibling arrived that they did not see.
- **Sibling ids** use 16 hex characters (64 bits) of the sibling's SHA-256, extended on a collision.
  Conflict copies are named `<slug>--conflict-<16 hex>`. The slug grammar forbids `--conflict-`, so
  these names sit outside the ordinary namespace.
- **Coupled fields merge as one unit**: `kind` with its kind-scoped properties; sealed sections with
  `sha256`; `file` with `file_sha256`, `media_type` and `bytes`. A concurrent change to any field of
  a unit makes a conflict on the whole unit.
- **After a merge the record is validated.** If the merged result is invalid, it becomes a
  record-level conflict rather than a silently broken record.
- **A canvas** merges nodes by id, and treats the node order (its z-order) as one more register.

### D7 · Synced records request permissions; each device grants them (finding 7)

- `plainkeep/modules/<name>.md` records what the vault **requests**: module, version range, artifact
  SHA-256 and capabilities. Requests from different devices combine with **deny on conflict**.
- An **effective grant** exists only on a device, in `.plainkeep/engine/`. It is created by a local
  person, or later by a signed team policy, and is bound to the exact module artifact hash, the
  capability and the provider. A new artifact hash, a new provider or a synced revocation cancels it.
  A synced request never grants anything by itself.
- **Sensitivity propagates.** Derived text, summaries, embeddings, search snippets, exports and
  segments of a private record are private too.
- **The spec says plainly what can be enforced.** The engine controls what goes to providers. A
  carrier that syncs the vault folder is outside the engine's control: a private record in a
  carrier-synced vault is as private as that carrier.

### D8 · Names: unique by default, qualified where a type allows, Unicode allowed (finding 8)

- **Unicode slugs.** Letters and digits of any script, plus hyphens, in NFC. Uniqueness is compared
  under Unicode full case folding with the table pinned to one Unicode version, so the result never
  depends on the platform. That makes `Äpfel` and `äpfel` collide, as they do on macOS.
- **A portable path profile.** These are rejected: Windows device names (`con`, `prn`, `aux`, `nul`,
  `com1`–`com9`, `lpt1`–`lpt9`, also with an extension), a trailing dot or space, `< > : " / \ | ? *`,
  control characters, and any name longer than 200 UTF-8 bytes.
- **Qualified names, by type.** A type may declare `qualified_names: true`. Its slugs then need to
  be unique only within their folder, and links to them must carry the path (`[[docs/api/index]]`).
  The engine writes such links qualified, as Obsidian's "shortest path when possible" setting does.
- **Ambiguity is a result, not a guess.** A link with more than one candidate resolves to
  `ambiguous` with the candidates, for agents and editors alike. This replaces 0.5's two
  conflicting rules.
- **An alias can be released.** The release operation succeeds once no link uses the alias.

### D9 · Citations and verification are pinned to what was read (finding 9)

- **An evidence line may carry a pin**:
  `- 2026-11-20 · [[report#Results]] · what it shows · pin:3f2a9c1e5b7d0a42`. The pin is the first
  16 hex characters of the SHA-256 of the cited section's text, taken when it was cited. A quote
  selector (`"exact words"`) is optional. The engine reports `citation-drift` when the section no
  longer matches its pin.
- **`verified_rev`** records which revision a person verified. If the record changes after that, it
  shows as "verified an earlier revision".
- **Lines in append-only sections have identities.** A program-written line ends in a short block id
  (` ^j7k2m9`), so two identical lines in the same minute stay two lines. Lines are ordered by their
  leading date or time, then by id. An append-only section keeps its place in the body; if the
  winning body lacks it, it is placed at the end.

### D10 · Table drafts never cross devices, and `plainkeep/` says which files are records (finding 10)

- **Rows are edited in a plugin view by default.** It is an editor backed by the engine, and writes
  nothing to the shared tree.
- **The optional native-editor checkout** writes to `plainkeep/open/<device-id>/<checkout-id>.md`.
  Each device writes only its own folder and ignores the others. Nothing is shared between devices,
  even when a carrier copies the folder.
- **Under `plainkeep/`, exactly these are records**: `vault.md` and `modules/*.md`. `sync/`,
  `ledger/` and `open/` hold no records. This fixes the r5 contradiction.

### D11 · Row placement is part of the write precondition (finding 11)

The revision formula stays the same, so the codec vectors do not change. In addition:
- the table trigger also watches `slug` and `path`, so an outside change to either sets `dirty`;
- a row's `path` must equal the path computed from its contract. A mismatch is reported, and fixed
  by an explicit move;
- a compare-and-swap on a row checks the revision **and** the path **and** the storage generation.
  A put that changes only the path is a real change.

### D12 · Versions fence writers, migrations are plans, and exports are defined (finding 12)

- **Write fence.** An engine writes only to a vault whose `format` it supports; with a newer format
  it opens read-only. A migration changes `format` last, after everything else has moved. The
  manifest lists profiles with their versions (`knowledge@0.6`).
- **A migration is a resumable plan** with three parts: a dependency scan, which finds
  path-qualified links such as `[[types/map]]` and contracts that name a type; a rollback snapshot;
  and the fence. This corrects 0.5's "links do not change".
- **Unmanaged scope.** A manifest key, for example `unmanaged: [README.md, "docs/**"]`, lists globs
  of Markdown that are not records. That lets PKF adopt part of an existing repository.
- **Three exports, each with a restore test:**
  - portable: a plain Markdown tree with relative links;
  - backup: the vault plus its causal state, with a checksummed inventory in the style of BagIt;
  - publish: a subset with rewritten links, private records excluded, and checksums.

### D13 · Catching up has a budget and three states for "not there" (finding 13)

- **Fast open.** The engine opens from its cached snapshot, shows how fresh it is, and reconciles
  in bounded batches.
- **The change check uses `ctime`.** A same-size edit with a preserved mtime still changes the
  POSIX `ctime`, which no user tool can set. On Windows the NTFS change time plays the same role.
- **Three states.** A file is **present**, **unavailable** (an iCloud placeholder, a dataless file,
  an unmounted folder) or **missing**. Only *missing* can become a delete, and only after the
  ledger rules apply.
- **Watcher overflow** forces a full reconcile.
- **Budgets** are published for time to first view, catch-up rate and peak memory at 100k records.

## Tests and what they changed

Five prototypes in `proto/review2/`, each reproducing the finding before testing the fix. Every
decision held; each test also corrected its decision, and the corrections are in 0.6 and r6.

| Decision | Folder | Reproduced | Result | Amended |
|---|---|---|---|---|
| D1 writes | `writes/` | Check-then-rename lost up to 1,761 of 2,000 editor saves | `RENAME_SWAP` lost 0 in all 12 cases; create-if-absent 0 clobbers in 400; lock 600/600 | The exchange works on APFS only (HFS+, FAT32, exFAT refuse it), so the engine probes each volume. Displaced files are retained and swept, not deleted after a grace period: a 500 ms grace covered writes up to about 250 ms only |
| D13 change detection | `writes/` | Size and mtime missed 1,000 of 1,000 disguised edits | `ctime` caught 1,000 of 1,000 on APFS | `ctime` does not change on FAT32 or exFAT: the engine hashes there. The signature is `(size, mtime_ns, ctime_ns, inode)`; on Windows the NTFS ChangeTime |
| D3 sync owner | `replication/` | Files carried both ways: 497 of 900 histories broke an invariant | 0 violations in 2,400 histories across Obsidian-Sync, Syncthing and iCloud behaviour | — |
| D4 ledger | `replication/` | Without a ledger a restored note came back on all 3 replicas | No resurrection by restore, checkout or state loss | Content equal to a known revision is a revert, not an edit, and does not beat a delete. The engine scans before each exchange (174 deletes in 600 histories were otherwise never logged). A revert is an explicit verb |
| D6 conflicts | `conflicts/` | The 8-hex collision; a save dropping a sibling; a body paired with another editor's seal in 200 of 200 | 2,400 histories: no sibling lost, no mixed unit, no unflagged invalid record | The shown body is the one that superseded the previous one (otherwise a typo fix vanished into a copy in 67 of 200). No double hyphens in slugs. A sibling-less conflict is identified by the hash of the combined view. Adding a canvas node does not write the order |
| D5 phone | `conflicts/` | — | 164 kill points, 600 double kills, 400 histories: no acknowledged save lost | Segments are written aside and renamed (in place, 2 of 155 kill points diverged). Dead replicas are retired, or compaction never ends |
| D2 relocation | `storage/` | An edit mid-move left the file outside the declared encoding, both directions | 1,240 crash-and-edit cases, 120 double crashes, 22 real kills: no invariant broken | Authority lives in `pkf_meta`, the contract mirrors it. Readers use an overlay with a sequence lock. The lock is taken per batch. Collisions keep both records |
| D11 row placement | `storage/` | A path-only SQL edit left `dirty = 0`; a path-only put was ignored | Revision, path and generation each refuse independently | A `seq` counter, because the planned trigger also flagged the engine's own path-only writes |
| D8 names | `rules/` | — | 20 valid, 36 invalid and 15 colliding vectors across 9 scripts | Combining marks, two joiners and two separators are allowed, or Hindi, Thai, Persian and Japanese names fail. Confusables are a warning |
| D9 citations | `rules/` | A set merge dropped one of two identical lines | Pins survive CRLF, whitespace and NFD; drift detected | `verified_rev` excludes append-only sections; a pin covers the section's own text only; heading renames rewrite evidence |
| D7 grants | `rules/` | — | 480-row truth table | A re-approval names the revocations it has seen, instead of trusting clocks |
| D12 migration | `rules/` | A naive rename left 10 unresolved links | The plan left 0; rollback byte-identical; resume works | `format: migrating` fences writers during the move; bare names are rewritten, not aliased; table rows, Excalidraw text and sync files are scanned too |

**Still untested:** real power loss; Linux and Windows file systems (documented, not run); a real
iPhone running the new phone protocol; threaded readers during a relocation; and 100,000-record
catch-up against the new budgets.
