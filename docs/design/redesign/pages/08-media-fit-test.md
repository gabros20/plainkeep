---
doc: page-08
title: "Page 08 · Media fit test"
kind: test
status: record
folded_into: [pkf-0.3]
date: 2026-11-25
page: https://claude.ai/artifact/WQEtTTuzh53CMrhWsskQR6
---
# Page 08 · Media fit test

**Status:** record, folded into [PKF 0.3](../spec/pkf-0.3.md) · **Date:** 25 Nov 2026

**See also:** [this page as a page](https://claude.ai/artifact/WQEtTTuzh53CMrhWsskQR6) · [PKF 0.2](../spec/pkf-0.2.md) · [Core r2](../engine/core-r2.md)

Rules 1–10 are folded into [PKF 0.3](../spec/pkf-0.3.md), with the seal corrected after the [first review](10-review-response.md). Prototype and tests: `proto/media/` (22 tests, all pass).

## 1. Question

Can the format, the core and its modules hold everything a bookmarking app like mymind keeps
(images, videos, PDFs, posts, articles, products, voice memos, meeting recordings with transcripts,
Excalidraw, tldraw and JSON Canvas boards, SQLite files) and stay Obsidian-compatible, with custom
app views on top?

## 2. Answer

Yes. The structure holds: every thing is still a Markdown record with a flat header, filed by type
and connected by links. A binary thing becomes **a record plus its file**: the record (a "card")
carries properties, your notes and extracted text; the file sits beside it with the same name.

The current spec (0.2) is not enough as written. Run against the test vault, it reports 23 broken
links and 5 false "source changed" errors. It has no way to link to a file, it seals whole bodies so
you cannot add notes or highlights to a saved article, its slug rule rejects Excalidraw files (and
its own conflict file names), and it cannot see links inside a canvas. Ten additions fix all of it
(§5). After them the same vault is clean, with two expected warnings (`.tldr` and `.sqlite` need an
Obsidian plugin to open).

The engine needs no new layer. It needs part readers (a new module capability), more extractor
kinds, file operations and binary rules in sync (§6).

## 3. What mymind does, and where each piece lives

From mymind.com, 2026-11-25.

| mymind feature | Format | Engine | App view |
|---|---|---|---|
| Save anything with one click (extension, share sheet) | `source` record + twin file | capture module turns a host bundle (URL, HTML, selection, files) into records | share sheet, extension |
| Knows if a link is an article, product, book or recipe | `kind` with kind-scoped properties (`price @product`) | ai-assist classifies; extractor reads page metadata | card layout per kind |
| Reader mode | article snapshot in sealed `## Content` | readability extractor | reader |
| AI summaries | derived `## Summary` section | ai-assist (language model) | card, reader |
| AI tags, no manual filing | `tags` (free facets), written by a process | ai-assist rule in apply mode, journaled | filter chips |
| Search by colour, brand, date, text in images | derived `colors`, `brand`, `captured`, `## Text in image` | search module facets; OCR and vision extractors | search |
| Smart Spaces (auto-sorting collections) | `map` of kind `space` holding an Obsidian Bases block | engine evaluates the same filter subset | grid of a space |
| Bidirectional links | wikilinks, typed relations | graph; part readers add links from boards | backlinks panel |
| Serendipity (resurface old things) | nothing new: keep/forget writes `status` or deletes | upkeep module adds a "resurface" queue; what you viewed is local view state | serendipity |
| Top of Mind | a topic map listing what is pinned | none | pinned strip |
| Notes and Focus Mode | `note`, `capture` | operations | editor |
| Synced, private | the vault is the data; no account | sync module, binary rules (§6) | none |

## 4. How each kind of thing is stored

Paths follow the type's path template. "Sealed" means it never changes after capture.

| Thing | On disk | Obsidian | Searchable text |
|---|---|---|---|
| Image | `sources/image/2026/brutalist-poster.md` + `brutalist-poster.png` | opens and embeds the image natively | notes, OCR text (`## Text in image`) |
| Online video | `local-first-talk.md` + thumbnail `local-first-talk.jpg`; body embeds the YouTube URL | embeds the player | transcript from captions (sealed) |
| Local video | `kitchen-timelapse.md` + `.mp4` (sealed by `file_sha256`) | plays natively | notes |
| PDF | `attention-is-all-you-need.md` + `.pdf` | opens natively | extracted text (sealed `## Content`), highlights, notes |
| Social post | `llm-wiki-post.md` + `llm-wiki-post-1.png`, `-2.png` | renders text and images | post text (sealed) |
| Article | `local-first-software.md` + inline image twin | readable Markdown | snapshot (sealed), highlights (append-only), summary (derived), notes |
| Product | `ergonomic-chair.md` + `.jpg`; `price`, `currency`, `brand` | properties panel shows them | notes |
| Meeting recording | `design-review-...-recording.md` + `.m4a`; transcript lines end in `^t0009` anchors | plays natively; `[[rec#^t0009]]` links to the line | transcript (sealed) |
| Meeting | `meetings/2026/2026-11-20-design-review.md`: attendees, decisions, actions, `recording:` link | plain note | everything |
| Voice memo | `captures/2026/voice-...md` + `.m4a`, status `inbox` | plays natively | transcript |
| Excalidraw | `drawings/system-sketch.excalidraw.md`: the plugin's own Markdown, PKF keys added to its header | opens with the Excalidraw plugin; plain Markdown without it | text elements and their links |
| tldraw | `drawings/board-flow.md` + `board-flow.tldr` | needs the tldraw plugin (which itself stores Markdown) | text shapes, via a part reader |
| JSON Canvas | `canvases/research-map.md` + `research-map.canvas` | opens natively | text nodes, group labels, edge labels, via a part reader |
| SQLite | `datasets/reading-log.md` + `.sqlite`; `tables` derived | needs a plugin to open the file; the card is plain Markdown | schema, via a part reader |
| Unowned image | `attachments/whiteboard-photo.jpg`, embedded in the meeting | embeds natively | none |
| Smart Space | `maps/inspiration.md` with a ` ```base ` block (cards view) | renders as a card grid natively | none |

Where extracted things live. **If a person or another tool would want it, it goes in the vault**
(transcripts, OCR text, summaries, colours, page counts). **If only the engine needs it, it goes in
`.pk/`** as rebuildable state (thumbnails, previews of PDFs and videos, waveforms, embeddings).

## 5. What the format needs (proposed for 0.3)

Each rule was added because a test failed without it.

| # | Rule | Why (test) |
|---|---|---|
| 1 | **Assets.** A non-Markdown file in the vault is an asset, not a record. A link whose target has a file extension other than `.md` resolves to an asset by file name. Asset names are unique, like slugs. | 0.2 resolves links only to slugs: 23 broken links |
| 2 | **Twins.** An asset a record owns sits beside it, named `<slug>.<ext>` or `<slug>-<n>.<ext>`, so a move or rename takes both. Unowned assets live in `attachments/`. | rename test |
| 3 | **`file` datatype** (a link to an asset) and the properties `file`, `media_type`, `bytes`. | grid, lint |
| 4 | **Captured originals are sealed, working files are not.** `file_sha256` seals a captured original (photo, PDF, recording). A canvas, drawing or database is meant to change and has none; sync tracks its versions. | renaming rewrote the canvas and broke its hash |
| 5 | **Sealed sections.** A type lists `sealed: [Content, Transcript]`; `sha256` covers only those sections, so notes and highlights can change. Replaces "a source body MUST NOT change". | 5 false "source changed" errors |
| 6 | **Derived properties and sections.** A type lists `derived: [colors, duration, "## Summary"]`: a process may rewrite them; in a merge either side is accepted, never a conflict. | merge test |
| 7 | **Kind-scoped properties.** `"price: number @product"`: valid only for those kinds. Kinds stop needing their own types just to carry a few fields. | product price on an image is rejected |
| 8 | **Block anchors.** `[[slug#^id]]` targets the line ending in ` ^id` (Obsidian's block reference). Transcript lines carry timestamp anchors, so evidence can cite a moment and a player can seek to it. | evidence cites `#^t0009`; a wrong anchor is reported |
| 9 | **Slug suffixes.** A type may allow one dotted suffix (`drawing`: `.excalidraw`), so files written by plugins keep their names. | 0.2 rejects `system-sketch.excalidraw` |
| 10 | **Conflict names that are valid slugs:** `<slug>--conflict-<replica>-<yyyymmddthhmm>`. | 0.2's own `<slug>.conflict-…T…` breaks its slug rule |

Also: §11 "tags MUST NOT encode type" becomes SHOULD NOT, because plugins write tags such as
`excalidraw` that you do not control. Links inside parts (rule 1 plus the part readers in §6)
count as the record's links; the format lists the part formats whose links count: JSON Canvas 1.0
file nodes and wikilinks in its text nodes.

## 6. What the engine needs

| Area | Change |
|---|---|
| Kernel: index | Track assets (path, size, mtime, hash on demand) and which record owns each. |
| Kernel: graph | Accept links from **part readers**, a new module capability: `reads_files: [".canvas"]`, `read(bytes) -> links, text, errors`. First-party readers: JSON Canvas, tldraw, SQLite schema, Excalidraw (pure JSON form). |
| Kernel: operations | `put_file` with a base hash (a canvas view saving its JSON); `rename` moves twins and rewrites every link and canvas path that points at them. |
| Providers: extractor | Becomes `extract(bytes, media_type) -> text, segments, metadata`. Kinds: OCR, speech to text with timestamps and speakers, PDF to Markdown, HTML readability, media probe (duration, size), vision (colours, labels), schema readers. |
| Module: capture | New. Takes a bundle from the host (URL, HTML, selection, files, screenshot) and writes a source record with twins; extraction runs after, in the background. Capture happens in the host (browser extension, share sheet), which sees what you see, so no fetcher runs on a server. |
| Module: media | New. Thumbnails and previews in `.pk/` (rebuildable); runs extractors and applies their derived output. |
| Module: search | Facets on properties (colour distance, brand, dates); indexes part text; image embeddings through the embedding provider. |
| Module: sync | Binary assets move whole, by content hash, in chunks; they are never merged; two-sided changes produce a conflict sibling asset and record. Large files can stay remote and download on demand. A SQLite file is copied only when closed (no `-wal`). |
| Module: upkeep | A "resurface" queue for old cards (Serendipity). |

## 7. App views on one core

Every view reads through the core and writes through operations, so the editor, the grid and the
canvas stay consistent and Obsidian or an agent can work on the same folder at the same time.

| View | Reads | Writes |
|---|---|---|
| Grid (the mymind wall) | records of a space, `card_image` (own image, thumbnail or first embed; generated preview from `.pk/` otherwise) | `set` tags, status |
| Reader | sealed `Content`, highlights | append to `Highlights`; edit `Notes` |
| Player + transcript | twin audio or video, transcript lines with `[hh:mm:ss]` and anchors | cite a moment as evidence |
| Canvas | the `.canvas` twin | `put_file`; dropping a card adds a file node |
| Drawing | the Excalidraw record or `.tldr` twin | body or `put_file` |
| Dataset browser | the `.sqlite` twin, read-only | none |
| Editor (focus mode) | notes, captures | operations |
| Serendipity | upkeep's resurface queue | keep or forget |
| Spaces sidebar | `space` maps | create a space |

## 8. Test evidence

`python3 proto/media/test_media_fit.py -v`: 22 tests, all pass. The fixture builder makes real
files: images, video and audio with ffmpeg, the meeting and voice memo as real speech with macOS
`say`, the PDF by hand, the database with sqlite3.

- **Format02 (4 tests):** the gaps are real: links to files broken, notes and highlights break the
  source hash, the slug rule rejects Excalidraw and conflict names, canvas links are invisible.
- **Format03 (10 tests):** the vault is clean under the proposed rules; every file opens in Obsidian
  or is flagged; headers stay flat; originals are sealed and working files are not; highlights and
  notes leave the seal intact while a content edit breaks it; kind-scoped properties; block anchors;
  JSON Canvas validity; the Excalidraw file keeps the plugin's shape.
- **Engine (8 tests):** backlinks reach a note from a canvas, an Excalidraw drawing, a tldraw board,
  a meeting and a map; search finds text in an image, a video transcript, a meeting transcript, a
  voice memo, a canvas label, a tldraw shape and a database schema; the Smart Space evaluates to the
  three visual cards; the grid has an image for visual cards and needs generated previews for PDF,
  local video and audio; a cited transcript moment yields a seek time; the dataset header matches
  the file; a rename moves the twin and rewrites the drawing and canvas; derived keys merge without
  conflict; a binary conflict leaves a valid vault and reports the unreadable copy.

## 9. Not tested

- **Extraction quality.** OCR text, transcripts and summaries are written into the fixture as an
  extractor would write them; no OCR or speech model ran.
- **Obsidian rendering.** Checked against Obsidian's documented formats and Bases syntax, not opened
  in the app. Open the fixture as a vault to confirm, especially: the cards view's `image:
  note.file` key, that the Excalidraw plugin keeps the added `type`, `id` and `kind` keys when it
  saves, and canvas backlinks (a third-party article says Obsidian 1.12 counts them).
- **tldraw.** The `.tldr` file has the right outline but was not opened in tldraw.
- **Scale.** Twins double the file count; 50k cards means about 100k files. Index speed at that size
  is a Rust-prototype question.
- **Git.** Large videos do not belong in git; the sync module, or git LFS, has to carry them.

## 10. Decisions this raises

1. Twins beside the record (recommended, tested) or one package folder per card.
2. Adopt the Bases filter syntax for saved views (Obsidian renders it, the engine evaluates a
   subset), or define a PKF filter grammar and generate Bases from it.
3. Whether the format lists part formats (JSON Canvas, tldraw, SQLite) or only says "part readers
   may contribute links".
4. Whether a meeting is its own type (as tested) or a kind of journal entry.
