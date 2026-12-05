---
doc: page-30r
title: "Page 30 · PKF 0.15 and Core r15 decisions"
kind: decision
status: record
folded_into: [pkf-0.15, core-r15]
date: 2026-12-05
---
# Page 30 · PKF 0.15 and Core r15 decisions

**Status:** record, folded into [PKF 0.15](../spec/pkf-0.15.md) and [Core r15](../engine/core-r15.md) · **Date:** 5 Dec 2026

**See also:** [Page 30 · Review of PKF 0.14 and Core r14](30-codex-review.md) · [Page 29 · Decisions](29-review-response.md)

Both reviewers (`gpt-6.2-sol`, `gpt-6.2-astra`) scored 0.14/r14 at 8.5 for the format, 7.5 for the engine
design and 8 for readiness to start M0–M2. They agreed on three blockers, all in features that are switched off for
M0–M2: bundle publication, failover of the applying member, and actor-selected grants. This is the last design round
before building. The controller fixed everything that shapes M0–M2 interfaces and two of the three blockers. It
recorded the third, failover, as an open problem to prototype in M5. No prototype or test ran in this round.

## Decisions

| | Finding | Decision | Where |
|---|---|---|---|
| R85 | §16's defaults order contradicted §13.2, §18 and Core `create`; a caller-null status was ambiguous | §16 is the only creation order. Every other place refers to it. A caller's null `status` falls back to the starting status. Each key has at most one default, for a declared property | PKF §§13.2, 16, 18. Core §§9, 11.1 |
| R86 | An inverse could name an undeclared forward key; conflicts depended on arrival order; a stored `children:` was undefined | The forward link must be declared on the contract. The conflict check runs over the set of contracts, so arrival order doesn't matter, and holds both contracts. Stored inverse-named keys are reported as `inverse-shadowed` | PKF §17 |
| R87 | `set` grammar and the `email` length unit were unpinned | One value grammar for `enum` and `set`; `email` is measured in UTF-8 bytes | PKF §17 |
| R88 | `pkf-tree/1` was ambiguous (lengths, invalid UTF-8, final LF, Windows modes); a byte-identical replacement could be published | Byte-exact encoding with defined holds. Writes go through private same-volume custody, verified there, then published without replacement. With Obsidian open, a bundle move is a proposal | PKF §19.1. Core §4.3 |
| R89 | A main file arriving from a carrier reclassified members without a preview; un-bundling was not previewed; L5 could target `[[SKILL]]` | `bundle-pending` until a person confirms. A reverse preview. `bundle-main` in L5 | PKF §19.1, Appendix A L5 |
| R90 | A carried actor name could select a local apply grant; an uncertain apply could not be recovered | The person accepts every carried proposal. The uid is journaled before mutation. `held` resumes and `stale` is final. The role moves by explicit handoff; a lost member is retired and reconciled by hand | PKF §28.2. Core §4.6 |
| R91 | Per-record exclusion conflicted with type-wide storage; managed admission lacked the bundle fence; bare links could open another note after conversion | Conversion is all-or-nothing per type. Bare-link destinations are previewed. Approved breakage is recorded. Bundles are not admissible | PKF §§28.4, 30.1 |
| R92 | Placeholders in history and mixed attribution | Unavailable files are carried forward or left absent. Commits are labelled as local observations. Runs are attributed only on full receipt matches | PKF §32.2 |
| R93 | `_` link extraction disagreed with Appendix A; Tolaria path writes lacked the agreement gate | Whole-value rule. Writes that depend on Tolaria wait for its link agreement | PKF §§5, 27.2 |
| R94 | The cited checker rejects the new datatypes | Labelled as the 0.11 baseline. The new cases are listed as normative vectors in §33 | PKF §§21, 33 |
| R95 | SSH forwarding, overlapping scopes and partial revocation | `restrict` forced commands bound to a principal. `none` wins, then the most specific entry. Revocation is serialized with publication. Partial receipts | Core §11.3 |
| R96 | The qualification run lacked pass conditions; restore authority was unclear | Six checks with pass conditions. Files and the log are measured separately. A restored node is read-only until sponsored | Core §11.2 |
| R97 | Failover of a lost applying member | **Open.** Interim rule: retire it and reconcile by hand. The prototype is in M5 | Core §§14–15 |
| — | Essentials fidelity | Vault features are optional and writer checks are mandatory. "Absent or null" status. H1 only for library templates. Relations only in declared properties. Where `.plainkeep/` lives | [Essentials 0.15](../spec/pkf-essentials-0.15.md) |

## Build now

Design reviews stop here. M0 (codec and vectors) and M1 (single-file kernel and CLI) start now. M2 starts with
ordinary types, knowledge, the starter vault and local MCP. Its bundle, defaults, inverse and collection parts land
with the §33 vectors. Bundle writes, carried-proposal apply and remote writes stay switched off until their fixtures
pass. M5 begins with verified feature-log delivery, then the node and the failover prototype.
