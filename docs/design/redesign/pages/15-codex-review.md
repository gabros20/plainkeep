---
doc: page-15
title: "Page 15 · Second review (Codex, verbatim)"
kind: review
status: record
folded_into: [page-15r]
date: 2026-11-27
---
# Page 15 · Second review (Codex, verbatim)

**Status:** record, answered in [Page 15 · Response to the second review](15-review-response.md) · **Date:** 27 Nov 2026

**See also:** [PKF 0.5](../spec/pkf-0.5.md) · [Core r5](../engine/core-r5.md)

Kept verbatim, except that absolute file links were made relative to this folder. Run in a read-only sandbox against PKF 0.5 ([spec](../spec/pkf-0.5.md)) and engine r5 ([design](../engine/core-r5.md)), with the verification write-up, the document map, the prototype reports and code as evidence, and the [first review](10-codex-review.md) and [response](10-review-response.md) for context. A checksum of all 2,230 files under `docs/` and `proto/` was identical before and after. The brief asked for ratings, gaps and edge cases that would make the design less flexible, design advice, prior art, and a ranked top ten; schedule and effort were out of scope.

---

# Independent review of PKF 0.5 and plainkeep-core r5

**Overall: 6/10. Keep the record model, the hybrid storage model, and the evidence workflow. Hold the open-standard and safe multi-device claims.** The design has a credible answer to where a note belongs. It still has a weak answer to what happens when two tools disagree about what the note is, where it lives, or whether it was deleted.

The strongest design choice is to give a record one physical home and let links, hubs, and views give it many contexts. The weakest is the assumption that semantic convergence, filesystem writes, and Obsidian compatibility can share one contract. The codec evidence is substantial. The SSH and crash tests also earned their keep. Several of the guarantees in r5 go beyond what those tests establish. [PKF 0.5](../spec/pkf-0.5.md) · [Engine r5](../engine/core-r5.md) · [Verification run](11-verification-run.md)

## Ratings

| Area | Rating | Judgment |
|---|---:|---|
| Format as an open standard | **5/10** | The contract-independent hash, flat metadata, and differential vectors are good foundations. An independent implementer still needs a closed link grammar and resolution algorithm, a versioned feature declaration, and clear rules for safe partial writes. PKF §§4, 6–7, 10, 14, 20–21. |
| Information design | **7/10** | Types for different lifecycles, kinds for variations, and hubs for cross-cutting contexts solve a real filing problem. Global filename and alias allocation, strict folder ownership, and the all-or-error rule for loose Markdown make existing collections much harder to adopt. PKF §§3, 9–11, 15. |
| Engine architecture | **6/10** | The Rust library, generic changesets, rebuildable index, and provider boundary are sound. The host interface promises stronger write and locking semantics than its implementations share, and recovery can finish a transaction whose result violates the invariant it was meant to protect. Engine §§2, 4.2–4.7, 8. |
| Extensibility and building blocks for editors | **5/10** | Queries, changesets, and part readers are the right starting points. New editors need specified snapshot, subscription, conflict, and compatibility contracts more urgently than they need a WIT module ABI. Engine §§4.2, 6, 11–12. |
| Obsidian compatibility | **7/10** | File-backed notes benefit from actual testing of Properties, links, Canvas, and saves. Table collections depend on Plainkeep for ordinary navigation and editing, and the final checkout and exclusion design has yet to be exercised end to end. PKF §§6, 10, 15 · Engine §9 · Verification §§2, 7. |
| Local-first sync and multi-device | **4/10** | Per-record causal state and fresh sessions are good choices. Authority, bootstrap, retention, and recovery remain open exactly where phones, file-sync carriers, and old backups enter the system. PKF §18 · Engine §§7–9 · Verification §§4, 7. |
| Robustness and data safety | **4/10** | The intent log improves process-crash recovery. An uncoordinated editor can still lose a save, a conflicted relocation can leave two copies, and an ordinary save can discard a body conflict the user never inspected. PKF §18 · Engine §§4.4–4.6, 8. |
| Performance design | **7/10** | FTS5 and incremental projections are sensible. The Rust results support a fast desktop engine on the measured corpus. At 100k rows, warm reconciliation already took about 1.96 s and first indexing peaked at 502 MB. The mobile and watcher results are still missing. Engine §4.7 · Verification §§3, 7 · Rust report, “Benchmarks.” |

## Findings

### 1. An external edit can disappear after the final base check · Critical

An agent applies a change while a writer saves the same note in another editor. The native engine checks the base, the editor saves, and the engine's rename replaces that save. The watcher can observe an event after the bytes have already disappeared. The contradiction is explicit. Engine §4.4 says “A change made by someone else is never overwritten,” and §4.5 calls the final window “Not detectable on POSIX file systems.” Separately, §4.2 names `flock`, a lease file, and an in-process lock without specifying how they coordinate when more than one host can reach the same vault.

**Fix.** Publish a write-capability matrix. Give cooperating desktop hosts one lock and route writes to open Obsidian buffers through the editor. Treat arbitrary filesystem writers as a weaker mode. Use atomic create-if-absent for new destinations, preserve displaced bytes where the host can do so, and stage risky bulk changes as proposals on hosts without a preservation guarantee. Test save and delete races after the final check, with real editors and each supported host adapter. [Rust file store](../../../../proto/rust/pk-kernel/src/store.rs:130)

### 2. Relocation can finish with two authorities · Critical

Move a collection from files to tables while a user edits a source note after the intent is durable. The table can receive the old snapshot, the contract can switch to `table`, and the source delete can fail its base check. The design applies conflicts per operation. The Rust prototype records `delete-skipped`, continues, and can mark the intent done. The edited file survives physically but falls outside the declared authority. This violates Engine §§4.3–4.4 and §8 even though it preserves bytes.

**Fix.** Make relocation an encoding transition with a single authoritative generation. Stage the destination, verify the source revisions, and publish authority only when the transition is complete. A changed source must leave the transition pending or trigger a replan. Define when readers can open a consistent snapshot and when replay evidence can be discarded. Test a source edit, a destination collision, and power-loss write ordering in addition to process kills. Verification §7 explicitly leaves power loss open. [Conflict handling](../../../../proto/rust/pk-kernel/src/kernel.rs:403) · [Relocation](../../../../proto/rust/pk-kernel/src/kernel.rs:472)

### 3. Two systems can replicate the same edit · Critical

A laptop and phone edit the same note offline. Obsidian Sync delivers merged Markdown before Plainkeep delivers the original causal changes. Engine §7 treats the changed file as a new local write, so a transport-produced result can become a new causal decision. Syncthing can propagate a conflict file carrying the original PKF ID, which leaves ingestion to interpret a duplicate. PKF §18 permits both paths with “Markdown records MAY still sync as files.” The two-Mac run used SSH bundles. It did not exercise either carrier.

**Fix.** Pick one replication authority per collection. In carrier mode, the file service owns Markdown and Plainkeep offers diagnostics and repair. In managed mode, Plainkeep exchanges committed segments and assets, and each device materialises its own working files. Where a carrier cannot exclude those files, put the exchange folder in a separate synced location or offer carrier mode only. A watcher event alone carries too little provenance to distinguish a user save from a replicated projection. [Obsidian Sync conflict handling](https://obsidian.md/help/Obsidian%2BSync/Troubleshoot%2BObsidian%2BSync) · [Syncthing synchronization](https://docs.syncthing.net/users/syncing)

### 4. A restore can resurrect deleted content and lose history · Critical

A git checkout or a restored laptop presents an old note after another replica has deleted it. Under Engine §§4.5 and 7, scanning that note as a fresh write gives it a new dot. PKF §18 makes the edit win over a concurrent delete. A fresh session prevents dot reuse. It cannot distinguish restored bytes from user intent. Engine §7's “Losing sync state … costs no data” also overlooks losing an unexported header conflict or tombstone. The human-readable deletion journal belongs to the optional `work` profile and the specified line carries no causal context. PKF §§17–19.

**Fix.** Back up causal state with the content, including tombstones and unresolved siblings. Give restore, fork, reconnect, and import distinct operations. Bootstrap a restored replica from a verified snapshot before emitting changes. If its history is missing, show candidate changes for review. Give deletes a machine-readable ledger independent of the journal, and require a retired replica to rebootstrap before it can write.

### 5. The phone has a segment format and an incomplete persistence protocol · High

A fresh iPhone joins a table vault. Engine §§4.2 and 9 expect a local SQLite image, PKF §§3.2 and 18 exclude that image from sync, and Engine §8 specifies how to swap an image after it exists. The design leaves first bootstrap, local read-your-writes, and deletion of incorporated segments underspecified. A checksum detects a torn segment. It does not make a killed write durable. The single 26 MB iPhone result also leaves open the reported Android hang and memory limits above the tested size.

**Fix.** Specify the state machine for bootstrap, local save acknowledgment, replay, snapshot publication, compaction, and replica retirement. Keep a previous verified generation through promotion. Define when an edit is locally durable and when it has reached a peer. Use causal context, vault identity, and complete batch descriptors in the wire format. Keep working sets bounded on mobile and require a phone-only offline write/restart test before enabling table writes there. PKF §18 · Engine §§4.2, 8–9, 15 · Verification §§1, 7.

### 6. Conflict materialisation can hide versions or manufacture records nobody wrote · High

A writer fixes a typo in the displayed version while a second body sits in a conflict copy. PKF §18 says saving the main record or any copy resolves the conflict. That makes an ordinary edit a destructive choice. Two siblings can also share the same eight-hex filename and derived ID. Independent register winners present another problem. A merged record can show one editor's body with another editor's seal, or a `kind` paired with fields that belong to a different kind. Convergence says little about whether the result is valid. PKF §§9, 16, 18 · Engine §7.

**Fix.** Make conflict resolution explicit and revision-checked against the siblings shown to the resolver. Retain siblings under stable, collision-checked IDs outside the ordinary slug namespace. Merge coupled fields as a unit or surface a record-level conflict when validation fails. Treat Canvas layer order as data too. JSON Canvas defines node-array order as z-order, so merging by node ID alone leaves a user's bring-to-front edit without a contract. [JSON Canvas 1.0 §Nodes](https://jsoncanvas.org/spec/1.0/#nodes)

### 7. Synced preferences are being treated as authorization · Critical

An agent-heavy vault syncs an approved module record to a device with a hosted model provider configured. Engine §§6.2, 10 and 17 put approvals and grants in ordinary shared records and say replicas must enforce them. The design does not say which principal authorized the grant on the receiving device, which module artifact it covers, or how revocation beats stale state. Structural guest privacy is a good rule, but PKF §12's promise also reaches beyond guest reads. A private twin, excerpt, generated summary, or segment still needs an egress rule. A generic carrier acts outside the engine.

**Fix.** Sync requested capabilities as preferences. Bind effective grants to a trusted local approval or signed workspace policy, the exact module artifact, and the recipient provider. Apply deny on conflict and revocation. Carry sensitivity through derived content, assets, search results, and export. State which guarantees managed sync can enforce and which depend on placing data outside a carrier's watched tree. PKF §§5, 11–12, 18 · Engine §§5, 6.2, 6.5, 10, 17.

### 8. Global names turn normal filing into a vault-wide negotiation · High

An engineering team has `api/index.md`, `infra/index.md`, and two attachments named `diagram.png`. A multilingual user wants filenames in Japanese. A Linux user creates `con.md`, which meets the slug grammar and is unusable as a normal filename on Windows. An old alias blocks a new record indefinitely. PKF §§3.3, 9.3 and 10–11 impose these costs even where a qualified path already identifies the target. On replica collision, §10.2 also permits an Obsidian-style winner in a nonconforming vault while §10.3 requires ambiguity for the same slug after sync.

**Fix.** Make short slugs an ergonomic default. Allow qualified paths with duplicate leaf names, and separate display title, physical path, and persistent ID. Bind evidence and other high-value relations to IDs while continuing to render native wikilinks. Add a portable path profile with explicit filesystem collision rules, escaping, and containment for template expansion. Treat unresolved ambiguity as a distinct result in the engine, especially for agents. [Windows filename rules](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file)

### 9. A research citation can survive syntactically and change meaning · High

A researcher cites `[[report#Results]]`. A collaborator rewrites that section under the same heading, or re-extraction changes which words sit at a timestamp. The append-only citation still resolves, and `verified_by` still reads as human-reviewed. PKF §§12, 15–16 check that the target exists. They do not bind the citation or the verification to the text that was reviewed. Append-only merge also uses a set of rendered lines, so identical journal events in the same minute collapse, and the position of those sections in the surrounding document is unspecified. PKF §§17–18.

**Fix.** Give durable citations a target ID, a stable anchor or quote selector, and a source revision or excerpt hash. Bind verification to a revision and flag it when that revision changes. Give append-only entries identities and define their ordering and section placement. Support correction and redaction as explicit operations with auditable outcomes. [W3C Web Annotation selectors](https://www.w3.org/TR/annotation-model/#selectors) · [OKF provenance and verification](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md#5-trust-provenance-and-freshness)

### 10. Table checkout crosses the wrong boundary · High

Two devices open the same row. Both edit `plainkeep/open/<slug>.md`, a path in the shared tree. A sync service can replace the draft or propagate its deletion before either engine reaches row compare-and-swap. A single device can also expose a temporary note in other plugins. Engine §9 wants the checkout to participate in native links and backlinks while excluding its folder from the graph and search. Obsidian's documented “Excluded files” behavior only lowers prominence in Quick Switcher and link suggestions. There is a second contradiction at the root. PKF §§3.1 and 3.3 reserve `plainkeep/` for non-records apart from the manifest, while Engine §§6.1 and 10 put shared module records there.

**Fix.** Make table drafts device-local and keyed by checkout ID. Use a plugin view for routine row editing. Offer explicit Markdown export or a local editor bridge for people who need the native editor. Reserve a defined extension location for shared records, and give each root directory an explicit backup, indexing, and replication contract. [Obsidian's Excluded files behavior](https://obsidian.md/help/settings)

### 11. SQL concurrency tokens miss placement changes · High

An external SQL tool changes a row's `path`. The §8 trigger watches `header` and `body`, and the §7 revision hashes only slug and content. The update can leave both `dirty` and `rev` unchanged even though path-based resolution changed or the row now needs validation. The Rust store also treats an equal revision as “nothing to change,” so a put that changes only the row path can be ignored. PKF §§7–9 · Engine §§4.3, 4.5.

**Fix.** Keep the encoding-independent content hash. Use a separate write precondition that includes canonical path, identity, and storage generation. Either derive the path entirely or validate changes to it as first-class operations. Support ordinary SQL reads and export directly. Give writers a transactional intake interface for changes that need validation, causal history, and index updates. [Rust row revision and update](../../../../proto/rust/pk-kernel/src/store.rs:239)

### 12. Import, migration, and publishing need a preservation contract · High

A 0.4 vault moves `types/map.md` to `types/hub.md`. PKF §22 says “Links do not change.” A path-qualified `[[types/map]]` or relative Markdown link does change. The recipe also needs to account for type names, collection names, and references inside other contracts. An older mobile replica can reconnect with the old layout because §§4 and 21 give best-effort read behavior but no write fence for incompatible versions. The same problem shows up when a writer wants to keep unmanaged `README.md` files or publish a subset of a vault with relative links and assets. PKF §§3.3, 10, 14, 19, 21–22 · Engine §§5, 10.

**Fix.** Allow an explicit unmanaged Markdown scope and in-place adoption. Specify a versioned, resumable migration with a dependency scan, rollback snapshot, and replica write fence. Put actual profile versions in the manifest and define write behavior for unsupported features. Make import preview report the preserved and unmapped data. Define three real exports with restore tests: a portable Markdown tree, a consistent backup including causal state, and a publishable subset with rewritten links, asset checksums, and dependency redaction.

### 13. The scale result measures the fast path. Reconciliation needs its own budget · Medium

A 100k-record vault wakes after a branch switch, a bulk edit, or a carrier rescan. Engine §4.7's size-and-time fast path can miss a same-size edit with preserved timestamps. A placeholder or temporarily unavailable directory also needs a different state from a confirmed deletion. The Rust report measured about 1.96 s for warm open **with** reconciliation at 100k rows. The reported 42 ms warm start is for 10k notes. Verification §7 leaves dropped events and real vaults open.

**Fix.** Open a consistent cached snapshot quickly, show its freshness, and reconcile in bounded batches. Track watcher overflow and distinguish unavailable content from missing content. Compare live state with a rebuild after fault injection. Publish desktop and mobile budgets for peak memory, time to first useful view, catch-up, and rename fan-out. Include real mixed-language vaults and multiple hosts contending for the writer. PKF §18 · Engine §§4.6–4.7, 7, 9. [Rust benchmark report](../../../../proto/rust/REPORT.md:90)

### Direct checks in this review

I ran read-only `python3 -B -c` probes against the published SQLite DDL and prototype functions. The path-only SQL update left `dirty = 0` and the revision unchanged. The bodies `Body sample 15451\n` and `Body sample 43761\n` shared the prefix `997eec9e`. With a third body winning the main filename, three register values produced two visible files. An ordinary save reduced two concurrent bodies to one. Scanning stale content as a fresh write made a deleted record visible again. The older SSH prototype's `split_body` and `join_body` also moved `## Evidence` after `## Related` in a simple round trip. That last result concerns the prototype used for the transport experiment. PKF 0.5 still needs to specify the ordering. [Kernel replication code](../../../../proto/kernel/sync.py:88) · [SSH prototype section handling](../../../../proto/sync2/pksync.py:182)

The repository files were untouched. I relied on the team's reports for the Obsidian, device, SSH, and benchmark runs. The installed vault search could not open its index, so the local review used the named documents and prototype source directly.

## What I would change in the design

- **Make Core implementable from the page.** Keep the record model independent of encoding. Publish a file conformance class and a separate table conformance class. Specify a named Markdown dialect, link tokenisation, path resolution, and ambiguity behavior in prose and fixtures. PKF §6.1 calls the header a “strict subset of YAML” while admitting bare wikilinks with a different meaning from YAML. Name the actual interchange grammar and guarantee a YAML-compatible canonical writer. Pin Obsidian versions in compatibility tests, and keep their outputs as test evidence. Publish golden edge and rewrite cases an independent implementation can judge without launching Obsidian. PKF §§6, 10, 14, 20. [CommonMark specification](https://spec.commonmark.org/0.31.2/)
- **Keep hybrid storage and give people control over placement.** The team's response was right to keep database interop. Use files for records people need to browse, diff, write, link, and publish in ordinary tools. Use table authority where it pays for itself, with a reliable export and a visible availability state. Let collections provide default locations. Let hubs curate across them. A writer should be able to keep a manuscript together and a team should be able to adopt its existing docs tree. Keep `Home.md` as a normal, editable entry point. Keep shared format metadata under `plainkeep/`. Put active locks, databases, and txlogs outside file-synced roots where the host permits it, with backup handled explicitly. Skip the explorer-hiding hook. PKF §§3, 8–9, 15 · Engine §§8–10. [Review response](10-review-response.md:12) · [SQLite Online Backup](https://sqlite.org/backup.html)
- **Give editors a small API with semantics they can rely on.** Specify snapshot reads, `resolve` with structured ambiguity, paginated queries, resumable subscriptions with a gap signal, changeset preview, compare-and-commit, and explicit conflict resolution. Return capabilities per host. Keep FTS5 and SQLite. Keep third-party WIT modules native until another host can enforce equivalent grants, resource limits, and cancellation. A caller timing out and underlying work stopping are two separate events. Record who owns each job and which operations carry durable idempotency keys across devices. Use the txlog for machine audit and let the work module write human journal entries. Engine §§4–6, 9, 11. [Wasmtime async execution](https://docs.wasmtime.dev/api/wasmtime/struct.Config.html)
- **Keep whole-body conflicts and add a proper merge workflow.** The response's choice of a body register is sound for asynchronous editing. Add a three-way preview that can preserve a document's prose and surface conflicting metadata separately. A text CRDT becomes valuable when an editor actually emits stable editing operations. Keep shared-vault collaboration honest about identity, membership, revocation, and deletion. For git users, provide branch-aware validation and an optional three-way merge driver. Treat branch checkout as an explicit context switch in a replicated vault. PKF §18 · Engine §§4.5, 7. [Git merge drivers](https://git-scm.com/docs/gitattributes#_defining_a_custom_merge_driver) · [Ink & Switch on local-first software](https://www.inkandswitch.com/essay/local-first/)

## What would make other tools adopt PKF

| Opportunity | What I would build |
|---|---|
| **Make a durable citation the feature people seek out.** | Combine Org's portable IDs with quote selectors and an inspectable revision. One citation should survive rename, export, and re-import, and show when its source changed. That advances the Zettelkasten practice of linking claims to sources and gives an Obsidian user a reason to add PKF without changing how they write. [Org link handling](https://orgmode.org/manual/Handling-Links.html) · [W3C Text Quote Selector](https://www.w3.org/TR/annotation-model/#text-quote-selector) |
| **Make publishing a conformance test.** | A PKF section should export to ordinary linked Markdown that renders on GitHub or in MkDocs, with backlinks and hub navigation generated as needed. Borrow Foam's link-definition fallback and Dendron's refactoring UX. Publish portable fixtures that open in a generic editor, a second PKF reader, and unmodified Obsidian. [Foam link definitions](https://docs.foam.md/features/link-reference-definitions/) · [Dendron refactoring](https://wiki.dendron.so/notes/srajljj10V2dl19nCSFiC/) · [MkDocs link validation](https://www.mkdocs.org/user-guide/configuration/#validation) |
| **Give typed graph apps something concrete to interchange.** | Demonstrate the same project as a folder, table, and graph. For Logseq, preserve outline and block references where the source supplies them. For Notion, Anytype, and Tana, publish mapping fixtures for object identities, relations, views, and unsupported fields. Keep opaque source metadata in the interchange bundle so a lossy display conversion can still preserve the original. Use native JSON Canvas for the visual projection and preserve its IDs and ordering. [Logseq DB documentation](https://github.com/logseq/docs/blob/master/db-version.md) · [Notion export](https://www.notion.com/help/export-your-content) · [Tana export formats](https://outliner.tana.inc/help/import-and-export) · [JSON Canvas](https://jsoncanvas.org/spec/1.0/) |
| **Make adoption incremental and exit verifiable.** | Publish a permissively licensed spec, an independent reader, machine-readable schemas and test vectors, and a tool that can validate or export a single folder in an existing repo. Pin the OKF export version and test its real fields and link semantics. Use a BagIt-style checksummed inventory for recovery bundles. A tool should be able to implement one useful operation against PKF without embedding Plainkeep, adopting its types, or joining its replication protocol. [OKF specification](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) · [BagIt RFC 8493](https://www.rfc-editor.org/rfc/rfc8493) |

## Top 10 changes, ranked by impact

1. **Define one replication authority per collection.** Enforce the distinction between carrier-managed files and Plainkeep-managed replicas in configuration and onboarding.
2. **Replace the universal no-loss promise with host-specific write semantics.** Unify cooperating locks, route live-buffer edits through the editor, and exercise the final race window on each supported platform.
3. **Make relocation an authority transition.** Stage and verify the target, keep the source authoritative through conflicts, and prove recovery preserves one active generation.
4. **Treat restore and bootstrap as protocol operations.** Preserve tombstones and unresolved versions, fence stale replicas, and verify phone-only offline writes through restart and compaction.
5. **Keep authority for grants outside ordinary vault records.** Bind consent to the module artifact and recipient, and enforce privacy across sync, derived data, and export.
6. **Require deliberate conflict resolution.** Give siblings durable identities and show coupled-field conflicts without quietly discarding alternatives on save.
7. **Make durable references independent of filenames.** Keep Obsidian-friendly links, support qualified names, and bind evidence and verification to the versions people actually saw.
8. **Publish a small, independently implementable Core.** Specify the Markdown and resolution rules, allow gradual adoption, declare versioned capabilities, and ship migration and export fixtures.
9. **Make checkouts local and give editors a stable API.** Prioritise snapshots, changesets, subscriptions, and conflict handling over a general module runtime on every host.
10. **Benchmark recovery and catch-up at real scale.** Measure 100k-record vaults across platforms, including missed events, carrier placeholders, large renames, and mobile memory.