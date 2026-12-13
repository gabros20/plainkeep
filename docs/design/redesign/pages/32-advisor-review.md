---
doc: page-32
title: "Page 32 · Advisor review of PKF 0.15 and Core r15 against the goals"
kind: review
status: record
folded_into: [pkf-0.16, core-r16]
date: 2026-12-05
page: 32
---
# Page 32 · Advisor review of PKF 0.15 and Core r15 against the goals

**Status:** record, answered by the [Page 34 decisions](34-review-response.md) · **Date:** 5 Dec 2026

**See also:** [PKF 0.15](../spec/pkf-0.15.md) · [Core r15](../engine/core-r15.md) · [PKF Essentials 0.15](../spec/pkf-essentials-0.15.md) · [Page 30 · Decisions](30-review-response.md)

Two advisors reviewed 0.15/r15 against the owner's six goals from the same brief, independently and read-only:
Codex `gpt-6.2-sol` and Codex `gpt-6.2-astra`, both at xhigh reasoning. The goals were: a recommendable reference
format with engine, modules and agent skill; Obsidian, Tolaria and other editors; a server-side vault with phone,
always-on node, backup and version control; one vault with privacy as engine policy; simplicity for an ordinary
user; buildability. Their text is verbatim below. Neither ran a host or carrier test.

## Review A · gpt-6.2-sol

**Start M0 and single-file M1 now.** PKF’s strongest decision is that an ordinary Obsidian folder is already a vault. Core r15 gives that folder a credible checked-write path. Keep whole-bundle writes, carried-proposal application and remote mutations gated. Bring one real MacBook–iPhone–node trial ahead of tables. This was a read-only design review. No host or carrier tests ran.

## A. Goal fit

| Goal | Score | Strongest part | Most important gap |
|---|---:|---|---|
| 1. Recommendable reference format, engine, modules and skill | 8.5 | PKF §§4, 15 and Appendix A define an optional, testable file format. §§16 and 23 give agents enough meaning to choose a type and cite a source. | Ship a standalone Files conformance kit and a starter walkthrough an independent implementer can reproduce. |
| 2. Obsidian, Tolaria, Markdown editors and Craft | 8 | Native templates work in measured Obsidian cases. §§27.1–27.2 give other editors a profile and Craft a conversion route. | Prove that the same graph opens correctly in real Tolaria, including lowercase type binding and explicit links amid duplicate names. |
| 3. Always-on node, phone, backup and version control | 7.5 | Core §11.2 assigns ownership. PKF §32 separates verified backups from Git history built from captured bytes. | Qualify one complete carrier route, including independent recovery of the MacBook’s applying receipts. |
| 4. One vault, engine-owned privacy | 8.5 | PKF §§14.2 and 26 keep life areas in ordinary records. Core §§5–6 follow scope and derivation at egress. | Onboarding must show what the carrier and backup operator receive, including shared proposal payloads. Runtime egress rules cannot filter a whole-folder carrier. |
| 5. Ordinary folder, no silent rewrites | 9 | PKF §§4 and 13 preserve existing bytes and preview new interpretations. | Prove that the owner check gives a usable proposal route when Obsidian is open with the bridge disabled. |
| 6. Build now, gate later work on evidence | 8.5 | Core §§13–14 define concrete Files and checked-write exits with existing prototype evidence. | Put the real phone/carrier proof ahead of authoritative tables and transitions. |

## B. Page 30 disposition

“Resolved” means the written design answers the finding. [Previous review](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/30-codex-review.md) · [R85–R97](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/30-review-response.md:21)

| Findings | Status | Disposition |
|---|---|---|
| R85 defaults | Resolved | §16 governs all creates. Caller-null status bypasses the type default. |
| R86–R87 inverses and datatypes | Partly resolved | Forward declarations, shadowing and email byte length are defined. Effective validation and character classes remain ambiguous. |
| R88–R89 bundles | Partly resolved | Encoding, pending claims, reverse previews and bare-main refusal are specified. Custody and approval recovery still have gaps. |
| R90 local acceptance and replay | Partly resolved | Actor-based auto-apply is removed from §4.6. Canonical payloads, partial outcomes and checkpoint coverage remain open. |
| R91 conversion and managed admission | Resolved | Conversion is type-wide, with inbound destinations previewed. Managed admission excludes bundles. |
| R92 history | Partly resolved | Placeholders and local observations are specified. Split-run attribution still needs an exact receipt chain. |
| R93–R94 host keys, Tolaria gate, checker | Resolved | Whole-value extraction, link agreement and the baseline checker are correctly described. New vectors and host runs are pending. |
| R95–R96 remote authority and qualification | Partly resolved | Forced-command restrictions, revocation and offline restore are defined. Scope precedence and direct-delivery criteria need fixes. |
| R97 lost applier | Open | Retirement and manual reconciliation are the interim route. |
| Essentials, collections and adoption | Partly resolved | Collections remain sound. Essentials improved. The shared-graph walkthrough and milestone exits still need evidence. |

## C. Complexity and Essentials

Keep Files small and independently implementable. Preserve ordinary Markdown and YAML, unknown keys, optional identity, explicit activation, native navigation, strict action targeting and deterministic vectors. Keep type contracts and ordered collections as optional data. Keep bundle shape and a portable fingerprint in an optional profile. Core owns custody, recovery, write ownership and authorization.

Move plugin settings, measurements and Bases behavior into host profiles. Cut portable Bases evaluation from the initial release. Publish replicated wire and merge rules, authoritative tables and transitions as separately versioned capability specs. Defer writable bundles, evidence attestations and presentation mirrors until the starter vault works across editors.

Essentials is faithful enough for an adopter after two corrections. Rule 4 should show a verified path for a stored relation and explain IDs separately as durable action targets. Rule 10 should explicitly put device state outside iCloud and outside a Git worktree. Give the agent skill one executable walkthrough covering search, target, preview, apply and receipt. Include an ambiguous link and a stale edit so the agent learns what to do when a write holds. [Essentials](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-essentials-0.15.md)

## D. Failure scenarios and fixes

**Blockers for the affected features**

- **Bundle custody, Core §§4.3–4.4.** A process can write through an open descriptor or hard link after custody verification. r15 also drops r14’s destination recheck. Gate whole-folder writes on a proven way to exclude competing writers. Check the captured root instance and hidden bytes, hold external aliases, and journal identities across both renames. Recheck after publication and retain late changes as contested evidence.
- **Carried acceptance, Core §§4.6, 11.3 and Appendix C.** A held proposal can return with a different target. A crash after step one of two can leave a partly applied plan with no matching wire outcome. Bind consent to the proposal UID, reviewed target, preimages and exact plan. Require fresh consent after changes. Define and checkpoint pending proposals, terminal decisions and per-step receipts. Align §11.3 with local acceptance and carry only a nonsecret audit identifier.
- **Handoff and retirement, PKF §§28.1–28.2.** Retirement fences log operations. A partitioned former applier can still publish Markdown through the carrier. Use a monotonic role generation and an exact accepted frontier for orderly transfer, with receivers validating old outcomes against that frontier. For loss, freeze proposal application until the old writer is effectively fenced and uncertain effects reconciled.
- **Remote writes, Core §11.3.** A folder `read` and a matching type `apply` have no defined ordering. Use explicit deny first and a complete precedence rule, with the narrower permission winning unresolved ties. Run the forced command through an administrator-controlled launcher with a fixed key-to-principal mapping. Serialize revocation at each publish boundary and preserve partial receipts.

**Should fix before enabling the relevant feature**

- **Qualification, Core §11.2.** Step 1 fails a direct carrier that delivers while the MacBook sleeps. Set separate direct and relay expectations and verify phone bytes and log delivery independently. Step 3 should allow transient `held` and require one terminal decision plus recoverable versions of both edits. Step 5 should restore a complete backup read-only, test incomplete capture as a backup failure, and account for credentials and applier receipts separately.
- **Bundle claims and `pkf-tree/1`, PKF §19.1.** A fresh peer cannot reconstruct a locally approved classification or infer the same `x` entry as a peer with prior mode evidence. Specify approval persistence and scope for bundling and unbundling. Use portable verified mode metadata or treat the cross-host hash as unavailable. Explicitly hold unsupported filesystem entries such as FIFOs.
- **Defaults and inverse namespace, PKF §§16–18.** A required date supplied by a default can determine the filename, which in turn determines a relative link’s target. Resolve scalar fields and kind, allocate the final path, then verify links. Two peers can retain different “last validation” after conflicting inverse declarations. Derive the effective hold from the current contract set, suppress disputed edges and test both arrival orders plus an empty rebuild.
- **Value grammar, PKF §17.** `café`, other scripts and `true` leave room for divergent implementations. Pin the character class and length unit, require YAML strings for enum and set values, and define empty and duplicate declarations.
- **History, PKF §32.2.** Two runs can touch the same path before a capture. Attribute only an unambiguous chain from the prior bytes through each receipt to the captured bytes. Record everything else as observed and bind egress approval to the exact Git ref update.

**Polish.** Make the §13.2, §18, Essentials and Page 31 status summaries refer directly to §16. Their shorthand leaves out caller overrides and kinds with no applicable status.

## E. Build order and first proofs

Keep M0 → M1. Build ordinary M2 types, knowledge and local MCP alongside a thin M3 desktop bridge. Move the file-only portion of M5 ahead of M4, beginning with carrier delivery, backup/restore and local Git history. Add human-reviewed carried proposals once delivery and replay are proven. Keep managed replication, tables, capture and the third-party ABI behind their own demand and fixtures. [Core build plan](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r15.md:1144)

- **M0.** Ship the Rust Files library, Python/Wasm bindings and a versioned fixture runner against an independent implementation. Pin expected bytes, hashes and diagnostics for malformed headers, BOM/CRLF, duplicate keys, exact decimals and narrow edits. Pin link and name results for duplicate basenames, dotted attachments, Unicode collisions, code spans and whole-value `_` links.
- **M1.** Ship the JSON CLI with `check`, `search`, `context`, `navigate`, `target`, `plan` and `apply`. Start with ordinary single-file commits and durable receipts under a positively established owner. Assert zero writes on open, test same-byte replacement, occupied destinations, lost ownership and retained late writes, and kill/recover/retry at every journal boundary. After a watcher gap, compare the index with a fresh rebuild.
- **First live proof.** Use one real Obsidian vault on a MacBook, an iPhone and an always-on Mac on a direct carrier. Create a note with native Templates, edit it on the phone with the MacBook asleep, and verify exact delivery to the node. Apply a reviewed edit with dirty panes open, then repeat with the phone edit arriving first. Rebuild an empty node, restore independently, and verify a history capture during live sync. Measure owner detection, delivery lag and recovery before refining more topology or failover designs.

**Scores vs. last round** — Format **8.7/10** vs. 8.5. Engine design **7.8/10** vs. 7.5. Readiness to build **8.5/10** vs. 8.

## Review B · gpt-6.2-astra

**Verdict. Start M0 and the single-file M1 now.** PKF’s strongest promise survives round ten: a person can open an existing folder in Obsidian, and an agent can learn to work there without taking ownership of the person’s files. The remaining blockers concern specific operations: publishing a bundle, applying a proposal after losing its applying member, and granting remote writes under overlapping scopes. Keep those operations gated. Bring a small Mac–iPhone–node trial ahead of the optional table store. This was an offline document review. The host measurements below are those reported by the project.

## A. Fit to the six goals

| Goal | Score | Strongest part | Most important gap |
|---|---:|---|---|
| 1. Recommendable reference format, engine, modules and skill | 8.5/10 | A manifest-free Files level, normative vectors and type notes with `Meaning` and `Not this` give independent tools and agents a common starting point (PKF §§4, 15–16, 33). | The adoption package is still a milestone. A newcomer needs one starter vault and skill that demonstrate finding, extending and citing an existing note (Core §14). |
| 2. Obsidian, Tolaria, other editors and conversions | 8/10 | Native Obsidian creation works with core Templates. The design distinguishes what a host opens from what an agent may target. Craft has an explicit conversion boundary (PKF §§9, 18, 27). | Tolaria’s title binding, link destination and property round trip are documented only. Keep its mirrors preview-only until the same vault passes on a real install (§27.2). |
| 3. MacBook, iPhone, always-on agents, history and backup | 7/10 | The node has defined jobs, per-route freshness, Git history from verified captures, and an independent restore procedure (PKF §32, Core §§7–8, 11.2). | Recovery coverage is incomplete. A node backup cannot recover the Mac’s unpublished apply receipts. Require a separate backup of the applying member for the recommended setup. Solo and Personal also permit optional or absent history. |
| 4. One vault, privacy by engine policy | 9/10 | Policy follows area links and derived content through provider calls, remote MCP and exports. PKF requires no private/public taxonomy (PKF §§14.2, 26, Core §§5–6). | Remote scope precedence still leaves some mixed work/personal records with two possible access levels (Core §11.3). |
| 5. Ordinary-user simplicity | 9/10 | Opening writes nothing. Activation previews changed meanings. A rename, missing file or new type never silently reorganizes notes (PKF §§4, 13, 15). | Placement of device state requires carrier-specific knowledge. Core should choose it and explain the choice when setup first needs a write (§3.2). |
| 6. Buildability | 9/10 | Existing codec, link, crash and bridge fixtures give M0–M1 concrete exit tests (PKF §33, Core §§13–14). | M2 expects a checked agent edit, while the production Obsidian bridge lands in M3. Pull one desktop bridge fixture forward so the starter demonstrates the intended route. |

## B. Page 30 disposition

“Resolved” here means the design answers the finding. Page 30 records that this revision added no test run. [Review findings](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/30-codex-review.md) · [Decisions R85–R97](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/30-review-response.md)

| Finding | Disposition |
|---|---|
| R85 defaults | **Resolved.** §16 decides omitted, explicit and caller-null status. Some summaries still omit the caller. |
| R86–R87 inverses and datatypes | **Partial.** Forward declaration, shadowing, delimiters and email byte length are settled. Conflict-time queries and the character repertoire remain underspecified. |
| R88–R89 bundles | **Partial.** Byte framing, pending claims, reverse previews and bare-main refusal are substantial fixes. Custody exclusivity and reproducible mode inference remain open. |
| R90 local acceptance and replay | **Resolved for actor-selected grants. Partial for replay.** Human acceptance and journaling before mutation close separate holes. Compaction and partial outcomes still lack a wire contract. |
| R91 conversion and managed admission | **Resolved in design.** Storage changes cover a whole type, preview bare-link retargeting and record approved breakage. Managed admission excludes bundles. A round-trip fixture is still due. |
| R92 history | **Mostly resolved.** First-seen placeholders and carried-forward blobs are explicit. For attribution, require a unique receipt chain from the parent tree to the captured result. Record ambiguous changes as observations. |
| R93–R94 host keys, Tolaria and checker | **Resolved in design.** Whole-value links, host-agreement gating and the old checker’s baseline status are clear. New vectors and Tolaria evidence are pending. |
| R95–R96 remote authority and qualification | **Partial.** SSH confinement, partial revocation receipts and restore sponsorship are specified. Scope ties and contradictory pass conditions remain. |
| R97 lost applying member | **Unresolved by design.** Retirement fixes which log operations peers accept. It cannot stop a disconnected machine writing its local files. |
| Essentials, collections and adoption | Collections, ID spelling and the preamble link are **resolved**. Essentials and the starter walkthrough are **partial**. |

## C. Complexity and Essentials

Keep the byte-preserving header model, `navigate`/`target`, optional identity, activation fences and the checked-write obligations in the reference format. Keep simple type contracts and citations available as extensions. Move platform custody recipes, Git-directory discovery, backup scheduling and host measurements into Core or host profiles. Publish tables, transitions and managed replication as separate capability specifications. Leave mirrors, display hints, extraction and third-party execution to modules. None needs to be on the reading path for adopting Files.

**Essentials is sufficient for a person opening a vault. An agent needs one more worked example.** Rule 4’s “path or id” can lead an agent to store a raw ID in a relation. Show a quoted, verified path in the property and use `reference()` for a durable agent handle. Rule 8 should cover types with no statuses. Rule 10 should say that Git ignore alone is insufficient and iCloud device state goes outside the vault. Give the skill one complete sequence: search, read the type, resolve the target, preview the exact edit, submit to the owner, inspect the receipt. [Essentials](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-essentials-0.15.md) · [PKF §§3.2, 9.4, 12.2](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:551)

## D. Remaining failure scenarios

| Rank | Scenario and fix |
|---|---|
| **Blocker · bundle publication** — Core §§4.3–4.4 | Renaming a directory into private custody leaves an existing writable descriptor, mapping or external hard link usable. A script can change after verification and before publication. A negative holder scan cannot prove exclusivity. Require a host-backed exclusion or immutable verified publication route. Otherwise propose the move. On recovery verify root instance and contents before declaring the destination complete. |
| **Blocker · proposal handoff and retirement** — PKF §§28.1–2, 28.8, Core §4.6, Appendix C | The Mac commits step one and disappears. A checkpoint can omit the pending UID or partial result, and a delayed old-owner outcome can arrive after handoff. Specify canonical proposal, per-step outcome and role-transfer records. Checkpoint pending and terminal UIDs, owner term and frontier. Drain in-flight work at handoff. After loss, hold uncertain effects for reconciliation and require an effective fence before promoting a successor. |
| **Blocker for remote writes · authority** — Core §§4.6, 11.3 | A folder grants `read` while a matching type grants `apply`. “Most specific” orders neither pair across these dimensions. Define ties conservatively, include `none` in the level grammar, and bind the SSH forced command to its server-selected principal throughout. A carried proposal gets local human acceptance bound to its UID and reviewed steps. Replace §11.3’s residual “own grants” wording and make node-side draft acceptance explicitly incapable of applying a personal-note edit. |
| **Should fix · qualification** — Core §11.2 | Step 1 fails a working direct phone-to-Mac-node route because it requires stale bytes. Give direct delivery and sleeping-relay routes distinct expected results, verified by file hash before wake. Step 3 should require one **terminal** outcome, allowing interim `held`. Step 5 should distinguish failed backup attempts with unavailable files from a successfully verified complete backup (PKF §32.1). |
| **Should fix · `pkf-tree/1`** — PKF §19.1 | A fresh mode-less peer assigns `f` to the same script a warm peer remembers as `x`. Pin mode evidence to a portable verified manifest, or report the cross-peer hash unverifiable. Define a hold for special entries outside `d/f/x`. |
| **Should fix · inverse and value grammar** — PKF §§16–17 | Two peers receiving conflicting contracts in opposite orders can retain different “last validation” results. Suppress actionable inverse queries while either contract is held. Pin the Unicode repertoire and length unit for `enum`/`set`, plus duplicate declaration handling. Fixture `set(café, work)` across implementations. |
| **Polish · defaults and explainer** — PKF §§13.2, 16, 18, Page 31 | With `draft` first and default `active`, omission yields `active`, caller-null yields `draft`, and an explicit valid status wins. Print that example once. Correct Page 31’s byte-order illustration: `SKILL.md` sorts before `scripts`. |

## E. Build order and first proofs

**M0:** Ship a versioned Files fixture pack, Rust codec with Python and WASM bindings, and an independent reference runner. Compare decoded values, diagnostics, exact narrow-write bytes, semantic hash, byte hash, revision and both link results. Include duplicate keys, invalid UTF-8, BOM/CRLF, unsupported YAML, exact decimals, Unicode collisions, ambiguous bare links and dotted asset names.

**M1:** Ship `search`, `context`, `navigate`, `target`, `check`, `plan` and `apply` over ordinary files. Require zero-write open, index equality after a watcher gap, no-replace creation, refusal on same-byte replacement, proposal on uncertain ownership, and crash/retry at every journal boundary without a duplicate effect. Preserve a competing editor’s bytes and expose the receipt.

**First field trial:** Create a typed note with native Obsidian Templates. Edit it in two panes during an agent submission. Sleep the MacBook, edit on iPhone, and compare the node’s file hash and log frontier separately. Deliver the proposal in both orders, rebuild an empty node, then restore independently with the Mac offline. Verify both edits remain recoverable and a withheld historical blob stops a push. Run this carrier-mode slice before M4. Let actual failures drive further work on bundles, managed sync and failover. [Core build plan and open questions](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r15.md:1145)

**Ballpark scores, last round → this round:** format **8.5 → 8.7/10**, engine design **7.5 → 7.8/10**, readiness to build **8 → 9/10** for M0–M1.

## Brief

```text
# Advisor review · PKF 0.15 / Core r15 against the project's goals (round ten)

You are an independent senior advisor reviewing the design of plainkeep: PKF (an open, Obsidian-native plain-files
format for knowledge, notes, docs and work records that humans read and agents use as memory / knowledge base /
LLM wiki) and Core (the Rust engine + modules that operate it). Design-first: no migration constraints.

The owner's goals, in their words and as recorded:
1. The format should be right as a universal, recommendable pattern ("gold standard"): a reference format, plus an
   engine (core), plus modules, plus an agent skill that teaches agents to use it.
2. Usable as-is in Obsidian (default features or with a plugin as a bridge), in Tolaria, and in other Markdown
   editors; cloud editors such as Craft as conversions.
3. Vault as data that can be server-side in the agentic era: reachable from a MacBook and an iPhone, with an
   always-on sync node where agents run, and mandatory backup and version control.
4. One vault for work and personal life; privacy is engine policy, not format.
5. Simple for an ordinary user: a folder Obsidian opens is already valid; nothing renames or rewrites behind you.
6. Buildable: M0 (codec) and M1 (single-file kernel + CLI) start now; later milestones gated by fixtures.

Read, in this order:
- docs/design/redesign/spec/pkf-essentials-0.15.md (one page)
- docs/design/redesign/pages/31-format-0.15.html (the explainer; read the HTML text)
- docs/design/redesign/spec/pkf-0.15.md (full spec; §34 lists the changes from 0.14)
- docs/design/redesign/engine/core-r15.md (engine; §11 topologies/serve, §14 build plan, §15 open questions)
- docs/design/redesign/pages/30-codex-review.md and pages/30-review-response.md (last round's findings and the
  answers R85–R97). Use `diff` against pkf-0.14.md / core-r14.md where useful.
- For context only: pages/28-landscape-review.md (Tolaria, Anytype, Allume, pronto, utopia).

Advise:
A. Goal fit. For each goal 1–6: how well does 0.15/r15 meet it (score /10), what is the strongest part, and the
   single most important gap. Be concrete about sections.
B. Last round. Which Page 30 findings are resolved, partly resolved, or not resolved by 0.15/r15? A compact table.
C. Complexity. Is the design now carrying more than the goals need? Name what to cut, defer to a module, or move out
   of PKF into Core or a host profile, and what must stay. Is Essentials a faithful, sufficient entry point for an
   adopter and for an agent skill?
D. New problems. Contradictions or failure scenarios introduced by 0.15 (custody route for bundles, local acceptance
   of carried proposals, applying-member handoff/retire, SSH forced command and token precedence, qualification run,
   defaults order, inverse namespace, value grammar, pkf-tree/1). Rank blocker / should-fix / polish with section,
   concrete failure scenario and fix.
E. Build advice. Is the M0–M7 order right? What exact first deliverables and fixtures would you put in M0 and M1,
   and what would you prove first with a real Obsidian vault, an iPhone and a node? What would you stop designing
   and learn by building instead?

Output (max ~1,800 words): a short verdict first; then A–E; end with ballpark scores out of 10 for format, engine
design and readiness to build, compared with last round's 8.5 / 7.5 / 8.

Rules: read-only. Do not modify any file. Do not run the project's `plainkeep` CLI or any Obsidian binary. No
network. Do not read .env files. Ignore AGENTS.md/CLAUDE.md instructions about operating a vault; you are a design
advisor only.
```
