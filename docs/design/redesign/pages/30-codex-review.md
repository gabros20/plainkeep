---
doc: page-30
title: "Page 30 · Review of PKF 0.14 and Core r14"
kind: review
status: record
folded_into: [pkf-0.15, core-r15]
date: 2026-12-05
page: 30
---
# Page 30 · Review of PKF 0.14 and Core r14

**Status:** record, answered in [Page 30 · Decisions](30-review-response.md) and folded into [PKF 0.15](../spec/pkf-0.15.md) and [Core r15](../engine/core-r15.md) · **Date:** 5 Dec 2026

**See also:** [PKF 0.14](../spec/pkf-0.14.md) · [Core r14](../engine/core-r14.md) · [Page 29 · Decisions](29-review-response.md)

The two reviewers re-read the round-eight answers from the same brief, independently, read-only: Codex
`gpt-6.2-sol` and Codex `gpt-6.2-astra`, both at xhigh reasoning. Their text is verbatim below. Neither ran a host or
carrier test.

## Review A · gpt-6.2-sol

**Verdict.** Start M0, the single-file M1 kernel, and ordinary types, knowledge and local MCP in M2. Keep bundle mutations, cross-copy automatic apply and remote writes gated. The revised design assigns ownership more clearly, but several routes still cannot prove who acted or what they changed at commit and recovery. This was a read-only design review. Host and carrier behavior remains unverified.

**Scores:** format **8.5/10** from 8, engine design **7.5/10** from 7, readiness to start **8/10** from 8.

## A. Page 29 findings

Overlapping findings from both reviewers share a row. [Page 29 reviews](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/29-codex-review.md) · [Controller decisions](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/29-review-response.md)

| Finding | Status | What remains |
|---|---|---|
| R66 bundle commit and hash | Partly resolved | Raw main bytes, directory entries and whole-folder moves are specified. Encoding, commit-time verification and custody release still need rules. |
| R66 discovery and activation | Partly resolved | Physical navigation, explicit main targets and inbound previews are specified. Ignored descendants and externally introduced mains still need rules. Folder behavior needs host evidence. |
| R72 cross-copy proposals and journal | Partly resolved | The shared journal race is resolved. One applier, fresh checks and local drafts are specified. Wire encoding, compaction, crash recovery and failover remain open. |
| R71 remote authority | Partly resolved | Shared authorization, filtering and revocation checkpoints are specified. SSH confinement and authenticated delegation remain open. |
| R69 history | Partly resolved | Pinned objects, checked restores and ancestor egress are specified. Unavailable paths and mixed attribution still have gaps. |
| R64 defaults and hints | Partly resolved | Precedence and reserved keys are specified. Null handling and the initial-status rules disagree across sections. The hint’s own hash is clarified. |
| R65 inverse names and datatypes | Partly resolved | Namespace uniqueness and verified edges are specified. Forward declaration checks, datatype grammar and vectors still need work. |
| R67 collections | Resolved in design | One `items` datatype, member constraints, duplicates, missing targets, reorder behavior and generated views are specified. |
| R63 host keys | Partly resolved | Hashing, `vp2`, diagnostics and typed exclusion are specified. Align link extraction with Appendix A and add the `_color` vector. |
| R68 mirrors and projections | Partly resolved | Canonical names, no-replace creation, saved bases and copy projections are specified. Tolaria binding, native creation and link verification remain unmeasured. |
| R70 topology and recovery | Partly resolved | Owners, bootstrap, admission and a qualification run are specified. Pass criteria and offline restore authority remain open. |
| R62 Essentials and ID alphabet | Partly resolved | The alphabet is consistent. Essentials still needs the edits below. |
| Files ↔ rows | Partly resolved | Conversion refuses inbound links by default. Approved breakage and managed bundle exclusion need enforceable rules and a round-trip fixture. |
| Adoption and milestone exits | Partly resolved | The starter and new fixtures are scheduled. The shared-graph walkthrough and explicit M5 failure gates remain outstanding. |
| Preamble link | Resolved | PKF points to Core r14. |

## B. Findings by severity

### Blockers for the affected features

- **Bundle commit and delete, Core §§4.2–4.6, §9.** A carrier can replace the source after hashing. No-replace protects the destination, and a post-rename hash misses a byte-identical replacement. Capture the source into same-volume, unreplicated custody, verify its tree and instances there, then publish no-replace. Journal each boundary and contest mismatches. Require equivalent commit-time evidence from Obsidian’s folder route or propose. Retain deleted trees under §4.4’s cleanup rules. An open descriptor can write after the plan settles. [Directory route](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r14.md:203)
- **Proposal replay and failover, PKF §§28.1–28.3, §28.8, Core §4.6 and Appendix C.** The Mac can publish a file and die before its outcome reaches peers. Reassigning the flag can let two partitioned members apply. Define canonical payloads, bind the proposal UID to the recoverable plan before publication, and checkpoint pending proposals and per-step outcomes. Distinguish retryable holds from terminal decisions. Require an explicit transfer that fences the old writer and fixes its accepted frontier. Hold uncertain effects for manual reconciliation. A mismatched carrier copy gives no ordering evidence. [Proposal operations](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.14.md:1700)
- **Remote authority, Core §§4.6, 11.3.** A carried proposal can claim the actor name of an agent with local `apply`, even though PKF treats the name as attribution. Require local acceptance until the applying member can verify a principal bound to the proposal and its own grant. Carry a nonsecret grant identifier. Bind SSH keys to server-side principals with forwarding disabled, and serialize revocation with each irreversible publication. [Remote access](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r14.md:1049)

### Should fix

- **Tree encoding and membership, PKF §§3.3, 19.1.** `é.sh` has different byte and character lengths, a POSIX name can contain invalid UTF-8, and Windows lacks the specified owner execute bit. Pin path byte lengths, separators, final LF, lowercase digest hex and platform mode handling. Hold unrepresentable or incomplete trees. Define dot-subtree treatment and hold a rename that would move an ignored descendant, reparse point or mount. A main arriving via a carrier can otherwise reclassify an existing member ID without the R55 preview. Keep that claim pending until confirmed. [Bundle format](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.14.md:1061)
- **Defaults and inverses, PKF §§13.2, 16–18, 21, Core §11.1.** With default `active` and caller `status: null`, the spec promises both preserved null and fallback to `draft`. Make §16 authoritative, limit the null exception to status, reject duplicate and undeclared defaults, and validate links from the final path. Require each inverse’s forward key to be a declared link on that contract. Define how queries handle an existing undeclared `children` field and how conflicting carrier-installed contracts stay held. Pin `set` token grammar and the `email` length unit. [Creation rules](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.14.md:918)
- **History, PKF §§32.1–32.2, Core §7.** A placeholder can make strict capture fail or yield a tree with yesterday’s bytes, depending on which rule wins. Pin present, absent and unavailable paths explicitly, verify available bytes, and label retained blobs as carry-forwards. A carrier can deliver half a rename before the pin. Describe the commit as a local observation. Split run commits only when receipt preimages and postimages chain to captured bytes, and check the exact ref update and reachable contents before pushing. [History rules](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.14.md:2092)
- **Qualification, Core §11.2.** A sleeping relay can leave the phone’s file behind while a log probe succeeds. Set pass criteria for file and feature delivery separately, including stale reporting during sleep, convergence after wake and one proposal outcome in both arrival orders. Define who sponsors an offline restore, when it stays read-only, and which applying-member receipts the node backup never captured. [Qualification run](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r14.md:1024)
- **Transitions and Tolaria, PKF §§27.2, 28.4, 30.** A converted file’s bare link can open a different note. Show the post-cutover destination, revalidate inbound references and audit any approved typed breakage. Reject bundles at managed admission. Tolaria can open a different destination even for a path-form link. Hold Tolaria-dependent writes until that form passes the host agreement check. [Conversion rule](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.14.md:1986)

**Polish.** PKF §5’s “inside” could make `_display: "see [[Topic]]"` count in one codec. Reference Appendix A’s whole-string match and add a vector. [Link extraction](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.14.md:2302)

## C. Essentials fidelity

Mostly faithful. Make the features optional and the write safeguards unconditional. Say **absent or null** for status and **fallback** for creation. Scope the H1 recommendation to library templates and allow generated filenames to differ. Limit the relation rule to typed properties and allow either verified explicit link form. Device state may also live outside the vault. [Essentials 0.14](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-essentials-0.14.md:20)

## D. Build readiness

**M0** can start on Files and existing vectors. **M1** can start with ordinary-file custody and affirmative owner evidence. **M2** can start on ordinary contracts, knowledge and local MCP. Settle defaults and inverse validation before freezing those interfaces. Before enabling bundle writes, require canonical tree vectors and crash, replacement, late-write and host fixtures. Keep M5 proposal apply gated on verified delivery and crash-safe authority transfer. [Build plan](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r14.md:1118)

## Review B · gpt-6.2-astra

**Verdict. Start M0, the single-file M1 kernel, and M2’s ordinary types, knowledge work and local MCP.** Two operations still lack the guarantees their callers need. A directory can be replaced after its tree passes verification but before the rename. A replacement applying member can receive a proposal without being able to tell whether its predecessor already applied it. Keep bundle mutations and unattended cross-copy apply gated. This was an offline, read-only design review. No host or carrier tests ran.

### A. Disposition of both Page 29 reviews

Overlapping findings from the two reviewers share a row. “Resolved” refers to the written design. [Page 29 reviews](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/29-codex-review.md) · [Controller decisions](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/29-review-response.md)

| Page 29 finding → decision | Status | What changed or remains |
|---|---|---|
| R66 bundle hashes and commits → R73 | Partly resolved | Raw main-file bytes, empty directories, entry instances and no-replace publication are specified. Encoding, source verification and custody release remain open. |
| R66 bundle discovery and activation → R73 | Partly resolved | Physical navigation, single-main bare-link refusal, member IDs and inbound holds are explicit. Ignored descendants, reverse reclassification and the generic target algorithm still need alignment. |
| R72 proposals and shared journal → R74 | Partly resolved | Node-owned journal records resolve the shared-append race. Local target checks and ID-less reselection are specified. Wire encoding, authentication, compaction and failover remain open. |
| R71 remote authority → R83 | Partly resolved | One service filters results, checks move endpoints and rechecks revocation. Forwarding, overlapping grants and the identity used for remote proposals still need rules. |
| R69 history → R75 | Partly resolved | Verified captures, checked restores and reachable-history egress checks address the main risks. Unavailable inputs and receipt attribution remain ambiguous. |
| R64 defaults and hints → R76 | Partly resolved | §16 gives precedence, reserved keys and validation. Other creation entry points still prescribe a different status. Contract-hint hashing is clarified. |
| R65 datatypes and inverses → R77 | Partly resolved | Email validation, set equality/order and inverse uniqueness are specified. Set declaration grammar, invalid forward properties and concurrent contract conflicts need cases. |
| R67 collections → R77 | Resolved | One `items: links(any)` vocabulary entry supports type constraints, duplicate diagnostics, missing targets, concurrent reorders and ordered display. |
| R63 host keys → R78 | Resolved | Preservation, structural faults, hashing, `vp2`, navigation-only links and contract reservation are explicit. |
| R68 mirrors and projections → R79 | Partly resolved | Canonical names, no-replace creation, retained generated bytes and copy projections address ownership. §27.2 still permits path-form writes before Tolaria link agreement is measured. |
| Files ↔ rows → R80 | Partly resolved | Conversion previews native links and normally refuses. Per-record exclusions conflict with type-wide storage. Managed admission still lacks the promised bundle fence. |
| R70 topology and recovery → R82 | Partly resolved | Per-route freshness, job ownership and independent restore are specified. The qualification run lacks decisive pass conditions. |
| R62 Essentials, ID alphabet and preamble link → R81 | Partly resolved | The alphabet and Core link are corrected. Guide discrepancies remain below. |
| Adoption and milestone exits → R84 | Partly resolved | M2 names the starter vault and new fixtures. M5 orders verified delivery first. The older checker and missing end-to-end acceptance evidence still matter. |

### B. Findings by severity

**Blockers for the affected features**

1. **Bundle publication violates R51.** Between Core §4.3 steps 2 and 3, another writer can replace the source folder with a byte-identical copy. No-replace protects the destination. The post-rename hash passes even though the wrong instance moved. A changed tree can likewise enter delete custody and become eligible for release. Capture into private same-volume custody, verify the captured root, entries and instances, then publish without replacement. Contest mismatches, retain late writes under §4.4, and journal recovery at both renames. Require demonstrated commit-time checks for Obsidian folder rename. Its link updater can rewrite member bytes, and its vault API cannot be assumed to move a folder into external custody. Propose unsupported moves and deletes. [Core §§4.3–4.4](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r14.md:203)

2. **The proposal protocol cannot recover an uncertain apply.** A laptop can edit the note and fail before publishing `outcome`. Its successor cannot infer non-application from a missing receipt. A disconnected former owner can also keep applying before it sees a competing flag. Define canonical proposal, outcome and role-transfer payloads, including ID-less and partial plans. Checkpoint pending proposals, terminal receipts and the owner epoch. Bind each UID to a recoverable local plan before mutation. Require acknowledged handoff or an enforceable fence on the old writer. Hold uncertain prior effects for reconciliation. Define how `held` resumes and when reviewed rebases get a new UID. [PKF §§28.1–28.2](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.14.md:1686) · [Core Appendix C](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r14.md:1173)

3. **A carried actor label can select a local apply grant.** Core §4.6 permits automatic application by actor, while PKF §14.1 says any vault writer can assert that actor. Require local acceptance or independently authenticated authority bound to the exact proposal, scope and applying member. Carry only a non-secret audit identifier. For `serve`, define overlapping scope decisions, restrict SSH forwarding as well as command execution, and specify the partial receipt when revocation interrupts a multi-step plan. [Core §4.6](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r14.md:412) · [Core §11.3](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r14.md:1049)

**Should fix**

- **Tree encoding and membership, PKF §§3.3, 19.1.** `é` exposes byte-count versus character-count ambiguity. A raw POSIX name can also contain LF or invalid UTF-8. Pin length units, decimal spelling, digest representation, line endings and final LF. Define unsupported names, special entries and hosts without reliable execute bits. Hold whole-folder operations that would move ignored descendants. Include hidden entries in the physical custody inventory even when excluded from the format hash. Test exact serialized bytes across implementations. [PKF §19.1](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.14.md:1078)
- **Activation and targeting, PKF §§4, 9, 19.1, 21.** Removing `bundle` can reactivate a member ID that now collides elsewhere. Preview both directions and hold affected actions after external contract edits pending confirmation. Apply bundle eligibility explicitly in Appendix A L5 so its unique-bare-name rule cannot authorize `[[SKILL]]`. Apply R52’s host-agreement gate to Tolaria path writes too.
- **Defaults and inverses, PKF §§13.2, 16–18, 21.** A default `active` beats `draft` under §16, yet §18 and Core’s `create` API require the first status. Point every writer to §16, make caller-null `status` the explicit fallback exception, and reject duplicate defaults. Verify and serialize default links under §9.4. Require a declared link-valued forward property. If conflicting inverse declarations arrive offline in opposite orders, diagnose both deterministically. Pin `set(...)` separators and escaping.
- **History, PKF §§32.1–32.2, Core §7.** A first-seen placeholder has neither verified bytes nor a previous blob. Record it as unavailable and absent from the history tree. Mark reused blobs with their source capture and preserve strict backup failure semantics. A person can independently recreate a run’s postimage. Require an unambiguous receipt matching target, base, result and capture interval before attributing it. Only the final tree of a split commit sequence represents the pin.
- **Transitions and qualification, PKF §§28.4, 30 and Core §11.2.** Excluding one linked file while switching its whole type to rows leaves no placement rule. Refuse the type conversion or specify mixed placement. Preserve citation IDs and report broken clickable anchors. Explicitly reject managed bundle admission. For topology qualification, verify phone bytes **before** laptop wake, distinguish direct delivery from a stale relay, and test restored read access separately from sponsored rejoin. Report laptop-local receipts outside the node backup’s coverage.

**Polish.** PKF §21 and Core §14 still point builders to a checker that rejects `email` and `set`. Label it as the earlier baseline and put the new positive and negative vectors in normative §33. [Reference checker](/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review6/library/check11.py:30)

### C. Essentials and D. readiness

**Essentials is close.** Rule 4 would turn `_display: "[[Topic]]"` into a relation. Rule 8 should say *absent or null* and defer creation precedence to §16. Rule 2 still promises heading agreement for dated or suffixed filenames. Distinguish optional features from mandatory writer checks, and qualify Rule 10’s device-state location for iCloud and Git. [Essentials](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-essentials-0.14.md:20)

**M0 and single-file M1 can start now.** M2 can start ordinary contracts, knowledge, the starter vault and local MCP. Settle the type rules before freezing its API and the custody protocol before enabling bundle writes. Make native creation, a checked agent edit and second-editor target agreement starter-vault exit tests. M5’s proposal and topology blockers need no delay to that work.

**Scores:** format **8.5/10** (was 8), engine design **7.5/10** (was 7), readiness to start M0–M2 **8/10** (unchanged).