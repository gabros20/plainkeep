---
doc: product-index
title: "Products · Worked designs on Core r18"
kind: product
status: staged
date: 2026-12-13
---
# Products · Worked designs on Core r18

**Status:** staged design; nothing in this folder has run · **Date:** 13 Dec 2026 · **Part of:** [Core r18 §14](../engine/core-r18.md) · **New in 0.18**; replaces the speculative application descriptions of [Page 33](../pages/33-building-on-core.html) and [Page 36](../pages/36-every-level.html)

**See also:** [PKF 0.18](../spec/pkf-0.18.md) · [Core r18](../engine/core-r18.md) · [Module SDK 1](../engine/module-sdk-1.md) · [Application API 1](../engine/application-api-1.md) · [Page 39 · Decisions](../pages/39-review-response.md)

> [!note] Direction since 18 Dec 2026 ([Page 43](../pages/43-one-vault-one-app-decisions.md), R243–R255)
> Plainkeep Workspace is the primary consumer product: one vault, one app, many screens. Most of the products below are meant to reach people as **screens inside Workspace**, built from one shared component system and personalised by using, customising or composing them, without code. Each design also stays buildable as an independent application through the same public interfaces (R244).

Eight end-to-end designs of applications built from PKF, Core and modules. Each is a composition: Core, a pack of
types and contracts, a set of modules, and a host. None needs an exception in the kernel. They are design documents,
not specifications: the normative rules live in the parts they link to, and every size, name and example here is
staged until an implementation runs it.

| Product | In one line | Main representation | Milestone |
|---|---|---|---|
| [Personal wiki](personal-wiki.md) | One person's notes, tasks and journal in Obsidian, operated by agents | `document` | M0–M3, node M6 |
| [Organization wiki](organization-wiki.md) | A team handbook from a Git repository to the hosted service and back | `document` | M6, M7, M9 |
| [Research library](research-library.md) | Zotero-like sources, PDFs, annotations and citations | `asset-record` | M5 |
| [Design collection](design-collection.md) | Eagle- and mymind-like gallery; 10,000 images with records on demand | `asset-record` | M4 (investigation M1) |
| [Pronto](pronto.md) | Agent skills, prompts and agents projected into Claude Code and Codex | `bundle` | M4 |
| [Bookmarks](bookmarks.md) | Raindrop-like bookmarks; two schemas behind one contract | `document` | M3, pipeline M5 |
| [Datasets and ledgers](datasets-and-ledgers.md) | Read-only CSV and JSONL with a `pkf-dataset/1` schema | `dataset`, `dataset-row` (read-only) | M1–M2 investigation, M3 |
| [Agent context](agent-context.md) | Shared memory with a lifecycle; context manifests | `document` | M3, M5 |

## The fixed outline

Every product document has the same nine sections: 1 Purpose and users · 2 Packs and contracts · 3 Module set ·
4 Privileges · 5 Physical representation and storage profile · 6 API usage · 7 Offline behaviour · 8 Take-out result ·
9 What it proves. They have no diagnostics section; diagnostics belong to the parts.

## What each product exercises

| | Wiki | Org wiki | Research | Design | Pronto | Bookmarks | Datasets | Agent context |
|---|---|---|---|---|---|---|---|---|
| Records on demand | | | | ● | | | | |
| Bundles and recognition | | | | | ● | | | |
| Two types behind one contract | | | | ○ | | ● | | |
| Derivations and provenance | ○ | | ● | ● | | ○ | | ○ |
| Selectors and annotations | | | ● | ● | | ○ | | |
| Executable-content trust | | | | | ● | | | |
| Application-registered operation | | | | ○ | ● | | | |
| Egress control | ○ | ○ | ● | ○ | ○ | ● | ● | ● |
| Sharing closure and roles | | ● | ○ | ○ | | ○ | ○ | ○ |
| Live collaboration | | ● | | | | | | |
| Folder replication | ● | ○ | | | | | | |
| `postgres-object` at A5 | ○ | ● | ○ | ● | ○ | ○ | ● | ○ |

● central to the design · ○ used

**Claims** ([Conformance §2](../spec/pkf-0.18-conformance.md)) each relies on: every product needs `files-read`, `records-read` and `transfer-copy` (its
take-out). Beyond that: personal wiki `files-write`, `records-write`, `types`, `contracts`, `query-1`, `views`,
`store-folder`, `replica-folder`, `backup-vault`; organization wiki adds `store-database`, `transfer-move`,
`independent-read`, `independent-publish`, `replica-history`, `live-client`, `live-authority`, `recovery-service`;
research library, design collection and bookmarks `records-write`, `contracts`, `query-1`, `views`, `store-folder`,
`store-database`; Pronto `files-write`, `records-write`, `contracts`, `store-folder`; datasets `contracts`, `query-1`,
`views`, `store-folder`; agent context `records-write`, `contracts`, `query-1`.

## Names these designs use

Namespaced as [Conformance §8](../spec/pkf-0.18-conformance.md) requires, and aligned with the final 0.18 parts.

- **Packs** (unversioned ids; [Conventions §1.5](../spec/pkf-0.18-conventions.md),
  [Contracts §7.9](../spec/pkf-0.18-contracts.md)): `org.plainkeep.pack.knowledge`, `.action`, `.media`, `.agent`,
  `.collection`, `.people`, `.meetings`. App packs: `io.pronto.pack.studio`, `com.example.pack.ledger`. There is no
  research, assets, bookmarks, ledger or handbook pack in PKF.
- **Contracts defined in 0.18:** `org.plainkeep.contract.bookmark@1.0.0`, `org.plainkeep.contract.task@1.0.0`.
  **Reused from mdbase:** `mdbase.person@2.0.0`, `mdbase.memory@1.0.0`, `mdbase.daily-note@1.0.0`,
  `mdbase.contact@1.0.0`. **Candidates** (fields stated by the conventions, no published version, written without
  one): `org.plainkeep.contract.page`, `.hub`, `.source`, `.project`, `.entry`, `.asset`, `.collection`, `.membership`,
  `.skill`, `.prompt`, `.instruction`, `.agent`, `.context-collection`, `.evaluation`, `.projection`; proposed by these
  designs only: `.catalog-entry`. App contracts: `io.pronto.contract.target`, `com.example.contract.transaction`,
  `.observation`. Annotations are [Records §8](../spec/pkf-0.18-records.md) records, not a contract.
- **Operations:** the catalog's `org.plainkeep.op.<name>@1` ([Application API §2](../engine/application-api-1.md)),
  `context` included. Registered by applications ([Application API §6](../engine/application-api-1.md)), never core
  operations: `io.pronto.skill.project@1`, `com.example.gallery.materialize@1`. `org.plainkeep.op.project@1` is only
  a name Pronto's upstream path would propose; it is not in the 0.18 catalog.
- **Modules and interfaces:** first-party `org.plainkeep.module.<name>` as [Module SDK §2.4](../engine/module-sdk-1.md)
  lists them (`full-text-search`, `semantic-search`, `media`, `capture`, `ai-assist`, `git-bridge`, `interop`, …);
  third-party and app modules in their own namespace (`org.example.image-palette`, `io.pronto.module.projector`,
  `com.example.gallery.*`). Interfaces `org.plainkeep.iface.<name>@1`. Modules named here that are not in §2.4's
  table are marked "proposed" where they appear.
- **Recipes:** `pkf-recipe/1` files with a reverse-DNS id and an integer version ([Runtime §4](../engine/runtime-1.md)),
  e.g. `org.example.research-ingest`; never Core operations.

## How to read the sizes

Every count and size in these documents is either a benchmark-vault target from the build order
([Core r18 §18](../engine/core-r18.md)) or a stated planning assumption. None is a measurement.
