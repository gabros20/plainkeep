---
doc: product-design-collection
title: "Product · Design collection"
kind: product
status: staged
date: 2026-12-13
---
# Product · Design collection

**Status:** staged design; nothing here has run · **Date:** 13 Dec 2026 · **Part of:** [Core r18 §14](../engine/core-r18.md) · **New in 0.18**; replaces the speculative application sketches of [Page 33](../pages/33-building-on-core.html) and [Page 36](../pages/36-every-level.html)

**See also:** [Products](README.md) · [Records §5](../spec/pkf-0.18-records.md) · [Records §9](../spec/pkf-0.18-records.md) · [Contracts §3](../spec/pkf-0.18-contracts.md) · [Conventions §5](../spec/pkf-0.18-conventions.md) · [Runtime §6](../engine/runtime-1.md) · [Module SDK §5](../engine/module-sdk-1.md) · [Page 39 · Decisions](../pages/39-review-response.md)

## 1. Purpose and users

A visual library in the manner of Eagle and mymind: images, video, PDFs and design files, captured from the browser or
dragged in, with tags, ratings, notes, region comments, colour palettes, similar-image search and gallery views. One
person, or a small studio sharing a few collections. It is one of the two applications that prove the architecture
at milestone M4, beside Pronto ([Core r18 §18](../engine/core-r18.md)).

The design question it answers: can a gallery of 10,000 images be useful on its first day without writing 10,000
Markdown files, and still leave the owner with ordinary files when the app is gone?

**Prior art, checked on 13 Dec 2026.**

| Product | What we checked | Adopt | Avoid |
|---|---|---|---|
| Eagle | A library is a `.library` folder: a root `metadata.json` holds the folder tree; `images/<ID>.info/` holds each original, its thumbnail and a per-item `metadata.json` (name, tags, folder ids, annotation, rating, source URL) ([Eagle support](https://en.eagle.cool/support/article/what-is-the-library), [third-party description](https://www.theodorehq.com/muse/blog/posts/import-eagle-library)). The item API exposes `id`, `name`, `ext`, `width`, `height`, `url`, `annotation`, `tags`, `folders`, read-only `palettes`, `comments` with image rectangles or video times, `size`, `star` (0–5), `importedAt`, `modifiedAt`, and a `fields` option for partial loading; Eagle tells plugins to use `item.save()` rather than edit `metadata.json` ([Eagle item API](https://developer.eagle.cool/plugin-api/api/item)) | Fast gallery index, partial field loading, region and time comments, palettes, folders as virtual membership (one item in several folders, one file on disk) | Originals hidden in id-named folders; integration by mutating `metadata.json`; one proprietary library per app |
| mymind | Capture-first, automatic "mind tags", Smart Spaces built from search parameters, manual Spaces from a card or tag; no mass import ([mymind FAQ](https://mymind.com/faq)) | Capture without filing; saved searches as spaces | Meaning that exists only as a service's inference; no way in or out |

Eagle's on-disk layout is not a published specification; the facts above come from Eagle's support pages and
third-party descriptions. mymind's storage and export format could not be verified. Both inform the experience, not
a compatible disk format.

## 2. Packs and contracts

The app installs two passive packs, `org.plainkeep.pack.media` (`asset`) and `org.plainkeep.pack.collection`
(`collection`, `membership`), as listed in [Conventions §1.5](../spec/pkf-0.18-conventions.md). No code runs at
installation; the packs recommend modules by capability and install none. Every contract here is a **candidate**:
its fields are stated by Conventions §§5, 7 and it has no published version yet.

| Record | Representation | Implements | Notes |
|---|---|---|---|
| `asset` (kinds `image`, `video`, `audio`, `pdf`, `design`, `font`) | `asset-record` | `org.plainkeep.contract.asset` (candidate) | The owner's knowledge about one original |
| `collection` (arrangements `list`, `property`, `smart`, `annotated`) | `document` | `org.plainkeep.contract.collection` (candidate) | [Conventions §7.4](../spec/pkf-0.18-conventions.md) |
| `membership` | `document` | `org.plainkeep.contract.membership` (candidate) | Annotated membership: order, note, chosen crop |
| annotation (marker key `annotates`) | `document` | none: [Records §8](../spec/pkf-0.18-records.md) | A region or time comment with a selector (`xywh=`, `t=`) |

`org.plainkeep.contract.asset` (fields as Conventions §5 states them): required `file`; optional `title`, `kind`,
`media_type`, `bytes`, `file_sha256`, `file_policy`, `captured`, `source_url`, `rating` (integer 0–5), `tags`, and the
body. A transient asset record satisfies it read-only. Dimensions, duration, codec and palette are **not** contract
fields: they are derived values a consumer reads from the projection (§5).

An owner who already has a `reference` type with `source_url` and `stars` keeps it. The app reads it through a binding
(`plainkeep/bindings/reference-asset.json`, mapping `rating` ← `stars`); only uniquely reversible fields are writable
through the contract ([Contracts §5](../spec/pkf-0.18-contracts.md)).

**Eagle import mapping** (importer module, §3; the field rows are [Conventions §7.8](../spec/pkf-0.18-conventions.md)'s):

| Eagle item field | PKF | State class |
|---|---|---|
| original file | the original, copied byte-exact into the chosen arrangement (§5) | portable user data |
| `name`, `annotation` | record name, current text | portable user data |
| `tags`, `star`, `url`, `importedAt` | `tags`, `rating`, `source_url`, `saved` | portable user data |
| `folders` (virtual, an item in many) | one `property` collection per folder; each item lists it in `collections` | portable user data |
| `comments` (rectangle or video time; mapping staged) | annotation records with a selector (`xywh=` or `t=`) | portable user data |
| `width`, `height`, `size`, `palettes` | not imported; recomputed | rebuildable |
| thumbnails, `modifiedAt`, `id` | not imported; the Eagle id is kept as a namespaced external id (`eagle/<library>:<id>`) | portable semantic |

## 3. Module set

| Module | Kind | Trust class | Effects | State it keeps |
|---|---|---|---|---|
| `org.plainkeep.pack.media`, `org.plainkeep.pack.collection` | schema packs | declarative contribution | none | none |
| `org.plainkeep.module.capture` | importer | sandboxed | `propose` new records only | none |
| `com.example.gallery.import-eagle` (the app's own) | importer | sandboxed | `read` (scoped source stream of the `.library` folder), `propose` | import cursor, `operational-recovery` |
| `org.plainkeep.module.media` (part readers, EXIF) | extractor | first-party | `derive` | `rebuildable` |
| `com.example.gallery.thumbnail` | processor | trusted adapter (native media API) | `derive` | `rebuildable` |
| `org.example.image-palette` (third-party, [Module SDK §3.5](../engine/module-sdk-1.md)) | processor | sandboxed (Wasm component) | `derive` | `rebuildable` |
| `org.plainkeep.module.semantic-search` (images included) | processor (index) | first-party | `derive` | `rebuildable` |
| `org.plainkeep.module.ai-assist` (describe) | processor + language-model provider | first-party | `derive` suggestions, `egress` to one named provider | `rebuildable` |
| gallery app | view and host | product | `read`, `propose`, `publish` through the kernel | `device-preference` (layout, zoom) |

The palette extractor is the Module SDK's worked example, a third-party module, not a Core operation. Excerpt of its
`module.json` ([Module SDK §3.5](../engine/module-sdk-1.md) is authoritative):

```yaml
id: org.example.image-palette     # version 1.2.0, kind processor, runtime wasm-component, api "^1.0"
requires:
  contracts: [org.plainkeep.contract.asset@1]      # as the SDK example writes it
  capabilities: [record.read, asset.read, derivation.write, change.propose]
provides: { interfaces: [org.example.iface.palette-extract@1] }
inputs: { representations: [asset-record], media_types: [image/png, image/jpeg] }
outputs: [palette as derivation (rebuildable), colors as proposal (portable-data)]
triggers: [asset.created, asset.content-changed, manual]
network: none     # writes: propose
limits: { memory_mib: 128, input_mib: 64, wall_ms: 5000, concurrent_jobs: 2 }
```

The importer never writes into the Eagle library and reads it through a scoped source stream, so a running Eagle and
an import can coexist. Its reader is versioned against fixtures of real libraries, because the layout is not a spec.

## 4. Privileges

| Principal | Role | Grants (effective scope) | Agent mode |
|---|---|---|---|
| Owner | `administrator` | everything in the vault | — |
| Studio partner on a shared collection | `commenter` | read the shared closure; create `annotation` records in it | — |
| Palette, metadata, thumbnail, similar | module | `asset.read` on image media types; `derivation.write`; no network | — |
| Labels | module | `asset.read` on assets outside withheld areas; `egress` to one provider; suggestions only | — |
| An agent asked to "tag these" | `contributor` | read; propose property changes | `checked-edit` for a selection the owner named, else `branch` |

Model suggestions are derived values, separate from confirmed properties ([Records §3](../spec/pkf-0.18-records.md)).
When the owner accepts three of ten suggested labels and types two more, those five are written into the record and
survive removal of the labels module ([Module SDK §7](../engine/module-sdk-1.md)). Sharing a collection shares its
records; originals travel only when the sharing closure includes them explicitly ([Policy §6](../engine/policy-1.md)).

## 5. Physical representation and storage profile

**Three arrangements** ([Records §5](../spec/pkf-0.18-records.md)). The asset type note's `folder` chooses where new
records go: absent means adjacent `<file name>.md`, present means that folder.

```text
(a) adjacent records               (b) catalog and originals          (c) indexed originals, records on demand
Design/                            Catalog/                           Inspiration/
  Editorial/                         Swiss poster 1964.md               2019/IMG_0001.jpg … IMG_4120.jpg
    Swiss poster 1964.jpg          Originals/                           2024/… (10,000 images, no Markdown)
    Swiss poster 1964.jpg.md         2026/IMG_2231.jpg                  2024/IMG_7710.jpg.md  ← materialised
```

A record always names its original explicitly: `file: "[[Originals/2026/IMG_2231.jpg]]"`. Adjacency is a creation
convention and a discovery hint. If the original is moved without its link being rewritten, the link reports broken;
it is never re-attached to another file with the same name.

**The 10,000-image collection, arrangement (c).**

1. Opening indexes every eligible file without writing anything: path, raw SHA-256, size, media type.
2. The record API serves a **transient asset record** for each unmaterialised image: representation `asset-record`,
   locator = path plus raw hash, no id, `materialised: false`, properties derived from the bytes.
3. The first durable fact materialises a portable record (`Inspiration/2024/IMG_7710.jpg.md`) through one checked
   create. Durable facts: a rating, tag, caption or note; an annotation; membership in an annotated or shared collection
   that needs identity; a durable reference by id from another record. Viewing, thumbnailing, palette extraction and
   unaccepted suggestions never materialise.
4. Untouched images stay ordinary files. "Materialise all" is an explicit bulk operation with a preview (§6).

A plain manual collection whose `items` link straight to originals needs no materialisation: it is an ordinary link.

**Where each fact lives** (the ownership rule, [Records §3](../spec/pkf-0.18-records.md)):

| Information | Lives in |
|---|---|
| Title, caption, tags, rating, source, notes | the asset record's Markdown (only once materialised) |
| The original | the original file |
| Region and time comments | `annotation` records |
| Collection membership | `collection` `items` links, or `membership` records |
| Dimensions, EXIF, duration, palette, perceptual hash | the rebuildable index, unless the owner promotes a value |
| Thumbnails, previews, unaccepted label suggestions | derived cache, keyed by derivation key ([Runtime §5](../engine/runtime-1.md)) |
| Import cursor, pending jobs | operational state, outside the vault |

**Per level.** Sizes are assumptions for planning (10,000 originals averaging 3 MB; 2,000 materialised records of
about 1 KB; two thumbnail sizes totalling about 60 KB per image), not measurements; the M1 investigation measures them.

| Level | Store | Markdown records | Originals | Index and derived |
|---|---|---|---|---|
| A0 | folder | ordinary files; Obsidian shows them | ordinary files | none |
| A2–A3 | `folder` profile ([Storage §3](../spec/pkf-0.18-storage.md)) | in the folder | in the folder or a declared root | device SQLite (one row per asset, about 10,000 rows); thumbnail cache about 0.6 GB in device state, never in the inventory |
| A4 | `folder` on the node, carried by the person's carrier | same bytes | same, or a declared root bound on the node | the node builds thumbnails and palettes; the laptop rebuilds its own cache on demand |
| A5 | `postgres-object` | `.md` files ≤ 8 MiB as database rows by the placement rule (about 2 MB) | content-addressed bucket objects (about 30 GB) | projection rows; thumbnails under a derived object prefix, excluded from take-out ([Storage §10](../spec/pkf-0.18-storage.md)) |
| A5 edge (experimental) | `edge-object` | chunked rows in the vault's Durable Object | R2 objects | optional D1 projection |

## 6. API usage

| Operation | Read mode | Use |
|---|---|---|
| `org.plainkeep.op.query@1` with a field projection | `eventual` | The gallery grid: 200 items per page, only `title`, `rating`, `tags`, thumbnail reference; no bodies or originals loaded |
| `org.plainkeep.op.read_part@1` | `current` | One region, one video range, one PDF page |
| `org.plainkeep.op.derive@1` | `at-revision` | Ask for a palette or preview of a pinned asset revision |
| `org.plainkeep.op.preview@1`, `submit@1` | `current` | Rate, tag, caption: one checked plan that materialises the record and sets the values |
| `com.example.gallery.materialize@1` (the app's registered operation, [Application API §6](../engine/application-api-1.md); not a Core operation) | `current` | Bulk materialisation ([Records §5](../spec/pkf-0.18-records.md)): a preview listing every record, path and collision; nothing written until the person confirms |
| `org.plainkeep.op.explain@1` | `eventual` | Why an image is "similar": method, derivation key, score |
| `org.plainkeep.op.export@1` | `at-revision` | A shared collection as a self-contained archive |

A `smart` collection is a saved view ([Query §7](../spec/pkf-0.18-query.md),
[Conventions §7.5](../spec/pkf-0.18-conventions.md)), in the collection's body or as an artifact such as
`plainkeep/views/five-star-typography.view.json`, with the presentation hint `gallery`:

```json
{"pkf_query": 1,
 "where": {"and": [{"field": "type", "eq": "asset"},
                   {"field": "rating", "eq": 5},
                   {"has_tag": "typography"}]}}
```

A terminal shows the same view as a list. Obsidian gets a compiled `.base` where the predicates are supported.

## 7. Offline behaviour

The desktop app works fully offline: index, gallery, edits and local modules. The browser extension reaches the app
through native messaging; with neither app nor node running, the extension holds the capture and says it is not saved.
The labels module waits for its provider; there is no fallback to another remote. At A5 the web client's cache is
best-effort and never the only copy ([Collaboration §12](../spec/pkf-0.18-collaboration.md)).

## 8. Take-out result

```text
Design/ Catalog/ Originals/ Inspiration/   every original, byte-exact, at its path
  *.md                                     every materialised record, byte-exact
Collections/*.md                           manual collections and memberships
Annotations/*.md                           region and time comments
plainkeep/types/ contracts/ bindings/ views/ identity/   the pack's artifacts, saved views, external-id resolutions
```

Not included: thumbnails, palettes, perceptual hashes, embeddings and unaccepted suggestions (all rebuildable or
discardable); import cursors and pending jobs (the recovery package, [Transfer §6](../spec/pkf-0.18-transfer.md)).

## 9. What it proves

- Records on demand (R159, R173): a large collection is useful without generating sidecars, and every durable fact
  the owner adds has one portable home.
- Partial loading through the record API (R170): a gallery never instantiates 10,000 bodies.
- A third-party-shaped sandboxed module (R217–R219) adds value with no network and no portable writes.
- State classes (R221): accepted labels survive the removal of the module that suggested them.
- Milestone **M4**; the real 10,000-image investigation starts at **M1** and decides sidecar policy, preview cache and
  catalog indexing. Benchmark vault row: 10,000 design assets.
