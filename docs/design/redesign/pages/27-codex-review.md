---
doc: page-27
title: "Page 27 · Review of PKF 0.11 and Core r11 (Codex, verbatim)"
kind: review
status: record
folded_into: [page-27r]
date: 2026-11-29
---
# Page 27 · Review of PKF 0.11 and Core r11 (Codex, verbatim)

**Status:** record, answered in [Page 27 · PKF 0.12 and Core r12 decisions](27-review-response.md) · **Date:** 29 Nov 2026

**See also:** [PKF 0.11](../spec/pkf-0.11.md) · [Core r11](../engine/core-r11.md) · [Page 26 · Format 0.11](https://claude.ai/artifact/3P1vzcWBdCsVUfNXR6qGC8)

Kept verbatim, except that absolute file links were made relative to this folder and line anchors were dropped. Codex (gpt-6.2-sol, xhigh) reviewed the built result of the plan it had judged on Page 25: whether 0.11 carried out its amendments, the format, Obsidian use without the plugin, the bridge next to community plugins and Bases/Properties, the kernel and modules, a readiness ballpark per layer with the number of rounds left before a 1.0 draft and ranked blockers, and five risks with the cheapest tests. It ran in its own scratch folder with the repository read-only and created no files; a checksum of every file under `docs/` and `proto/` was identical before and after.

---

# PKF 0.11 and plainkeep-core r11 review

**Start building on PKF 0.11. Give the 1.0 draft two more review rounds.** The file model is settled. Keep native filenames, ordinary Markdown and YAML, optional IDs, explicit type assignment, and the end of enrollment. A person can use an ordinary vault in Obsidian for months without plainkeep. The remaining foundational change is in the kernel’s write contract. It needs to distinguish the note the user meant, the bytes the operation actually read, and the editor authorized to commit the change. A single path and semantic revision cannot do all three jobs.

I checked the saved Obsidian captures and ran local probes against the reference code and SQLite schema. The new bridge evidence covers the single-note transform in macOS Obsidian 1.15.1. The carrier evidence for E1–E8 is simulation. Earlier desktop and iPhone experiments support specific host behaviors. The integrated CLI/MCP write-owner route, bridge-disabled fallback, and 0.11 behavior across live carriers remain unverified. [Bridge results](../../../../proto/review6/bridge/RESULTS.txt) · [Carrier results](../../../../proto/review6/carrier/RESULTS.txt) · [Core r11 §§9, 15](../engine/core-r11.md)

## Readiness to build

| Layer | Rating | Why |
|---|---:|---|
| Format Part I | **8/10** | Native files and zero-write opening are the right base. Pin the hash edge cases and tighten what a link can authorize. |
| Types | **7/10** | Property-based types and ordinary templates work. Implicit status and history-dependent validation need narrower semantics. |
| Conventions | **7/10** | Knowledge, media and action fit as opt-ins. Citation target checks, recurrence and native query assumptions need tightening. |
| Replication and sync | **5/10** | Carrier ownership is right. Feature-log delivery and identity resolution need real-carrier evidence. Managed admission and deletion need clearer rules. |
| Tables | **5/10** | An opt-in SQLite store and guarded inbox make sense. The prescribed views fail and the mixed file/row namespace needs one authority. |
| Engine kernel | **7/10** | The scope is right. Target identity, write preconditions, and editor ownership need a single coherent contract. |
| Modules | **7/10** | First-party modules behind grants are ready to build. Keep the third-party ABI and advanced jobs out of the format freeze. |
| Obsidian bridge | **5/10** | The local transform earned its place. External submission, rename side effects, disabled-bridge behavior, and mobile still need acceptance tests. |

## What changed since round six

| Amendment | Judgment |
|---|---|
| **D1 · Optional IDs** | Taken in intent. PKF §12 and Core §4.4 require a verified assignment before a durable reference can commit. Keep that. The prototype’s *New record* creates the file and then adds its required ID in a second write. That leaves a window the model’s create-with-ID scenario explicitly avoids. Put the ID in the initial payload. |
| **D2 · Type from the property** | Taken. A folder supplies no type semantics and an absent contract preserves the property. `ids` is the right contract key since the contract can have an identity of its own. Replace the leftover `id: required` in PKF §12.2 so implementers have one spelling. |
| **D3 · Retyping leaves placement alone** | Taken. Creation folders, ordinary part-to-whole links, and package layouts at export are enough. Shared writing folders producing `Introduction 1.md` are a reasonable default. Keep `<name>.type.md` and `<Name> template.md`. The native link-click test shows that they solve the `[[Task]]` problem. |
| **D4 · Host navigation, checked action** | Taken structurally, weakened in the details. `navigate` is right to expose launch-dependent ties. `target` currently accepts `[[Topic]]` when root `Topic.md` and `notes/Topic.md` both exist, because the exact-root shortcut runs before the duplicate-name check. That agrees with the tested host and defeats the requirement for explicit intent. For an action, require `[[/Topic]]`, another explicit path, or an ID. |

[Round-six review](25-codex-review.md) · [R40–R50](25-plan-response.md) · [PKF §§12, 16–19](../spec/pkf-0.11.md) · [Resolver exact-path check](../../../../proto/review6/links/resolver11.py) · [Bridge creation](../../../../proto/review6/bridge/plugin/main.js)

**Zero-write open landed. Activation and conversion are only partly specified.** PKF §4 promises a collision preview for existing `id` and `type` keys. §5 gives `id` a core meaning, while §3.1 treats `plainkeep/` and the templates folder as configuration. Define exactly when existing keys and directories acquire those meanings, including an ordinary vault that already has a `templates/` directory or uses IDs for another system. Keep the 0.10 conversion opt-in and keep old filenames and issued IDs. But §34.1 needs to read and bind the source with **0.10 semantics** before writing anything. In 0.10, `017`, `1e3` and `0x1F` can be strings. Quoting only bare wikilinks can change existing values. Nor are aliases the only links at risk when scopes and package rules disappear. Preview all changed bindings and values, convert the old `## Template` defaults deliberately, and define the upgrade for `tables/1` and existing log state or fence those vaults. I found no end-to-end 0.10 conversion fixture in `review6`. [PKF 0.10 §§6.1, 9, Appendix B](../spec/pkf-0.10.md) · [PKF 0.11 §§3–5, 34.1](../spec/pkf-0.11.md)

**The header design is right. The pinned contract still disagrees with its reference.** Keep narrow edits and the semantic hash. Quoting `yes`, `no`, `on` and the related words is cheap courtesy for YAML 1.1 readers. Obsidian can unquote them again, so interoperability with those readers ends at the next host rewrite. I reproduced two differences from PKF §7 and Appendix A C. Changing a duplicate-key header left its hash unchanged, despite the rule to hash unreadable headers over raw bytes. Two 30-digit decimals differing in their last digit also hashed identically because the reference normalizes through Python’s decimal context. C1 specifies unsupported source as a JSON string, which can collide with a supported string of the same text. The reference already uses a tagged object. Specify that tag, pin exact decimal serialization and unreadable-header hashing, and distinguish semantic equality from the precondition for publishing bytes. Run independent implementations on those vectors. [PKF §§6–7 and Appendix A C](../spec/pkf-0.11.md) · [Properties results](../../../../proto/review6/props/RESULTS.txt) · [Reference hash](../../../../proto/review6/props/props11.py)

**The carrier promise got smaller. E1–E8 made the identity machinery larger again.** Keep header-based lookup, keep both files on an observed duplicate, treat unavailable as unavailable, and keep missing identities unresolved. Make the four-scan hold an engine policy for when to show an item. The model recorded 23 misdirects with the hold and five without it, at the cost of 420 extra items across 300 adversarial histories. That is a real safety trade, with no calibrated usage rate behind it. Once both copies have been observed, losing sight of one is weak evidence of a rename. Treat similarity and hidden versions as repair evidence. E8’s path-based split must never silently change which note a saved reference means. Define what an explicit resolution names and how peers apply it when the log and headers arrive in either order. A copy-and-delete that nobody observed carries the identity with the surviving header. The format should say so. [PKF §§12.3, 28.3](../spec/pkf-0.11.md) · [Carrier results E1–E8, I2–I7](../../../../proto/review6/carrier/RESULTS.txt)

## What happens in Obsidian without the bridge

An ordinary notes vault works. Native creation, attachments, editing and daily notes use Obsidian’s normal workflows. Most surprises start when plainkeep later interprets those files as typed records, durable references or actionable links. [PKF §§5, 13, 18, 27](../spec/pkf-0.11.md) · [Library results](../../../../proto/review6/library/RESULTS.txt)

- **Links can change meaning while the text stays put.** Duplicate names, a new exact-path match, or a rename that shortens a link can change what opens. `links/RESULTS.txt` also found native Markdown links shadowed by a root file, dotted names shadowed by attachments, and malformed percent encodings. Use short forms for mentions and explicit verified paths for engine-authored typed relations. Use the existing ID for durable citations, and report when the clickable path and ID disagree. Last-known bindings help diagnose, but a fresh or rebuilt index lacks that history. Core §4.4 should stop silently expanding an ordinary create into unrelated **body** rewrites. Show the affected typed links and make their repair explicit. [PKF §§9.2–9.4, 23.1](../spec/pkf-0.11.md) · [Link results](../../../../proto/review6/links/RESULTS.txt) · [Core §4.4](../engine/core-r11.md)
- **Native templates create usable starting points.** A Meeting can have an empty required `start`. Native creation also omits required IDs until an explicit plainkeep action needs one. Treat these as drafts or incomplete records in the UI. Empty template values are the right fix. The first-status rule goes too far as authoritative lifecycle state. Reordering a contract can change the meaning of hundreds of untouched notes without changing any note hash, and Bases and Dataview still see null. Keep the first status as a display or creation default. Require explicit status for lifecycle effects. PKF §20 also needs to say whether stepping backward can unlock a frozen record. Use the prior explicit state for a checked edit and describe external edits as detectable where a baseline exists. [PKF §§16, 18, 20–21](../spec/pkf-0.11.md) · [Library results B–E](../../../../proto/review6/library/RESULTS.txt)
- **Sync can drop meaning along with bytes.** A phone’s offline edit can bring back an old path, overwrite an ID assignment, or lose the citation line itself. The simulation saw all three, including 429 lost citation lines in the adversarial batch. A visible `plainkeep/` folder is insufficient to promise delivery of `.pkj` and checkpoints. PKF §28.3 also says a missing file has “already” been removed everywhere. A local scan establishes only local absence. An unhydrated copy supplies even less evidence. Keep the carrier’s bytes, report what this device can establish, and promise feature-log delivery only after a fresh peer proves it can rebuild. [PKF §§3.1, 28.3](../spec/pkf-0.11.md) · [Carrier results](../../../../proto/review6/carrier/RESULTS.txt)

Portability is a conservative writing rule. The APFS and Git findings justify checking directory components and the Git index, including the tree being **left** during checkout. Align the write rule with the link rule for generated paths too. My resolver probe found an allowed `Q#1/Note.md` path whose emitted Markdown link fails because `%23` stays escaped. Preserve inherited names and report when there is no verified host spelling. [PKF §8 and Appendix A N/L](../spec/pkf-0.11.md) · [Names results](../../../../proto/review6/names/RESULTS.txt)

## Community plugins and native features

The real desktop report tested Templater, Dataview, Linter, Excalidraw, and a small Properties/Bases sample on the earlier host fixture. Round six tested different paths. Treat the other combinations below as compatibility judgments pending a run. [Earlier desktop results, rules 2–6](../../../../proto/real/obsidian-mac/RESULTS.txt) · [Core r11 §9](../engine/core-r11.md)

| Plugin or feature | Conflict or setting |
|---|---|
| **Templater** | Real conflict when a template brings an `id` or replaces authoritative fields on insertion. Use ID-free creation templates and body-only snippets for existing notes. Keep executable templates as host code. |
| **Dataview** | Read-only views fit. The earlier DQL and JS fixtures wrote nothing. Queries see stored file properties and file records, so filter out configuration and handle null status explicitly. Any DataviewJS script that writes is another editor. |
| **Linter** | `date created` now works. Configure rules to preserve IDs, significant quoted scalars, anchors and protected sections. Reordering ordinary YAML is fine. Bulk lint and lint-on-save runs are competing writes and belong in the bridge test. |
| **Tasks** | Checkbox tasks and PKF task notes can coexist. Their completion and recurrence models differ. Pick one owner for a repeating task or both can emit a successor. Keep checkbox-to-record mapping out of Part I. |
| **Periodic Notes** | Folder, filename and template settings can align. Daily Notes was measured. Week and longer periods need matching names, the right `kind`, and a fixed week/year convention. A single `kind: day` template gives the wrong metadata for those periods. |
| **QuickAdd** | Native creation and capture fit with ID-free templates, quoted link values, and the intended creation folder. Macros that modify existing notes remain external writers. A macro promising a durable reference should call plainkeep’s checked reference action. |
| **Omnisearch** | File search fits. Expect templates and configuration unless filtered in that plugin. SQLite rows require plainkeep’s search. |
| **Obsidian Git** | Commit-only backup is a reasonable use. Pull, reset, checkout and merge are competing writers. Keep one file carrier for the active checkout. The APFS round-trip deletion was real, and a standalone Git plugin bypasses plainkeep’s preflight. Avoid `merge=union` on note headers. |
| **Excalidraw** | Good fit on the tested version. The header and sections survived, and five reopened drawings showed the new links. Keep the plugin as drawing writer and verify a reopen after a supported rename. |
| **Bases and Properties** | Ordinary scalar and list edits fit. A shared widget type can still coerce a field across the vault. `.base` references survived **broken** after all 12 tested renames. Filter templates explicitly or use the tested Excluded files setting. It removed templates from Bases, while the earlier link-suggestion test still offered excluded files. PKF §27 gives both accounts. |

[PKF §§17–18, 25–27](../spec/pkf-0.11.md) · [Library results D–E](../../../../proto/review6/library/RESULTS.txt) · [Git results](../../../../proto/review6/names/RESULTS.txt)

## Kernel and module boundaries

**Keep the kernel responsible for checked writes.** Discovery, the codec, path and ID lookup, snapshots, the incremental index, the commit journal, custody, and egress enforcement belong there. Keep basic full-text indexing and lookup available to an ordinary vault. Ranking, embeddings and retrieval policy can sit above it. Types and convention validators belong in modules, with declared dependencies for anything a module promises to enforce. Keep the egress gate centralized. A broken or ambiguous `projects` link must never turn into permission to send a record previously withheld by an area rule. The one-vault decision is sound. [Core §§2, 4.1, 4.7, 5–6](../engine/core-r11.md)

**The safe write route is a good operation with an incomplete host contract.** `main.js` saves Markdown views and then checks an optional whole-file comparison and a unique substring inside `Vault.process`. In the saved trial, 20 overlapping edits were refused, 20 non-overlapping edits applied, and the separate raw control moved typing into another paragraph in 10 of 10 trials. The test calls `applyEdit` directly. A unique substring can still occur in a replacement file, and typing can arrive after the save. Core §4.6 also treats a refused connection as owner absence, then relies on process state and `workspace.json` to infer whether a disabled bridge hides a live editor. A stale workspace file cannot establish safe access. Make uncertain ownership a proposal. Bind one-operation edits to the observed file instance where the host can verify it, and recheck the ID and target evidence in the mutation. Apply this to the inbound files a native rename may rewrite, too. On mobile, distinguish single-note edits, multi-step proposals and table segment writes. The saved phone segment tests are evidence for segment publication. [Core §§4.2, 4.6, 9](../engine/core-r11.md) · [Bridge code](../../../../proto/review6/bridge/plugin/main.js) · [Raw control](../../../../proto/review6/bridge/results/raw_control.json) · [Earlier iPhone results](../../../../proto/real/iphone/RESULTS.txt)

**Tables and replication are optional stores with first-class commit boundaries.** Keep transport, reconciliation and SQL intake in their modules. Keep a common commit coordinator for file/row placement, tokens, receipts and outbox publication. Helpers in the row schema cannot enforce collisions against files on disk. Pick one authority for storage routing and define how engine-only row targets remain distinct from links Obsidian can open. There is also an immediate schema defect. Appendix B loads the `tables/1` view template, which still selects `slug` and `package`. All eight `tables2_check.py` checks passed, but querying both prescribed views failed in memory with `no such column: slug`. Run a `SELECT` against every generated view and exercise one mixed file/row collision before freezing `tables/2`. [PKF §29 and Appendix B](../spec/pkf-0.11.md) · [Core §§4.3–4.4, 7–8](../engine/core-r11.md) · [DDL check](../../../../proto/review6/tables2_check.py) · [View template](../../../../proto/review4/tables/tables-1-views.sql.tmpl)

## Freeze blockers, ranked

1. **One safe mutation contract.** Prove the real CLI/MCP owner route and proposal fallback, including uncertain owner state, live buffers, path reuse and native rename side effects.
2. **Explicit action targets and safe ID resolution.** Reject duplicate bare names for consequential actions, keep ID conflicts held on uncertain evidence, and test what happens after a rebuild and out-of-order delivery.
3. **One normative codec and revision contract.** Fix the demonstrated hash discrepancies, use independent vectors, and separate semantic hashes from commit preconditions.
4. **One lossless activation and upgrade path.** Prove zero-write open, preview namespace collisions, and validate a 0.10 conversion with old values, links and IDs. Fence capabilities whose upgrade is unavailable.
5. **A testable replication promise.** Prove feature-log delivery to a fresh peer before supporting it on a carrier. Define managed admission independently of whether a note happens to have an ID. For the first managed profile, require explicit deletion. Stable absence is too weak a basis for propagating a tombstone.
6. **Explicit lifecycle effects.** Decide what missing status means, prevent an implicit default from firing an action or changing a lock, and give recurrence one owner.
7. **A working `tables/2` profile.** Fix the views and prove mixed-store placement and migration. Freeze Part I independently if Tables needs another pass.

**Two more rounds.** Round one should settle these contract choices and land the missing vectors. Round two should review the results from the smallest real Rust-to-Obsidian path and the live carrier tests. Native file layout can stay fixed through both. Write tokens and host ownership will reshape kernel interfaces. Optional table and replication formats may still change. Index tuning, queue display, settle timing, transport choice, activity UI, module ABI, and providers can be decided during implementation.

## Five likely failures and the cheapest tests

| Failure | Test |
|---|---|
| **An agent edit collides with live typing.** | Send a real CLI/MCP edit to one note open in two panes. Type after the save starts, including one IME composition. Repeat with the bridge disabled and a stale workspace file. Check exact text placement and the receipt. Reuse the same fixture on a phone and kill it during an acknowledged write. |
| **A link silently changes its target.** | Create a typed link to `notes/Topic.md` using `[[Topic]]`, then add root `Topic.md` and rebuild the index. Native browsing can follow the host. An agent action must require an explicit target or hold, and a citation must keep its ID. |
| **Native property editing changes more than the user intended.** | Open a small fixture with the bridge absent. Edit one field through Properties and one through Bases, then insert a core template on desktop and phone. Include a quoted large number, an ID, a null status, a list and an unreadable header. Compare both the bytes and what plainkeep reads back. |
| **A carrier splits identity or silently drops feature state.** | On one laptop and phone, run an offline rename/edit and a competing first-ID assignment on each supported carrier. Reconnect and inspect the reference on a fresh peer. If the carrier is advertised for feature logs, add one row and one hold resolution and require both to arrive exactly once. |
| **A Git operation removes a note from the active vault.** | Reuse the saved case-only and NFC/NFD branch fixture. Check both source and destination trees before switching. Repeat on the first supported Windows or case-sensitive volume. Verify zero scan mutations and clear reporting for files the checkout removed. |

The real write-owner and carrier tests matter most. Properties and Bases come next because they are normal use without the bridge. Longer journal periods can wait for the convention implementation. [Open tests in the plan response](25-plan-response.md) · [Core §15](../engine/core-r11.md)

## Clean-up

I created no files or temporary directories. The probes ran in memory with Python bytecode writes disabled, and the scratch directory is empty. I kept the repository read-only, did not launch Obsidian, and made no external calls.