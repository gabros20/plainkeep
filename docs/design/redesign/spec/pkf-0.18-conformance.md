---
doc: pkf-0.18-conformance
title: "PKF 0.18 · Conformance"
kind: spec
status: current
date: 2026-12-13
---
# PKF 0.18 · Conformance

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **New in 0.18**; takes over claims, the claim document, the diagnostics registry rule and the kit from [Suite 0.17 §§3.2–4](pkf-0.17.md)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Files](pkf-0.18-files.md) · [Records](pkf-0.18-records.md) · [Operations](pkf-0.18-operations.md) · [Storage](pkf-0.18-storage.md) · [Transfer](pkf-0.18-transfer.md) · [Hosts](pkf-0.18-hosts.md) · [Conventions](pkf-0.18-conventions.md) · [Application API 1](../engine/application-api-1.md) · [Module SDK 1](../engine/module-sdk-1.md)

This part says how an implementation proves what it supports. It defines the claim set and the four promises the
claims establish (§2), the PKF Kit (§3), the vectors and fixtures in it (§4), the black-box protocol a runner uses to
drive an implementation (§5), the machine-readable claim record (§6), the rules of the diagnostics registry (§7), and
how the format, its namespaces and its extensions evolve (§8). It is for implementers, for people choosing an
implementation, and for anyone proposing a change to PKF. MUST, SHOULD and MAY follow RFC 2119.

## 1. Scope

### 1.1 Conformance is the product

PKF's promise is that the owner can leave: their information stays useful without the software that made it
([Suite §2](pkf-0.18.md)). The only evidence for that promise is an implementation that plainkeep's authors did not
write, reading and writing the same vault and passing the same tests. So the specification, its vectors, its runner
and its claim records are one product, the **PKF Kit**, published so that anyone can build, test and compare
implementations without importing Core.

### 1.2 Terms

| Term | Meaning |
|---|---|
| **Implementation** | A program or library that reads or writes PKF vaults: Core, the kit's reference tools, an independent reader, an application |
| **Implementation under test (IUT)** | The implementation a runner is driving, through its **adapter**: a small program that speaks §5's protocol and calls the implementation |
| **Claim** | A statement that an implementation meets one named set of requirements of one owning part (§2.2) |
| **Profile** | A named, versioned qualification of a claim: which host, store profile, convention, pack, representation, compile target or binding it was tested with (§2.3) |
| **Limit** | A stated boundary within which a claim holds (§2.4) |
| **Case** | One test of the kit: a vector, a fixture, a property, a history, a differential, a permission test, a host record or a performance baseline (§4) |
| **Runner** | The kit program that drives an IUT through cases and writes a report (§5) |
| **Report** | The runner's record of one run: every case, its result, the environment (§5.11) |
| **Claim record** | A JSON document an implementation publishes with a release, naming its claims and the digest of the report that supports them (§6) |
| **`staged`** | Specified, not yet run against a real implementation or host. A `staged` case is not evidence |

### 1.3 What this part owns

This part owns the claim set's structure, the promises, the profile and limit forms, the kit layout, the case format,
the runner protocol, the claim record, the rules of the diagnostics registry, the namespace grammar, the proposal
process and the compatibility matrix. It does **not** own what any one claim requires: each claim's requirements and
its vectors are stated once, by the part that owns the claim (§2.2). Where this part summarises a claim, the owning
part wins.

## 2. Claims

### 2.1 The four promises

PKF makes four promises. Each is established by separate claims, and an implementation can keep the first without the
other three.

| Promise | It means | Established by |
|---|---|---|
| **Portability** | Any committed revision can be recovered as ordinary files | `files-read`, `store-folder`, and `transfer-copy` from every store profile the implementation claims to a folder. For a database store, `independent-read` makes the promise hold without the implementation |
| **Replication** | Independent changes reconcile without silently losing a version | `replica-folder`; `replica-history` for carried history |
| **Live collaboration** | Participants exchange fine-grained edits while they work | `live-client` (an editor or agent that joins), `live-authority` (the document owner) |
| **Disaster recovery** | The service can recover its working state, receipts and coordination records | `backup-vault`, `recovery-service` |

An implementation that advertises a promise MUST hold every claim the row names, for every profile it advertises the
promise for. A hosted service that cannot offer an independently readable database still keeps the portability
promise through `transfer-copy` to a folder; it MUST NOT advertise `independent-read` or `independent-publish` unless
those claims pass.

### 2.2 The claim set

These twenty claims are the whole set. "PKF compatible", "PKF conformant" or any similar phrase without a claim
record (§6) is not a claim, and an implementation MUST NOT use such a phrase without naming its claim record.

| Claim | Promise | Owner | What a claiming implementation does | Requires | Profile kinds |
|---|---|---|---|---|---|
| `files-read` | Portability | [Files §14](pkf-0.18-files.md) | Reads every vault as Files says: header and values, the three hashes, names, both link functions, sections, diagnostics | — | `host` |
| `files-write` | — | [Files §14](pkf-0.18-files.md) | Creates notes with the canonical serialisation and makes narrow writes that keep untouched bytes, through the single-file checked write of [Operations §2](pkf-0.18-operations.md) and its result envelope | `files-read` | `host`, `operations` |
| `records-read` | — | [Records §12](pkf-0.18-records.md) | Reads records in each claimed representation: identity, properties, relations, attachments, parts, collections, provenance; serves bare files without inventing ids or types | `files-read` | `representation`, `convention`, `host` |
| `records-write` | — | [Records §12](pkf-0.18-records.md) | Writes records in each representation whose write definition is published, through Operations; level 2 (plans, recovery, fencing, proposals and receipts) as the profile `operations:level-2`, which a write that changes more than one entry requires | `records-read`, `files-write` | `representation`, `convention`, `operations`, `host` |
| `types` | — | [Types §10](pkf-0.18-types.md) | Validates type notes and values, applies defaults and inverses, computes the JSON Schema projection, applies type versions and migrations | `records-read` | — |
| `contracts` | — | [Contracts §10](pkf-0.18-contracts.md) | Resolves contracts and bindings, reads and writes through them by their rules, installs and upgrades packs with the lock | `types` | `pack` |
| `query-1` | — | [Query §9](pkf-0.18-query.md) | Evaluates the level-1 filter, ordering and pagination exactly; compiles it to the claimed targets with stated fidelity | `records-read` | `target` |
| `views` | — | [Query §9](pkf-0.18-query.md) | Reads, evaluates and writes portable saved views; compiles them to host forms and reports approximations | `query-1` | `target` |
| `store-folder` | Portability | [Inventory §7](pkf-0.18-inventory.md) | Reads a folder or Git working tree into a logical inventory, computes `pkf-tree/2`, writes a fresh folder, states its capture consistency | — | `store`, `host` |
| `store-database` | — | [Storage §11](pkf-0.18-storage.md) | Implements a database store profile: revisions and lineage, placement, the publication protocol, fencing, retention, projections and public read views | `files-read` | `store` |
| `transfer-copy` | Portability | [Transfer §10](pkf-0.18-transfer.md) | Verified copy between the store profiles and archive containers it claims, in both directions | `store-folder` or `store-database`, for each end | `store`, `archive` |
| `transfer-move` | — | [Transfer §10](pkf-0.18-transfer.md) | The move state machine with fencing, drain, approval binding and idempotent recovery | `transfer-copy` | `store` |
| `independent-read` | Portability | [Storage §11](pkf-0.18-storage.md) | Its database store can be read completely by a program that knows only the published layout | `store-database` | `store` |
| `independent-publish` | — | [Storage §11](pkf-0.18-storage.md) | Its database store accepts an exclusive independent publication by the published procedure and picks it up on restart | `independent-read` | `store` |
| `replica-folder` | Replication | [Replication §9](pkf-0.18-replication.md) | Keeps a folder replica: durable per-replica state, full reconciliation, reconciliation with proven ancestry, no inferred bases | `store-folder`, `files-write` | `carrier`, `host` |
| `replica-history` | Replication | [Replication §9](pkf-0.18-replication.md) | Carries and bootstraps replica history, keeping every unresolved version across expiry | `replica-folder` | `carrier` |
| `live-client` | Live collaboration | [Collaboration §13](pkf-0.18-collaboration.md) | Joins a collaborative document as an editor binding or agent: admission, a fresh actor, private forks of rejected changes, offline commitments | `records-read` | `binding`, `offline` |
| `live-authority` | Live collaboration | [Collaboration §13](pkf-0.18-collaboration.md) | Owns collaborative documents: validated admission, durable acknowledgement, publication records, recovery | `records-write` with `operations:level-2`; `store-folder` or `store-database` | `store` |
| `backup-vault` | Disaster recovery | [Transfer §10](pkf-0.18-transfer.md) | Makes and verifies backups and snapshots of a vault and restores them into a fresh generation | `transfer-copy` | `store`, `archive` |
| `recovery-service` | Disaster recovery | [Transfer §10](pkf-0.18-transfer.md) | Makes a service recovery package (coordination state, pending work, module state, collaborative documents, reachable objects) and restores it into a fresh generation | `backup-vault` | `store` |

[Operations](pkf-0.18-operations.md) owns no claim: its levels are required by `files-write` (level 1) and by
`records-write` (level 1, with level 2 as a profile). Host profiles ([Hosts](pkf-0.18-hosts.md)) and conventions
([Conventions §1](pkf-0.18-conventions.md)) are profiles of claims, not claims.

### 2.3 Profiles

A profile qualifies a claim. A claim with no profile of a kind its row lists makes no statement about that kind: a
`files-write` claim without a `host` profile says nothing about writing safely beside any particular editor.

```
profile    = kind ":" name [ "@" version ]
kind       = "host" / "convention" / "pack" / "representation" / "store" / "target"
           / "operations" / "binding" / "carrier" / "archive" / "offline"
           / "read-mode"
name       = 1*( LCALPHA / DIGIT / "-" / "." / "_" )     ; as the owning part spells it
version    = 1*( ALPHA / DIGIT / "." / "-" / "+" )
```

| Kind | Names | Version is | Owner |
|---|---|---|---|
| `host` | `obsidian`, `git`, `markdown`, `tolaria`, `mdbase`, `agent-skills`, and profiles added by [Hosts §7](pkf-0.18-hosts.md) | The host's product version the evidence was measured on (`host:obsidian@1.12`) | [Hosts](pkf-0.18-hosts.md) |
| `convention` | `knowledge`, `action`, `media`, `agent`, `collection` | The PKF version (`convention:media@0.18`) | [Conventions §1](pkf-0.18-conventions.md) |
| `pack` | A pack's namespaced id (`org.plainkeep.pack.agent`) | The pack version | [Contracts §7](pkf-0.18-contracts.md) |
| `representation` | `document`, `asset-record`, `bundle`, `dataset`, `dataset-row` | none | [Records §3](pkf-0.18-records.md) |
| `store` | `folder`, `sqlite-directory`, `sqlite-snapshot`, `postgres-object`, `edge-object` | The profile version | [Storage §3](pkf-0.18-storage.md) |
| `target` | `sql-sqlite`, `sql-postgresql`, `bases`, `cel` | none | [Query §6](pkf-0.18-query.md) |
| `operations` | `level-1`, `level-2`, and the level options Operations defines (`proposals-write`, `proposals-apply-one`, `rename-refs-sequence`, `custody`, `applier`, `git-check`, `rename-refs-host`) | none | [Operations §1](pkf-0.18-operations.md) |
| `offline` | `local-first` (the offline and local-first commitments) | none | [Collaboration §12](pkf-0.18-collaboration.md) |
| `read-mode` | `at-revision`, `current`, `eventual`, `live` | none | [Query §9](pkf-0.18-query.md) |
| `binding` | An editor binding's name (`codemirror-web`, `obsidian`) | The editor's version | [Collaboration §3](pkf-0.18-collaboration.md) |
| `carrier` | A carrier's name (`git`, `icloud`, `syncthing`, `obsidian-sync`) | none | [Replication §8](pkf-0.18-replication.md) |
| `archive` | `folder`, `tar`, `zip`, `sqlite-snapshot` | none | [Transfer §4](pkf-0.18-transfer.md) |

A profile whose owning part marks it experimental (the `edge-object` store profile, the `dataset-row`
representation) can only appear on a claim whose status is `experimental` (§2.5).

### 2.4 Limits

A limit is a boundary within which a claim holds: `{"id": "max_object", "value": 5368709120}`. Each owning
part defines the limit ids its claims may state and what each means; this part defines only their form and rules:

- an id is lowercase ASCII words joined by `-` or `_` (the owning part's spelling), 1–48 characters; a value is a
  string, a number or a boolean; an optional `note` is text for people;
- a limit **narrows** a claim and never widens it: an implementation that limits `max_object` ([Storage §3](pkf-0.18-storage.md)) refuses, with the
  owning part's diagnostic, what lies beyond the limit; it never approximates;
- a requirement the owning part marks as minimum (Query's evaluator limits, a store's path length) cannot be limited
  below its minimum; such a claim fails;
- cases outside a stated limit are skipped by the runner and counted as `limited` in the report (§5.11), never as
  passed.

### 2.5 Claim status and evidence

Every claim in a claim record has one status:

| Status | Meaning | Evidence required |
|---|---|---|
| `supported` | The implementation meets the claim within its profiles and limits | A runner report in which every normative case the owning part requires for the claim and its profiles ran and passed. No failures; skips only for `limited` cases |
| `experimental` | Partly meets the claim, or the claim or a profile is experimental in its owning part | A runner report; failures allowed and counted; the record MUST say `experimental` wherever the claim is shown |
| `intent` | A statement of intent | None. The record MUST say so wherever the claim is shown |

A claim whose required cases are all `staged` cannot be `supported`: it is `experimental` at best, because nothing has
run. A claim record whose claims are all `intent` makes no conformance statement.

### 2.6 Levels are reference configurations

Adoption levels A0–A5 ([Suite §3](pkf-0.18.md)) are reference configurations, not claim tiers. A product describes its
level for people and its claims for programs. A level never implies a claim: an A3 application without
collaboration claims neither `live-client` nor `live-authority`; an A4 node on SQLite claims `store-database` with
`store:sqlite-directory`.

### 2.7 Foundational formats need two implementations

Before PKF 1.0, a claim of `supported` on a **foundational wire format** additionally requires that a second,
independent implementation or a clean-room reader passes the same cases (§8.4). The foundational formats are: the
note header, value model and narrow-write rules ([Files](pkf-0.18-files.md) App. H), the three hashes (Files §7 and
App. C), names and link resolution (Files §§8–9, App. N, L), `pkf-tree/2` and the folder encoding
([Inventory](pkf-0.18-inventory.md)), the `pkf-store/3` layout and the `pkf_v1_*` views
([Store-SQL](pkf-0.18-store-sql.md)), the proposal and receipt files ([Operations §6](pkf-0.18-operations.md)), the
portable semantic state files ([Records §11](pkf-0.18-records.md)), the claim record (§6) and the runner protocol
(§5). Until the second implementation passes, the claim is `experimental`.

## 3. The kit

### 3.1 What the kit is

The **PKF Kit** is one of plainkeep's four products ([Suite §1](pkf-0.18.md)): everything an independent implementer,
an A1 repository or an agent needs, and nothing else. It lives in its own public repository and is versioned with
the suite.

### 3.2 Layout

```
pkf-kit/
  specs/                 the suite and its parts, as published
  schemas/               JSON Schemas: claim record, runner messages, case files, diagnostics registry,
                         and the schemas each part publishes (envelope, receipts, proposal files, views, contracts)
  diagnostics/
    registry.json        the generated registry (§7)
  vectors/
    files/  inventory/  records/  types/  contracts/  query/  views/  operations/
    storage/  store-sql/  transfer/  replication/  collaboration/
    hosts/<profile>/  conventions/<name>/  modules/  conformance/
  fixtures/
    m1-round-trip/       the M1 proof (§4.13)
    benchmark-vault/     the heterogeneous benchmark vault and its journey (§4.12)
    malformed/           malformed-input corpora, by area
  reference/
    pkf                  the A1 reference script
    reader/              the small clean-room reader and verifier
  runner/                the runner (§5) and its self-test adapter
  claims/                submitted claim records (§6) and the generated compatibility matrix (§8.7)
  packs/                 the convention packs and the catalogue packs (Conventions §1, Contracts §7)
  templates/             AGENTS.md, the PKF skill, .gitattributes, a CI workflow
  examples/
    starter/             a starter vault, in both link styles
    application/  connector/  custom-view/      worked extension examples (§8.6)
  proposals/             the proposal process's records (§8.3)
```

| Item | What it is | Owner of its content |
|---|---|---|
| `specs/` | The published text | Each part |
| `schemas/` | Machine-readable schemas. Each part's schemas are that part's; this part's are the claim record (§6), the runner messages (§5) and the case file (§4.2) | Each part; Conformance |
| `diagnostics/registry.json` | The union of every part's codes, generated (§7) | Each part, per code |
| `vectors/<area>/` | Normative cases per area. `hosts/<profile>/` holds recorded host behaviour; `modules/` the module SDK's interface and capability tests ([Module SDK §9](../engine/module-sdk-1.md)); `conformance/` the runner's own protocol tests | The part owning the area |
| `fixtures/` | Larger, cross-part fixtures | Conformance, with the parts they exercise |
| `reference/pkf` | The A1 reference script: one file, Python standard library only. A repository copies it in. It implements Operations level 1 with the command names of [Operations §8](pkf-0.18-operations.md) (`read`, `create`, `set`/`add`/`remove`/`append`, `mv`, `rm`, `status`, `proposals`, `proposal check --git`, `proposal apply --as-owner` for one-step proposals), plus `lint`, which prints the Operations §10 envelope. It reads and writes the folder store and MAY read a `sqlite-directory` store. Batches, plans and collaborative documents stay with Core | Conformance |
| `reference/reader/` | A small reader and verifier written from the text alone, in a different language from Core: inventory and `pkf-tree/2`, header reading and the three hashes, link resolution, the `pkf-store/3` independent read, and claim-record and report verification. It is the second implementation of §2.7 for what it covers, and the independent program of the independence and round-trip tests | Conformance |
| `runner/` | The runner and a self-test adapter that wraps `reference/reader` | Conformance |
| `claims/` | Claim records submitted by implementations, and `matrix.json` generated from them (§8.7) | Submitters; generated |
| `packs/` | The convention packs `org.plainkeep.pack.knowledge`, `.action`, `.media`, `.agent`, `.collection` ([Conventions §1](pkf-0.18-conventions.md)) and the other catalogue packs ([Contracts §7](pkf-0.18-contracts.md)) | Conventions, Contracts |
| `templates/` | `AGENTS.md`, the PKF skill, `.gitattributes` (`* -text`), a CI workflow that runs `pkf lint` and, optionally, the runner | Hosts §3, Conformance |
| `examples/` | The starter vault (a manifest, the starter types, templates and a few linked notes, in both link styles) and the worked examples of §8.6 | Conformance |

### 3.3 Versions of the kit

The kit is versioned `<suite>.<patch>` (`0.18.0`, `0.18.1`). A patch adds cases, fixes runner defects and corrects
`staged` cases; it never changes what a released normative case expects. A case that turns out to be wrong is
**retired** and a corrected case gets a new id (§4.2); ids are never reused. The kit carries its own format versions:
the runner protocol `pkf-runner/1` (§5), the claim record `pkf_claim_record: 1` (§6), the case file `pkf_case: 1`
(§4.2) and the registry `pkf_diagnostics: 1` (§7). The other version systems are [Suite §7](pkf-0.18.md)'s.

### 3.4 Vectors are normative

Where the text and a released normative case disagree, that is a defect in the suite: the next kit patch retires the
case or the next suite version changes the text, and the defect is recorded in both. Until then implementations
follow the text and the runner reports the case as `disputed`, which counts as neither pass nor fail. A case is
normative when its owning part says so and it has run against at least one implementation; until then it is
`staged`.

### 3.5 Licences

The kit is meant to be used without asking. The recommended licences are CC BY 4.0 for the specification text, CC0 1.0
for schemas, vectors, fixtures and packs, and Apache-2.0 for the reference tools and the runner. This is a
recommendation awaiting the owner's decision ([Core r18 §18](../engine/core-r18.md)).

## 4. Vectors and fixtures

### 4.1 Kinds of evidence

| Kind | Shows | Stored as | Typical areas |
|---|---|---|---|
| **Vector** (positive and negative) | A deterministic function gives exactly the expected result, or exactly the expected diagnostics | A case with input bytes and expected outputs | files, inventory, records, types, query |
| **Exact bytes** | A writer produces exactly these bytes | Expected output files compared byte for byte | files (narrow writes, canonical serialisation), inventory (manifests), conventions (lines) |
| **Malformed corpus** | Bad input is diagnosed and never crashes, hangs or writes | `fixtures/malformed/<area>/` with expected diagnostics, and a time and memory bound | files, store-sql, schemas |
| **Property-based round trip** | A property holds for generated inputs | A generator, seeds and the property (§4.4) | files ⇄ inventory, folder ⇄ database, narrow writes |
| **Differential** | Two evaluations agree | A case naming both sides (§4.6) | query (evaluator vs SQL), storage (incremental vs full projection), reader vs IUT |
| **History** | A system survives adversarial crashes and timings | A history script with fault arms and invariants (§4.5) | storage, transfer, operations level 2, replication, collaboration |
| **Cross-language** | Every binding of one implementation gives the same bytes | The same case run through each binding (§4.7) | files, records, query |
| **Permission** | Authority is enforced: refusals, revocation, ownership, inert imported content | Principals, grants and expected refusals (§4.8) | operations, collaboration, modules, conventions/agent |
| **Host record** | What a named host version does | Recorded behaviour with product version, platform and date ([Hosts §1](pkf-0.18-hosts.md)) | hosts |
| **Performance baseline** | How fast and how large, on declared hardware and workload | A workload, a hardware declaration and measures (§4.10) | storage, query, the benchmark vault |

### 4.2 The case

A case is a directory `vectors/<area>/<group>/<name>/` (or under `fixtures/`) holding `case.json`, an `input/`
directory and an `expect/` directory. Its **id** is its path below `vectors/` or `fixtures/`
(`files/header/bom-before-fence`), lowercase ASCII letters, digits, `-` and `/`. Ids are never reused (§3.3).

| Member of `case.json` | Required | Meaning |
|---|---|---|
| `pkf_case` | yes | `1` |
| `id` | yes | The case id, equal to its path |
| `part`, `sections` | yes | The owning part and the sections the case tests (`["§7", "App. C"]`) |
| `claims` | yes | The claims the case is evidence for |
| `profiles` | no | Profiles the case applies to; absent means every profile of those claims |
| `kind` | yes | One of §4.1's kinds: `vector`, `bytes`, `malformed`, `property`, `differential`, `history`, `cross-language`, `permission`, `host-record`, `performance` |
| `status` | yes | `normative`, `staged` or `retired` (with `replaced_by`) |
| `requires` | no | Adapter capabilities the case needs: hook points (§5.8), stores, clock control |
| `limits` | no | Limit ids whose stated values make this case `limited` (§2.4) |
| `steps` | yes | Runner actions in order: protocol calls (§5), direct actions of the runner (write a file, run the reference reader, kill the IUT), and checks |
| `expect` | yes | Expected results per step, by reference to files in `expect/` or inline |
| `bounds` | no | Time and memory bounds for the whole case |
| `evidence` | no | Where the case came from (`proto/review7/props/vectors.json#12`) and which implementations have run it |

```json
{
  "pkf_case": 1,
  "id": "files/hash/crlf-no-final-newline",
  "part": "files",
  "sections": ["§7", "App. C"],
  "claims": ["files-read"],
  "kind": "vector",
  "status": "normative",
  "steps": [
    {"call": "fn.call", "params": {"function": "files.hash", "input": {"bytes": "input/note.md"}}}
  ],
  "expect": [
    {"result": {"raw": "sha256:…", "content": "pkf-content/2:…"}, "diagnostics": []}
  ],
  "evidence": {"source": "proto/review7/props/vectors.json#cases[12]"}
}
```

### 4.3 Comparing results

The runner, never the IUT, decides whether a case passed:

- **Bytes** are compared exactly; the report records the SHA-256 of expected and actual bytes, and a diff for text.
- **JSON results** are compared as JSON values: objects by member, arrays in order unless the owning part says a
  member is a set, numbers by their exact decimal text. Members the expectation does not name are ignored unless the
  case says `"exact": true`.
- **Diagnostics** are compared as a set of `(code, subject)` pairs, where the subject is a path, an id or a request
  step; `details` are compared as a subset. An unexpected diagnostic of severity `error` or `warning` fails the case;
  an unexpected `info` is reported and does not.
- **Outcomes** ([Operations §5](pkf-0.18-operations.md)) are compared exactly.
- **Inventories** are compared as `pkf-tree/2` manifest bytes ([Inventory §3](pkf-0.18-inventory.md)).
- **Placeholders** stand for values an implementation chooses: `{{id:n}}` (the n-th minted id, consistent across the
  case), `{{request:n}}`, `{{time}}` (any instant within the case's clock window). A placeholder never stands for a
  hash of content the case fixes.

### 4.4 Property-based cases

A property case names a **generator** (an id and version from the kit's generator library), a **property** (a check
over the generated input and the IUT's outputs), a number of iterations and the seeds. The runner records every seed
it used. A failure is **shrunk** to a smallest failing input, and that input is published as a new normative vector
before the defect is closed, so the failure is replayed by every later run. Generators produce bytes that cover the
part's edge cases: BOM, CRLF, lone CR, no final newline, invalid UTF-8, NUL, astral-plane characters, combining
marks, composed and decomposed names, the 8 MiB placement boundary, empty directories and execute bits.

### 4.5 Histories

A history case is a script over several **actors**: one or more IUT instances, the runner acting as an independent
program or an outside editor, the reference reader, and a clock. Each step is a call, a direct file or database
action, a fault arm (§5.8) or a kill and restart. A history states **invariants** that the runner checks after every
recovery, chosen from the owning part's list, for example:

- a reader sees exactly the old revision or exactly the complete new one, never a mixture
  ([Storage §4](pkf-0.18-storage.md));
- no version is silently discarded: every change made by any actor is present, preserved as a proposal or unresolved
  version, or reported ([Replication §6](pkf-0.18-replication.md));
- no committed effect runs twice, and a call of unknown completion is reported `unknown`
  ([Operations §7](pkf-0.18-operations.md), [Runtime §9](../engine/runtime-1.md));
- no publication under a stale authority ([Storage §5](pkf-0.18-storage.md));
- a transfer leaves exactly one active authority ([Transfer §3](pkf-0.18-transfer.md)).

Histories are generated as well as written: the runner MAY enumerate every single-kill point of a scripted run, or
sample interleavings of `pause` points by seed (§4.4's rules for seeds and shrinking apply). The state machines that
the owning parts mark for model checking (publication, move, lease, collection) also publish their model and the
counterexample traces it found as history cases ([Core r18 §17](../engine/core-r18.md)).

### 4.6 Differential cases

A differential case runs one input through two evaluators that must agree: the IUT and the reference reader; Query's
evaluator and its SQL compilation on SQLite and on PostgreSQL ([Query §6](pkf-0.18-query.md)); an incremental
projection and a full rebuild ([Storage §7](pkf-0.18-storage.md)); a folder and a database store holding the same
revision. A disagreement fails the case; the report shows both sides.

### 4.7 Cross-language cases

An implementation with several bindings ([Application API §4](../engine/application-api-1.md): Rust, the C ABI, Python,
JavaScript, WebAssembly) runs the same byte-producing cases through each binding it ships. Every binding MUST give the
same bytes, hashes and positions. The claim record lists the bindings tested (§6). A binding not tested is not covered
by the claim.

### 4.8 Permission cases

A permission case declares principals, roles ([Policy §2](../engine/policy-1.md): `viewer`, `commenter`,
`contributor`, `editor`, `publisher`, `administrator`), grants and the agent modes `read`, `checked-edit` and
`branch`, then makes requests and expects refusals or outcomes. Required groups: a request beyond its grant is refused;
a revoked grant stops the next request; knowing a SHA-256 grants no object read ([Storage §10](pkf-0.18-storage.md));
an MCP client may propose without being able to accept; executable content in a received vault stays inert
([Policy §5](../engine/policy-1.md)); a model preference or requested capability grants nothing
([Conventions §6](pkf-0.18-conventions.md)).

### 4.9 Host records

Recorded host behaviour is a case of kind `host-record`: the host, its exact version, the platform, the date, the
procedure, and what was observed, with the evidence state `measured`, `documented` or `staged`
([Hosts §1](pkf-0.18-hosts.md)). A record holds only for the version it names; a new host version needs a new run
before an implementation relies on it.

### 4.10 Performance baselines

A performance case declares its workload (a fixture and a script of operations), the hardware (CPU model, cores,
memory, storage type) and the measures: elapsed time, peak memory, stored bytes, write amplification, object requests,
network bytes, recovery time and projection freshness. A baseline is not pass or fail unless a claim states a budget
as a limit; then exceeding the budget fails the case. Baselines are published with the report so that regressions are
visible across releases.

### 4.11 Evidence migrating into the kit

The evidence of earlier rounds moves into the kit in M0–M1 ([Core r18 §18](../engine/core-r18.md)). Each owning part
lists its own sources; the main moves are:

| From | To |
|---|---|
| `proto/review7/props/`, `proto/review7/cleanroom/`, `proto/review6/props/` | `vectors/files/header/`, `vectors/files/hash/`; the clean-room reader seeds `reference/reader/` |
| `proto/review6/links/`, `proto/review7/links/`, `proto/review6/names/` | `vectors/files/links/`, `vectors/files/names/` |
| `proto/review4/files/kit/` | `vectors/files/sections/`, `vectors/conventions/knowledge/` |
| `proto/review4/` (citations, drift, review projection) | `vectors/conventions/knowledge/`, `vectors/conventions/evidence/` (`staged`, deferred) |
| `proto/review6/library/` | `vectors/types/library/`, `packs/` |
| `proto/review4/mutation/`, `proto/real/linux/` | `vectors/operations/level2/` as history cases |
| `proto/review6/bridge/`, `proto/review7/bridge/`, `proto/review5/obsidian-linkfirst/`, `proto/real/obsidian-mac/` | `vectors/hosts/obsidian/` as host records |
| `proto/extract/` | `vectors/conventions/media/` (seal and re-extraction) and the runtime's extraction baselines |
| `proto/review4/transitions/`, `proto/real/icloud/` | `vectors/transfer/`, `vectors/replication/` |
| The round-12 storage scripts (`schema.sql`, `exercise*.py`) | `vectors/store-sql/`, rewritten for `pkf-store/3` |

### 4.12 The heterogeneous benchmark vault

One deliberately mixed vault is the **permanent integration fixture** of plainkeep. Every release of Core runs it, and
any implementation claiming the claims a step exercises MAY run that step and publish the result with its claim
record.

**Composition.** These are proposed benchmark sizes, not measured capacity claims. The fixture ships at three scales:
`s` (1 % of each count), `m` (10 %) and `l` (the full counts).

| Content | Full scale |
|---|---:|
| Personal and organisational notes | 5,000 |
| Design assets (images, a few design files) | 10,000 |
| Bookmarks | 10,000 |
| Research PDFs | 500 |
| Agent packages, prompts and definitions (including Agent Skill folders with scripts and dot-file resources) | 100 |
| Tasks, contacts, projects and journal entries | 5,000 |
| Dataset rows (CSV and qualified JSONL, exact decimal amounts) | 100,000 |
| Media files | Mixed images, recordings and video |
| Exceptional cases | Conflicting names (case and Unicode normalisation), invalid encodings (invalid UTF-8, NUL), unavailable roots, large files (8,388,608 and 8,388,609 bytes; one over 4 GiB), held changes (a disputed fence, a contested id, conflict markers), BOM, CRLF and lone-CR notes, an empty directory, an executable script, selected `.obsidian/` state and a nested dot path |

The fixture is **generated**: `fixtures/benchmark-vault/generator/` builds it deterministically from a seed, with
synthetic text and with media that is generated or CC0-licensed, so the kit can publish it. Symlinks, special files
and destination collisions are separate negative fixtures, because they are refused, not carried.

**The journey.** The same vault runs through thirteen steps. A step passes only through public interfaces: the
operation catalog ([Application API §2](../engine/application-api-1.md)), module interfaces
([Module SDK §5](../engine/module-sdk-1.md)) and the published store layouts. The runner records every operation id a
step calls; a step that needs a call outside them, or an application-specific exception in the kernel, fails.

| Step | Exercises | Passes when |
|---|---|---|
| 1. Open it in Obsidian without Core | `host:obsidian`, invariant "opening writes nothing" | The vault inventory (excluding `.obsidian/`, host state) is byte-identical before and after; the host version is recorded |
| 2. Validate it with the independent kit | `reference/reader`, `pkf lint`; `files-read`, `records-read`, `types` | The diagnostics equal the expected set for every exceptional case, and there are no others |
| 3. Add application contracts and queries | `contracts`, `query-1`, `views` | Two local schemas implement one contract; a reader that knows only the contract reads both; full and incremental projections agree |
| 4. Operate it through an agent | `records-write` with `operations:level-2`, `convention:agent` | Agent changes arrive as checked edits or proposals with context manifests; no overwrite of a confirmed memory; no silent overwrite anywhere |
| 5. Open its design collection | `representation:asset-record`, `views`, `convention:collection`, `convention:media` | A gallery over 10,000 assets loads without materialising records or reading originals; annotating one materialises exactly one record |
| 6. Deploy a selected skill through Pronto | `host:agent-skills`, `representation:bundle`, the projection pipeline ([Hosts §6](pkf-0.18-hosts.md)) | The deployment record names the bundle digest and approval; an edited installed copy is detected and not overwritten |
| 7. Extract and annotate a research document | Runtime processing, `convention:media`, annotations | An edited transcript survives a re-extraction with another extractor; affected citations report their drift states |
| 8. Move it onto a personal node | `transfer-move` (or `transfer-copy`), `replica-folder` | One active authority after the move; the laptop folder continues as a replica with recorded bases |
| 9. Import it into the database and bucket | `transfer-copy`, `store-database` with `store:postgres-object`, `independent-read` | The destination tree equals the source's; the reference reader reconstructs every inventory from SQL and objects alone |
| 10. Share a selected subset with a collaborator | Sharing closures and roles ([Policy §6](../engine/policy-1.md)), permission cases | The collaborator sees exactly the previewed closure; withheld records are not readable by any route, counts and snippets included |
| 11. Co-edit a document and resolve a delayed outside save | `live-authority`, `live-client`, `replica-folder` | The delayed save becomes a proposal or a proven-base merge; no version is lost; the publication record matches the published bytes |
| 12. Stop the service and independently extract the vault | `independent-read`, `transfer-copy` to a folder by the reference reader | The extracted folder's tree equals the last published revision's; every exclusion is reported |
| 13. Open the recovered folder and rebuild every portable interpretation | `files-read`, `records-read`, `types`, `contracts`, `query-1`, `views` by an implementation other than Core | Records, contract readings, query results and views equal those recorded at step 3 for the same content |

**Measures**, recorded in this order of priority: correctness (the table above), then latency, memory, storage growth,
write amplification, network cost, recovery time and projection freshness. All steps are `staged` until the milestones
that build them ([Core r18 §18](../engine/core-r18.md)).

### 4.13 The M1 round-trip proof

The M1 storage proof is the round-trip test of [Transfer §9](pkf-0.18-transfer.md), which owns its fixture, its steps
and its acceptance criteria. This part fixes how it is packaged and who runs it:

- it is `fixtures/m1-round-trip/` in the kit, with its negative fixtures beside it;
- it runs with **two programs**: the implementation under test, and an independent program that knows only the
  published specification (the reference reader, §3.2). Steps in which "an independent reader reconstructs" or "an
  independent program edits" are run by the second program, never by the IUT;
- it runs against a real temporary folder, SQLite with foreign keys enabled and a real directory object store, and
  before M7 against PostgreSQL and a real S3-compatible service;
- its report records, besides pass or fail, the measures zero unexplained byte differences, zero missing entries, zero
  cross-revision mixtures, zero silently discarded versions and zero divergent decoded rows, and the elapsed time,
  memory, stored bytes, write amplification and object requests.

## 5. The runner protocol

### 5.1 Roles

The **runner** reads cases, provisions sandboxes, drives the IUT, plays the independent actors and compares results.
The **adapter** is a program the implementer writes: it speaks this protocol and calls the implementation through
whatever interface it has (a Rust crate, the C ABI, an HTTP service, a CLI). An adapter MUST NOT decide whether a case
passed; it returns what the implementation returned.

The protocol is **black-box**: the runner never reads the implementation's private state. It observes results, the
bytes in the sandbox and the stores, and what the reference reader reads from them.

### 5.2 Transport

- **Messages** are JSON-RPC 2.0 ([jsonrpc.org/specification](https://www.jsonrpc.org/specification)): requests with
  an `id`, responses, and notifications without an `id`. Batches are not used.
- **Process transport** (default): the runner starts the adapter as a child process with the command line from the
  runner's configuration; messages travel over the adapter's standard input and output, **one JSON object per line**,
  UTF-8, terminated by LF, with no LF inside a message. Standard error is captured into the report as the adapter's
  log.
- **HTTP transport** (for hosted implementations): each message is the body of a `POST` to the adapter's
  `/pkf-runner/1` endpoint; notifications from the adapter (§5.8) are delivered on a server-sent event stream at
  `GET /pkf-runner/1/events`. The runner configuration names the kill and restart commands (§5.8).
- The protocol is **bidirectional**: the runner sends requests; the adapter answers them and sends the notifications
  `fault.hit` and `log`.
- A message is at most 64 MiB. Larger inputs and outputs are files in the sandbox, passed by path.
- Binary values inside JSON are base64 (RFC 4648 §4) in an object `{"base64": "…"}`; text values are JSON strings;
  bytes that must be exact are always passed as files or base64, never as JSON strings.

### 5.3 Methods

| Method | Direction | Purpose |
|---|---|---|
| `initialize` | runner → adapter | Agree the protocol version; learn the implementation, its functions, operations, profiles and hook points (§5.4) |
| `session.open` | runner → adapter | Give the sandbox, the stores and the environment (§5.5) |
| `case.begin`, `case.end` | runner → adapter | Bracket one case; the adapter resets per-case state on `case.begin` |
| `fn.call` | runner → adapter | Call a pure function of a part (§5.6) |
| `vault.open`, `vault.close` | runner → adapter | Open a vault in a store with a principal; returns a handle |
| `op.call` | runner → adapter | Call an operation of the operation catalog on an open vault (§5.6) |
| `env.clock.set`, `env.clock.advance` | runner → adapter | Control the captured instant (§5.7) |
| `env.settle` | runner → adapter | Process every pending observation (watchers, queues) and answer when quiescent or at the deadline (§5.7) |
| `fault.arm`, `fault.release`, `fault.clear` | runner → adapter | Arm, release and clear fault points (§5.8) |
| `fault.hit` | adapter → runner | A fault point was reached (§5.8) |
| `log` | adapter → runner | A log line for the report |
| `shutdown` | runner → adapter | Close cleanly; the adapter answers, then exits on the `exit` notification |
| `exit` | runner → adapter | Notification: terminate |

### 5.4 `initialize`

```json
{"jsonrpc": "2.0", "id": 1, "method": "initialize",
 "params": {"protocol": "pkf-runner/1", "kit": "0.18.0", "restart": false}}
```

```json
{"jsonrpc": "2.0", "id": 1, "result": {
  "protocol": "pkf-runner/1",
  "implementation": {"name": "example-impl", "version": "0.3.1",
                     "artifact": "sha256:5f0c…", "binding": "rust"},
  "functions": ["files.read", "files.hash", "files.navigate", "files.target", "inventory.tree-hash"],
  "operations": ["org.plainkeep.op.read@1", "org.plainkeep.op.preview@1", "org.plainkeep.op.submit@1",
                 "org.plainkeep.op.status@1", "org.plainkeep.op.verify@1"],
  "claims": [{"claim": "files-read"}, {"claim": "files-write", "profiles": ["operations:level-1"]}],
  "stores": ["folder", "sqlite-directory"],
  "hooks": ["storage.publish.before-commit", "storage.publish.after-commit"],
  "clock": true, "ids": "deterministic"
}}
```

`restart: true` tells the adapter that it is being started again after a kill, on the same sandbox and stores, and
that it MUST run its normal start-up and recovery path. `ids` is `deterministic` when the adapter can take a seed for
id minting in test mode, else `opaque` (the runner then uses placeholders, §4.3). The runner runs only the cases whose
claims, profiles, functions, operations, stores and hooks the adapter declares; a case the claim requires but the
adapter cannot run fails as `unsupported`.

### 5.5 Sandboxes and stores

```json
{"jsonrpc": "2.0", "id": 2, "method": "session.open", "params": {
  "sandbox": "/tmp/pkf-run-7f3a/sandbox",
  "stores": [
    {"name": "a", "profile": "folder", "path": "/tmp/pkf-run-7f3a/sandbox/vault"},
    {"name": "b", "profile": "sqlite-directory", "database": "/tmp/pkf-run-7f3a/sandbox/store.sqlite",
     "objects": "/tmp/pkf-run-7f3a/sandbox/objects"}
  ],
  "timezone": "Europe/Budapest", "seed": 4242, "network": false}}
```

- The runner creates the sandbox and every store. The adapter MUST NOT read or write outside the sandbox and the
  provisioned stores; the runner inventories the sandbox before and after each case, and a write it did not expect
  fails the case (this is also how "opening a vault writes nothing" is tested).
- Stores that are services (`postgres-object`: a database and an S3-compatible endpoint) are provisioned by the runner
  from its configuration, fresh per case or per session as the case says, and passed by connection descriptor.
  Credentials for them are test credentials created for the run, never the person's.
- `network: false` means the adapter MUST NOT open network connections other than to provisioned stores. A case that
  needs a provider (a model, an extractor service) declares it and the runner supplies a local stub.

### 5.6 Calling the implementation

**Pure functions.** `fn.call` calls a deterministic function of a part with byte inputs and returns its result in the
shape the owning part defines (for Files, its App. R result shapes). The kit's function registry:

| Function | Owner | Input | Result |
|---|---|---|---|
| `files.read` | [Files](pkf-0.18-files.md) | A file's bytes and path | Header, values, body offsets, diagnostics |
| `files.hash` | Files §7 | Bytes | Raw hash and content hash |
| `files.names` | Files §8 | A list of paths | Collision keys, portability findings |
| `files.navigate`, `files.target` | Files §9 | An inventory and a link occurrence | The link functions' results |
| `files.sections` | Files §11 | Bytes | Sections, anchors, selectors and projections |
| `files.serialise` | Files App. H6 | A template, defaults and values | The bytes of a new note |
| `files.narrow-write` | Files App. H5 | Bytes and an edit | The new bytes, or a diagnostic |
| `inventory.scan`, `inventory.tree-hash` | [Inventory](pkf-0.18-inventory.md) | A folder in the sandbox, or entries | The inventory and its manifests; a tree hash |
| `records.read`, `records.bundle-inventory`, `records.selector-resolve` | [Records](pkf-0.18-records.md) | A vault and a path, id or selector | A record view (Records §2.4); a bundle inventory (Records §6.6); a selector state and the resolved position (Records §8.3) |
| `types.validate`, `types.schema` | [Types](pkf-0.18-types.md) | Type notes and records | Validation diagnostics; the JSON Schema projection |
| `contracts.resolve`, `contracts.read` | [Contracts](pkf-0.18-contracts.md) | Contracts, bindings, records | The resolution; records read through a contract |
| `query.evaluate`, `query.compile` | [Query](pkf-0.18-query.md) | A vault, a query, an instant | Rows, order, totals, diagnostics; compiled text and fidelity |
| `conventions.<name>.check` | [Conventions](pkf-0.18-conventions.md) | A vault and paths | The convention's diagnostics and derived states (drift, seals, memory states) |

The result shapes of the `files.*` functions are in Files App. R. A part may add functions to this registry through the kit; names are `<part>.<function>`, lowercase with `-`.

**Operations.** `op.call` calls an operation of the operation catalog by its namespaced id
([Application API §2](../engine/application-api-1.md)), with the request object that operation defines, on a vault
handle, as a principal:

```json
{"jsonrpc": "2.0", "id": 7, "method": "op.call", "params": {
  "vault": "v1", "principal": "human:runner",
  "operation": "org.plainkeep.op.submit@1",
  "request": {"request_id": "r-0007", "edits": [{"op": "update", "target": {"path": "Notes/Roof.md"},
              "patch": {"status": "active"}, "prior": {"status": "draft"}}]}}}
```

The result is the operation's result unchanged, with the Operations result envelope
([Operations §10](pkf-0.18-operations.md)). Operations a fork adds under its own namespace (§8.5) are called the same
way and tested by the fork's own cases.

### 5.7 The environment

- **Clock.** With `clock: true`, `env.clock.set {"instant": "2026-03-29T00:30:00Z"}` fixes the captured instant every
  later operation uses ([Query §2](pkf-0.18-query.md)), and `env.clock.advance {"seconds": n}` moves it. Timers
  (idle publication, leases, retention) run on this clock. Without clock control, cases that need it are
  `unsupported`.
- **Ids.** With `ids: deterministic`, the adapter mints ids from the session's `seed`; otherwise placeholders apply.
- **Settling.** Watchers, queues and background jobs make an IUT's state depend on time. `env.settle
  {"deadline_ms": 30000}` asks the adapter to process everything pending and answer `{"quiescent": true}`, or
  `{"quiescent": false, "pending": […]}` at the deadline. A case that observes an IUT's reaction to an outside change
  settles first.
- **Principals.** Every `vault.open` and `op.call` names a principal; permission cases provision principals, roles
  and grants through the operations the implementation exposes for them, or through a fixture the adapter loads in
  `session.open`.

### 5.8 Fault injection

An implementation exposes named **fault points** at its durability and coordination boundaries. The owning parts name
the points their state machines have (for example `storage.publish.before-commit`,
`storage.publish.after-commit`, `storage.collect.after-delete`, `transfer.move.after-freeze`, `replica.reconcile.after-base-write`,
`live.admission.after-persist-before-ack`); [Core r18 §17](../engine/core-r18.md) requires a hook at every
durability boundary. An adapter declares in `initialize` the points it supports. Point names are
`<area>.<machine>.<point>`, lowercase with `-`.

```json
{"jsonrpc": "2.0", "id": 9, "method": "fault.arm", "params": {
  "point": "storage.publish.before-commit", "action": "kill", "on_hit": 1, "times": 1}}
```

| Action | What the adapter does when the point is reached |
|---|---|
| `kill` | Sends `fault.hit {"point", "hit"}` and then **blocks**. The runner kills the adapter process from outside (SIGKILL on POSIX, `TerminateProcess` on Windows, the configured kill command for HTTP transport). The kill is never a clean shutdown |
| `pause` | Sends `fault.hit` and blocks until `fault.release {"point"}`. Used to interleave actors deterministically |
| `error` | Makes the operation at that point fail with the injected error (`params.error`: `eio`, `enospc`, `timeout`, `conflict`, `connection-lost`) |
| `delay` | Waits `params.delay_ms`, then continues |
| `power-loss` | Optional, `staged`: drops writes not yet made durable. Only an adapter running on a storage layer that can simulate it declares this |

`on_hit` selects the n-th time the point is reached; `times` how many times the action fires. After a kill the runner
restarts the adapter with `initialize {"restart": true}` and `session.open` with the same sandbox and stores, calls
the implementation's recovery and status operations, and checks the case's invariants (§4.5), using the reference
reader on the stores where the invariant concerns their bytes.

### 5.9 Independent actors

The runner itself plays the actors a black-box test needs besides the IUT:

- the **independent program** of the independence and round-trip tests: it reads and publishes using the reference
  reader and the published procedures only;
- an **outside editor**: it writes, renames and deletes files in a folder store directly, with chosen timings,
  including saves from a stale buffer;
- a **second implementation**: when two adapters are configured, the runner drives both on one store or across a
  transfer.

### 5.10 Errors

Protocol faults are JSON-RPC errors; everything PKF defines (diagnostics, outcomes, refusals) travels inside a
successful result. An operation that the implementation refused is a **result** with outcome `refused`, never a
JSON-RPC error. The adapter uses JSON-RPC's predefined codes for malformed messages and these application codes:

| Code | Name | Meaning |
|---|---|---|
| 1001 | `unsupported` | The function, operation, store or option is not implemented |
| 1002 | `hook-unsupported` | The fault point or action is not available |
| 1003 | `sandbox-violation` | The implementation tried to act outside the sandbox or provisioned stores, and the adapter stopped it |
| 1004 | `adapter-failure` | The adapter failed for a reason not attributable to the implementation; the case is `error`, not `fail` |
| 1005 | `not-quiescent` | `env.settle` reached its deadline with work pending (also reported in the result) |

### 5.11 The report

A run produces `report.json` (schema in `schemas/runner/report-1.schema.json`): the runner version, the kit version
and digest, the adapter's `initialize` result, the session configuration without credentials, the environment
(operating system, architecture, runtime and binding, store backends and versions, host versions, hardware for
performance cases), and for each case its id, status (`pass`, `fail`, `error`, `unsupported`, `limited`,
`disputed`, `skipped-staged`), duration, the seeds used, a short reason and the paths of retained artifacts. The
**report digest** is the SHA-256 of `report.json`'s bytes; a claim record cites it (§6).

### 5.12 An example session

```
→ {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocol":"pkf-runner/1","kit":"0.18.0","restart":false}}
← {"jsonrpc":"2.0","id":1,"result":{"protocol":"pkf-runner/1","implementation":{…},"hooks":["storage.publish.before-commit"],…}}
→ {"jsonrpc":"2.0","id":2,"method":"session.open","params":{"sandbox":"…","stores":[…],"seed":4242,"network":false}}
← {"jsonrpc":"2.0","id":2,"result":{}}
→ {"jsonrpc":"2.0","id":3,"method":"case.begin","params":{"case":"storage/publish/kill-before-commit"}}
← {"jsonrpc":"2.0","id":3,"result":{}}
→ {"jsonrpc":"2.0","id":4,"method":"vault.open","params":{"store":"b","principal":"human:runner"}}
← {"jsonrpc":"2.0","id":4,"result":{"vault":"v1"}}
→ {"jsonrpc":"2.0","id":5,"method":"fault.arm","params":{"point":"storage.publish.before-commit","action":"kill"}}
← {"jsonrpc":"2.0","id":5,"result":{}}
→ {"jsonrpc":"2.0","id":6,"method":"op.call","params":{"vault":"v1","operation":"org.plainkeep.op.submit@1",…}}
← {"jsonrpc":"2.0","method":"fault.hit","params":{"point":"storage.publish.before-commit","hit":1}}
   (the runner kills the adapter; restarts it with restart: true; reopens the session and the vault)
→ {"jsonrpc":"2.0","id":7,"method":"op.call","params":{"vault":"v1","operation":"org.plainkeep.op.status@1",
   "request":{"request_id":"r-0006"}}}
← {"jsonrpc":"2.0","id":7,"result":{"valid":true,"outcome":"…",…}}
   (the runner reads the store with the reference reader: exactly the old revision or exactly the new one)
→ {"jsonrpc":"2.0","id":8,"method":"case.end","params":{"case":"storage/publish/kill-before-commit"}}
```

## 6. Claim records

### 6.1 What a claim record is

A **claim record** is a JSON document that states an implementation's claims at one release and points to the
evidence. An implementation publishes it with every release that makes claims; it MAY submit it to the kit's
`claims/` for the compatibility matrix (§8.7). The runner writes the evidence members; the implementer adds the
rest. A claim record replaces 0.17's YAML claim document.

### 6.2 Members

| Member | Required | Meaning |
|---|---|---|
| `pkf_claim_record` | yes | `1` |
| `suite` | yes | The PKF version claimed (`"0.18"`) |
| `date` | yes | The date of the run, `YYYY-MM-DD` |
| `implementation` | yes | `name`, `version`, `artifact` (the SHA-256 of the released artifact the run tested, `sha256:<hex>`), optional `source` (a URL) and `licence` |
| `kit` | yes | The kit `version` and `digest` the run used |
| `runner` | yes | The runner's `name`, `version` and `protocol` (`pkf-runner/1`) |
| `environment` | yes | `os`, `arch`, `bindings` tested (§4.7), `stores` (profile, backend and its version), `hosts` (name, version, platform), optional `hardware` |
| `claims` | yes | One entry per claim (below) |
| `report` | yes when any claim is `supported` or `experimental` | `digest` of `report.json`, optional `uri` |
| `signature` | no | Reserved; the signature format is an open question |

A claim entry: `claim` (one of §2.2's names), `status` (§2.5), `parts` (the owning part and each prerequisite's part
with the version tested), `profiles`, `limits`, and `cases` (`passed`, `failed`, `limited`, `unsupported`,
`disputed`).

### 6.3 Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:pkf:kit:0.18:schema:claim-record:1",
  "title": "PKF claim record, version 1",
  "type": "object",
  "required": ["pkf_claim_record", "suite", "date", "implementation", "kit", "runner", "environment", "claims"],
  "additionalProperties": false,
  "properties": {
    "pkf_claim_record": {"const": 1},
    "suite": {"type": "string", "pattern": "^0\\.18$"},
    "date": {"type": "string", "format": "date"},
    "implementation": {
      "type": "object",
      "required": ["name", "version", "artifact"],
      "additionalProperties": false,
      "properties": {
        "name": {"type": "string", "minLength": 1, "maxLength": 128},
        "version": {"type": "string", "minLength": 1, "maxLength": 64},
        "artifact": {"$ref": "#/$defs/digest"},
        "source": {"type": "string", "format": "uri"},
        "licence": {"type": "string"}
      }
    },
    "kit": {
      "type": "object", "required": ["version", "digest"], "additionalProperties": false,
      "properties": {"version": {"type": "string", "pattern": "^0\\.18\\.[0-9]+$"}, "digest": {"$ref": "#/$defs/digest"}}
    },
    "runner": {
      "type": "object", "required": ["name", "version", "protocol"], "additionalProperties": false,
      "properties": {"name": {"type": "string"}, "version": {"type": "string"}, "protocol": {"const": "pkf-runner/1"}}
    },
    "environment": {
      "type": "object", "required": ["os", "arch"], "additionalProperties": false,
      "properties": {
        "os": {"type": "string"},
        "arch": {"type": "string"},
        "bindings": {"type": "array", "items": {"enum": ["rust", "c-abi", "python", "javascript", "wasm", "cli", "http", "mcp"]}, "uniqueItems": true},
        "stores": {"type": "array", "items": {
          "type": "object", "required": ["profile"], "additionalProperties": false,
          "properties": {"profile": {"type": "string"}, "backend": {"type": "string"}, "version": {"type": "string"}}}},
        "hosts": {"type": "array", "items": {
          "type": "object", "required": ["name", "version"], "additionalProperties": false,
          "properties": {"name": {"type": "string"}, "version": {"type": "string"}, "platform": {"type": "string"}}}},
        "hardware": {"type": "object", "additionalProperties": false,
          "properties": {"cpu": {"type": "string"}, "cores": {"type": "integer", "minimum": 1},
                         "memory_bytes": {"type": "integer", "minimum": 0}, "storage": {"type": "string"}}}
      }
    },
    "claims": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/claim"}},
    "report": {
      "type": "object", "required": ["digest"], "additionalProperties": false,
      "properties": {"digest": {"$ref": "#/$defs/digest"}, "uri": {"type": "string", "format": "uri"}}
    },
    "signature": {"type": "object"}
  },
  "allOf": [
    {"if": {"properties": {"claims": {"contains": {"properties": {"status": {"enum": ["supported", "experimental"]}}, "required": ["status"]}}}},
     "then": {"required": ["report"]}}
  ],
  "$defs": {
    "digest": {"type": "string", "pattern": "^sha256:[0-9a-f]{64}$"},
    "claimName": {"enum": [
      "files-read", "files-write", "records-read", "records-write", "types", "contracts", "query-1", "views",
      "store-folder", "store-database", "transfer-copy", "transfer-move", "independent-read",
      "independent-publish", "replica-folder", "replica-history", "live-client", "live-authority",
      "backup-vault", "recovery-service"]},
    "partName": {"enum": [
      "files", "records", "types", "contracts", "query", "operations", "inventory", "storage", "transfer",
      "store-sql", "replication", "collaboration", "hosts", "conventions", "conformance"]},
    "profile": {"type": "string",
      "pattern": "^(host|convention|pack|representation|store|target|operations|binding|carrier|archive|offline|read-mode):[a-z0-9][a-z0-9._-]*(@[A-Za-z0-9.+-]+)?$"},
    "limit": {
      "type": "object", "required": ["id", "value"], "additionalProperties": false,
      "properties": {
        "id": {"type": "string", "pattern": "^[a-z0-9]+([_-][a-z0-9]+)*$", "maxLength": 48},
        "value": {"type": ["string", "number", "boolean"]},
        "note": {"type": "string"}
      }
    },
    "counts": {
      "type": "object", "required": ["passed", "failed"], "additionalProperties": false,
      "properties": {
        "passed": {"type": "integer", "minimum": 0}, "failed": {"type": "integer", "minimum": 0},
        "limited": {"type": "integer", "minimum": 0}, "unsupported": {"type": "integer", "minimum": 0},
        "disputed": {"type": "integer", "minimum": 0}
      }
    },
    "claim": {
      "type": "object",
      "required": ["claim", "status", "parts"],
      "additionalProperties": false,
      "properties": {
        "claim": {"$ref": "#/$defs/claimName"},
        "status": {"enum": ["supported", "experimental", "intent"]},
        "parts": {"type": "array", "minItems": 1, "items": {
          "type": "object", "required": ["part", "version"], "additionalProperties": false,
          "properties": {"part": {"$ref": "#/$defs/partName"}, "version": {"type": "string", "pattern": "^0\\.[0-9]+$"}}}},
        "profiles": {"type": "array", "items": {"$ref": "#/$defs/profile"}, "uniqueItems": true},
        "limits": {"type": "array", "items": {"$ref": "#/$defs/limit"}},
        "cases": {"$ref": "#/$defs/counts"}
      },
      "allOf": [
        {"if": {"properties": {"status": {"const": "supported"}}},
         "then": {"required": ["cases"],
                  "properties": {"cases": {"properties": {"failed": {"const": 0}, "unsupported": {"const": 0}}}}}},
        {"if": {"properties": {"status": {"const": "experimental"}}},
         "then": {"required": ["cases"]}}
      ]
    }
  }
}
```

The schema checks form. The kit's verifier (`reference/reader`) also checks what a schema cannot: that each claim's
prerequisites (§2.2) are claimed with a status at least as strong; that each profile's kind is one the claim's row
lists and that experimental profiles appear only on experimental claims (§2.3); that `parts` names the claim's owner;
and, given the report, that the report's digest matches, that its case counts equal the record's, and that every
required case of a `supported` claim is in it.

### 6.4 Example

```json
{
  "pkf_claim_record": 1,
  "suite": "0.18",
  "date": "2026-12-13",
  "implementation": {"name": "pkf-ref", "version": "0.18.0",
                     "artifact": "sha256:0b7e2c4a1d9f8e3b6a5c4d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b7c6d5e4f3a"},
  "kit": {"version": "0.18.0", "digest": "sha256:9a1f0c2e4b6d8f0a1c3e5b7d9f1a3c5e7b9d1f3a5c7e9b1d3f5a7c9e1b3d5f7a"},
  "runner": {"name": "pkf-run", "version": "0.18.0", "protocol": "pkf-runner/1"},
  "environment": {"os": "linux", "arch": "x86_64", "bindings": ["python", "cli"],
                  "stores": [{"profile": "folder", "backend": "ext4"}],
                  "hosts": [{"name": "git", "version": "2.49.0", "platform": "linux"}]},
  "claims": [
    {"claim": "files-read", "status": "supported",
     "parts": [{"part": "files", "version": "0.18"}],
     "cases": {"passed": 412, "failed": 0, "limited": 3},
     "limits": [{"id": "canvas-reader", "value": false, "note": "no JSON Canvas reader"}]},
    {"claim": "files-write", "status": "supported",
     "parts": [{"part": "files", "version": "0.18"}, {"part": "operations", "version": "0.18"}],
     "profiles": ["operations:level-1", "host:git@2.49.0"],
     "cases": {"passed": 236, "failed": 0}},
    {"claim": "store-folder", "status": "supported",
     "parts": [{"part": "inventory", "version": "0.18"}],
     "profiles": ["store:folder@1"],
     "cases": {"passed": 88, "failed": 0}},
    {"claim": "records-read", "status": "experimental",
     "parts": [{"part": "records", "version": "0.18"}, {"part": "files", "version": "0.18"}],
     "profiles": ["representation:document", "convention:knowledge@0.18"],
     "cases": {"passed": 120, "failed": 4}},
    {"claim": "query-1", "status": "intent", "parts": [{"part": "query", "version": "0.18"}]}
  ],
  "report": {"digest": "sha256:3c1d5e7f9a0b2c4d6e8f0a1b3c5d7e9f1a2b4c6d8e0f2a3b5c7d9e1f3a4b6c8d"}
}
```

### 6.5 Rules

- A claim record is about one artifact: a rebuilt or patched artifact needs a new run and a new record.
- A claim's status is never stronger than the evidence (§2.5). A record that shows a claim as `supported` without a
  report, or with a report that does not support it, is `claim-evidence-missing`; the compatibility matrix shows the
  claim as `intent`.
- A record that fails the schema or the verifier's checks is `claim-record-invalid` and is not listed.
- Where a claim is shown to people (a website, a store listing, a README), `experimental` and `intent` MUST be shown
  with it.

### 6.6 From 0.17 claims

| 0.17 claim | 0.18 |
|---|---|
| `files-read`, `files-write` | Unchanged names; `files-write` now includes Operations level 1 |
| `checked-write` level 1 | `files-write` (single file); `records-write` with `operations:level-1` |
| `checked-write` level 2 | `records-write` with `operations:level-2` |
| `live-session` | `live-authority`; editors and agents that join claim `live-client` |
| `types` | `types` |
| `query-1` | `query-1`; saved views are the new `views` |
| `store-folder` | `store-folder` |
| `store-database` | `store-database`, with `independent-read` and `independent-publish` split out |
| `transfer` | `transfer-copy`; `transfer-move` separately |
| `knowledge`, `action`, `media` | Profiles `convention:<name>@0.18` |
| `obsidian`, `git`, `markdown`, `tolaria`, `mdbase` | Profiles `host:<name>@<version>` |
| `replication` (carrier mode) | `replica-folder` with `carrier:` profiles |
| `live-replication` (experimental) | Retired with cross-member live-document replication |

New in 0.18 with no 0.17 counterpart: `records-read`, `records-write`, `contracts`, `views`, `independent-read`,
`independent-publish`, `replica-history`, `live-client`, `backup-vault`, `recovery-service`.

## 7. Diagnostics registry

### 7.1 What a diagnostic is

A **diagnostic** is a finding about a vault, a request or an artifact, reported with a stable code. Every diagnostic
has one code, one owning part, a severity, an effect, a meaning, and optionally a `details` schema. Each part lists
the codes it owns in its claims-and-diagnostics section; the kit's `diagnostics/registry.json` is the generated union.

### 7.2 Rules

- **One owner per code.** A code is defined by exactly one part. Other parts refer to it and never redefine it. When
  a rule moves to another part, its code moves with it and the registry records `moved_from`.
- **Naming.** Kebab-case, ASCII lowercase letters and digits separated by single `-`, 3 to 40 characters, noun first
  (`seal-broken`, `memory-conflict`, `citation-drift`), never a sentence. A code names the finding, not the reaction
  (`index-stale`, not `rebuild-needed`).
- **Never reused.** A retired code keeps its registry entry with `retired_in` and, where one exists, `replaced_by`. A
  new meaning always gets a new code. Codes retired before 0.18 (managed replication's, live-document replication's)
  stay retired.
- **Extension codes** are namespaced: `<namespace>/<code>` (`io.pronto/projection-collision`), with the namespace of
  §8.1 and the code naming above. Unprefixed codes are reserved for PKF parts.
- **Severity** says how wrong the finding is:
  - `error`: the vault, request or artifact breaks a rule so that the affected item cannot be interpreted or written
    as intended;
  - `warning`: something is wrong or risky, and the item is still usable;
  - `info`: a fact worth showing that is not wrong.
- **Effect** says what happens, independently of severity:
  - `hold`: the dependent structured writes or actions wait for a person; the operation's outcome is `held`
    ([Operations §5](pkf-0.18-operations.md));
  - `refuse`: the affected request is rejected; the outcome is `refused`;
  - `report`: shown; nothing else changes.
- **Reading is never refused.** A diagnostic never stops a reader from reading the file as it is.
- **Details.** A code's `details` members are part of its definition; adding a member is compatible, removing or
  changing one is a new code.

### 7.3 The registry file

`diagnostics/registry.json` is generated from the parts' tables when the kit is built. Two parts defining one code,
or a code that breaks §7.2's naming, fails the build.

| Member of an entry | Meaning |
|---|---|
| `code` | The code |
| `owner` | The owning part (`files`, `records`, … `conformance`) or an extension namespace |
| `section` | The section of the owner that defines it |
| `severity`, `effect` | As above |
| `meaning` | One sentence |
| `details` | A JSON Schema for `details`, or absent |
| `introduced` | The suite version that introduced it |
| `moved_from` | The previous owner, when it moved |
| `retired_in`, `replaced_by` | When retired |

### 7.4 The registry

Generated from the parts' diagnostic tables on 13 December 2026: **395 codes, each with exactly one owner**; every name
matches §7.2. The kit's `diagnostics/registry.json` is built from the same tables (§7.3). Severity, effect, details and
meaning are the owning section's; this table only says who owns what.

| Part | Codes | Owned codes |
|---|---|---|
| [Files §14.3](pkf-0.18-files.md) | 37 | `ambiguous-heading`, `became-ambiguous`, `broken-anchor`, `broken-heading`, `duplicate-key`, `feature-unknown`, `feature-unsupported`, `fence-disputed`, `glob-ignored-reserved`, `glob-invalid`, `header-after-bom`, `header-in-body`, `header-lone-cr`, `id-path-mismatch`, `invalid-header`, `invalid-utf8`, `json-file-invalid`, `key-not-text`, `list-style-changed`, `manifest-unrecognized`, `manifest-value-invalid`, `name-collision`, `name-unportable`, `no-verified-spelling`, `number-not-portable`, `other-volume-not-followed`, `path-long`, `retargeted`, `root-invalid`, `root-reference-invalid`, `root-unbound`, `root-undeclared`, `same-name`, `spelling-differs`, `suite-unsupported`, `symlink-not-followed`, `unsupported-value` |
| [Records §12.3](pkf-0.18-records.md) | 39 | `annotation-invalid`, `asset-record-duplicate`, `asset-record-file-invalid`, `asset-record-file-missing`, `bad-external-id`, `bad-vault-id`, `bundle-catalog-duplicate`, `bundle-competing`, `bundle-forbidden`, `bundle-foreign-entry`, `bundle-incomplete`, `bundle-member-id`, `bundle-nested`, `bundle-pending`, `bundle-read-only`, `bundle-resource-undeclared`, `bundle-symlink`, `bundle-unrepresentable`, `claim-required`, `collection-duplicate`, `dataset-key-duplicate`, `dataset-row-unkeyed`, `dataset-schema-invalid`, `dataset-shard-oversize`, `dataset-value-invalid`, `dataset-version-mismatch`, `external-id-overlap`, `external-id-tombstoned`, `external-id-unscoped`, `id-contested`, `id-malformed`, `identity-file-invalid`, `item-type`, `provenance-invalid`, `representation-mismatch`, `representation-read-only`, `representation-unknown`, `representation-unsupported`, `selector-invalid` |
| [Types §10.2](pkf-0.18-types.md) | 34 | `append-only-changed`, `datatype-mismatch`, `default-duplicate`, `default-undeclared`, `enum-value`, `inverse-conflict`, `inverse-held`, `inverse-shadowed`, `inverse-undeclared`, `kind-value`, `link-type`, `migration-step-inapplicable`, `near-duplicate`, `neighbour-absent`, `property-kind-scope`, `relation-unresolved`, `required-missing`, `reserved-default`, `reserved-key`, `set-duplicate`, `set-value`, `status-value`, `template-date-in-journal`, `type-absent`, `type-held`, `type-invalid`, `type-key-reserved`, `type-snapshot-invalid`, `type-version-ahead`, `type-version-behind`, `type-version-unavailable`, `type-version-unchanged`, `type-version-value`, `vocabulary-conflict` |
| [Contracts §10.2](pkf-0.18-contracts.md) | 42 | `binding-duplicate`, `binding-field-incompatible`, `binding-field-read-only`, `binding-invalid`, `binding-required-unmapped`, `binding-type-version`, `binding-unlisted`, `binding-unlocked`, `contract-binding-required`, `contract-conflict`, `contract-field-read-only`, `contract-field-unavailable`, `contract-field-unknown`, `contract-filter-unsupported`, `contract-invalid`, `contract-mdbase-digest-mismatch`, `contract-modified`, `contract-not-found`, `contract-record-invalid`, `contract-type-unsupported`, `contract-unlocked`, `contract-value-unmapped`, `contract-version-mismatch`, `contracts-without-types`, `migration-invalid`, `migration-no-rollback`, `migration-partial`, `migration-precondition-failed`, `migration-rollback-conflict`, `pack-baseline-missing`, `pack-conflict`, `pack-dependency-cycle`, `pack-dependency-missing`, `pack-downgrade`, `pack-in-use`, `pack-invalid`, `pack-lock-invalid`, `pack-lock-mismatch`, `pack-lock-stale`, `pack-preview-stale`, `pack-unlocked`, `vocabulary-rename` |
| [Query §9.4](pkf-0.18-query.md) | 17 | `query-compile-approximate`, `query-compile-unsupported`, `query-cursor-expired`, `query-cursor-mismatch`, `query-effective-in-effect`, `query-floating-time`, `query-invalid`, `query-kind-mismatch`, `query-level-unsupported`, `query-limit`, `query-read-mode-unsupported`, `query-snapshot-unavailable`, `query-target-missing`, `query-timezone-invalid`, `view-compile-approximate`, `view-invalid`, `view-presentation-fallback` |
| [Operations §10.3](pkf-0.18-operations.md) | 72 | `acceptance-mismatch`, `acceptance-required`, `activation-required`, `agent-mode-denied`, `agent-mode-review`, `applier-conflict`, `applier-lost`, `approval-stale`, `authority-revoked`, `batch-aborted`, `batch-duplicate-path`, `batch-invalid-dependency`, `body-range-invalid`, `boundary-disputed`, `cancel-too-late`, `deadline-expired`, `dependency-failed`, `dependency-pending`, `destination-occupied`, `durability-written-only`, `edit-overlap`, `effect-denied`, `effect-in-progress`, `effect-unknown`, `header-read-only`, `hunk-unsupported`, `id-held`, `id-in-use`, `idempotency-conflict`, `input-changed`, `level-unsupported`, `link-updates-off`, `not-permitted`, `operation-unknown`, `overwritten-after-apply`, `owner-registered`, `owner-required`, `owner-unknown`, `path-unsafe`, `payload-missing`, `precondition-failed`, `predicate-failed`, `preview-stale`, `proposal-expired`, `proposal-invalid`, `proposal-rejected`, `proposal-unknown`, `proposal-withdrawn`, `publication-busy`, `rebase-exhausted`, `recovery-evidence`, `references-left`, `references-would-break`, `relation-broken`, `replayed`, `request-cancelled`, `request-invalid`, `request-unknown`, `review-required`, `section-ambiguous`, `section-not-found`, `self-precondition-failed`, `snapshot-moved`, `snapshot-unknown`, `target-ambiguous`, `target-changed`, `target-choice`, `target-missing`, `target-unavailable`, `term-stale`, `value-not-writable`, `withheld` |
| [Inventory §7.2](pkf-0.18-inventory.md) | 16 | `destination-collision`, `entry-other-volume`, `entry-special`, `entry-symlink`, `entry-too-large`, `entry-unavailable`, `external-unavailable`, `hardlink-split`, `host-state-excluded`, `host-state-held`, `host-state-sensitive`, `lfs-pointer`, `manifest-invalid`, `metadata-dropped`, `modes-unverifiable`, `path-unrepresentable` |
| [Storage §11.2](pkf-0.18-storage.md) | 20 | `collection-not-quiescent`, `content-corrupt`, `content-missing`, `decode-partial`, `decode-stale`, `decoded-row-mismatch`, `deletion-pending`, `descriptor-mismatch`, `head-fenced`, `head-stale`, `index-diverged`, `index-stale`, `inventory-diverged`, `limit-exceeded`, `location-unexpected`, `manifest-missing`, `object-corrupt`, `object-missing`, `revision-unavailable`, `store-unsupported` |
| [Store-SQL §3.4](pkf-0.18-store-sql.md) | 2 | `collation-not-c`, `schema-mismatch` |
| [Transfer §10.2](pkf-0.18-transfer.md) | 20 | `attribution-observed`, `cancel-unproven`, `capture-drift`, `destination-not-fresh`, `edited-after-move`, `generation-retired`, `history-carried-forward`, `history-consent-missing`, `history-document-omitted`, `history-incomplete`, `history-never-held`, `move-uncertain`, `recovery-unsettled`, `snapshot-incomplete`, `snapshot-invalid`, `source-busy`, `source-changed`, `transfer-conflict`, `transfer-incomplete`, `tree-mismatch` |
| [Replication §9.3](pkf-0.18-replication.md) | 21 | `absence-observed`, `beyond-frontier`, `carrier-conflict-copy`, `delete-edit-conflict`, `delivery-unverified`, `file-reappeared`, `merge-conflict`, `merge-invalid`, `merged-three-way`, `outcome-unauthorised`, `outside-edit-unbased`, `reconcile-forced`, `rename-conflict`, `rename-suggested`, `replica-bootstrap`, `replica-overlap`, `replica-unknown`, `replication-fork`, `segment-invalid`, `state-restored`, `versions-kept` |
| [Collaboration §13.3](pkf-0.18-collaboration.md) | 17 | `branch-moved`, `branch-unknown`, `header-merge-invalid`, `live-bind-unsupported`, `live-change-rejected`, `live-document-unavailable`, `live-draining`, `live-edit-branched`, `live-generation-retired`, `live-ineligible`, `live-plan-refused`, `live-retired`, `merge-coarse`, `merge-overlap`, `outside-edit-merged`, `publication-held`, `session-unavailable` |
| [Conventions §1.6](pkf-0.18-conventions.md) | 30 | `canvas-unreadable`, `capture-duplicate`, `citation-drift`, `citation-malformed`, `claim-too-long`, `correction-conflict`, `derived-edited`, `derived-provenance-missing`, `evaluation-result-malformed`, `evidence-changed-since-review`, `file-digest-mismatch`, `file-policy-invalid`, `freshness-due`, `highlight-malformed`, `hub-orphan`, `instruction-demoted`, `membership-duplicated`, `memory-conflict`, `memory-expired`, `memory-overwrite-refused`, `memory-scope-invalid`, `owners-missing`, `period-name`, `privilege-requested`, `promoted-value-differs`, `purge-incomplete`, `rating-invalid`, `recurrence-owner-unclear`, `seal-broken`, `workflow-schedule-invalid` |
| [Hosts §1.4](pkf-0.18-hosts.md) | 24 | `base-link-stale`, `conflict-markers`, `git-bytes-converted`, `git-change`, `git-empty-dir`, `git-submodule`, `host-unmeasured`, `link-by-name-only`, `mdbase-id-field-off`, `mdbase-mirror-edited`, `mdbase-nested-root`, `mdbase-root-occupied`, `mdbase-unmapped`, `skill-dependency-unresolved`, `skill-field-invalid`, `skill-install-divergent`, `skill-install-stale`, `skill-install-unrecognised`, `skill-install-unverified`, `skill-invalid`, `skill-key-foreign`, `skill-name-collision`, `skill-projection-incomplete`, `skill-target-unsupported` |
| [Conformance §7.5](pkf-0.18-conformance.md) | 4 | `claim-evidence-missing`, `claim-record-invalid`, `namespace-invalid`, `namespace-reserved` |

**Engine codes.** The engine companions register 52 codes under the `org.plainkeep` extension namespace. They are
plainkeep's, not PKF's: another implementation need not use them, and none of them changes what a vault means.

| Companion | Codes | Owned codes |
|---|---|---|
| [Module SDK 1](../engine/module-sdk-1.md) | 13 | `module-api-incompatible`, `module-artifact-unverified`, `module-budget-exceeded`, `module-capability-ambiguous`, `module-capability-cycle`, `module-capability-unresolved`, `module-events-dropped`, `module-grant-stale`, `module-inactive`, `module-manifest-invalid`, `module-request-conflict`, `module-state-misclassified`, `module-trapped` |
| [Runtime 1](../engine/runtime-1.md) | 12 | `budget-exhausted`, `budget-reservation-failed`, `correction-preserved`, `cost-unreconciled`, `derivation-reused`, `effect-intent-changed`, `effect-retry-unsafe`, `job-cancelled`, `job-lease-lost`, `provider-unavailable`, `recipe-invalid`, `recipe-step-unbound` |
| [Application API 1](../engine/application-api-1.md) | 6 | `context-budget-truncated`, `operation-namespace-reserved`, `operation-registration-invalid`, `operation-surface-unsupported`, `operation-version-unsupported`, `record-ref-not-durable` |
| [Policy 1](../engine/policy-1.md) | 13 | `content-inert`, `egress-provenance-unknown`, `egress-withheld`, `execute-not-authorised`, `external-mutation-draft`, `field-projection-required`, `history-not-authorised`, `install-approval-stale`, `install-not-authorised`, `object-access-denied`, `principal-unbound`, `share-closure-changed`, `share-member-pending` |
| [Storage adapters 1](../engine/storage-adapters-1.md) | 4 | `adapter-guarantee-missing`, `adapter-unqualified`, `holder-evidence-incomplete`, `volume-weak` |
| [Live 1](../engine/live-1.md) | 0 | — |
| [Replica 1](../engine/replica-1.md) | 2 | `inventory-unstable`, `route-stale` |
| [Deployments 1](../engine/deployments-1.md) | 2 | `migration-interrupted`, `topology-unqualified` |

### 7.5 Codes this part owns

| Code | Severity | Effect | Meaning |
|---|---|---|---|
| `claim-record-invalid` | error | refuse | A claim record fails the schema of §6.3 or the verifier's checks; it is not listed in the compatibility matrix |
| `claim-evidence-missing` | warning | report | A claim is shown as `supported` or `experimental` without a report, or with a report that does not support it; it is treated as `intent` (§6.5) |
| `namespace-reserved` | error | refuse | An extension uses a reserved namespace or a core id it does not own (§8.1); its contract, module, operation or pack is not installed |
| `namespace-invalid` | warning | report | A namespaced id does not follow §8.1's grammar; it is treated as a local development id and is not distributed |

## 8. Proposals, namespaces and contribution

### 8.1 Namespaces

Contracts, packs, modules, operations, recipes, compilers and extension diagnostics are named by **namespaced ids**:

```
nsid       = namespace 1*( "." segment ) [ "@" version ]
namespace  = label "." label *( "." label )     ; a reversed DNS name the publisher controls
label      = LCALPHA *( LCALPHA / DIGIT / "-" )
segment    = LCALPHA *( LCALPHA / DIGIT / "-" / "_" )
version    = major / semver                   ; operations: "@1"; contracts, packs, modules: "@1.0.0"
local-id   = "local." segment *( "." segment ) [ "@" version ]
```

Examples: `org.plainkeep.contract.asset`, `org.plainkeep.op.read@1`, `io.pronto.contract.skill`,
`io.pronto.operation.project`, `com.example.gallery.palette`.

- **Reserved.** The namespaces `org.plainkeep` and `org.pkf`, and every unprefixed name a PKF part defines (claim
  names, profile kinds, representation names, effect classes, read modes, roles, diagnostic codes), are reserved for
  PKF and Core. An extension that uses one is `namespace-reserved`.
- **Local development** ids start with `local.`: they need no registry and are never distributed; a package that
  carries one is refused by registries and installs only where the person allows local ids.
- **Ownership.** A namespace belongs to whoever controls the DNS name. Registries ([Module SDK §8](../engine/module-sdk-1.md))
  check ownership when they publish; installing from a local directory does not.
- **Portable keys.** A third-party key added to records is either declared by a type the vault installed (the type,
  once installed, is the vault's own, [Contracts §7](pkf-0.18-contracts.md)) or reached through a binding's explicit
  local mapping ([Contracts §3](pkf-0.18-contracts.md)). A module that writes a key outside both MUST name it with its
  namespace (`io.pronto.deployed`). Unknown keys and unknown extensions keep their bytes ([Files §13](pkf-0.18-files.md)).
- An id malformed under the grammar is `namespace-invalid` and treated as local.

### 8.2 Fence the smallest safe scope

Every extension declares, in its proposal and in its machine-readable manifest, what an implementation that does not
support it must fence. [Files §13](pkf-0.18-files.md) applies the fence; this table is the classification every
extension uses:

| The unsupported thing | Scope fenced | What still works |
|---|---|---|
| A presentation hint (a view's layout, a display key) | Nothing: it is ignored | Everything |
| A contract | Writes through that contract | Reading; writes through the local type; other contracts |
| A representation | Semantic edits of the records in that representation | Reading their bytes; every other record |
| A convention | Structured writes to the records it applies to ([Conventions §1](pkf-0.18-conventions.md)) | Everything else, and person-driven edits of those records |
| An invariant whose scope the implementation cannot determine | The vault, for structured writes | Reading; export |

A gallery extension never makes an unrelated journal impossible to edit. An extension whose author cannot state a
narrower scope than the vault is held to the last row and SHOULD be redesigned.

### 8.3 The proposal process

Any change to PKF (a new part, a new rule, a representation, a convention, a profile kind, a foundational format) and
any extension that asks to become a standard goes through one public process. Proposals live in the kit's
`proposals/`, numbered (`0042-writable-bundles.md`), with their discussion linked.

| Stage | Entry | Exit evidence |
|---|---|---|
| 1. Problem | A user story and why existing primitives do not serve it | Agreement that the problem is real and in scope |
| 2. Proposal | A design, written as the text the owning part would contain | Answers to every question below |
| 3. Alternatives | At least one competing approach, including "use existing primitives" | A reasoned choice |
| 4. Compatibility and failure analysis | What existing vaults, implementations and claims it affects; its behaviour under concurrency, partial availability and interrupted upgrades | No silent reinterpretation of existing content |
| 5. Fixtures | Cases (§4) for the proposed rules, positive and negative | Cases in `staged` form in the kit |
| 6. Experimental implementation | An implementation behind an experimental profile or claim status | The cases pass on it; status `experimental` |
| 7. Demonstrated interoperability | A second independent implementation (for a foundational format, §8.4) or two independent consumers (for an ordinary extension) | The cases pass on both |
| 8. Stable | Folded into the owning part in a suite version | Cases normative |

Each proposal answers:

1. Why the existing primitives ([Records §2](pkf-0.18-records.md)) are insufficient.
2. What is stored, in which bytes and where.
3. How another implementation reads and writes it.
4. What survives take-out, and what a vault looks like after it.
5. What happens when its module is removed: what remains useful, what becomes inert.
6. What happens under concurrency, partial availability and interrupted upgrades.
7. Which permissions, effects and grants it needs ([Operations §9](pkf-0.18-operations.md)).
8. How the owner undoes it or leaves it.

A proposal's status is one of `draft`, `proposed`, `experimental`, `interoperable`, `stable`, `withdrawn`, `rejected`
or `superseded`. A decision at each stage is recorded in the proposal with its date and the reasoning.

### 8.4 Independent implementations

An implementation is **independent** of another when it shares no code beyond language standard libraries and
general-purpose dependencies (a YAML parser, an SQLite driver), and was written from the published text and cases. A
**clean-room reader** is an independent implementation of reading only, written by people who did not read the first
implementation's source. Before 1.0, every foundational format (§2.7) needs one of them passing the same normative
cases before any claim on it is `supported`; ordinary extensions mature through two independent consumers.

### 8.5 Forks and upstreaming

A fork of Core may add API surface. It registers its operations under its own namespace (`io.pronto.skill.project@1`)
through an approved module or trusted extension ([Application API §6](../engine/application-api-1.md)), and keeps an
original operation id only for an operation that is semantically compatible with the original: same request, same
result, same effects, same outcomes. The path from a fork's addition to the standard:

| Step | Evidence |
|---|---|
| 1. Publish the contract and fixtures | The operation's or contract's schema and cases, under the fork's namespace, in a public repository |
| 2. Implement outside the kernel | A module or service using only public Core interfaces |
| 3. Two independent consumers | Two applications or modules, not by the same authors, that use it |
| 4. Propose standardisation | A proposal (§8.3) entering at stage 2 with stages 5–7's evidence |
| 5. Promote into the kernel | Only if correctness needs privileged coordination (publication, authority, recovery); otherwise it stays a standard module or contract |

Promotion keeps the fork's namespaced id as an alias for at least one minor suite version.

### 8.6 How outsiders contribute

The kit publishes, under the licences of §3.5:

- the specification and its cases;
- a small reference reader and verifier (`reference/reader`);
- a stable module SDK ([Module SDK §9](../engine/module-sdk-1.md));
- the public proposal process (§8.3) and its issue tracker;
- worked examples of an application, a connector and a custom view (`examples/`), each with its claim record;
- the compatibility matrix (§8.7);
- this documented path to fork, experiment and upstream (§8.5).

A contribution of a case, a host record, a malformed input or a performance baseline needs no proposal: it is reviewed
by the owner of the area and lands in the next kit patch as `staged` until it has run. A change to a rule needs a
proposal.

### 8.7 The compatibility matrix

`claims/matrix.json` (and its rendered page) is generated from the valid claim records in `claims/`: one row per
implementation and version, one column per claim, and in each cell the status, the profiles, the limits, the kit
version and the report digest. It is never edited by hand. A cell whose kit version is from an earlier suite is shown
as stale; a record that becomes invalid (§6.5) is removed. The matrix states only what claim records state.

### 8.8 Versions

PKF, the Core API, module and contract versions and store-profile versions are four separate version systems
([Suite §7](pkf-0.18.md)). Changing an embedding provider or adding a gallery changes no PKF version, and an SDK
release never changes how an unmodified vault is read. This part adds only the kit's own format versions (§3.3).

## 9. Changes from 0.17

This part is new. It takes over claims and the claim document from [Suite 0.17 §3.2](pkf-0.17.md), the diagnostics
rule from Suite 0.17 §3.3 and the kit from Suite 0.17 §4.

### Changed

- The claim set is replaced by twenty claims, each owned by one part; host profiles and conventions become profiles of
  claims; Operations' levels are required by `files-write` and `records-write` (R167, R240).
- Claims are grouped under four promises that can be kept separately (R165).
- The YAML claim document becomes a JSON claim record with a schema, artifact and report digests, environment,
  profiles and structured limits (R239).
- The kit's layout gains schemas, per-area vectors, fixtures, a reference reader, claims, packs and examples (R239).
- The diagnostics registry's rules are stated here; its table is generated (R240).

### New

- Profiles and their grammar; structured limits; the statuses `supported`, `experimental` and `intent` (R167).
- The case format, the kinds of evidence and the comparison rules (R239).
- The heterogeneous benchmark vault and its thirteen-step journey; the packaging of the M1 round-trip proof (R242).
- The black-box runner protocol `pkf-runner/1`: JSON-RPC 2.0 over standard I/O or HTTP, sandboxes, function and
  operation calls, clock and settling control, fault points and external kills (R214, R239).
- The rule that foundational formats need a second independent implementation before 1.0 (R238).
- Namespaces, the smallest-scope fence classification, the proposal process, the fork and upstream path, the
  contribution path and the compatibility matrix (R216, R236, R237, R238, R239).
- Codes `claim-record-invalid`, `claim-evidence-missing`, `namespace-reserved`, `namespace-invalid`.

### Removed

- The claims `checked-write`, `live-session`, `transfer`, `replication`, `live-replication`, `knowledge`, `action`,
  `media`, `evidence`, `obsidian`, `git`, `markdown`, `tolaria` and `mdbase` as claims (R167, R234).
- The YAML claim document `pkf_claim: 1` (R239).
- Describing an implementation as "PKF compatible" without a claim set (R167).
