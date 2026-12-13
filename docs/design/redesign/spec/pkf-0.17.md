---
doc: pkf-0.17
title: "PKF 0.17 · Plainkeep Format specification"
kind: spec
status: superseded
superseded_by: pkf-0.18
supersedes: pkf-0.16
date: 2026-12-10
---
# PKF 0.17 · Plainkeep Format specification

**Status:** superseded by [PKF 0.18](pkf-0.18.md) · **Date:** 10 Dec 2026 · **Supersedes:** [PKF 0.16](pkf-0.16.md)

**See also:** [PKF Essentials 0.17](pkf-essentials-0.17.md) · [Core r17](../engine/core-r17.md) · [Page 37 · Decisions](../pages/37-live-editing-decisions.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Page 34 · Review](../pages/34-advisor-review.md)

PKF is a way to keep knowledge, documents and work records as ordinary Markdown files with YAML properties, in a
folder that Obsidian, any Markdown editor, a Git host and an agent can all use, and that plainkeep can carry from a
laptop to a hosted service and back without losing a byte that matters.

This document is the **suite**: what PKF promises, the levels at which people adopt it, the parts it is made of,
how an implementation claims conformance, and what changed from 0.16. The rules themselves are in the parts. A
person or agent adopting PKF starts with [PKF Essentials](pkf-essentials-0.17.md), the one-page form. MUST, SHOULD
and MAY follow RFC 2119.

## 1. What PKF is

**One vault, many ways to run it.** The same vault can be a folder on a laptop, a Git repository an organisation
shares, a vault an always-on node serves to a phone, or notes in a database and binaries in a bucket behind a web
app where several people and agents edit the same note at once. PKF defines the vault so that all of these are the
same vault.

The rules every part keeps:

1. **Opening a vault writes nothing.** A folder that Obsidian opens is already a valid PKF vault.
2. **Plain files are the source of truth.** Indexes and caches can be rebuilt from the files. In the database form
   the database keeps every note's exact bytes, and its decoded rows can be rebuilt from them. A live editing session
   is a working copy: what it saves back is ordinary note bytes.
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
ranking, permissions, retention, transport, live sessions) belongs to the engine ([Core r17](../engine/core-r17.md)) or to
the service that runs a vault.

## 2. Adoption levels

| Level | Name | What runs | Needs from plainkeep | Claims it makes (§3) |
|---|---|---|---|---|
| **A0** | Files | A folder or a Git repository; Obsidian, any Markdown editor, GitHub's web view; agents that read `AGENTS.md` and the PKF skill | Nothing | none required; following Essentials is enough |
| **A1** | Repo tools | A0 plus a scripted CLI committed in the repository (the kit's reference `pkf` script or the owner's own) and a CI check | The PKF kit (§4) | `files-read`, `files-write`, `checked-write` level 1, `store-folder`, `git` |
| **A2** | plainkeep CLI and MCP | Core on a laptop | Core | A1 plus `checked-write` level 2, `types`, `query-1`, `transfer`, `obsidian` |
| **A3** | plainkeep app | The editor application (later), local-first on live documents | Core | as A2, plus `live-session` |
| **A4** | plainkeep node | An always-on node: carrier sync, jobs, first-party modules, backup; it can host live sessions that Obsidian (with the plugin) and the app join | Core and modules | A2 plus `replication` (carrier mode), optionally `live-session` |
| **A5** | plainkeep cloud | The hosted web app: an organisation's vaults with notes in a database and binaries in a bucket; several people and agents edit a note at once | The hosted service | A2 plus `store-database` and `live-session` |

**The guarantee.** Every level reads and writes the same logical vault ([Storage §2](pkf-0.17-storage.md)). A vault
moves between any two levels by a transfer ([Storage §7](pkf-0.17-storage.md)) that is lossless in both
directions. Nothing a higher level adds is needed to read or edit the vault at A0: a vault taken out of A5 is a
folder that Obsidian opens and Git can commit, with its files beside it.

**Going up.** A0 → A1 adds a script and a CI check to the repository, nothing to the notes. A1 → A2 installs Core
and turns on features with a preview ([Files §4](pkf-0.17-files.md)). A2 → A4 adds a node that carries the vault
with the carrier the person already uses. A0–A4 → A5 is an import: the cloud stores the same bytes, notes in its database and binaries in its bucket.

**Going down.** A5 → A0 is take-out: a folder (or a Git repository, or an archive) with every note, every file and
everything under `plainkeep/`, verified against the vault's tree hash. Take-out MUST be available to every
organisation at any time without a support request, and MUST NOT depend on the hosted service continuing to run
once the export is in hand.

**The independence test.** The movement at [interoperable.md](https://interoperable.md) counts a format only when it
is the tool's working data, in a location the user chooses, readable and writable by other programs. PKF adopts
that as a test ([Storage §6](pkf-0.17-storage.md)): with plainkeep stopped, an independent program can edit the
folder form, and with SQL access (plus the bucket for binaries) can read the database form and publish an edit by the
documented single-transaction procedure; restarting plainkeep picks the edit up. A5 offers a database and bucket the
organisation owns as an option, and take-out always.

**Organisations.** A vault may belong to a person or to an organisation. The format records who did what (actors,
[Files §14](pkf-0.17-files.md)); membership, roles and access belong to the service (A5), to the Git host's
permissions (A0–A1), or to the engine's policy (A2–A4). Take-out does not carry access control; it carries actors.

**Several editors at once.** From A3 up, a note can be **live**: people and agents edit it at the same time and see
each other's changes as they type, in the local-first style of [Ink & Switch](https://www.inkandswitch.com) and
[Automerge](https://automerge.org) ([Operations §8](pkf-0.17-operations.md)). Nothing is locked. The live document is
engine state; it saves back to the note as ordinary bytes through the checked write, so A0–A2 tools, Git and take-out
only ever see plain notes. Edits arriving from outside the session (Obsidian without the plugin, a Git pull, a script)
are merged in, never overwritten. An agent's larger change goes on a branch a person merges in whole or in part.

## 3. Parts, claims and diagnostics

### 3.1 The parts

| Part | File | Version | What it defines | Depends on |
|---|---|---|---|---|
| **Files** | [pkf-0.17-files.md](pkf-0.17-files.md) | Files 0.17 | The vault and its manifest, notes, properties, the three hashes, names, links, assets and external roots, sections, identity, the life of a note, provenance; Appendices H, C, N, L, I, R | — |
| **Types** | [pkf-0.16-types.md](pkf-0.16-types.md) | Types 0.16 | Type notes, datatypes and the value grammar, persisted/effective/projected values, defaults and inverses, the JSON Schema projection, templates, parts and wholes (bundles read-only, collections), changing a type, the library and its lock | Files |
| **Operations** | [pkf-0.17-operations.md](pkf-0.17-operations.md) | Operations 0.17 | Reading, previewing and submitting changes; the edit vocabulary; rebaseable narrow edits; the three checks; outcomes; proposals and receipts; level 1 (single file) and level 2 (plans); live documents, sessions and branches; the surfaces; the result envelope | Files (Types when validating) |
| **Query** | [pkf-0.17-query.md](pkf-0.17-query.md) | Query 0.17 | Level 1: the structured filter, ordering, pagination, the captured clock and time zone, compilation to SQL, Bases and CEL. Level 2 reserved | Files (Types for typed comparisons) |
| **Storage** | [pkf-0.17-storage.md](pkf-0.17-storage.md) | Storage 0.17 | The logical vault, `pkf-tree/2`, the folder and database encodings, the `pkf-store/2` schema, snapshots to the bucket, the independence test, transfer, what survives, history and backups | Files |
| **Conventions** | [pkf-0.17-conventions.md](pkf-0.17-conventions.md) | Conventions 0.17 | `knowledge`, `action`, `media`; `evidence` (deferred) | Files, Types |
| **Hosts** | [pkf-0.17-hosts.md](pkf-0.17-hosts.md) | Hosts 0.17 | Host profiles: `obsidian`, `git`, `markdown` and `tolaria`, `mdbase`; how a profile is added | Files |
| **Capabilities** | [pkf-0.17-capabilities.md](pkf-0.17-capabilities.md) | Capabilities 0.17 | `replication` (carrier mode supported, live-document replication experimental), `records` (reserved), writable bundles (reserved) | Files, Operations, Storage |

Types stays at 0.16: nothing in it changed. The outline of each part in 0.17:

| Part | Sections |
|---|---|
| Files | 1 Scope · 2 Terms · 3 Vault layout · 4 The manifest · 5 Notes and records · 6 Properties (6.1 header and value model, 6.2 body) · 7 Hashes (raw, content, tree) and the byte precondition · 8 Names · 9 Links (9.1 forms, 9.2 `navigate`, 9.3 `target`, 9.4 bindings and written forms) · 10 Assets and external roots · 11 Sections, anchors and projections · 12 Identity · 13 The life of a note (13.1 open … 13.2 create, with the canonical serialisation … 13.7) · 14 Provenance · 15 Claims and diagnostics · 16 Changes from 0.16 · Appendices H, C, N, L, I, R |
| Types | 1 Scope · 2 Turning types on · 3 Type notes · 4 Datatypes and the value grammar · 5 Values: persisted, effective, projected; defaults; inverses · 6 Projection to JSON Schema · 7 Templates and generated names · 8 Parts, wholes, bundles and collections · 9 Behaviour keys; adding and changing a type · 10 The library and its lock · 11 Claims and diagnostics · 12 Changes from 0.15 |
| Operations | 1 Scope and levels · 2 Level 1: the single-file checked write · 3 Requests: read, snapshot, preview, submit, status · 4 Edits: create, update, rebaseable narrow edits, rename, delete, batch · 5 The three checks and the outcomes · 6 Proposals and receipts · 7 Level 2: plans, recovery and fencing · 8 Live documents and sessions · 9 Surfaces · 10 The result envelope and diagnostics · 11 Changes from 0.16 |
| Query | 1 Scope · 2 Snapshot and execution context · 3 The level-1 filter · 4 Ordering · 5 Pagination and results · 6 Compilation targets · 7 Level 2 (reserved) · 8 Claims and diagnostics |
| Storage | 1 Scope · 2 The logical vault · 3 Tree hashes: `pkf-tree/2` · 4 The folder encoding · 5 The database encoding · 6 The independence test · 7 Transfer · 8 What survives, what may differ, what is refused · 9 History, snapshots and backups · 10 Round-trip fixtures and claims · 11 Changes from 0.16 · Appendix S (`pkf-store/2`) |
| Conventions | 1 Scope · 2 `knowledge` · 3 `action` · 4 `evidence` (deferred) · 5 `media` · 6 Changes from 0.16 |
| Hosts | 1 What a host profile is · 2 `obsidian` · 3 `git` · 4 `markdown` and `tolaria` · 5 `mdbase` · 6 Adding a profile · 7 Changes from 0.16 |
| Capabilities | 1 What a capability is · 2 `replication` · 3 `records` (reserved) · 4 Writable bundles (reserved) · 5 Changes from 0.16 |

### 3.2 Claims

An implementation states what it conforms to in a **claim document**, a YAML file it publishes with its releases:

```yaml
pkf_claim: 1
implementation: { name: pkf-ref, version: 0.17.0 }
suite: "0.17"
claims:
  - { claim: files-read, part: "files 0.17" }
  - { claim: files-write, part: "files 0.17" }
  - { claim: checked-write, part: "operations 0.17", level: 1 }
  - { claim: store-folder, part: "storage 0.17" }
  - { claim: git, part: "hosts 0.17", limits: ["no LFS"] }
evidence:
  vectors: "pkf-vectors 0.17.0"
  runner: "pkf-run 0.17.0"
  run: { date: 2026-12-10, passed: 1834, failed: 0, skipped: 12 }
```

| Claim | Part | Meaning |
|---|---|---|
| `files-read` | Files | Reads every vault as Files says: header, values, hashes, names, both link functions, sections, ids, diagnostics |
| `files-write` | Files | Creates notes with the canonical serialisation and makes narrow writes that keep untouched bytes |
| `checked-write` | Operations | Level 1 or 2: writes only through the three checks and reports outcomes in the envelope. Level 1 may add the options `proposals-write` and `proposals-apply-one` ([Operations §2](pkf-0.17-operations.md)) |
| `live-session` | Operations | Hosts live documents on top of `checked-write` level 2: sessions, the session writer, flushes and outside-edit merges; option `branches` adds branches and branch proposals; `limits` state the text index units ([Operations §8](pkf-0.17-operations.md)). Optional; without it a second writer of the same body gets `contested` |
| `types` | Types | Validates type notes, values, defaults and inverses; computes the JSON Schema projection |
| `query-1` | Query | Evaluates the level-1 filter and ordering exactly |
| `store-folder`, `store-database` | Storage | Reads and writes that encoding, meeting the independence test |
| `transfer` | Storage | Moves a vault between encodings with the verification of Storage §7 |
| `knowledge`, `action`, `media` | Conventions | Implements that convention (`evidence` is reserved) |
| `obsidian`, `git`, `markdown`, `tolaria`, `mdbase` | Hosts | Meets that host profile's measured rules and lists its divergences |
| `replication` | Capabilities | Carrier mode |
| `live-replication` | Capabilities | Live-document replication between members (experimental; requires `replication` and `live-session`; manifest `files_sync: live`) |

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
| `pkf` | The reference script for A1: one file, Python standard library only. A repository copies it in. It implements Operations level 1 with the command names in [Operations §9](pkf-0.17-operations.md) (`read`, `create`, `set`/`add`/`remove`/`append`, `mv`, `rm`, `status`, `proposals`, `proposal check --git`, `proposal apply --as-owner` for one-step proposals), plus `lint`, which prints the Operations §10 envelope. It reads and writes the folder form, and the database form in a local SQLite file ([Storage §5](pkf-0.17-storage.md)). Batches and live sessions stay with Core |
| `templates/` | `AGENTS.md`, the PKF skill, `.gitattributes`, a CI workflow that runs `pkf lint` |
| `starter/` | A starter vault: a manifest, the starter types, templates and a few linked notes, in both link styles |

Vectors are normative: where the text and a vector disagree, that is a defect in the suite, and the next version
fixes one of them. The vectors from `proto/review*` are migrated into the kit in M0 ([Core r17 §14](../engine/core-r17.md)).

## 5. Peers and how PKF adopts

PKF follows what other projects do and adopts their choices **when they are better or equal and cost none of PKF's
guarantees (§1)**. Otherwise it records the divergence in a host profile and keeps its own rule. Peers watched in
0.17:

| Peer | What PKF took | What PKF did not take, and why |
|---|---|---|
| [interoperable.md](https://interoperable.md) and its signers | The test for counting a format: working data, a location the user chooses, a published schema for a database (§2, Storage §6) | — |
| [mdbase](https://mdbase.dev) 0.3.0 | Claim documents and separately claimed parts (§3); the operation vocabulary, `dry_run` and the result envelope (Operations); the structured predicates, total ordering and captured clock (Query); exact `---` fences (Files App. H); keeping list style (Files App. H5); the pack lock (Types §10) | Path-derived types and values (folders would decide meaning); a required root marker (opening would write); a link tiebreak that differs from Obsidian (refusal is safer for agents); JSON Schema as the authored form (Obsidian cannot edit nested maps); generic field merges and automatic history transfer; CEL as a requirement. The mdbase host profile (Hosts §5) generates a mirror so mdbase tools can read a PKF vault |
| Obsidian (Properties, Bases, JSON Canvas, Templates) | The value model, link resolution, templates and the default link form are measured from Obsidian | Obsidian's liberal header closers are recorded, not adopted (Hosts §2) |
| Git and GitHub | History, sharing, review: commits as provenance, pull requests as proposals (Hosts §3) | — |
| [Ink & Switch](https://www.inkandswitch.com): [Automerge](https://automerge.org), automerge-repo, [Patchwork](https://www.inkandswitch.com/patchwork/notebook/) | Live documents as Automerge documents synced with the automerge-repo protocol; branches and diffs for an agent's changes, merged in whole or in part; local copies so offline edits merge (Operations §8, Capabilities §2) | Automerge documents as the stored form: the vault stays plain notes and a flush writes ordinary bytes, so A0–A2 tools and take-out never need a CRDT library. Keyhive (end-to-end encryption and access control) is watched; nothing depends on it yet |

## 6. Versions

PKF is versioned as a suite (`0.17`). Each part carries its own version line; a part may advance alone, and the suite
lists the part versions it bundles (§3.1). Suite 0.17 bundles Files, Operations, Query, Storage, Conventions, Hosts
and Capabilities 0.17 with Types 0.16. A vault's manifest names the suite
version it was written for ([Files §4](pkf-0.17-files.md)). Until 1.0, a minor version may change any rule; a reader
MUST read a vault written for an earlier 0.x version and report what it could not interpret, and MUST NOT rewrite a
vault to a newer version without a preview.

## 7. Changes from 0.16

0.17 records two owner decisions taken after 0.16 ([Page 37](../pages/37-live-editing-decisions.md), R140–R157). No
reviewer ran in this round.

**Notes in the database, binaries in the bucket.** The objects encoding becomes the **database encoding**: every
note's exact bytes are in the database (`pkf-store/2`), which is the source of truth; binaries are bucket objects
addressed by hash; the head is a database row. The bucket MAY hold snapshots of published heads, a complete backup
that take-out can be served from. The claim `store-objects` becomes `store-database` (R140–R143).

**Live editing.** Operations gains §8, live documents and sessions: one Automerge document per live note holding its
whole file text; a session writer that holds the path's write term; flushes back to ordinary note bytes through the
checked write; three-way merging of outside edits; branches for agents, which carry proposals on live notes. New
optional claim `live-session` (R144–R151).

**Replication.** Capabilities' managed mode is retired; live-document replication replaces it, experimental until
the cloud milestone proves it. Carrier mode is unchanged (R154).

**Unchanged.** The Files format: no key, id or marker for live editing enters a note (R156). Types stays at 0.16.

| Part | 0.16 → 0.17 |
|---|---|
| Files | References updated to the database form; no rule changed |
| Types | Unchanged (stays 0.16) |
| Operations | §8 Live documents and sessions is new; Surfaces is now §9, the envelope §10; proposals can be carried on branches |
| Query | Reads `pkf-store/2`; a live note is queried as its last flushed bytes |
| Storage | §5 The database encoding replaces the objects encoding; `pkf-store/2`; snapshots to the bucket; the independence test by SQL |
| Conventions | Purge reaches database contents, bucket snapshots and live-document history |
| Hosts | Obsidian joins live sessions through the plugin; Git commits flushed states with one actor trailer per editor |
| Capabilities | Managed mode retired; live-document replication (experimental) |
