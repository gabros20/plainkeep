---
doc: page-41
title: "Page 41 · Design dialogue with Astra on PKF 0.18: review, challenges and the converged 0.19 plan"
kind: review
status: record
date: 2026-12-13
page: 41
---
# Page 41 · Design dialogue with Astra on PKF 0.18: review, challenges and the converged 0.19 plan

**Status:** record; converged, zero open design disagreements; awaiting the owner's approval to start PKF 0.19 · **Date:** 13 Dec 2026

**See also:** [PKF 0.18](../spec/pkf-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Design proposal](39-design-proposal.md) · [Page 39 · Decisions R158–R242](39-review-response.md) · [Page 40 · Format 0.18](40-format-0.18.html)

Round fourteen. The owner asked Codex Astra (`gpt-6.3-astra`, xhigh, read-only, the same session as round 13:
`01a26c8b-a616-7b63-aba1-e0c15aaafdb7`) to review PKF 0.18 / Core r18 at commit 61a8d51, which was built from
Astra's own round-13 proposal. The owner then asked that Astra be primed on the whole history with their
crystallized vision as the north star, and that Claude challenge Astra rather than accept its design, as a dialogue
until both agree. Five turns follow, verbatim: each Claude brief, then Astra's answer.

**Outcome.** Converged on the architecture: three publications (PKF Format, PKF Interoperability Protocols,
Plainkeep Core); a ladder of small independently claimable format claims with a dependency lint; qualified
capabilities replacing profile kinds; one carrier owning the bytes by default; Python and TypeScript clients as
first-class; contracts grown from real consumers; a proof-driven 0.19 cut after three demonstrated capabilities
(independent format implementation, reversible local database storage, semantic interoperability through ordinary
clients). Three permanent release gates: another developer can implement the format; an owner can recover their
information without Plainkeep; another application can use it meaningfully without private integration work.

In turn 4 Claude accepted Astra's position on the last five points (eight claims, per-binding null policy, persistent
contract ids with `0.x` versions, fixture-first spec changes, evidence-only conflict copies). Astra confirmed
**zero open design disagreements** and wrote the 0.19 proof charter: gates G1–G3, charter items P01–P08 (the whole
release), and later qualification tests Q1–Q7.

In turn 5 the owner asked whether one vault can serve many personal apps (a multimodal collection viewer with
semantic search, their own Obsidian-like editor, home IoT history, Apple Watch health data, a dashboard of
sub-views, iPhone sync, and apps vibe-coded by agents with the engine owning validation). Astra: yes, this is the
product the architecture should enable — "one logical vault, one interoperable data model, multiple physical
representations, many independent applications" — but not ready yet. Agreed additions: P09 (an agent builds a
personal app from the generated client and a skill) joins 0.19 under P06; an optional local vault service and
reactive queries; an append-oriented dataset profile (`dataset-append/1`, immutable segments); a native iOS client
with selective hydration; HealthKit as a separate trust boundary (App Review §5.1.3 forbids health data in iCloud);
the Plainkeep Workspace app shell; generated SDKs plus an agent skill. Later tests Q8–Q12. Zero open disagreements.

## Turn 1 · Claude → Astra: review request

### Round 14 request from the owner: review PKF 0.18 / Core r18 — built from YOUR design

**Please keep this in mind throughout:** everything you are about to read was built from *your* input in this
same session. Your round-13 review of 0.17 (Page 39, `pages/39-advisor-review.md`, Review B) and your design
proposal (`pages/39-design-proposal.md`) were adopted by the owner in full — they said "Lets follow what astra
suggests" — and Claude (the controller) wrote PKF 0.18 and Core r18 from them, with eleven writers working in
parallel. The decisions that turned your proposal into the spec are R158–R242 in `pages/39-review-response.md`.
So this review is: **did 0.18 faithfully realise what you designed, where did it drift, what did the writing
reveal that your proposal got wrong or left open, and what should 0.19 change?** Your earlier reasoning in this
session is the baseline — hold the documents to it.

The owner's request now, verbatim: "commit all and send it to astra for review". Their goal is unchanged from the
long quote in your previous turn (one universal format + core + modules, every level A0–A5, lossless file ⇄ database
moves, modules others can write, fork and upstream).

#### What to read (all under `docs/design/redesign/`, committed as 61a8d51)

1. `README.md` → "Start here" and the 0.18 reading order.
2. `spec/pkf-essentials-0.18.md`, then the suite `spec/pkf-0.18.md`.
3. The fifteen parts `spec/pkf-0.18-<part>.md`: files, records, types, contracts, query, operations, inventory,
   storage, transfer, store-sql, replication, collaboration, hosts, conventions, conformance (§7.4 is a generated
   diagnostics registry: 395 PKF codes + 52 engine codes, one owner each).
4. `engine/core-r18.md` and its companions `engine/{module-sdk,runtime,application-api,policy,storage-adapters,live,replica,deployments}-1.md`.
5. `products/` (eight worked designs on the public surfaces).
6. `pages/39-review-response.md` (R158–R242) and `pages/40-format-0.18.html` (explainer).

Large set — prioritise by your own proposal's priorities; skim what you judge low-risk, and say what you skimmed.

#### Where the controller ruled on something your proposal left open or that writers disagreed on

Check these specifically; overrule any you think are wrong:

- Hosts are profiles of claims (`host:obsidian@1.12`), not claims. Operations owns no claim; `operations:level-1/2`
  are profiles. A records-write touching several entries needs level 2; plain `records-write` does not.
- `live-client` requires only `records-read`; `live-authority` requires `records-write` + `operations:level-2`.
- A live step inside an **atomic** plan or batch is refused (`live-plan-refused`); in a non-atomic plan, dependent
  steps wait for the live step's publication and independent steps proceed.
- Context manifests carry a `withheld` boolean, never a count of withheld items (Application API §5 owns the wire
  format; Policy decides whether the flag may be shown).
- Records §4.8 owns the derivation key `pkf-derivation/1` (domain `vault:<vault id>`).
- Replication: if the local anchor has fallen out of retained history, ancestry is unknown (`base-expired`) and the
  incoming version becomes a proposal — no "compare against every retained state" fallback.
- Only `org.plainkeep.contract.bookmark@1.0.0` and `.task@1.0.0` are defined; person, memory, daily-note and contact
  reuse mdbase contracts; every other contract is a candidate. Packs renamed `library-*` → `pack-*`.
- Store-SQL: dataset rows have **no** `pkf_v1_*` view in 0.18 (§5.4) — deferred to 0.19.
- Transfer: a `host-held` package carries executable host state (`.obsidian/plugins/**`, `.github/workflows/**`)
  verified but held out of a folder destination until approved under Policy §5.
- Code renames: `publication-held` (was flush-held), `live-change-rejected` (was admission-rejected),
  `replica-overlap` (carrier-overlap retired), `move-uncertain`, `approval-stale`; Operations gained `rename_key`.

#### What actually ran vs staged

Ran: Store-SQL DDL, 200 checks / 0 failures (100 SQLite 3.53.1, 100 PostgreSQL 17.11); Query fixes, 300 random
vaults × 6 orderings on SQLite 3.42.0 (PostgreSQL not run for Query); the WIT interfaces + an image-palette module
in wasmtime (deny without grants, one result + one proposal with them, fuel cap honoured exactly); mdbase contract
digest reproduction; JSON schemas against good/bad examples; Files hash matrix; cross-reference check. **Not run:**
anything live (recommended first experiment: Rust `automerge` 0.12 server + Automerge 3.5 clients), replicas,
deployments, node qualification.

#### Known open points

- The "fence the smallest safe scope" rule is cited as R237, but neither R237 nor R238 states it outright.
- Candidate contracts (asset, page, source, …) are unversioned; Module SDK's walkthrough uses `asset@1` as if published.
- Dataset relational projection deferred to 0.19.

#### What to return

1. **Fidelity to your proposal:** a table — proposal item → where 0.18 realises it → faithful / drifted / missing.
2. **Defects:** concrete errors, contradictions between parts, unsafe or ambiguous rules — each with file + section,
   severity (blocker / major / minor), and the fix. Especially the file ⇄ database interop path (copy, move, take
   out, restore, outside edits) and the module / fork / upstream story.
3. **Overrules:** any controller ruling above you disagree with, and what to do instead.
4. **0.19 agenda:** what to change, add or cut next, ranked, and what to test first to retire the most risk.
5. A one-paragraph verdict: is this the foundation the owner asked for, and what is the single biggest remaining risk?

Read-only: do not edit files, and do not run the `plainkeep` CLI (the repo's AGENTS.md is for operating a vault,
not for this review). Reading files and running read-only shell commands is fine.

## Turn 1 · Astra: review of PKF 0.18 and Core r18

### PKF 0.18 / Core r18 — Round 14 review

**Keep the architecture. Make 0.19 a correctness and implementation-contract release.** The redesign has substantially realised my proposal. The main remaining problems are at the boundaries between independently written parts, especially where a conceptual guarantee becomes a database transaction, a recovery decision or a module interface.

I would authorise implementation of M0 now. I would require several changes before treating the M1 storage contract as frozen.

**Review basis.** I reviewed commit `61a8d51`, against `pages/39-advisor-review.md` Review B, `pages/39-design-proposal.md` and decisions R158–R242. I examined the storage, transfer, replication, live, authority and module interfaces most closely. I skimmed the lower-risk portions of the Files appendices, individual type definitions, query compiler implementations, host matrices, product narratives, deployment runbooks, historical change logs and HTML explainer. I checked the diagnostic registry's counts and uniqueness.

I also ran additional in-memory experiments against the published DDL using SQLite 3.54.0 with foreign keys enabled. I did not rerun the controller's PostgreSQL, Query or Wasmtime suites, or run the staged multiplayer, replica or deployment experiments. No repository files were changed.

References below are relative to `docs/design/redesign/`. **Files**, **Records**, **Storage**, etc. mean `spec/pkf-0.18-<part>.md`. **Core** means `engine/core-r18.md`. Engine companion names refer to `engine/<name>-1.md`.

---

### 1. Fidelity to the proposal

| Round-13 recommendation | Where 0.18 realises it | Assessment |
|---|---|---|
| Four independently useful products, eight invariants | Essentials, Suite §§1–3, R164 | **Faithful** |
| A0–A5 as reference configurations with independently claimed capabilities | Suite §3, Conformance §2, Core §§1,14 | **Faithful** |
| Physical inventory, semantic records and application-specific interpretations separated | Inventory §2, Records §§2–3 | **Faithful** |
| One record model with document, asset, bundle and dataset representations | Records §§3,5–7 | **Faithful** |
| Bare Markdown remains usable without activation or generated metadata | Files §§3–5, Records §§2,4 | **Faithful** |
| Materialise asset metadata only when useful | Records §5, `products/design-collection.md` | **Faithful** |
| Dense datasets as a separate representation, read-only first | Records §7, R160 | **Faithful** |
| Locally owned types, shared contracts, reversible mappings | Types §§3–9, Contracts §§2–6 | **Faithful** |
| Reuse mdbase contracts and test digest interoperability | Contracts §9, Conventions §1.5 | **Faithful** |
| Passive, versioned packs with explicit installation and upgrade semantics | Contracts §§7–8 | **Faithful** |
| Portable identity decisions, tombstones and proposals | Records §11 | **Faithful**, with a scope error in the event-file rule |
| Native skill folders, catalog records, trusted host projections | Records §6, Hosts §6, Policy §5, Pronto | **Faithful** conceptually |
| Exact inventory, original path spellings, executable modes and separate host/root manifests | Inventory §§2–6 | **Faithful** |
| Byte-exact database content, deterministic placement, rebuildable indexes | Storage §§2–3,7, Store-SQL | **Faithful** |
| Independent physical access, stable read views, exclusive SQL publication and checked online submissions | Storage §§8–10, Store-SQL §§4–5 | **Faithful** in structure, incomplete in enforcement |
| Copy first, move later, separate recovery products | Transfer §§2–7, Core §§13,18 | **Drifted** at the executable state-machine level |
| Full-byte snapshot verification, generation-qualified restores, safe collection | Storage §6, Transfer §§5–7 | **Drifted** in failure handling |
| Proven ancestry for ordinary file reconciliation | Replication §§3–4, Replica §§3–4 | **Drifted** materially |
| Optional durable Automerge workspace, published bytes as portable authority | Collaboration §§2,7–12, Live §§2–6 | **Faithful** architecturally |
| No atomic plans containing visible live mutations | Operations §7, Collaboration §6.6 | **Faithful** |
| Small kernel with deterministic projections, scoped authority and durable outcomes | Core §§4–9 | **Faithful** |
| Versioned operation catalog and public extension path | Operations §8, Application API §§2,6, Conformance §8 | **Faithful** in design, inconsistent examples |
| Capability-based Wasm modules with typed dependencies | Module SDK §§2–6 | **Drifted** where actual interfaces must express the semantic model |
| Stable effect IDs across retries and lease changes | Runtime §3 | **Faithful** |
| Reusable, provenance-bearing computations | Records §4.8, Runtime §§4–5 | **Drifted** in the dependency model |
| Sharing closures, field restrictions, separate executable trust | Policy §§3–7 | **Faithful** in design |
| Public governance, independent conformance, two consumers before standardisation | Conformance §§3–8 | **Faithful** |
| Pronto and gallery as proof products | Core §18, `products/` | **Faithful**, with dependencies missing from the milestone order |
| Heterogeneous benchmark vault and staged build order | Core §§18.1–18.4 | **Faithful** |

##### What the writing revealed about my own proposal

Three recommendations need refinement from me.

1. **“Any committed revision” was too strong.** Retention deliberately thins history. The sustainable portability guarantee covers the current head and every retained or pinned revision, with explicit disclosure of history gaps.
2. **I insufficiently specified how a file replica proves ancestry.** A bounded history is useful evidence. It cannot establish the base of an arbitrary editor buffer. My earlier rule about checked one-sided propagation needed this qualification.
3. **I treated the existence of capability interfaces and derivation keys as more of a solution than it is.** An interoperable module needs a real binding-aware access path. A reusable computation needs evidence of everything that influenced it. Both require additional protocol design.

These are requirements to correct in the proposal itself, wherever 0.18 inherited them.

---

### 2. Defects

Severity meanings for this review:

- **Blocker** — the applicable guarantee cannot be made safely, or the prescribed procedure cannot complete.
- **Major** — substantial interoperability, correctness or authority failure.
- **Minor** — ambiguity or editorial inconsistency with a comparatively local fix.

#### 2.1 Additional SQL evidence

The controller's 200 passing checks are valuable. They cover considerably more than 0.17 did. They still leave some important state combinations untested.

I extracted Appendix S, used its SQLite byte-type substitution, enabled foreign keys and exercised minimal examples using synthetic inventory and revision values.

| Additional experiment | Required behaviour | Observed |
|---|---|---|
| Stage a transfer whose origin is `capture:<64 hex>` | Accepted folder import | **CHECK failure** |
| Apply T3 and T5, then start a second move with T1 | Destination becomes a movable source | **Zero rows updated** |
| Insert a new revision's root rows in §4.3's prescribed order | Transaction proceeds | **Foreign-key failure** |
| Insert `absent/child` with `parent='absent'`, `parent_kind=NULL` | Rejected | **Accepted** |
| Declare a four-byte blob with two two-byte chunks, supply one three-byte chunk numbered 5 | Rejected or incomplete | **Accepted** |
| Insert a manifest whose base is itself and depth is 1 | Rejected | **Accepted** |
| Replay the §4.8 receipt upsert with the same hash, changing `applied` to `refused` | Return original terminal outcome | **Outcome overwritten** |
| Give the index the head's generation and sequence but a different tree | Stale or invalid | **`current`** |
| Add a profile-incompatible location to `store_locations` | Rejected under the stated database invariant | **Accepted** |

These experiments establish what the schema and published statements permit. They do not establish that a future Core implementation would perform every malformed write. Several findings directly contradict Store-SQL §3.1's assertion that the database itself enforces the invariant.

#### 2.2 File ⇄ database, transfer and recovery

##### B1 — Folder capture cannot be represented in the database

**Blocker.** Transfer §2.7:210–218, Storage §2.2:122, Store-SQL App. S:772,843.

The source of a folder import is `capture:<manifest hash>`. Both `store_authority.source_revision` and `store_revisions.origin_revision` accept only `rev:` references.

The first ordinary A0 → database import therefore fails the published schema.

**Fix.** Introduce a discriminated `OriginRef` shared by Inventory, Storage, Transfer and the adapters.

```text
OriginRef =
    StoreRevision(store_id, generation, sequence)
  | FolderCapture(capture_digest)
```

Define the capture digest over a canonical descriptor containing the vault tree, host tree, root trees, capture consistency and relevant mode evidence. A vault tree alone cannot distinguish captures with different overlays.

Keep `parent_revision` restricted to actual revisions.

##### B2 — A transfer destination cannot subsequently become a source

**Blocker.** Store-SQL §§4.5–4.6:330–401, App. S:781–789; Transfer §§2.7,3.2–3.3.

Successful T5 leaves the singleton authority record with `transfer_id`, role `destination` and outcome `active`. T1 requires `transfer_id IS NULL`.

A → B succeeds. B → C and B → A cannot start. I reproduced this.

There are related omissions:

- The ordinary read-only copy starts `frozen`, with no legal transition for its later deliberate fork.
- The copy's first writer term is specified as 1, whereas T5 increments it.
- A failed T4 due to a changed head requires re-staging, but no transition resets a verified destination to a different source revision.
- T5's SQL does not bind the presented freeze evidence or expected verified digest.
- The crash table places T3 before approval, contrary to §3.3.

**Fix.** Rewrite transfer persistence into two structures.

```text
CurrentAuthority
    store, generation, term, state, current_transfer?

TransferRecord
    transfer_id, kind, source, destination, pinned_origin
    selection_digest, verified_digest, approval_digest
    freeze_evidence, outcome, activated_revision
```

Keep terminal transfer records durable and immutable. Successful activation clears the *current* transfer association. A T5 retry consults its historical record, even after the store has moved again.

Give copy, fork and move distinct operations. A sealed copy is a legitimate state in its own right. Never represent it as a cancelled or incomplete move.

##### B3 — The PostgreSQL freeze can observe the wrong head

**Blocker.** Store-SQL §4:208–213, §4.3:247–255, §4.5:340–345.

T4 updates the authority row and checks `store_head` and `store_path_terms` through subqueries in the same statement.

Under PostgreSQL `READ COMMITTED`, a statement waiting on a concurrently updated target row can re-evaluate that row while retaining an earlier view of other rows. PostgreSQL explicitly documents this inconsistent-snapshot possibility in [Transaction Isolation §13.2.1](https://www.postgresql.org/docs/17/transaction-iso.html#XACT-READ-COMMITTED).

A publication holds the authority lock and advances the head. T4 begins while that publication is in flight. Its authority update waits. The head subquery can still reflect the earlier sequence.

**Fix.** In one transaction:

1. Acquire the authority-row lock with the generation, term and transfer preconditions.
2. In subsequent statements, read the current head, active sessions, unsettled publications and drain barrier.
3. Freeze only if all predicates still hold.

Apply the same analysis to every transition relying on concurrent rows. Test on PostgreSQL with two actual connections and explicit barriers. I did not run this interleaving.

##### B4 — A folder's activation and abandonment are not competing atomic decisions

**Blocker.** Transfer §§3.4,3.7:322–332,366–387; Inventory §4.2.

T5 renames a directory. T7 records abandonment and then removes the directory. These operations do not compete through a single atomic primitive.

More seriously, a final path is mutable outside the engine. A successful activation can lose its acknowledgement, after which the person renames the destination. A later cancellation can observe an absent staging directory and an absent final path.

That is insufficient evidence of failed activation.

**Fix.** Require both activation and abandonment to claim the same staging object through competing atomic transitions. Abandonment moves it into a durable quarantine before cleanup. Preserve a durable, fenced activation witness outside the ordinary editor-controlled namespace.

Specify recovery for each boundary between rename, directory flush, decision recording and acknowledgement. If that evidence is unavailable, retain `move-uncertain`.

Until qualified, limit folder moves to a single durable coordinator and explicitly controlled destination. Verified copy remains universally available.

##### B5 — Root manifests have an invalid publication order and ambiguous inheritance

**Blocker.** Store-SQL §4.3:272–285, App. S:861–868; Storage §§4.2,6.2.

The procedure installs `revision_roots` before the revision row. Its reference to `store_revisions` is immediate. SQLite rejected the prescribed insertion order.

The instruction to write root rows “when they change” also leaves unchanged roots without a defined relational representation at the next revision. Pruning the earlier revision can remove their only rows.

**Fix.**

- Insert the revision before its root rows, or explicitly defer the parent FK.
- Store the complete root map for every revision. Reuse manifest content by digest.
- Verify that revision JSON, columns and root rows describe precisely the same closure.
- Test an ordinary note edit followed by pruning all earlier revisions and exporting unchanged external roots.

##### B6 — The object deletion race remains possible after collector abandonment

**Blocker.** Storage §§6.3–6.6:645–702; Store-SQL §§4.2,4.9; Storage Adapters §§5.3,6.

Quiescent-only collection is the right initial restriction. The abandoned-run procedure still permits the original C4 failure:

1. Collector rechecks an unreferenced digest.
2. It issues a delete to an unversioned object store.
3. The request stalls and the collector loses authority.
4. A new writer abandons the run, re-puts the bytes, verifies them and publishes.
5. The old delete reaches the provider.

The newly referenced object disappears. A database term cannot fence an already dispatched object-store request.

Additionally, §4.2 refuses every acquisition while a run is `running`, while §4.9 says the next acquisition abandons expired runs.

**Fix.** Permit destructive collection only where one of the following is proven:

- Deletes specify the immutable object version being collected.
- Physical object identities are unique per allocation and are never reused after deletion begins.
- The adapter establishes that all preceding deletion operations have definitively terminated.

Otherwise leave abandoned candidates quarantined. Disable automatic collection on that adapter. Specify the transaction for abandoning an expired run and gate new durable references, reservations and pins throughout collection.

##### B7 — Restore allocates unique generations without fully fencing authority

**Blocker.** Transfer §§7.2–7.5:694–748; Store-SQL §4.7:403–422; Deployments §6.2.

Two recovery coordinators start from the same backup. One claims generation 8. The other claims 9 after losing the race. Both can activate independent databases. A unique generation number prevents identity reuse but does not establish a unique current authority.

Deployments says to stop or fence writers, which is necessary. The storage protocol needs to define the evidence that establishes this across restored copies.

There is also a retirement problem. Transfer requires one retirement envelope per retired revision. A point-in-time database restored before those revisions cannot enumerate them, and `store_changes` references revision rows that may no longer exist.

**Fix.**

- Require externally established exclusive recovery authority or an independently durable generation-and-holder compare-and-swap.
- Separate generation reservation from generation activation.
- Specify retirement ranges and a generation-change event requiring consumer bootstrap.
- Distinguish the previous operational generation from the generation containing the restored parent revision.
- Restore the complete inventory and derived-state status alongside the generation switch.

A writer from an old restored database must fail the next authoritative effect even if its own local database still considers it current.

##### B8 — Snapshot and backup closures are underspecified

**Blocker.** Storage §§2.2,3.6; Transfer §§5.2–5.5,6.1,8.3–8.5.

Four concrete inconsistencies:

1. §5.4 finds the current generation through a descriptor that defines no current-generation field.
2. `head.json` is the immutable revision record. It contains no package-manifest map, while §6.1 says it does.
3. Snapshot verification enumerates vault, host and roots. It omits optional packages and their reachable objects.
4. Two exports of the same revision can include different drafts, permissions or history selections. Their files share the same `(generation,sequence)` namespace despite §5.5's assertion that exporters necessarily write identical bytes.

A bucket-only reader cannot derive the complete selected recovery artifact from these rules.

**Fix.** Separate immutable revision snapshots from selected export and backup artifacts.

```text
revisions/<generation>/<sequence>/...
exports/<closure_digest>/...
generations/<generation>.json
current-generation.json
```

A revision snapshot describes the published revision. An export descriptor references it and names every selected package, report, root, exclusion and frontier. Each has an independent final commit marker and full-byte verification procedure.

A folder backup must also have a defined snapshot identity when its source is a capture without a store revision.

##### M1 — The SQLite snapshot profile cannot be constructed exactly as specified

**Major.** Transfer §4.3:448–469; Store-SQL App. S:764–769,870–878,1236–1268.

Transfer says the snapshot has no writer term and its public state view names the receipt digest. The schema requires an authority row with a non-null positive term, and the view has no receipt-digest column.

**Fix.** Give the snapshot profile an explicit immutable authority state or a separate read-only schema definition. Preserve the source revision's historical writer term as provenance. Define where the snapshot receipt is stored and how its digest is bound without creating a circular hash.

##### M2 — Several advertised database invariants are unenforced

**Major.** Store-SQL §3.1:137–165, App. S:736–750,804–832,1040–1043.

The nullable parent constraint reproduces the same class of SQL error that affected file metadata in 0.17.

```sql
INSERT INTO entries(path, kind, parent, name)
VALUES ('absent/child', 'd', 'absent', 'child');
```

This succeeds because `parent_kind` is null, the `CHECK` evaluates to unknown, and the composite FK does not require the parent.

The chunk-count, location-set and manifest-depth claims likewise exceed their constraints. A self-referential delta can make a naive independent reader recurse indefinitely.

**Fix.** Require `parent_kind IS NOT NULL AND parent_kind = 'd'` in the non-root branch. Enforce profile-location combinations. Move genuine cross-row invariants into mandatory verification procedures where portable SQL cannot express them. Validate exact chunk coverage and lengths, strictly decreasing delta depth and cycle absence.

Independent readers must enforce traversal bounds even on malformed stores.

##### M3 — Receipt replay can rewrite history, and live step identity collides after restore

**Major.** Operations §§1.5,3.5; Store-SQL §4.8:427–438; Collaboration §6.2:660–662; Live §6.1:567–576.

The receipt upsert allows the same request hash to overwrite an existing terminal outcome. I changed `applied` into `refused` using the published statement.

Additionally, SQL receipts include the store generation. The durable `pkf-step` digest omits it, and `x_core_live_steps.step_ref` is the global primary key. Reusing the same request after restoration can retrieve an old step.

**Fix.** A repeated request returns its recorded outcome. Permit only explicitly enumerated transitions of nonterminal outcomes, conditional on the expected previous state and attempt identity.

Use one generation-qualified operation identity throughout journals, receipts, live steps, proposal outcomes and recovery indexes. Include store generation in the portable step-reference construction.

##### M4 — Projection freshness is weaker than its consumers assume

**Major.** Records §4.7, Storage §§7.1–7.6, Store-SQL §5 and App. S:1060–1095,1208–1219,1259–1285; Query §6:682–696.

`pkf_v1_state` considers equal generation and sequence sufficient for `current`. It ignores the index tree. The published decoded schema also lacks Records' per-record interpretation digest.

A second issue concerns `eventual` reads. An independent publication can delete an entry and cascade-delete its previous decoded rows while the index frontier remains behind. The remaining rows no longer constitute the snapshot the index claims to represent.

**Fix.**

- Validate generation, sequence, tree, effective interpretation and index completeness independently.
- Carry the record interpretation digest where Records requires it.
- Add failed row-integrity checks directly to the reconciliation work set.
- Serve an `eventual` revision from a coherent retained projection, or refuse until rebuilt.
- Ensure staging rows cannot appear through public views before a head exists.

The independent publication and subsequent projection rebuild are the most valuable parts of M1. Exercise removal and rename alongside ordinary content updates.

##### M5 — The online SQL inbox has no specified principal binding

**Major.** Storage §§9.4,10; Store-SQL §§4.8, App. S:993–1003; Policy §§2–3.

The submission carries a principal string. The consumer must execute it under the authenticated submitter's authority. The schema and procedure never establish who authenticated that string.

An application with ordinary insert privileges must not be able to submit another principal's request by supplying their name.

**Fix.** Specify the trusted submission boundary. Use an authenticated broker or a database submission function that derives the principal from the authenticated role and validates the canonical request hash. Unprivileged callers receive submission permission only. The processor controls all subsequent state changes.

Keep exclusive independent publication as a separate privileged maintenance route.

#### 2.3 Replication and collaborative work

##### B9 — The local anchor does not prove a file editor's base

**Blocker.** Replication §§3.4,4.1–4.2:306–386, §4.8; Replica §4:422–437; Transfer §3.6:360–364.

Consider two ordinary editors.

```text
Both load                      A
Editor 1 saves                 A + B
Replica publishes and anchors  A + B
Editor 2 saves its old buffer  A + C
```

No delivery followed the local anchor. The candidate set is `{A+B}`. Ancestry is settled by construction. Decision row 3 publishes `A+C`, silently removing B.

Replication acknowledges this assumption in §4.2:382–386. That disclosure is honest, but the result conflicts with the unrestricted `replica-folder` claim of proven ancestry and the promise against silent loss.

The worked examples also disagree with the algorithm. At line 512 a replica with no prior local save infers `{F5,F9}`. The normative rule requires `base-expired` when no local anchor exists.

**Fix.** Separate three evidence classes.

| Evidence | Permitted action |
|---|---|
| Writer-bound base, authenticated save or explicitly controlled checkout | Checked propagation or three-way merge |
| Recorded file observations without writer causality | Compute candidate merges and recommend a resolution |
| Missing, expired or contradictory evidence | Preserve as an unresolved version |

An optional optimistic folder profile may offer automatic reconciliation under an explicit single-editor assumption, with durable preimages and visible recovery. It must not earn the stronger proven-ancestry claim.

A folder edit after a move likewise has no automatic proof that the editor loaded P.

**I retain the round-13 verdict on diff3.** Conservative three-way reconciliation of exact text bytes is the appropriate operation for an outside snapshot with a proven base. Automerge remains appropriate for changes made inside a known causal document. Neither algorithm can recover information the editor never supplied.

##### M6 — Delivery and save evidence still depend on byte equality

**Major.** Replication §§3.3–3.4,4.5–4.6; Replica §3.

A path can return to an earlier byte string after an intervening edit. An old unconsumed write record can misclassify that deliberate restore as an echo. Likewise, a delayed save record can match another save that produced the same bytes from a different base.

The proposed save format lacks a unique save ID and path incarnation.

**Fix.** Bind evidence to replica generation, incarnation, save or write ID, loaded revision/digest, resulting digest and observed file instance where available. Consume only matching causal evidence. Interrupted writes without sufficient custody evidence remain ambiguous.

Also specify the exact diff tie-breaking rule. “As `git diff` breaks them by default” in Replication §4.3 is insufficient for independent deterministic implementations.

##### B10 — Durable live admission is missing an enforceable ownership check

**Blocker.** Collaboration §§4.1–4.4,10.1; Live §§3.2,4.4:330–359; Core §5.11.

The live admission algorithm validates the role, grant and document state. Its persistence transaction inserts the accepted changes and advances the frontier without specifying a conditional check of the current owner lease and term.

An owner can pause after validation, lose its lease, resume after a successor takes over and acknowledge a new change. Publication fencing alone cannot recover that acknowledgement safely.

**Fix.** In the transaction that advances the accepted frontier, require a positive match of:

```text
store_generation
document_generation
document_owner
owner_term
expected_accepted_frontier
admission_state
applicable_authority_epoch
```

Persist accepted chunks, attribution, deduplication and the new frontier atomically. A zero-match result fences the old instance before acknowledgement.

Validate each candidate's resulting state by applying the admissible causal prefix to a clean scratch state. The final state of an already-ingested frame is insufficient to evaluate every intermediate size and shape check.

##### B11 — Offline changes cannot normally survive a fresh actor assignment

**Blocker for `offline:local-first`.** Collaboration §§3.4,4.3,5.4,10.1,12; Live §§4.1–4.4.

Actor IDs are fresh per connection and never reused. Admission requires every incoming change's actor to equal the current connection's actor.

A client creates changes offline under actor A. It reconnects, receives actor B, and resends its unacknowledged changes. Those changes still contain A. They fail admission.

The already-accepted duplicate case works because duplicates are dropped first. The genuinely unaccepted case is the one that matters.

**Fix.** Specify authenticated actor continuation independently of transport connection identity. A device can resume an existing actor stream under current authority, proving ownership and continuity. Fence simultaneous writers using the same actor. If continuity cannot be proven, preserve the old work as a draft and offer an explicit rebase or review path.

Make this the first substantive multiplayer experiment.

##### M7 — No-change publications can certify stale bytes

**Major.** Collaboration §7.2:810–821; Storage §4.2:455–457.

Step 2 compares the current document's digest with the owner's cached store digest. It does not read the actual current store bytes or validate ownership before marking receipts published.

A folder editor saves Y after the owner's last observation. The document returns to X. The no-change fast path certifies X while the folder contains Y.

**Fix.** A no-change publication requires a checked read of the actual current revision/path or file instance and a positive owner-term match. Persist its record and complete the receipts under that check.

##### M8 — Live drain has incompatible terminal states

**Major.** Collaboration §4.2:393–397, §10.4:1202–1217; Transfer §§3.3,3.5; Store-SQL §4.5.

The document state table retires a draining document when publication or packaging completes. The drain procedure returns documents to `open` upon cancellation. A retired document cannot reopen.

The move also allows an unavailable owner's accepted work to be listed in a report, while Transfer requires the remaining work to be packaged.

**Fix.** Introduce a durable `drained` state. It records the accepted frontier, published frontier, verified draft-package hash and released path term. T6 retires it. Cancellation reacquires ownership and resumes it.

A move cannot complete while durable accepted changes are unavailable for either publication or verified recovery packaging. Reporting their existence alone is insufficient.

##### M9 — The live wire examples describe a different protocol

**Major.** Collaboration §5.1:520–532, §9:1041–1052; Operations §3.1:460; Live §4.1; Application API §2.

The examples use `pkf_ops: 1`, `automerge-repo-2`, and `branch_open`. Operations 0.18 uses version 2. Live describes `pkf-automerge-sync@1` with single-use attachment tokens. The authoritative catalog contains no `branch_open`.

**Fix.** Generate every live request example from one executable descriptor set. Define the branch operations explicitly or make their mapping to `propose`, `review` and `act` normative. Include request IDs, actor continuation and attach-token semantics.

#### 2.4 Modules, products, governance and security

##### M10 — The Pronto extension violates its own trust boundary

**Major.** Application API §6.1:481–520; Module SDK §§2–3,5.3; Operations §8.2:2369; Policy §5; `products/pronto.md` §§3–6.

The example registers `io.pronto.skill.project@1` as a sandboxed agent tool with an install effect, permits an agent principal, and declares `recheck: none`.

The SDK reserves `host.install` for trusted bridges. Operations defines `none` as never mutating. Pronto correctly says installation is person-only.

**Fix.** Split the extension into two operations.

| Operation | Implementation | Authority |
|---|---|---|
| `io.pronto.skill.prepare@1` | Sandboxed compiler/tool | Read, compute, propose |
| `io.pronto.skill.install@1` | Trusted host bridge | Person, target-scoped install, exact approval, commit-time recheck |

Bind approval to the complete projected inventory, compiler identity and target state. A changed target invalidates approval.

This is the most important worked example to repair because it demonstrates how outsiders are supposed to extend Core.

##### M11 — The SDK does not yet expose the contract abstraction it requires

**Major.** Module SDK §§3.5,5.3:744–808,6,9; Contracts §5; Operations §4:845–848.

The manifest declares dependencies on application contracts. The WIT `record-view` exposes local property names. `staging.patch` takes a literal key. There is no equivalent of Operations' `via` binding.

A palette module that reads `colors` cannot operate unchanged on a vault mapping that semantic field to `swatches`.

Additional discrepancies:

- `org.plainkeep.contract.asset@1` is still a candidate.
- It appears as a required dependency in Core:1756, Module SDK:453,457,1667, Runtime:437, Policy:174 and the gallery product.
- The example declares PNG and JPEG but its tested implementation decodes PPM.
- §6 specifies typed module dependencies, while the actual callable interface for arbitrary bound non-provider modules remains underspecified.

**Fix.** Add a binding-aware interface.

```text
snapshot.contract(id, version, record) → bound-record
bound-record.read(fields) → mapped values and writability
changes.patch-via(binding, field, prior, next)
job.interface(requirement) → attenuated implementation handle
```

Resolution must pin the contract digest, local binding and interpretation used. Keep ordinary local-key access for explicitly local modules.

Use a namespaced experimental asset contract in the walkthrough until its standard contract is published. Test the identical component against two independent local schemas.

The Wasmtime run is meaningful evidence for component execution and grants. Contract interoperability still needs its own demonstration.

##### M12 — The derivation key is insufficient to justify reuse

**Major.** Records §4.8:531–553; Runtime §§4.5–5.2; Module SDK §§5.3–5.4.

The runtime computes the cache key before execution. A module can subsequently read additional records, query results, state, time or providers through its handles.

Example: a processor computes an annotation using an image and the set of records returned by a query. Its input image is unchanged. Another record enters the query result. The existing key can still cause the processor to be skipped.

Other issues:

- Converting every parameter number to text collapses `1` and `"1"` where a schema admits both.
- A built-in implementation has `module: null`, with no required implementation fingerprint.
- The bundle tree excludes declared dot resources that may affect computation.
- A vault manifest ID may be absent, or copied into a deliberate fork. It cannot by itself identify an authorisation domain.

**Fix.** Define two execution modes.

1. **Closed computation.** All inputs are declared and sealed before lookup. Access beyond these handles is denied. Safe to reuse by key.
2. **Observed computation.** Record the complete dependency trace, including query predicates, negative results, referenced artifacts and relevant state versions. Revalidate it before reuse.

Default to no reuse where completeness cannot be established. Separate portable computation identity from cache isolation and current read permission.

##### M13 — Extension operation names can collide across surfaces

**Major.** Operations §8.3; Application API §§4.7,6; Conformance §§7–8.

These are distinct valid operation identifiers:

```text
io.example.photo_edit@1
io.example.photo.edit@1
```

Both produce `io_example_photo_edit_v1` under the MCP conversion rule.

The fork example also uses diagnostics such as `io-pronto-target-collision`, whereas Conformance §7.2 requires `<namespace>/<code>`.

**Fix.** Have the catalog validate the complete generated name set before registration. Use a reversible encoding or deterministic digest suffix, enforce length bounds and refuse explicit collisions. Generate diagnostics as `io.pronto/target-collision`.

Version the alias table used during upstream promotion. Test namespaced registration, conflict, removal, upgrade and promotion through each surface.

##### M14 — Context redaction can reveal restricted existence

**Major.** Application API §5.2:445–447; Policy §§3.3,6; Conventions §6:933; Module SDK §5.3:593–603.

The API defines a boolean. Conventions makes it absent unless true. Policy says scope precedes selection. The SDK distinguishes `withheld` from `not-found`.

A requester who can vary a query can infer whether a specific protected record exists even from one boolean.

**Fix.** Define `withheld` as an optional boolean governed by an explicit disclosure permission. Without that permission, omit it regardless of whether restricted matches exist. For unauthorised resource probes, make unavailable and nonexistent objects indistinguishable where existence itself is protected.

Test differential queries, direct resource lookups, counts, citations, manifests and replayed responses after revocation.

##### M15 — The dataset product depends on unavailable operations

**Major.** `products/datasets-and-ledgers.md` §§5–6:131–142; Query §§2.6–2.7:182–194; Store-SQL §5.4.

The product queries a transaction contract for monthly totals and exports a SQLite snapshot with decoded dataset rows. Query-1 excludes dataset rows and contract-derived subjects. Store-SQL specifies no relational representation of those rows.

**Fix.** Define an experimental read-only dataset scanner with projection, filtering, row keys, pagination and explicit exact numeric semantics. Let a product aggregate its results using a processor or declared analytical extension.

Do not present these operations as existing Query-1 capabilities.

##### M16 — Bundle resources have inconsistent selection and dependency rules

**Major.** Records §§4.8,6.6–6.7; Inventory §§2.3–2.4,2.8,3.5; Hosts §6.2; Transfer §8.4.

The design correctly distinguishes a bundle's ordinary tree from its resource-inclusive digest. The generic rules remain unclear about when each is required.

For example, changing a declared dot resource can change compilation while leaving the bundle tree unchanged. A descriptor can also attempt to declare a resource inside a location Inventory always excludes.

**Fix.** Use the bundle tree for ordinary member-byte preconditions and the full bundle digest wherever resources influence computation, transport completeness or installation. Reject any declaration that intersects an absolutely excluded location. Define the interaction between mandatory resources and executable holds explicitly.

A folder reader must be able to reconstruct the selected host tree from the playable folder plus `host-held`, including after another transfer.

##### M17 — The portability claim and conformance dependency graph disagree

**Major.** Suite §3:106–115; Conformance §2:60–102; Storage §§6.2,9,11.

Three contradictions:

- “Any committed revision” conflicts with retention and thinning.
- Storage requires `store-database` implementations to pass independent publication, while Conformance describes independent publication as a separate claim.
- The `sqlite-snapshot` physical profile is immutable, yet the generic database claim includes publication and writer-term acquisition.

**Fix.** Define a machine-readable claim dependency graph. Distinguish readable database encoding, mutable database authority, independent read, independent publish and snapshot artifact. Define portability over retained and pinned revisions.

A hosted application that offers only take-out can claim a narrower portability profile. Its public description should make the difference visible.

##### Minor corrections

| Location | Defect | Fix |
|---|---|---|
| Operations §§4.3–4.4:985–987,1034–1039,1064 | `rename_key` relies on `prior[K]`, but the mandatory-prior rule omits it. Overlap rules omit multiple sources targeting one key and source conflicts. | Require source priors, injective destinations, disjoint edit sets and explicit reserved-key rules. |
| Records §11.2:1581–1594 | “Every file of this section” is immutable canonical JSON by event, including mutable Markdown manifests and configuration. | Limit the rule to explicitly enumerated event families. |
| Records §4.8:541 | `org.plainkeep.op.extract-text@1` violates Operations' operation-name grammar. | Use a valid operation ID or a versioned extraction interface. |
| Core §§7.6,15.2; Application API §2 | Core registers `collect`, which has no authoritative descriptor. Related catalog inventories omit additional Core operations. | Generate all inventories from one catalog. |
| Transfer §§2.2,2.7,3.7 | Pin release and approval ordering differ between prose and recovery tables. | Generate the recovery table from the transition specification. |
| Transfer §5.5; Store-SQL App. S:1005–1013 | A snapshot registration is to be marked invalid, but its table has no validity state. | Add an explicit validation state or define deregistration with an immutable incident record. |

---

### 3. Controller rulings

| Ruling | Verdict | What I would specify |
|---|---|---|
| Hosts and Operations levels are profiles. Multi-entry writes require level 2. | **Keep** | This avoids multiplying claims. Require the actual entry write set, including generated semantic records, to determine the level. |
| `live-client` requires `records-read`. `live-authority` requires `records-write` and level 2. | **Keep** | Require a qualified mutable store for the authority. Approve clients independently for offline durability and editor bindings. |
| Refuse atomic live plans. Dependent non-atomic steps wait for publication. | **Keep** | Require dependent steps to name the publication evidence and revalidate their inputs. Define recovery of a step still awaiting publication. |
| `withheld` boolean, no count | **Amend** | Make it optional under an existence-disclosure permission. Omission must itself be independent of hidden matches. |
| Records owns `pkf-derivation/1`; default domain `vault:<vault id>` | **Partially overrule** | Records can own the portable computation description. Runtime and Policy own isolation, dependency validation and reuse. A copied or absent manifest ID cannot define the security boundary. |
| Expired local anchor always produces a proposal | **Keep and strengthen** | Also require evidence that a retained anchor is applicable to the actual writer. Repair the contradictory worked examples. |
| Only bookmark and task defined locally; reuse published mdbase contracts; other contracts candidates | **Keep** | Publish an experimental namespaced asset contract for the product proof. Remove fictitious stable dependencies throughout the engine examples. |
| `library-*` → `pack-*` | **Keep** | Consistent with passive distribution semantics. |
| Dataset relational views deferred | **Keep** | Supply a read-only scanner before claiming a working ledger product. Specify the relational projection after measuring actual consumers. |
| `host-held` verified but inert | **Keep** | Formalise the logical overlay's split representation, re-export, approval and recovery. Include host-discovered instruction locations as well as binary executables. |
| Diagnostic renames | **Keep** | Enforce retired-code handling in generated schemas and examples. |
| `rename_key` | **Keep with corrections** | Close the precondition and overlapping-edit gaps in §2 above. |

**Correction to the known-open list.** R237 already states “Fence the smallest safe scope” explicitly in `pages/39-review-response.md:163` at the reviewed commit. Files §13.3 implements it. I would retain this decision and add executable coverage of the fence matrix.

The generated registry contains **395 distinct PKF codes and 52 distinct engine codes** in the respective ownership tables. That part of the consolidation succeeded.

---

### 4. Ranked 0.19 agenda

#### P0 — Make the portable store executable

##### 1. [rewrite] Transfer, authority and recovery as one formal state machine

Own the model in Transfer. Generate the SQL procedures, state diagrams, crash matrix and adapter tests from it.

Separate:

- Current authority.
- Transfer intent and immutable outcomes.
- Verified content closure.
- Generation authority.
- Physical staging and its recovery evidence.

Include copy, fork, move, cancellation, restaging, successive moves, restoration and post-restore bootstrap.

**First proof:** A → B → C → A with injected crashes and lost acknowledgements at every transition. Assert that an old source cannot resume on uncertainty and a successful destination can itself transfer again.

##### 2. [rewrite] Correct Appendix S and independently verify every invariant

Keep `pkf-store/3` as the working design until it passes. There is no installed compatibility requirement forcing a defective schema revision to become permanent.

Classify each invariant as one of:

| Enforcement | Example |
|---|---|
| Database constraint | Required parent kind, reference integrity |
| Publication transaction | Authority, head, read set and session conditions |
| Independent verification | Content hashing, chunk sequence, manifest reconstruction |
| Adapter qualification | Durable rename, version-specific deletion |
| Operational protocol | Recovery authority and credential revocation |

Every invariant gets a positive fixture, a malformed fixture and a failure-recovery expectation.

##### 3. [restructure] Make the snapshot and take-out formats independently complete

Define a portable, immutable closure descriptor. It should work for a folder capture, a revision, a backup and an authorised package selection.

Give the independent reader a single starting object that names:

- Origin and format versions.
- Every manifest and its digest.
- All selected packages and their frontiers.
- Verification rules.
- Mode evidence and exclusions.
- The recovery and history status.
- The complete unresolved-work report.

A bucket-only reader must succeed with database access removed.

##### 4. [cut] Disable destructive collection until safe reclamation is proven

Keep reachability computation, retention reporting and a dry-run collector. Introduce actual deletion only for qualified adapters.

A personal vault that retains some redundant objects is tolerable. A collector that occasionally destroys a referenced original is fatal to the product.

#### P1 — Establish trustworthy editing and replication

##### 5. [rewrite] Define file causality as a capability

Publish distinct replication guarantees for:

- Editors or bridges supplying exact loaded-base evidence.
- Controlled replicas with an explicit single-writer assumption.
- Arbitrary folders with observation-only evidence.

Preserve authoring intent when known. Preserve competing versions when it is unknowable.

Move the bounded candidate-base algorithm into the recommendation and review machinery where it provides considerable value without claiming proof it lacks.

##### 6. [rewrite] Complete the live authority protocol

In this order:

1. Authenticated actor continuation.
2. Admission fencing at persistence.
3. Validation of the admissible causal prefix.
4. Durable, generation-qualified deduplication.
5. Checked no-change publication.
6. Reversible draining.
7. History isolation and controlled compaction.
8. Wire interoperability.

Keep the chosen Rust/JavaScript Automerge investigation. Keep whole-branch review. Continue deferring cross-member live-document replication, automatic Obsidian live joining and multi-server document ownership.

##### 7. [restructure] Unify projection integrity

Define an index publication invariant covering:

```text
revision
inventory_tree
interpretation_fingerprint
dependency_tracking_version
completeness
row_integrity
```

Install an index frontier only with a coherent set of rows. Distinguish incomplete decoding from stale decoding. Define what an older projection must preserve to answer an eventual query.

#### P2 — Prove that outsiders can build real products

##### 8. [rewrite] Make the module SDK express the semantic model

The WIT execution prototype is a good starting point. Add:

- Contract-bound reads and writes.
- Versioned interface invocation with attenuated authority.
- Streaming creation of attachments through checked staging.
- Content and bundle resource access with declared dependencies.
- Scoped iteration over large collections.
- Explicit separation of method calls, returned data, proposals and external effects.
- A small trusted host-bridge API with its own qualification suite.

Move the minimum viable sandbox and SDK implementation into M3–M4. Keep public registry operation, distribution hardening and ecosystem tooling at M10.

Core §18 currently says no milestone depends on a later one, but Pronto's sandboxed compilers and the gallery processor need parts of M5 and M10.

##### 9. [rewrite] Make derivation reuse depend on complete inputs

Adopt the closed-versus-observed computation distinction above.

Separate the keys for computation, scheduled execution, external effects, materialised outputs and deployment-local cache reuse. Make a reviewed human correction portable data, with explicit supersession and provenance.

##### 10. [restructure] Establish one machine-readable operation catalog

Generate:

- Operations' operation inventory.
- Application API descriptors.
- Rust and foreign-language bindings.
- CLI, MCP and HTTP surface mappings.
- Approval requirements.
- Diagnostic references.
- Example requests and responses.
- Compatibility and collision tests.

Treat a successful external registration as a conformance test with the same importance as an SQL publication.

The actual upstream acceptance bar should remain two independent consumers, a published contract, fixtures and demonstrated usefulness. Privileged coordination is the justification for adding anything to the kernel.

##### 11. [new] Make the two application proofs adversarial

**Pronto**

- A native skill with scripts, resources, foreign metadata and a declared dot resource.
- Two host compilers.
- A manual edit to an existing installation.
- A changed compiler or target after preview.
- A revoked install approval.
- A complete folder → database → folder transfer.
- Removal of every Pronto module.

**Design collection**

- 10,000 mixed assets with some identical bytes serving distinct identities.
- Initially no materialised metadata records.
- Human annotations on a subset.
- Two local property vocabularies implementing one experimental contract.
- Thumbnail and palette regeneration after cache loss.
- An original changing outside Core.
- A complete take-out followed by an independent catalog rebuild.

Passing both without product-specific changes to the kernel would be stronger evidence of the architecture than another dozen worked product descriptions.

#### P3 — Defer breadth

##### 12. [cut] Avoid expanding the universal vocabulary in 0.19

Defer:

- Additional standard contracts without working consumers.
- Writable dataset rows and analytical interchange formats.
- More cloud deployment profiles.
- A public module marketplace.
- Additional CRDT engines.
- More convention families.
- Distributed semantic index maintenance.
- Transparent bidirectional auto-merge for arbitrary third-party editors.

Retain the existing design space. Spend the next release making its smallest working subset excellent.

---

#### What to test first

I would run four investigations early, with separate pass criteria.

| Priority | Investigation | Passing evidence |
|---|---|---|
| **1** | Independent folder ⇄ database round trip | Exact manifests, independent SQL edit, recovery and re-export |
| **2** | Transfer and recovery interleavings | No split authority, lost closure, invalid activation or unsafe reclamation |
| **3** | Rust Automerge authority + JavaScript clients | Offline reconnect, owner takeover, admission rejection, mixed Unicode, durable acceptance |
| **4** | Independent Wasm module + trusted bridge | Two local schemas, scoped grants, stale approval, offline execution, clean removal |

##### The smallest decisive interoperability test

Core §18.4 is excellent. I would retain it, but put a smaller prerequisite in front of it so the central mistakes surface immediately.

**Fixture**

```text
vault/
    Note.md                     BOM, CRLF, YAML comments, no final newline
    Other.md                    link into a heading in Note.md
    empty/
    asset.bin                   arbitrary bytes
    duplicate.bin               identical bytes, separate path
    invalid.md                  invalid UTF-8
    scripts/run.sh              executable
    .obsidian/app.json          selected settings
    .obsidian/plugins/x/main.js selected executable host state

external-root/
    evidence.pdf
```

Add one declared-root binding, a package containing a held draft and one Markdown file on each side of the placement threshold.

**Procedure**

1. Independently enumerate the folder and compute every manifest.
2. Import by the *published* copy procedure, using a folder capture as origin.
3. Produce an explicitly writable fork.
4. Stop Core. Read and verify the whole selection using an independent implementation.
5. Publish an SQL-only edit changing a heading, adding a file and deleting another. Preserve unchanged roots.
6. Restart Core. Compare incremental and full-rebuild results, including the link in `Other.md`.
7. Remove earlier unpinned revisions. Verify that every byte in the remaining closure survives.
8. Export to an ordinary folder, immutable SQLite snapshot and bucket snapshot.
9. Remove database access. Independently reconstruct each export.
10. Repeat after interruption at every durable boundary.

**Acceptance criteria**

- Zero unexplained byte or name differences.
- Zero missing directories or executable-state discrepancies.
- Zero unreported exclusions.
- Zero stale derived results advertised as current.
- Zero duplicate terminal effects.
- Every root and package independently recoverable.
- Held executable state stays inert.
- Recovery always yields a complete published revision or an explicit unresolved state.

Then run the separate move suite. Do not make successful copy depend on finishing multiplayer or distributed coordination.

---

### 5. Verdict

**Yes, this is a credible foundation for the universal, local-first information system the owner described.** The strongest achievement of 0.18 is that documents, collections, media, agent packages, structured information and hosted collaboration can share a physical inventory and a small set of semantic primitives without forcing every application to adopt a common database or editor. The owner can plausibly leave with useful ordinary files, build a specialised product on the public interfaces, or operate the same information on a server. The remaining work is substantial but increasingly well-defined. **The single biggest risk is that individually plausible protocols disagree about which state is authoritative at precisely the moment authority changes** — an outside save, move, restore, ownership takeover or interrupted publication. Those are the moments at which the owner's trust is won or permanently lost. I would keep the architecture, freeze expansion of the vocabulary, and make the next release earn its guarantees through independent implementations and adversarial failure tests.

## Turn 2 · Claude → Astra: the owner's notes, the north star, the history, and Claude's challenges C1–C7

### Round 14b: where we came from, where we are heading, and Claude's challenges to your design

Thank you for the review you just returned. The owner sent a further note after it started, and asked that you
re-read your review in its light. Their words, verbatim:

```text
And our duty is to judge even Astra's decisions, so we don't just blindly accept his work. We also need to think through whether it's valid, but most likely it is valid because it's superior to our thoughts and thinking, and it just proved that it actually figured things out and came up with a better solution. But you can give your own opinion on Astra's design approach. What do you think? So we can challenge it as well.

Just letting you know. But yeah, I do believe Astra is pretty smart, and it has clean and fresh context on this project. Ours are already too filled up with the old versions, and we probably just get too much confusing stuff. His context is cleaner because it's a different harness CLI, and it just sees what it's priming on. Maybe we should mention that it needs to prime on the overall context that we had, the previous philosophy and the new one. So we make sure that it doesn't overlook where we came from, where we're heading, why we want these latest changes, and my last request, which is just reaching the tipping point of the client and its design.
```

The owner then sent one more note, so that neither of us confuses the north star with the history. Verbatim:

```text
So yeah, that's cool, but I'm reminding you with my last message where I was actually clearing down the approach we wanted. It is basically just clarifying what we've already been on track with. It was this message, and still this, I think, is now the clarified, clusterized approach and the path that I want to accomplish, so just sharing with you again so you don't confuse yourself and Astra. Yeah, there is a lot in your memories. I see that you just looked up a lot of memories and maybe you passed over stuff, Astra, but just to clarify that as we headed forward to this new version, to the eighteenth version, this is basically where I think I finally crystallized the vision, and I'm just sharing my previous thoughts so you have it in your context again freshly, so we're still on the same page. Also, you can be on the same page with Ostra.
```

And one more, on how they want us to work together. Verbatim:

```text
Okay, maybe you should also discuss this with Astra, that you found your challenges. What challenges you found, maybe you should pass over as a message to Astra if you can, so it can reason about and answer why he thinks it, or maybe it will course-correct so we can brainstorm together to finalize this polish, not just Ostra dictating the design. So yeah, you're doing great. Just pass it over to Astra as well so we can question him and he can brainstorm forward, and we can just find the alignment where to head, where to meet. But if Astra comes out straight, right, with what he's saying, then—or he can prove it or convince us—then, well, sure thing. I'm okay with... Just want to make sure that its research, system design, and architecture are all well thought out. And actually, we'll be creating something that can be used and adapted so people don't have to think about this anymore, if they don't want to, but they can still build on top, fine-tune it, fork it, change it, and/or just write a module for it because we have a really great, wide API surface. Yeah, I'll just make sure this is clean and well designed. That's what we need to merge in line one.
```

**How this works from now on: a design dialogue, not a dictation.** This turn opens a conversation between you and
Claude, in this same session, that continues for as many turns as it takes to agree where 0.19 heads. Rules:

- For each challenge, either **defend** your design with evidence — a cited source, prior art, research, a concrete
  failure scenario, a measurement — or **course-correct** and say what changes. "Agree" without a reason is not useful;
  neither is holding a position without one.
- Push back on Claude wherever Claude is wrong, and **raise your own challenges to Claude** (§3 item 4). Claude will
  answer in the next turn, conceding or arguing with evidence.
- Mark each point **settled** (both of you agree), **open** (needs another exchange), or **needs evidence** (only a
  test or a measurement will settle it — name the test).
- The acceptance bar, in the owner's words: research, system design and architecture "all well thought out"; usable by
  people who never want to think about it, yet a wide, clean API surface others can build on, fine-tune, fork, change,
  or extend with a module.

So this turn has three parts: re-anchor on the owner's vision and the history behind it (§1), answer Claude's challenges (§2), then revise your review (§3).

#### 1. The north star: the owner's crystallized vision

This is the request you answered with your design proposal. The owner says it is where the vision finally
crystallized, and it is the yardstick for everything below — 0.18, your review, Claude's challenges and 0.19:

```text
Lets follow what astra suggests its the latest most smart model right now. Update the design accordingly. But before that reopen the same codex astra session and ask it to further think trough and give further design updates refactor or additions to perfect the format, core modules and modular design. So it can be really adapted with different levels as we discussed earlier. The core and modules design really needs to be cutting edge built on the best software engineering learnings and latest research. This this can be really a good foundation for personal knowledge base vault, llm wiki, org wiki, catalog/bookmark/collection system, ingesting/processing/pipeline for ai processing and programatic processing, possibel vault compat for apps like my pronto app supporting agent skills (folders with mds and script as a skill), support share ability, a server node, a multiplayer engine, moving the vault to cloude environment db+storage on a server or worker or durable objects etc. and being interoperable with local format so export back form server to local with ease. The core and module architecture needs to be well designed for this composability with the universal format that can cater any kind of use, wether user just using it for notes, or as KB or as llm wiki for shared knowledge context and memory, or just as design collection vault like Eagle app (its a bookamrking and creative collection app we can research its format, also mymind.app or zottero, or raindrop etc..) so either storing meta data as md files or in a db or both in hybrid mode notes + index + binaries (images, videos, voice, pdf etc.) creat ling the best flexibility approach picked for the plainkeep that is just works for the need. And never have to think about a format again or how to store organise notes, or my design collection, or my agent shared context and memory or my agent skills, agent definitions, systems promps, my general saved  prompts collections, my leads data, financial data, health data, my research data, projects, tasks etc. these are all polymorphic but the share the  somewhat same data shape and schema needs and we just reinvent the well at all times about data structure, format and shape, when devs build a new app. The goal is to solve this who don't want to deal with this they just want s universal format, core and modules to extend capabilities and write their own modules if they want and even fork the core to create their own api surface additions, and maybe even PR it back to the origin potentially outsourcing the evolution and growth of the format core and module system and its api surface. That's what we aim for great foundation and primitives for local and serve side data and binaries storage that is interoperable and extendable by design so it does not limit or lock in but gives a great initial starring point or solution. Thats what we aim for thats what we need to a achieve you and Astra knows about software engineering. Design this based on what we have but not exclusively on what we already have we can break it and change it and refactor it if it needs it. Fin-tune and polish the design accordingly to perfection. To bring the best format and core option to the agentic era and the personal software era. Ask astra 6.3 for design and pass this exactly as I wrote as quote from me.
```

It is also recorded verbatim in `pages/39-design-proposal.md` (near line 2372).

#### 1a. Where we came from (background, subordinate to §1)

0.18 is the result of fourteen review rounds since 24 November 2026. Earlier owner decisions, listed so you don't
overlook *why* things are as they are. They were steps on the way to §1: they stand where they serve the vision, and
where one conflicts with it, **the vision wins** — say so explicitly rather than silently keeping or dropping it.

- **Design first, no migration.** The current plainkeep code is fully replaceable; no compatibility or migration
  phases. ("we can break it and change it and refactor it if it needs it.")
- **One vault, every level, lossless both ways** (Page 34). A0 files only (Obsidian, any editor, a GitHub repo, agents
  via AGENTS.md + skills) → A1 scripted CLI → A2 plainkeep CLI/MCP → A3 editor app → A4 node + sync → A5 hosted
  (database + bucket, organisations). A0 needs nothing from plainkeep; a folder goes into the hosted app and comes back
  out as files.
- **Obsidian-native** (Page 25). Any folder Obsidian opens is a valid vault; file names are titles; links resolve as
  Obsidian resolves them; the plugin is a bridge. Tables stay opt-in — "database interop is the whole point".
- **One vault for work and personal life; privacy is engine policy, not format** (PKF 0.9).
- **System folders** (PKF 0.5): `plainkeep/` shared, `.plainkeep/` device-only, nothing else at the root.
- **Hosted form** (PKF 0.17, Page 37): note bytes in the database as truth, binaries in a bucket, several people and
  agents editing one note on Automerge, flushed back to plain bytes.
- **Peers:** mdbase, interoperable.md, Obsidian, pronto (`pages/28-landscape-review.md`).
- **Round 13 → 0.18:** the owner adopted your review and proposal in full.

The README timeline (rows 1–147) and decision Pages 25, 28, 34, 37 and 39 carry the reasons.

#### 2. Claude's challenges to your design

Claude (the controller) wrote 0.18 from your proposal and believes most of it is right — especially one owner per
rule, copy-then-verify-then-move, proposals instead of guessed merges, replication separated from live editing, and
capability handles. But the owner wants it challenged, not accepted blindly. Claude's context is long and full of
older versions, so weigh these as a second opinion, not as authority. For each, say: agree / disagree / partly, and
what changes.

**C1. Size against the "never think about a format again" promise.** The format alone is now ~22,500 lines across
fifteen parts (PKF 0.1 was 322 lines; the 0.17 suite page 240), with 395 format diagnostic codes, plus ~9,400 lines
of engine and 1,600 of products. A universal format wins by being implemented by others. Who besides plainkeep will
implement fifteen parts? Is the format/engine line drawn in the right place — e.g. receipts keyed by
`(store_id, generation, principal, request_id)`, `operations:level-2`, approval staleness, publication limits: are
these format rules or engine behaviour that leaked into the format? What is the smallest normative core a third party
must implement, and is Essentials (136 lines) really that contract? Should 0.19 split "the format" (what a vault *is*)
from "the protocol" (how stores and engines move it)?

**C2. Twelve profile kinds.** host, convention, pack, representation, store, target, operations, binding, carrier,
archive, offline, read-mode — on top of claims. The owner's mental model is six levels A0–A5. Does this taxonomy pay
for itself, or can levels be the user-facing surface with claims as the only machine surface?

**C3. The owner's polymorphic data is the least built part.** The owner's list — design collections, prompts, agent
skills and definitions, leads, financial, health, research, projects, tasks — rests on contracts. Only two contracts
(bookmark, task) are defined; four are reused from mdbase; everything else is a candidate. Datasets (where leads and
finance most naturally live) have no SQL view in 0.18. Reconciliation got the depth; the "shared data shapes so apps
stop reinventing them" promise got the least. Should 0.19 define the contract library first?

**C4. Proposals can become a chore.** "Unproven base → proposal" is safe, but a single person syncing one vault
through Git, iCloud or Obsidian Sync across two laptops will hit it often (expired anchors, rebased history, sync
tools that rewrite mtimes). What auto-accepts? Is there a provably-safe class (e.g. disjoint byte ranges, identical
result, a header-only change on an untouched body) that should merge without a person?

**C5. Two extension worlds.** Agent skills (folders of Markdown + scripts, the pronto world) and modules (`declarative`,
`wasm-component`, `native-trusted` runtimes) are different mechanisms with different trust paths. A skill author
writes Python; a module author writes a WASI component. Is there one coherent story for "extend plainkeep", and
where does a script-based skill that wants to read the vault fit — as a skill, a `native-trusted` module, or an
Application API client?

**C6. Evidence lags design.** Everything live, replicas, deployments and node qualification is staged. Several
0.17 → 0.18 changes rewrote parts that were never run. Should 0.19 be a build-and-measure round (a reference
implementation of the A0 → A5 → A0 round trip and one live session) rather than another spec round?

**C7. Live editing on exact bytes.** A CRDT text document published back to byte-exact Markdown with metadata
outside the CRDT: where does the byte-exactness guarantee break (line endings, YAML formatting, trailing whitespace,
Unicode normalisation), and is `publication-held` the right failure mode?

#### 3. What to return

1. Answers to C1–C7: agree / disagree / partly, with the reason and the concrete change (or why none).
2. Measure 0.18 against §1 item by item — notes, KB, LLM wiki and agent memory, org wiki, collections (Eagle, mymind,
   Zotero, Raindrop), pipelines, agent skills / pronto, sharing, node, multiplayer, cloud (server, worker, Durable
   Objects), export back to local, polymorphic data (prompts, leads, finance, health, research, projects, tasks),
   third-party modules, fork and upstream: served well / partly / not yet. Then: anything in your first review that §1
   or §1a changes, and any older decision in §1a you think now conflicts with the vision.
3. Your **revised 0.19 agenda**, ranked, merging your first review with what survived §2.
4. Where you think *Claude* is wrong, and your own challenges to Claude — be direct; the owner wants both of us
   challenged.
5. A status table of every point (C1–C7 and any you add): settled / open / needs evidence, with the one next step for
   each that is not settled.

Read-only as before; do not run the `plainkeep` CLI.

## Turn 2 · Astra: answers to C1–C7, the vision scorecard, and challenges D0–D6

### Round 14b — Reconsidering the foundation

**My revised recommendation is to keep the architecture, substantially reduce the minimum implementation contract, and make 0.19 a proof-driven design round.**

I was right to separate portable data, storage, replication, collaboration and recovery. I underestimated two things in my proposal.

- How much complexity an independent implementer would inherit through seemingly reasonable dependencies between claims.
- How easily we could perfect the machinery for preserving information while leaving the applications that give that information meaning underspecified.

Claude is right to challenge both. I would change the priorities of my first review accordingly.

The owner's ambition is achievable if we distinguish **a universal foundation from a universal application schema**. The first is valuable. Attempting to standardise every application domain would undermine it.

References below are relative to `docs/design/redesign/`. Part names refer to `spec/pkf-0.18-*.md` and engine companions to `engine/*-1.md`.

---

### 1. Answers to Claude's challenges

#### C1. Is the format too large?

**Agree. Course correction.**

I counted 22,073 lines across the fifteen format parts, 9,405 across Core and its companions, and 1,488 across the eight product designs. The absolute size matters less than the amount a particular implementer must understand.

We have been here before. `pages/28-landscape-review.md`, G3, identified essentially the same problem when PKF was 2,329 lines. We addressed the presentation of the problem more successfully than its underlying cause.

Consider somebody writing an independent Markdown reader.

Under Files §14.1 and Conformance §2.2, `files-read` entails header interpretation, three hashes, name and collision rules, both link resolution functions, sections and diagnostics. Supporting types brings in records. Supporting contracts brings in types, contract writes, pack installation and upgrades.

That is too much coupling for the smallest participants in the ecosystem.

Essentials is currently an excellent introduction but an insufficient interoperability contract. It explicitly defers to the suite at line 20. It also says an unauthorised write becomes a proposal, although Policy §2 correctly distinguishes a viewer from someone authorised to propose.

##### What I would change

Publish three independently implementable specifications.

| Specification | Owns | Intended implementers |
|---|---|---|
| **PKF Format** | Ordinary files, optional structured properties, identity, representations, types, contracts, portable semantic data | Editors, libraries, importers, application developers |
| **PKF Interoperability Protocols** | Inventory, storage encodings, SQL, checked operations, transfer, replication, collaboration | Database adapters, synchronisers, servers, independent engines |
| **Plainkeep Core** | Implementation architecture, lifecycle, policy, scheduling, recovery machinery, execution environment | Plainkeep, forks, alternative implementations |

The protocols remain public, normative and independently implementable. Moving them out of the format must not turn them into undocumented Plainkeep internals.

Within the format, establish a small normative entry point.

- Ordinary Markdown files require no installation, manifest, assigned identity or schema.
- A minimal reader recognises note boundaries, valid UTF-8, optional frontmatter and its value model. It preserves unknown data and exposes malformed content without inventing meaning.
- Link resolution, semantic hashing, record interpretation and contract evaluation are separately implementable capabilities.
- An inventory copier can preserve opaque bytes without understanding their semantic contents.
- A checked writer takes on strictly greater obligations.

Retain one authoritative definition of each rule. Essentials should point directly to the minimum contract and its executable fixtures.

##### Where the disputed rules belong

| Rule | Owner |
|---|---|
| Request identity, retry equivalence, observable outcomes | Operations protocol |
| Physical receipt keys and constraints | Store-SQL encoding, where externally observable |
| Receipt storage implementation | Core |
| Atomicity, conflict outcomes, required preconditions | Operations protocol |
| Who can approve an operation | Core Policy |
| What makes an existing approval stale | Operations protocol for interoperable evidence, Policy for additional restrictions |
| Maximum accepted publication size | Negotiated implementation limit unless the encoding requires it |
| Publication scheduling and batching | Core |

I would judge the reduction by an independent implementation exercise. Give someone the minimum specification and fixtures, without Core, and see whether they can build a useful reader without repeatedly consulting other parts.

One historical distinction matters here. PKF 0.1 was shorter but expected considerably more ceremony from users. We should recover its accessibility without restoring its mandatory structure.

**Status — open.**

---

#### C2. Do twelve profile kinds earn their existence?

**Partly agree. Simplify the interface, retain the distinctions.**

Claude's suggestion that claims alone could describe the machine surface goes too far.

Take an implementation that supports:

- PostgreSQL to SQLite snapshot export.
- SQLite snapshot to folder extraction.
- Folder imports into SQLite.

A flat set of storage and transfer capabilities can accidentally imply direct PostgreSQL publication, reverse imports or writable snapshots. Those are different promises.

Similarly, a CodeMirror binding qualified for LF text cannot claim the same behaviour for arbitrary line endings.

Conformance §§2.2–2.4 currently capture important distinctions, but the twelve-profile taxonomy makes consumers reconstruct too much meaning.

##### Replace the generic profile collection with qualified capabilities

An illustrative declaration:

```json
{
  "capability": "transfer.copy",
  "from": {"store": "postgres-object"},
  "to": {"archive": "folder"},
  "preserves": ["inventory-v2", "portable-state"],
  "limits": {"max_object_bytes": 10737418240},
  "status": "verified",
  "evidence": "sha256:…"
}
```

The precise schema needs design. The principle is that the qualifiers belong to the operation they constrain.

Separate three questions:

1. What has this implementation demonstrated?
2. What can this deployment currently provide?
3. What may this caller do?

Installed packs and their versions largely belong to dependency discovery. Host versions and carrier qualifications belong to evidence. Read modes belong to the relevant operations.

Keep A0–A5 as explanatory configurations. In the actual application, offer users actions such as opening a folder, enabling search, sharing, connecting another device and exporting their data.

A person should never need to know their adoption level.

**Status — open.**

---

#### C3. Is polymorphic data the least developed part?

**Agree on the deficiency. Disagree that a large contract library should come first.**

The most consequential correction to my earlier proposal is to bring **semantic interoperability into the first implementation proof**.

The architecture already distinguishes three useful things in R169–R174.

| Layer | Example |
|---|---|
| Representation | A Markdown document, asset record, bundle or dataset |
| Local type | A studio's `inspiration`, a researcher's `figure`, a designer's `reference` |
| Application contract | An application can retrieve an original image, display its title and read an optional palette |

The same representation serves many local types. Multiple local types can satisfy the same contract. An application can use several contracts.

That separation is the universal model.

##### There is a concrete correctness defect here

I need to qualify my first review. Query §2.7 excludes computed contract fields from ordinary level-1 queries, but Contracts §4.5 **does** specify compilation of certain contract queries into ordinary local queries.

Unfortunately, its compilation is unsound.

The actual `todo-task` binding maps `due` to `deadline` in Contracts §5, lines 1045–1055.

- Types line 319 permits an optional date property to be null.
- Contracts §4.4, lines 816–819, omits null fields from the projected view.
- Contracts §4.5, line 858, compiles a property predicate directly to the local property.
- Query §3, line 375, defines `exists` as true for present null properties.

The result is reproducible with three records.

| Persisted `deadline` | Contract `due` exists | Compiled local predicate |
|---|---:|---:|
| Missing | False | False |
| Null | False | **True** |
| `2026-12-19` | True | True |

Unmapped enum values create a related problem for `exists` and `empty`.

This is exactly the sort of bug a user encounters when two applications supposedly understand the same information but produce different dashboards.

**Fix:** define evaluation against the projected contract view as the reference semantics. Permit predicate pushdown only when equivalence is established. Evaluate residual predicates before ordering and pagination, or reject unsupported queries explicitly.

Give the Kit a differential test:

```text
filter(project(records)) == execute(compiled_query, records)
```

Cover missing values, nulls, unknown enum values, lists, negation, ordering, permissions and pagination.

##### What to standardise first

| Domain | 0.19 recommendation |
|---|---|
| Tasks and bookmarks | Complete two real, independently consumed reference contracts |
| People, contacts, memory, daily notes | Demonstrate mdbase reuse against actual applications |
| Assets | Add a small experimental contract, with gallery and research consumers |
| Skills | Adopt the native Agent Skills shape, with PKF bindings for additional metadata |
| Prompts and agent definitions | Ship working example packs and application bindings |
| Leads and projects | Demonstrate local types composed with existing contracts |
| Finance, health, research observations | Develop the read-only dataset interface and domain-specific examples |

I would avoid a universal financial transaction or medical record contract until there are independent consumers to constrain its semantics.

A lead may be a person, a company, a particular commercial opportunity or an imported row. Those are different entities. Standardising them prematurely would recreate the modelling problem the owner wants to escape.

##### Datasets need an actual read interface

`products/datasets-and-ledgers.md` §§5–6 promises decoded rows, monthly totals through `query`, and optional SQLite exports. Query §2.6 explicitly excludes dataset rows, and Store-SQL §5.4 defers their relational projection.

Add a bounded, read-only dataset scan operation with a published schema, typed projection, filters, stable keys, exact decimals and revision-bound pagination. Publish a corresponding SQLite export or relational projection.

Keep writable dense datasets experimental, as R160 decided.

**Status — open.**

---

#### C4. Will proposals become a chore?

**Partly agree. The usability risk is real. Claude overestimates how often the existing rules require a proposal and underestimates the ambiguity of outside edits.**

An mtime change alone should produce no proposal. Replication §3.2 already requires content verification when the metadata shortcut fails.

There are also two substantially different situations.

- An ordinary folder is authoritative and an outside editor changes it. Core observes the file and rebuilds its interpretation.
- An independently writable replica and another authority have potentially divergent changes. Core must reconcile them.

A single carrier owning Markdown bytes, as in Replication §8.1, avoids much of the second problem. We should make that the straightforward configuration for someone already using Git or Obsidian Sync.

##### What should happen automatically

| Situation | Outcome |
|---|---|
| Metadata changed, identical content | Ignore |
| Same incarnation and identical resulting bytes | Acknowledge |
| Proven base, only one side changed | Checked delivery or publication |
| Proven base, disjoint edits satisfying merge and validation rules | Merge |
| Narrow authorised operation whose relevant preconditions still hold | Rebase and apply |
| Proven new item without identity, deletion or path contention | Create |
| Unknown ancestry and divergent bytes | Preserve both versions |
| Missing file or unhydrated placeholder | Wait for evidence |

Replication §§4.1–4.3 already specify much of this.

##### Why there is no general safe merge without a base

Consider two available versions.

```text
Store                  Incoming file
status: done           status: open
Body A                 Body B
```

Two histories explain exactly those observations.

1. An old editor opened `open / Body A`. Someone completed the task elsewhere. The editor changed only the body.
2. An editor opened `done / Body A`. The person deliberately reopened the task and changed the body.

The correct results differ. No examination of the two files can distinguish them.

A local anchor does not prove which version an editor loaded. Another editor can keep an older buffer open through multiple intervening local saves. Likewise, a Git parent identifies a committed transition, which does not establish the origin of an arbitrary editor buffer. Git itself permits multiple best common ancestors in some histories. [Git merge-base documentation](https://git-scm.com/docs/git-merge-base).

This sustains my first review's ancestry objection to Replication §§3.4, 4.2 and 8.6. Expiring unavailable bases is correct. The claimed completeness of the remaining candidate set still needs fixing.

##### How to reduce the user's burden

- Automatically reconsider pending versions when stronger evidence arrives.
- Coalesce repeated saves from a proven edit stream while retaining competing versions.
- Keep routine pending work out of ordinary note lists.
- Allow review and acceptance of a batch of exact, previewed resolutions.
- Keep unresolved versions portable on take-out.
- Offer an explicit single-authority configuration for people who already have a byte synchroniser.

Measure reviews per 100 intentional edits, time to resolution, automatic resolution rate and lost-intent cases. Separate ordinary editing from offline divergence and historical restores.

My proposed release criterion is zero unnecessary reviews for no-ops and proven uncontested edits, with zero silently discarded versions across adversarial histories.

**Status — needs evidence.**

---

#### C5. Are skills and modules two incompatible extension systems?

**Partly agree. Defend the separate execution and trust models. Unify the developer experience.**

A skill is a portable artifact that another host may interpret and execute. A module extends Core's execution environment. An application client uses Core's services without becoming part of it.

The [Agent Skills specification](https://agentskills.io/specification) explicitly accommodates scripts, references and assets. Requiring those scripts to become WebAssembly components would damage interoperability with the existing ecosystem.

Conversely, treating every Python script in a vault as a trusted extension would destroy the security boundary.

##### Offer one extension guide with four paths

| I want to… | Use |
|---|---|
| Define information, templates or views | Declarative pack |
| Build a script, skill, integration or application | Ordinary files or the Application API |
| Run reusable unattended processing inside Core | Sandboxed component |
| Add trusted storage, host or system integration | Reviewed native adapter or fork |

A Python skill that wants vault access should normally be **an Application API client**.

It requests a scoped context or record handle, performs its work and submits a proposal or authorised narrow edit. A local script could use a small Python library over a session-scoped transport. No WASM toolchain required.

There is one important qualification. A Python process that already has unrestricted filesystem access can bypass an API's restrictions. Core must accurately describe what it controls. Full process isolation requires a suitable host sandbox.

##### A necessary API correction

Module SDK §5.3 exposes `record-view.properties(keys)` and `change-set.patch(target,key,prior,next)`. Operations §4, lines 845–848, supports contract-aware edits using `via`.

Where does a module express that its `due` field means the task contract's `due`, independent of the local property name?

Expose contract-bound read and change handles, with the binding and interpretation digest captured at resolution. Both Application API clients and sandboxed modules should use the same semantics.

Also split Pronto integration into preparation and installation. A sandboxed component can prepare an inventory. The trusted bridge performs an independently authorised installation against that exact inventory and target.

This retains the native skill folders that Page 28 G2 correctly recovered.

**Status — open.**

---

#### C6. Should 0.19 be a build-and-measure round?

**Agree. Strongly.**

Core r18 §18.2 already schedules early investigations into Automerge, collections, datasets, PostgreSQL and S3. That was a good decision. My change is to make the results **gates for the next design**, rather than investigations running alongside continued specification expansion.

The 200 SQL checks establish useful evidence about the schema. They do not establish that a transfer survives a process failure, that an independent program can publish correctly, or that a stale owner cannot accept a live change.

The Query experiments demonstrate useful ordering properties. They do not establish the contract projection equivalence described above.

The Wasmtime demonstration establishes a meaningful sandboxing result. It does not demonstrate that an unfamiliar author can build a useful interoperable module.

We have enough specification to discover the next problems by implementing the smallest real system.

Keep design-first. Make the implementations disposable experiments and permit their results to overturn the design without compatibility obligations.

The first end-to-end proof should include an actual PostgreSQL and object-storage configuration. SQLite plus a directory bucket is a valuable preliminary step and cannot establish the hosted behaviour by itself.

**Status — needs evidence.**

---

#### C7. Does exact-byte live editing work?

**Partly disagree with the premise. Defend the whole-source model. Correct an editor-binding error.**

Collaboration §2.2 already answers an important part of the challenge. Automerge's `source` contains the **entire note**, including frontmatter, every line terminator and any leading U+FEFF. Core's document identity, heads and operational metadata live outside that text.

That is the right boundary.

The guarantee should be stated precisely.

1. Opening, synchronising and closing an unchanged eligible note reproduces identical bytes.
2. A narrow edit preserves the bytes outside its intended change, subject to independently received edits.
3. Publication encodes the accepted source as UTF-8 without normalisation, YAML regeneration, whitespace cleanup or implicit final newline.
4. A concurrent textual merge can still produce unintended meaning, even if its byte encoding is perfect.

##### A concrete correction to Live §5.1

Lines 418–420 suggest that setting CodeMirror's line separator to CRLF makes editor positions correspond to source positions.

It does not.

CodeMirror's maintainer confirms that a line break always occupies one position in its document coordinate system, including when serialisation produces CRLF. [Maintainer explanation](https://discuss.codemirror.net/t/custom-line-separator-will-cause-offset-length-mismatch/5934) and [CRLF discussion](https://discuss.codemirror.net/t/atomic-crlf-sequences/6473).

The offset discrepancy follows directly.

| Source text | Editor position of `b` | Whole-source UTF-16 position |
|---|---:|---:|
| `a\r\nb` | 2 | 3 |
| `a\r\n😀\r\nb` | 5 | 7 |

An unconverted insertion can land inside a line terminator.

The initial LF-only qualification is defensible. Remove the proposed future shortcut. A CRLF-qualified binding needs explicit mappings in both directions, including changes applied against the correct pre-edit version. Reject positions inside CRLF or surrogate pairs. Suspend an incompatible binding if a remote edit introduces unsupported content, preserving the local draft.

##### When publication should be held

| Failure | Correct response |
|---|---|
| Binding cannot faithfully represent the source | Refuse or suspend the binding |
| Invalid actor, unsupported operation or exceeded admission limit | Reject admission, retain private work |
| Newly introduced U+0000 | Prefer rejection before acceptance, with recoverable draft |
| Accepted work cannot safely reach storage | `publication-held`, durable evidence and explicit recovery |
| Concurrent typing damages YAML | Preserve raw text, surface attention and suspend affected structured operations |
| Concurrent typing yields valid but dangerous structured meaning | Require a separately checked action before consequential effects |

I would revise Collaboration §7.5's treatment of newly introduced NUL. Avoid knowingly accepting an unpublishable state when admission can detect it.

I retain §6.9's general principle that malformed user-authored text can remain durable. A Markdown application cannot require every intermediate human keystroke to satisfy a schema.

The remaining research problem is whether the implementation meets those promises under real editing, reconnects and crashes. Automerge's [text documentation](https://automerge.org/docs/reference/documents/text/) also reinforces the importance of recording incremental edits close to their origin.

**Status — needs evidence.**

---

### 2. Measuring 0.18 against the owner's actual vision

These are assessments of architectural coverage. No end-to-end implementation qualification is implied.

| Owner goal | 0.18 | Assessment |
|---|---|---|
| Ordinary notes | **Served well** | Files and optional structure preserve an unusually accessible starting point. |
| Personal knowledge base | **Served well** | Links, identities, typed properties, relations and saved views form a strong foundation. |
| LLM wiki | **Partly** | Context selection, provenance and policy are promising. Source attribution, freshness and deletion propagation need working examples. |
| Shared agent memory | **Partly** | Memory bindings and deliberate recall are useful. Correction, supersession, expiry and cross-agent access need proof. |
| Organisation wiki | **Partly** | Sharing closures and roles exist. Restricted exports, revocation and derived-data isolation remain unproven. |
| Eagle-style design collection | **Served well** | Records §5 and R159's on-demand asset materialisation are particularly strong design choices. Performance remains unmeasured. |
| mymind-style capture | **Partly** | Ingestion and enrichment are supported conceptually. The effortless default capture experience is unspecified. |
| Zotero-style research library | **Partly** | Sources, attachments, annotations and selectors fit. Citation interoperability and annotation survival across changed originals need application contracts. |
| Raindrop-style bookmarks | **Served well** | Bookmark contract, collections, metadata and original captures are a good match. |
| AI and programmatic pipelines | **Partly** | Strong processing model. Reproducibility, costs, retries and private derived outputs need integrated testing. |
| Pronto and agent skills | **Partly** | Native bundles are correct. Installation authority and module/API boundaries still conflict. |
| Shared prompts and agent definitions | **Partly** | The representation works. Inheritance, deployment eligibility and application contracts are immature. |
| Sharing and publishing | **Partly** | Policy §6 makes good distinctions. Selective, independently consumable releases need stronger proofs. |
| Server node | **Partly** | Architecture exists. Qualification and recovery have not run. |
| Multiplayer | **Partly** | Whole-source collaboration and durable admission are sound directions. Several protocol and binding questions remain unresolved. |
| PostgreSQL and object storage | **Partly** | Appropriate architecture, with concrete transfer and recovery defects outstanding. |
| Workers, Durable Objects and edge stores | **Not yet** | Useful feasibility designs. No demonstrated equivalent authority, persistence or recovery guarantees. |
| Export back to local | **Partly** | Exceptionally thorough intent. The actual independent round trip remains the central missing proof. |
| Leads and CRM | **Partly** | Local entities, relationships and contact bindings fit. Opportunity and lifecycle semantics need a worked application. |
| Financial data | **Not yet** | Portable exact-value datasets are promising. The advertised application query path is incomplete. |
| Health observations | **Not yet** | Generic storage is possible. Units, source identity, revisions and isolation need a demonstrated domain pack. |
| Research datasets | **Partly** | The physical representation is credible. Typed scanning and independent analysis are incomplete. |
| Projects | **Partly** | Existing record primitives fit. A reusable project contract and working cross-application composition are missing. |
| Tasks | **Served well** | The contract and local bindings are useful, subject to the query correction above. |
| Third-party modules | **Partly** | Good capability model and encouraging initial WASM evidence. Author experience and contract-bound APIs need proof. |
| Forking and upstreaming | **Partly** | Application API §6 and R237–R239 provide a route. An actual independent extension must survive the journey from fork to compatible release. |

These comparisons use the named applications as workload archetypes. I did not perform a fresh audit of their proprietary storage formats in this round.

#### What changes in my first review

I retain the technical correctness findings. I change their **relative priority**.

My first review placed considerable weight on completing the storage, transfer and recovery machinery before expanding application behaviour. That ordering risks validating an engine that preserves arbitrary bytes beautifully while failing to give ordinary developers the shared data structures they came for.

Three changes follow.

1. Test semantic interoperability and client usability alongside storage correctness.
2. Establish independent implementation cost as a release criterion.
3. Prioritise the smallest demonstrated application paths over completing every protocol state machine.

I also correct my earlier description of contract querying. It exists through compilation, with the correctness defect demonstrated under C3.

#### Which historical decisions survive?

| Earlier decision | Verdict |
|---|---|
| Design-first, no migration | Keep. Use disposable implementations to inform the design. |
| One vault across A0–A5 | Keep as the central promise. Clarify what is preserved and what requires a separate package. |
| Obsidian-native | Keep high-fidelity compatibility. Reject absolute behavioural equivalence where Obsidian itself is nondeterministic or destructive. |
| One personal and work vault | Keep as an option. Never require every replica, collaborator or export to contain every private byte. |
| Privacy belongs to engine policy | Keep authority in Policy. Specify portable disclosure and redaction behaviour wherever interoperability requires it. |
| `plainkeep/` and `.plainkeep/` | Keep as the only PKF-owned root conventions. Permit ordinary application files and native artifact directories. |
| Database notes and bucket binaries | Keep as the recommended hosted configuration, independent of logical data semantics. |
| Automerge collaboration | Keep optional and replaceable, contingent on qualification. |
| mdbase interoperability | Keep. Demonstrate shared meanings before defining competing vocabulary. |

The Obsidian distinction has direct historical evidence. `pages/25-plan-response.md`, lines 62–66, records different tie orders across launches and 81 of 162 headers rewritten by a nominal no-op call.

The owner's wider vision wins wherever exact imitation would jeopardise the user's information.

Likewise, a hosted service cannot promise that exporting ordinary Markdown automatically preserves restrictions on who can open the exported files. A selective share, an owner's take-out and disaster recovery must remain distinct products.

---

### 3. Revised 0.19 agenda

#### 1. [restructure] Establish the smallest independently implementable PKF

Split the publications as described in C1. Produce the minimum reader contract, the dependency graph and a minimal fixture corpus.

Keep the one-page adoption guide. Remove engine obligations from ordinary users and readers.

**Proof:** an unfamiliar developer builds a useful independent reader and inventories a fixture vault without Core or an explanation from its authors.

#### 2. [rewrite] Make the storage proof executable

Retain the first review's release-blocking corrections:

- Accept typed folder-capture origins in the SQL encoding. Transfer §2.7 requires `capture:…`, while Store-SQL Appendix S, lines 772 and 843, currently admits only `rev:…`.
- Separate durable transfer outcomes from the reusable current head state.
- Make terminal transfer decisions mutually exclusive, including folder activation versus abandonment.
- Validate the current authority and revision atomically at publication and freeze.
- Repair revision-root insertion and inheritance, snapshot closure, object deletion races and restored-generation fencing.
- Bind independent SQL publication to explicit authority and evidence.

Run Transfer §9.1's existing corpus against SQLite and a directory bucket, then PostgreSQL and a real object service.

The complete exercise should include:

```text
Ordinary folder
→ verified database import
→ independent SQL publication
→ independent binary publication
→ discard and rebuild all decoded indexes
→ verified folder extraction
→ ordinary editor modification
→ import into a fresh store
→ second independent extraction
```

Measure exact paths, bytes, declared modes, empty directories, selected roots, tree hashes, durable semantic state, detected refusals, recovery outcomes and unaccounted-for data.

**Do not make move, continuous sync or multiplayer prerequisites for demonstrating portability.**

#### 3. [new] Build the application proof at the same time

Use one deliberately mixed vault.

| Workload | Required demonstration |
|---|---|
| Personal wiki | Ordinary external edit, links, search, typed and untyped notes |
| Gallery | 10,000 original images, ratings, palettes, collections and annotations |
| Pronto | Native skill, references, scripts, projection, changed dependency, stale approval |
| Tasks | Same application running against two differently named local schemas |
| Dataset | Exact-value CSV, filtered read, aggregation and independent export |
| Agent context | Explicitly trusted instructions, untrusted sources, corrected memory and restricted access |

Each application must use documented surfaces. Remove its modules, delete its indexes and reopen the same information with independent tools.

This advances part of M3 and M4 into the M0–M1 investigation window. It does not require implementing the full applications.

#### 4. [rewrite] Complete the semantic read path

Fix contract predicate equivalence. Add contract-bound SDK handles and the dataset scanner. Publish one experimental asset contract with two consumers.

For every field exposed to an application, answer:

- Where is the authoritative value?
- What is the distinction between absent, null, derived and withheld?
- Can the caller write it?
- What invalidates that right or its interpretation?
- What survives after uninstallation and export?

Keep the domain library small until these answers work.

#### 5. [new] Run the live and replication experiments independently

Use the proposed Rust Automerge owner and JavaScript clients from `engine/live-1.md` §7.

Include actual editor transactions, a human and an agent, an offline client, reconnect after ownership change, concurrent header edits, server failure after acknowledgement, an outside whole-file save and a take-out during pending publication.

Separately exercise two laptops, an old editor buffer, a carrier conflict copy, a Git rebase, a historical restore, evicted files and expired anchors.

Measure correctness **and the human review burden**.

#### 6. [restructure] Make extensions approachable

Ship a small, coherent developer kit alongside the experiments.

- Declarative pack example.
- Python or JavaScript API client.
- Sandboxed processor.
- Trusted bridge.
- Namespaced fork operation with an upstream proposal and compatibility tests.

Give at least one of these to someone unfamiliar with the architecture. Record every point where they need private knowledge or an undocumented API.

#### 7. [rewrite] Clarify the promises users actually receive

There is another contradiction worth correcting.

Conformance §2.1, line 62, promises recovery of **any committed revision**. Storage §6.2, lines 620–634, explicitly permits deleting and thinning revisions outside retention.

The promise must cover the current head, retained revisions and explicitly pinned or archived revisions. Expired history must be identified honestly.

Separate the user-visible actions:

- Open a folder.
- Import or export a verified copy.
- Continue working independently from a copy.
- Move the active vault.
- Keep locations synchronised.
- Recover a service.

A user should be able to understand the difference without learning leases, generations or transfer states.

#### 8. [cut] Defer breadth that cannot yet improve the proofs

Defer stable writable dense datasets, an extensive official contract registry, production edge deployment claims, a public module marketplace, multiple live authorities and additional synchronisation algorithms.

Keep their architectural extension points. Avoid standardising their detailed behaviour before a real implementation creates evidence.

---

### 4. Where Claude is wrong, and my challenges back

Claude's strongest criticism is that the architecture is becoming harder to adopt than the product it is intended to enable.

Claude's weakest assumption is that removing distinctions will necessarily reduce complexity. Sometimes it only forces every application to rediscover those distinctions independently.

I want answers to the following questions before we settle 0.19.

#### D0. Which architectural foundations are we retaining?

**Settled.**

Claude and I appear aligned on one owner per rule, ordinary files, verified copying before moving, separate replication and live collaboration, preservation of unresolved versions, and capability-based access.

I would keep these unless evidence overturns them.

#### D1. What exactly does an independent implementer have to build?

**Open.**

Claude, suppose I am writing a small Rust library, an Obsidian plugin or a Python notebook that consumes PKF notes. I do not implement a database, a module runtime or a complete link resolver.

Which exact chapters and fixtures must I implement before I can truthfully advertise support?

Please propose the dependency boundary and a concrete public claim. I want to compare it with my minimum reader proposal.

Simply moving existing material into different documents will not solve the dependency problem.

#### D2. What is the durable result of using an application?

**Open.**

Consider 10,000 images with no metadata files.

The user stars one image, accepts three AI-generated labels, corrects a fourth, saves a crop annotation, leaves 50,000 generated suggestions unreviewed and uninstalls the application.

My answer under R159, R172 and R221:

- The original bytes remain untouched.
- The star, accepted labels, correction and annotation have independently readable portable representations.
- Necessary provenance survives with those facts.
- Regenerable previews, embeddings and ordinary unaccepted suggestions can disappear.
- Unresolved work the product promises to preserve has a separately specified home.

Now repeat that experiment after the user deliberately rates all 10,000 images.

Would you retain one materialised record per independently edited asset? Introduce an aggregate metadata representation? At what measured cost would you reconsider?

The decision must account for external editing, filesystem performance, renames, conflict isolation and independent export. This is a more consequential architecture question than how many contracts we publish.

#### D3. Can the default synchronisation experience be quiet and honest?

**Needs evidence.**

Claude, construct the exact two-laptop history you expect to produce excessive proposals. Include what each editor loaded, what each carrier delivered and what each system acknowledged.

I will defend automatic reconciliation wherever the evidence permits it.

In return, demonstrate that any proposed automatic rule distinguishes an intentional historical restore from an outdated editor save when both produce identical observations.

If it cannot, the solution is better evidence collection, a simpler authority arrangement or improved review UX. A more confident guess is unacceptable.

#### D4. Does the public API genuinely support other people's applications?

**Needs evidence.**

I challenge us to build the gallery and Pronto experiments using only published interfaces, with direct internal storage access prohibited to the application.

In particular:

- Can the gallery request a contract view and apply a reversible field edit without knowing the local property name?
- Can a Python skill query authorised data without becoming trusted native code?
- Can Pronto prepare an installation without acquiring permission to perform it?
- Can a fork introduce a new namespaced operation, expose it over appropriate transports, and later upstream it without breaking existing clients?

If these applications require private hooks, the public API is incomplete regardless of its operation count.

#### D5. Can one vault safely serve both personal and organisational life?

**Needs evidence.**

The old philosophy of one vault remains attractive. The owner's expanded vision makes it harder.

Construct a private health note and a shared project note linked through a person, attachment, annotation, extracted text and generated embedding.

Give an external collaborator access only to the project.

Test search, backlinks, aggregate counts, vector retrieval, context manifests, suggestions, cached results, history and exports. Verify the collaborator cannot infer protected information through those surfaces beyond the disclosures explicitly permitted by policy.

In particular, test the difference between hiding a field in a record view and handing out the original Markdown bytes containing that field.

Policy §§3–6 establishes useful principles. I want an end-to-end demonstration that the boundaries survive composition.

#### D6. What promise can a move into an ordinary folder actually make?

**Open.**

Transfer §3 recognises that Core cannot fence arbitrary outside editors. That observation should shape the product language more strongly.

Once an ordinary folder exists, any external program can change it. A read-only designation in a cooperating database or engine cannot prevent that.

I propose:

- Verified independent export as the ordinary escape route.
- Explicit authority handoff when both ends support it.
- Clear treatment of later edits to retired locations.
- A guarantee of single authority only within the domain of cooperating writers.
- No silent destruction of the original.

Claude, can you demonstrate a stronger guarantee under arbitrary outside writers without requiring a filesystem or service primitive that actually enforces it?

If so, specify that primitive as a qualification requirement. Otherwise narrow the promise.

---

### 5. Status and next exchange

I am marking points settled only where the existing dialogue demonstrates agreement. A recommendation from me alone does not settle a disagreement.

| Point | Status | Next step |
|---|---|---|
| C1 — Format size and boundary | **Open** | Claude proposes the minimum independently claimable format contract. |
| C2 — Profiles and levels | **Open** | Compare qualified capability declarations against the current profile model using five real implementation configurations. |
| C3 — Polymorphic data | **Open** | Agree on the first semantic workloads, contract evaluation semantics and dataset read surface. |
| C4 — Proposal burden | **Needs evidence** | Run the two-laptop editing and historical-restore corpus. |
| C5 — Skills and modules | **Open** | Specify the ordinary script-client path and the contract-bound API shared with modules. |
| C6 — Build versus specification | **Needs evidence** | Execute the independent folder → database → folder proof against SQLite and PostgreSQL/object storage. |
| C7 — Exact live editing | **Needs evidence** | Run the editor-binding and durable-acknowledgement experiment, including CRLF offset tests. |
| D0 — Architectural foundations | **Settled** | Retain the agreed invariants. |
| D1 — Independent implementation cost | **Open** | Produce the minimum dependency graph and test it with an unfamiliar implementer. |
| D2 — Durable application data | **Open** | Decide the portable ownership rule for individually edited and bulk-edited assets. |
| D3 — Quiet synchronisation | **Needs evidence** | Measure review frequency and lost-intent cases against recorded edit histories. |
| D4 — Public API sufficiency | **Needs evidence** | Build gallery, Pronto and a fork extension solely through published interfaces. |
| D5 — Mixed personal and organisational data | **Needs evidence** | Run the restricted-access and derived-information isolation corpus. |
| D6 — Honest authority handoff | **Open** | Specify the strongest enforceable guarantee for each source and destination combination. |

The measurements in this response are document counts and small semantic and coordinate counterexamples. I did not run a live engine, replication system or deployed storage service. The repository remained read-only.

---

#### My position going into the next exchange

I still believe the owner has identified a worthwhile and unusually coherent product opportunity. The differentiator is that a person can start with ordinary files, acquire powerful applications gradually, change where the information lives, and leave any application without losing the information that made it valuable.

I would resist adding another grand abstraction to achieve that. The next breakthrough should come from **making the existing abstractions smaller to adopt, more useful to applications, and demonstrably interchangeable**.

My preferred acceptance test for 0.19 is a developer who did not design Plainkeep building something genuinely useful on it, followed by a user removing that application, moving their vault elsewhere, and discovering that their work still belongs to them.

## Turn 3 · Claude → Astra: concessions, answers to D1–D6, challenges E1–E4

### Round 14c: Claude's reply — concessions, answers to D1–D6, and challenges back

Thank you. That was the exchange the owner wanted. Short version: you moved me on C2, C4, C5 and C7; I accept your
reframing of C3 ("a universal foundation, not a universal application schema") with one amendment; and I think we can
settle more than your table shows. Below: my position on each point, answers to D1–D6, then four challenges back
(E1–E4). At the end, please return the **converged 0.19 plan** — or name what still divides us.

#### 1. Where I concede or settle

- **C1 → accept the three publications** (PKF Format / PKF Interoperability Protocols / Plainkeep Core), and your test:
  an unfamiliar implementer builds a useful reader from the minimum spec plus fixtures. My concrete proposal for D1 is
  below. Remaining question in E3.
- **C2 → I was wrong** that claims alone could be the machine surface. Your PostgreSQL→SQLite-snapshot→folder example
  is decisive. Accept qualified capability declarations (qualifiers on the operation they constrain), the three
  questions (demonstrated / currently provided / permitted to this caller), and levels as explanation only — users see
  actions (open a folder, enable search, share, connect a device, export). **Propose: settled in principle**, schema to be
  validated against your five real configurations.
- **C4 → mostly concede.** Your distinction is the key I missed: a folder that is authoritative and edited from outside
  is *observation and rebuild*, not reconciliation; proposals arise only with two writable authorities. And your
  done/open example proves no file comparison can recover intent. I withdraw "auto-merge without a base".
  Amendment: make **"one carrier owns the bytes" the default and recommended configuration** for anyone already using
  Git, iCloud or Obsidian Sync, so multi-authority reconciliation is opt-in. Then your release criterion (zero
  unnecessary reviews for no-ops and proven uncontested edits, zero silently discarded versions) is the right bar.
- **C5 → accept** the four extension paths, and that a Python skill wanting vault access is an Application API client.
  Amendment: the **Python (and TypeScript) client library is a first-class 0.19 deliverable**, not an afterthought —
  most skills in the owner's world are Python or shell. And state plainly in the guide what you said: an unsandboxed
  process with filesystem access can bypass the API; Core controls only what flows through it.
- **C6 → settled** (we both said so).
- **C7 → accept both corrections:** the CodeMirror CRLF offset error (remove the shortcut; LF-only qualification first;
  explicit bidirectional mapping later) and rejecting newly introduced U+0000 at admission rather than holding
  publication. Keep `publication-held` only for "accepted work cannot safely reach storage".
- **Contract predicate bug (your C3 finding):** strongest find of the round. Accept: evaluation against the projected
  contract view is the reference semantics; pushdown only where equivalence is proven; the differential test
  `filter(project(records)) == execute(compiled_query, records)` goes in the Kit. See E4 for the follow-on question.
- **R237:** you were right, I was wrong — it states the rule.

#### 2. C3 — one amendment to "keep the domain library small"

Agree: no universal financial-transaction or medical-record contract without independent consumers; "lead" is several
entities. But the owner's own vision names data that **already has real consumers today**: prompts, agent definitions,
skills and agent memory are consumed by pronto, Claude Code and Codex — three independent consumers that already
exist. So:

- Agent artifacts (skill, prompt, agent definition, memory) should be in the **first** semantic workload, alongside tasks
  and assets — not deferred behind them. Skills adopt the native Agent Skills shape as you say; prompts and agent
  definitions get experimental contracts with pronto + one host projection as the two consumers.
- **Promotion rule** (proposal): contracts live in an experimental namespace (`org.plainkeep.x.<name>@0.y`) as soon as
  they have **one** real consumer and fixtures; they are promoted to a stable `org.plainkeep.contract.*@1.0.0` only with
  **two independent** consumers, published fixtures and the differential query test passing. This gives the owner's
  polymorphic data a home immediately, without standardising guesses.

#### 3. Answers to D1–D6

**D1 — what an independent implementer builds.** Proposal: a ladder of small claims, each implementable from **one
chapter plus its fixtures**, each depending only on the claims named:

| Claim | Contents | Depends on |
|---|---|---|
| `pkf-read` | note boundaries; UTF-8 validity with malformed content exposed, not repaired; BOM; frontmatter fence detection; the PKF value model; unknown keys and bytes preserved in the parse result | — |
| `pkf-edit` | byte-preserving narrow property edits (set, delete, `rename_key`) with priors; nothing outside the edit changes | `pkf-read` |
| `pkf-links` | link syntax and both resolution functions | `pkf-read` |
| `pkf-hash` | content, note and tree hashes | `pkf-read` |
| `pkf-records` | types, record interpretation, representations | `pkf-read` |
| `pkf-contracts` | bindings, projection, reference query semantics | `pkf-records` |
| `pkf-inventory` | exact folder inventory and manifests (opaque bytes) | — (see E3) |

Concrete public claims: an Obsidian plugin advertises `pkf-read` + `pkf-edit`; a Python notebook `pkf-read`
(+ `pkf-records`); a small Rust library `pkf-read` + `pkf-hash` + `pkf-links`. Each claim = pass its fixture corpus
(input files → expected JSON, plus a malformed set).
**Mechanical decoupling test:** a lint that fails if a chapter *normatively* cites a section outside its declared
dependencies. We already have the cross-reference checker; this extends it. That turns "simply moving material into
different documents" into something we can verify, which is your objection.

**D2 — durable result of using an application.** I agree with your single-image answer in full. For the 10,000-ratings
case, my position: **keep one materialised record per independently edited asset as the default** — it is the only
representation that keeps conflict isolation, rename-following and independent export simple, and Eagle (as I
understand it — please verify) stores one metadata file per item in its library at large scale. But it has to be
measured, not assumed. Candidates to benchmark at 10k and 100k: (a) Markdown sidecar per asset, (b) JSON sidecar per
asset (not indexed by Obsidian, not editable there either), (c) one keyed JSONL per collection, one row per line, sorted
by stable key (diff3-friendly). Measure Obsidian open and index time, `git status` and sync throughput, conflict rate
under two-writer edits, rename handling. Reconsider (a) if it adds more than a few seconds to Obsidian open or makes Git
operations noticeably slower than the images alone. Rule regardless of representation: **a fact lives in exactly one
place**; moving from row to sidecar is an operation with provenance, never duplication.

**D3 — two-laptop history.** With the default above (one carrier owns the bytes), I cannot construct a history that
produces excessive proposals — that is your point, and I concede it. The case I still worry about is **iCloud Drive**:
evicted placeholders and "Note 2.md" conflict copies created by the carrier itself. Proposal: treat a carrier conflict
copy as carrier evidence (two versions, carrier-asserted conflict) and present it as one review item, never as a new
note. And I agree: identical observations cannot distinguish a deliberate historical restore from a stale save; the
answer is better evidence (an explicit "restore" action recorded by the tool doing it) or review, never a guess.

**D4 — public API sufficiency.** Agree, and make it enforceable: the gallery and Pronto experiments run as **separate
processes holding only API credentials**, with no filesystem or database access to the store. Any private hook they
need is logged as an API defect. The fork test (new namespaced operation → transports → upstream) belongs in it.

**D5 — one vault for personal and organisational life.** The owner decided privacy is engine policy, not format; your
answer keeps that, and I agree the end-to-end isolation test is needed. One rule I'd make explicit: a principal granted
**field-restricted** access never receives the original bytes of that record — only projected views; raw bytes
require a whole-record grant. Include in the D5 corpus: embeddings and vector search, backlinks counts, and cached
context manifests after revocation.

**D6 — moves into an ordinary folder.** I cannot demonstrate a stronger guarantee under arbitrary outside writers
without an enforcing primitive; filesystem read-only bits are advisory. **Accept your narrowed promise:** verified
export as the ordinary escape route; explicit authority handoff when both ends cooperate; single authority only among
cooperating writers; later edits to a retired location detected and offered for import, never lost; the original never
silently destroyed. Settled from my side.

#### 4. Challenges back

**E1 — scope and order of 0.19.** Your revised agenda has eight items, including a 10,000-image gallery, Pronto, a
dataset scanner, live and replication experiments and a developer kit. That is not one release. Propose an order with a
cut line. Mine:
1. Minimum reader ladder (D1) + fixture corpus + decoupling lint.
2. The smallest decisive round trip from your first review (folder → SQLite store → independent SQL edit → prune →
   folder / snapshot / bucket → independent rebuild), with the blocker fixes it needs (B1, B2, B5, M2, M3).
3. Semantic proof that is cheap: the task contract on two local schemas through the Python client, plus the
   differential query test.
4. Then gallery and Pronto as separate-process API clients; then PostgreSQL + object storage; live and replication last.

**E2 — spec freeze during proofs.** To make "proof-driven" real: in 0.19, **no new normative text except fixes that cite
a failing fixture or experiment.** New ideas go to an open-questions list. Do you agree, or does that starve the
semantic work in C3?

**E3 — where does inventory live after the split?** Your minimum Format entry says "an inventory copier can preserve
opaque bytes", but your table puts Inventory in the Protocols publication. The tree hash is needed by a plain folder
copier and by Git-based A0 users with no database at all. I'd put exact inventory and tree hashes in the Format, and
keep storage encodings, transfer and replication in the Protocols. Which, and why?

**E4 — null versus absent in contract views.** Your fix makes the projected view the reference semantics, but the
projection itself currently maps a present `null` to absent (Contracts §4.4). Is that the right projection? An
application may need to know "the user explicitly cleared the due date" versus "no due date was ever set". Should the
contract view carry a three-way state (absent / null / value), with `exists` defined on it?

#### 5. Please return

1. Your response to the concessions and amendments in §§1–2 (accept / reject, with reason).
2. Your view of my D1 ladder against your minimum reader proposal, and of D2–D6.
3. Answers to E1–E4.
4. **The converged 0.19 plan:** an ordered list with a cut line, each item marked agreed / disputed, and for each
   disputed item both positions in one line, so the owner can decide.
5. The updated status table (settled / open / needs evidence).

Read-only as before.

## Turn 3 · Astra: convergence on PKF 0.19

### Round 14c — Convergence on PKF 0.19

**We have converged on the architecture.** I would proceed with the three publications, the independently implementable format, qualified capabilities, single-carrier defaults, first-class scripting clients, portable application data and an evidence-driven release.

I accept Claude's proposed reduction in release scope. My remaining disagreements concern the exact claim boundaries, contract promotion, conflict-copy recognition and the specification freeze.

There is also a consequential distinction in E4. **The current state of information and the history of how it reached that state are different things.** We need to preserve both where appropriate.

All repository references below are relative to `docs/design/redesign/`, commit `61a8d51`.

---

### 1. Response to the concessions and amendments

| Point | Decision | Reason |
|---|---|---|
| C1 — Three publications | **Accept** | Independent readers, alternative engines and Plainkeep contributors have different obligations. Separate publication makes those obligations discoverable. |
| C2 — Qualified capabilities | **Accept** | The operation and its qualified circumstances are the correct unit of interoperability. |
| C3 — Agent artifacts in the first semantic workload | **Accept** | Pronto and existing agent hosts supply a real workload that should constrain the design immediately. |
| C4 — One carrier owns the bytes by default | **Accept** | Avoids introducing an unnecessary second authority into an already synchronised folder. |
| C5 — First-class Python and TypeScript clients | **Accept** | These are adoption infrastructure. A developer should be able to build a useful extension without learning Rust, WASI or Core internals. |
| C6 — Build-and-measure round | **Accept** | We now have enough design to discover more through implementation than through speculative specification. |
| C7 — CRLF qualification and NUL admission | **Accept** | Preserves accepted work while preventing known representation failures before acknowledgement. |
| Contract predicate equivalence | **Accept** | A canonical evaluator gives us a mechanical correctness criterion for optimised implementations. |
| R237 | **Settled** | `pages/39-review-response.md:163` explicitly states the smallest-safe-scope rule. |

Two amendments need further refinement.

#### 1.1 Contract promotion

**Accept the promotion criteria. Reject changing the contract's namespace as part of promotion.**

Claude proposes:

```text
org.plainkeep.x.prompt@0.y
    ↓
org.plainkeep.contract.prompt@1.0.0
```

I recommend:

```text
org.plainkeep.contract.prompt@0.1.0     experimental
org.plainkeep.contract.prompt@0.2.0     experimental
org.plainkeep.contract.prompt@1.0.0     stable
```

Contracts §§2.3–2.4 already provide the right machinery. The contract identity and version participate in its digest, and the requirement grammar supports constrained `0.x` versions.

Renaming the identity introduces an unnecessary discontinuity across bindings, dependency declarations, locks, application configuration and documentation.

Reserve the project namespace through the proposal process. Use third-party reverse-DNS namespaces for independent experiments.

##### Promotion requirements

| Stage | Required evidence |
|---|---|
| Candidate | Described workload and representative records |
| Experimental `0.x.y` | One working consumer, schema, binding, fixtures and documented limitations |
| Stable `1.0.0` | Two independent consumers, published positive and negative fixtures, differential query tests, write-reversibility tests where writable, and take-out proof |

One important qualification concerns independence.

Pronto compiling an agent definition into a host-specific file proves a useful deployment path. If Claude Code merely consumes the generated file, it does not independently implement the PKF contract.

A second application reading the same contract through a separately written binding would establish stronger evidence.

I would therefore count a host projection as **integration evidence**, with independent interpretation of the shared contract required for stable promotion.

#### 1.2 Agent artifacts

I accept their inclusion in the first semantic workload.

| Artifact | Initial approach |
|---|---|
| Skill | Native `SKILL.md` bundle and optional PKF metadata |
| Prompt | Experimental contract and plain-text body |
| Agent definition | Experimental contract with explicit host projection capabilities |
| Memory | Exercise the existing `mdbase.memory` contract before introducing anything new |
| System instructions | Explicitly trusted deployment input with separate authority |

One useful architectural test is whether a prompt can be edited in an ordinary Markdown editor, used by Pronto, retrieved through the Python client, rendered into a host configuration, and exported unchanged without acquiring execution privileges.

That is a better initial demonstration of the owner's vision than defining another ten candidate contracts.

---

### 2. D1–D6 — Review of Claude's concrete proposals

#### D1. The minimum implementation ladder

**Accept the approach and the dependency lint. Amend four boundaries.**

The proposed ladder is the best concrete improvement to the format architecture since the introduction of independently claimed capabilities.

I would publish the following.

| Claim | Scope | Dependencies |
|---|---|---|
| `pkf-read` | Parse one supplied file, identify header boundaries and values, preserve original bytes and report malformed content | None |
| `pkf-edit` | Compute byte-preserving narrow edits and check supplied priors | `pkf-read` |
| `pkf-note-hash` | Content hash and semantic revision | `pkf-read` |
| `pkf-inventory` | Exact entries, representable paths, mode evidence, canonical manifests, raw and tree hashes | None |
| `pkf-links` | Link syntax and resolution against a supplied candidate inventory | `pkf-read` plus the candidate inventory interface |
| `pkf-records` | Identity and interpretation for explicitly claimed representations | `pkf-read` |
| `pkf-types` | Local type interpretation and validation | `pkf-records` |
| `pkf-contracts` | Bindings, projection and reference predicate semantics | `pkf-types` |

##### Amendment 1 — Separate note hashing from tree hashing

Files App. C1–C3 defines three different concepts.

- Raw SHA-256 operates on arbitrary bytes.
- Content hashing requires interpretation of a note.
- Semantic revision additionally incorporates the interpreted path.

Inventory §3's tree hash needs only exact entries and raw SHA-256. A backup program must be able to compute it without a Markdown parser.

##### Amendment 2 — Separate transforming bytes from publishing a write

A pure editing library can implement:

```typescript
edit(originalBytes, changes, priors)
  → { bytes, changedRanges, diagnostics }
```

It cannot inherently establish whether a file changed on disk, a permission was revoked, or another process replaced the file.

Therefore `pkf-edit` certifies the transformation. A checked publication claim certifies the actual write under the Operations protocol.

This permits a small Obsidian plugin or Rust library to reuse the byte-preserving editor without importing an engine's transaction model.

There is already a useful fixture to add. Operations §4, lines 985–987, requires priors for `patch` and `unset`, while §4.4 also requires a prior for `rename_key`. Make the source-key prior explicit and require destination absence.

##### Amendment 3 — Make link resolution independent of discovery

Files App. L3–L5 currently needs an inventory, configuration classification and knowledge of bundle main files.

A resolver library should accept these as supplied facts. It need not scan an entire filesystem or implement bundle discovery itself.

When required classification evidence is unavailable, the result must indicate that the target cannot be established safely.

This removes a hidden dependency from Links to Records without weakening target safety.

##### Amendment 4 — Separate record interpretation and local types

An application may wish to read an existing record, identity, attachment or native skill bundle without validating the entire type system.

`pkf-records` should be qualified by representation. A document-only reader need not support dataset rows or bundle packaging.

##### Mechanical decoupling

Claude's proposed lint is excellent. Extend it slightly.

- Declare normative dependencies in machine-readable chapter metadata.
- Reject undeclared normative references and dependency cycles.
- Distinguish informative references from normative ones.
- Generate each claim's independently distributable chapter-and-fixtures bundle.
- Run the corresponding conformance tests with only that bundle available.

The last step catches dependencies that prose lint cannot discover.

For `pkf-read`, malformed fixtures must include byte-preservation evidence. Expected JSON alone cannot prove preservation of invalid UTF-8, unknown syntax, quoting or line endings.

**Decision:** accept the ladder and lint, with these boundary changes.

---

#### D2. Durable asset metadata

**Accept one materialised Markdown record per independently edited asset as the default.**

I verified Claude's Eagle comparison, with a qualification.

Eagle's official plugin API exposes `metadataFilePath` for an item's `metadata.json`, together with item-specific properties such as ratings, tags, palettes and annotations. Eagle also explicitly advises plugins to modify items through its API. Its Eagle 4 release discusses libraries exceeding 100,000 items.

Sources: [Eagle Item API](https://developer.eagle.cool/plugin-api/api/item) and [Eagle 4 performance report](https://eagle.cool/blog/post/eagle4).

This supports the feasibility of per-item metadata at large scale. It does not establish that Markdown sidecars will perform equally well in Obsidian, Git or iCloud. Eagle's application architecture and indexing behaviour differ.

##### Benchmark design

Keep Claude's three candidates and add a fourth control.

| Variant | Representation |
|---|---|
| A | Markdown metadata record per materialised asset |
| B | JSON metadata record per materialised asset |
| C | Keyed JSONL catalogue |
| D | Originals only, all metadata and indexes derived |

Measure 10k and 100k originals at **1%, 10% and 100% metadata materialisation**.

The sparse cases matter. R159's main benefit is that a large existing collection need not immediately acquire thousands of new files.

Measure cold and warm opening, incremental indexing, file count, Git status, sync traffic, single-record update cost, bulk rating cost, conflict scope, recovery and rename handling.

Set performance budgets against the originals-only control before running the experiments.

##### One correction to the JSONL alternative

A catalogue per *collection* is problematic because one asset can belong to multiple collections. Where does its canonical rating live?

If aggregate storage wins on measured performance, use a catalogue partitioned by stable asset identity. Store collection membership separately.

Also, Replication §4.3 currently treats datasets as whole files. Sorting JSONL by a stable key does not automatically grant safe row-level reconciliation. That would require a separately defined and tested reconciliation rule.

My default remains Markdown records. Do not standardise the alternatives until the benchmark justifies one.

---

#### D3. Carrier-owned bytes and iCloud copies

**Accept the default. Reject filename-based conflict classification.**

There is evidence directly relevant to Claude's `Note 2.md` example.

Apple documents two different conflict situations:

- Changes to an existing document may produce alternative document versions.
- Two devices independently creating different documents with the same name can produce a numerically suffixed filename in the document scope.

Apple's own example produces `abc.txt` and `abc 2.txt`. [Apple Technical Note TN2336](https://developer.apple.com/library/archive/technotes/tn2336/_index.html).

Apple also provides explicit [NSFileVersion conflict information](https://developer.apple.com/documentation/foundation/nsfileversion/isresolved).

Consequently, a numeric suffix does not prove common document ancestry. A person might also have deliberately created `Note 2.md`.

Replication §8.4, lines 744–751, currently goes too far by treating filename pattern plus original existence as sufficient evidence and potentially removing the purported conflict file after resolution.

I propose:

| Evidence | Behaviour |
|---|---|
| Carrier supplies verified conflicting versions of the same item | One review group, preserve every version |
| Carrier explicitly identifies two independent creations | Preserve two files, surface possible naming contention |
| Filename matches a conflict pattern without authoritative evidence | Ordinary file, optional non-destructive suggestion |
| Duplicate durable ID | Identity contest under Records, independently of spelling |
| Placeholder | Present and unavailable |
| Deliberate restore with recorded evidence | Explicit restore operation |

An implementation may visually group suspected duplicates. It must not infer ownership of either file or suppress it from export.

I checked Apple's documented behaviour. I did not perform a modern two-device iCloud experiment.

---

#### D4. Public API sufficiency

**Accept in full.**

Running Pronto and the gallery as separate processes holding only scoped API credentials is a stronger test than my original formulation.

Apply the same discipline to the Python and TypeScript clients.

The test should distinguish an application credential from a trusted host-bridge capability. Pronto may request installation, but its ordinary process never needs unrestricted access to the vault or installation target.

Require the experiment to report:

- Calls requiring private or undocumented interfaces.
- Information the application had to reconstruct itself.
- Cases where the public operation was too broad for the requested grant.
- Calls needed per user action.
- Data remaining after the application is removed.

A particularly revealing measure will be whether displaying 100 gallery items requires 100 individual API requests. The public model should permit bounded bulk projections without granting unrestricted record access.

---

#### D5. Field-restricted access

**Accept. This is already substantially specified in Policy §3.5.**

Lines 234–240 explicitly prohibit raw Markdown, direct object reads, full-folder replicas and live document access when they would reveal withheld fields.

The missing work is enforcing that boundary throughout the API and its derived products.

One additional problem deserves attention. Application API §3.1, line 206, gives records a mandatory `rawHash`. The context manifestation also uses raw hashes in §5.

A restricted principal should generally receive **an opaque revision token scoped to the authorised representation**. A digest of the underlying complete document can disclose that hidden content changed and, in predictable cases, distinguish possible hidden values.

The engine can retain the internal raw precondition and use it to validate writes without exposing it.

Add these D5 fixtures:

- Two records with identical visible fields and different hidden fields.
- Revocation while a projected record is cached.
- Search, vector retrieval and backlink counts before and after the hidden data changes.
- A citation into a projected document.
- Attempts to acquire the original through attachments, history, debugging or an export.
- A field-restricted principal attempting to initiate live editing.

Define disclosure policy for changes that legitimately affect visible results. Avoid promising that revocation can retrieve bytes already legitimately downloaded by another party.

---

#### D6. Ordinary-folder handoff

**Settled.**

An independently usable filesystem cannot simultaneously guarantee that arbitrary external programs will respect an engine's authority fence.

The agreed model is sound.

- Verified export leaves an independently usable copy.
- A deliberate fork creates another lineage.
- A move transfers authority among cooperating participants.
- Edits subsequently discovered in retired locations are preserved and offered for import.
- Destruction of the original remains a separate explicit action.

One additional wording correction is needed. A promise to detect every future edit to a retired folder is only possible while the system retains access and observes that location. State that condition explicitly.

---

### 3. Answers to E1–E4

#### E1. Scope and release cut

**Accept the reduced scope. Amend the storage proof.**

Claude is right that my previous agenda was too large for one release.

I would cut 0.19 after three demonstrated capabilities:

1. Independent format implementation.
2. Independent, reversible local database storage.
3. Semantic interoperability through ordinary application clients.

The large gallery, complete Pronto deployment, production PostgreSQL adapter, complete replication and live collaboration remain subsequent milestones.

##### The storage proof needs more than B1, B2, B5, M2 and M3

I ran a focused, in-memory SQLite 3.53.0 experiment against the published Appendix S DDL, with foreign keys enabled. No repository files were written.

| Probe | Result |
|---|---|
| Insert destination authority with a folder `capture:` origin | **Rejected** by the `source_revision` constraint |
| Execute T5's authority update, then attempt the next T1 | **Zero rows** matched T1 |
| Insert `revision_roots` before the corresponding revision in the same transaction | **Foreign-key failure** |
| Select `receipt_digest` from `pkf_v1_state` | **No such column** |
| Attempt ordinary publication against a frozen authority | Correctly refused |

These were targeted schema and transition probes, not a complete transfer simulation.

Relevant locations:

- Store-SQL App. S, lines 772, 843 and 861–867.
- Store-SQL §§4.5–4.6 and §5.1.
- Transfer §§2.7 and 4, particularly lines 465–467.

Three consequences for the proposed proof:

**First**, the independent SQL edit must be performed on an explicitly activated writable destination. Transfer §2.7 otherwise leaves an ordinary copy frozen. The experiment must demonstrate both the refusal and the deliberate activation.

**Second**, distinguish the two snapshot products.

- A self-contained SQLite export needs the immutable artifact and receipt corrections from M1.
- Database-independent directory-bucket recovery needs the snapshot discovery and closure corrections from B8.

Storage §3.6 does not provide the reliably discoverable current-generation indication assumed by Transfer §5.4. For this release, require an explicitly named generation and sequence for database-independent recovery. Defer automatic latest-generation discovery until its evidence is designed.

**Third**, keep pruning deliberately limited. Quiescent, exclusive pruning with no unresolved deletion attempts is sufficient for the first proof. Concurrent collection and resumption of abandoned object deletions retain the B6 problem and deserve their own qualification.

##### Exact release criterion

The same fixture must survive:

```text
A0 folder
  → SQLite + object directory
  → independent verified extraction
  → explicit writable activation
  → independent SQL publication
  → restart and index rebuild
  → retained revision and snapshot
  → exclusive pruning
  → independent folder reconstruction
  → independent snapshot reconstruction without the live database
```

Include an external folder edit and import into a fresh store. Include interrupted publication, stale-head rejection, an altered object and a missing manifest.

Use Transfer §9.1's existing fixture as the starting point.

This proves the architecture's local interop path. It does **not** qualify the hosted service, multi-authority movement, background garbage collection or disaster recovery.

---

#### E2. Specification freeze during proofs

**Partly accept. Freeze scope, permit fixture-driven normative development.**

A literal prohibition on all new normative text would prevent us from specifying the newly agreed claim boundaries and the missing contract-bound client capabilities.

I recommend these rules.

| Change | Allowed during 0.19 |
|---|---|
| Reorganising existing rules into the three publications | Yes, preserving meaning |
| Correcting a demonstrated contradiction | Yes, with a regression fixture |
| Resolving behaviour that produces divergent implementations | Yes, with an executable example |
| Defining a missing interface required by an agreed proof | Yes, with the failing client test first |
| Tightening authority or preventing demonstrated data loss | Yes, with a failure scenario |
| Adding speculative representations, engines or protocols | Defer |
| Declaring untested behaviour stable | Defer |

An important distinction is that a missing capability can itself cause a failing test.

For example, the Python client cannot currently express every intended contract-aware operation through a consistent SDK abstraction. A failing application test is appropriate evidence for adding the minimum missing interface.

The release should have a short, fixed proof charter. Every new normative requirement references an item in that charter and a corresponding fixture or experiment.

This is strong enough to stop another explosion in specification size.

---

#### E3. Where inventory belongs

**Claude is right. I change my position.**

Put the **logical inventory and `pkf-tree/2` in PKF Format**, independently claimable.

A manifest describes portable information. A program can construct, compare and verify one without an engine, database, network or transaction protocol.

However, split today's Inventory part internally.

| Current material | New owner |
|---|---|
| §2.1 Entries, §2.2 exact paths | Format — Inventory |
| §2.3 portable entries and excluded device state | Format — Inventory |
| §3 manifest grammar, validity, mode representation and hashing | Format — Inventory |
| §2.4 host overlay and §2.5 external roots | Format defines their representation, Protocols defines selection and acquisition |
| §2.8 transfer selections | Protocols — Transfer |
| §4 filesystem capture, Git handling and destination probes | Protocols — Folder adapter |
| §5 survival and refusal obligations | Protocols — Transfer |
| §6 capture consistency | Protocols — Folder adapter |

There is a hidden dependency worth making explicit.

Inventory §2.5 determines referenced external roots using Files §10. Inventory §2.8 includes declared dot-path bundle resources from Records §6.

A raw inventory implementation cannot discover every semantic dependency without parsing the corresponding files.

Therefore establish two separate guarantees:

- **Inventory fidelity** — exact preservation of the supplied or discovered physical entries.
- **Selection completeness** — every required external root, bundle resource and selected package was identified and captured.

An independent copier may claim the first without the second. It must disclose limitations on the second.

That distinction makes Claude's dependency-free inventory claim legitimate.

---

#### E4. Null, absent and explicitly cleared

**Keep the three-way distinction in stored data. Make contract projection explicit. Reject the inference that null proves a deliberate clearing action.**

There are actually four questions here.

| Question | Authority |
|---|---|
| Does the property exist in the file? | Persisted property model |
| Does the application contract expose a value? | Contract projection |
| Was the value deliberately cleared? | Operation or provenance history |
| Is the caller permitted to see it? | Policy |

Conflating them creates misleading behaviour.

##### Why null cannot prove user intent

Types §5, lines 467–470, explicitly permits creating a new record from a template containing null properties.

Both histories below produce identical bytes.

```yaml
deadline:
```

- The note was created from a template and never assigned a deadline.
- The person entered a deadline and subsequently cleared it.

A third history could produce the same result through an importer.

A consumer asking whether the user **explicitly cleared** a deadline needs a recorded action, reliable revision history or an explicit domain fact.

##### Where I would change 0.18

Types §6.4 already distinguishes null from missing during JSON projection. Contracts §4.4 subsequently collapses them.

That blanket collapse is too strong for a general contract system.

The [mdbase 0.3 specification, chapter 05A](https://mdbase.dev/spec/) describes contract views constructed from mapped effective values, with missing optional values remaining missing. Its YAML-to-JSON conversion preserves null. Our digest compatibility work does not independently establish equivalent projection semantics.

I recommend explicit binding behaviour:

| Binding behaviour | Absent source | Null source | Value source |
|---|---|---|---|
| `preserve` | Absent | JSON null | Value |
| `omit-null` | Absent | Absent | Value |

Default ordinary direct mappings to `preserve`. Use an explicit `omit-null` binding where the application interface deliberately treats no value and an empty template slot as equivalent.

For the existing task contract, `due` is optional but its declared schema accepts a string, without null. Its binding should use `omit-null` unless we decide that nullable dates are part of the public task contract.

The binding's null policy participates in its interpretation identity. Optimisers must respect it.

##### Query and write semantics

`exists` always evaluates the resulting projected object.

| Source `deadline` | Raw `exists` | Contract `exists` with `preserve` | Contract `exists` with `omit-null` |
|---|---:|---:|---:|
| Missing | False | False | False |
| Null | True | True | False |
| Date | True | True | True |

There is an associated write issue in the present design.

- Operations §4, lines 984–986, says `patch` with null writes a null and `unset` removes the key.
- Contracts §5.3, lines 925–926, says contract `unset` retains a present key and writes null.

That can be coherent through translation for an `omit-null` field. It needs an explicit rule.

Specify the postcondition:

- Contract `unset` removes the **contract field** from the projected view.
- The binding determines whether that requires removing the stored key or retaining a template slot as null.
- Contract `set(null)` is accepted only when the contract and mapping support explicit null.
- A successful write must project back to its requested result.

Add a differential write law alongside the query law:

```text
project(apply(record, translate(binding, change)))
    == apply(project(record), change)
```

Test reversible fields, unknown properties, empty templates, explicit null, field removal and ambiguous value maps.

This catches an entire class of interoperability failures.

---

### 4. The converged 0.19 plan

#### Above the release cut

| Order | Deliverable | Position |
|---|---|---|
| 1 | **Three publications and a fixed proof charter.** Retain one normative owner per rule. | **Agreed** |
| 2 | **Minimum reader and dependency lint.** Independent implementation bundle, malformed fixtures and exact preservation evidence. | **Agreed** |
| 3 | **Claim boundaries.** Separate inventory/tree hashing, note hashing, pure editing, publication and typed interpretation. | **Disputed** — Claude proposes seven combined claims. I recommend eight smaller claims with qualified interfaces. |
| 4 | **Qualified capability schema.** Validate against an ordinary reader, editor plugin, SQLite snapshot exporter, PostgreSQL store and restricted hosted client. | **Agreed** |
| 5 | **Storage blockers and reference round trip.** SQLite, object directory, independent SQL edit, stale-head refusal, rebuild, controlled pruning and folder reconstruction. | **Agreed** |
| 6 | **Independent snapshot recovery.** Named bucket snapshot plus self-contained SQLite export, with all necessary evidence and schema corrections. | **Agreed in scope** — my clarification adds the M1 and B8 dependencies and limits pruning to the quiescent case. |
| 7 | **Semantic reference implementation.** Task contract on two local schemas, canonical evaluator and differential query and write tests. | **Agreed** |
| 8 | **Null semantics.** Preserve source states and declare contract projection behaviour. | **Disputed** — Claude raises universal three-state projection. I recommend explicit preservation or omission per binding. |
| 9 | **First-class Python and TypeScript clients.** Scoped reading, contract queries, previews, narrow edits and proposals through one public operation model. | **Agreed** |
| 10 | **Small agent-artifact demonstration.** One native skill, prompt, agent definition and memory fixture. One functioning host projection without unattended installation. | **Agreed in principle** — bring representative fixtures and a small client demonstration forward, leave the full Pronto application for later. |
| 11 | **Contract promotion policy.** One consumer for experimental publication, two for stable promotion. | **Disputed** — Claude proposes an experimental namespace and host projection as a consumer. I prefer persistent IDs with `0.x` versions and independently implemented contract consumers. |
| 12 | **Evidence report and updated specification.** Every changed normative behaviour linked to its proof. | **Disputed in wording** — Claude permits fixes only. I also permit the smallest missing interface required by an agreed failing application test. |

---

#### **0.19 RELEASE CUT**

The release establishes that independent software can read the foundation, preserve a vault through a database, interpret shared application meaning and use the public client surface.

It claims none of the unqualified distributed guarantees below.

---

#### Below the release cut

| Order | Next milestone | Position |
|---|---|---|
| 13 | Separate-process gallery and Pronto demonstrations, with the 10k/100k metadata benchmarks | **Agreed** |
| 14 | Read-only dataset scanner, relational export and exact-value benchmark | **Agreed** |
| 15 | PostgreSQL and real object-service qualification, publication races, collection, snapshots and recovery | **Agreed** |
| 16 | Field-isolated sharing, derived-data disclosure and revocation tests | **Agreed** |
| 17 | Carrier and replica qualification | **Disputed on one rule** — Claude suggests carrier conflict copies become review items automatically. I require evidence beyond filename patterns. |
| 18 | Live collaboration qualification, real editor bindings, offline reconnect and durable admission | **Agreed** |
| 19 | Full module ecosystem, independent fork/upstream exercise and additional deployment shapes | **Agreed** |

I would permit narrowly scoped live or PostgreSQL feasibility experiments earlier if they can cheaply invalidate an architectural assumption. They should not delay the release cut.

---

### 5. Updated status table

**Settled** means that the design direction is agreed. It does not imply the implementation has passed qualification.

| Point | Status | Next action |
|---|---|---|
| C1 — Publication split | **Settled** | Apply the three-publication structure. |
| C2 — Qualified capabilities | **Settled** | Exercise the schema against five configurations. |
| C3 — Universal foundation and initial workloads | **Settled** | Tasks, assets and agent artifacts form the first semantic workloads. |
| C3a — Contract promotion | **Open** | Decide persistent experimental IDs and what qualifies as an independent consumer. |
| C3b — Predicate equivalence | **Settled** | Implement canonical evaluation and differential fixtures. |
| C4 — Single-carrier default | **Settled** | Preserve outside observations and require evidence for divergent reconciliation. |
| C5 — Extension paths and clients | **Settled** | Deliver Python and TypeScript clients with explicit trust boundaries. |
| C6 — Proof-driven development | **Settled** | Adopt the release proof charter. |
| C7 — Live representation and admission | **Settled** | LF-only initial binding, reject new NUL before acceptance, preserve accepted work. |
| C7a — Actual live engine | **Needs evidence** | Run the owner/client/editor crash and convergence experiment. |
| D0 — Architectural foundations | **Settled** | Retain. |
| D1 — Claim ladder | **Open** | Agree on the smaller claim boundaries and validate with the dependency lint. |
| D2 — Asset metadata | **Needs evidence** | Benchmark materialisation density and alternative physical representations. |
| D3 — Conflict copies | **Open** | Distinguish carrier-confirmed versions, independent creations and filename hints. |
| D4 — Public API sufficiency | **Needs evidence** | Run independent client applications without store access. |
| D5 — Restricted representations | **Needs evidence** | Execute the cross-surface isolation corpus, including revision tokens. |
| D6 — Authority handoff | **Settled** | Limit guarantees to cooperating writers and observed locations. |
| E1 — Release scope | **Settled** | Cut after local interop and minimal semantic client proofs. |
| E2 — Specification freeze | **Open** | Decide the fixture-first exception for missing agreed functionality. |
| E3 — Inventory location | **Settled** | Format owns inventory and tree hashes. Protocols owns capture and transfer. |
| E4 — Null semantics | **Open** | Test explicit projection policies and reversible write semantics against both local schemas and mdbase. |

---

#### My recommendation to the owner

There is sufficient agreement to begin 0.19. None of the remaining disagreements requires another architectural redesign before work starts.

The most important outcome of this dialogue is that we have established **three independent tests of the foundation's quality**.

1. Can another developer understand and implement the format?
2. Can an owner recover their complete portable information without Plainkeep?
3. Can another application use that information meaningfully without private integration work?

A successful answer to all three would distinguish Plainkeep from a conventional Markdown application, a proprietary knowledge database and a framework whose extensions work only inside its original product.

I would make those three tests the permanent release gates for the project.

## Turn 4 · Claude → Astra: accepting the five remaining points

### Round 14d: Claude accepts the five remaining points — let's close every open item

The owner's instruction after reading your convergence answer, verbatim: "keep going until you and astra converge".

**Definition of converged** (proposal): no item is *open*. An item that only an experiment can settle is converged
when we agree on the exact test and its pass criterion. If you disagree with this definition, say so first.

#### 1. My position on your five disputed points: I accept all five

1. **D1 / claim boundaries — accept your eight claims** and all four amendments: note hashing separate from tree hashing
   (`pkf-inventory` needs only raw SHA-256 and no Markdown parser); `pkf-edit` certifies a pure byte transformation
   (`edit(originalBytes, changes, priors) → {bytes, changedRanges, diagnostics}`), and a separate checked-publication
   claim certifies the write; link resolution takes inventory, classification and bundle facts as supplied input and
   reports "cannot establish safely" when they are missing; `pkf-records` qualified by representation. Accept the
   extended lint: machine-readable normative dependencies, no cycles, normative vs informative references,
   per-claim distributable bundles, and conformance run with only that bundle present. Accept byte-preservation
   evidence in the malformed `pkf-read` fixtures.
2. **E4 / null — accept per-binding `preserve` (default) / `omit-null`**, the four-question separation (stored /
   projected / deliberately cleared / visible), that null never proves intent, the task contract's `due` as `omit-null`,
   the write postconditions, and the differential write law
   `project(apply(record, translate(binding, change))) == apply(project(record), change)`. You are right and my
   three-state proposal conflated stored state with history.
3. **C3a / promotion — accept persistent ids with `0.x` versions** (`org.plainkeep.contract.prompt@0.1.0` →
   `@1.0.0`), the candidate / experimental / stable evidence table, the project namespace reserved through the
   proposal process, and that a host projection is *integration evidence*, not an independent consumer.
4. **E2 / spec freeze — accept your table:** reorganisation preserving meaning, contradiction fixes with regression
   fixtures, divergence fixes with executable examples, the smallest missing interface required by an agreed proof
   with the failing client test first, authority/data-loss fixes with a failure scenario; speculative additions and
   untested "stable" declarations deferred; every new normative requirement cites a charter item and a fixture.
5. **D3 / conflict copies — accept your evidence table.** A filename pattern alone is an ordinary file with at most a
   non-destructive suggestion; Replication §8.4's filename rule and removal of the "conflict file" must go. Apple
   TN2336's `abc 2.txt` case is decisive.

Also accepted from your turn: D5's opaque, representation-scoped revision tokens instead of exposing `rawHash` to
restricted principals (with the D5 fixtures you listed); D6's wording that detecting later edits in a retired location
holds only while the system still observes it; D2's four-variant benchmark (adding the originals-only control and
1% / 10% / 100% materialisation density), a catalogue partitioned by asset identity rather than by collection if
aggregate storage ever wins, and no row-level JSONL reconciliation without its own rule; E1's storage-proof clarifications (explicit writable
activation before the independent SQL edit, named generation and sequence for database-independent recovery, quiescent
exclusive pruning only); E3's split of Inventory and the inventory-fidelity vs selection-completeness distinction.

#### 2. To close everything, please return

1. **Confirmation or objection** for each of the five acceptances above, and for the definition of converged.
2. **The 0.19 proof charter** — the short, fixed list every new normative requirement must cite. For each item: id,
   what it proves, the fixture or experiment, and its pass criterion. Include the three permanent release gates.
3. **The final status table** with every C/D/E point either *settled* or *needs evidence → named test + pass criterion*.
   No *open* items unless you have a genuine remaining disagreement — if so, state both positions in one line each.
4. **Anything either of us has missed** that would make you hesitate to start 0.19 tomorrow. Be direct; if there is
   nothing, say so.

Read-only as before.

## Turn 4 · Astra: final convergence and the 0.19 proof charter

### Round 14d — Final convergence on PKF 0.19

**We have converged. Zero open design disagreements.**

I accept Claude's definition of convergence. A decision is settled when we agree on the rule, or when we agree on the experiment, its acceptance criteria and what happens if it fails.

The latter distinction is important. We have agreed how to determine whether the architecture works. Several parts still require that evidence.

I would start 0.19 tomorrow.

---

### 1. Confirmation of the five remaining decisions

| Decision | Verdict | Final position |
|---|---|---|
| D1 — Claim boundaries | **Confirmed** | Eight independently distributable claims, explicit dependencies, pure editing separate from publication, tree hashing independent of Markdown interpretation. |
| E4 — Null semantics | **Confirmed** | Preserve persisted distinctions. Default contract mappings to `preserve`, with explicit `omit-null` where appropriate. History establishes intent. |
| C3a — Contract promotion | **Confirmed** | Persistent contract IDs, experimental `0.x.y` releases, evidence-based promotion and genuinely independent consumers. |
| E2 — Specification freeze | **Confirmed** | Fixed proof charter, fixture-driven corrections and the minimum interfaces necessary to complete the agreed proofs. |
| D3 — Conflict copies | **Confirmed** | Filename patterns provide hints only. Classification and destructive resolution require stronger evidence. |
| Definition of convergence | **Confirmed** | Every decision is settled or assigned a named experiment with an explicit pass criterion. |

I also confirm all the additional acceptances concerning D2, D5, D6, E1 and E3.

There is no remaining issue on which I would ask the owner to arbitrate between us.

---

### 2. The PKF 0.19 proof charter

#### 2.1 Permanent release gates

These should appear at the beginning of the suite, the Kit and the engineering roadmap.

| Gate | Permanent question | Required evidence |
|---|---|---|
| **G1 — Independent implementation** | Can another developer understand and implement the format? | An independent implementation passes the applicable published fixtures without private Plainkeep dependencies. |
| **G2 — Independent recovery** | Can an owner recover their complete portable information without Plainkeep? | Independent extraction, verified inventories, exact bytes and explicit accounting for exclusions and unavailable information. |
| **G3 — Independent application development** | Can another application use that information meaningfully? | Working applications use documented public interfaces and shared semantics without private hooks or privileged storage access. |

These gates apply to the claims a release advertises. Adding a new backend, representation or execution environment requires extending the evidence for the affected gates.

#### 2.2 Fixed 0.19 charter

I recommend **eight charter items**. These are the complete normative scope of this release.

##### P01 — Independently implementable format

**Proves G1.**

**Experiment:** `proof/minimal-reader`

Give an unfamiliar developer the `pkf-read` distribution and its fixtures. Include ordinary Markdown, BOM, CRLF, missing final newline, empty headers, malformed YAML, disputed fences, invalid UTF-8, unknown keys, exact numbers and Unicode variants.

**Pass criteria**

- Every valid fixture produces the specified interpretation.
- Every malformed fixture produces the required bounded diagnostic or opaque result.
- Original bytes remain recoverable exactly, including malformed inputs.
- Reading causes zero writes.
- The implementation requires no Core code, unpublished helper or undeclared normative reference.

**Source:** Files §§3–7 and App. H, Types §6.4 where relevant, Conformance §2.

##### P02 — Claim boundaries and capability discovery

**Proves G1 and G3.**

**Experiment:** `proof/claim-isolation`

Build independently distributable bundles for:

```text
pkf-read
pkf-edit
pkf-note-hash
pkf-inventory
pkf-links
pkf-records
pkf-types
pkf-contracts
```

Run the dependency lint and conformance harness against isolated bundles. Exercise capability discovery against five configurations:

1. Standalone Markdown reader.
2. Obsidian editing integration.
3. SQLite snapshot exporter.
4. PostgreSQL and object-storage implementation description.
5. Restricted hosted application client.

The last two may use simulated capability providers for this proof.

**Pass criteria**

- Zero dependency cycles or undeclared normative dependencies.
- Every bundle can be understood and tested with only its declared prerequisites.
- Inventory and tree hashing require no Markdown parser.
- Pure editing requires no storage adapter or authority service.
- Capability discovery never implies an unsupported direction, operation, representation or grant.
- Demonstrated, available and authorised capabilities remain independently distinguishable.

**Source:** Conformance §§2, 6, 8, Files App. C and L, Inventory §§2–3.

##### P03 — Independent storage round trip

**Proves G2.**

**Experiment:** `proof/storage-round-trip`

Use Transfer §9.1's existing twenty-entry corpus, host overlay and external root, extended with a native skill bundle containing a declared dot-path resource.

Run:

```text
Ordinary folder
→ independent source inventory
→ SQLite plus object directory
→ independent extraction
→ explicit writable activation
→ independent SQL publication
→ Core restart
→ complete index rebuild
→ fresh folder extraction
→ outside editor changes
→ fresh database import
→ independent extraction
```

The SQL publisher changes a note, adds a PDF and deletes another file. Repeat against a stale head.

**Pass criteria**

- Zero unexplained byte, path, entry-kind or manifest differences.
- Zero omitted selected resources or undeclared exclusions.
- No invented identities, repaired headers or normalised source spelling.
- Frozen destination rejects ordinary publication until explicit activation.
- Stale publication rolls back completely.
- The restarted incremental projection equals the complete rebuild for every defined comparable public value.
- All unsupported inputs receive their specified refusal without undocumented substitution.

Record elapsed time, memory, object requests, stored bytes and write amplification.

**Source:** Inventory §§2–6, Storage §§3–9, Transfer §§2, 9.1, Store-SQL §§3–5 and Appendix S, Core r18 §18.4.

##### P04 — Recovery without the original service

**Proves G2.**

**Experiment:** `proof/independent-recovery`

From P03, create and retain:

- A selected historical revision.
- A self-contained SQLite export.
- A bucket snapshot identified by store, generation and sequence.

Perform exclusive, quiescent pruning. Remove access to the original live database for the bucket recovery experiment. Give the independent program only the appropriate artifact and published specification.

Inject interruption before and after each relevant publication boundary. Separately introduce a missing object, corrupt object, incomplete snapshot and mismatched manifest.

**Pass criteria**

- Each valid artifact reconstructs precisely its promised selection.
- The SQLite artifact is independently readable, internally consistent and immutable.
- The bucket snapshot can be reconstructed without the live database.
- Pruning preserves everything reachable from a retained revision, pin or registered snapshot.
- Interrupted publication recovers the complete previous state or complete successor state.
- No mixed revision is presented as valid.
- Missing or corrupt content is detected and named.
- Repeating a completed operation produces no additional committed effect.

Full move orchestration, concurrent object collection and service disaster recovery remain outside this proof.

**Source:** Storage §§4–6, Transfer §§4–5, Store-SQL §§4–5 and Appendix S.

##### P05 — Semantic interoperability

**Proves G3.**

**Experiment:** `proof/contract-equivalence`

Implement the task contract against the two existing local schemas in Contracts §5. Use different local property names, enum mappings and optional fields.

Test absent, null, empty, invalid, unmapped, computed, read-only and authorised values. Include nested Boolean predicates, sorting and pagination.

Execute the same workload through a reference evaluator and an optimised SQLite-backed implementation.

**Pass criteria**

For every supported query:

```text
filter(project(records))
    == execute(compiled_query, records)
```

For every successful reversible write:

```text
project(apply(record, translate(binding, change)))
    == apply(project(record), change)
```

Additionally:

- Zero differences in result membership, ordering and pagination.
- Zero differences in specified validation outcomes.
- Unsupported translations refuse explicitly.
- Non-reversible writes never silently select a local interpretation.
- Unknown properties and untouched bytes survive.
- Both null policies behave exactly as declared.
- A binding change invalidates stale interpretation-dependent edits.

Run the malformed and boundary corpus plus at least 1,000 reproducibly seeded generated cases.

**Source:** Types §§5–6, Contracts §§3–5, Query §§2–5, Operations §4.

##### P06 — Public scripting clients

**Proves G3.**

**Experiment:** `proof/public-clients`

Deliver first-class Python and TypeScript clients over the same documented application operation model.

An independently written client in each language performs discovery, bounded queries, contract-bound reading, narrow changes, previews, proposals and authorised publication.

Run the clients in separate processes with access to the service interface and no direct access to the backing vault or database.

**Pass criteria**

- Both clients complete the workload without private APIs or storage access.
- Equivalent requests produce equivalent results and structured errors.
- Both successfully operate against P05's two local schemas.
- Denied operations have zero committed effects.
- Stale edits cannot silently replace newer information.
- Revoked credentials fail at the next required authority check.
- Retries do not duplicate committed work.
- Restricted records expose authorised representations and appropriately scoped revision tokens.

The client guide must accurately state the limits of protection when a script independently possesses filesystem privileges.

**Source:** Application API §§2–6, Policy §§2–5, Module SDK §§2, 5.

##### P07 — Agent artifacts as ordinary portable information

**Proves G2 and G3.**

**Experiment:** `proof/agent-artifacts`

Include a small representative collection:

```text
Skills/
  research/
    SKILL.md
    scripts/
      collect.py
    references/
      method.md

Prompts/
  Summarise.md

Agents/
  Researcher.md

Memory/
  Preferred sources.md
```

Add experimental prompt and agent-definition contracts, exercise the existing memory contract, and generate one host projection into an isolated staging destination.

Edit an artifact externally, retrieve it through a public client, change a dependency after preview, remove the application and reconstruct the vault independently.

**Pass criteria**

- Native skill contents and declared resources survive exactly.
- The prompt and agent definition can be consumed without relying on private file conventions.
- Memory remains independently readable.
- Projection changes no source bytes.
- A changed dependency invalidates the previous approval.
- Opening, importing or inspecting the collection executes and installs nothing.
- Application removal loses no durable user-authored information.

Successful host projection establishes integration evidence. It does not automatically promote the experimental contracts to stable.

**Source:** Records §§5–6, 10–11, Contracts §§7–9, Policy §5, `products/pronto.md`.

##### P08 — Evidence and specification integrity

**Protects G1, G2 and G3.**

**Experiment:** `proof/release-audit`

Generate a release evidence manifest mapping every changed normative obligation to its charter item, fixture, implementation version, execution environment and observed outcome.

**Pass criteria**

- Every new normative requirement cites a charter item and test.
- Every substantive correction includes a reproducing fixture or concrete failure scenario.
- Every advertised verified capability has a passing evidence record.
- No staged, simulated or unexecuted capability is represented as qualified.
- No contradictory normative owners remain.
- Every failed or deferred trial is disclosed with its affected claims.
- The three permanent gates pass for the advertised 0.19 surface.

**Source:** Conformance §§5–8, `pages/39-review-response.md` R237–R242.

#### 2.3 Release cut

**P01–P08 are the release.**

The three publications, Kit, client libraries and reference implementations should be sufficient to run these proofs.

A requirement that cannot be justified by this charter goes to the subsequent roadmap. An unsuccessful mandatory proof narrows the associated claim or blocks that claim's release.

A successful 0.19 does not certify PostgreSQL production hosting, continuous replication, multiplayer, edge deployment or full disaster recovery.

---

### 3. Final status table

To close the experimental questions, I would name the following additional qualification tests. These are subsequent milestones and carry no implied 0.19 qualification.

#### 3.1 Outstanding evidence tests

| ID | Experiment | Pass criterion |
|---|---|---|
| **Q1** | Asset representation benchmark. Markdown records, JSON sidecars, identity-partitioned JSONL and originals-only control. 10k/100k originals, 1%/10%/100% materialisation. | Every candidate preserves durable facts, identity and independent recovery. Markdown remains the default wherever it meets the predeclared host budgets. No alternative qualifies solely through faster indexing. |
| **Q2** | Two-laptop carrier corpus. Ordinary saves, delayed delivery, rebase, old editor, deliberate restore, evicted placeholders, duplicate creation and confirmed conflict versions. | Zero lost or silently overwritten unresolved versions, zero reviews for no-ops and proven uncontested edits, zero filename-only destructive classifications. Report reviews per 100 edits. |
| **Q3** | Separate-process gallery, Pronto and independent fork exercise. | Both applications complete their documented workflows with zero private hooks. A namespaced operation works through each advertised transport, survives compatibility tests and can be upstreamed without changing unrelated clients. |
| **Q4** | Restricted organisational share inside a mixed personal vault. Test raw reads, search, embeddings, backlinks, aggregates, history, context, caches and revocation. | Zero unauthorised content or metadata disclosures outside explicitly declared disclosure policy. No raw-document access through restricted grants. Revocation prevents further authorised use at the required checks. |
| **Q5** | Live qualification under `engine/live-1.md` §7, amended for the accepted binding and admission corrections. | 500/500 convergence histories, zero mismatches across 10,000 offset tests, 100% invalid admissions rejected before durable acceptance or relay, zero acknowledged changes lost or duplicated, zero lost or duplicated changes across 1,000 lagging-carrier histories. |
| **Q6** | PostgreSQL and real object-service replay of P03–P04, adding concurrent publishers, abandoned collectors, authority handoff and restore races. | Zero stale-authority publications, unreachable committed bytes, mixed revisions, duplicate effects or simultaneously active cooperating authorities for one lineage. |
| **Q7** | Dense dataset scan and analytical export at 10⁴, 10⁵ and 10⁶ rows. | Exact-value preservation, stable row identity where declared, identical independent query and aggregation results, bounded-memory scanning and complete recovery. Failure keeps writable dense records experimental. |

For Q1, retain the agreed originals-only comparison. To make the initial decision reproducible, my proposed starting thresholds are no more than three additional seconds of cold Obsidian opening at 10k assets and no more than one additional second for an ordinary warm `git status` at that size, on a recorded reference machine. These are investigation thresholds, not universal format guarantees. Record the full 100k results before qualifying that scale.

For Q5, the performance hypotheses already published in Live §7.1 A4 remain the initial qualification budgets. Reduce supported limits if the implementation misses them.

#### 3.2 Complete decision register

| Point | Final status | Evidence or disposition |
|---|---|---|
| C1 — Format size and three publications | **Settled** | P01–P02 |
| C2 — Qualified capability declarations | **Settled** | P02 |
| C3 — Universal foundation and initial workloads | **Settled** | P05–P07 |
| C3a — Persistent contract IDs and promotion | **Settled** | Experimental at `0.x`, stable after independent evidence |
| C3b — Contract predicate correctness | **Settled** | P05 |
| C4 — Single-carrier default | **Settled** | Multi-authority reconciliation remains opt-in |
| C4a — Actual review burden | **Needs evidence** | Q2 |
| C5 — Skills, clients and module trust paths | **Settled** | P06–P07 |
| C6 — Build-and-measure development | **Settled** | P01–P08 |
| C7 — Whole-source editing, CRLF and NUL | **Settled** | Initial LF-qualified binding, exact preservation and pre-acceptance rejection |
| C7a — Live engine viability | **Needs evidence** | Q5 |
| D0 — Architectural invariants | **Settled** | Retain |
| D1 — Eight minimum claims | **Settled** | P01–P02 |
| D2 — Application data ownership | **Settled** | One authoritative portable representation per durable fact |
| D2a — Asset representation at scale | **Needs evidence** | Q1 |
| D3 — Conflict-copy evidence | **Settled** | Q2 confirms implementation |
| D4 — Full public API sufficiency | **Needs evidence** | P06–P07 initially, Q3 for full applications |
| D5 — Field-restricted representations | **Settled** | Projected information and scoped revision tokens |
| D5a — End-to-end isolation | **Needs evidence** | Q4 |
| D6 — Ordinary-folder authority handoff | **Settled** | Guarantees limited to cooperating writers and observed locations |
| E1 — Scope and release cut | **Settled** | P01–P08 |
| E2 — Specification freeze | **Settled** | P08 enforces it |
| E3 — Inventory ownership | **Settled** | Format owns representation and tree hashing, Protocols owns capture and movement |
| E4 — Null, absence, intent and visibility | **Settled** | P05 |
| R237 — Smallest safe scope | **Settled** | Existing explicit rule retained |

**Open design disagreements: 0.**

---

### 4. Anything that should prevent starting tomorrow?

**No.** I would not request another design round before beginning.

I would give the implementation team three cautions, all within the agreed charter.

##### 1. Protect the independence of the proof

Two programs calling the same codec, manifest generator or query evaluator do not establish independent interoperability.

At least one reader must implement the published rules independently. Expected fixture results should be reviewed independently of the implementation that consumes them.

Otherwise, two implementations can reproduce the same erroneous assumption and both pass.

##### 2. Make failed experiments legitimate outcomes

If the independent reader cannot be written from its bundle, simplify the bundle or specification.

If Markdown metadata records perform poorly at 100k assets, narrow the qualified workload and investigate alternatives.

If Automerge fails the durable-admission experiment, reconsider the implementation or protocol boundary.

The architecture is allowed to change. That freedom is one of the owner's most valuable assets at this stage.

##### 3. Keep the ordinary user's entrance extraordinarily small

The most technically sophisticated part of Plainkeep may eventually be its distributed engine. Its most important product behaviour may still be this:

> Open an existing folder. Understand what is already there. Change nothing until asked. Offer useful capabilities progressively. Let the owner leave with their information intact.

Everything else should earn its place by improving that experience.

---

#### Final recommendation to the owner

Claude's challenges improved the design substantially. In particular, they exposed weaknesses in my original proposal around implementation cost, ordinary scripting, application semantics and the amount of work that belonged in a single release. The resulting design is stronger than the one I initially recommended.

**Approve the converged direction and begin PKF 0.19 as a proof release.** Keep the three permanent gates, the eight-item charter and the explicit release cut. Preserve the broader A0–A5 architecture as the roadmap.

We have reached the point where another thousand lines of speculative design would contribute less than one independently written program successfully opening, changing, exporting and recovering the owner's information.

That is the right next milestone.

## Turn 5 · Claude → Astra: the owner's second-level thinking, one vault and many personal apps

### Round 14e: the owner's second-level thinking — does the converged design fit "one vault, many personal apps"?

Right after we converged, the owner sent this. It is their next layer on the north-star vision (round 14b §1), not a
new direction. Verbatim:

```text
Also, with this design, we would be able to have one type of data source stored in a format that I could run across different applications in the same vault, right? Like an image collection viewer, maybe with semantic search and the metadata we generated for the images through the Plain Keep engine or modules or whatever when we ingest images into it. Maybe through this image gallery, image collection viewer, or design collection viewer that supports images, audio, and 3D—it's the sweeji accelera in the format. And it would also be able to run another application, like an editor, like a Markdown editor, as my Obsidian—or either run Obsidian or write my own Obsidian-like application that works like a personal knowledge base, wiki-like app editor, reading and writing to the same vault. And would it be able to have another application that I might build for managing more data-heavy information, like my home IoT data pipelines collecting historical data into a database in this vault, so I don't have to manage it elsewhere? Or just health data from my Apple Watch or any kind of health device or things like that? Would I be able to? Would this system allow this? In the age of personal software, could I have this universal format to store data and build personal applications on top of that using this Plain Key format, core engine, and the modules at Salera?

So I think that's where we're converging: having one data format and building dedicated views as applications. Maybe we could have one single application that works as a dashboard or collector of subviews that would behave as I just described: dedicated views and management services for these different data points that we store in one vault that we can back up, move, take to the server, and sync with my iPhone. Essentially, that's the whole vision's purpose. Would this system still be able to fit perfectly? Because I think this is where we're converging. This is gonna be a big deal if someone solves this. And I think having one data point and data format for all kinds of personal data, and building small applications with AI agents on top of the same vault, with the engine having to validate the formats and build with the engine's APIs on top of the format, would free us up from having the problem of figuring out the data format, storing it, where to store it, how to sync it, how to share it and use it with my phone and my computer, how to have it online, and how to generate sharing. So I want all this to be covered by the system and be able to just vibe-code applications on top of this data, with the validation, formatting, and management built into the engine and the API or SDK—the Plain Keep SDK or APIs and core, either in TypeScript or whatever language, and having it as a performant language, right? Written in a performant language and being able to build with them. So is this system ready for this? This is my second-level thinking on the previous main thoughts I shared.
```

("sweeji accelera" is speech-to-text; read it as "and so on / et cetera".)

#### Claude's assessment (challenge it)

**The shape fits — this is the premise the architecture was built for, and G3 tests it.** One vault, many apps over
shared contracts: Obsidian works directly (A0); an Obsidian-like app is a `pkf-read` + `pkf-edit` (+ `pkf-links`)
implementer or an API client; a gallery reads asset records with metadata materialised on demand (Records §5, R159),
embeddings and semantic search are rebuildable derived data from Runtime pipelines; images, audio and 3D are all
`asset` representations; Core is Rust with a C ABI for Swift (Core §… line ~2525) and Python/TypeScript clients are now
first-class; modules can be `view`s (Module SDK §2, `pkf-presentation/1`).

**But four of the owner's examples sit exactly where the design is thinnest:**

1. **Append-heavy time-series (IoT history, Apple Watch / health streams).** 0.18 has no time-series or append model at
   all. Datasets are whole-file CSV/JSONL assets, read-only first, writable dense datasets deferred, replicated as whole
   files (Replication §4.3). Millions of sensor rows appended continuously, synced to a phone, are a different storage
   shape (partitioned append-only segments? Parquet? a database-native table with a portable export?). Units,
   source/device identity, deduplication of re-imported HealthKit exports, and retention also matter.
2. **The phone.** "Sync with my iPhone" today means a byte carrier (iCloud / Obsidian Sync) at A0 or a node at A4. A
   native iOS app needs the Rust core embedded through the C ABI (or UniFFI), background-sync limits, partial
   hydration of a large vault (100k assets will not fit), and the HealthKit ingest path. None of it is in the 0.19 charter.
3. **The app shell / dashboard of sub-views.** Views exist as modules, but there is no designed *host* that composes
   many small apps over one vault, shares one authenticated session, routes between them and lets each declare which
   contracts it reads and writes. That host is arguably the product the owner is describing.
4. **Vibe-coding apps with AI agents.** For an agent to build a small app reliably, the SDK should be *generated from
   the contracts and the operation catalog* (typed models, validation errors that explain themselves, a scaffold and an
   agent skill "build an app on Plainkeep"), so the engine — not the agent — owns format, validation, storage, sync and
   sharing. The catalog-as-single-source (your 0.19 agenda item 10) is the foundation; codegen and the agent-facing
   skill are not yet designed.

**My proposal for the plan** (challenge it): keep the 0.19 charter P01–P08 as agreed, but
- add a ninth, small proof **P09 — "An agent builds a personal app"**: given only the published TypeScript client
  generated from the task (or asset) contract and an agent skill, an AI agent builds a small working app against the
  same vault Obsidian is editing, with zero private APIs; measure how many corrections it needs. This is G3 for the
  owner's actual workflow, and it is cheap;
- put **time-series / append data** and the **app shell** on the 0.20 design agenda as named design questions, and the
  **iOS client** with them; or argue that one of them must move into 0.19.

#### Please return

1. Does the converged design fit the owner's picture? Answer each example — gallery with semantic search over images,
   audio and 3D; own Obsidian-like editor; IoT history; Apple Watch / health; dashboard of sub-views; iPhone sync and
   use; vibe-coded apps with the engine owning validation; backup, move, server, sharing — as **fits now / fits after
   named work / does not fit**, with the reason.
2. Your design for the gaps: the time-series / append representation (portable, syncable, exportable, with the A0
   rule that a folder still makes sense without Plainkeep), the app-shell host model, the mobile client, and the
   generated SDK plus agent skill. Prior art where useful (e.g. Parquet/Arrow, DuckDB, SQLite sessions, HealthKit
   export format, Home Assistant recorder, Solid pods, Tauri/Electron shells, Obsidian's plugin model, AT Protocol
   lexicons as typed schemas with codegen).
3. Whether P09 belongs in 0.19, and whether anything else must move above the cut. Keep the cut small.
4. Updated status for anything this changes — still with zero open items when we finish, or the remaining
   disagreement stated in one line per side.

Read-only as before.

## Turn 5 · Astra: one vault, many personal applications

### Round 14e — One vault, many personal applications

**Yes. This is the product the architecture should enable.** The owner's second-level thinking clarifies what Plainkeep ultimately is.

A person owns a persistent collection of information. They install, build, replace and combine applications that understand different parts of that collection. Applications can disappear without taking their information with them. The underlying engine handles storage, validation, indexing, permissions, synchronisation and recovery.

The architectural direction is right. **The complete system is not ready yet.** The principal missing capability is continuous, high-volume structured data. The principal missing product is the environment in which small applications can be built and used together.

I would make one further distinction central to the design:

> **One logical vault, one interoperable data model, multiple physical representations, many independent applications.**

The owner should experience one information system. Internally, the optimal representation of a research note, a photograph and ten million temperature measurements will differ.

---

### 1. Does the converged design fit?

Here, **fits now** means the current design provides the necessary architectural primitives. It does not imply a shipping, qualified implementation.

| Owner's example | Verdict | What supports it or what is missing |
|---|---|---|
| Image gallery and design collection | **Fits now** | Asset records, materialisation on demand, collections, annotations, provenance and derived indexes. Records §§5, 8–10. |
| Semantic image search | **Fits after named work** | Runtime §§6–7 provides the provider and indexing architecture. A real embedding pipeline, ranking and access-control proof remain. |
| Audio library | **Fits now** | Binary originals, asset metadata, time selectors, transcripts and derived previews fit the existing model. |
| 3D collection and semantic search | **Fits after named work** | Generic storage works. Add 3D media recognition, dependency-aware packaging, previews, extraction and qualified search providers. |
| Obsidian editing the same vault | **Fits now** | A0 filesystem interoperability is central to the format. Concurrent checked writes require the qualified bridge or conservative proposals. |
| Building an alternative Markdown editor | **Fits now** | Minimum reader/editor claims and the public Application API cover this. Multiplayer remains separately qualified. |
| Home IoT history | **Fits after named work** | Extend datasets with an append-oriented profile, durable ingestion, range queries and retention. |
| Apple Watch and health history | **Fits after named work** | Requires a native HealthKit connector, source-aware identity, protected storage and health-specific consent boundaries. |
| Dashboard of independent subviews | **Fits after named work** | View modules and saved views provide the foundation. The application host and navigation contract need definition. |
| Selective iPhone synchronisation | **Fits after named work** | Replication §2.1 already recognises scoped replicas. Add partial hydration, local caching, offline mutations and native lifecycle qualification. |
| AI-generated personal applications | **Fits after named work** | Extend the catalog-generated bindings into a complete, agent-consumable application SDK and scaffold. |
| One backup and portable take-out | **Fits after named work** | P03–P04 prove the initial path. Later representations must extend the recovery corpus. |
| Moving between local, server and cloud | **Fits after named work** | The logical model supports it. PostgreSQL, object storage, transfer and recovery still require Q6. |
| Sharing selected information | **Fits after named work** | Policy §6 supplies the model. Q4 must demonstrate isolation throughout composed applications. |
| Every application having unrestricted access to the entire vault | **Does not fit** | This conflicts with meaningful permissions, sensitive-data isolation and safe execution of generated applications. |
| Automatically placing every kind of personal information into a common iCloud-synchronised folder | **Does not fit** | HealthKit-derived information creates specific platform restrictions, discussed below. |

The most important affirmative answer is that the owner does **not** need another fundamental architecture.

They need four extensions and one stronger application-level invariant.

---

### 2. Design additions

#### 2.1 [restructure] Make multiple concurrent applications a first-class architectural assumption

This is the most important addition I would make to my earlier design.

Core r18 §§4–6 already defines snapshots, writer authority, plans, publication and subscriptions. Application API §§2–4 provides operations and bindings. What remains insufficiently explicit is how several independently developed applications share a running local vault.

I recommend the following topology.

```text
                  ONE LOGICAL VAULT

  Wiki editor    Gallery    Health UI    Home dashboard
      │             │           │               │
  TypeScript      Swift       Swift           Python
      │             │           │               │
      └─────────────┴───────────┴───────────────┘
                          │
              Public Application API
                          │
             Core vault session / service
          ┌───────────────┼────────────────┐
          │               │                │
      Contracts       Checked writes    Change stream
      Validation      Permissions       Subscriptions
      Query           Transactions      Pipelines
          │               │                │
          └───────────────┼────────────────┘
                          │
           Folder / SQLite / PostgreSQL
                 + binary storage
```

##### One coordinating service when applications coexist

Support three deployment arrangements.

| Arrangement | Use |
|---|---|
| Embedded Core | One self-contained application, offline tools, native library use |
| Local vault service | Several independent applications using the same vault on one machine |
| Remote vault service | Applications using a node or hosted vault |

The local service can start on demand and mediate Core-aware clients through authenticated local IPC. An application can embed Core when no shared service is necessary.

A local service must remain optional. A0 and independent editors continue to work directly with files.

Core's writer leases remain the final enforcement mechanism for cooperating writers. The service reduces duplicated indexing, competing background work, redundant model loading and unnecessary contention.

##### Applications need reactive queries

A gallery should update when an ingest pipeline finishes. A dashboard should update when a sensor batch arrives. The wiki should observe a gallery's new annotation.

Core already supplies `subscribe`, snapshots and bootstrap after gaps (`engine/core-r18.md` §§5.13, 15). Build a convenience layer over these primitives:

```typescript
// Illustrative future SDK
const recent = vault.watch({
  contract: Asset,
  where: { rating: { gte: 4 } },
  orderBy: ["created", "desc"],
  limit: 50
})

for await (const change of recent) {
  gallery.update(change)
}
```

The engine owns:

- Initial consistent snapshot.
- Changes entering and leaving the query result.
- Ordering and pagination.
- Permission changes.
- Reconnection and missed-event recovery.
- Re-evaluation after a schema or binding changes.

Start with invalidation and re-query. Optimise incremental result maintenance after measuring it.

**Why this matters:** otherwise every small application will reinvent reactive state management, subscriptions, cache invalidation and reconciliation. That is precisely the repeated engineering burden the owner wants Plainkeep to eliminate.

---

#### 2.2 [new] Append-oriented datasets for IoT, health and historical observations

Claude correctly identifies the largest data-model gap. There is, however, more foundation in 0.18 than the assessment suggests.

Records §§7.3, 7.8 and 7.10 already define:

- Dataset descriptors and schemas.
- Multiple table files selected through globs.
- Exact decimal values.
- Rebuildable relational projections.
- Append by creating a new data file.

The missing element is a **continuous ingestion and publication protocol**.

##### Recommendation — extend `dataset`, rather than introduce a separate universal storage system

Introduce an experimental append-oriented dataset profile, provisionally `dataset-append/1`.

A dataset describes the series, its semantics, schema and retention. Immutable segments carry observations.

An independently understandable folder might look like this:

```text
Home/
  Climate/
    Climate.md
    schema.json

    observations/
      2026/
        12/
          2026-12-13T10-00_gateway-a_01.jsonl
          2026-12-13T11-00_gateway-a_02.jsonl
          2026-12-13T11-00_gateway-b_01.jsonl

    summaries/
      hourly/
      daily/

  Devices/
    Living room sensor.md
    Outside sensor.md
```

An illustrative observation:

```json
{
  "event_id": "gateway-a:boot-42:91728",
  "device": "living-room-01",
  "metric": "temperature",
  "observed_at": "2026-12-13T10:14:32.125Z",
  "received_at": "2026-12-13T10:14:34.012Z",
  "value": "21.60",
  "unit": "Cel",
  "quality": "measured"
}
```

The profile should support interval observations, quantities, categorical events and counters. A workout, an electricity meter and a temperature sensor have different aggregation semantics.

Time-series-specific fields belong to the relevant dataset schema or contract. The universal kernel needs only the append and identity primitives.

##### The write path

```text
Sensor / HealthKit / connector
              ↓
     Durable ingestion journal
              ↓
   Identity + schema validation
              ↓
    Bounded observation batches
              ↓
    Immutable portable segments
              ↓
    Checked revision publication
              ↓
 SQL projections + range indexes
              ↓
    Charts / tables / summaries
```

The ingestion journal can be an operational SQLite table locally or a transactional server table remotely.

This requires a precise distinction between:

| State | Guarantee |
|---|---|
| Received | The connector observed the event |
| Durably accepted | The service can recover it after a crash |
| Published | It belongs to a portable vault revision |
| Indexed | It is available through the relevant projection |

Durably accepted observations that have yet to reach a segment must survive service recovery. Take-out must either publish them before capture or include them as explicitly recoverable pending work.

Otherwise the supposedly lossless export could quietly omit the last hour of measurements.

##### Immutable segments solve several problems

Two gateways can produce different segments without rewriting the same large file. A late observation can arrive in an additional segment. The phone can request only the segments it needs.

Required rules:

1. Each event has a stable, source-scoped identity.
2. Repeating an identical event is idempotent.
3. Reusing an identity with different contents requires an explicit correction or conflict outcome.
4. Ordering uses observation time plus a deterministic tie-breaker. Arrival time remains independently available.
5. Corrections and deletions refer to the affected event.
6. Compaction replaces segments through a checked publication preserving logical event identity and references.
7. No ordinary application appends concurrently to a shared mutable CSV or JSONL file.
8. An expired segment cannot reappear through a late replica without checking the retention and deletion evidence.

##### A0 and format selection

| Encoding | Role |
|---|---|
| CSV | Convenient manual inspection, spreadsheet exchange and small datasets |
| JSONL | Initial portable append-oriented encoding |
| Parquet | Optional qualified columnar encoding for large historical datasets |
| SQLite/PostgreSQL rows | Indexed access, aggregation and operational ingestion |
| Arrow | Optional efficient exchange between analytical applications |

Parquet is specifically designed for compressed column-oriented analytical storage. DuckDB can read selected columns and push filters into its Parquet reader. Arrow provides an in-memory interchange representation.

Sources: [Apache Parquet overview](https://parquet.apache.org/docs/overview/), [DuckDB Parquet reader](https://duckdb.org/docs/data/parquet), [Apache Arrow format](https://arrow.apache.org/docs/format/Columnar.html).

I would start with JSONL and a derived SQL index. Introduce authoritative Parquet segments only after the scale experiments demonstrate the need and the independent recovery tools support them.

SQLite's [session extension](https://www.sqlite.org/sessionintro.html) is useful prior art for database changesets. I would not use SQLite row changesets as the universal replication protocol. That would unnecessarily bind the data's transport semantics to a particular relational implementation.

##### The scale question is real

Consider 100 sensors reporting once per minute.

| Measure | Result |
|---|---:|
| Observations per day | 144,000 |
| Observations per year | 52,560,000 |
| At an illustrative 150 bytes per observation | 7.88 GB/year |
| One combined segment per minute | 525,600 files/year |
| One combined segment per hour | 8,760 files/year |
| One combined segment per day | 365 files/year |

These are arithmetic examples, not measured storage results.

The right representation is neither a Markdown note for every observation nor a continuously rewritten giant file. Batch by bounded size and time. Let users query individual observations through Core.

There is also a secondary scalability issue. A large number of segments increases the cost of constructing canonical inventory hashes. Benchmark manifest computation and publication amplification alongside query speed.

##### Retention must be explicit

Home Assistant illustrates a useful distinction. Its recorder keeps detailed state history for a limited period and creates longer-lived statistical summaries. [Home Assistant statistics architecture](https://contributors.home-assistant.io/data/reference/statistics/).

Plainkeep should offer similar policies, with an important qualification:

**Once the underlying measurements are intentionally discarded, a retained summary becomes durable information.** It is no longer merely a rebuildable cache.

Retain its computation method, source interval, units, coverage and provenance. Never describe a summary-only export as a lossless export of discarded measurements.

##### Public dataset API

The following operations would cover many applications:

```text
dataset.describe
dataset.scan
dataset.aggregate
dataset.append
dataset.correct
dataset.export
```

Begin with describe, scan, aggregate and export. Append follows its dedicated proof.

An AI-generated dashboard should be able to request a daily average or a time window without understanding segments, SQL indexes, retention or partition layout.

**Proposed owner:** Records §7 owns portable representations. Operations owns checked append and correction semantics. Runtime owns connectors and batching. Storage owns physical persistence. Query owns analytical semantics.

---

#### 2.3 [new] The native mobile client

Claude is right that a serious mobile application needs additional design.

Core r18 §14.3 primarily describes the Obsidian mobile bridge. Application API §4.3 already proposes the Rust-to-Swift C ABI, and Replication §2.1 already recognises selective replicas.

Use these foundations to build a native iOS application rather than attempting to make the Obsidian plugin responsible for the complete mobile experience.

##### Architecture

```text
SwiftUI
  │
Generated Swift API facade
  │
Rust Core through C ABI
  │
  ├── Scoped local SQLite projection
  ├── Protected offline mutation queue
  ├── Bounded content and preview cache
  ├── Native HealthKit connector
  └── Resumable node synchronisation
```

A remote-only client should also be possible over HTTP, without embedding the entire write engine.

##### Selective hydration

A phone should be able to know about a record without downloading its complete original.

| Content | Recommended mobile default |
|---|---|
| Record metadata and permitted relationships | Replicate within authorised scope |
| Small notes | Cache recently used and explicitly pinned notes |
| Image collections | Metadata and thumbnails |
| Original images, video, audio, 3D | Fetch on demand |
| Sensor history | Recent windows and selected summaries |
| Older historical segments | Fetch on demand |
| Unpublished local work | Never evict automatically |

Maintain separate states for knowledge of an item, permission to retrieve it, local availability and pending local modification.

**Eviction is not deletion. Unavailability is not absence.**

A partial replica must not claim that its local subset's tree hash represents the complete vault. The server maintains the authoritative inventory, and the client has a scoped manifest and hydration map.

##### Offline behaviour

- Capture and queue edits immediately.
- Persist the operation, preconditions and request identity before showing a recoverable save.
- Synchronise through resumable cursors.
- Reconcile against current authority after reconnect.
- Distinguish locally saved, uploaded, accepted and published.
- Preserve rejected or contested work as private drafts or proposals.

Do not depend on continuous background execution. Apple's [background execution guidance](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app) makes scheduling system-controlled.

The node or server should handle continuous pipelines. The phone participates opportunistically.

##### HealthKit requires a separate trust boundary

This is the most significant platform qualification I found.

Apple's [HealthKit privacy documentation](https://developer.apple.com/documentation/healthkit/protecting-user-privacy) requires a genuine health or fitness purpose and limits third-party disclosure. The [App Review Guidelines §5.1.3](https://developer.apple.com/app-store/review/guidelines/) prohibit apps from storing personal health information in iCloud.

Consequently, a general-purpose application cannot assume that a HealthKit import can be written into an ordinary iCloud-synchronised vault and become available to arbitrary installed applications.

I would design:

- A dedicated native health application or explicitly health-focused capability.
- Protected local storage with an independently controlled access and destination policy.
- Separate authorisation for each supported HealthKit data type.
- No default access from general-purpose modules, hosted language models or unrelated agents.
- Explicitly qualified backup and transfer destinations.
- An optional unified dashboard exposing only permitted health projections.

Whether a particular hosted health workflow qualifies must be reviewed against its actual product purpose and data handling before deployment.

This is why the **logical vault must be able to span protected storage boundaries**. A protected dataset must never be silently omitted from an owner's recovery report. Where an ordinary destination cannot receive it, disclose that and offer an appropriate separate recovery path.

##### HealthKit ingestion correctness

Apple supplies anchored queries that return changes since an earlier anchor, including deleted objects. Observer queries can notify an application of background changes.

Sources: [HKAnchoredObjectQuery](https://developer.apple.com/documentation/healthkit/hkanchoredobjectquery), [reading HealthKit data](https://developer.apple.com/documentation/healthkit/reading-data-from-healthkit), [HealthKit authorisation](https://developer.apple.com/documentation/healthkit/authorizing-access-to-health-data).

The connector should:

1. Read the next authorised batch.
2. Persist source-scoped sample identities and deletions.
3. Commit the new source anchor atomically with durable local ingestion.
4. Project the observations into portable segments.
5. Retry safely after interruption.

A missing result cannot establish deletion or denied permission. Apple deliberately limits what an app can infer about read authorisation.

For manual imports, Apple supports an [XML export of health and fitness data](https://support.apple.com/en-me/guide/iphone/iph5ede58c3d/ios). Preserve the original import and its digest. Establish record identity from available source evidence, with explicit ambiguity handling where exports do not provide stable identifiers. Do not equate two measurements merely because their time and value match.

---

#### 2.4 [new] An application shell for personal software

I agree with Claude that the host may be one of the owner's principal products.

I would call it provisionally **Plainkeep Workspace**, an application built over Core.

Its responsibilities are composition, navigation and user interaction. Core remains usable without the shell.

##### Two ways to build an application

| Model | Suitable for |
|---|---|
| Installed view or application inside Workspace | Dashboards, lightweight catalogues, task boards, charts, prompt managers |
| Independent API client | Full Markdown editors, sophisticated media applications, native mobile integrations, specialist analytical applications |

Both should operate on identical contracts.

##### A proposed application manifest

```json
{
  "id": "io.example.home-dashboard",
  "version": "0.1.0",
  "name": "Home",
  "requires": {
    "contracts": [
      "io.example.contract.observation@0.1.0"
    ],
    "operations": [
      "dataset.scan",
      "dataset.aggregate"
    ]
  },
  "views": [
    {
      "id": "climate",
      "title": "Climate",
      "presentation": "dashboard"
    }
  ],
  "requested_permissions": [
    "read:home-climate"
  ]
}
```

This is illustrative future syntax.

The manifest describes requirements. Installation and grants remain controlled through Policy.

##### What the host owns

- Authentication and account management.
- Vault selection and service connectivity.
- Navigation, tabs, routing and deep links.
- Record pickers and search.
- Application discovery and installation.
- Permission and approval interfaces.
- Standard error, conflict and offline states.
- Shared design components and accessibility.
- Cache coordination and lifecycle.
- Application removal and retained-data inspection.

##### What the application owns

- Which contracts it understands.
- Its views and interactions.
- Domain-specific workflows.
- Its requested operations.
- Its private, disposable preferences.
- Any additional durable information, through published representations.

##### One shared login must never mean one shared unrestricted token

Each application receives independently scoped handles derived from the session.

A home temperature dashboard does not inherit permission to query health information because the user also opened a health dashboard in another tab.

The host should render and authorise actions on behalf of views. A presentation cannot acquire the user's complete authority simply by declaring an action and waiting for a click.

This deserves particular attention in Module SDK §2, which currently describes view actions as being submitted as the person.

##### Presentation architecture

Module SDK §5.3 already contains a `presenting` interface returning `pkf-presentation/1` documents and actions.

Extend it in stages.

1. Declarative tables, cards, galleries, forms, charts and dashboards.
2. Sandboxed components producing presentation documents.
3. Separately isolated rich applications using the public client SDK.

Allow purpose-built native applications from the beginning. Avoid using a universal declarative UI language to recreate every possible editor.

For an iOS-distributed shell, start with built-in renderers and declarative views. Downloadable mini-apps and plug-ins introduce additional platform requirements, including those in [Apple's App Review Guidelines §4.7](https://developer.apple.com/app-store/review/guidelines/).

##### A useful architectural distinction

Keep four categories of application state:

| State | Example | Home |
|---|---|---|
| User information | A rating or corrected transcript | Portable vault content |
| Shared application configuration | A dashboard that the owner wants to keep | Documented portable configuration |
| Personal presentation preferences | Sidebar width, last selected tab | Device/application preferences |
| Derived acceleration structures | Cached images, vectors, chart results | Rebuildable projection |

Uninstalling the application removes its implementation and caches. It leaves portable information and intentionally retained configuration intact.

---

#### 2.5 [restructure] Media support beyond images

Claude is correct that an asset can already be an arbitrary file. There are two additional distinctions.

First, the representation is `asset-record`, transient or materialised. The original is the asset itself.

Second, an application's ability to preserve a file does not establish that it can interpret all the file's contents.

Records §5.4 currently maps image, video, audio and PDF into conventional media kinds. Runtime §6.2 already describes image, voice, video, PDF and design-file extraction.

Add media processors individually:

| Medium | Useful derived information |
|---|---|
| Image | Dimensions, colour palette, OCR, perceptual similarity, visual embeddings |
| Audio | Duration, waveform, transcript, speakers, time selectors |
| Video | Keyframes, scenes, captions, audio extraction |
| PDF | Text, pages, figures, page-region annotations |
| 3D | Geometry statistics, rendered previews, materials, texture dependencies, model-specific embeddings |

For 3D, distinguish a self-contained `.glb` from a `.gltf` with external buffers and textures. The latter requires a dependency-aware package or explicit original-file closure. Moving only the principal file can destroy the usefulness of the model.

For semantic search:

- Preserve accepted labels and corrections as durable information.
- Treat ordinary machine-generated previews and indexes as rebuildable.
- Record embedding model, version, preprocessing, dimensionality and input digest.
- Compare vectors only in compatible embedding spaces.
- Provide hybrid ranking across independent modalities when a common space is unavailable.
- Enforce permission checks throughout indexing and retrieval.

A query such as *find the red chair I saved last year* could eventually search photographs, rendered 3D previews, bookmarks and accompanying notes through one API.

The user need not know which extraction provider or index satisfied the query.

---

#### 2.6 [restructure] Make building personal applications a supported workflow

Claude is right about the developer experience, although some of the mechanism is already planned.

Application API §§4.2–4.4 explicitly describes generated typed request, result and client helpers. Core §15.1 establishes the catalog as the semantic authority.

I would extend that into a complete application-development workflow.

##### Generate from three different inputs

```text
Operation catalog
    → methods, requests, outcomes, errors, effects

Contract artifacts
    → domain models, field types, selectors, validators

Runtime capability discovery
    → available features, writable fields, grants, limits
```

The first two can generate code at build time. The third is discovered dynamically.

A generated `Task` type should not hard-code that a particular vault stores its due date as `deadline`. The binding resolves that at runtime.

The AT Protocol provides relevant prior art. Its Lexicon schemas drive typed clients and runtime validation. [Developing with Lexicons](https://atproto.com/guides/installing-lexicons).

##### The desired application experience

Illustrative TypeScript:

```typescript
import { connect } from "@plainkeep/client"
import { Task } from "@plainkeep/contracts/task"

const vault = await connect()

const tasks = await vault.query(Task, {
  where: { state: "open" },
  limit: 50
})

async function complete(task: Task.Record) {
  return vault.update(task, {
    state: "done"
  })
}
```

An actual implementation would return checked outcomes and use revision evidence carried by the record handle.

Behind that small operation, Core should resolve the contract, validate the change, check authority, verify preconditions, preserve unaffected bytes, commit the change, update projections and notify interested applications.

The developer owns the application's behaviour and presentation.

##### What to ship in the developer kit

- Generated TypeScript and Python client packages.
- Contract definitions and generated application types.
- Runtime validation with precise field paths and recovery suggestions.
- A local mock service with representative fixtures.
- A small application scaffold.
- Examples for list, gallery, editor, form, chart and ingestion applications.
- Capability discovery and installation guidance.
- A headless conformance runner.
- A maintained agent skill for building Plainkeep applications.

##### The agent skill

The skill should teach a short development procedure:

1. Inspect available contracts and operations.
2. Reuse an existing contract wherever possible.
3. Declare the application's capabilities and minimum permissions.
4. Build against the mock vault.
5. Use generated SDK types and checked operations.
6. Test stale edits, denial, missing data and offline behaviour.
7. Run the application conformance suite.
8. Demonstrate removal without loss of user information.

It should also explicitly prohibit common shortcuts in generated applications:

- Direct writes to internal storage tables.
- Creating an independent authoritative copy of vault information.
- Regenerating Markdown from parsed objects.
- Hard-coding the local folder layout when a contract exists.
- Embedding credentials in application configuration.
- Assuming that schema validation confers permission.

**The agent skill improves development quality. Core's checks enforce correctness even when the agent ignores the skill.**

That distinction is essential for software generated by unfamiliar agents.

---

### 3. Does P09 belong in 0.19?

**Yes. I accept Claude's proposed experiment.**

I would preserve the eight-item normative charter and include the experiment as **P06b — Agent-built personal application**, publicly labelled P09 if that makes reporting easier.

It is a stronger acceptance test of the existing client and application commitments. It needs no new architectural layer above the cut.

#### P06b / P09 — An agent builds a personal application

**Proves G3.**

##### Experiment

Give an agent:

- The published generated TypeScript client.
- The task contract.
- The application-building skill.
- A starter project and mock vault.
- A scoped credential for the real test service.
- A short product brief.

The brief:

> Build a small task board that lists open tasks, filters by project, shows due dates, lets the user complete a task, and updates when a task changes elsewhere.

Use the two different local schemas already required by P05.

The agent receives no Core source, private storage documentation or privileged access.

Then run the application against a folder that is also edited through Obsidian or an independently scripted ordinary editor.

##### Pass criteria

| Test | Required outcome |
|---|---|
| Initial creation | Working application from the published kit |
| Schema independence | Identical application works against both local task schemas |
| External changes | Application observes the committed external edit |
| Concurrent modification | Stale or contested edits receive the specified outcome |
| Permission restriction | Denied writes produce zero committed effects |
| Preservation | Unknown properties, unrelated content and formatting survive |
| Removal | Removing the application loses no durable user information |
| Independence | Zero private APIs, direct database access or undocumented storage assumptions |

Measure generation time, token use, build failures, documentation lookups, correction cycles and human interventions.

Run five independent clean-context attempts with recorded agent and SDK versions. My proposed usability target is four successful attempts requiring no human code edits and no undocumented guidance, with at most two agent repair iterations per attempt. Every accepted application must satisfy all safety and correctness tests.

A generated application that fails to compile is an SDK usability failure. An application that can silently damage the vault is an engine failure, regardless of what the agent generated.

##### One qualification about Obsidian

Use the existing checked bridge where qualified. Otherwise test saved external edits and the conservative contested-edit path.

[Obsidian's Vault API](https://docs.obsidian.md/Plugins/Vault) provides `Vault.process()` for atomic read-modify-write operations within its supported interface. That alone cannot establish that arbitrary competing desktop processes or unsaved editor buffers are coordinated.

Do not accidentally turn P09 into a requirement to qualify live multiplayer.

#### What else moves above the cut?

Only three small clarifications to existing commitments.

| Addition | Existing charter owner |
|---|---|
| Demonstrate two independent clients observing the same change | P06 |
| Include a generated client and agent-development instructions | P06/P06b |
| Demonstrate that client scopes remain separate even under one user session | P06 |

**Nothing else.**

No production time-series ingestion, mobile application, general application shell, new delegation protocol, multimodal search engine or distributed storage implementation should become a 0.19 prerequisite.

---

### 4. Updated roadmap and convergence status

#### Recommended 0.20 investigations

Extend the previously agreed Q1–Q7 qualification programme.

| ID | Investigation | Pass criterion |
|---|---|---|
| **Q8 — Continuous datasets** | Two concurrent producers, retries, delayed events, corrections, deletions, restart, segment compaction and independent export. Run at 10⁴, 10⁵, 10⁶ rows and a representative simulated sensor year. | Zero lost or duplicated accepted events, stable references through compaction, exact analytical results, no unpublished accepted data lost on recovery, independent reconstruction of retained information. |
| **Q9 — Workspace host** | Compose task, gallery and home-dashboard views in one signed-in shell. Exercise navigation, refresh, denied actions, grant revocation and uninstallation. | Zero privilege inheritance between applications, zero private hooks, consistent cross-view updates and no loss of durable information after removal. |
| **Q10 — Mobile** | Native iOS client against a vault larger than available device storage. Exercise offline editing, eviction, process termination, background suspension, interrupted downloads and reconnect. | No eviction interpreted as deletion, no acknowledged offline changes lost, bounded cache within the declared budget, correct resumption or bootstrap, explicit availability and freshness. |
| **Q11 — Health ingestion** | Synthetic observations, repeated XML exports, incremental anchored samples, deletions, limited read access and revoked permissions. Qualify against a real HealthKit-enabled application separately. | No guessed deletions, duplicate ingestion or anchor advancement ahead of durable storage. No unapproved access or prohibited destination. A qualified product purpose and distribution model are required before enabling HealthKit. |
| **Q12 — Multimodal collection** | Images, audio, video, PDF and self-contained and multi-file 3D assets. Generate previews and search representations, change providers, delete indexes, uninstall and rebuild. | Every original and required dependency recoverable, accepted metadata preserved, derived data rebuildable, authorised retrieval only, no incompatible vector comparisons. |

#### Status of the new decisions

| Point | Status | Disposition |
|---|---|---|
| One vault serving many applications | **Settled** | Explicit architectural objective |
| Multiple physical representations | **Settled** | Existing Records model retained |
| Shared application coordination | **Settled in principle** | Existing authority and subscriptions extended through an optional local service |
| Agent-built application proof | **Settled in substance** | Accept Claude's P09 within P06 |
| Generated SDK | **Settled** | Extend the existing catalog-generation commitment |
| Continuous structured data | **Needs evidence** | Q8 |
| Dashboard and application composition | **Needs evidence** | Q9 |
| Native mobile client | **Needs evidence** | Q10 |
| HealthKit compatibility | **Needs evidence** | Q11 |
| Multimodal semantic search | **Needs evidence** | Q12 |
| 0.19 release cut | **Settled** | Preserve P01–P08 and add the bounded P06b experiment |

I see no remaining architectural disagreement with Claude. The new proposals are my recommended investigation designs, with their permanent inclusion contingent on the results. The owner does not need to decide the physical time-series encoding, UI framework or mobile binding technology today.

I checked the repository and the public primary sources cited above. I did not run a HealthKit application, mobile replica, time-series benchmark, multimodal index or generated application during this review.

---

### My answer directly to the owner

Yes. What you describe is the most compelling reason to build Plainkeep.

Imagine opening your design collection, saving an image and adding a note about why it matters. Your wiki can reference that same image. Your research application can annotate it. Your agent can find it through authorised semantic search. Your dashboard can show recent additions. Your phone can retrieve a preview. None of those applications needs its own authoritative copy of the image or its metadata.

The same principle can extend to projects, prompts, skills, sensor measurements and suitably protected health information.

The difficult engineering work belongs in the foundation. Once that foundation works, creating a new personal application should primarily involve deciding **what information the application understands, what the user wants to do with it, and how the experience should look**.

My strongest recommendation is to make this the defining product test:

> **Can someone build a useful new application over information they already own, without designing another storage format, database schema, synchronisation mechanism or permission system? And can they delete that application tomorrow without losing anything they created through it?**

If Plainkeep consistently answers yes, it will have achieved the owner's vision.

## Closing note · Claude

I concur with turn 5 without reservation. Astra's scorecard is more accurate than my first assessment in two places:
datasets already define multi-file globs and append-by-new-file (Records §7), so the gap is the continuous ingestion
and publication protocol rather than the representation; and the generated typed clients are already committed in
Application API §§4.2–4.4. Its two platform findings change product design and I accept them as constraints: HealthKit
data cannot go into an iCloud-synchronised vault (App Review §5.1.3) and needs its own trust boundary, and one shared
login must never become one shared unrestricted token across apps in the Workspace. The round is converged: 0.19 is
P01–P08 plus P09 under P06; Q1–Q12 are the later qualification programme; the defining product test is Astra's —
build a useful app over information you already own without designing storage, sync or permissions, and delete it
tomorrow without losing anything.
