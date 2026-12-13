---
doc: page-34
title: "Page 34 · Review of PKF 0.15 and Core r15 against mdbase and interoperable.md"
kind: review
status: record
date: 2026-12-10
page: 34
---
# Page 34 · Review of PKF 0.15 and Core r15 against mdbase and interoperable.md

**Status:** record, answered by the [Page 34 decisions](34-review-response.md) · **Date:** 10 Dec 2026

**See also:** [Page 34 · Decisions](34-review-response.md) · [PKF 0.15](../spec/pkf-0.15.md) · [Core r15](../engine/core-r15.md) · [Page 32 · Advisor review](32-advisor-review.md)

Round eleven. The owner pointed at [interoperable.md](https://interoperable.md) and its
[signer list](https://interoperable.md/signers/) as the demand signal for plainkeep's direction, and at
[mdbase](https://mdbase.dev) (Typed Markdown Collections, spec v0.3.0) as the nearest peer. Claude compared mdbase
with PKF 0.15 and Core r15 and proposed eleven things to adopt (the proposal, below). Two advisors then reviewed
that proposal and the design, independently and read-only, from the same brief: Claude `fable-5.2` (as a subagent)
and Codex `gpt-6.2-astra` at xhigh reasoning. Their text is verbatim below. Astra ran the two PKF reference
header readers side by side; nobody ran Obsidian, an mdbase implementation or a carrier.

## Brief

```text
# Design review, round 11: PKF + Core against mdbase and the interoperable.md movement

You are an independent senior reviewer. The owner wants your honest view, not agreement with mine.
**Read-only**: do not edit, create or delete anything in the repo. Write nothing except your final answer.

## Who and what

The owner is rebuilding "plainkeep" (a personal operating system: knowledge, tasks, journal, files, agents) on
three layers. Design-first: there are no existing vaults to migrate and no backward-compatibility constraints.
**Rule: we never monkey-patch. If the best-fit approach needs a section, a layer or the whole design rewritten,
say so and say what the rewrite looks like.** Proposing to throw away PKF's own grammar in favour of an existing
standard is allowed if it is the better fit.

- **PKF (Plainkeep Format)** — the folder + Markdown + YAML format. Current: `docs/design/redesign/spec/pkf-0.15.md`
  (full, 2.6k lines) and `spec/pkf-essentials-0.15.md` (one-page form).
- **Core** — the engine library that operates a PKF vault (safe writes, index, sync, tables, modules, grants,
  the Obsidian bridge, CLI/MCP/node surfaces). Current: `docs/design/redesign/engine/core-r15.md`.
- **Modules** — automations and provider-dependent features built on Core primitives.
- Supporting: `pages/32-advisor-review.md` (last review round, its fixes are still pending),
  `pages/33-building-on-core.html` (how CLI, client app, web app, server node, schedules and ingestion
  pipelines are built on Core), earlier review/response pages `pages/2*-*.md`, test evidence under `proto/`.
  Git history on this branch has every earlier version (`pkf-0.1` … `pkf-0.14`, `core-r0` … `core-r14`).

### The owner's goal, in their words

> With this format and core and module system my goal is to have a good folder+file format foundation that
> works in simple note editors like obsidian or other apps that opens folders/vaults, with a core + module
> primitives to give api lib to implement operation on this format, and automations with the modules to
> implement more provider etc depended features so we can have the same capabilities that plainkeep currently
> has but rebuilt on foundational modular primitives. Now this concept is trying to follow local first and
> interoperability for being able to move vault between db+bucket <-> folder + files.

## The references the owner gave (read them)

1. **https://interoperable.md** and its signer list **https://interoperable.md/signers/** (repo
   `github.com/kepano/interoperable`, curated by Obsidian's CEO, launched Dec 2026 as a counter to a vendor
   "Interoperable Context" letter that defines interoperability as MCP/AGENTS.md/Skills while vendors keep the data).
   Local copy of the authoritative signer list: `SCRATCH/signers.md`. Curator rules seen in PR history:
   only formats the tool reads and writes as working data count (exports don't); the user chooses the storage
   location; `.sqlite` counts only with a published schema and a user-definable location.
2. **mdbase** — "Typed Markdown Collections", spec v0.3.0, mdbase.dev, repo `mdbase-dev/mdbase-spec`
   (by the TaskNotes author, MIT). The nearest peer to PKF + Core. Full local copy of every chapter and companion
   spec: `SCRATCH/mdbase/` (00-overview … 14-conformance, 05a-data-contracts, concurrent-edits_0.1,
   runtime_0.2, interop_0.1, type-packs_0.1, adapters_obsidian-bases, CHANGELOG).

`SCRATCH` = /private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad
If you have web access you may check the live sites too; the local copies are enough.

## My (Claude's) analysis and proposed changes — this is what you are reviewing

See `SCRATCH/r11/proposal.md`. In short: mdbase is the better *standard* (JSON Schema, CEL, SemVer, CloudEvents,
clean layering, conformance profiles); PKF is the better *design* for personal-vault portability (ids in files,
folders never decide type, refuse ambiguous writes, write owner + three checks + proposals, semantic type notes,
inverses, bundles, ordered collections, media, tables, sync, backup, privacy/egress, real-host evidence).
Neither specifies a db+bucket encoding of a whole vault. Proposed: rebuild PKF on mdbase-style building blocks
(11 adopt items), keep PKF's portability rules, publish a db+bucket encoding, and add an opt-in generated
mdbase bridge (option B) so mdbase tools can open a PKF vault. Fold it into a PKF 0.16 / Core r16 pass together
with the round-10 fixes in `pages/32-advisor-review.md`.

## What the owner wants from you

1. **Verdict on my analysis.** Where is it right, wrong, shallow, or missing something? Check its claims about
   mdbase and PKF against the actual texts (cite file + section/line). Flag anything I misread.
2. **Interop judgement.** For the owner's goal (Obsidian and other folder apps, agents, local-first,
   moving a vault between db+bucket and folder+files), which design makes more sense — mdbase's, PKF's, or a
   third shape? Be concrete.
3. **How to make the design better, and what to refactor.** Go beyond my 11 items. For each recommendation:
   what changes, why (tie it to the goal or a reference), and whether it is an edit or a **rewrite**
   (of a section, of PKF's layering, of Core's API, of the module model). If PKF should be restructured as
   "mdbase core profile + PKF extension profiles", or the opposite, or something else, say so and sketch the
   new table of contents / layer map.
4. **The db+bucket ⇄ folder+files round trip.** Sketch what the published encoding must specify so a vault
   survives both directions byte-for-byte where it matters (ids, hashes, bodies, attachments, history?), and
   what must be allowed to differ.
5. **The mdbase connection.** Option A (PKF type notes are valid mdbase type files, PKF keys under `x-pkf`),
   B (opt-in generated `mdbase.yaml` + `_types/` from `plainkeep/types/`), C (import/export only), or another.
   Pick one and defend it.
6. **Disagreements to settle**: header end (PKF "line starting with `---`, or `...`" vs mdbase "exactly
   `---`"), flow vs block lists on rewrite, ambiguous bare-link tiebreak vs refusal, identity in files vs path
   identity. Which should PKF choose and how should it be tested against Obsidian?
7. **What NOT to adopt** from mdbase (and why), and anything in PKF/Core that is over-built and should be cut.
8. **Priorities.** A ranked list: what must land before milestone M0 (first implementation) and what can wait.

## Output

Markdown, dense, no filler. Sections matching 1–8 above, then a short "If I were the owner" paragraph.
Cite paths and section numbers. Mark each recommendation **[rewrite]**, **[restructure]** or **[edit]**.
Score PKF 0.15 and Core r15 (0–10) for "foundation for the owner's goal" before and after your recommendations.
```

## The proposal under review (Claude, 9 Dec 2026)

### Short answer

mdbase is the better-built standard. It uses existing standards instead of inventing its own:
- **JSON Schema** describes what properties a type has.
- **CEL**, a standard expression language, is used for queries and filters.
- **SemVer** versions and **CloudEvents** messages handle versioning and app-to-app events.

Its layers are cleanly separated: a core spec, optional add-on specs, and the engines that implement them. Any tool can declare which parts it supports and prove it against a shared test suite.

PKF is the better design for keeping one person's vault movable between editors, devices, storage forms and agents. That is your actual goal. On that, PKF makes the safer choices, and mdbase leaves most of it out.

Neither covers the database-plus-bucket form of a vault. mdbase has nothing on it.

So: **build PKF on mdbase-style building blocks, keep PKF's safety and portability rules, and make a PKF vault openable by mdbase tools.**

### What to adopt from mdbase

1. **JSON Schema for property types.** Keep PKF's short syntax (`"start: datetime"`, `links(person)`), but define exactly how it turns into a JSON Schema, and allow a raw `schema:` for anything more. Every language already has a validator, and the hand-made `enum`/`set` grammar the reviewers flagged goes away.
2. **Data contracts.** A contract is a shared, versioned meaning, such as "task", that local types point to with a field map. Your `task` with `due` and a work vault's `todo` with `deadline` can both implement it, so another app understands both without knowing your field names. Contracts are pinned by a hash of their content, and an app's access approval is pinned to those hashes, which fits Core's grants. PKF's `library: meeting@2` should become this.
3. **One portable query language.** PKF 0.15 lists "a query language of its own" as a non-goal and leaves saved queries to each editor, such as Obsidian's `.base` files. But the CLI, the MCP server, the web app and agents all need the same query. Adopt CEL and mdbase's query shape, including its exact rules for:
   - sort order, and how missing and null values sort;
   - capturing the clock and the time zone once per query.

   Saved views become ordinary records, and `.base` files are read through an adapter.
4. **Publish the write operations as part of the spec, not only in Core.** Read, create, update, delete, rename and batch, each with:
   - a revision token and an optional "only if unchanged since this revision" check;
   - a dry-run mode;
   - a standard result envelope that lists the links a rename updated, plus standard error codes.

   PKF's plans and proposals become an extension of this. Each operation maps one-to-one to an MCP tool and to an endpoint on the node. Then any app can write safely to a plainkeep vault, not just plainkeep.
5. **Conformance profiles, claim documents and a standalone test suite.** PKF's suite currently points at `proto/review*` folders in our design repo. Move the spec, test files, claim format and error codes into their own repo. That is what lets other people implement PKF.
6. **Type packs with a lockfile.** Pack-owned files are updated only while their bytes still match what was installed. Seed files become yours the moment they're created. Installs check first, then apply. PKF §22's library should work this way.
7. **Rules that apply across a whole collection:**
   - default values applied on read, with no file change;
   - uniqueness that is either only reported or enforced on write;
   - a merge strategy per property: max, min, union or conflict.

   PKF §28.6 combines values in its own way; let contracts declare the strategy instead.
8. **Exact definitions for generated values:** slug, ULID, timestamps, and the rule of no sequence numbers, because two devices creating records at once would get the same number. Also mdbase's ranked rules for spotting a moved file that has no id. PKF only *suggests* a move when the content hash matches.
9. **Events as CloudEvents, plus mdbase's runtime mechanics for the node's scheduler:**
   - leases, so two workers can't run the same job;
   - one-shot timers;
   - recording the intent before calling an action;
   - an "outcome unknown" state, with no replay for actions that aren't safe to repeat.
10. **The three-tier validity table:**
    - request and safety errors always block a write;
    - single-record errors follow the configured level;
    - cross-record problems are reported, never blocking.

    PKF says the same things, spread across sections.
11. **Treat `.base` and `.canvas` as typed records** (mdbase calls these YAML document records), so types and queries cover Obsidian's own files.

### What PKF does better (keep it)

- **Ids live in the file**, added only when something needs a durable reference. mdbase forbids engines from writing an id into a file and keeps identity in engine-side storage. That's "purer", but the identity is lost when you switch tools or move a vault to a database and back. PKF's ids still work in mdbase tools if their config sets `id_field: id`.
- **A folder never decides a type.** In mdbase, a path pattern can assign the type, so moving a file can change what it is, and a database has no folders at all. Reading foreign collections that way is fine; PKF shouldn't define types that way.
- **Ambiguous links:** mdbase breaks ties by same folder, then shallowest path, then character order. That can pick a different note than Obsidian opens. PKF keeps "what Obsidian opens" separate from "what plainkeep may edit" and refuses to write through an ambiguous link. For agents, that's the right call.
- **Safe writes while a person is editing:** PKF has a write owner while Obsidian is open, three checks before every write, and proposals when a check fails. mdbase merges or applies changes and leaves how conflicts are shown to each tool, and has no general approval step for agent writes.
- **Explaining types to agents:** PKF's `## Meaning` / `## Not this` sections. mdbase's type body is free-form text.
- **Areas mdbase doesn't cover:**
  - inverse relations, folder records (bundles) and ordered collections;
  - the media convention, with sealed originals and derived text;
  - SQLite table storage with a published schema;
  - sync between devices, backups, history and the rule for a delete on one side meeting an edit on the other;
  - encryption, privacy and egress control, and coordinating jobs across several devices.
- **Evidence from real hosts:** iCloud placeholder files, how each editor saves, Obsidian's own reading of headers.

### Where the two specs disagree on the same files

These need settling with tests against Obsidian, or the two will read the same vault differently:
- **Where the header ends.** PKF ends it at a line that *starts with* `---`, or at `...`. mdbase ends it only at a line that is exactly `---`. PKF treats these cases as read-only for its own writes, so it's safe, but one of the two doesn't match Obsidian.
- **List style when editing.** mdbase keeps `tags: [a, b]` on one line; PKF rewrites it as a block list.
- **Ambiguous bare links.** mdbase's tie-breaking versus PKF's refusal, as above.

### The gap nobody fills: plainkeep's opening

The database-plus-bucket form of a whole vault, as a published storage form:
- the same records, ids and content hashes as the folder form;
- the user chooses where it runs;
- round-trip test files in both directions.

That passes the interoperable.md rules and goes beyond mdbase. Add the media, bundles, sync and safe-agent layers on top, and plainkeep is "mdbase-compatible, plus the parts a personal vault needs."

### How to connect to mdbase

These are the options:
- **A. Make PKF type notes valid mdbase type files.** PKF-only keys would have to sit under `x-pkf:`, because mdbase accepts only its own sections and `x-` extension keys in a type file. That makes type notes harder for people to read.
- **B. An opt-in mdbase bridge that generates the mdbase files.** Recommended. The bridge creates an `mdbase.yaml` and the `_types/` files from `plainkeep/types/`, as rebuildable output, like the Obsidian bridge. mdbase apps such as TaskNotes can then open the vault directly. That counts as interoperability, not an export.
- **C. Import and export only.** By interoperable.md's rules, exports don't count.

### Proposed next step

Fold this into the 0.16 pass that's still pending, alongside the advisor review's fixes:
- **PKF 0.16:**
  - the JSON Schema mapping;
  - contracts;
  - the CEL query and view records;
  - the operations chapter;
  - the validity tiers;
  - merge strategies;
  - the database-plus-bucket storage form;
  - a fix for the header-end rule once it's checked in Obsidian.
- **Core r16:** CloudEvents, the job-runtime mechanics, and the mdbase bridge in the interop module.
- **Page 34:** a side-by-side comparison of mdbase and PKF.

Should I go ahead? If yes, tell me whether you want B for the mdbase connection (my recommendation) or A.

## Review A · Claude fable-5.2

**Verdict in one paragraph.** The proposal's direction is right (PKF stays the format, mdbase is a peer to project
into, option B), but its size is wrong and three of its eleven adopt items collide with PKF's own rules. PKF should
not be rebuilt "on mdbase-style building blocks" in one 0.16 pass. It should (a) split into small, separately
versioned specs, which is the thing mdbase actually does better, (b) add the three specs that the owner's goal needs
and that neither project has (Operations, a small Query level, and a whole-vault Image for db+bucket), and (c) treat
mdbase as a **host profile with a generated mirror**, using machinery Core already has. JSON Schema, CEL, contracts,
CloudEvents and the runtime mechanics are projections or later options, not PKF grammar. The largest finding the
proposal misses: PKF's existing table encoding cannot be the db side of a round trip, because it requires an id on
every row and stores canonical JSON instead of bytes.

---

### 1. Verdict on the analysis

#### Right

- **Neither spec defines db+bucket.** PKF has `storage: table` per type in a device-local SQLite (§29, §3.2) and a
  `Remote` provider row that names S3 and Postgres with no encoding (Core §5, §6.6 `bridge`). mdbase has nothing.
- **Header end, list style, bare-link tiebreak** are real disagreements: PKF Appendix A H1/H5 and §9.3 against mdbase
  03 "Markdown Record Structure", 12 "Writer Format Fidelity" rule 3, and 08 "Ambiguity".
- **Folders decide type and value in mdbase**: `match.path_glob` (05, 07) and path-stored fields (07 "Path-stored
  fields": "a file moved outside an engine changes its values by decoding"). PKF §16 "A type never moves a file" is
  the better rule for a vault that must also exist without folders.
- **mdbase type files accept only core sections and `x-*`** (05 "mdbase Sections"). Option A's cost is stated correctly.
- **PKF only suggests a move without an id**: Core §4.5, "the same content hash in one inventory (a suggestion, never
  an identity)". mdbase's ranked pairing (concurrent-edits "Pairing rules") is more complete.
- **The suite points at `proto/review*`** (PKF §33). Round 10 asked for a standalone kit too (`pages/32`, Review A §A row 1).

#### Wrong or overstated

| Proposal claim | What the texts say |
|---|---|
| "mdbase forbids engines from writing an id into a file" | Only engine bookkeeping identity is forbidden (03 "Record Identity"). The same section allows a collection's own id field, 04 offers `settings.id_field`, and 09 "Lifecycle" shows `id: { ulid: true }` written on create. PKF ids are legal mdbase user data. The real difference is narrower: mdbase never *requires* an id and resolves `[[<id>]]` as a link (08 "Resolution"); PKF mints on reference and treats the id as an action target. |
| "`library: meeting@2` should become [a contract]" | Category error. `library:` is provenance of an installed copy (PKF §22). Its mdbase analogue is the type-pack lock (type-packs 0.1), which is item 6, not contracts (05a). |
| "Treat `.base` and `.canvas` as typed records (mdbase calls these YAML document records)" | Only `base` is in the format table (03 "Record Formats"). Canvas is a hypothetical future row ("a future JSON format would name the file type it serves (for example `canvas`)"). |
| "mdbase … has no general approval step for agent writes" | True per write. But mdbase has approval pinned to contract and implementation digests for app access (interop 0.1 §10) and required user approval in runtime authorization (runtime 0.2 "Authorization Is Separate"). Different layer, not absent. |
| Item 9 presents intent-before-action and "outcome unknown" as things to adopt | Core already has them: §6.3 "Side effects have receipts" (pending receipt, `unknown`, no silent retry), §4.6 "journals 'applying <uid>'". Only leases with fencing tokens and generation-safe timers (runtime 0.2 "Leases", "Timers") are new. |
| Item 6: "PKF §22's library should work this way" | PKF §22 says installed copies are authoritative and upgrades are diffs. That is mdbase's `seed` mode only. `managed` mode (pack keeps ownership) contradicts §22. And Core §6.6 already has the bytes-still-match rule for mirrors. |
| "That passes the interoperable.md rules" (db+bucket) | Only if the user chooses the location and the bucket can be read without the service. The letter's test is "Any app or agent can read a folder of files offline, without login or API key." A hosted Postgres is the thing the letter argues against. See §4. |

#### Shallow

- **Item 1 (JSON Schema, with a raw `schema:` escape) contradicts PKF §6.1.** Nested maps are `unsupported-value`,
  "kept byte for byte, never written by plainkeep", and Obsidian's Properties cannot edit them. A type note with a
  nested `schema:` is a note plainkeep's own codec refuses to write. The same fact kills option A more firmly than
  "harder to read".
- **Item 3 (CEL) ignores the db side.** A filter the web app and node must run against a database has to compile to
  SQL. CEL with optional types, comprehensions and `asFile()` traversal (mdbase 10) does not push down. mdbase's own
  `match.where` operator table (07 "Structured Predicates") does.
- **"mdbase is the better-built standard"** is true for layering and claims, but its minimum is heavier than PKF's.
  `core_read` includes loading types and validating JSON Schema (14 "Conformance Profiles"); PKF Files needs neither.
  mdbase 0.3.0 is four weeks old, single-author, and a v0.3 tool "MUST reject v0.2 and v0.4 collections" (04). Its
  release record separates the spec freeze from any implementation passing (00 "Versioning").
- **No sequencing.** Eleven adopt items plus the round-10 fixes in one pass, when both round-10 advisors said to start
  M0 and M1 now and stop designing (`pages/32`, both verdicts). Only two of the eleven touch M0.

#### Missing

1. **`tables/2` cannot hold a whole vault.** `records.id` is `NOT NULL` with `CHECK (… id GLOB 'pk_?*')`, and
   `header` is canonical JSON, `body` the canonical body (Appendix B). Moving a folder in means minting ids for every
   note (violates §12.2 and §15 rule 3) and losing comments, quoting, key order, BOM and line endings (violates §15
   rule 1). The db form needs its own encoding.
2. **Core's `Store` seam is the place for db+bucket and it is untested there.** `list/read/stat/mutate` (Core §4.2) is
   backend-neutral on paper, but custody, inodes, `flock`, `Processes.holders` and volume probes (§4.2–4.4) are POSIX.
3. **Core `query(filter, page)` has no filter grammar** (§11.1). This is the real query gap, more urgent than saved views.
4. **Option B needs a root file.** mdbase identifies a collection only by `mdbase.yaml` at the root (02
   "Identification"). That breaks "nothing else at root" (PKF §3) and needs explicit consent.
5. **Whole-file byte preconditions cause false staleness.** mdbase's point that a patch "describes its own change"
   (12 "Concurrency") is a design improvement PKF can take without giving up its three checks. See R6.
6. **The `tables` capability is PKF's least interoperable part** by the letter's standard: authoritative rows in a
   hidden device-only database, shared as `.pkj` log segments (§28.2, §29).

---

### 2. Interop judgement

**Use PKF's semantics, mdbase's packaging, and a third shape for storage.**

- **Obsidian and folder apps: PKF.** PKF's reading rules are measured against the host (§6.1: 184 headers, 3,134
  strings; §9.2: 267 link cases). mdbase asserts Obsidian agreement only for scalars (03 "Scalar Resolution") and
  specifies a link tiebreak Obsidian does not use. PKF's floor is also lower: a bare folder is a valid vault (§4),
  while an mdbase collection needs the marker file.
- **Agents: PKF for safety, mdbase for the wire.** `navigate`/`target`, the write owner and proposals (§9, Core §4.6)
  have no mdbase equivalent. But mdbase's operations chapter gives any client a typed request, a result envelope
  and error codes; PKF's are inside Core's API table.
- **Local-first: PKF**, with carrier mode as the default. Managed mode is where PKF is over-built (§7).
- **db+bucket ⇄ folder: neither.** mdbase's path identity and path-stored fields work against it. PKF's content
  hash, ids and `pkf-tree/1` are the right raw material, but the encoding does not exist.

The third shape: **the bucket is the vault, the database is an index.** That is PKF's own rule ("indexes and caches
can be rebuilt from the files", Essentials rule 10) applied to object storage, and it is what keeps the db form
inside the letter's definition.

---

### 3. Recommendations

**R1. Split PKF into separately versioned specs. [restructure]**
The 2.6k-line document mixes format, host evidence, a replication protocol, SQLite DDL and backup procedure. mdbase's
core-plus-companions layout (00 "Specification Structure") is its best idea. Proposed map:

| Spec | Content | From |
|---|---|---|
| **PKF Files** | vault, header value model, hashes, names, links, ids, sections, diagnostics | Part I, Appendix A |
| **PKF Types** | type notes, datatypes, templates, bundles (read-only), collections, the JSON Schema projection | Part II |
| **PKF Operations** | read, create, update, delete, rename, batch; preconditions; envelopes; error codes | new; from Core §4.4, §4.6, §11.1 |
| **PKF Query** | level 1 structured filter, total order, pagination; level 2 CEL (optional) | new |
| **PKF Image** | whole-vault tree manifest, object layout, db projection, round-trip tests | new; from §19.1, §32.1 |
| Conventions | `knowledge`, `action`, `evidence`, `media`, one document each | Part III |
| Host profiles | `obsidian`, `tolaria`, **`mdbase`**: evidence and mirrors | §27 |
| Capabilities | `replication`, `tables`, transitions, each experimental until built | Part IV |

Move to Core: device-state placement per carrier (§3.2), the backup flush procedure (§32.1 step 4), Git history
(§32.2). Both round-10 advisors asked for this (`pages/32` §C in both reviews).

**R2. Standalone Files kit: repo, vectors, claim document, diagnostic registry. [restructure]**
Adopt mdbase's claim schema idea (14 "Conformance Claim Documents") and its `valid / result / diagnostics` envelope
(12 "Operation Result Envelope") for Appendix A R. Cheap now, expensive after M1 ships a CLI JSON shape.

**R3. PKF Operations as a spec; Core implements it. [rewrite of Core §11.1 into a PKF part]**
Take mdbase's update vocabulary (`patch`, `unset`, `add`, `remove`, `body_edits`, `document`), `dry_run`, batch, and
`references_updated` (12). Keep PKF's differences as defined outcome kinds: `proposed`, `contested`, `held`. A plan is
a batch; a proposal is a batch with a deferred outcome. One operation maps to one CLI verb, one MCP tool, one node
endpoint. This is what lets a second app write safely, which is the goal's "api lib".

**R4. PKF Image: the db+bucket encoding. [new spec; rewrite of §32.1's manifest and generalisation of `pkf-tree/1`]**
See §4. Build a second `Store` (objects plus a database) as the test of Core §4.2. **[restructure of Core §4.2–4.4]**:
move custody, instance and holder evidence behind the native store so the kernel's generic path assumes only
"compare-and-swap on a manifest entry".

**R5. Query level 1 before CEL. [edit to §1 non-goals; new small spec]**
Level 1: mdbase's `match.where` operators (07) as a JSON filter, its ordering table and path tiebreak (11
"Ordering"), and one captured instant and timezone per query (11 "Temporal Execution Context"). It compiles to SQL,
to a Bases filter and to CEL. Level 2: the mdbase CEL profile unchanged, optional, so view records interchange.
`.base` stays the host's (PKF §19.2); do not evaluate the Bases dialect.

**R6. Rebaseable narrow edits. [edit to PKF §7, Core §4.6]**
An edit declared as a key patch, list add/remove, or section append carries its own precondition (the key's prior
value). At commit the owner re-reads, recomputes the narrow edit against fresh bytes, and applies the byte check to
those bytes inside the same transaction. Target and owner checks are unchanged. Body replacements keep today's rule.
This removes the commonest false proposal: an agent sets `status` while Obsidian autosaves the body. It needs the
live-typing test Core §15 already lists.

**R7. Type notes stay flat; JSON Schema is a generated projection. [edit to §17; replaces proposal item 1]**
Define shorthand → JSON Schema 2020-12 normatively, emit it into the mdbase mirror and the MCP tool schemas. No
`schema:` key in type notes. Note in the mapping that PKF numbers are exact decimals (§6.1) and validators use doubles.

**R8. mdbase as a host profile with a mirror. [edit: new §27.3 plus an interop mirror]** See §5.

**R9. Library: add a lock, keep seed semantics. [edit to §22]**
Record installed digests per type and template, and keep the shipped baseline so an upgrade is a three-way diff
(type-packs "upgrade_from"). Do not adopt `managed` ownership.

**R10. Defer contracts, CloudEvents, merge strategies. [no change now]**
Contracts appear first as `implements:` in the generated mdbase types, where a field map exists (for example a
TaskNotes task contract). That delivers the benefit with no PKF grammar. CloudEvents is an envelope choice for
`subscribe` at M5. Merge strategies matter only in managed mode.

**R11. Consider visible storage for table records. [rewrite of §29–§30, decide at M4]**
Authoritative rows as sharded JSONL in the vault (the §32 JSONL shape, one record per line, carried by the carrier),
with SQLite as a rebuildable index. This would remove log-carried rows in carrier mode, the guard and inbox, and
cohort transitions, and it puts dense data in a file a person can open. Open risk: carrier conflict copies of a
shard need a line-level merge by id. Prototype before committing.

**R12. Validity tiers table. [edit]** One table in §15, as the proposal says. Note the one place PKF deliberately
differs: a plan that breaks another record's typed relation is refused (§13.3); mdbase never blocks on cross-record checks (04).

---

### 4. The db+bucket ⇄ folder round trip

**Model.** A vault image is a set of entries. Each entry is a path, a kind (`d`, `f`, `x`), and for files the SHA-256
of the raw bytes. That is `pkf-tree/1` (§19.1) applied to the vault root. The **vault tree hash** is the round-trip
invariant: folder → image → folder must reproduce it.

**Bucket (authoritative).**
- `objects/<sha256>`: raw file bytes, content-addressed. Notes and assets alike. No normalisation.
- `manifests/<tree-hash>`: the `pkf-tree` text. Plain text, so a shell script and any S3 client can restore the
  folder with no plainkeep code and no database. This is what satisfies "without login or API key".
- `HEAD`: the current manifest hash, updated by compare-and-swap. A commit is "put objects, put manifest, swap HEAD".

**Database (rebuildable index plus coordination).**
- `entries(path, path_key, kind, sha256, size)` for the current manifest.
- `notes(entry, id NULL, type, header_json, body, content_hash, rev)` derived by the Files codec. `id` is nullable.
  The row key is storage-local and is never written into a header.
- Operation receipts, grants, the writer lease. Dropping the database and rebuilding it from the bucket must give
  the same `notes` rows; that is a conformance test.

**Must survive byte for byte.**
- Every note and asset: whole-file bytes including BOM, fences, line endings, comments, key order, trailing bytes.
- Paths as stored (no NFC rewrite, §3.3), empty directories, the execute bit.
- Ids, content hashes and revisions follow from the bytes; the image never assigns an id.
- Everything under `plainkeep/` (manifest, types, logs, mirrors): they are ordinary entries.
- Bundles: carried as entries; the bundle's tree hash is a subtree of the vault's.

**Records born in the db form** need one more rule: a **canonical serialisation for a new note** (key order from the
template, block lists, the quoting of H5, LF, one final newline). The M0 codec must own this, so that a note created
in the web app has defined bytes before it ever reaches a folder.

**May differ.**
- Timestamps, inodes, extended attributes (§15 rule 7 already excludes them).
- `.plainkeep/` device state: never in the image. A restore starts a new member (§32.1 step 5).
- Dot-folders (`.obsidian/`, `.trash/`): outside the tree hash, carried only as an opt-in opaque "host state" set.
- The database's physical schema, object key prefix, compression and encryption at rest.

**Must refuse, not approximate.** Symlinks, reparse points, names that are not UTF-8 (`bundle-unrepresentable`'s
rule), unhydrated placeholders, a case-collision pair restored onto a case-insensitive disk (§8.2), and a target
volume without execute bits unless the receipt says modes were inferred (round 10 flagged this for `pkf-tree/1`).

**History.** Not in image v1. Old manifests are free snapshots; whether to retain them is policy. Version history
with attribution stays Git on the node (§32.2).

**Two uses, kept apart.** A *transfer* is a pinned, verified image (reuse §32.1 steps 1–3), which also makes the
image the backup format. A *live* db+bucket vault is a host whose `Store` is the image, taking part as a member or
as the single writer behind the node.

---

### 5. The mdbase connection: option B, as a host profile

Pick **B**, narrowed: mdbase is a row in §27.1's host-profile table, and the bridge is one more mirror of Core §6.6.

**What it generates** (preview first, regenerated only while the bytes still match, as for every mirror):
- `mdbase.yaml` at the root: `explicit_type_keys: [type]`, `id_field: id`, `validation: warn`, the vault timezone,
  `types_folder` and `contracts_folder` under `plainkeep/mirrors/mdbase/`, and `exclude` for `plainkeep/**`, the
  templates folder and each bundle's member paths. This is the one root file; say so in the preview.
- One type file per PKF type: no `match` section (so the folder never decides the type), `schema` from R7 with
  `additionalProperties: true`, `collection.links` from `link(type)`, `collection.read_defaults.status` set to the
  first status (it is exactly PKF §16's display default), `collection.unique` with `enforce: report`,
  `collection.path.pattern` from `folder` and `name_format` with no path-stored fields, and no `lifecycle`.

**Divergences the profile must list and test:** the bare-link tiebreak; path keys with a full case fold against
Obsidian's `toLowerCase` (§9.1); the collision suffix ` (2)` against Obsidian's ` 1`; table rows are invisible to
mdbase; a `[[/Topic]]` root-anchored link needs a vector under mdbase 08; records created by an mdbase tool of an
`ids: required` type have no id until plainkeep first acts on them (§12.2 already covers this).

**Why not A.** Nested `schema.value` is outside PKF's value model and uneditable in Properties (§6.1). Every PKF key
moves under `x-pkf`. Type notes would carry two identities (`type: type` and `kind: mdbase.type`). PKF's type grammar
becomes hostage to a 0.x spec with reject-on-minor rules.
**Why not C.** Exports do not count under the curator rules, and the mirror is cheap because the mechanism exists.
**Why not "PKF as an mdbase profile".** It would need the root marker for every vault (breaks §4 "opening writes
nothing"), mdbase's link resolution, and the exact fence. Those are PKF's host-measured rules.

**When.** After M2 (it needs types). Not in 0.16.

---

### 6. Disagreements to settle

| Question | Choose | Why | Obsidian test |
|---|---|---|---|
| **Header end** | Keep PKF's liberal read with `fence-not-exact` making the header read-only. Add one change: hash such a file by its bytes, as for an unreadable header (§7), so no hash depends on a contested reading. Name mdbase's exact rule as PKF's "well-formed" form; everything plainkeep writes meets it. | Obsidian's own readers disagree here (§6.1). Common parsers are liberal too (gray-matter closes at a line starting with `---`; Jekyll accepts `...` and trailing space: from memory, verify). mdbase's rule is chosen for parser simplicity, not from host evidence. | Fixture matrix: closer `--- `, `---\t`, `----`, `---x`, `...`, `... `, BOM, lone CR, closer at EOF with no newline. Read each through `metadataCache` frontmatter position, the Properties view, `processFrontMatter` and a Base, on each supported version, desktop and mobile. Publish the table and send it to mdbase. |
| **Flow or block on rewrite** | Adopt mdbase rule 3: a changed key keeps its collection style; new keys are block. Fall back to block when an item cannot be written safely in flow. | It is PKF's own narrow-write principle applied to style. It also stops two tools flipping one key between styles in Git. Low stakes: Obsidian's Properties editor rewrites to block anyway. | Extend the 2,430-edit harness: flow lists with items containing `,`, `]`, `#`, `: `, quotes, empty strings and quoted wikilinks; assert Obsidian's `parseYaml` value and untouched bytes. |
| **Ambiguous bare link** | Keep PKF: `navigate` reports, `target` refuses. Do not adopt the tiebreak. | mdbase's order (same directory, fewest segments, code point) is deterministic but is not Obsidian's (folder prefix, then path length, then an unstable order, §9.2). A deterministic wrong answer is worse for an agent than a refusal. | Tie fixtures through `getFirstLinkpathDest`, compared with an mdbase implementation; record every case where the two differ in the profile. |
| **Identity** | Keep ids in files, minted on reference. Two additions: the image's row key is never a PKF id (§4), and the mdbase profile sets `id_field: id`. | Path identity cannot survive a store without stable paths, or a rename made on another device. The gap to mdbase is smaller than the proposal says, since mdbase allows a collection's own id. | Obsidian "Make a copy" and template insertion with an `id` present (expect `id-contested`, §12.3); a rename through Obsidian Sync; the first-id race already listed in Core §15. |

---

### 7. What not to adopt, and what to cut

**Do not adopt from mdbase**
- `match.path_glob`, inferred and multi-type matching, path-stored fields: folders deciding meaning.
- The root marker as a requirement, and "engine MUST NOT write identity".
- JSON Schema as the authoring form; `additionalProperties: false` habits; `validation: error` as default.
- CEL as a required level; the Bases dialect evaluator and its oracle corpus (adapter "Optional Feature Requirements").
- Lifecycle `{ now: true }` on every update: it churns bytes and manufactures carrier conflicts.
- The three-way merge as the sync model. On conflict the merged record holds the first value and the second is left
  to the implementation (concurrent-edits "Inputs and result"). PKF's siblings are safer. Take only the strategy names later.
- The durable runtime and workflows-as-records wholesale. Core's jobs and receipts cover the need.
- A write without a revision for body replacement (12 "Concurrency"). R6 takes the useful half.

**Over-built in PKF and Core; cut or defer**
- **Managed replication** (§28.4–28.9: siblings, `former` chains, checkpoints, custody, depth rules). Carrier mode
  plus proposals plus a db+bucket host covers the goal. Move it to an experimental capability with no M-number.
- **Transitions with cohorts, promises and coordinator succession** (§30). Replace with offline conversion and a
  receipt, or remove with R11.
- **`tables/2` guard, inbox and tokens** (§29.2–29.4), pending R11.
- **Writable bundles through private custody** (Core §4.3). Round 10 rated it a blocker. Ship bundle recognition
  read-only in M2; a bundle move is a proposal.
- **`evidence`** (attestations, `vp2`), presentation mirrors, the third-party WASM ABI: after the starter vault works.
- **Host measurements inside normative text.** Keep the rule, move the numbers to the profile.

---

### 8. Priorities

**Before M0 (codec)**
1. R1 for Files only: extract Part I and Appendix A; R2 kit, claim document, diagnostic registry, envelope.
2. Settle §6's header-end and list-style rows with fixture runs. They change codec bytes.
3. Canonical new-note serialisation and the vault-level tree hash (§4). They are codec functions.
4. Record "the value model stays flat" as a decision, so R7 is a projection.
5. From round 10, only what touches M0–M2: Essentials rules 4, 8 and 10; `enum`/`set` character class; defaults order.

**Before M1 (kernel and CLI)**
6. R3 Operations draft, so the CLI's JSON is the spec.
7. R6 rebaseable edits.
8. A throwaway object-store `Store` to test Core §4.2 before the kernel hardens around POSIX.

**With M2 (types)**
9. R7 projection, R5 Query level 1, R9 library lock, bundles read-only.

**After M2**
10. R4 Image as a normative spec with round-trip fixtures; then the db+bucket host. I would put this ahead of M4 and
    M5: backup, transfer, the web app and the server all sit on it, and it is the goal as the owner wrote it.
11. R8 mdbase profile and mirror.

**Can wait**
12. CEL level 2, contracts, CloudEvents, merge strategies, leases and timers, R11, managed mode, the remaining
    round-10 blockers (all of them concern features that stay gated).

---

### Scores

"Foundation for the owner's goal", 0–10. The round-10 scores (8.7 and 7.8) were against six goals that did not
include db+bucket or third-party interop, so these are lower by construction.

| | Before | After these recommendations |
|---|---:|---:|
| PKF 0.15 | 7.0 | 8.8 |
| Core r15 | 6.5 | 8.0 |

PKF loses points for the monolith, the missing Operations, Query and Image specs, and a table encoding that cannot
round-trip. Core loses points for an API that is not a spec, an unspecified query filter, a storage seam tested on
one kind of store, and a large sync design ahead of evidence.

### If I were the owner

I would not run a 0.16 "mdbase pass". I would cut PKF Files out as its own small spec this week, settle the fence
and list-style questions with a day of Obsidian fixtures, add the canonical serialiser and the vault tree hash to the
M0 scope, and start building. In parallel I would write two short drafts, Operations and Image, because they are
what turn "a format plus an engine" into "something another app, a database and a bucket can hold". I would take
mdbase's packaging discipline and its operation vocabulary, generate an mdbase mirror after M2 so TaskNotes-class
tools can open the vault, and send the fence and tiebreak evidence upstream. I would stop designing managed sync,
transitions and writable bundles until a real carrier trial says they are needed.

## Review B · Codex gpt-6.2-astra

### 1. Verdict on the analysis

**[restructure] Keep PKF Files as the foundation. Adopt mdbase’s type-definition format for the optional typed layer. Give the whole vault a second, byte-preserving storage encoding.** I would decline the proposed eleven-item 0.16 release. It makes portable queries, workflow execution and package management prerequisites for a storage problem that none of them solves.

| Foundation for the owner’s goal | Current design | After the recommended changes |
|---|---:|---:|
| PKF 0.15 | **8.0/10** | **9.2/10** |
| Core r15 | **7.5/10** | **8.8/10** |

The scores after revision are design scores, conditional on the conformance tests below. PKF earns its current score from zero-write opening, optional identity, explicit activation and measured editor behavior. It loses points because its database form can preserve meaning while losing the user’s document. Core earns its score from checked commits and recovery. Its largest gaps are the absence of a whole-vault storage interface and unresolved authority when more than one device or application can write. [PKF §§4, 7, 12, 29–32](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md) · [Core §§4.2–4.6, 11, 15](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r15.md)

The proposal is right about mdbase’s strongest contribution. An independent implementer can say exactly which profiles passed, against which version, with which limits and evidence. PKF already has levels, normative vectors, an independent reader and unusually good host measurements. Its deficit is that an implementer must reconstruct the applicable suite from several rounds of prototypes, some of whose promised fixtures are still unwritten. The distinction matters. I found an actual disagreement between the two PKF readers, detailed in §6 below. [PKF §§15, 33](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:2170) · `mdbase/14-conformance.md:3–143`

These are the material corrections to `SCRATCH/r11/proposal.md`:

| Proposal claim | What the texts actually establish |
|---|---|
| **1. JSON Schema removes the handmade grammar.** | Keeping `"name: datatype @kind"` as authored source keeps a parser and two representations to reconcile. More importantly, PKF treats nested maps as unsupported, models numbers as exact decimals and accepts some quoted large numbers as `number`. mdbase validates a JSON data model, specifies a regex dialect and requires particular temporal formats. An off-the-shelf validator alone will disagree. PKF §§6.1, 16–17, App. A C1. `mdbase/03-records-and-frontmatter.md:239–270`, `06-json-schema-profile.md:20–77,135–191`. |
| **2 and 6. Contracts replace `library: meeting@2`.** | These answer different questions. `library` records where a local type came from. `implements` declares an application interface. The pack lock records ownership and exact installed resources. mdbase’s contract and implementation digests cover selected resolved semantics, excluding Markdown prose, display metadata and `x-*`. That exclusion matters if PKF puts freezes or identity policy under `x-pkf`. PKF §§16, 22. `mdbase/05a-data-contracts.md:167–245,246–305`, `type-packs_0.1.md:155–197`. |
| **3 and 11. CEL fills a query vacuum, and `.base` and `.canvas` are YAML records.** | Core already exposes snapshot-bound `query(filter, page)`. PKF §27 already specifies a portable Bases subset. mdbase defines `.base` as a YAML document when enabled. It names `.canvas` as an example of a **future JSON format**. The Bases adapter evaluates the Bases dialect and allows CEL translation only where behavior survives. PKF treats Canvas as an asset with an optional JSON reader and whole-document conflict handling. PKF §§10, 25, 27, 28.6. Core §11.1. `mdbase/03-records-and-frontmatter.md:3–19`, `adapters_obsidian-bases.md:14–44,103–110`. |
| **4 and 10. Standard operations and validity tiers express what PKF already does.** | mdbase’s `if_revision` is optional and an engine must not add it on a caller’s behalf. Its default batch is recoverably all-or-nothing and rejects repeated paths. Core plans can have dependent steps and persist a `partial` result. mdbase ordinarily reports cross-record faults, with an explicit serialized write-uniqueness exception. PKF can refuse a plan that newly breaks another record’s typed relation. These differences are observable by callers. PKF §13.3. Core §§4.4, 4.6. `mdbase/04-configuration.md:82–120`, `07-collection-semantics.md:282–315`, `12-operations.md:396–460,606–631`. |
| **7 and 8. Bring over read defaults, field merges, generators and move detection.** | mdbase read defaults apply to **missing** keys. PKF’s displayed starting status covers missing **and null**, and only an explicit status activates behavior. mdbase merges two edits against a common base. PKF replicates causal siblings, couples an attachment with its digest, and preserves ordered collections. mdbase’s ranked move heuristic can transfer history between identical files. These mechanisms solve different problems. PKF already defines random and derived IDs, portable filenames and period names. PKF §§8.3, 12, 16, 18–19, 28.6. `mdbase/03-records-and-frontmatter.md:112–135`, `09-lifecycle.md:50–94`, `concurrent-edits_0.1.md:33–100,341–363`. |
| **9. CloudEvents and durable jobs are missing.** | CloudEvents belongs to an optional interop profile. The durable-runtime companion adds fenced leases, timer generations and admission. Core **already** journals pending effects before dispatch, treats timeout as unknown, and restricts automatic replay to deduplicable calls. The useful addition is fencing a stale worker at the point of effect. A lease expiring on the node cannot stop a disconnected Mac from writing through a carrier. Core §6.3. `mdbase/interop_0.1.md` §§2, 7, 11, `runtime_0.2.md:386–447,495–521`. |
| **mdbase forbids in-file IDs, folders decide type, and it has nothing on hosted storage or privacy.** | It forbids an engine inserting **bookkeeping identity**. It expressly supports a user-owned ID as a link and move hint. Explicit type keys take precedence and suppress inference. The concurrent-edits spec expressly excludes transport and delete/edit policy, while the interop profile specifies authorization and digest-pinned approvals. The product also offers hosted and folder copies. The narrower finding stands: neither reviewed **format** specifies a complete, independently writable physical DB-plus-bucket encoding of a vault. PKF itself assigns privacy to engine policy. `mdbase/03-records-and-frontmatter.md:79–96`, `07-collection-semantics.md:57–85`, `concurrent-edits_0.1.md:13–31`, `interop_0.1.md` §§9–10. [PKF §14.2](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:791) · [mdbase’s description of its working copies](https://mdbase.dev/) |

### 2. Interoperability judgement

**[restructure] Choose a shared file tree with an optional typed vocabulary and two working storage forms.** Obsidian, a text editor and a folder-based agent should be able to work on `Projects/Roof.md` before anyone creates a manifest. After activation, a scheduled job can retain its ID across a rename. On a database-backed installation, `Projects/Roof.md` should still exist as a logical path with exact source bytes. Folders matter there too. They carry titles, relative links, attachment locations and bundle boundaries. Moving the storage must not change any of those meanings. [PKF §§3–5, 9–12, 19](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:104)

mdbase makes more sense for an application asking “which local types implement my task interface?” PKF makes more sense for an agent asking “can I change the file the human means while they are typing?” Making PKF an mdbase `core_read` extension would make collection discovery, type loading and schema validation part of the entry price for an ordinary folder. Making a separate PKF type language for every application would throw away mdbase’s best work. The boundary belongs between reading files and interpreting typed records. `mdbase/02-collection-layout.md:3–41`, `05a-data-contracts.md:3–38`, `14-conformance.md:3–41`. [Core §4.6](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r15.md:374)

**[edit] Use the movement’s actual test as an acceptance criterion.** Its signer guidance now explicitly requires working data, user choice of location, and a separately published schema for SQLite. An independent program should be able to edit the owner’s chosen folder **or** database and objects, with Plainkeep stopped and its service unavailable. Restarting Plainkeep must pick up that edit. An export button, an MCP endpoint and a published DDL whose only functioning writer is Plainkeep each fall short of that test on their own. The signer list credits mdbase with `.md`, `.yaml`, `.base`, and Obsidian separately with `.canvas`. It certifies no compatibility between the two. [Interoperable Context](https://interoperable.md/) · [Signer criteria](https://github.com/kepano/interoperable#what-fits-and-doesnt-fit) · [Signer list](https://interoperable.md/signers/)

### 3. What to refactor

| Proposed layer | Change and reason |
|---|---|
| **1. PKF Files** **[restructure]** | Keep discovery, exact document bytes, portable paths, assets, header/body spans, optional activated identity, explicit link addressing and diagnostics. Publish host-dependent navigation separately. Give each codec version one deterministic semantic hash, independent of which editor is installed. Move platform custody recipes and deployment topology off the Files implementer’s reading path. PKF §§3–15, App. A. |
| **2. Typed records and application contracts** **[rewrite]** | Replace the persisted `properties`, `required` and `enum/set` mini-languages with one JSON Schema profile. Keep shallow, Properties-editable values for ordinary notes. Permit structured metadata in explicitly recognized type control documents. Keep `## Meaning` and `## Not this`, typed links, inverses, ordered `items`, template references and behavior that schema cannot express. Distinguish persisted fields, effective display values and application contract projections in the API. A defaulted status cannot complete a task. PKF §§16–22. `mdbase/05-type-files.md:86–176`, `05a-data-contracts.md:223–245`. |
| **3. Storage encodings** **[rewrite]** | Specify folder and DB-plus-bucket encodings over the same file inventory. Make a raw document or attachment a first-class storage item even when it has no ID, invalid UTF-8, no known type, or a duplicate ID. The current row schema requires an ID primary key, unique logical path key and decoded header/body. It cannot represent precisely the states a transfer tool most needs to preserve. PKF §§7, 12.3, 29.1–29.3, App. B. |
| **4. Checked operations and the Core API** **[rewrite]** | Publish `snapshot/read → preview → submit → receipt/status` as a language-neutral behavior contract. Require target, exact preimage or free destination, instance evidence where available, and current owner at publication. Specify per-step outcomes, idempotency, held proposals and recovery. Advertise transaction guarantees per backend. CLI verbs, MCP tools and HTTP endpoints can group these operations for their users. An agent needs a way to follow a receipt after disconnection. Core §§4.2–4.6, 11.1 already contain most of this contract. |
| **5. Host and module interfaces** **[restructure]** | Keep codec, snapshot, mutation checks and receipts usable with no provider or scheduler installed. Make typed validation and asset readers pure extensions over a snapshot. Give effectful modules scoped reads, plan submission, a provider capability and durable effect receipts. Pin grants to the artifact, provider, approved field view **and PKF behavior that can change the effect**. Apply scope before link traversal, aggregates, result counts and provider dispatch. A due-date module can then operate without receiving journal bodies. Core §§5–6.4. `mdbase/interop_0.1.md` §10. |
| **6. Independently claimed capabilities** **[restructure]** | Publish replication, operational recovery, bundles, dense tables and host adapters separately. Define reader, checked-writer, lossless-storage and replica claims with explicit versions and dependencies. A versioned downloadable fixture pack and black-box runner suffice. A new repository is optional. PKF §§15, 28–33. `mdbase/14-conformance.md:47–143`. |

**[edit] Prove one existing Plainkeep workflow across those boundaries.** Use page 33’s ingestion example. A phone captures a PDF, Core stores its exact bytes, an extractor produces a derived note, a person edits the transcript, and a second extraction preserves their edits. Then move the vault to the other storage form and repeat. This tests module grants, original preservation, provenance, retries and useful behavior in a folder editor. Page 33 also exposes a genuine design hole: it allows large originals in `~/files`, while PKF §10 defines an asset inside the vault. A whole-vault claim needs an explicit rule for those originals. [Page 33, ingestion and external originals](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/33-building-on-core.html:191) · [PKF §25](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:1402)

### 4. The DB-plus-bucket ⇄ folder round trip

**[rewrite] Publish a working storage encoding whose source of truth is the original byte stream at each logical path.** A SQL projection of `{id, header, body, hash}` loses comments, scalar spellings, BOMs, fences and some body whitespace. PKF’s semantic hash deliberately equates some of those differences. Its row `byte_hash` is a length-framed hash of SQLite fields. It is a different quantity from SHA-256 of a Markdown file. The existing pinned backup algorithm is a much better starting point than `tables/2`. [PKF §7 and App. A C1–C2](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:2264) · [§29.3](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:1985) · [§32.1](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:2111)

| The encoding must specify | Proposed rule |
|---|---|
| **Inventory and objects** | Publish executable baseline SQL plus a provider-independent object-key convention, for example `objects/sha256/<digest>`. A versioned snapshot enumerates entries by exact relative path, kind, byte length, raw SHA-256 and portable mode where meaningful. Include directories that must survive empty. Define manifest byte encoding, path-component framing, sort order and root digest. Preserve original Unicode spelling. Keep collision keys and nullable, potentially contested note IDs as lookup data. Two paths may share bytes and remain two entries. |
| **Document fidelity** | Store exact Markdown, YAML, JSON Canvas, unknown files, templates, control files and attachments. Queryable headers, normalized bodies, semantic hashes and link indexes can be rebuilt under a named codec version. A structured database-side edit patches the original source at the changed range and installs new exact bytes. A folder editor sees the same patch after materialization. A format-aware reader may interpret Canvas as JSON while storage preserves its source bytes. |
| **Scope and availability** | Distinguish the physical inventory from PKF’s indexing exclusions. List what the chosen transfer includes, including ignored user content and any opted-in host settings. Device caches and credentials have separate treatment. Give approved external asset roots portable names and relative paths, capture their objects, and remap them on restore. A URL, absolute path, digest without bytes, or cloud placeholder cannot satisfy a complete transfer. Unrepresentable names, case collisions, symlinks, special files and unavailable execute-bit evidence require a declared preservation rule or a precise failure before cutover. PKF §§3.2–3.3, 8, 19.1, 32.1. |
| **Consistent writes and transfer of authority** | Upload and verify immutable objects first. Publish the new manifest and conditionally advance the expected database head in one transaction. Define stale-head conflict, retry, retention of pinned objects and garbage collection. On the folder side, pin and verify the source, stage into a fresh destination, verify its full inventory, then switch. Keep the old source until acceptance. Transfer of write authority requires fencing or quiescing the old writer. A live folder and a live database both accepting disconnected changes require the separate replication profile. |
| **History and recovery** | A content snapshot identifies one point in time. A resumable replica also needs the accepted frontier, checkpoints and retained operations, tombstones, contested IDs, siblings, pending proposals and per-step outcomes. Define a folder-side carrier for this portable state so it survives the reverse trip. Optional Git history needs the requested refs and reachable objects. Device-local unfinished custody, unpublished receipts and connector cursors need a separately verified recovery backup. Restore with fresh member identity and local authorization. A node snapshot cannot reconstruct an unpublished Mac receipt. PKF §§28.2–28.8, 32.1–32.2. Core §§4.6, 6.4, 8. |
| **Permitted differences** | SQL page layout, row order, indexes, object-store metadata, compression, transport encryption, local inode, local member identity and ordinary filesystem timestamps may differ. The portable manifest, selected paths, raw bytes, logical references and declared feature state must agree. User-authored timestamps remain content. On a destination that cannot express a required path or mode, retain the source and identify the exact obstruction. |

**[edit] Make the proof symmetric and independent.** For folder → DB → fresh folder, compare every included path and byte digest before opening an editor. For DB → folder → fresh DB, compare canonical manifests, reachable objects and declared feature state, then compare decoded records and link targets. Add a real edit in each working form with Plainkeep stopped. Include an ID-less note, two contested IDs, comments and CRLF, a sealed PDF, an empty bundle directory, an unknown control file and a missing object. Interrupt publication before and after the head switch. Every result must reopen at the old or the complete new head. This proves more than exporting the same notes twice.

### 5. The mdbase connection

**[rewrite] Choose A for type definitions, with opt-in collection activation.** `settings.types_folder` can point at `plainkeep/types`. mdbase discovers `*.md` recursively by `kind: mdbase.type`, so `meeting.type.md` can keep its filename and explanatory body. Replace PKF’s `type: type` header with the mdbase wrapper. Put PKF-only behavior under `x-pkf`, use `schema.ref` for a local JSON schema when that reads better, and set `explicit_type_keys: [type]` with no inferred match rules for PKF notes. Only an owner who wants mdbase discovery needs the root `mdbase.yaml`. Preview existing markers, nested collection roots, template directories, control files and bundle members before activation. `mdbase/02-collection-layout.md:3–13,59–89,110–130`, `04-configuration.md:40–61`, `05-type-files.md:86–176`. [PKF §16](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:855)

The cost of A is real. Type definitions become structured control documents, best edited in Markdown source or a schema-aware editor. Ordinary notes keep the flat frontmatter that Obsidian Properties handles well. With no existing vaults to migrate, I would pay that cost once. B creates two editable-looking definitions, and the first mdbase tool that changes `_types/` forces a choice between discarding someone’s edit and introducing reverse synchronization. C remains useful for conversion, but gives up the opportunity to share the working type definition.

**[edit] Claim compatibility per operation and application.** Sharing a definition gives other tools real access to working notes. An arbitrary filesystem writer can also ignore `x-pkf`, bypass a freeze, or rewrite a link. Core can detect and preserve such external edits. Only a writer using the checked protocol earns the checked-writer claim. Also, `settings.id_field: id` makes a simple wikilink try an ID **before** a filename. Enable it only against a collision-checked, activated namespace. Excludes shape discovery and provide no privacy boundary for a process with folder access. `mdbase/08-links.md:62–126`. [Core §§4.5–4.6](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/engine/core-r15.md:351)

**[edit] Withdraw the specific promise that generating two files lets TaskNotes open the vault directly.** The app’s published 1.0.12 manifest requests `full_collection` and five contracts, including `tasknotes.task`, `tasknotes.settings`, `obsidian.base` and `mdbase.view`. Its documented folder route uses Connect and an online copy. A generic mdbase CLI reading the same task file offline is one achievable claim. TaskNotes completing that task with the intended status, recurrence and access scope is a separate integration test. [TaskNotes app manifest](https://tasknotes.dev/app/reference/manifest/) · [TaskNotes folder workflow](https://tasknotes.dev/app/mdbase/)

### 6. Four disagreements to settle

| Decision | Required evidence |
|---|---|
| **[rewrite] Use exact `---` for the portable closing fence.** Accept LF/CRLF and an optional opening BOM on read. Keep Obsidian’s permissive span as a host observation. When the readers disagree on the boundary, retain exact bytes, expose the diagnostic, and hold structured edits and actions inferred from the disputed header. Give semantic hashing one host-independent interpretation. | I ran both supplied Python readers in memory on `---\nx: y\n...\nbody\n`. `props12` reports no header and hash `efaaa595…`. The clean-room reader reports a header and `8d89a544…`. The original `dots-end` host fixture places a real `---` **after** `...`, so it cannot establish that `...` alone ends Markdown frontmatter. Test standalone dots, dots followed by a later fence, `--- `, `----`, no closer, BOM, lone CR and EOF. Record body offset as well as Properties, metadata-cache and writer results. [Host fixture](/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review6/props/fixture.py:66) · [Reference splitter](/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review7/props/props12.py:185) · [Clean-room splitter](/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review7/cleanroom/independent_codec.py:910) · `mdbase/03-records-and-frontmatter.md:36–55`. |
| **[edit] Preserve the existing flow or block style when changing a list.** Use block style for newly created nonempty lists and `[]` for empty lists. Keep untouched entries and body bytes identical. | Test flow and block lists with quotes, inline comments, adjacent comments, CRLF and empty lists. Compare the intended value in Properties and Bases, then compare exact bytes outside the edited entry. Obsidian’s `processFrontMatter` converts flow to block and can discard comments even on a no-op. Its output is evidence about the host, not a requirement for an independent writer. [Host results, lines 68–82](/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review6/props/RESULTS.txt:68) · `mdbase/12-operations.md:567–604`. |
| **[edit] Keep ambiguity refusal for actions and host-specific results for clicks.** Write relations as verified explicit paths. A deterministic tiebreak is useful to an mdbase reader, but mdbase also permits that winner to drive inbound rewrites on rename. | Use duplicates at root and nested paths, dotted assets, `Straße`/`STRASSE`, ignored and configuration files, ID/filename shadowing, and repeated `SKILL.md` mains. Restart Obsidian and recreate a candidate. Record the clicked file, candidate set, action decision and actual rename diff. A changed winner must never redirect an agent edit. [PKF §§9.2–9.4](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:502) · [Observed restart ties](/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review6/links/RESULTS.txt:45) · `mdbase/08-links.md:97–126`, `12-operations.md:355–394`. |
| **[edit] Keep path identity for an immediate operation and optional in-file identity for durable references.** Scope a saved ID to its vault. Preserve an ID-less note through storage transfer without minting anything. A raw `pk_…` is an agent handle. A stored clickable relation uses the path spelling the editor can open. Correct Essentials rule 4 on this point. | Test native create, template insertion, rename, copy, duplicate ID, same-byte replacement at the old path, contested ID followed by disappearance, and a storage round trip. Check the first written bytes and whether a saved citation still targets the same record. A similarity score may suggest a move for review. It cannot authorize retargeting. [PKF §§9.4, 12](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-0.15.md:616) · [Essentials rule 4](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/spec/pkf-essentials-0.15.md:35) · [Same-byte replacement probe](/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review7/bridge/RESULTS.txt:9). |

The host evidence is version-specific. The header corpus covered desktop Obsidian 1.14.4 and 1.15.1. The later checked two-pane probe used desktop 1.14.4. Its phone fixture and a production bridge-absent ownership route remain unverified. My fresh execution was the two-reader comparison above. I did not run Obsidian or a carrier. [Header evidence](/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review6/props/RESULTS.txt:55) · [Bridge evidence limits](/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review7/bridge/RESULTS.txt:47)

### 7. What to leave out or cut

- **[edit] Leave path-derived type and property values out of native PKF records.** A move from `Work/` to `Archive/` should preserve the record’s meaning. Keep explicit type selection. Preserve original spellings when a host cannot represent a collision. mdbase allows certain log-backed tools to resolve discovered collisions by suffix-renaming records, and it pins Unicode 17 where PKF pins 16. A bridge needs fixtures for both decisions. `mdbase/02-collection-layout.md:202–253`, `07-collection-semantics.md:385–411`. PKF §§8, 13.4.
- **[edit] Leave automatic history reassignment, generic field merging and dense sequence generation out of Files.** Two identical daily templates can be different notes. A union can destroy the meaning of a reading order. An independently merged `file` and `file_sha256` can misidentify an original. Retain PKF’s coupled fields and explicit conflict resolution. A merge module can offer a preview when it has a genuine common base. mdbase itself provides no portable sequence allocator. PKF §§12.3, 19.2, 28.6–28.7. `mdbase/09-lifecycle.md:64–76`, `concurrent-edits_0.1.md:55–100`.
- **[restructure] Defer the full CEL and Bases evaluators.** Give the first consumers snapshot-bound filtering, deterministic ordering, a documented missing/null policy and a captured clock and timezone. Add a separately tested mdbase Query profile when a real saved view needs it. `cel_query` carries collection semantics and CEL host bindings. Bases has its own evaluator. Shipping both now would substantially enlarge the first implementation. Core §11.1. `mdbase/10-cel-profile.md:30–47`, `11-querying.md:37–74,167–224`, `14-conformance.md:30–45`.
- **[restructure] Remove authoritative per-type tables and distributed type transitions from the first product.** Keep SQLite as an index and as a baseline for the public object catalog. Reintroduce row-native data only against a measured dense-data workload. Today a type conversion can remove a note from Obsidian’s link inventory, and `pk_inbox` needs an engine to drain it. Neither belongs on the route to a faithful alternate encoding. PKF §§29.1–29.3, 30.1, 30.4. Core §§4.3, 8.
- **[restructure] Keep CloudEvents at external event boundaries and defer the general workflow runtime, presentation mirrors and third-party WASM ABI.** Retain scoped grants, effect receipts and unknown outcomes for first-party modules from day one. A local scheduled capture and an extractor can prove that interface before Plainkeep standardizes multicast events, distributed timers or plugin execution. Core §§5–6.6. `mdbase/interop_0.1.md` §§2–3, `runtime_0.2.md:286–307,386–447`.

### 8. Ranked priorities

| Rank | When | Deliverable and exit criterion |
|---:|---|---|
| 1 | **Before M0** | **[rewrite]** Settle the file source model, portable header boundary, raw versus semantic hashes, path versus durable identity, and host navigation versus action targeting. Publish the two-reader disagreement as a fixture with one expected answer. These decisions affect every subsequent byte and index. |
| 2 | **Before M0** | **[restructure]** Freeze the profile boundaries and a small storage fixture manifest. Include an ID-less note, malformed note, attachment and duplicate ID. Specify what counts as an exact round trip, including external originals. The database, sync and type-pack implementations can wait. |
| 3 | **M0 exit** | **[edit]** Ship the standalone Files pack, independent runner and Rust codec through its Python/WASM bindings. Compare spans, values, diagnostics, raw and semantic digests, narrow-write bytes, path collisions and both link results. Label host observations, simulated histories and unrun cases separately. PKF §33. Core §§13–14. |
| 4 | **M1** | **[rewrite]** Ship single-file checked writes and the smallest DB-plus-bucket reader/writer. Demonstrate zero-write open, same-byte replacement refusal, watcher-gap rebuild, interrupted publication and both independent round trips. Bring one desktop bridge path forward so the first agent edit can run while the owner is actually editing. |
| 5 | **M2 and first field trial** | **[edit]** Deliver one shared type definition, one task and one captured original. Prove native Obsidian creation, an independent mdbase read/edit of the same file, and a second folder editor. Resolve defaults before filename allocation and validate links at the final path. Hold disputed inverses on both a warm and a fresh index. Then run the Mac–iPhone–node trial, checking file delivery and feature-log delivery separately, with the Mac asleep and during an independent restore. [Round-ten findings and field trial](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/32-advisor-review.md:63) |
| 6 | **Before enabling each affected operation** | **[rewrite]** Close the remaining round-ten blockers. Bundle publication needs verified custody despite open descriptors and hard links, plus portable mode evidence. Carried acceptance must bind the exact target, plan and preimages, retain per-step receipts through compaction, and fence a former applier. Remote scopes need deterministic precedence. History attribution needs a unique receipt chain. None blocks the M0 codec. [Round-ten review B, §D](/Users/tamas/Documents/Personal/Projects/plainkeep/docs/design/redesign/pages/32-advisor-review.md:129) |
| 7 | **After demonstrated demand** | **[restructure]** Add pack upgrades, richer queries, remote writers, managed multiwriter replication, dense tables, scheduler interoperability and third-party modules independently. Give each a named consumer, a failure fixture and its own conformance claim. |

### If I were the owner

**[restructure]** I would approve a smaller 0.16 with three deliverables: one independently implementable Files specification, one type note an mdbase tool can actually use, and one lossless working storage encoding. My release demonstration would start with an ordinary folder, edit it in Obsidian, move it to a user-chosen database and bucket, edit it there with a second implementation, and bring it back. The original PDF, the human’s YAML comment, the ID-less note and the agent’s durable citation should all survive. That demonstration would justify building the rest of Plainkeep on this foundation.