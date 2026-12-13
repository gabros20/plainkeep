---
doc: page-39
title: "Page 39 · Review of PKF 0.17 and Core r17: notes in the database, live co-editing, file ⇄ database interop"
kind: review
status: record
date: 2026-12-13
page: 39
---
# Page 39 · Review of PKF 0.17 and Core r17: notes in the database, live co-editing, file ⇄ database interop

**Status:** record, answered by [Page 39 · PKF 0.18 and Core r18 decisions](39-review-response.md) · **Date:** 10–13 Dec 2026

**See also:** [PKF 0.17](../spec/pkf-0.17.md) · [Core r17](../engine/core-r17.md) · [Page 37 · Live editing decisions](37-live-editing-decisions.md) · [Page 38 · Format 0.17](38-format-0.17.html) · [Page 34 · Advisor review](34-advisor-review.md)

Round thirteen. PKF 0.17 and Core r17 put the hosted vault's note bytes in the database and add live co-editing on
Automerge, after the owner asked for both, following Ink & Switch's approach. Two advisors reviewed the result
independently and read-only, each from its own brief (both below):

- **Review A**, Claude `fable-5.2` as a subagent with web access, on 10 Dec: live co-editing first.
- **Review B**, Codex `gpt-6.3-astra` at xhigh reasoning, on 13 Dec: how good the design is and file ⇄ database
  interop. Astra formed its own view, then compared it with Review A (its §7). It ran the Appendix S DDL and the
  Storage §6.2 SQL listing on in-memory SQLite 3.42.0.

Their text is verbatim. Claude checked four findings against the specs and agrees with them: Fable C1 and C2
(Operations §8.8), Astra C3 (the head compare-and-swap in Storage §5.7 requires `state = 'active'`, so a frozen
head can neither move nor return to active) and Astra M17 (`pkf-0.17-files.md` ends at §16 without the normative
appendices of `pkf-0.16-files.md`, and its version line still says Files 0.16). Nobody ran Automerge, samod,
Obsidian, PostgreSQL in this round, or a carrier.

## Review A · Claude fable-5.2

Reviewer: independent, read-only. Date: 10 Dec 2026.

**Read in full:** `pages/37-live-editing-decisions.md`; Operations §8 and the live rows of §9; Storage §§5–6, §7.1–7.3, §10.2, Appendix S; Capabilities §2.6; Hosts §2.3–2.5, §3.10; Core r17 §§7, 9, 13, 14, 15, the git-bridge part of §6.6, the cloud table of §11.2; `SCRATCH/r12/storage/RESULTS*.txt`.
**Skimmed only:** Operations §§6.7, 7.4, 7.8, 7.9; 0.16 (storage head options, Core r16 §15); the score sections of pages 32 and 34. Not read: Files, Query, Conventions, Essentials.

**Library claims checked against primary sources today**

| Claim (Page 37 / Core §7) | Result |
|---|---|
| Automerge 3.0: strings are collaborative text, `Text` removed, >10× less memory | Confirmed (automerge.org/blog/automerge-3, 14 Jul 2025) |
| Rust `TextEncoding::platform_default`: UTF-8 with `utf8-indexing`, UTF-16 with `utf16-indexing` (the wasm build), code points otherwise | Confirmed verbatim in `rust/automerge/src/text_value.rs` |
| `@automerge/automerge-codemirror` 0.2.0 (21 Jul 2025), Automerge 3.0.0, `automergeSyncPlugin({handle, path})`, automerge-repo 2.0 `DocHandle` | Confirmed (README, commit log). I also read `src/plugin.ts`: **every** CodeMirror transaction of the view is applied to the document; remote changes arrive as patches from `A.diff` |
| samod is wire-compatible with JS automerge-repo | It is the project's stated goal. **The README also says: "experimental … very much a work in progress. There are probably lots of things which are broken … don't use this anywhere serious yet."** Page 37 omits this. crates.io latest is 0.16.0 (23 Oct 2026, on `automerge ^0.12`), a release every 2–6 weeks |
| Keyhive "is in the automerge-repo 2.6.0 alphas" | **Not what the source says.** The July 2026 post says the *hardening* work is in the 2.6.0 alphas; Keyhive is "work-in-progress", with automerge-repo "being refactored" to support it |
| — (not in the docs) | The same post introduces **Subduction**, "our new sync system", driven by Patchwork's scale, and says author provenance in Automerge has "begun". It also lists a fix for "text-encoding preservation on load", which bears on the index-unit question |

**Not checked:** samod's `accept_axum(…, Some(peer_id))`, `with_share_policy` and its read-only peers, the storage trait and the "several instances on one store" claim (docs.rs has failed to build samod since 0.5; I did not read the source); Patchwork notebook 07 and the "first public release July 2026" claim; everything about Obsidian's internals (save timing, reload, view reuse); the CodeMirror `lineSeparator` reference (stated from memory, I believe it is right).

---

### 1. Verdict

**Pick (a), but not the (a) that 0.17 wrote.** "Bytes are the truth, the CRDT is a working copy" is the only shape that keeps lossless A0⇄A5 and the independence test. 0.17 states that principle and then builds something else: a *persistent* CRDT beside the bytes, reconciled in both directions, with a lattice of known states (flush, materialised, bound-save, merged, served), epochs that replay 90 days of flushes, a second replication system between members, and an Obsidian binding. That is two sources of truth with a reconciliation protocol between them, and the reconciliation protocol is where every serious bug below lives.

| Option | For the owner's goal | Why not / why |
|---|---|---|
| (a) 0.17 as written | Right principle, wrong size | Outside edits are merged by diffing whole files into the CRDT against an *inferred* base. Three of the bugs in §2 are that inference being wrong |
| (b) Automerge document as truth, files projected | No | You still need file→CRDT import for Obsidian, Git and SQL writers, so you keep the hard part and lose the independence test (the working data becomes an Automerge binary) |
| (c) Ink & Switch as published | No, and note the direction | Patchwork has no files at all. Their own stack is moving (Subduction for sync, Keyhive for access, provenance just begun). Pinning "the automerge-repo protocol on samod" pins the part they are replacing, on a crate its author says not to use seriously yet |
| (d) OT / single writer / diff3 on save | Half right | Rejected as the whole answer: the owner asked for live co-typing and offline merge, and Automerge gives both. But **diff3 is the right tool for exactly one job: a whole-file state arriving from outside** |

**The shape I recommend, (a′):**
1. Automerge for what it is good at: captured keystrokes from live participants and Operations splices, on a server-held document. **[keep]**
2. **Outside edits are a text three-way merge (diff3) against base *bytes*, not a fork-and-merge against base *heads*.** The base is named by the source where it can be (Git parent blob, the bridge plugin's "loaded from" hash, an SQL writer's expected hash), otherwise chosen as the nearest retained content of that path from the store's own history. Non-overlapping hunks become splices on the current text; overlapping ones become a proposal. The store already keeps content-addressed history, so bases need no CRDT heads, no `merged`/`materialised`/`served` states and no heads retention. **[restructure]** Operations §8.8, Capabilities §2.6.6, Core §7.6.
3. A document's life is bounded: retire it N days after its last change; a late client's changes come back as a text merge from its last flushed state. That is the existing `live-retired` path and it replaces epochs-with-replay. **[restructure]** Core §7.9.
4. Everything cross-member (live replication, Obsidian live join, the side channel) leaves the normative suite until the spike in §7 has run. **[restructure]**

The database form is good and I would build it now.

---

### 2. Correctness

Severity is for the behaviour as specified. "Carrier mode with sessions on the node" is the *supported* topology (Core §7.1, lines 1348–1352), so bugs there are not experimental-only.

#### Critical

**C1. Stale-base outside edits silently delete other people's recent work.**
Where: Operations §8.8 steps 4–6 (base is always the location's last known state); Core §7.1 "merged with the store state as base"; Core §7.6 step 5 (the stale-save test exists only "at a member"); Capabilities §2.6.6 step 5.
Scenario (supported mode): the node runs a session on `Roof.md`; Anna types in the web view, the node flushes F4…F9 every two seconds. Ben has the note open in Obsidian on a laptop; the carrier has delivered F5 to him. He types; Obsidian saves Y = F5 + his edit; the carrier delivers Y to the node, whose store state is F9. The session forks at F9's heads and applies diff(F9→Y), which **deletes everything Anna inserted in F6–F9**. The fork has seen those characters, so the deletion wins the merge. Reported as `outside-edit-merged`, severity info. This is not a rare race: a carrier round trip always lags a 2-second flush.
At a member the one-step test (`previous → last` insertions only) misses it whenever the last materialisation inserted elsewhere or only deleted, and re-inserts text that later flushes deleted.
Fix: (a′) item 2. The diff must be taken from the state Ben's editor actually loaded (F5), not from what the node last wrote. In carrier mode the bridge plugin is already there: have it report the raw hash each save was based on. Without a hint, pick the nearest retained state; if that is not the location's last state and the three-way merge has any overlap, make it a proposal.

**C2. The echo rule discards a deliberate restore.**
Where: Operations §8.8 step 2; Capabilities §2.6.6 step 2; Core §7.6 step 2, which says so itself ("a person who restores an older text that equals a retained state has written an echo, which the next … flush overwrites").
Scenario: someone reverts a live note to yesterday's version through the Git bridge (`git revert`), an SQL publication, or a folder copy. The bytes equal a retained flush, so nothing is merged and the old state is recorded as the store state. The next keystroke's flush writes the current text back with that state as its precondition. The restore is gone, no diagnostic; until that keystroke the store and the live text disagree. This breaks promise 2 of §8.1.
Fix: an echo is a state *at or ahead of* the location's last state. A state that is a strict ancestor is a revert: at a compare-and-swap store apply it as an edit (three-way, so unflushed typing survives); in a carried folder, where a stale redelivery looks identical, make it a proposal ("restore older version?").

#### Major

**M1. Recovery double-applies live edits (folder store).**
Where: Operations §8.4 "Losing the session writer" step 3; Core §7.5 "Native store".
Scenario: flush X→N lands on disk, the process dies before the outcome is journaled, and a carrier or editor writes Y on top of N before the successor recovers. The store holds neither X nor N, so step 3 calls Y "an outside edit since the previous flush" and merges diff(X→Y) at X's heads. That diff contains every live insertion between X and N a second time, as new characters. Result: duplicated text.
Fix: with an unsettled intent, test Y against both X and N as bases; if N is the nearer base use it, otherwise proposal. Falls out of (a′) item 2.

**M2. A move strands unflushed edits.**
Where: Storage §7.3 step 1 ("a later flush is refused … its changes stay in the source's live-document state for its participants to see").
Scenario: pin flushes, people keep typing, the freeze's compare-and-swap succeeds because no flush landed in between. The destination goes live without those edits and the source is `moved`. In an A5→A0 take-out-and-leave, the owner's headline path, text is lost.
Fix: a move first puts every session into a read-only "moving" state, runs the final flushes, then freezes expecting that seq. Anything still unflushed is exported into the destination as proposals. **[edit]**

**M3. Role and actor enforcement cannot work as written, and "dropping" a change is not possible in a CRDT.**
Where: Operations §8.5 Enforcement; Core §7.3 share policy, §7.8, §15.
The spec requires the server to refuse a single change; Core admits samod shows no seam for it. Even with a seam, a refused change still exists in the client's copy, which then never converges. Meanwhile any `edit` peer can assign `source` (replacing the text object under everyone), write the `pkf` map, or author changes under another person's actor id. Whether `propose` and `watch` peers are actually held read-only on the main document rests on a samod behaviour I could not verify.
Fix: **[restructure]** validate per connection on a staging copy: receive the peer's sync messages into a per-peer fork, check the new changes (assigned actor, only text operations on the `source` object, size), then merge into the canonical document; on a violation close the connection and make the client reset. Take `pkf` out of the co-edited document entirely (the live map is already authoritative). State plainly that attribution is advisory until Automerge provenance or Keyhive ships.

**M4. Merge by hunk re-types text as new characters.**
Where: Operations §8.10 "By hunk"; Core §7.7.
(i) A retry after a crash between the hunk change and the outcome record inserts the hunk twice; nothing keys the change. (ii) The author keeps editing and proposes again: the diff is still taken from `base_heads`, so already-merged hunks reappear and accepting them duplicates the text. (iii) Later branch edits to an accepted region no longer merge with it, because the main document holds different characters.
Fix: **[restructure]** ship whole-branch merge first (that is Patchwork's model). Add by-hunk later as an explicit text patch with an idempotency mark (`pkf-hunk:<proposal>:<hunk id>` in the change message, refused if present), and close the branch after any partial accept; the remainder is re-opened by the system as a fresh branch from current heads.

**M5. CRLF and BOM notes corrupt in every CodeMirror client, not only Obsidian.**
Where: Core §7.3 clients table and R152 (the web app uses the same binding); only Hosts §2.5.3 has the no-CR rule.
The binding maps editor offsets one-to-one onto Automerge indexes. CodeMirror holds a line break as one position; a CRLF note has two characters there. Every splice after the first line lands one position early per preceding line, for all participants.
Fix: **[edit]** make "contains CR" and "starts with U+FEFF" eligibility failures in Operations §8.3 for now (`live-ineligible`, reasons `cr`, `bom`). A custom offset-mapping binding can lift it later.

**M6. Obsidian binding: nothing stops a non-typing transaction from being recorded as the person's edit.**
Where: Hosts §2.5.3 (unbind "when it shows another file"), §2.5.6 (only file writes are considered).
Verified half: the stock plugin applies every transaction. Unverified half: if Obsidian swaps a tab's content to another file, or reloads from disk, with a transaction on the same editor view before the plugin's event-driven unbind runs, note A's live document receives "replace everything with note B" as Anna's edit, and it flushes to every participant in two seconds. **Critical if confirmed.**
Fix: do not ship the stock plugin in Obsidian. Write a binding that checks, per transaction, that the view's file is still the bound path and that the transaction carries a user-input event; anything else suspends the binding and is reconciled as an outside edit. Measure this first (§7).

**M7. The cloud's sync server and session writer are different processes with only storage in common.**
Where: Core §11.2 table (sync server; workers that are "the session writer and flusher"), §7.4 Recovering.
Shared chunk storage is not a notification channel. An agent's edit applied by a worker does not reach the participants connected to the sync server, and the worker flushes from whatever it last loaded.
Fix: **[edit]** one process owns a document: the session writer lives in the sync server instance that holds the document, and the lease routes a document to one instance.

**M8. Flush cadence versus a whole-vault head.**
Where: Operations §8.7 (idle 2 s); Storage §5.5, §5.8 (bounded retries, default 5), §5.10.
Each pause in typing publishes a head: a full copy of the note in `contents`, a manifest row (a whole manifest every 33rd; about 1 MB at 10,000 notes by the spec's own estimate), a head record, decoded rows and link re-resolution in the same transaction, and a `store_receipts` row that is never collected. Every other writer in the vault loses its compare-and-swap at that rate; a long batch can exhaust five retries without any real conflict. Storage §5.8's "any other edit ends … `contested`" on a lost swap also contradicts Operations §7.4 (unchanged entries keep their checks).
Fix: **[edit]** idle 10–15 s and max 60 s by default (readers that need fresher text already read `view: live`); head-only losses do not count toward the retry bound; flush receipts are aggregated or collectable; fix the §5.8 sentence.

**M9. Restoring a database does not restore live notes.**
Where: Storage §5.15, §9.3.
After a point-in-time restore, every browser, app and member copy still holds the later changes and syncs them back; the next flush reinstates the text the restore was meant to undo.
Fix: **[edit]** a restore or rollback retires every live document of the store; returning changes become proposals. Say the same for a transfer destination.

#### Minor

- **m1.** Operations §8.1 promise 3 says the store refuses any write without the session term; Storage §5.7 says an independent program never reads path terms and a folder cannot refuse. Say "every plainkeep writer". **[edit]**
- **m2.** Atomic batch with a live step: Operations §8.6 (forks merged after commit) and Core §7.4 (apply, then inverse splices on failure) disagree; in the Operations version the fork must be persisted and journaled before the commit or a crash turns the batch's edit into `outside:unknown`. **[edit]**
- **m3.** `served` states live 10 minutes, so an agent that thinks for 11 gets `contested` on a body replacement. Return heads in every live read and accept them in the base; the server then needs no served-state memory. **[edit]**
- **m4.** A `propose`-role person in Obsidian: "each save becomes a branch proposal" (Hosts §2.5.3). Obsidian autosaves every couple of seconds. The same applies to `propose`-role submits (Operations §8.10: one branch per submit). Coalesce into one open branch per actor and note. **[edit]**
- **m5.** Outside rename plus edit of an id-less note (git mv and edit; a carrier delivering delete+create) holds flushes and leaves a second note; offer the move as a proposal by similarity. **[edit]**
- **m6.** Index units: remove the variable instead of testing it. Build the service with UTF-16 indexing like every JS peer and convert the codec's byte offsets. **[edit]**
- **m7.** Core §7.6's Git inbound rule ("a retained known state as its base") and Hosts §3.10 (the parent blob) are right; Operations §8.8 has no way to pass a base. Covered by C1's fix.

---

### 3. The database form

**It holds.** Exact bytes in `contents`, a single-row head advanced by compare-and-swap, deferred foreign keys so a head cannot name a missing manifest, `decode_pending` for staleness, and the reconcile rule's step 6 (found by running it) are all sound. The scratch results show 0 failures on SQLite 3.54.0 and PostgreSQL 17.11 for schema, independent publication, stale swap, rebuild identity, constraints, races and backup. Round trip to a folder is byte-for-byte by construction. The evidence table in §10.2 is honest about what did not run (the real codec, the collector race, a flush, a path-term refusal, object-store snapshots).

Changes I would make:

1. **Drop `store_path_terms` from `pkf-store/2`.** **[restructure]** In every topology the docs describe, the session writer holds the vault's writer lease (Core §7.4), so the store term already fences a stale instance; independent writers ignore path terms by rule. It is coordination state for one implementation inside the vault's schema, it never shrinks, and it is the only part of the schema not exercised end to end. Bring it back when two writers can hold the store term at once.
2. **Multi-tenant hosting.** One PostgreSQL schema per vault is about 18 tables, 13 indexes and 6 views each; catalog size, migrations and dumps become the limit in the low thousands of vaults. §5.11 already allows presenting a vault "as exactly this schema"; say explicitly that shared tables with a vault key plus per-vault views satisfy it, and add the independence test through those views. **[edit]**
3. **Outside writer guidance.** §6.2's listing is correct but invites the C2 and C1 problems: tell an independent writer that publishing while a session is open is merged, and that restoring old bytes is treated as an edit (after C2's fix). **[edit]**
4. **Missing for hosting:** retention for `store_receipts`; quotas on `contents` churn (M8); a schema migration story for bring-your-own databases (listed as open; it gates A5); what take-out says about open, unproposed branches (today they vanish silently). **[edit]**
5. **Later:** a flat manifest hashed per publication is O(vault) per flush. Fine at 10,000 notes with slower flushes; a per-directory tree would be the fix if 100,000-note vaults matter. **[defer]**

Snapshots (§5.13) are fine: create-only `head.json` last, shared object namespace, readable with no database.

---

### 4. Agents as co-editors

The split is right: narrow Operations edits applied as splices, larger rewrites on a branch, no CRDT in the agent's hands. The MCP surface is right to have no `join` and no accept.

- **Make the branch default normative.** Core's R149 row says agents' edits of a person's live note go on branches "on the node"; Operations lets any `apply` caller send a body replacement into live typing (`merge-coarse`). Rule: when a person holds an `edit` connection, an agent's non-rebaseable edit goes to its branch unless the request says otherwise. **[edit]**
- **Tell the agent who is there.** `read` should return participants and, cheaply, which sections changed in the last N seconds, so an agent can stay out of the paragraph being typed. **[edit]**
- **One branch per agent run per note**, not one per submit (m4).
- **"A branch proposal does not go stale" is true mechanically and false for meaning.** A week-old restructure merges without conflict into text that has moved on. Keep the merged preview Core §7.7 describes, and when the overlap check fires make exact review the default. **[edit]**
- **Presence and cursors are not specified anywhere.** It is the first thing two people in one note will look for. **[edit]**

---

### 5. Obsidian and other folder apps

- **Without the plugin, or in carrier mode (the default):** C1 is what users hit. An Obsidian user and a web or agent co-editor on the same note will lose the web side's last seconds on each Obsidian save. This must be fixed before any session runs on a carried folder. The cheap fix is the bridge plugin reporting each save's base.
- **Live join (experimental):** plausible, not yet realistic as specified. Blockers: M6; Properties and `processFrontMatter` write the file, so every property edit unbinds and rebinds the view; a `propose` user produces a proposal per autosave (m4); branches cannot be shown; the "at most one location per carrier group" rule is one a normal Obsidian Sync user with two computers will break on day one, and detection depends on a known-state registration that may arrive after the duplicate merge. Other Obsidian plugins already bind a CRDT to its editor (I recall Relay, on Yjs; not verified today); read how they handle file switches before writing more spec.
- **Mobile:** no join; a phone is a carrier copy, so C1 again. iCloud conflict copies and Syncthing `.sync-conflict` files arrive as new notes; Obsidian Sync delivers its own merge products, whose base is unknowable, so nearest-base inference plus "overlap means proposal" is the honest ceiling.
- **Git:** the best-behaved carrier, because a commit names its parent. Use it (m7).
- **Prior art to study:** Teamtype (formerly Ethersync), named in the July 2026 Automerge post: co-editing of local text files from any editor with Automerge underneath. It is the nearest existing system to this design.

---

### 6. Over-built / missing

**Cut or move out of the normative suite [restructure]:**
- Capabilities §2.6 and Core §7.10 (live-document replication: live-map versions, known-state batches, provisional documents, flush frontier, `carrier-overlap`, the side channel). About 400 lines of staged rules for a mode whose own entry condition 10 is "demand".
- Hosts §2.5 (Obsidian live join) until the probe in §7 has run.
- Epochs that replay 90 days of flushes; the `merged`, `materialised`, `bound-save` and `served` known states; merge by hunk; the `pkf` map; `store_path_terms`.

**Missing, in the order the owner will hit them:**
1. A fallback for samod. Its author says not to rely on it. Name the alternative now: the JS automerge-repo server as a sidecar, with the session writer beside it.
2. The base of a carrier save (C1).
3. Presence.
4. Restore and move semantics for live documents (M2, M9).
5. Limits on the sync endpoint: document size, change rate, per-peer memory.
6. A position on Subduction: keep the transport an implementation detail (Operations §8.1 already does) and stop naming "the automerge-repo sync protocol" in Storage and Capabilities.
7. A header-aware merge (already open in Core §15); with diff3 intake it is a key-by-key merge through the codec.

---

### 7. Priorities

**Before the first implementation milestone (M1 builds the database form, so these are cheap now):**
1. **[restructure]** Remove `store_path_terms` from Appendix S, or mark it reserved.
2. **[edit]** Fix Storage §5.8's lost-swap sentence and the retry bound; set receipt retention.
3. **[restructure]** Move Capabilities §2.6, Core §7.10 and Hosts §2.5 to an experimental note outside the suite.
4. **[edit]** Correct Page 37's facts table: samod's status, the Keyhive sentence, Subduction.

**Before M5 (live sessions):**
5. **[restructure]** Outside-edit intake as diff3 on bytes with a named or nearest base; echo only at-or-ahead (C1, C2, M1, m7).
6. **[restructure]** Per-connection validation; `pkf` out of the document (M3).
7. **[edit]** M2, M5, M7, M8, M9; whole-branch merge only (M4).
8. **[edit]** Agent defaults, presence, branch coalescing (§4).

**Can wait:** hunk merges, compaction beyond "retire after N days", live replication, Obsidian live join, mobile, Keyhive.

**The smallest spike (about two weeks, one developer with agents).** Four parts; each has a number that decides something.

| Part | Build | Measure | Decides |
|---|---|---|---|
| A. Convergence and seams | samod server with a SQLite chunk adapter; a headless JS automerge-repo fuzz client; one document with `source` | 500 random histories with astral characters, combining marks, CRLF, a BOM: byte-identical on every peer, under UTF-8 and under UTF-16 indexing. A 2 MiB note with 200,000 changes: memory, load and first-sync time in samod and in a browser. Can a peer be held read-only? Can incoming changes be inspected before merge? Do two instances on one store see each other's changes? Does a clone at given heads exist? | m6, M3, M7, the 2 MiB limit, samod versus a JS sidecar |
| B. Flush | The flush loop into `pkf-store/2` on SQLite and PostgreSQL with a 10,000-entry manifest | Cost per flush, store growth per hour of typing at 2 s and at 15 s idle, kill at every step, a concurrent 50-step batch | M8 |
| C. Outside edits | A scripted carrier that lags 5–30 s and sometimes redelivers old versions; both intake algorithms (fork-at-last-state as specified, diff3 with a named or nearest base) | Every inserted token is unique. Count tokens lost, duplicated, or parked in a proposal over 1,000 histories, including a deliberate revert | C1, C2, M1: whether (a′) item 2 is right |
| D. Obsidian probe | A 200-line plugin, no server: log every editor transaction with its user-event annotation | What happens on a file switch in one tab, an external file write, a Properties edit, a rename, Templater; whether a programmatic dispatch triggers autosave | M6, and whether Hosts §2.5 is worth keeping |

Exit: A converges in 500 of 500 under one indexing choice; C shows zero lost and zero duplicated tokens for the chosen algorithm; D shows a transaction-level test that separates typing from everything else. If C fails for both algorithms, sessions do not run on carried folders at all.

---

### Scores

"Foundation for the owner's goal", 0–10. I score unrun design lower than earlier rounds did.

| | As written | After these recommendations |
|---|---|---|
| PKF 0.17 (Storage half) | 8.0 | 8.7 |
| PKF 0.17 (live documents: Operations §8, Capabilities §2.6, Hosts §2.5) | 4.5 | 7.5 |
| Core r17 | 5.5 | 7.8 |
| **Overall** | **5.8** | **8.0** |

Against 0.16, which I only skimmed: the database form is a clear improvement (a transactional head, an SQL independence test, snapshots that need no database). The live half answers the question 0.16 left open, but as written it adds more unproven surface than the rest of the suite combined, and two of its bugs silently lose text in the supported topology. As a thing to start building, 0.17 as written is no better than 0.16; with the live half cut to (a′) it is the better foundation.

### If I were the owner

I would keep the decision and shrink the design. Build the database form in M1 exactly as specified minus path terms. Run the four-part spike before another line of live specification is written, because three choices (samod or a JS sidecar, fork-merge or diff3, whether Obsidian can be bound at all) are currently settled by documentation rather than by a run, and the one I could check most closely, samod, comes with its author's warning attached. Then rewrite Operations §8 around one rule: Automerge merges keystrokes from people who are connected; anything that arrives as a whole file is a three-way text merge against a base that is named or honestly guessed, and when the guess is weak or the hunks overlap it becomes a proposal. That keeps the promise the format was built on, that the bytes are the vault, and it removes the machinery whose only job was to make a second source of truth safe.


## Review B · Codex gpt-6.3-astra

### 1. Assessment

**Keep the architecture. Rewrite the protocols that reconcile independently edited copies.** PKF 0.17 has a credible answer to what a vault *is* at every adoption level. It has a considerably weaker answer to what happens when two representations of that vault change independently.

I would build the folder and database encodings now. I would withhold the lossless-move, concurrent-write and live-replication guarantees until the failure cases below have executable answers.

References below are relative to `docs/design/redesign/`. I use **S** for `spec/pkf-0.17-storage.md`, **O** for `spec/pkf-0.17-operations.md`, **F** for `spec/pkf-0.17-files.md`, **Q** for `spec/pkf-0.17-query.md`, **C** for `spec/pkf-0.17-capabilities.md`, **H** for `spec/pkf-0.17-hosts.md`, and **R** for `engine/core-r17.md`.

#### Scores

| Area | Score | Assessment |
|---|---:|---|
| File format — Files, Types, Query | **8.0/10** | Excellent choice of ordinary files, conservative editing, optional identity, explicit ambiguity and separation of stored and effective values. Substantial attention to actual Obsidian behaviour. The normative appendices are missing from the 0.17 Files document, and Query has executable discrepancies. |
| Storage and interop | **6.5/10** | The logical model and byte representation are very good. The publication protocol is plausible and partially exercised. Authority transfer, garbage collection, projection consistency and recovery contain correctness holes. |
| Live co-editing | **4.0/10** | Automerge is a reasonable technology choice. The current protocol can silently discard, duplicate or misattribute edits, and its admission rules exceed the demonstrated capabilities of the implementation. |
| Core r17 | **6.5/10** | Strong thinking about checked writes, recovery, offline work and host integration. Too many independently specified state machines with overlapping responsibilities. The implementation and qualification plan is unusually broad. |
| Foundation for the owner's goal | **7.5/10** | The foundational decisions are mostly right and survive the necessary rewrites. The largest risks can be isolated behind optional capabilities without changing ordinary notes. |

The overall score reflects architectural potential, rather than an average or a production-readiness score.

##### Three strongest parts

1. **The bytes remain useful independently of the engine.** An id-less note, a peculiar YAML header, an unsupported value and an undecodable file can all survive unchanged. The distinction between navigation and safe targeting is particularly valuable for agents. F §§5–9, 12–13, `spec/pkf-0.16-types.md` §5.
2. **The independent implementation is a real design constraint.** Canonical inventories, raw content hashes, published SQL, bucket layouts, independent verification and rebuilding impose useful discipline. S §§3, 5–6.
3. **The design takes failure seriously.** The host measurements, crash experiments, preconditions, explicit refusals and proposal mechanism are considerably stronger than most designs at this stage. R §§4, 8–9, 13–14.

##### Three weakest parts

1. **Edit provenance is inferred from content.** The system repeatedly treats equality, similarity or the last observed version as evidence of what a writer actually saw.
2. **Atomicity stops at the database boundary.** Moving authority, deleting objects, synchronising live documents, restoring backups and accepting outside edits all cross that boundary.
3. **The suite promises more than its independently specified layers jointly establish.** Storage, Operations, Capabilities, Hosts and Core sometimes define different outcomes for the same event. Several conformance claims precede the necessary experiments.

---

### 2. File ⇄ database interop

#### 2.1 The model I would adopt

Keep the logical vault and both encodings. Make the following distinctions normative throughout the suite.

| Layer | Authority | What can rebuild it |
|---|---|---|
| Logical vault at a published revision | Canonical inventory and the exact bytes it names | Either complete encoding |
| Folder encoding | Actual directories, names, file bytes and supported mode information | A verified logical revision |
| Database encoding | Published head, immutable manifests, `contents` and bucket objects | A verified logical revision |
| Decoded index | Derived interpretation of a particular revision | Bytes, inventory and versioned interpretation rules |
| Live working state | Durable accepted edits, including work awaiting publication | Its own recovery records and backups |
| Replication state | Bases, acknowledgements, pending changes, moves and deletion records | Explicit replication history or a fresh bootstrap |

**There should be exactly one authority for publishing a given vault lineage at a time.** There can be many independently writable working copies. A change to a working copy becomes a new published revision through a defined reconciliation operation.

This still allows straightforward A0 editing. When the folder itself is authoritative, the engine observes the folder. When A5 is authoritative, an attached folder is a replica with a durable record of what it received and what it has changed.

I would distinguish four promises in the suite's adoption table.

- **Portability** — any committed revision can be recovered as ordinary files.
- **Replication** — independent changes can be reconciled without silently losing a version.
- **Live collaboration** — participants can exchange fine-grained edits while working.
- **Disaster recovery** — the service can recover its working state, receipts and coordination records.

Each needs a separate conformance claim. An implementation should be able to pass the first without implementing the other three.

#### 2.2 What lossless means

S §8 is a strong starting point. Its central guarantee should read approximately as follows.

> For a verified, representable selection of a logical vault at a named revision, encoding and decoding preserves the canonical inventory and every file's exact bytes. A complete transfer additionally preserves the separately identified sets it includes. The transfer receipt identifies anything outside that guarantee.

The qualification about the selection matters. A user who hears “lossless folder round trip” reasonably expects hidden files, editor configuration and empty directories to return.

| Item | Required behaviour |
|---|---|
| Note contents | Exact bytes, including BOM, CRLF, lone CR, final newline or its absence, YAML comments, quoting, order, whitespace and unsupported syntax. Never parse and reserialise during transfer. |
| Unknown files, binaries, ignored paths | Exact bytes. `ignore` affects interpretation and engine writes, never preservation. |
| Invalid UTF-8 and NUL in file contents | Preserve as opaque bytes. Report decoding limitations separately. |
| Names and paths | Preserve original UTF-8 spelling, case and normalization. Collision keys are derived. Never silently rename or normalize. |
| Invalid UTF-8 filenames | Refuse the exact transfer under the existing path grammar. A future raw-name archive profile could support these. |
| Empty directories | Preserve as `d` entries. Git needs an explicit representation convention. |
| File modes | Preserve the owner execute bit as specified. Distinguish recorded, evidenced and unknown modes. Use safe destination permissions for everything else. |
| Timestamps, inode numbers, ownership, ACLs, extended attributes | May differ. Warn when meaningful metadata will be discarded, particularly resource forks and executable permissions. |
| Hard links | Preserve each path's bytes. Report the loss of sharing. |
| Symlinks, reparse points, mount boundaries and special files | Refuse in the selected set. Never follow or silently dereference. |
| `.obsidian/`, `.github/`, `.gitignore`, other dot paths | Separately selectable host state, including nested dot paths. Offer a prominent “portable folder including editor settings” preset. |
| `.git/`, `.plainkeep/`, AppleDouble companions | Remain outside ordinary transfer. Move Git history through a repository or bundle. |
| Declared roots | Separate inventories with explicit remapping. Verify all selected objects. |
| Huge files | Stream and hash. Refuse an unsupported destination size explicitly. A decoding limit must not silently become a preservation limit. |
| Live state and history | Preserve the published revision. Report all retained drafts, unavailable participants, excluded branches and omitted history separately. |

Specific changes to S §8:

- **“Every flushed state” is incorrect.** A transfer normally carries one revision. Retention may already have removed earlier flushes. S §§7.6, 8.1, 9.2.
- **Host state needs a defined overlay.** `Projects/.settings/x` requires a `Projects` directory in the prefix-closed host manifest, despite the “dot paths only” rule. Define structural ancestors and how they intersect the vault manifest.
- **Check the combined destination namespace.** A vault and host manifest can each pass independently while their combination fails. Include generated history paths and remapped roots.
- **Make credential and executable-content handling honest.** Arbitrary bytes in notes, editor plugins, CI workflows or selected configuration can contain credentials. S §9.3 cannot guarantee that no credentials occur in a backup. Promise exclusion of engine-managed credentials, provide inspection and exclusion, and restore executable host state inertly until trusted.
- **Separate reference completeness from local fidelity.** A broken reference should not prevent the owner from taking out every locally held byte. Keep the stronger complete-reference claim, with a precise report of unavailable references.
- **Distinguish a Git tree from its working directory.** Filters, LFS, checkout conversion, empty directories, executable bits and `.gitkeep` can cause different inventories. State which one was imported and verify against that representation.

I would retain exact path spelling even though it produces refusals between some filesystems. A reversible refusal is preferable to an irreversible normalization.

#### 2.3 Where should bytes live?

**Keep the 0.17 split as the default storage profile.** It directly serves the owner's hosted-notes requirement and gives useful transactional properties for small, frequently edited documents.

The precise rule deserves more attention. S §5.2 is a path-and-size rule, rather than a note-versus-binary rule.

- `Scan.MD` and a small `notes.txt` go to the bucket.
- A small ignored `Archive/old.md` goes into `contents`.
- `plainkeep/example.bin` goes into `contents` if small enough.
- An 8,388,609-byte Markdown document goes to the bucket.
- Selected host files and external-root files always go to the bucket.

That determinism is useful. Activation and indexing changes cannot cause wholesale relocation. Describe the rule accurately everywhere, including R §8.1 and the suite.

**8 MiB is a reasonable starting default, not an architectural constant.** Make the placement policy a versioned property of the storage profile, keep the current deterministic rule for interoperability, and measure its behaviour before introducing alternatives. The logical tree must remain independent of placement.

| Alternative | Judgment |
|---|---|
| 0.16 — everything in the bucket, DB as index | Simpler independent object recovery, but ordinary note edits require cross-system publication and the database does not contain the notes the owner wants it to contain. |
| Everything in the database | Attractive for small local vaults. Large attachments make backup, replication and database growth expensive. Worth supporting as an optional compact profile later. |
| Content-addressed blobs for everything | **Already substantially implemented.** Both `contents` and bucket objects are keyed by raw SHA-256. Keep this. Define reachability across both explicitly. |
| Git-like immutable objects and directory trees | Excellent model for structural sharing, historical comparisons and large inventories. Preserve `pkf-tree/2` as the interchange representation. Consider an internal Merkle tree when measurements justify it. |
| One SQLite file as the vault | Useful packaging or offline database representation. Unsuitable as the only canonical user-facing format because ordinary Markdown tools lose direct access. |
| Turso/libSQL replicas | Potential database adapter. Does not resolve outside file edits, bucket consistency or vault-level conflict semantics. |
| PGlite, ElectricSQL, PowerSync | Useful for local relational projections and application clients. Replicating mutable tables independently risks publishing inconsistent vault revisions unless the application supplies the transaction and reconciliation protocol. |

One important performance point: S §5.5's delta manifests reduce stored bytes. **They do not eliminate the cost of computing a SHA-256 over the full canonical inventory for each new tree.** Measure that cost alongside note writes, projection updates, retention and backup traffic.

#### 2.4 Is continuous two-way sync necessary?

For moving a vault between levels, **no**. For living at A5 while continuing to use Obsidian, Git and arbitrary local editors every day, **yes**.

The latter should be an optional capability with its own protocol. C §2.6 currently combines file replication with live-document replication. I would separate them.

##### A folder replica protocol

Every replica needs durable, device-local state containing:

- Store identity, store generation, last acknowledged revision and manifest.
- Per-path base identity, raw hash, and access to the actual base bytes.
- Known path incarnation, confirmed rename information and deletion records.
- Pending local versions, their provenance, operation IDs and acknowledgement status.
- A record of engine-originated writes sufficient to identify their actual delivery.

Watchers are hints. Periodically reconcile a complete inventory, and always do so after watcher overflow, sleep, checkout, disconnection or recovery. Never trust modification time and size alone.

For each changed file, define `B` as the established common base, `L` as the local candidate and `R` as the current published version.

| Condition | Outcome |
|---|---|
| `L = B`, remote changed | Apply `R` through a checked local write. |
| `R = B`, local changed | Submit `L` with its original base and path incarnation. |
| `L = R` | Acknowledge and advance the base. |
| Both changed, known base, eligible text | Conservative three-way merge. Publish a clean result only after validation and a fresh precondition check. |
| Overlap, incompatible structured changes or unknown base | Preserve all versions in a durable proposal. |
| Concurrent binary replacement | Preserve both versions. Require explicit resolution. |
| Delete versus edit | Preserve the edited version and the deletion intent. |
| Rename versus edit | Follow a confirmed identity-preserving rename. Otherwise propose the association. |
| Concurrent distinct renames or delete/recreate | Resolve explicitly using the recorded path incarnation. |

A unique, verified note ID or an acknowledged rename operation can establish continuity. File IDs within a single filesystem can provide supporting evidence. Similarity and matching hashes are useful for suggesting moves, never sufficient to establish identity.

**Absence alone is not a deletion.** A transport may have evicted, delayed, excluded or temporarily hidden a file. Remote deletion needs an explicit operation, and its record must survive until relevant replicas acknowledge it or are forced through a fresh bootstrap.

When history necessary for reconciliation has expired, bootstrap from a current snapshot while retaining every unresolved local version. Never overwrite local working files merely because their cursor has expired.

##### The deeper limitation of outside edits

Suppose these are three successive observations.

```text
F5     A
F9     A + B
Y      A + C
```

`Y` could be an old editor buffer based on F5 that added C. It could also be an intentional edit of F9 that removed B and added C.

The bytes alone cannot distinguish these histories. Retaining every prior flush does not supply the missing information.

A Git parent, an editor's actual loaded version, or an SQL client's original read version can supply a base. The last version written to a particular disk is insufficient if an editor retained an older buffer.

This is why I would make **unknown-base handling a first-class outcome**, even if it increases the number of proposals. There is no algorithm that universally preserves both intentions from these three byte strings.

#### 2.5 SQL interoperability and portable exports

S §6.2 is one of the most valuable parts of the design. Keep the ability to independently read and publish the store using ordinary SQL, an object client and SHA-256.

Separate three interfaces.

| Interface | Contract |
|---|---|
| Physical storage | Published `pkf-store/2` tables and object layout for independent implementations, recovery and migration. |
| Relational reading | Versioned, stable, read-only views for SQL users, BI, scripts and applications. |
| Writing | Exclusive independent publication through the documented transaction, or checked online submissions through an operation interface. |

I would publish views such as `pkf_v1_state`, `pkf_v1_files`, `pkf_v1_notes`, `pkf_v1_properties`, `pkf_v1_items`, `pkf_v1_links` and `pkf_v1_diagnostics`.

The contract should expose the source revision, tree hash, index revision, codec and resolver versions, projection freshness, path, raw hash, stable ID when present and decoding status. Preserve exact decimal representations and the distinction between absent, null, empty and unsupported values.

Readers must be able to get a consistent snapshot or an explicit stale indication. An index that is behind should never quietly serve as current.

**Do not make `UPDATE notes SET body = …` a supported write route.** Reconstructing the exact original headers, line endings and syntax from relational values is impossible in general. An online SQL integration could submit an immutable request into an authenticated inbox with an expected base and receive an outcome.

Keep §6.2 as an exclusive maintenance/import protocol. The variant in R §8.1 that exercises an independent writer during a live session should become a separate conflict-reconciliation test.

##### A3–A4 export

Offer two portable products:

1. **The existing folder archive**, including manifests and verification instructions. Tar and ZIP are sufficient initially. SQLite Archive is already contemplated in S §7.5.
2. **An optional self-contained SQLite snapshot** containing the same public views, immutable source revision and every referenced byte, including bucket assets. Use chunked storage for oversized objects, or explicitly document size limits.

The second is valuable for researchers, SQL users and offline applications. It needs a documented archive profile. Copying an active SQLite database file or shipping `pkf-store/2` without its bucket does not produce that artifact.

Defer Parquet until there is an actual analytical consumer. It makes sense as a derived export of the public views.

#### 2.6 Hosting, permissions and search

Reserve the following now, without adding anything to ordinary Markdown.

- A store identifier **and a generation identifier**. A sequence number alone becomes ambiguous after restoration or branching.
- A vault-scoped identity for receipts, cursors, snapshots, objects, leases and live documents.
- Explicit authorization of historical reads, exports and raw object retrieval. A caller knowing a SHA-256 must not thereby gain access to its bytes.
- A separation between the privileged independent-store interface and regular application access.
- A schema and extension-version migration contract.

One schema and bucket prefix per vault is reasonable initially. Shared tables with a mandatory vault key are also viable, provided isolation is tested against every query, relationship and object access. PostgreSQL table owners normally bypass row-level security, which matters when designing the service role. [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

Full-text and vector indexes belong in derived extensions. Key them by entry, raw hash, extraction version, chunk and model where applicable. Apply authorization before returning hits, snippets, counts or related objects. Rebuild them freely. Neither embeddings nor search indexes belong in the logical vault.

#### 2.7 Automerge and stored bytes

The best relationship is **published bytes plus a durable collaborative working state**.

Use PostgreSQL or SQLite for the live service's maps, incremental changes, snapshots, acknowledgements and recovery records. S §5.15 has the right general placement. Automerge's storage format should remain an implementation detail of the live capability.

I would change three things.

1. Keep authoritative path, permissions, session ownership and flush metadata outside the participant-editable CRDT. The collaborative document can contain the shared text.
2. Distinguish acknowledgement that an edit is durable from acknowledgement that its text has been published into the vault. A held flush can remain held indefinitely.
3. Define an explicit, recoverable mapping between a published raw hash, document generation and included Automerge heads.

An ordinary take-out carries the published note bytes. It also reports, per document, pending work, held flushes, excluded branches and unavailable participants. Offer separately selected draft recovery and an optional history archive containing document IDs, heads, paths, source digests and branches.

History export needs stronger consent because it can disclose deleted text and private work. Verify the exported document against the pinned revision and distinguish later changes from that revision. Importing the archive must not automatically reconnect old live participants.

A full service backup is different again. It must include the working state and all referenced storage required to recover accepted edits.

---

### 3. Correctness findings

#### 3.1 Evidence checked

I read the two storage test scripts and results in `SCRATCH/r12/storage/`, including `schema.sql`, `listing62.sql`, `exercise.py`, `exercise2.py`, `RESULTS.txt` and `RESULTS2.txt`.

The supplied runs report successful SQLite 3.54.0 and PostgreSQL 17.11 exercises. I checked the extracted schema and SQL listing against the specification.

I also ran independent, in-memory SQLite 3.42.0 experiments with foreign keys enabled, using the published DDL and parameter-bound §6.2 listing.

| Experiment | Result |
|---|---|
| Reconstruct S §3.6 example | Matched `7eb4bee5…d844`. |
| Change `Roof.md`, add PDF, delete old note | Published sequence 2. Independently reconstructed inventory and bytes matched tree `69b0012e…f1d2`. |
| Retry with stale expected sequence | No winning row. Explicit rollback left head unchanged. |
| Freeze, then mark moved using §5.7 | No winning row. |
| Freeze, then reactivate using §5.7 | No winning row. |
| Insert file entry with null size, hash and location | Accepted. |
| Store head conflicting with its referenced history row | Accepted. |
| Pin nonexistent manifest | Accepted. |
| Release session then execute the published path-term check | No active row returned. |
| Two principals using the same request ID | Second insert collided. |

These exercises establish useful SQL behaviour. They do **not** establish a complete implementation round trip. The scratch decoder is a stand-in, the comparison covers selected relational data, and my test used an in-memory object map. `exercise2.py:10–45` also substitutes SQL literals rather than exercising driver parameter binding.

I did not run PostgreSQL, a real object service, the production codec, Automerge or Obsidian.

#### 3.2 Critical findings

| ID | Location | Failure and fix |
|---|---|---|
| **C1** | O §8.8:2539–2564, R §§7.1, 7.6, C §2.6.6 | A delayed F5 save reaches a store at F9. Applying `diff(F9,Y)` on a fork at F9 deletes intervening changes. Require the actual writer base. Preserve an unbased version as a proposal. |
| **C2** | O §8.8:2544–2546, R §7.6:1581, C §2.6.6 | An intentional restore equals a retained historical state. It is classified as an echo and overwritten at the next flush. Recognize actual delivery IDs and causal acknowledgements. Treat unexplained historical content as a candidate edit. |
| **C3** | S §§5.6–5.7:656–693, 7.3:1233–1256 | `WHERE state = 'active'` makes both `frozen → moved` and `frozen → active` impossible. Reproduced. Specify separate transitions with an expected source state, exact term, sequence and transfer ID. Recover ambiguous destination activation through a durable status record. |
| **C4** | S §§5.8:758–762, 5.10:813–855 | Collector identifies an old unreachable object. Writer re-PUTs and verifies identical bytes. Collector deletes the key using its earlier decision. Writer publishes a head referencing missing bytes. Double-reading the head and refreshing object age do not serialize these events. Introduce a durable reservation/deletion protocol or disable concurrent collection. |
| **C5** | O §8.5:2330–2346, R §§7.3, 15:2546 | An authorized peer changes another root field, replaces `source`, or supplies another actor. Core admits enforcement may happen only after acceptance. Validate candidate changes before canonical persistence and relay. Reject invalid sessions, preserve their private drafts and require a clean resynchronization. |
| **C6** | C §2.6.5:372–397, §2.6.9:497–500 | A re-created file with identical bytes is regarded as a stray copy and removed. An absent path can also be interpreted as a deletion without retained intent. Track path incarnations and explicit acknowledged deletes. Never infer a new file's identity from equality alone. |

C3 also has a distributed failure beyond the broken SQL. If the destination commits activation and the acknowledgement is lost, indiscriminately unfreezing the source creates two authorities. A timeout is insufficient evidence that activation failed.

C4 is similarly independent of any particular provider. [S3 versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html) can help implement safe deletion of a particular object version. A generic store still needs to coordinate collection with publication, pins and reuse.

#### 3.3 Major findings

| ID | Location | Scenario and correction |
|---|---|---|
| **M1** | S §5.7:715–727 | After release, the check selects only active session rows. A delayed session flush finds none and can proceed as an ordinary publication. Require a positive match of holder, path and term for a session publication. Serialize release with publication. |
| **M2** | S §§7.2–7.3, R §8.1:1820–1842 | Storage previews before pinning. Core pins first. A flush can change the selected inventory after approval, while edits accepted after the flush can be stranded by the move. Quiesce sessions before the final move pin, bind approval to the verified digest, and package remaining work explicitly. |
| **M3** | S §§4.1, 7.2:1200–1204, 9.3 | Hashing and individually verifying files does not establish that the collection ever coexisted. A concurrently changing pair can produce a mixed revision. Require filesystem snapshots or effective quiescence for a point-in-time guarantee. Otherwise promise a verified observed inventory and disclose the weaker consistency. |
| **M4** | S §§5.10, 5.13:1007–1023, 9.3 | Snapshot publication checks existing bucket objects by size only. Equal-length corruption can survive publication. The snapshot reading procedure omits host and root verification. Verify every selected manifest and its reachable bytes, then publish. Recover a crash between `head.json` and snapshot registration. |
| **M5** | S §§5.10, 5.15, 9.3, R §§7.10:1776–1784, 8.2 | Live log/checkpoint objects share the bucket namespace but are explicitly absent from manifests. The collector's live set does not include them. A schema-only backup can also omit a separate live schema. Define complete reachability, including live, feature-log, checkpoint and recovery objects. |
| **M6** | S §§2.3, 8.1, R §§7.10:1783–1785, 15:2558, F §12.4 | `plainkeep/log/` must survive under Storage, while Core omits it from live-replicated heads. External-ID tombstones have no settled portable location. A transferred vault can acquire different operational meaning or resurrect records. Persist indispensable shared state as specified ordinary files, or narrow the portability claim explicitly. |
| **M7** | S §5.11:873–917, Appendix S.2 | Changing a heading in `B.md` can invalidate `[[B#old]]` in unchanged `A.md`. Neither a changed path nor an added/removed path need identify that dependency. Similar problems occur with identity contests and configuration changes. Specify dependency invalidation and a full-rebuild fallback, including when the old indexed manifest has expired. |
| **M8** | S Appendix S:1826–1886, S.2 | Nullable SQL checks permit malformed file entries, head fields can disagree with the referenced record, and pins need not name manifests. Reproduced. Add explicit file non-null checks, store-specific location validation, composite head consistency and manifest references for pins. Validate SQLite byte storage classes. |
| **M9** | O §3.5:629–637, S:1854–1865, O §§6.7, 8.6 | Idempotency is scoped by principal, vault and request ID, while the DDL uses a globally unique request ID. The CRDT message contains only the request ID. A retry or another principal can collide. Use a scoped request identity plus durable per-step and per-attempt identities. |
| **M10** | O §§8.4:2283–2285, 8.7:2486–2504 | A successful file flush followed by another editor's save before recovery can cause the first insertion to be replayed. A no-change flush can stop before completing pending receipts. Recover from durable publication evidence, hold ambiguous file outcomes, and complete receipts even for verified no-change publication. |
| **M11** | O §§3.5:625, 8.6:2387–2401, 8.10, R §7.7 | An approved preview is verified at the change's own heads, while the actual merged result can differ. The person approved different bytes. Bind approval to the resulting text at commit, or issue a fresh preview and contest the changed result. |
| **M12** | O §8.6:2445–2451, R §§7.4:1511–1514, 15:2550 | Operations stages a fork until an atomic batch commits. Core discusses visible edits followed by inverse changes on failure. Observers can act on intermediate text. Persist a prepared change with a transactional outbox, or refuse atomic plans containing live steps initially. |
| **M13** | S §5.8:781–787, O §§4.4, 7.4:1922–1924 | A publication elsewhere in the vault can turn an unchanged file edit into `contested`. Retry limits also differ. Revalidate the actual read set and operation preconditions. Separate head contention from semantic conflicts. |
| **M14** | S §§4.4:444–447, 5.11:924–933, Appendix S | The store claims every representable path fits, while paths are indexed text keys and decoded bodies can exceed database field limits. A large `.md` in the bucket still requires a potentially enormous SQL body. Publish backend profiles, path limits, streaming rules and explicit partial-decoding states. |
| **M15** | S §§5.13, 9.3, R §8.2:1911–1912 | Restoring an older database beside newer snapshots and live peers allows sequence reuse, snapshot-key collisions and replay of later text. Introduce fresh store generations, isolate snapshot namespaces and quarantine returning changes from the retired generation. |
| **M16** | S §§2.4, 3.2, 3.5, 7.2 | Generated `.automerge/` history changes the host manifest after selection. A whole `save()` may also contain work beyond the pinned publication. Give generated history its own pinned inventory, collision rules, declared frontier and explicit omitted-document report. |
| **M17** | F:21–22, §15:1112–1113, §16:end, suite §§3–4 | Files claims version 0.16 internally, and the 0.17 document ends without its normative appendices H, C, N, L, I and R. They exist in `spec/pkf-0.16-files.md`. Restore them or incorporate an exact version explicitly before implementing the codec. |

M7 deserves an additional qualification. The promise that arbitrary edits to decoded tables are overwritten at the next reconcile is also too strong. A modified `body` with an unchanged `raw_hash` and current `store_index` can evade the specified checks. Restrict decoded-table writes, or define integrity validation sufficient to detect them.

For M8, SQL `CHECK` accepts an unknown result. `size >= 0` does not exclude null. The distinction is documented in [PostgreSQL constraints](https://www.postgresql.org/docs/17/ddl-constraints.html). Appendix S.2's prose rejects some of these states, but the schema and independent adoption procedure should enforce or reliably detect them.

For M14, see [PostgreSQL B-tree limits](https://www.postgresql.org/docs/current/btree.html), [PostgreSQL field limits](https://www.postgresql.org/docs/current/limits.html) and [SQLite limits](https://sqlite.org/limits.html).

#### 3.4 Smaller but executable discrepancies

| Severity | Location | Finding and fix |
|---|---|---|
| Major | Q §§3.7:316, 6:635 | `in_folder: ""` must match every candidate. The published SQL checks for a leading slash instead. Special-case the empty operand. Reproduced. |
| Major | Q §§4:407–418, 6:580–584, 648–658 | Equal date and datetime instants should tie on path. SQL subsequently orders their different `v_text` spellings. Reproduced. Use rank-specific expressions for ordering and pagination. |
| Minor | Q §6.1:559–595, S §5.11:956–965 | `query_files`, `query_values` and `query_link_props` conflict with the restriction to `x_` extension names if implemented as persistent additions. Specify their namespace or define them as temporary projections. |
| Minor | S §3.1 | ABNF quoted literals are ordinarily case-insensitive. Use case-sensitive literals for the magic and lowercase entry kinds where required. |
| Major | S §§5.10, 8.1, 9.2 | Thinning history removes information later promised for exact per-change attribution. Retain the necessary summaries or mark the exported interval as incomplete. |
| Major | S §7.2, R §8.1 | Core permits partial transfers for a broader refusal set and permits unverifiable modes. Storage requires stronger refusal or accepted evidence. Define separate exact and explicitly incomplete export claims. |

---

### 4. Peers and prior art

| System | What is worth borrowing |
|---|---|
| **Obsidian Sync** | Ordinary editable Markdown remains central. Conflicts use diff-match-patch for Markdown, with alternative conflict handling and different treatment for other formats. Its documented limitations illustrate why silent text merging needs recovery history. [Obsidian Sync troubleshooting](https://help.obsidian.md/sync/troubleshoot) |
| **SilverBullet** | Closest useful precedent for the file side. It welcomes other editors, reconciles from common content, exposes conflicts, and creates sibling versions for unmergeable binaries or large text. PKF should put unresolved structured edits into proposals to protect YAML. [Collaboration](https://docs.silverbullet.md/Features/Collaboration) |
| **mdbase** | The closest precedent for Markdown as an independently accessible structured database. Its filesystem authority and implementation-independent specification support PKF's Files and Query direction. PKF adds a much more demanding hosted representation. [Specification 0.3](https://mdbase.dev/spec/) |
| **Logseq DB** | Its documentation explicitly explains that standard Markdown export omits graph information and offers richer alternatives such as EDN and SQLite. This is the outcome PKF's byte-native storage avoids. [DB version and export formats](https://github.com/logseq/docs/blob/master/db-version.md#export-and-import) |
| **Anytype** | Any-Sync is relevant to local object replication. The Anytype team describes Any-Block as the native representation and Markdown as an export. Useful precedent for offline collaboration, a different portability contract. [Any-Sync](https://github.com/anyproto/any-sync) · [Anytype team's format explanation](https://github.com/orgs/anyproto/discussions/177) |
| **Notion** | Markdown, CSV and HTML exports are useful escape routes, but Notion explicitly warns that re-uploading cannot immediately recreate the workspace. PKF should measure restoration, including identities and references, independently of export usability. [Export your content](https://www.notion.com/help/export-your-content) |
| **Outline** | PostgreSQL alongside local or S3-compatible file storage is conventional and workable. Its separate Markdown and richer export formats illustrate why product state and portable documents need explicit boundaries. [Hosting requirements](https://docs.getoutline.com/s/hosting/doc/requirements-ULdYnwi4wG) · [File storage](https://docs.getoutline.com/s/hosting/doc/file-storage-N4M0T6Ypu7) · [Export](https://docs.getoutline.com/s/guide/doc/export-Da6C7HqL8M) |
| **Git** | Immutable content, trees, commits, explicit parents, independent verification and three-way merge from a common ancestor. Borrow the distinction between content identity and revision ancestry. Equal file hashes do not imply equal intent. [Git objects](https://git-scm.com/book/en/v2/Git-Internals-Git-Objects) · [Three-way file merge](https://git-scm.com/docs/git-merge-file) |
| **Dolt** | Versioned relational data and cell-level conflicts based on stable primary keys. Useful for understanding merge granularity. PKF's projections cannot safely become independently merged authoritative cells because the original YAML has syntax and bytes beyond those cells. [Dolt conflicts](https://www.dolthub.com/docs/concepts/dolt/git/conflicts/) |
| **Automerge-repo** | Incremental storage, snapshots and merging from retained changes are directly useful. Storage compaction and destructive history retirement have different semantics. Automerge also explicitly distinguishes captured edits from diff-derived updates. [Storage](https://automerge.org/docs/reference/under-the-hood/storage/) · [Merge rules](https://automerge.org/docs/reference/under-the-hood/merge-rules/) · [`updateText`](https://automerge.org/automerge/api-docs/js/functions/updateText.html) |
| **Turso/libSQL** | Embedded replicas provide local reads and, by default, forward writes to the primary. Turso distinguishes these from its newer sync offering. Both are infrastructure choices and leave PKF responsible for file interpretation and reconciliation. [Embedded replicas](https://docs.turso.tech/features/embedded-replicas/introduction) |
| **ElectricSQL, PGlite, PowerSync** | Useful patterns for synchronizing authorized relational subsets into local applications and handling writes separately. Appropriate for a client-side query model. They do not establish atomicity between a PKF manifest, bucket and ordinary filesystem. [Electric writes](https://electric.ax/docs/sync/guides/writes) · [PGlite sync](https://pglite.dev/docs/sync) · [PowerSync JavaScript SDK](https://github.com/powersync-ja/powersync-js) |

[Ink & Switch's original local-first essay](https://www.inkandswitch.com/essay/local-first/) is a good test of the product goal. A downloadable archive establishes useful portability. Local-first operation additionally requires usable local data, offline editing and eventual reconciliation. A5 should eventually provide all three.

I checked the cited public documentation and available source code. I did not independently test these products' current synchronization implementations, establish exact Anytype export fidelity, or benchmark their performance against PKF.

---

### 5. Ranked recommendations

| Rank | Change | Recommendation |
|---:|---|---|
| **1** | **[rewrite]** | Rewrite S §§7–9 around named revisions, capture consistency, explicit transfer claims and a recoverable authority-transfer state machine. Make ordinary verified copying independently shippable. |
| **2** | **[rewrite]** | Replace O §8.8, C §2.6.6 and R §7.6 with one outside-edit protocol. Require provenance, distinguish a revert from delivery, preserve unbased edits, and merge text conservatively. |
| **3** | **[rewrite]** | Rewrite S §5.10 around complete reachability and serialized reservations. Cover manifest chains, pins, active uploads, snapshots, live objects, backups and interrupted collection. Start with collection disabled. |
| **4** | **[restructure]** | Split folder replication from Automerge collaboration. A folder replica must work with a plain editor even if no live document exists. Defer cross-member CRDT replication. |
| **5** | **[restructure]** | Introduce an authenticated live-document admission and publication layer. Keep immutable participant-editable text separate from privileged metadata. Give one process responsibility for each open document initially. |
| **6** | **[restructure]** | Publish versioned read views and separate exclusive SQL publication from online checked writes. Define freshness, schema migration and independent read/write conformance separately. |
| **7** | **[restructure]** | Define portable shared state precisely. Resolve external-ID tombstones, feature logs, branch recovery and attribution gaps before claiming identical behaviour after transfer. |
| **8** | **[edit]** | Harden Appendix S constraints, fix scoped idempotency, session release, contention retries, snapshot verification and severity/refusal inconsistencies. |
| **9** | **[edit]** | Restore the missing Files appendices and correct Query's executable counterexamples. Give each normative algorithm exactly one owning document. |
| **10** | **[restructure]** | Reduce the first live release to authenticated co-editing, checked Operations splices, whole-branch review and reliable flush/recovery. Defer arbitrary hunk application, Obsidian live joining and multi-server operation. |

##### The move protocol I would actually specify

```text
Source active
    → draining
    → frozen(transfer_id, source_revision)
    → moved(destination_generation)

Destination
    → staged(transfer_id, source_revision)
    → verified
    → active(destination_generation)
```

A frozen source can return to active only after durable evidence that the destination activation was cancelled or can no longer occur. Activation is idempotent by transfer ID. Recovery checks both records. An unreachable destination leaves the source frozen until the uncertainty is resolved.

For a folder, the engine can fence its own writers only. An externally editable folder cannot participate in a universal exclusive-authority protocol. Offer an explicit handover with detection of subsequent edits and a retained recovery path.

##### What I would cut now

- Automatic nearest-version selection for outside edits.
- The promise to distinguish every echo by retained byte equality.
- Simultaneous online independent SQL mutation and managed live writing as a baseline capability.
- Partial branch merging before whole-branch recovery is proven.
- Cross-member live replication, arbitrary live-history compaction and mobile binding from the initial implementation scope.
- Additional database adapters, Parquet and a Merkle-tree optimization until the current representation is measured.

None of these cuts require changing ordinary vault files.

---

### 6. Priorities and the smallest convincing test

R §14 makes M0 the kit and codec, M1 the first engine implementation and M3 production storage. I would change the gates.

#### Before M0

1. Restore the normative Files appendices and fix the version inconsistencies.
2. Freeze the precise logical inventory grammar, byte-preservation contract and host overlay rules.
3. Add independently generated expected manifests, malformed-manifest cases, Query counterexamples and exact byte fixtures.
4. Define the distinction between portable content, published history, live working state and replica state.

#### Before M1

1. Fix the Appendix S invariants and idempotency scope.
2. Specify the independent SQL writer's exclusivity and restart behaviour.
3. Implement verified **copy** in both directions. Keep move disabled until the transfer state machine passes failure injection.
4. Implement full index rebuild first. Introduce incremental reconciliation only against a differential rebuild test.
5. Skip concurrent garbage collection initially. Establish the retention and reachability contract before exposing any destructive collector.

M1 presently includes two stores, operations levels 1 and 2, recovery, plans, custody, indexing, search, CLI, MCP, transfer and a desktop bridge. I would put its storage proof in a smaller milestone ahead of the rest.

#### Smallest test that would prove the core proposition

Use a real temporary folder, SQLite with foreign keys enabled, and a real directory bucket. Two independent programs are required. One implements the encoding. The other knows only the published specification.

##### Inputs

A fixture of roughly 15–20 entries is enough.

- An id-less Markdown note with BOM, CRLF, comments, unusual YAML quoting and no final newline.
- Two notes sharing an ID.
- A normal linked note and target with a heading.
- Invalid UTF-8 and NUL-containing files named `.md`.
- An ignored note, a `.base` file, a canvas and an unknown binary.
- A binary duplicated at two paths.
- A zero-length file, executable script and empty directory.
- Composed and decomposed Unicode spellings on a supporting filesystem.
- Markdown files of exactly 8,388,608 and 8,388,609 bytes.
- Selected `.obsidian/` state, a nested dot path and an excluded dot file.
- One declared-root attachment.

Use separate negative fixtures for symlinks, destination collisions, unreadable content and corrupt objects.

##### Steps and acceptance criteria

| Step | Required result |
|---|---|
| 1. Independently inventory the source | Record exact paths, kinds, full file bytes, lengths, raw hashes and separate vault, host and root manifests. |
| 2. Import into SQLite and directory bucket | Correct location for every entry. No ID creation or byte changes. |
| 3. Stop the engine | Independent reader reconstructs every inventory using SQL, object reads and SHA-256 alone. |
| 4. Export to fresh folder | Independent walker confirms byte-for-byte equality of canonical manifests and each regular file. Report every exclusion. |
| 5. Independent SQL edit | Change a note, add a PDF, delete another file and publish the new head. Repeat with the stale head and require full rollback. |
| 6. Restart and reconcile | The engine sees exactly the independent edit. Drop and rebuild all derived rows. Compare every column permitted by S §5.11. |
| 7. Edit the exported folder externally | Rename a file, change a heading referenced elsewhere, alter only YAML formatting and replace a binary. Import a fresh database and independently verify the new revision. |
| 8. Inject failures | Kill before and after each publication boundary. Recovery yields exactly the old or the complete new revision. Corrupt or remove an object and require a named refusal. |
| 9. Exercise independence from the service | Produce a bucket snapshot, make the database unavailable, and reconstruct the same selected revision solely from the snapshot. |

Measure **zero unexplained byte differences, zero missing entries, zero cross-revision mixtures, zero silently discarded versions and zero divergent decoded rows**. Also record elapsed time, memory, stored bytes, write amplification and object requests.

Run the same suite against PostgreSQL and a real S3-compatible service before M3.

The decisive demonstration is straightforward. Someone who has never installed plainkeep can extract the owner's vault from the database, edit it using ordinary tools, and return it through the documented protocol without losing a byte or silently changing its interpretation.

---

### 7. Against the Fable review

I formed the assessment and tested the SQL independently before reading `pages/39-advisor-review.md`.

I agree with its primary live-editing diagnosis. I disagree with its confidence in Storage and with parts of its recommended reconciliation algorithm.

#### 7.1 Diff3 versus Automerge

Fable's most important recommendation is directionally correct.

For an outside editor that supplies only a whole file, a three-way text merge against established base bytes is generally easier to explain, verify and recover than manufacturing historical Automerge operations.

I would use this decision table.

| Input | Treatment |
|---|---|
| Native Automerge changes from an admitted participant | Preserve their causal identity and merge using Automerge. |
| Checked Operations edit with an established live base | Apply narrow, validated splices. Preserve consent conditions. |
| Whole file with a proven base | Compute a conservative three-way text merge against current text, then apply the accepted result as a single checked live change. |
| Whole file with an uncertain base | Preserve it as a proposal. Show likely bases to the reviewer. |
| Binary, invalid text, uncertain structural overlap | Preserve both versions for explicit resolution. |

“Diff3 on bytes” needs qualification. Preserve byte spelling, BOM and line terminators, but calculate text edits at safe boundaries. Never split UTF-8 sequences, silently normalize line endings or insert conflict markers into YAML. Independently validate the resulting header and any affected selectors.

**I reject nearest-base automatic merging.** A clean merge against the wrong base can be more dangerous than a visible conflict. The example in §2.4 demonstrates why.

I also would not prohibit Automerge fork-and-merge categorically. With a genuine retained causal base and a reliable fine-grained edit, it can be appropriate. The underlying error is inventing causality for a file snapshot.

#### 7.2 Finding-by-finding

| Fable finding | Verdict |
|---|---|
| **C1 — stale-base deletion** | **Agree, critical.** Reject the nearest-base fallback. The supported carrier topology alone makes this a release blocker. |
| **C2 — deliberate restore discarded** | **Agree, critical.** “At or ahead” is an incomplete echo test. A known state may arrive through a different operation. Use delivery provenance. |
| **M1 — recovery duplicates edits** | **Agree.** Comparing distance to X and N cannot prove which state the editor saw. Use durable publication evidence or preserve both possibilities. |
| **M2 — move strands edits** | **Agree, raise to critical with the SQL transition defect.** Drain before pinning, preserve unresolved drafts and solve ambiguous activation. |
| **M3 — role and actor enforcement** | **Agree.** The server must validate before canonical admission. A rejected local change can remain on a private client fork. Convergence then requires resetting or rebasing that client. |
| **M4 — hunk merge duplicates and loses identity** | **Agree.** Whole-branch merge first. Later partial acceptance needs durable per-hunk idempotency and a new branch base. |
| **M5 — CRLF and BOM** | **Partly agree.** The stock binding has a real offset problem for CRLF. O §8.5:2349 already states a CodeMirror-wide restriction. BOM alone does not inherently cause the same offset error if preserved throughout. Restrict unqualified bindings and test them. |
| **M6 — non-typing editor transactions** | **Agree with the risk, unproven occurrence.** The binding implementation accepts document-changing transactions other than its reconciliation transactions. Whether Obsidian actually reuses a view in the dangerous sequence needs instrumentation. |
| **M7 — sync server and writer separation** | **Agree.** R §11.2:2262–2263 specifies distinct processes without a sufficient ordered notification and acknowledgement contract. Start with one owner per document. |
| **M8 — cadence and whole-vault contention** | **Agree with the mechanism.** The proposed 10–15-second idle and 60-second maximum are hypotheses. Benchmark them and test commit grouping, fairness and minimum durability independently. |
| **M9 — restore reintroduces live work** | **Agree, with existing partial coverage.** R §8.2:1911–1912 already discusses fresh live epochs for device recovery. Extend it explicitly to database point-in-time recovery, replicas and bucket snapshot namespaces. |

I checked additional implementation details against primary source.

- The [Automerge CodeMirror conversion code](https://github.com/automerge/automerge-codemirror/blob/main/src/codeMirrorToAm.ts) directly uses editor offsets for splices and filters reconciliation or empty transactions. It does not independently establish that an edit was intentional user typing.
- [CodeMirror's state implementation](https://github.com/codemirror/state/blob/main/src/state.ts) documents its default line splitting. This supports the CRLF concern.
- Current [samod source documentation](https://github.com/alexjg/samod/blob/main/samod/src/lib.rs) describes document/peer sharing policy, read-only peers and binding authenticated transport identities. That improves confidence in connection-level controls. I could not establish a sufficient pre-admission validation hook for individual Automerge changes, or prove author identity from an authenticated delivering peer.

#### 7.3 Where I disagree more substantially

**Storage does not yet “hold.”** Fable §3 gives it 8.0. The SQL works on the exercised happy path, but the frozen-head transition is impossible as specified. The collector race can leave a newly published file unreadable. The schema accepts states its prose prohibits. Snapshot publication and recovery also have gaps.

**I would not simply drop path fencing.** A single vault writer term can be sufficient if one authority actually serializes all modifications, session changes and publication. Even then, session closure and replacement need a generation check to reject delayed flushes from the same vault writer. The implementation may own that state outside Appendix S.

**A durable CRDT is not inherently a second competing truth.** Durable working state is necessary if an acknowledged edit must survive a crash before publication. The design needs an explicit boundary between accepted collaborative work and a portable published revision.

**Shared-table views are not automatically equivalent to Appendix S.** A read-compatible view layer is straightforward. Inserts, deferred constraints, conflict handling and independent publication through those views require a separate qualification test. The claimed low-thousands schema limit also needs measurements.

#### 7.4 Important omissions from Fable's review

The highest-impact additions from my review are:

1. Frozen heads cannot be finalized or rolled back using the normative SQL.
2. The collection protocol has an object-deletion race and omits live feature-log reachability.
3. A released path can fail to fence its former session writer.
4. The DDL permits null file metadata, inconsistent head fields and dangling pins.
5. The inventory rebuild rule misses same-path changes affecting other notes.
6. Transfer preview ordering and folder capture do not establish a coherent approved revision.
7. The live log and external-ID tombstone rules weaken semantic portability.
8. The request identity, preview consent and atomic live-batch rules disagree across layers.
9. Files 0.17 is missing its normative appendices, and Query has demonstrable SQL counterexamples.

These findings explain why I score the storage implementation contract lower than Fable while scoring the overall foundation higher. The most valuable architectural choices remain intact after correcting them.

---

### If I were the owner

I would commit to **ordinary files as the permanent interchange format, exact bytes in a transactional database plus a content-addressed bucket as the hosted representation, and Automerge as an optional durable collaborative workspace**. I would spend the next implementation milestone proving that a completely independent program can move a difficult vault through both encodings, edit either side, recover from interruption and reproduce the expected bytes and interpretation. Then I would add conservative folder replication, followed by authenticated live editing. I would happily accept more visible proposals, slower publication and a smaller initial feature set in exchange for one uncompromising property — the owner can always leave the service with all published work intact and an explicit account of every piece of work still awaiting resolution.

## Brief A (Fable)

```text
# Design review, round 13: PKF 0.17 and Core r17 — notes in the database, live co-editing on Automerge

You are an independent senior reviewer (distributed systems, local-first software, CRDTs, file formats).
The owner wants your honest view, not agreement with the author's. **Read-only**: do not edit, create or
delete anything in the repo. The only file you may write is the review file named in your task.

## Who and what

The owner is rebuilding "plainkeep" (a personal operating system: knowledge, tasks, journal, files, agents)
as a format (PKF) plus an engine library (Core) plus modules. Design-first: there are no existing vaults to
migrate and no backward-compatibility constraints. **Rule: we never monkey-patch. If the best-fit approach
needs a section, a layer or the whole design rewritten, say so and say what the rewrite looks like.**

The owner's adoption philosophy: one vault moves losslessly between levels — A0 plain folder of Markdown
files (Obsidian, GitHub, any editor) up to A5 a hosted service on a database plus an object bucket — and back
down again, staying interoperable with ordinary tools at every level.

This round answers two owner requests, in their words:

> "yes do both, notes in db and live sessions, yes would follow for solution the CRDT aproach like "ink and
> switch" research built with automergeg and their apps they published etc."

Context: they had asked "will this support enabling multiuser editing of a note or agent + human peer? or the
file needs to be locked while someone else edit it?" PKF 0.16 had the bucket as the source of truth with the
database as an index, and no live co-editing. PKF 0.17 / Core r17 (written this round, by Claude plus writer
subagents) changes that:

- **Database form** (`pkf-store/2`): exact note/config bytes in a `contents` table (≤ 8 MiB; `.md`, `.base`,
  `plainkeep/`), binaries in the bucket at `objects/sha256/<hex>`, a CAS-advanced `store_head` with terms,
  decoded rows as a rebuildable index, snapshots in the bucket. DDL run on SQLite 3.54 and PostgreSQL 17.11.
- **Live documents** (Operations §8): one Automerge document per live note holding the whole file text,
  a single session writer holding the path's write term, flushes back to the stored bytes, three-way merge of
  outside edits against known bases, Patchwork-style branches with hunk merges for agents, roles
  (read/propose/apply), Obsidian plugin live join, Git commits only flushed states with per-actor trailers.
  Managed sync mode retired; live-document replication between devices is experimental.
- The file format (what a note file looks like) is unchanged.

## What to read (repo root = `docs/design/redesign/`)

Start with:
- `pages/37-live-editing-decisions.md` — decisions R140–R157, an Automerge facts table with sources, and
  "Refinements made while writing 0.17".
- `spec/pkf-0.17.md` (suite, §7 lists the changes) and `spec/pkf-essentials-0.17.md` (one-page form).
- `spec/pkf-0.17-operations.md` §8 (lines ~2077–2771: live documents and sessions) and §9 surfaces.
- `spec/pkf-0.17-storage.md` §5 (database encoding), §6 (independence test), §7 transfer, §9 snapshots,
  §10.2 test evidence, Appendix S (`pkf-store/2` DDL).
- `engine/core-r17.md` §7 (sync: carriers and live documents), §8, §9 (Obsidian plugin), §13 (correctness),
  §15 (open questions).
- As needed: `spec/pkf-0.17-capabilities.md`, `spec/pkf-0.17-hosts.md` (§2.5 Obsidian live join, Git
  bridge), `spec/pkf-0.17-files.md`, `spec/pkf-0.17-query.md`.
- The previous version for comparison: `spec/pkf-0.16*.md`, `engine/core-r16.md`, `pages/35-format-0.16.html`.
- Earlier review rounds for tone and what was already argued: `pages/32-advisor-review.md`,
  `pages/34-advisor-review.md`, `pages/34-review-response.md`.

Test scripts and results for the storage DDL are in the scratchpad at `SCRATCH/r12/storage/`
(`SCRATCH` = /private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad).

**Verify library claims against primary sources** if you have web access: automerge.org (docs, Automerge 3
blog), github.com/automerge/automerge, automerge-repo, automerge-codemirror, github.com/alexjg/samod,
inkandswitch.com (Patchwork notebook, Keyhive, local-first essay, "Upwelling", "Peritext"). Say which
claims you checked and which you could not.

## What the owner wants from you

1. **Verdict.** Is "notes in the database + Automerge live documents beside a byte-exact file" the right
   shape for the owner's goal (lossless A0⇄A5, Obsidian/Git interop, human + agent co-editing)? Compare with
   at least these alternatives and pick one:
   (a) the 0.17 shape (bytes are truth, CRDT is a session-scoped working copy flushed back);
   (b) the Automerge document as the source of truth for live notes, files as a projection;
   (c) Ink & Switch's own approach as published (Patchwork / automerge-repo storage, Upwelling-style drafts);
   (d) something simpler (OT server / single writer with leases, or diff3 on save, no CRDT).
2. **Correctness.** Hunt for real bugs in the live-document design: flush/term races, lost or duplicated
   edits, echo detection, three-way merge of outside edits (YAML header merges, CRLF/BOM, Unicode index
   units across JS and Rust), rename during a session, applier handover, crash between flush and head
   advance, branch hunk ids and partial merges, compaction vs. merge bases, Git bridge attribution. For each:
   the concrete scenario, the spec location (file + section/line), severity, and the fix.
3. **The database form.** Does `pkf-store/2` keep the vault independent of plainkeep and round-trip to a
   folder byte-for-byte? Check the DDL, the CAS head, staleness detection, snapshots and the transfer steps.
   Anything missing for multi-tenant hosting or for an outside writer?
4. **Agents as co-editors.** Is the split right — small Operations edits applied into the live text vs.
   larger rewrites as branches/proposals? Is the MCP surface (branch tools only, no join/accept) right?
5. **Obsidian and other folder apps.** Is the plugin live join realistic given how Obsidian saves and how
   its editor (CodeMirror 6) works? What breaks for users without the plugin, on mobile, via sync tools
   (Obsidian Sync, iCloud, Syncthing, Git)?
6. **Over-built / missing.** What should be cut, deferred, or moved to a module? What is missing that the
   owner will hit first?
7. **Priorities.** Ranked: what must change before the first implementation milestone, what can wait,
   and the smallest spike that would de-risk live editing (what to build and measure).

## Output

Markdown, dense, no filler. Sections matching 1–7, then "If I were the owner" (one paragraph).
Cite paths and section numbers/lines. Tag each recommendation **[rewrite]**, **[restructure]** or **[edit]**,
and each bug **critical / major / minor**. Score PKF 0.17 + Core r17 (0–10) for "foundation for the owner's
goal" before and after your recommendations, and say how that compares with 0.16 if you read it.
```

## Brief B (Astra)

```text
# Design review, round 13b: how good is PKF 0.17 / Core r17, and how should file ⇄ database interop work?

You are an independent senior reviewer (file formats, databases, sync, local-first software). The owner wants your
honest view, not agreement with the author's. **Read-only**: do not edit, create or delete anything in the repo,
do not run git commands that change state, do not run any `plainkeep` verbs, never read `.env` files. You may run
read-only experiments in a temp directory outside the repo (e.g. SQLite) if they help you check a claim.

## Who and what

The owner is rebuilding "plainkeep" (a personal operating system: knowledge, tasks, journal, files, agents) as a
format (PKF: folders + Markdown + YAML, Obsidian-native) plus an engine library (Core) plus modules.
Design-first: no existing vaults to migrate, no backward-compatibility constraints. **Rule: we never
monkey-patch. If the best-fit approach needs a section, a layer or the whole design rewritten, say so and say what
the rewrite looks like.**

The owner's adoption philosophy: one vault moves losslessly between levels — A0 a plain folder of Markdown files
(Obsidian, GitHub, any editor) up to A5 a hosted service on a database plus an object bucket — and back down again,
staying interoperable with ordinary tools at every level. In the owner's words, the concept "is trying to follow
local first and interoperability for being able to move vault between db+bucket <-> folder + files."

The owner's latest requests, folded into 0.17: hosted notes live in the database (binaries in the bucket), and
several people and agents can edit one note at once, following Ink & Switch's Automerge-based local-first work.

**The owner's question to you:** how good is this design, and what would you suggest for file ⇄ database interop?

## What to read (paths relative to `docs/design/redesign/`)

- `spec/pkf-essentials-0.17.md` (one page) and `spec/pkf-0.17.md` (the suite; §7 lists changes from 0.16).
- `spec/pkf-0.17-storage.md` — the core of the interop question: §2 the logical vault, §3 tree hashes,
  §4 folder encoding, §5 database encoding, §6 the independence test, §7 transfer, §8 what survives / may differ /
  is refused, §9 history, snapshots and backups, §10 fixtures and test evidence, Appendix S `pkf-store/2` DDL.
- `spec/pkf-0.17-operations.md` §8 (live documents and sessions) and `engine/core-r17.md` §§7–9, 13, 15.
- As needed: `spec/pkf-0.17-files.md`, `-query.md`, `-capabilities.md`, `-hosts.md`, `-conventions.md`,
  `spec/pkf-0.16-types.md`; decisions `pages/37-live-editing-decisions.md`; the 0.16 versions for comparison.
- Storage DDL test scripts and results: `SCRATCH/r12/storage/`
  (`SCRATCH` = /private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad).
- A separate reviewer (Claude Fable 5.2) already reviewed 0.17: `pages/39-advisor-review.md`. **Form your own view
  first**; read it only for section 7 below.

## What the owner wants from you

1. **How good is the design?** Score 0–10, with reasons, separately for: the file format (Files/Types/Query),
   the storage/interop layer (Storage + `pkf-store/2`), live co-editing (Operations §8), Core r17 as an engine
   design, and overall "foundation for the owner's goal". Name the three strongest and three weakest parts.
2. **File ⇄ database interop.** Is the current model right — a logical vault, a folder encoding and a database
   encoding, byte-exact note contents in the database, decoded rows as a rebuildable index, tree hashes, transfer
   steps, snapshots in the bucket, the independence test (an outside program edits by a published SQL procedure)?
   Concretely:
   - What survives a folder → db → folder round trip, and what should be allowed to differ (mtimes, case, Unicode
     normalisation, symlinks, empty folders, hidden/dot files, `.obsidian/`, file modes, huge files, non-UTF-8)?
     Is §8 complete and correct?
   - Is the split "notes/config ≤ 8 MiB in the database, everything else in the bucket" right? Alternatives:
     everything in the bucket with the database as index (0.16), everything in the database, content-addressed
     blobs for all, a Git-object-like store, SQLite-as-the-file (one `.sqlite` vault), Turso/libSQL embedded
     replicas, PGlite/ElectricSQL/PowerSync style sync of tables.
   - Is two-way sync between a live folder and a database (not just one-shot transfer) needed for the owner's
     goal, and if so how should it be specified (change detection, conflict rules, who wins, rename detection)?
   - Is the schema good for outside tools (SQL users, BI tools, other apps) to read and write without plainkeep?
     Should the decoded index be a published, stable view layer? Should there be a portable export (e.g. a single
     SQLite file with the same schema, or Parquet) for A3–A4?
   - Multi-tenant hosting, permissions, row-level security, search (FTS, vectors) — anything the encoding must
     reserve now?
   - How do live co-editing documents (Automerge) relate to the stored bytes and to the database? Is the
     database the right place for their history, and what must a take-out to a folder carry or drop?
3. **Correctness.** Concrete bugs or contradictions in Storage, Appendix S, the transfer steps or the live design,
   each with scenario, location (file + section/line), severity (critical / major / minor) and fix.
4. **Peers and prior art.** Compare the file ⇄ db approach with what comparable systems do (Obsidian Sync,
   Logseq DB version, Anytype, Notion export, Git/Dolt, mdbase, SilverBullet, Outline, Automerge-repo storage,
   Turso, ElectricSQL). Cite primary sources where you check something; say what you could not check.
5. **Suggestions.** Ranked, each tagged **[rewrite]**, **[restructure]** or **[edit]**, with what changes and why.
   Include anything to cut or defer.
6. **Priorities.** What must change before the first implementation milestone, and the smallest test that would
   prove the file ⇄ db round trip (inputs, steps, what to measure).
7. **Against the Fable review** (`pages/39-advisor-review.md`): where you agree, where you disagree, and anything
   it missed. Especially its verdict that whole-file outside edits should be a diff3 on bytes rather than a
   fork-and-merge in Automerge, and its findings C1, C2 and M1–M9.

## Output

Markdown, dense, no filler. Sections 1–7, then "If I were the owner" (one paragraph). Cite paths and
section numbers/lines.
```
