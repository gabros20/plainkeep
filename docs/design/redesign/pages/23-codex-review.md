---
doc: page-23
title: "Page 23 · Fifth review (Codex, verbatim)"
kind: review
status: record
folded_into: [page-23r]
date: 2026-11-28
---
# Page 23 · Fifth review (Codex, verbatim)

**Status:** record, answered in [Page 23 · Response to the fifth review](23-review-response.md) · **Date:** 28 Nov 2026

**See also:** [PKF 0.9](../spec/pkf-0.9.md) · [Core r9](../engine/core-r9.md) · [Page 23 · Foundation review (Fable, verbatim)](23-fable-review.md) · [Page 19 · Fourth review (Codex, verbatim)](19-codex-review.md)

Kept verbatim, except that absolute file links were made relative to this folder. Codex (gpt-6.2-sol, xhigh) was given a foundation brief rather than a mechanism hunt: is PKF 0.9 / Core r9 logically structured (topology, ontology), flexible and expandable, fit for an adopt-and-forget wiki, knowledge base and LLM wiki for people and agents, in Obsidian and in a later app, and is the kernel–module–provider split good enough? It was told what changed since its fourth review (R13–R25, W1–W52, the type library, one vault, privacy as engine policy), to keep findings to at most ten, and to prefer cuts over additions. It ran in its own scratch folder with the repository read-only and deleted its temporary files. Afterwards `git status` was unchanged, no file under `docs/` or `proto/` was newer than the start of the run, and nothing new remained in `/tmp`.

---

# Fifth review of PKF 0.9 and plainkeep-core r9

## 0. Second pass

These judgments cover the thirteen critical and high findings in the fourth review. “Fixed” means the current design addresses the reported failure. Live-host evidence comes from the repository’s test record. I reran the library suite and exercised four focused cases on copied prototypes. [Fourth review](19-codex-review.md:72) · [PKF 0.9](../spec/pkf-0.9.md) · [Core r9](../engine/core-r9.md) · [Real-world tests](21-real-world-tests.md)

| Fourth-review gap | Judgment | What changed |
|---|---|---|
| 1. Custody can release live originals | **Fixed** | Retention is the default, cleanup is separate, and weak-volume recovery stops on a mismatched payload. Core §§4.2, 4.4. |
| 2. Rename can move the wrong record and report success | **Fixed** | The engine verifies the captured ID and rereads actual link occurrences before reporting completion. Core §4.4. |
| 3. Mixed-store plans publish in the wrong order | **Partly** | Dependency ordering and the transactional outbox address the original failure. What an engine snapshot may expose during a partial apply still needs an explicit contract. Core §§4.4, 11.1. |
| 4. A scan acknowledgement turns absence into deletion | **Fixed** | Carrier absence raises a review item. Replicated deletion requires intent or authoritative carrier evidence. PKF §16.4. |
| 5. Competing transitions can activate the same epoch | **Fixed** | One predecessor chain, a frozen cohort, and verified activation define who can advance the vault. PKF §§21.2–21.4. |
| 6. A backup can verify and restore inconsistent data | **Fixed** | Captures must match pinned content hashes. Drift triggers a retry or failure, and restore starts a fresh member. PKF §22.1. |
| 7. The log lacks a wire and compaction contract | **Partly** | Fork fencing and durable checkpoint custody address the named failures. Appendix C still calls for “canonical form” without defining exact JSON bytes. PKF §§16.2, 16.7, Core App. C. |
| 8. Files is an incomplete standalone standard | **Partly** | Appendix A and the kit close most of the grammar and resolver gaps. The lone-CR vectors lag the spec, and Part I still owns JSON Canvas behavior. PKF §§10, 23, App. A. |
| 9. Tables interchange lacks an exact contract | **Fixed** | Executable DDL, token access, an inbox, exact-value views, and shared ID and revision rules close the published contract. PKF §§13, 15, App. B. |
| 10. Evidence and compound documents have unclear ownership | **Partly** | Named projections and whole-document siblings fix the reproduced failures. Evidence drift can still escape an attestation that omits optional `ev2`. PKF §§11, 16.5, 17.2. |
| 11. Policy misses exits and jobs can repeat side effects | **Partly** | Filtered inputs, provenance, and effect receipts close the named module failures. The destination contract remains implicit for managed replicas and MCP consumers. Core §§5, 6.2–6.3, 7, 11. |
| 12. Obsidian lacks a tested mutation contract | **Partly** | The plugin route has a measured safety contract. The separate CLI/MCP route has no specified way to honor that contract while Obsidian is open. Core §§4.6, 9, 11. |
| 13. “Safe to edit anywhere” overpromises | **Fixed** | PKF defines what happens to observed bytes and IDs and gives editor-specific limits. PKF §§14, 20.1, Core §§4.4–4.5. |

## 1. Verdict

**Yes, with changes.** Stable IDs, ordinary Markdown, predictable placement, adopted folders, and a rebuildable index are the right foundation. The kernel–module–provider split also holds. I would build on both.

I would hold the adopt-and-forget claim. The ordinary Obsidian creation path is underspecified, an agent can reach the same vault through a different write path, and some taxonomy and placement choices become expensive to undo. The best next revision would make the Files experience smaller and more complete. The same vault should welcome a blank note on day one, a personal wiki at month six, and a maintained research wiki in year three.

## 2. Ratings

| Area | Rating | Judgment |
|---|---:|---|
| Logical structure | **8/10** | The record model is sound. Identity, title, placement, and content have distinct jobs, and contract edits leave content hashes alone. Part I still reaches into optional behavior. PKF §§5–7, 10–12, 14. |
| Topology | **7/10** | `Home.md`, type collections, stable paths, twins, and packages give the disk a legible shape. Folder discovery and new collection claims can change what existing links or files mean. PKF §§3.3, 8.3–8.4, 9, App. A. |
| Ontology | **7/10** | Types for sources, tasks, decisions, and manuscripts earn their place through different treatment. The note/doc split turns ordinary writing growth into a type decision, and the library’s profile boundaries fail when installed separately. PKF §§8.5–8.6, 17–19, standard type library. |
| Flexibility and expandability | **7/10** | Flat unknown properties, local contracts, explicit conversions, and portable export give the vault an exit. Growing it in place is less safe when a type can claim an occupied folder or a library upgrade collides with local conventions. PKF §§5, 8.6, 21–22, 24. |
| Adopt-and-forget for a non-expert | **6/10** | The filing defaults are good once the engine owns creation. A normal Obsidian note, an unfinished wikilink, and a copied folder expose too much enrollment and validation machinery. PKF §§3.3, 14, 20, App. A A3, Core §§4.4, 9. |
| Agents and the LLM-wiki pattern | **8/10** | Type discovery, bounded context, citations, preview, and revert give an agent good tools. The default ingest-to-index-to-log workflow still has to be assembled. PKF §§12.1, 17, 19, Core §§6.6–6.7, 11.1. |
| Obsidian fit | **7/10** | The Files vault remains readable and editable with the plugin disabled, and the host research is substantive. The two resolvers disagree on 29 of 70 documented fixtures, and the safe mutation route currently applies to the verified plugin path. PKF §§14, 20, Core §9. |
| Engine, core, and modules | **8/10** | One Rust library, capability-aware adapters, shared plans, and vault-agnostic providers are a good basis for other editors. Write serialization still needs an explicit owner for live-editor coordination, and the kernel carries optional journal behavior. Core §§2, 4.1, 4.6, 5, 9, 11. |
| Simplicity | **6/10** | A small Files-only product is visible in the design. It gets buried under an all-purpose library, format-level host rules, and mechanisms a local wiki can leave disabled. PKF Parts I–II, Core §§4.1, 6.5–6.6. |

## 3. Structural findings

### 1. Make ordinary Obsidian creation part of the Files contract · High

A new user presses **New note**, types `[[Kitchen plan]]` as a link to a future page, and goes on writing. An untyped file can become a stray, and Appendix A’s enrollment flow starts only inside an adopted scope. `Home.md` opening on startup helps navigation, but it gives neither the user nor MCP a defined way to get that first ordinary note into the managed graph. There is a second problem once they start drafting. PKF §14 says “every link resolves and none is ambiguous,” and Core §4.4 names Typed conformance as a plan gate without stating whether unrelated existing faults can block a write.

**Fix.** Define one first-run flow and one ordinary creation route. On explicit initialization, create `Home.md` and the minimal contracts. A supported New Note command takes a title and body and supplies the type, ID, slug, and path. Offer one previewable batch enrollment for files that arrive through native or external editors. Make unresolved draft links diagnostics, and validate commits against the records and invariants the plan actually affects. An unrelated broken link should never stop an agent from filing a source. [PKF §§3.3, 14, 20](../spec/pkf-0.9.md:224) · [Core §4.4](../engine/core-r9.md:188)

### 2. Give each open vault one authority for editor-aware writes · High

A user is typing in Obsidian while an MCP agent commits an update to the same note. Core §9 says “The native engine never writes an open note directly.” The plugin can enforce that for its own child process. Core §§4.6 and 11 also let a CLI or binding open the vault independently. A writer lock serializes engine plans. It gives the independent engine no view of Obsidian’s unsaved buffer.

**Fix.** When a live editor owns a local vault context, route all engine mutations for that context through its coordinator, including MCP, CLI, and scheduled writes. Keep independent read-only clients. If a caller cannot reach the active owner, return a proposal. A closed vault can still use an embedded CLI engine directly. This is a local ownership rule and can use the plugin process already in the design. [Core §4.6](../engine/core-r9.md:310) · [Core §§9, 11](../engine/core-r9.md:693)

### 3. Make enrollment travel with the vault and protect occupied folders · High

I enrolled a valid `legacy/example.md` with an existing ID in the copied adoption prototype. Enrollment wrote zero Markdown bytes. A fresh copy with the same Markdown and manifest saw the note as unenrolled. That is consistent with Appendix A A3 saying an existing ID is insufficient, while leaving the proof of enrollment unspecified in shared Files data. I also added a valid `recipe` contract claiming `recipes/`. The checker accepted it, and the classifier changed the existing adopted `recipes/soup.md` to managed and ignored its glob. “Adding a type … moves nothing” promises too little. A file can stay exactly where it is and change status under the reader.

**Fix.** Make enrollment reconstructible from shared PKF data, including when the original ID is retained. A vault-qualified stamp written by explicit enrollment would suffice. Remove device-local state as the authority for membership. Before activating a contract, check its collection claim against the live inventory and scope rules. Require a previewed conversion to take over an occupied adopted or unmanaged folder. [PKF §8.6 and App. A A2–A3](../spec/pkf-0.9.md:513) · [Adoption prototype](../../../../proto/review4/files/adopt.py:233)

### 4. Stop a new sibling from silently changing an existing link’s target · High

In the copied resolver, `[[setup]]` in adopted `legacy/guide.md` first reached `notes/setup.md`. Discovering `legacy/setup.md` redirected it to the new file before enrollment. Both names fit their scopes. An exact `[[/notes/setup]]` stayed bound. The problem is the legal local-first fallback in Appendix A L4, so verifying a rename cannot fix it.

**Fix.** Keep bare links where the source and target share a scope that reserves the name. Write exact paths for cross-scope references and verify them against both resolvers in the Obsidian host. During adoption or a managed namespace change, preview changes to existing link targets as well as path collisions. For an external change that redirects a previously resolved link, surface the old target and proposed repair before an agent treats the new target as established. [PKF §9.3 and App. A L3–L5](../spec/pkf-0.9.md:602) · [Resolver prototype](../../../../proto/review4/files/links_a.py:271)

### 5. Merge `note` and `doc` in the default library · High

A two-paragraph note about a home renovation grows into a reference page with headings. PKF §17 says “anything longer, or with sections a reader navigates, is a doc.” The user now has to change its type, path, kind vocabulary, and possibly status. An agent ingesting a long paper faces the same choice between keeping an evolving page whole and splitting it to satisfy a form rule. That is a poor default for a wiki that should grow through editing.

**Fix.** Merge `note` and `doc` into one general Markdown page type. Keep atomic, source-backed notes as a template and a knowledge-module check for the workflow that wants them. Preserve distinct types where lifecycle or ownership matters, such as captured sources and manuscript packages. Apply the same principle to sources by removing `{kind}` from their default path so identifying a saved PDF as a paper can be a metadata correction. Keep project and area as the owner chose. Apply the area lifecycle in the Action module, since its shared status list currently includes `done` even though §19 says an area is “never done.” [PKF §§8.1, 8.3, 17, 19](../spec/pkf-0.9.md:415) · [Library contracts](../../../../proto/library/catalog.py)

### 6. Make the standard library installable in small pieces · High

A user wants a personal wiki and selects only Knowledge. The full 24-contract suite passes, but I ran the same checker on Knowledge alone and got five unresolved `links(project)` declarations. An editor that encounters an unsupported profile version also hits PKF §4’s whole-vault write fence. Together these decisions make opting into a library feature consequential for unrelated Markdown edits and for tools that implement only part of the system.

**Fix.** Ship the library as versioned starter packs that install editable copies in `types/`. Make those copies authoritative. Offer upstream changes as diffs, require an explicit migration for breaking changes, and test each starter pack with its declared dependencies. A project relation can pull in the project contract without requiring the entire Action pack. Keep the whole-vault write fence for unknown Files versions and transitions. For optional profiles, allow an implementation to make a narrowly scoped edit only when it can establish that unsupported data and invariants are unaffected. Keep datatype consistency for shared keys and make the near-duplicate heuristic advisory. [PKF §§4, 8.6, 14, 24 and standard type library](../spec/pkf-0.9.md:257) · [Library checker and full-bundle test](../../../../proto/library/test_library.py:34)

### 7. Ship a single supported LLM-wiki workflow · Medium

An agent ingests a batch of sources, updates pages, and comes back on a different machine next week. The current design gives it citations, context, hubs, a review queue, and run receipts. It still has to choose how to discover the wiki’s scope, keep an index current, and find a readable history of compilation runs. The personal daily journal, device-local receipts, and replication log each answer a different question. The earlier working-loop design already recognized the need for a catalog and readable log.

**Fix.** Ship an opt-in Knowledge recipe using existing records. Link a topic hub from `Home.md`, maintain its index from the selected area or project, and append one readable summary per completed or partial compile run to a linked wiki log page. Capture a source version, search before extending or creating pages, and record citations in the resulting plan. Start with proposals. A user can grant routine apply rights to the selected wiki scope. Filter MCP results at the engine boundary for the approved consumer. A local MCP socket can feed a hosted model. [PKF §§17, 19](../spec/pkf-0.9.md:1068) · [Core §§5, 6.6–6.7, 10–11](../engine/core-r9.md:372) · [Working loop](04-working-loop.md:85)

## 4. What to cut or simplify

- **Cut domain behavior from Files and the kernel.** Move the journal writer to Action or the wiki recipe, and move JSON Canvas interpretation and merge policy to Media. Part I can preserve opaque assets and resolve ordinary links to them. The kernel graph should have one normative PKF resolver, with Obsidian’s result exposed as a host diagnostic. PKF §§9–11, Core §§4.1, 4.7.
- **Cut the default library down to the types people reach for.** Start with pages, sources, and navigation. Let capture, tasks, areas, and journals appear when the user invokes those features. Put invoices, manuscript packages, and agent authoring templates behind their own starter choices. Keep packages for content that genuinely travels together. PKF §§8.4, 17–19.
- **Keep authoritative Tables out of the ordinary growth path.** A large Files vault still gets SQLite-backed search. Choose table authority for a dense imported or generated collection whose main interface is data operations. Keep the verified export and a narrow storage adapter. PKF §§15, 22, Core §§4.3, 4.7.
- **Keep the extension point at the editor API.** The reusable foundation is a reader, resolver, snapshot, checked plans, and export. Treat the third-party Wasm ABI, semantic gates, and scheduler as optional consumers of that API. Core §§6.3, 6.5, 6.7, 11.1.

## 5. Day one through year three

| When | What the user and agent do | Where 0.9 shines or gets stuck |
|---|---|---|
| **Day one** | On a verified Obsidian host, the plugin opens `Home.md`. I would make initialization show **New note**, **Add source**, and **Search**. The MCP agent discovers the vault, current types and capabilities, and opens a snapshot with read and propose access. | The root and API already give both clients a place to start. The file creation and enrollment behavior behind the ordinary Obsidian command still needs definition. |
| **First week** | The user writes a few pages, captures a PDF, and uses an area to group the material. The agent finds existing pages, proposes a source-backed update, and the user previews it while still editing. | Files, twins, citations, and plan previews fit this naturally. This is where the open editor must own the MCP write route and where unresolved draft links should remain routine. |
| **Month six** | The user mostly lives in search, backlinks, and a handful of hubs. One topic has become an agent-maintained wiki with an index and readable run history. An old folder comes across in one reviewed batch, in place. | Type collections and area links keep work and life together without reorganizing either. The current note/doc boundary, enrollment authority, and link shadowing turn ordinary growth into cleanup. |
| **Year three** | The vault may have 100,000 records. The user still opens it as Markdown, browses by view or search, adds a local type, and exports a portable tree. A dense imported collection can opt into Tables independently. | The rebuildable index and export are the right escape routes. Core §4.7 reports a warm Python prototype with 70,000 files and 30,000 rows. Cold Rust behavior and the large-vault experience on Obsidian mobile remain evidence gaps. [Core §§4.7, 9, 15](../engine/core-r9.md:316) |

## 6. Top five foundation changes

1. **Make the first note effortless.** Specify initialization, ordinary creation, and batch enrollment. Keep normal draft diagnostics from blocking unrelated work.
2. **Unify writes while an editor is open.** Route the plugin, CLI, MCP, and scheduler through the same local mutation authority.
3. **Make adding files and types safe for the existing graph.** Persist enrollment in the shared tree, protect occupied scopes, and use exact cross-scope links.
4. **Give people one general page type and genuinely optional starter packs.** Let vault-local contracts evolve without tying routine Markdown editing to the whole library.
5. **Ship the LLM-wiki recipe on top of Knowledge.** Use existing sources, pages, hubs, and run receipts to deliver an index and readable log.

## Clean-up

I created two temporary `review5-*` directories for copied prototypes, generated type fixtures, and adoption probes. I removed both and verified the scratch directory was empty. The repository was read-only throughout.