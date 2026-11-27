---
doc: page-10r
title: "Page 10 · Response to the first review"
kind: decision
status: record
folded_into: [pkf-0.3, core-r3]
date: 2026-11-26
page: https://claude.ai/artifact/7JgvCDCmSnib5sGHkGMdES
---
# Page 10 · Response to the first review

**Status:** record, folded into [PKF 0.3](../spec/pkf-0.3.md) and [Core r3](../engine/core-r3.md) · **Date:** 26 Nov 2026

**See also:** [this page as a page](https://claude.ai/artifact/7JgvCDCmSnib5sGHkGMdES) · [Page 10 · First review (Codex, verbatim)](10-codex-review.md)

New prototype `proto/kernel/` (17 tests): the codec with 24 shared vectors, a second codec in
JavaScript, both stores, the commit protocol with crash tests, and replication with a randomized
simulation. Fixes and regression tests were added to `proto/pk2` (27), `proto/media` (25) and
`proto/storage` (11). All 80 pass.

## 1. The owner's decision

The review's first cut was "ship one authority: Markdown only, defer table-encoded collections,
relocation and checkout". **Rejected.** Database interop is the point of a format that separates
records from their storage. The review was right that it was unsafe as designed. The fix is to make
it safe, not to drop it.

What makes it safe:
- one authority per record, with duplicates across stores reported;
- one commit protocol for files and rows, with compare-and-swap writes;
- an intent log, so a crash at any point is finished, never half-applied;
- relocation as a single changeset through that protocol;
- generated columns and a `dirty` flag, so edits made directly in SQL are caught like hand edits.

All of it is tested, including killing a real process at every checkpoint in both directions.

## 2. Findings and decisions

| # | Finding | Decision | Where | Evidence |
|---|---|---|---|---|
| 1 | External edits can be overwritten between the base check and the write | Compare-and-swap in the host interface. Obsidian writes go through `Vault.process`, atomic with its editor. Other hosts re-check the base immediately before an atomic rename. A lost race becomes a conflict copy. Stale-buffer reverts are detected. The remaining microsecond window is documented as residual risk | core §4.2, §4.5 | `test_an_editor_saving_mid_commit_keeps_both_versions` |
| 2 | Replicas diverge or resurrect deletions | Each record is a causal CRDT: registers per key, body register, grow-only append-only sections, enable-wins existence. What copies show is a pure function of the state. Fresh session ids. Deletions are also kept in the journal | PKF §18, core §7 | Random three-copy schedules and restores converge; `DotReused` caught |
| 3 | Mixed commits strand data; relocation leaves both encodings | Intent log with full targets, idempotent recovery, relocation as one changeset, every destination checked before writing | core §4.4, §8 | Crash at every checkpoint for a mixed changeset and for moves both ways; recovery twice |
| 4 | Canonical hashes hide differences (integer collision, YAML typing, contract changes) | Strict grammar, exact decimals, a quoting rule covering YAML's number and boolean forms, canonical form independent of contracts | PKF §5–7 | 24 vectors; Python and JavaScript agree; `test_editing_a_contract_changes_no_hash` |
| 5 | Links silently retarget (alias reuse, offline slug collision, renames keep the hash) | Aliases reserve slugs; cited records are never deleted; collisions after merge are reported as ambiguous; revision includes the slug | PKF §7, §10.3 | Spec; vectors for revision |
| 6 | Obsidian compatibility disappears at save time; checkout adds an editing path | `Vault.process` writes; a checkout protocol with base revisions and recovery in `_open/`; the Obsidian CLI as a compatibility oracle in CI; "the editor experience is encoding-independent" corrected (true in your own app, not inside Obsidian) | core §9, PKF §3 | Oracle harness is milestone M3's exit test |
| 7 | Seals fail during normal editing (rename) and miss deleted sections | The record names its sealed sections; a missing section is hashed as missing; asset links inside are hashed by content | PKF §16 | `test_renaming_a_file_inside_sealed_content_keeps_the_seal`, `test_deleting_a_sealed_section_is_detected`, `test_swapping_a_picture_inside_sealed_content_is_detected` |
| 8 | Module grants expose too much; no budgets | Reads per type, writes per type, provider `send` lists with `remote_ok`, `sensitivity: private`, wasmtime fuel and epoch limits, bounded queues | PKF §12, core §6.2, §6.5 | Exit test of M7 |
| 9 | Stale index; latency claims unmeasured | Resume tokens, reconcile on start and timer, rebuild-equivalence check, dependency maps, p95 targets on a real 10k corpus | core §4.7 | Exit test of M1 |
| 10 | Gates reward paperwork | Context tokens prove what was shown; semantic similarity; propose before refusing; mandatory only after a labeled evaluation | core §6.7 | Exit test of M2 |
| 11 | No conformance oracle; 0.2 manifest said `0.1`; Core conformance omitted `id`; no bootstrap rule | Conformance suite with vectors (normative); levels rewritten; bootstrap exemptions | PKF §14, §20 | `vectors/codec.json` |
| 12 | pk2 accepted an invalid report and an anchorless citation; linted after writing | Plans are validated in memory before anything is written; evidence must name a section | pk2 `apply_plan`, PKF §15 | `test_cite_must_name_a_section` and the existing gate tests |
| 13 | Row body not verbatim; denormalised columns could go stale | Canonical body defined once; generated columns; `dirty` trigger | PKF §7–8 | `test_an_edit_made_in_sql_is_noticed_and_old_bases_are_refused` |
| 14 | Hybrid read let rows overwrite same-slug files | Duplicates across encodings reported in both prototypes | core §4.3 | `test_the_same_id_in_both_stores_is_reported_not_hidden`, `test_a_record_in_both_encodings_is_reported_not_hidden` |
| 15 | PKF §18's conflict rule (keep your own, new id) diverges; conflict suffix had no length or id rule | Deterministic conflict copies named by content hash, cut to fit 80 characters, with derived ids | PKF §18 | `test_concurrent_body_edits_show_the_same_files_everywhere` |
| 16 | Sync bases and tombstones cannot be rebuilt from files | Losing sync state now costs only visible conflicts (fresh session, equal values collapse); deletions also live in the journal | core §7 | Simulation with restores |
| 17 | Scheduler state called rebuildable but written separately | Classified durable; related updates in one transaction | core §6.4 | Spec |
| 18 | The kernel owns policy; the media work had to add to the kernel | Generic changesets; profile modules own policy; part readers are a generic module capability | core §2, §6.1 | Spec |
| 19 | Extensibility: calendar or email need ids, cursors, idempotency; an LLM loop needs bounded jobs | `external_ids`; connectors; jobs that are bounded, cancellable, resumable and keyed | PKF §13, core §6.3, §6.8 | Spec |
| 20 | The boundary rule fails as a normative test | Restated: the format holds data, meaning and deterministic functions defined by rules **and normative vectors**; the engine holds time, state and policy | PKF preamble | Vectors |
| 21 | Rules 1–17 accreting | Core plus four versioned profiles | PKF structure | — |
| 22 | Fixture crashed when ffprobe printed `N/A` | Fallback to the default | `build_fixture.probe` | Suites pass |

Two more defects surfaced while building the fixes, both now fixed and tested:
- Two engines opening a vault at the same moment failed with "database is locked". Opening and
  upgrading the stores is now done under the writer lease.
- A test helper could hang the suite if one thread failed early. Its barrier now has a timeout.

## 3. Where we disagree with the review

- **Database interop stays in v1** (§1).
- **The boundary rule** is kept as a guide for authors, with the vectors as the normative test.
- **Text CRDTs.** The review suggested starting with Automerge or Loro for bodies. We start with
  the state-based register model, which is proven (Syncthing's model) and simulated, and keep conflict
  copies for concurrent body edits. A text CRDT becomes an option for real-time co-editing behind
  the same interface. The reason: turning whole-file editor saves into CRDT operations, the review's
  "decisive case", is the riskiest part and is not needed for single-user multi-device sync.

## 4. What is still unverified

| Item | Closed by |
|---|---|
| Rendering and saving in the real Obsidian app (Bases, Canvas backlinks, Excalidraw) | M3 oracle |
| SQLite WebAssembly on Obsidian mobile | M4 |
| The Rust implementation's speed | M1 benchmark |
| Two physical machines syncing offline | M5 |
| A real OCR and a real speech model | M6 |
| Module sandbox limits | M7 |
| The microsecond rename window with foreign editors | Documented residual risk; not fully closable on POSIX |
