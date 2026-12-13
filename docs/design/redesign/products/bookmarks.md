---
doc: product-bookmarks
title: "Product · Bookmarks"
kind: product
status: staged
date: 2026-12-13
---
# Product · Bookmarks

**Status:** staged design; nothing here has run · **Date:** 13 Dec 2026 · **Part of:** [Core r18 §14](../engine/core-r18.md) · **New in 0.18**; replaces the bookmark path of the ingestion sketch in [Page 36](../pages/36-every-level.html)

**See also:** [Products](README.md) · [Contracts §3](../spec/pkf-0.18-contracts.md) · [Records §8](../spec/pkf-0.18-records.md) · [Records §11](../spec/pkf-0.18-records.md) · [Conventions §5](../spec/pkf-0.18-conventions.md) · [Runtime §4](../engine/runtime-1.md) · [Research library](research-library.md) · [Page 39 · Decisions](../pages/39-review-response.md)

## 1. Purpose and users

A bookmark manager in the manner of Raindrop: save a URL from the browser or phone, keep a permanent copy, add tags,
a note and highlights, file into collections, get smart collections, reminders and a broken-link check. One person,
possibly sharing a collection. Bookmarks are also the most common input of the LLM wiki
([Conventions §2](../spec/pkf-0.18-conventions.md)).

**Prior art** ([Raindrop API, raindrops](https://developer.raindrop.io/v1/raindrops), checked 13 Dec 2026). A raindrop
has `_id`, `collection.$id`, `cover`, `created`, `domain`, `excerpt` (≤ 10,000 characters), `note` (≤ 10,000),
`lastUpdate`, `link`, `media`, `tags`, `title` (≤ 1,000), `type` (`link`, `article`, `image`, `video`, `document`,
`audio`), and optionally `broken`, `cache` (permanent copy with `status`, `size`, `created`), `creatorRef`, `file`,
`important`, `highlights[]` (`_id`, `text`, `color`, `note`, `created`) and `reminder`. Raindrop warns that other
response fields are unsafe to rely on. Adopt: first-class bookmarks, highlights, permanent copies, collections. Avoid:
needing a proprietary id to understand an exported item.

## 2. Packs and contracts

There is no bookmarks pack. `org.plainkeep.pack.collection` ships `org.plainkeep.contract.bookmark@1.0.0`, implemented
by the knowledge pack's `source` type for kind `bookmark`, plus the candidates `org.plainkeep.contract.collection` and
`.membership` ([Conventions §1.5, §7.2](../spec/pkf-0.18-conventions.md)). The bookmark contract's fields: required
`url`; optional `title`, `saved`, `tags`, `rating`, `favorite`, `collections`, `excerpt` (the `## Excerpt` section),
`note` (the current text) and `highlights` (the parsed `## Highlights`). It does **not** require a particular local
type. A kept page copy, a cover the person chose and a reminder are local properties (`cover`, a `file` link to the
snapshot, `remind_at`), not contract fields.

**Two schemas, one contract.** The owner's vault has `source` (kind `bookmark`, with `url` and `captured`). A pack
installed earlier brought `reference` (with `source_url` and `saved`). Both implement the contract through bindings
in `plainkeep/bindings/` ([Contracts §3](../spec/pkf-0.18-contracts.md); the second is §3.7's example, shortened):

```json
{"pkf_binding": 1, "name": "source-bookmark", "type": "source", "kinds": ["bookmark"],
 "contract": "org.plainkeep.contract.bookmark", "version": "^1.0.0",
 "fields": {"url": "url", "saved": "captured", "tags": "tags", "rating": "rating",
            "title": {"computed": "title"}, "note": {"computed": "lead"}}}
```

```json
{"pkf_binding": 1, "name": "reference-bookmark", "type": "reference", "kinds": ["bookmark", "article", "video"],
 "contract": "org.plainkeep.contract.bookmark", "version": "^1.0.0",
 "fields": {"url": "source_url", "saved": "saved", "tags": "tags", "favorite": "favorite",
            "title": {"computed": "title"}, "note": {"computed": "lead"}}}
```

The bookmark app queries the contract and sees both, without knowing either field name. A write through the contract
changes only mapped, uniquely reversible fields; unknown fields survive ([Contracts §5](../spec/pkf-0.18-contracts.md)).
New bookmarks are created as the type the owner chose in the app's settings (`source` here); the app never guesses
between two implementing types.

**Raindrop import mapping** (the field rows are [Conventions §7.8](../spec/pkf-0.18-conventions.md)'s):

| Raindrop | PKF |
|---|---|
| `title`, `link`, `excerpt`, `note`, `tags`, `created` | record name, `url`, `## Excerpt`, current text, `tags`, `saved` |
| `important` | `favorite` |
| `collection.$id` | a `property` collection per Raindrop collection, listed in the bookmark's `collections` |
| `highlights[]` | lines in an append-only `## Highlights` section, one quote per line with a block anchor; a highlight with its own note and colour becomes an annotation record (`annotates`) with a text-quote selector ([Records §8](../spec/pkf-0.18-records.md)) |
| `cache` (permanent copy) | the copy downloaded and kept as an asset, sealed by `file_sha256` ([Conventions §5](../spec/pkf-0.18-conventions.md)) |
| `cover`, `media` | `cover` when the person chose it; otherwise re-fetched as a derived preview |
| `broken` | not imported; recomputed |
| `reminder` | `remind_at`; the `action` convention may turn it into a task |
| `_id` with the account | external id `raindrop/<account>:<_id>`, namespaced by account |

## 3. Module set

| Module | Kind | Trust class | Effects |
|---|---|---|---|
| `org.plainkeep.pack.knowledge`, `.media`, `.collection` | schema packs | declarative contribution | none |
| `org.plainkeep.module.capture` | importer | sandboxed | `propose` new records only |
| `com.example.bookmarks.web-snapshot` (the app's own) | extractor | sandboxed, with a fetch provider | `egress` (a request to the bookmarked host), `derive` readable text |
| `org.plainkeep.module.interop` or the app's own Raindrop connector | connector | sandboxed | `egress` to the Raindrop API with the owner's token; `propose` new records; never sends anything back |
| `com.example.bookmarks.link-check` | processor | sandboxed | `egress` (HEAD requests to bookmarked hosts), `derive` a `broken` flag |
| `org.plainkeep.module.ai-assist` (triage) | processor + language-model provider | first-party | `derive` tag suggestions, `egress` to one provider |
| `org.plainkeep.module.full-text-search` | processor (index) | first-party | `derive` |

The capture recipe (recipe id `com.example.bookmarks.capture`, version `1`, a `pkf-recipe/1` file
`com.example.bookmarks.capture.recipe.json`; [Runtime §4](../engine/runtime-1.md); not a Core operation): capture URL and
selection → create the record → fetch and keep the page (original HTML, sealed) → extract readable text (derived) →
suggest tags (proposal) → index.

## 4. Privileges

Fetching a bookmarked page tells its host that someone is reading it. Link checks and snapshots are therefore `egress`
with destination "the bookmarked URL's host", granted per collection; a private collection can be excluded. Tokens for
Raindrop are device or service secrets (`authority-secret`), never in the vault.

| Principal | Role | May |
|---|---|---|
| Owner | `administrator` | everything |
| Browser extension, phone Shortcut | capture-only token | create new records in `Bookmarks/Inbox/` |
| A friend on a shared reading list | `viewer` on that collection's closure | read records; snapshots only if the closure includes them |
| Tagging agent | `contributor`, `checked-edit` on `tags` of named records | propose tags |

## 5. Physical representation and storage profile

```text
Bookmarks/
  Inbox/
  How agents use memory.md                     a source record, kind bookmark
  Snapshots/How agents use memory.html         the kept copy, sealed by file_sha256 in the record
Collections/Reading list – storage.md          manual collection (items)
plainkeep/views/unread.view.json               smart collection (status: queued)
plainkeep/identity/tombstones/raindrop-….md    an imported item the owner deleted: not re-imported
```

Each bookmark is one document because each carries human metadata. Deleting an imported bookmark writes a tombstone
with its namespaced external id, so the next Raindrop import does not resurrect it
([Records §11](../spec/pkf-0.18-records.md)).

| Level | Records | Snapshots | Index and derived |
|---|---|---|---|
| A0 | Markdown files; Obsidian and GitHub show them | `.html` files | none |
| A2–A3 | `folder` profile | in the vault or a declared root | device SQLite; previews and covers in the device cache |
| A4 | the node runs capture, snapshots and link checks | same | node index |
| A5 | `postgres-object`: 10,000 records at an assumed 1.5 KB ≈ 15 MB of database rows | bucket objects | projection rows; previews under a derived prefix |

## 6. API usage

| Operation | Read mode | Use |
|---|---|---|
| `org.plainkeep.op.query@1` over `org.plainkeep.contract.bookmark@1.0.0` | `eventual` | Lists, smart collections, tag clouds |
| `org.plainkeep.op.preview@1`, `submit@1` | `current` | Edit a bookmark through the contract |
| `org.plainkeep.op.enqueue@1`, `jobs@1` | — | Capture recipe, bulk import, link checks |
| `org.plainkeep.op.import@1` | — | Raindrop import as a previewed batch of creates |
| `org.plainkeep.op.export@1` | `at-revision` | A collection with its snapshots |

## 7. Offline behaviour

Saving works offline into the local app; the page fetch waits. The browser extension, with no app or node reachable,
keeps the capture and shows it as not yet saved until a durable acknowledgement arrives. Link checks and imports wait
for the network; nothing is marked broken because the device is offline.

## 8. Take-out result

Every bookmark as a Markdown file with its URL, tags, note and highlights; every kept snapshot byte-exact; collections,
saved views and tombstones. Not included: covers and previews (re-fetchable), broken-link flags and suggestions
(recomputed), the Raindrop token.

## 9. What it proves

- Two independently developed schemas implement one contract, and a third application reads both without knowing
  their field names (R182; the **M3** proof).
- External ids namespaced by account, and tombstones as portable semantic state (R176, R207).
- Egress is visible even for a simple fetch.
- The capture pipeline at **M5**. Benchmark vault: 10,000 bookmarks.
