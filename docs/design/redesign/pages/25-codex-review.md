---
doc: page-25
title: "Page 25 · Review of the Obsidian-native plan (Codex, verbatim)"
kind: review
status: record
folded_into: [page-25r]
date: 2026-11-29
---
# Page 25 · Review of the Obsidian-native plan (Codex, verbatim)

**Status:** record, answered in [Page 25 · The Obsidian-native format: decisions](25-plan-response.md) · **Date:** 29 Nov 2026

**See also:** [PKF 0.10](../spec/pkf-0.10.md) · [Core r10](../engine/core-r10.md) · [Page 24 · Format 0.10](https://claude.ai/artifact/S2JaVxqbJYks19rVGjJohR)

Kept verbatim, except that absolute file links were made relative to this folder. Codex (gpt-6.2-sol, xhigh) was asked for an opinion on a change of direction, not on a finished spec. Its brief (kept with the round's working files) gave it the full background: what PKF 0.10 decided, the real-Obsidian experiments since (`proto/review5/obsidian-linkfirst/`: creating the page at the link click, `FileManager.renameFile`, the 0.2 test plugin), the owner's question whether slug file names solve a real problem, the owner's decision to make the format Obsidian-native with the least plugin post-processing, and the plan with its four open decisions (D1 optional ids, D2 type only from the property, D3 never move by type, D4 duplicate names). It was asked for a verdict, a judgement on slugs, D1–D4, a section-by-section pass, what is missing, the engine/module/plugin shape, five risks with the cheapest tests, and ranked changes. It ran in its own scratch folder with the repository read-only and created no files; a checksum of every file under `docs/` and `proto/` was identical before and after.

---

# PKF 0.11 direction review

## Verdict

**Make PKF Obsidian-native. Drop slugs and delete the arrival pipeline.** The native link-first flow already created `notes/Kitchen plan.md` in the intended folder. The slug prototype needed a click interceptor, a second creation path for everything the interceptor missed, and rewrites that had to account for unsaved editor text. All of that work bought a different spelling of the same filename. [Link-first RESULTS.txt](../../../../proto/review5/obsidian-linkfirst/RESULTS.txt)

The real cost is accepting Obsidian’s everyday behavior: shorthand links can change targets, some Markdown links only work inside Obsidian, and external renames can leave broken links. That is a reasonable price for ordinary notes. Agents, citations, and replication still need explicit guarantees about which note they mean. Keep those guarantees where those features use them.

## The slug decision

**Dropping slugs was right.** The plan misses two requirements that slugs partly covered. Neither requires machine filenames.

- **Cross-device filename collisions.** Check names that plainkeep creates against a portable collision rule, including case and Unicode normalization, within each directory and for directory components as well as files. A case-sensitive Git checkout can contain entries that another device cannot represent together. Preserve names as found on disk, prefer NFC for generated names, and report existing collisions without rewriting them. Keep Windows device names, control characters, and link delimiters in the portability check. Obsidian’s link matching and filesystem collision checks have different jobs. [PKF 0.10 §§3.3, 8, 26](../spec/pkf-0.10.md) · [Windows naming rules](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file) · [Git path configuration](https://git-scm.com/docs/git-config)
- **Stable references.** Agents and the CLI should pass paths as arguments and use structured results. Git, sync clients, other editors, and the native app can work with spaces. A filename that doubles as a title will change more often, so use an ID when a reference must survive that change. URL-encode path segments for Markdown exports. If publishing needs clean or permanent URLs, assign those in the publisher and check for collisions there. A slug derived from an editable title would still leave the identity problem. [PKF 0.10 §§12.8, 31](../spec/pkf-0.10.md)

## D1–D4

### D1. Agree with optional IDs. Make them required for durable references.

An ordinary note should open, index, link, and edit with no header. Use its vault-relative path and an observed revision to address it for a single operation. A citation, saved agent reference, note-linked table row, or history that promises continuity across renames needs a persistent ID. Assign it at creation when the workflow already needs one. For an existing note, make assignment an explicit, checked step of that action and verify the write before committing the dependent reference. An inline review that travels with its note can use its content digest without requiring an ID solely to store the review. [PKF 0.10 §§12.1, 22.1, 23.1](../spec/pkf-0.10.md) · [Core r10 §§4.4, 11.1](../engine/core-r10.md)

- **Identity must travel with the file.** Preserve issued IDs through moves and retypes. If two files carry one ID, hold the reference as contested until the copy or sync conflict is resolved. If an ID disappears, report it missing and offer repair where there is evidence. A matching path, title, or content hash can suggest a repair. Two notes can have identical bytes, and a different note can take over a vacated path. The native app can rebuild from the same files and honor the same IDs.
- **Carrier mode has a first-assignment race.** A laptop and an offline phone can each mint a different ID into the same note and publish references to their own ID. A local write lease cannot arbitrate that. Let references arrive pending, and make competing assignments explicit when detected. If the carrier delivers only one ID, the other reference stays unresolved. A workflow that promises shared identity immediately should create the note with its ID before distribution or designate one writer to assign it.
- **Managed replication needs IDs at entry.** Require them on the explicit set that plainkeep replicates as records. Allow ID-less notes alongside that set, with ordinary file semantics. If managed replication is meant to cover the entire vault with rename continuity, joining that mode must explicitly assign IDs to the files it takes over. An ID enables lookup across versions. The carrier or an enabled history feature has to retain the versions themselves. [PKF 0.10 §§27.3–27.4, 27.8](../spec/pkf-0.10.md)

Requiring IDs on every note would bring enrollment back. A person can create a note on a phone with the plugin disabled and expect it to work immediately. Conversely, if an agent saves only the path, a rename followed by path reuse can make its next run update the wrong note.

### D2. Agree. Read `type` from the property.

A folder can hold notes, decisions, and sources together. If the folder confers type, bringing an old folder into a project or dragging a file in Finder can silently change its validation and how agents use it. Let a creation command or template stamp `type`. An absent contract leaves the property intact and disables its typed behavior. [PKF 0.10 §§12.1, 15–16](../spec/pkf-0.10.md)

### D3. Agree. A type can suggest a creation folder.

Changing `type` should leave the path alone. A meeting converted to a decision while a phone is offline should be one property edit. A type-driven move would add a rename, inbound-link changes, and a chance for the phone to bring back the old path. People can still explicitly move a note or folder. [PKF 0.10 §§12.7–12.8, 27.8](../spec/pkf-0.10.md) · [Sync RESULTS.txt, R33](../../../../proto/review5/sync/RESULTS.txt)

### D4. Disagree as written. Follow the host for navigation. Keep ambiguity for actions.

Show the note Obsidian opens. For a citation, a typed relation, or an agent targeting a write, surface the candidates when the spelling relies on a guess and require an explicit path or ID. A blanket ambiguity rule would make working Obsidian vaults browse differently. A blanket pick-and-warn rule lets an agent act on a different source after an upgrade. The same fixture picked `q/sub/n6.md` in 1.14.4 and `p/sub/n6.md` in 1.15.1. A fixed headless tiebreak would be deterministic and still disagree with one of those hosts. [Obsidian macOS RESULTS.txt, case 7](../../../../proto/real/obsidian-mac/RESULTS.txt)

## Plan sections 1–7

| Plan | Judgment |
|---|---|
| **1. Names** | **Keep removed** the slug, separate required display-title mechanism, and vault-wide reservations. Existing `title` properties and headings are user content. **Keep but move to a convention** date-based or meeting-specific naming. The portability check should constrain new engine writes and diagnose inherited names. |
| **2. Links** | **Do not remove** the `ambiguous` outcome or the index’s last-known binding. Remove scope-based `needs-path` and alias resolution. Keep Markdown basename fallback for reading. Have plainkeep write verified paths for typed relations and citations, and real relative targets when it emits portable Markdown. **Keep removed** automatic post-rename fix-up. Diagnostics and an explicit repair or export cover the cases where native rewrites shorten a link. [PKF 0.10 §9](../spec/pkf-0.10.md) · [Link-first RESULTS.txt, rename tests](../../../../proto/review5/obsidian-linkfirst/RESULTS.txt) |
| **3. Properties** | **Keep removed** the custom header grammar and canonical rewrites. **Do not remove** a deterministic value model for hashing. Specify scalar interpretation, duplicate-key handling, and what happens to unsupported YAML. Preserve unknown values and untouched bytes when editing. Keep exact numbers as quoted text where required. Keeping key order is a courtesy for plainkeep writers. Obsidian may reserialize the header or drop comments. [PKF 0.10 §§5–7, 26](../spec/pkf-0.10.md) · [Obsidian Properties](https://obsidian.md/help/properties) |
| **4. Records** | **Keep removed** the entire arrival policy in §12.4, including ID minting from bytes, title handling, and inbox moves. Native creation should leave nothing for plainkeep to clean up. Keep explicit bulk tagging as a normal edit if wanted. Ordinary missing links and blank notes should stay out of the attention queue. [PKF 0.10 §§12.4–12.5](../spec/pkf-0.10.md) |
| **5. Types and folders** | **Keep removed** folder claims, activation, placement audits, and type-driven moves. A default creation folder can be shared by several types. Use one native template file, referenced from the contract, and remove the second `## Template` body. Template files never carry instance IDs. **Keep but move to the optional Types layer** `append_only`, `frozen`, and `unique`. Keep package placement and twin-file behavior in conventions that need them. Daily Notes can be a convention too. A day identifies a slot under a particular journal configuration. A cited journal entry follows D1. Keep Bases, Canvas, evidence, and SQLite Tables opt-in. [PKF 0.10 §§15–21](../spec/pkf-0.10.md) · [Obsidian Templates](https://help.obsidian.md/plugins/templates) · [Obsidian Daily Notes](https://help.obsidian.md/plugins/daily-notes) |
| **6. Obsidian settings** | **Remove forced settings from `init`.** Recommend automatic link updates and respect the person’s link style. With updates off, the tested native rename moved the file immediately, then held the promise and queued later renames behind the modal. An engine request should go through an interactive rename or become a proposal in that case. In a supported host, let one native action own the rewrite and verify the result after writes settle. `.base` references were left behind in all 12 prior rename tests. [Link-first RESULTS.txt, rename tests](../../../../proto/review5/obsidian-linkfirst/RESULTS.txt) · [Core r10 §9](../engine/core-r10.md) |
| **7. Engine and modules** | **Do not remove** checked plans, custody, the write owner, incremental validation, or one attention queue. Drop the queue’s enrollment and placement classes. In carrier mode, give the carrier ownership of Markdown bytes and paths and stop replaying Markdown operations. Keep inline reviews in Markdown, where §23.1 already puts them. Use the log for rows and any feature state the log actually owns. Keep ID-based move reconciliation in managed sync. [PKF 0.10 §§23.1, 27.3, 27.8](../spec/pkf-0.10.md) · [Core r10 §§4.8, 7](../engine/core-r10.md) |

## What the plan still needs

1. **Define opening a vault separately from enabling a feature.** Open any chosen folder without a manifest, starter tree, or write. Require a small versioned manifest when enabling shared PKF features that need vault identity or configuration. Define which paths are normal notes, templates, or plainkeep metadata. An `ignore` rule should specify what it excludes from indexing and mutation. Obsidian’s own Excluded files setting still allows link resolution, so dropping ignored targets from the resolver would change working links. Keep one vault and leave egress policy in the engine. [PKF 0.10 §§3–4, 26](../spec/pkf-0.10.md)
2. **Give existing data a zero-write opening path.** Preserve issued IDs, filenames, headings, and unfamiliar properties. Existing vaults can already use `type` and `id` for other things. Define when those keys acquire PKF meaning and surface collisions at feature activation. For 0.10 vaults, use the old grammar to preview a conversion. A bare `source: [[x]]` changes meaning under YAML, and a link that resolves only through a 0.10 alias can break. Convert those cases explicitly on request. [PKF 0.10 §§6.1, 9](../spec/pkf-0.10.md)
3. **State the weaker carrier promise.** A missing file, an evicted placeholder, and a confirmed deletion have different meanings. If the carrier brings back two paths with the same ID, keep both versions and report the conflict. The 0.10 `former` chain enabled automatic recovery from that case. Dropping carrier intent also drops that guarantee. Verify that enabled features’ shared files actually arrive on every supported carrier. A visible directory alone does not make Obsidian Sync carry custom `.pkj` files under every configuration. [PKF 0.10 §§27.4, 27.8](../spec/pkf-0.10.md) · [Obsidian Sync selective syncing](https://obsidian.md/help/sync/settings)

## Engine, modules, and plugin

**Keep the Rust kernel and the bridge.** The kernel owns parsing, inventory and search, link lookup, ID lookup, snapshots, scoped validation, and checked writes with recovery and receipts. File writes need a current target and an edit precondition even for ID-less notes. Keep the engine’s egress policy gates for agents and providers. Put type behavior, evidence, media, publishing, and replication behind enabled modules. Tables keeps its SQLite storage adapter and optional views. [Core r10 §§2, 4, 6–9](../engine/core-r10.md)

The bridge has one job that needs care. It arbitrates live editor writes from the plugin, CLI, MCP, and scheduler. “Through Obsidian’s editor API” is too vague. The verified route saves open views, then checks the precondition *inside* a narrow `Vault.process` transform. The raw disk-based transform garbled 30 of 30 overlapping edits in the real app. If Obsidian is open and the bridge is disabled or unreachable, return a proposal when the engine cannot establish safe write access. The local lease only coordinates participating writers. [Core r10 §§4.6, 9](../engine/core-r10.md)

**Use Obsidian as a test oracle. Publish the conformance rules in PKF.** Specify the stable subset headless tools can implement, including exact vault paths, relative paths, and unique shorthand. Treat the host’s fallback winner as an observation with candidates. The bridge can query the public metadata cache for navigation. Use versioned fixtures to catch drift in tie order, Unicode, fragments, and fallback behavior, and gate writes that depend on unverified host behavior. The fallback can never authorize a path outside the vault. This gives the future app a contract it can implement without running Obsidian. [PKF 0.10 §26, Resolution differences](../spec/pkf-0.10.md) · [Obsidian public API declaration](https://raw.githubusercontent.com/obsidianmd/obsidian-api/master/obsidian.d.ts)

## Five cheap tests that could disprove the plan

These are proposed tests. The findings above come from the saved runs and their raw output. I did not run a new Obsidian, carrier, or phone trial.

| Likely failure | Cheapest test |
|---|---|
| **Obsidian silently changes a link target.** | Use three files. Link by basename to the first target, then add an equally ranked duplicate. Run on two supported app versions and headless. Navigation shows the host’s choice. A citation or write requires a verified target, and a previously observed binding change is reported. |
| **A carrier resurrects a renamed note or splits its identity.** | Repeat one offline rename-and-edit on two devices, once with iCloud and once with Obsidian Sync. First use a note with an ID, then independently assign the first ID on both devices. On reconnect, references must resolve to the intended identity or show a conflict or missing target. A scan must never issue a delete. For Tables, add one row and confirm its operation reaches a fresh peer. |
| **Git or the filesystem collapses distinct paths.** | Put a case-only pair, an NFC/NFD pair, and a valid spaced Unicode name on a case-sensitive branch. Check its portability, then switch away and back on a case-insensitive checkout where the paths are representable. Verify that observed absences cause zero deletes, ID changes, or file rewrites. |
| **An agent overwrites live typing.** | Open the same note in two Obsidian panes, type without saving, and send an overlapping MCP edit based on an earlier snapshot. Verify refusal or a draft with the typed text intact. Repeat with the bridge disabled and confirm the CLI cannot silently bypass it. |
| **A phone reports a save it cannot recover.** | Create an ordinary note from a missing link with the plugin off. Reopen offline, submit a small plainkeep edit, and force-quit during save. On restart, the original note should remain native, and the edit should be present exactly once or visible as pending. |

## Ranked changes

1. Define D1 around durable references and explicit admission to managed replication.
2. Amend D4 so native navigation can pick while consequential actions require a verified target.
3. Keep the live-editor write contract and test the real CLI/MCP route, including with the bridge disabled.
4. Commit to the smaller carrier contract and test rename conflicts and delivery of opt-in feature data.
5. Specify zero-write opening and an explicit 0.10 conversion path.
6. Pin the YAML value and hash rules while dropping canonical file rewrites.

## Clean-up

I created no files or temporary directories. The working directory is empty, and the repository and review folder were read-only throughout.