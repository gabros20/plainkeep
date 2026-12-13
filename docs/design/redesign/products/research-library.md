---
doc: product-research-library
title: "Product · Research library"
kind: product
status: staged
date: 2026-12-13
---
# Product · Research library

**Status:** staged design; nothing here has run · **Date:** 13 Dec 2026 · **Part of:** [Core r18 §14](../engine/core-r18.md) · **New in 0.18**; replaces the PDF path of the ingestion sketch in [Page 36](../pages/36-every-level.html)

**See also:** [Products](README.md) · [Records §8](../spec/pkf-0.18-records.md) · [Records §10](../spec/pkf-0.18-records.md) · [Conventions §2](../spec/pkf-0.18-conventions.md) · [Conventions §5](../spec/pkf-0.18-conventions.md) · [Runtime §4](../engine/runtime-1.md) · [Runtime §6](../engine/runtime-1.md) · [Bookmarks](bookmarks.md) · [Page 39 · Decisions](../pages/39-review-response.md)

## 1. Purpose and users

A reference manager in the manner of Zotero: papers, books and articles as bibliographic records with their PDFs,
annotations, reading notes and citations into the owner's wiki. One researcher, optionally a group sharing a reading
list. Its main journey is the processing runtime's end-to-end acceptance test (§6).

**Prior art** ([Zotero data directory](https://www.zotero.org/support/zotero_data),
[attaching files](https://www.zotero.org/support/attaching_files), checked 13 Dec 2026). Zotero keeps item metadata,
notes and tags in `zotero.sqlite`; stored attachments in `storage/<8-character key>/`; a recreatable full-text index in
`fulltext.sqlite`. Linked files stay at their original location, are not synced and cannot be used in group libraries.
Zotero warns that export is not a backup: it resets Date Added and breaks citation links.

| Adopt | Avoid |
|---|---|
| Separate bibliographic record, stored attachment and linked original | Pretending a linked original is available on every device |
| Full-text index as rebuildable | Metadata only inside an application database |
| Snapshots of web pages as kept originals | A take-out that changes dates and citation identities |

## 2. Packs and contracts

There is no research pack. The product installs `org.plainkeep.pack.knowledge` (sources, reading notes) and
`org.plainkeep.pack.collection` (reading lists), which depends on `org.plainkeep.pack.media` for `asset`
([Conventions §1.5, §7.7](../spec/pkf-0.18-conventions.md)). Contracts marked (candidate) have stated fields and no
published version yet.

| Record | Representation | Contract | Pack |
|---|---|---|---|
| `source` (kinds `paper`, `book`, `article`, `podcast`) | `asset-record` when it has a stored original, else `document` | `org.plainkeep.contract.source` (candidate) | knowledge |
| annotation (any note with the marker key `annotates`) | `document` | none: [Records §8](../spec/pkf-0.18-records.md) defines it on the Web Annotation model | — |
| `note` (kinds `research`, `claim`) | `document` | `org.plainkeep.contract.page` (candidate) | knowledge |
| `collection` (kind `list`: reading lists) | `document` | `org.plainkeep.contract.collection` (candidate) | collection |

A research source uses the `source` fields (`title`, `kind`, `creators`, `url`, `captured`, `status`, `file`) plus
`published` and `citekey` (`unique`), with DOI, ISBN and arXiv ids as namespaced `external_ids`. No separate
bibliographic contract exists in 0.18; journal, volume, issue and pages are local properties of the owner's `source`
type. Export to CSL-JSON is a module's; its field mapping is staged until checked against the CSL-JSON schema. An
example record (the work, authors and identifier are fictitious):

```markdown
---
type: source
kind: paper
title: "Owning your files"
creators: ["Author, A.", "Author, B."]
published: 2019
citekey: author2019owning
external_ids: ["doi:10.5555/example.0001"]
file: "root:files/Research/2019/owning-your-files.pdf"
file_sha256: 3b9e…
captured: 2026-12-04T18:02Z
status: reading
---
## Notes
Read for the take-out argument. Compare with [[Wiki/Owner can leave]].
```

The PDF is a **linked** file in the declared `files` root, unavailable (and reported so) where the root is not bound,
or a **stored** file in the vault. An annotation names its target and a selector in the text form of
[Records §8](../spec/pkf-0.18-records.md), with the target's raw hash as revision evidence:

```markdown
---
annotates: "[[Sources/Owning your files]]"
selector: "page=4"
quote: "the files outlive the application"
quote_prefix: "we argue that "
quote_suffix: ", and"
target_sha256: 3b9e…
motivation: commenting
---
The core claim our invariant 1 rests on.
```

Wiki pages cite sections with the citation line of [Conventions §2](../spec/pkf-0.18-conventions.md); writing a citation
to a source without an id gives it one in the same plan.

## 3. Module set

| Module | Kind | Trust class | Effects |
|---|---|---|---|
| `org.plainkeep.pack.knowledge`, `.media`, `.collection` | schema packs | declarative contribution | none |
| `org.plainkeep.module.capture` | importer | sandboxed | `propose` a new source with its PDF |
| `org.example.module.import-zotero` (third-party; a conversion could also join `interop`) | importer | sandboxed | `read` a copy of `zotero.sqlite` and `storage/` taken while Zotero is closed; `propose` |
| `org.plainkeep.module.pdf-text` | extractor | sandboxed | `derive`: the text layer per page when it has 40 or more characters |
| `org.plainkeep.module.vision-ocr` (Apple Vision) or another `org.plainkeep.iface.ocr@1` provider | extractor | trusted adapter (native) or sandboxed | `derive` for pages without a text layer |
| `org.plainkeep.module.ai-assist` | processor + language-model connector | sandboxed | `derive`, `propose` summaries and topic links, `egress` to one provider |
| `org.plainkeep.module.knowledge` (`org.plainkeep.iface.citation-write@1`) | processor, validator | first-party | `propose` citation lines; mint a target id as a verified step |
| `org.plainkeep.module.full-text-search`, `semantic-search` | processor (index) | first-party | `derive` |

The recipe is Runtime's worked example ([Runtime §4](../engine/runtime-1.md), `pkf-recipe/1`): a recipe id in
reverse-DNS form (`org.example.research-ingest`, version `1`, file `org.example.research-ingest.recipe.json`), not a
Core operation. Its steps name interfaces: `text` (`org.plainkeep.iface.document-extract@1` on the original), `pages`
(`org.plainkeep.iface.ocr@1`, optional, per page with under 40 characters of text layer), `summary`
(`org.plainkeep.iface.text-summarize@1`, output a proposal), `search` (`org.plainkeep.iface.search-index@1`) and
`embedding` (`org.plainkeep.iface.embedding-generate@1`, optional). The runtime binds implementations and checks grants; the recipe
cannot grant a hosted model access.

## 4. Privileges

| Principal | Role | May |
|---|---|---|
| Owner | `administrator` | everything |
| Research assistant agent | `contributor`, `read` and `branch` modes | read sources, propose summaries and citations, propose a restructured wiki page as a branch |
| Reading-group member | `commenter` on one reading list's closure | read records, add annotations; PDFs only if explicitly included |
| ai-assist | module | read text of sources outside withheld areas; egress to one named provider |

Privacy follows derived data: a summary, embedding or citation can disclose its source, so it carries the source's
policy. When provenance is uncertain, remote release fails closed; local processing still runs.

## 5. Physical representation and storage profile

```text
Sources/Owning your files.md              source record (asset-record; file in root "papers")
Annotations/Owning your files – p4.md
Wiki/Owner can leave.md                   wiki page with citation lines
Reading lists/Storage.md                  manual collection
~/Papers/2019/owning-your-files.pdf       declared root "papers": original, sealed by file_sha256
```

| Information | Lives in | State class |
|---|---|---|
| Bibliographic fields, status, notes | the source record | `portable-data` |
| The PDF | the original file (vault or declared root) | `portable-data` |
| Annotations, accepted summaries, citations | records and sections | `portable-data` |
| Extracted text, OCR | derived cache; a retained or edited text becomes a portable derived section with provenance in its fence | `rebuildable`, then `portable-data` |
| Proposed summaries and links | `plainkeep/proposals/` | `portable-semantic` |
| Job state, effect receipts | runtime | `operational-recovery` |
| Full-text and vector index | projection | `rebuildable` |

Per level: A0, PDFs and records are plain files; a missing root is `external-unavailable`, its seal unverified, not
broken. A2–A3, the `folder` profile with the root bound per device. A4, the node binds the root and runs extraction.
A5 (`postgres-object`), the root's referenced PDFs are captured as bucket objects and remapped on take-out
([Transfer §4](../spec/pkf-0.18-transfer.md)); records are database rows.

## 6. API usage, and the acceptance journey

| Step ([proposal §7.6](../pages/39-design-proposal.md)) | Operation | Read mode | Where the result lives |
|---|---|---|---|
| 1. Save a PDF from the phone | `org.plainkeep.op.import@1` via the capture-only surface | — | the original and a new source record |
| 2. Extract text locally | `org.plainkeep.op.enqueue@1` (recipe), `jobs@1` | `at-revision` | derived cache, keyed by derivation key |
| 3. Searchable | search provider | `eventual` | projection |
| 4. A model proposes a summary and three topic links | `org.plainkeep.op.propose@1` | `current` | proposals |
| 5. Accept two links, edit the summary | `org.plainkeep.op.review@1`, then `submit@1` | `current` | the source record; the summary is now authored, with a derivation relationship |
| 6. An agent cites page 4 in the project wiki | `org.plainkeep.op.propose@1` (citation line) | `current` | the wiki page |
| 7. A new extractor version changes the text | `org.plainkeep.op.derive@1` | `at-revision` | a new derivation key, because the module digest changed |
| 8. Affected citations are flagged; the edited summary is kept | `org.plainkeep.op.query@1` for drift | `current` | citation drift states; nothing overwritten |
| 9. Take the vault back to a folder | `org.plainkeep.op.export@1` | `at-revision` | a folder (§8) |
| 10. Everything still usable without the service | — | — | PDF, source, edited summary, citations, provenance |

## 7. Offline behaviour

Reading, annotating and citing work offline everywhere. Extraction runs locally where a local extractor exists;
summaries wait for their provider. A phone capture with no node reachable stays on the phone until acknowledged. A
declared root that is not mounted makes its PDFs unavailable, never missing.

## 8. Take-out result

```text
Sources/ Annotations/ Wiki/ Reading lists/    records, byte-exact
roots/papers/2019/owning-your-files.pdf       captured root files, remapped on restore
plainkeep/types/ contracts/ bindings/ views/ proposals/ identity/
```

Accepted summaries and edited texts travel with their provenance. Not included: extracted text never retained, OCR
output, indexes and embeddings (rebuildable), job state (recovery package).

## 9. What it proves

- Capture before processing; a failed or upgraded extractor never loses the original or a human correction (R223).
- Provenance and derivation keys detect that a new extractor changed meaning (R175, R177).
- Selectors keep annotations and citations tied to revisions and report drift.
- Milestone **M5** (processing runtime); the journey above is its proof. Benchmark vault: 500 research PDFs.
