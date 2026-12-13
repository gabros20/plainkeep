---
doc: pkf-0.16
title: "PKF 0.16 · Plainkeep Format specification"
kind: spec
status: superseded
superseded_by: pkf-0.17
supersedes: pkf-0.15
date: 2026-12-10
---
# PKF 0.16 · Plainkeep Format specification

**Status:** superseded by [PKF 0.17](pkf-0.17.md) · **Date:** 10 Dec 2026 · **Supersedes:** [PKF 0.15](pkf-0.15.md)

**See also:** [PKF Essentials 0.16](pkf-essentials-0.16.md) · [Core r16](../engine/core-r16.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Page 34 · Review](../pages/34-advisor-review.md)

PKF is a way to keep knowledge, documents and work records as ordinary Markdown files with YAML properties, in a
folder that Obsidian, any Markdown editor, a Git host and an agent can all use, and that plainkeep can carry from a
laptop to a hosted service and back without losing a byte that matters.

This document is the **suite**: what PKF promises, the levels at which people adopt it, the parts it is made of,
how an implementation claims conformance, and what changed from 0.15. The rules themselves are in the parts. A
person or agent adopting PKF starts with [PKF Essentials](pkf-essentials-0.16.md), the one-page form. MUST, SHOULD
and MAY follow RFC 2119.

## 1. What PKF is

**One vault, many ways to run it.** The same vault can be a folder on a laptop, a Git repository an organisation
shares, a vault an always-on node serves to a phone, or records in a database and files in a bucket behind a web
app. PKF defines the vault so that all of these are the same vault.

The rules every part keeps:

1. **Opening a vault writes nothing.** A folder that Obsidian opens is already a valid PKF vault.
2. **Plain files are the source of truth.** Indexes, databases and caches can be rebuilt from the files (or, in the
   objects form, from the stored bytes).
3. **Folders never decide meaning.** A type is a property a note carries; moving a file never changes what it is.
4. **Features act only after activation and a preview.** Nothing renames, retypes or rewrites behind a person.
5. **Refuse rather than guess.** An ambiguous link, a disputed header or a contested id stops a write; it is never
   resolved by a silent choice.
6. **Moving is lossless.** A vault moves between any two adoption levels, in both directions, keeping every byte
   that matters (Storage).
7. **Privacy is policy, not format.** Who may read or change what is decided by the engine or the service that
   runs the vault, never by a key in a note.
8. **Host behaviour is measured.** What Obsidian, Git or another tool does is recorded from tests in a host
   profile, and the format does not assume it.

**What belongs in the format.** Data, its meaning, and the deterministic functions every implementation must
compute identically: the header value model, the three hashes, ids, portable names and collisions, both link
functions, sections, projections, validation, the operation outcomes and the storage encodings. Each is specified
by rules and by normative test vectors (§4). Anything that depends on time, state or policy (scheduling, indexing,
ranking, permissions, retention, transport) belongs to the engine ([Core r16](../engine/core-r16.md)) or to the
service that runs a vault.

## 2. Adoption levels

| Level | Name | What runs | Needs from plainkeep | Claims it makes (§3) |
|---|---|---|---|---|
| **A0** | Files | A folder or a Git repository; Obsidian, any Markdown editor, GitHub's web view; agents that read `AGENTS.md` and the PKF skill | Nothing | none required; following Essentials is enough |
| **A1** | Repo tools | A0 plus a scripted CLI committed in the repository (the kit's reference `pkf` script or the owner's own) and a CI check | The PKF kit (§4) | `files-read`, `files-write`, `checked-write` level 1, `store-folder`, `git` |
| **A2** | plainkeep CLI and MCP | Core on a laptop | Core | A1 plus `checked-write` level 2, `types`, `query-1`, `transfer`, `obsidian` |
| **A3** | plainkeep app | The editor application (later) | Core | as A2 |
| **A4** | plainkeep node | An always-on node: carrier sync, jobs, first-party modules, backup | Core and modules | A2 plus `replication` (carrier mode) |
| **A5** | plainkeep cloud | The hosted web app: an organisation's vaults as records in a database and files in a bucket | The hosted service | A2 plus `store-objects` |

**The guarantee.** Every level reads and writes the same logical vault ([Storage §2](pkf-0.16-storage.md)). A vault
moves between any two levels by a transfer ([Storage §7](pkf-0.16-storage.md)) that is lossless in both
directions. Nothing a higher level adds is needed to read or edit the vault at A0: a vault taken out of A5 is a
folder that Obsidian opens and Git can commit, with its files beside it.

**Going up.** A0 → A1 adds a script and a CI check to the repository, nothing to the notes. A1 → A2 installs Core
and turns on features with a preview ([Files §4](pkf-0.16-files.md)). A2 → A4 adds a node that carries the vault
with the carrier the person already uses. A0–A4 → A5 is an import: the cloud stores the same bytes as objects.

**Going down.** A5 → A0 is take-out: a folder (or a Git repository, or an archive) with every note, every file and
everything under `plainkeep/`, verified against the vault's tree hash. Take-out MUST be available to every
organisation at any time without a support request, and MUST NOT depend on the hosted service continuing to run
once the export is in hand.

**The independence test.** The movement at [interoperable.md](https://interoperable.md) counts a format only when it
is the tool's working data, in a location the user chooses, readable and writable by other programs. PKF adopts
that as a test ([Storage §6](pkf-0.16-storage.md)): with plainkeep stopped, an independent program can edit the
folder form, and can read the objects form and publish a new head from the published layout; restarting plainkeep
picks the edit up. A5 offers a bucket and database the organisation owns as an option, and take-out always.

**Organisations.** A vault may belong to a person or to an organisation. The format records who did what (actors,
[Files §14](pkf-0.16-files.md)); membership, roles and access belong to the service (A5), to the Git host's
permissions (A0–A1), or to the engine's policy (A2–A4). Take-out does not carry access control; it carries actors.

## 3. Parts, claims and diagnostics

### 3.1 The parts

| Part | File | Version | What it defines | Depends on |
|---|---|---|---|---|
| **Files** | [pkf-0.16-files.md](pkf-0.16-files.md) | Files 0.16 | The vault and its manifest, notes, properties, the three hashes, names, links, assets and external roots, sections, identity, the life of a note, provenance; Appendices H, C, N, L, I, R | — |
| **Types** | [pkf-0.16-types.md](pkf-0.16-types.md) | Types 0.16 | Type notes, datatypes and the value grammar, persisted/effective/projected values, defaults and inverses, the JSON Schema projection, templates, parts and wholes (bundles read-only, collections), changing a type, the library and its lock | Files |
| **Operations** | [pkf-0.16-operations.md](pkf-0.16-operations.md) | Operations 0.16 | Reading, previewing and submitting changes; the edit vocabulary; rebaseable narrow edits; the three checks; outcomes; proposals and receipts; level 1 (single file) and level 2 (plans); the surfaces; the result envelope | Files (Types when validating) |
| **Query** | [pkf-0.16-query.md](pkf-0.16-query.md) | Query 0.16 | Level 1: the structured filter, ordering, pagination, the captured clock and time zone, compilation to SQL, Bases and CEL. Level 2 reserved | Files (Types for typed comparisons) |
| **Storage** | [pkf-0.16-storage.md](pkf-0.16-storage.md) | Storage 0.16 | The logical vault, `pkf-tree/2`, the folder and objects encodings, the `pkf-store/1` database schema, the independence test, transfer, what survives, history and backups | Files |
| **Conventions** | [pkf-0.16-conventions.md](pkf-0.16-conventions.md) | Conventions 0.16 | `knowledge`, `action`, `media`; `evidence` (deferred) | Files, Types |
| **Hosts** | [pkf-0.16-hosts.md](pkf-0.16-hosts.md) | Hosts 0.16 | Host profiles: `obsidian`, `git`, `markdown` and `tolaria`, `mdbase`; how a profile is added | Files |
| **Capabilities** | [pkf-0.16-capabilities.md](pkf-0.16-capabilities.md) | Capabilities 0.16 | `replication` (carrier mode supported, managed mode experimental), `records` (reserved), writable bundles (reserved) | Files, Operations, Storage |

The outline of each part is fixed for 0.16:

| Part | Sections |
|---|---|
| Files | 1 Scope · 2 Terms · 3 Vault layout · 4 The manifest · 5 Notes and records · 6 Properties (6.1 header and value model, 6.2 body) · 7 Hashes (raw, content, tree) and the byte precondition · 8 Names · 9 Links (9.1 forms, 9.2 `navigate`, 9.3 `target`, 9.4 bindings and written forms) · 10 Assets and external roots · 11 Sections, anchors and projections · 12 Identity · 13 The life of a note (13.1 open … 13.2 create, with the canonical serialisation … 13.7) · 14 Provenance · 15 Claims and diagnostics · 16 Changes from 0.15 · Appendices H, C, N, L, I, R |
| Types | 1 Scope · 2 Turning types on · 3 Type notes · 4 Datatypes and the value grammar · 5 Values: persisted, effective, projected; defaults; inverses · 6 Projection to JSON Schema · 7 Templates and generated names · 8 Parts, wholes, bundles and collections · 9 Behaviour keys; adding and changing a type · 10 The library and its lock · 11 Claims and diagnostics · 12 Changes from 0.15 |
| Operations | 1 Scope and levels · 2 Level 1: the single-file checked write · 3 Requests: read, snapshot, preview, submit, status · 4 Edits: create, update, rebaseable narrow edits, rename, delete, batch · 5 The three checks and the outcomes · 6 Proposals and receipts · 7 Level 2: plans, recovery and fencing · 8 Surfaces · 9 The result envelope and diagnostics · 10 Changes from 0.15 |
| Query | 1 Scope · 2 Snapshot and execution context · 3 The level-1 filter · 4 Ordering · 5 Pagination and results · 6 Compilation targets · 7 Level 2 (reserved) · 8 Claims and diagnostics |
| Storage | 1 Scope · 2 The logical vault · 3 Tree hashes: `pkf-tree/2` · 4 The folder encoding · 5 The objects encoding · 6 The independence test · 7 Transfer · 8 What survives, what may differ, what is refused · 9 History, snapshots and backups · 10 Round-trip fixtures and claims · 11 Changes from 0.15 · Appendix S (`pkf-store/1`) |
| Conventions | 1 Scope · 2 `knowledge` · 3 `action` · 4 `evidence` (deferred) · 5 `media` · 6 Changes from 0.15 |
| Hosts | 1 What a host profile is · 2 `obsidian` · 3 `git` · 4 `markdown` and `tolaria` · 5 `mdbase` · 6 Adding a profile · 7 Changes from 0.15 |
| Capabilities | 1 What a capability is · 2 `replication` · 3 `records` (reserved) · 4 Writable bundles (reserved) · 5 Changes from 0.15 |

### 3.2 Claims

An implementation states what it conforms to in a **claim document**, a YAML file it publishes with its releases:

```yaml
pkf_claim: 1
implementation: { name: pkf-ref, version: 0.16.0 }
suite: "0.16"
claims:
  - { claim: files-read, part: "files 0.16" }
  - { claim: files-write, part: "files 0.16" }
  - { claim: checked-write, part: "operations 0.16", level: 1 }
  - { claim: store-folder, part: "storage 0.16" }
  - { claim: git, part: "hosts 0.16", limits: ["no LFS"] }
evidence:
  vectors: "pkf-vectors 0.16.0"
  runner: "pkf-run 0.16.0"
  run: { date: 2026-12-10, passed: 1834, failed: 0, skipped: 12 }
```

| Claim | Part | Meaning |
|---|---|---|
| `files-read` | Files | Reads every vault as Files says: header, values, hashes, names, both link functions, sections, ids, diagnostics |
| `files-write` | Files | Creates notes with the canonical serialisation and makes narrow writes that keep untouched bytes |
| `checked-write` | Operations | Level 1 or 2: writes only through the three checks and reports outcomes in the envelope. Level 1 may add the options `proposals-write` and `proposals-apply-one` ([Operations §2](pkf-0.16-operations.md)) |
| `types` | Types | Validates type notes, values, defaults and inverses; computes the JSON Schema projection |
| `query-1` | Query | Evaluates the level-1 filter and ordering exactly |
| `store-folder`, `store-objects` | Storage | Reads and writes that encoding, meeting the independence test |
| `transfer` | Storage | Moves a vault between encodings with the verification of Storage §7 |
| `knowledge`, `action`, `media` | Conventions | Implements that convention (`evidence` is reserved) |
| `obsidian`, `git`, `markdown`, `tolaria`, `mdbase` | Hosts | Meets that host profile's measured rules and lists its divergences |
| `replication` | Capabilities | Carrier mode (and, if stated, managed mode) |

A claim names its limits. A claim without evidence from the runner is a statement of intent and MUST say so.

### 3.3 Diagnostics

Every diagnostic has a stable kebab-case code, one owning part, a severity (`error`, `warning`, `info`) and an
effect (`hold`, `refuse`, `report`). Each part lists its codes in its claims-and-diagnostics section; the kit's
`diagnostics.yaml` is the generated union and is the registry. A code is never reused with a different meaning.

## 4. The PKF kit

The kit is what an independent implementer, an A1 repository or an agent needs, and nothing else. It is designed to
live in its own public repository, versioned with the suite:

| Item | What it is |
|---|---|
| `spec/` | This suite and its parts |
| `vectors/<part>/` | Normative test vectors per part: input bytes, expected values, hashes, link results, diagnostics, written bytes |
| `runner/` | A black-box runner that drives an implementation through a small JSON protocol and writes the evidence block of a claim |
| `claim.schema.json`, `diagnostics.yaml` | The claim document schema and the diagnostics registry |
| `pkf` | The reference script for A1: one file, Python standard library only. A repository copies it in. It implements Operations level 1 with the command names in [Operations §8](pkf-0.16-operations.md) (`read`, `create`, `set`/`add`/`remove`/`append`, `mv`, `rm`, `status`, `proposals`, `proposal check --git`, `proposal apply --as-owner` for one-step proposals), plus `lint`, which prints the Operations §9 envelope. It reads and writes the folder form, and the objects form kept in a local directory ([Storage §5](pkf-0.16-storage.md)). Batches stay with level 2 |
| `templates/` | `AGENTS.md`, the PKF skill, `.gitattributes`, a CI workflow that runs `pkf lint` |
| `starter/` | A starter vault: a manifest, the starter types, templates and a few linked notes, in both link styles |

Vectors are normative: where the text and a vector disagree, that is a defect in the suite, and the next version
fixes one of them. The vectors from `proto/review*` are migrated into the kit in M0 ([Core r16 §14](../engine/core-r16.md)).

## 5. Peers and how PKF adopts

PKF follows what other projects do and adopts their choices **when they are better or equal and cost none of PKF's
guarantees (§1)**. Otherwise it records the divergence in a host profile and keeps its own rule. Peers watched in
0.16:

| Peer | What PKF took | What PKF did not take, and why |
|---|---|---|
| [interoperable.md](https://interoperable.md) and its signers | The test for counting a format: working data, a location the user chooses, a published schema for a database (§2, Storage §6) | — |
| [mdbase](https://mdbase.dev) 0.3.0 | Claim documents and separately claimed parts (§3); the operation vocabulary, `dry_run` and the result envelope (Operations); the structured predicates, total ordering and captured clock (Query); exact `---` fences (Files App. H); keeping list style (Files App. H5); the pack lock (Types §10) | Path-derived types and values (folders would decide meaning); a required root marker (opening would write); a link tiebreak that differs from Obsidian (refusal is safer for agents); JSON Schema as the authored form (Obsidian cannot edit nested maps); generic field merges and automatic history transfer; CEL as a requirement. The mdbase host profile (Hosts §5) generates a mirror so mdbase tools can read a PKF vault |
| Obsidian (Properties, Bases, JSON Canvas, Templates) | The value model, link resolution, templates and the default link form are measured from Obsidian | Obsidian's liberal header closers are recorded, not adopted (Hosts §2) |
| Git and GitHub | History, sharing, review: commits as provenance, pull requests as proposals (Hosts §3) | — |

## 6. Versions

PKF is versioned as a suite (`0.16`). Each part carries its own version line, equal to the suite's in 0.16; after
0.16 a part may advance alone, and the suite lists the part versions it bundles. A vault's manifest names the suite
version it was written for ([Files §4](pkf-0.16-files.md)). Until 1.0, a minor version may change any rule; a reader
MUST read a vault written for an earlier 0.x version and report what it could not interpret, and MUST NOT rewrite a
vault to a newer version without a preview.

## 7. Changes from 0.15

0.16 answers round eleven ([Page 34](../pages/34-review-response.md), R98–R139) and the round-ten findings still
open ([Page 32](../pages/32-advisor-review.md)).

**Restructured.** One document became a suite of eight parts with conformance claims and a diagnostics registry
(R98–R101). The adoption levels A0–A5 and the transfer guarantee are new (R99).

**Where 0.15 went:**

| 0.15 | 0.16 |
|---|---|
| Part I §§1–14, Appendix A | Files (device-state placement, §3.2, moved to Core r16 §3) |
| §15 Conformance | Suite §3 and each part's claims section |
| Part II §§16–22 | Types; `pkf-tree` moved to Storage §3 |
| §§13.3–13.5 the checked edit, Core r15 §§4.4–4.6 and §11.1 | Operations |
| Part III §§23–26 | Conventions |
| §27 Convention `obsidian`, §27.1 host profiles, §27.2 Tolaria | Hosts |
| §28 replication | Capabilities §2 (carrier mode supported, managed mode experimental) |
| §29 `tables`, §30 transitions, Appendix B `tables/2` | Retired (R131); `records` reserved in Capabilities §3 |
| §31 versions | Suite §6 |
| §32 mappings, exports, backups, history | Storage §§7–9 |
| §33 the conformance suite | Suite §4 and each part's vectors |

**Changed rules.**

- The closing fence is exactly `---`; `...` does not close; hosts' liberal closers give `fence-disputed` (R102).
- Three hashes: raw, content, tree (R103). `pkf-tree/2` replaces `pkf-tree/1` (R125).
- New notes have a canonical serialisation (R104); narrow writes keep a list's flow or block style (R105).
- No storage, transfer or import mints an id; Essentials rule 4 corrected (R106).
- The manifest may declare the link form writers use, `wikilink` or `markdown` (R108).
- Type notes stay flat; a normative JSON Schema projection is added; persisted, effective and projected values are
  distinguished (R109). The library gains a lock (R110). The value grammar's repertoire is pinned (R111).
- Query level 1 is new (R112). Bundles are read-only (R114).
- Operations is new as a part: the vocabulary, rebaseable narrow edits, outcomes, proposals as files, level 1 for
  scripts, Git pull requests as proposals (R115–R119).
- Storage is new as a part: the logical vault, the folder and objects encodings, `pkf-store/1`, the independence
  test, transfer, declared external roots (R120–R126).
- Host profiles `git`, `markdown` and `mdbase` are new (R127–R129).
- Authoritative tables, transitions and Appendix B are retired; managed replication is experimental (R131–R132).
