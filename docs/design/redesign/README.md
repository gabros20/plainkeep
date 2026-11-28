# Plainkeep redesign · Design Map

Page: [Plainkeep · Design Map](https://claude.ai/artifact/JCivTMKVEA1yp55co948FB) · this file is the same map as text.

**Start here: [Page 22 · Format 0.9](https://claude.ai/artifact/AvudTqbm7uT8AWDRrqTUir).** Then [Page 21 · Real-world test run](pages/21-real-world-tests.md) and the specs it changed: [PKF 0.9 · Plainkeep Format specification](spec/pkf-0.9.md) and [Core r9 · plainkeep-core engine design](engine/core-r9.md).

## Latest versions

| Series | Latest | Older, kept |
|---|---|---|
| Format spec | [PKF 0.9 · Plainkeep Format specification](spec/pkf-0.9.md) · explained on [Page 22 · Format 0.9](https://claude.ai/artifact/AvudTqbm7uT8AWDRrqTUir) | PKF 0.8 to 0.1; PKF 0.4 also as a page: [PKF 0.4 · Full text](https://claude.ai/artifact/EoPXQWAUJ1C1Ace4qGeSBR) |
| Engine design | [Core r9 · plainkeep-core engine design](engine/core-r9.md) | Core r8 to r0 |
| Pages | [Page 22 · Format 0.9](https://claude.ai/artifact/AvudTqbm7uT8AWDRrqTUir) | Pages 01 to 21 |

## How docs are named

Three series. Each has one file pattern, one title pattern and one place in the folder.

| Series | File | Title (in the file and on the page) | New version |
|---|---|---|---|
| Format spec | `spec/pkf-X.Y.md` | `PKF X.Y · Plainkeep Format specification` | next file: `pkf-0.10.md` |
| Engine design | `engine/core-rN.md` | `Core rN · plainkeep-core engine design` | next file: `core-r10.md` |
| Pages | `pages/NN-slug.html` and/or `pages/NN-slug.md` | `Page NN · Title` | next number: `24-slug` (`23-review-response` answers Page 23) |

Rules:
- **One file per version.** A new spec version or engine revision is a new file. The old one is kept and marked superseded; nothing is overwritten.
- **Pages are numbered in the order they were made.** A new number is a new page, not a new version of an old one. A `.md` and an `.html` with the same name are the same page as text and as a page. A page number may hold a pair: `NN-codex-review.md` (the review, verbatim) and `NN-review-response.md` (the decision record).
- **Every format version gets an explainer page** named `NN-format-X.Y.html` (Pages 13, 14, 16, 18 and 20). Engine revisions are explained inside those pages and in the engine file itself.
- **The artifact title is the file's title** with `Plainkeep · ` in front: `Plainkeep · Page 16 · Format 0.6`, `Plainkeep · PKF 0.4 · Full text`, `Plainkeep · Design Map`. No other names.
- **Every `.md` starts the same way**: frontmatter (`doc`, `title`, `kind`, `status`, `superseded_by` or `folded_into`, `supersedes`, `date`, `page`), the title, one **Status** line, and one **See also** line.
- **Every page starts and ends the same way**: a kicker `Plainkeep · <id> · <kind> · <date> · <status>`, and a closing **Pages** section with the Design Map, the previous and next page, what replaced it, and the current format page.
- **Status** is one of: `current`; `superseded by X`; `record`, for a review, decision or test whose results were folded into later versions (a record does not go out of date); `staged`, for decisions made but not yet tested or folded.
- **Kinds**: `spec`, `engine`, `proposal`, `explainer`, `test`, `review`, `decision`.
- Renamed files are listed in [rename-map.tsv](rename-map.tsv).

## Current, in reading order

1. **[Page 23 · Fifth review (Codex, verbatim)](pages/23-codex-review.md)** (open). The fifth Codex review, of the foundation: the format's structure, topology and ontology, adopt-and-forget fitness, the LLM-wiki pattern and the engine split. Verdict: yes, with changes. Files: `pages/23-codex-review.md`.
2. **[Page 23 · Foundation review (Fable, verbatim)](pages/23-fable-review.md)** (open). A first, independent review by Fable 5.2 from the same brief. Verdict: yes, with changes; cut tables, managed sync and live transitions from the foundation. Files: `pages/23-fable-review.md`.
3. **[Page 22 · Format 0.9](https://claude.ai/artifact/AvudTqbm7uT8AWDRrqTUir)** (current). The format explained: what the real hosts showed and what changed, with the measured result for each fix; where device state lives; measured editor rows; and the changes from 0.8. Files: `spec/pkf-0.9.md`, `engine/core-r9.md`.
4. **[PKF 0.9 · Plainkeep Format specification](spec/pkf-0.9.md)** (current). The specification: PKF Files with its normative grammar (Appendix A), six profiles and a checked type library, the tables schema (Appendix B), transitions and backups, and §24, the changes from 0.8. Files: `spec/pkf-0.9.md`.
5. **[Core r9 · plainkeep-core engine design](engine/core-r9.md)** (current). The engine: durable plans with directory syncs, applied-but-unconfirmed, stable inventories, carrier-mode sync with iCloud and git rules, the plugin's verified safety contract, the web host, the editor API and the log wire format. §16 lists the changes from r8. Files: `engine/core-r9.md`.
6. **[Page 21 · Real-world test run](pages/21-real-world-tests.md)** (record). The real-world test run: 52 findings from Obsidian, an iPhone, iCloud, Linux power loss, git, vim, Typora, Cursor and Safari, each with its fix and where it landed, and what is still untested. Files: `pages/21-real-world-tests.md`.
7. **[Page 19 · Response to the fourth review](pages/19-review-response.md)** (record). The fourth review distilled, the decisions R13–R25, and what six prototypes found and changed. Files: `pages/19-review-response.md`, `pages/19-codex-review.md`.
8. **[Page 17 · Response to the third review](pages/17-review-response.md)** (record). The third review's five root causes and twelve redesigns, with their tests. Files: `pages/17-review-response.md`.
9. **[Page 12 · Names and layers](https://claude.ai/artifact/1wuzApWwNDhX5fMy3LgMCH)** (current). The big picture: the format, the engine (plainkeep-core, in Rust) and the products, with the boundary rule, the hosts and the packages.
10. **[Page 04 · The working loop](https://claude.ai/artifact/288MvgXdYJR4Y2St5C7YwR)** (current). How the system behaves, built and tested: atomic notes, gates, freshness, review, scheduling, the two-model test.
11. **[Page 11 · Verification run](https://claude.ai/artifact/Fjr7WHHfHXTbskYbdJTZN7)** (record). The seven unverified items, built and tested: SQLite on iOS, the real Obsidian app, Rust speed, two Macs syncing offline, real OCR and speech, the module sandbox.

## Everything, in the order it was made

| # | Made | Kind | Item | Files | Status |
|---|---|---|---|---|---|
| 1 | 24 Nov | page | [Page 01 · Ten shelves](https://claude.ai/artifact/VNMUxEEP8d643wio5PdokL) | [01-ten-shelves.md](pages/01-ten-shelves.md) · [01-ten-shelves.html](pages/01-ten-shelves.html) | Superseded by Page 02. Dropped: filing by purpose; 27 of 37 real notes had more than one defensible home. |
| 2 | 24 Nov | page | [Page 02 · Folders hold facts](https://claude.ai/artifact/A5D7q9yVTGN3xW9kL6EoQy) | [02-folders-hold-facts.md](pages/02-folders-hold-facts.md) · [02-folders-hold-facts.html](pages/02-folders-hold-facts.html) | Superseded by Page 03. Kept: path as a lookup, flat headers, status as a property, the board as a view. |
| 3 | 25 Nov | page | [Page 03 · Everything is a record](https://claude.ai/artifact/9wk8YxxyVdmNzUGp3rXnoP) | [03-everything-is-a-record.md](pages/03-everything-is-a-record.md) · [03-everything-is-a-record.html](pages/03-everything-is-a-record.html) · [03-everything-is-a-record-check.py](pages/03-everything-is-a-record-check.py) | Superseded by Page 05. Kept: records, collections, types, kinds. |
| 4 | 25 Nov | page | [Page 04 · The working loop](https://claude.ai/artifact/288MvgXdYJR4Y2St5C7YwR) | [04-working-loop.md](pages/04-working-loop.md) · [04-working-loop.html](pages/04-working-loop.html) · `proto/pk2/` | Current. Reports vs notes, evidence, volatility, review. 14 flaws fixed. |
| 5 | 25 Nov | spec | PKF 0.1 · Plainkeep Format specification | [pkf-0.1.md](spec/pkf-0.1.md) | Superseded by PKF 0.2. |
| 6 | 25 Nov | engine | Core r0 · libplainkeep engine sketch | [core-r0.md](engine/core-r0.md) | Superseded by Core r1. |
| 7 | 25 Nov | page | [Page 05 · Two primitives](https://claude.ai/artifact/JpVZcLaHmwEpqx15AnS22o) | [05-two-primitives.md](pages/05-two-primitives.md) · [05-two-primitives.html](pages/05-two-primitives.html) | Superseded by Page 12. The three layers stand; names, boundary and packaging were updated. |
| 8 | 25 Nov | engine | Core r1 · plainkeep-core engine design | [core-r1.md](engine/core-r1.md) | Superseded by Core r2. |
| 9 | 25 Nov | page | [Page 06 · The engine](https://claude.ai/artifact/FiCGECKvchYshaYpF266Nx) | [06-the-engine.html](pages/06-the-engine.html) | Superseded by Core r6. The outline holds; the details moved on. |
| 10 | 25 Nov | map | [Plainkeep · Design Map](https://claude.ai/artifact/JCivTMKVEA1yp55co948FB) | [README.md](README.md) · [index.html](index.html) | Hub. Updated in place. |
| 11 | 25 Nov | spec | PKF 0.2 · Plainkeep Format specification | [pkf-0.2.md](spec/pkf-0.2.md) | Superseded by PKF 0.3. |
| 12 | 25 Nov | engine | Core r2 · plainkeep-core engine design | [core-r2.md](engine/core-r2.md) | Superseded by Core r3. |
| 13 | 25 Nov | page | [Page 07 · Modules and sync](https://claude.ai/artifact/GtK3qEEePKtMzkYvCitBoo) | [07-modules-and-sync.html](pages/07-modules-and-sync.html) | Superseded by Core r6. The outline holds; the details moved on. |
| 14 | 25 Nov | page | [Page 08 · Media fit test](https://claude.ai/artifact/WQEtTTuzh53CMrhWsskQR6) | [08-media-fit-test.md](pages/08-media-fit-test.md) · [08-media-fit-test.html](pages/08-media-fit-test.html) · `proto/media/` | Record. Rules 1–10 folded into PKF 0.3. |
| 15 | 26 Nov | page | [Page 09 · Storage encodings](https://claude.ai/artifact/UkMqE3eQB35EmQmQGSVacD) | [09-storage-encodings.md](pages/09-storage-encodings.md) · [09-storage-encodings.html](pages/09-storage-encodings.html) · `proto/storage/` | Record. Rules 11–17 folded into PKF 0.3. |
| 16 | 26 Nov | page | Page 10 · First review (Codex, verbatim) | [10-codex-review.md](pages/10-codex-review.md) | Record. Answered on the same page number by the response. |
| 17 | 26 Nov | page | [Page 10 · Response to the first review](https://claude.ai/artifact/7JgvCDCmSnib5sGHkGMdES) | [10-review-response.md](pages/10-review-response.md) · [10-review-response.html](pages/10-review-response.html) | Record. Folded into PKF 0.3 and Core r3. |
| 18 | 26 Nov | spec | PKF 0.3 · Plainkeep Format specification | [pkf-0.3.md](spec/pkf-0.3.md) | Superseded by PKF 0.4. |
| 19 | 26 Nov | engine | Core r3 · plainkeep-core engine design | [core-r3.md](engine/core-r3.md) · `proto/kernel/` | Superseded by Core r4. |
| 20 | 26 Nov | report | Module sandbox | `proto/sandbox/REPORT.md` | Record. Folded into Core r4 §6.5. |
| 21 | 26 Nov | report | Real Obsidian | `proto/obsidian/REPORT.md` | Record. Folded into PKF 0.4. |
| 22 | 26 Nov | report | Two machines, offline | `proto/sync2/REPORT.md` | Record. Folded into PKF 0.4 §18. |
| 23 | 26 Nov | report | OCR and speech | `proto/extract/REPORT.md` | Record. Folded into Core r4 §6.8. |
| 24 | 26 Nov | report | Rust speed | `proto/rust/REPORT.md` | Record. Folded into Core r4 §4.7 and §14. |
| 25 | 26 Nov | spec | PKF 0.4 · Plainkeep Format specification | [pkf-0.4.md](spec/pkf-0.4.md) | Superseded by PKF 0.5. |
| 26 | 26 Nov | engine | Core r4 · plainkeep-core engine design | [core-r4.md](engine/core-r4.md) | Superseded by Core r5. |
| 27 | 26 Nov | page | [Page 11 · Verification run](https://claude.ai/artifact/Fjr7WHHfHXTbskYbdJTZN7) | [11-verification-run.md](pages/11-verification-run.md) · [11-verification-run.html](pages/11-verification-run.html) | Record. Folded into PKF 0.4 and Core r4. |
| 28 | 26 Nov | report | Obsidian on a real iPhone | `proto/ios-probe/REPORT.md` | Record. Folded into Page 11 §1. |
| 29 | 26 Nov | report | Turso instead of SQLite | `proto/turso/results/SUMMARY.md` | Record. SQLite stays; Page 11 §6b. |
| 30 | 27 Nov | change | Files renamed | [rename-map.tsv](rename-map.tsv) | Record. |
| 31 | 27 Nov | spec | [PKF 0.4 · Full text](https://claude.ai/artifact/EoPXQWAUJ1C1Ace4qGeSBR) | [pkf-0.4.html](spec/pkf-0.4.html) | Superseded by PKF 0.5. Kept for reference. |
| 32 | 27 Nov | page | [Page 12 · Names and layers](https://claude.ai/artifact/1wuzApWwNDhX5fMy3LgMCH) | [12-names-and-layers.html](pages/12-names-and-layers.html) | Current. Replaces Page 05's names. |
| 33 | 27 Nov | page | [Page 13 · Format 0.4](https://claude.ai/artifact/QDhKkwp4cmQ76H1RbmvxGK) | [13-format-0.4.html](pages/13-format-0.4.html) | Superseded by Page 14. |
| 34 | 27 Nov | spec | PKF 0.5 · Plainkeep Format specification | [pkf-0.5.md](spec/pkf-0.5.md) | Superseded by PKF 0.6. |
| 35 | 27 Nov | engine | Core r5 · plainkeep-core engine design | [core-r5.md](engine/core-r5.md) | Superseded by Core r6. |
| 36 | 27 Nov | page | [Page 14 · Format 0.5](https://claude.ai/artifact/V3iueLYNQCC8KbnW9SoTjp) | [14-format-0.5.html](pages/14-format-0.5.html) | Superseded by Page 16. |
| 37 | 27 Nov | page | Page 15 · Second review (Codex, verbatim) | [15-codex-review.md](pages/15-codex-review.md) | Record. Answered on the same page number by the response. |
| 38 | 27 Nov | page | Page 15 · Response to the second review | [15-review-response.md](pages/15-review-response.md) · `proto/review2/` | Record. Folded into PKF 0.6 and Core r6. |
| 39 | 27 Nov | spec | PKF 0.6 · Plainkeep Format specification | [pkf-0.6.md](spec/pkf-0.6.md) | Superseded by PKF 0.7. |
| 40 | 27 Nov | engine | Core r6 · plainkeep-core engine design | [core-r6.md](engine/core-r6.md) | Superseded by Core r7. |
| 41 | 27 Nov | page | [Page 16 · Format 0.6](https://claude.ai/artifact/TuLTHonQGEGttdrZmke68i) | [16-format-0.6.html](pages/16-format-0.6.html) | Superseded by Page 18. |
| 42 | 27 Nov | page | Page 17 · Third review (Codex, verbatim) | [17-codex-review.md](pages/17-codex-review.md) | Record. Answered on the same page number by the response. |
| 43 | 27 Nov | change | Naming convention | [README.md](README.md) | Record. See “How docs are named”. |
| 44 | 27 Nov | page | Page 17 · Response to the third review | [17-review-response.md](pages/17-review-response.md) · `proto/review3/` | Record. Folded into PKF 0.7 and Core r7. |
| 45 | 27 Nov | spec | PKF 0.7 · Plainkeep Format specification | [pkf-0.7.md](spec/pkf-0.7.md) | Superseded by PKF 0.8. |
| 46 | 27 Nov | engine | Core r7 · plainkeep-core engine design | [core-r7.md](engine/core-r7.md) | Superseded by Core r8. |
| 47 | 27 Nov | page | [Page 18 · Format 0.7](https://claude.ai/artifact/NPR3XW77pBWQhmSK2Z9wuo) | [18-format-0.7.html](pages/18-format-0.7.html) | Superseded by Page 20. |
| 48 | 27 Nov | page | Page 19 · Fourth review (Codex, verbatim) | [19-codex-review.md](pages/19-codex-review.md) | Record. Answered on the same page number by the response. |
| 49 | 27 Nov | page | Page 19 · Response to the fourth review | [19-review-response.md](pages/19-review-response.md) · `proto/review4/` | Record. Folded into PKF 0.8 and Core r8. |
| 50 | 27 Nov | spec | PKF 0.8 · Plainkeep Format specification | [pkf-0.8.md](spec/pkf-0.8.md) | Superseded by PKF 0.9. |
| 51 | 27 Nov | engine | Core r8 · plainkeep-core engine design | [core-r8.md](engine/core-r8.md) | Superseded by Core r9. |
| 52 | 27 Nov | page | [Page 20 · Format 0.8](https://claude.ai/artifact/GmviPX6dtszvp5SLGLneLB) | [20-format-0.8.html](pages/20-format-0.8.html) | Superseded by Page 22. |
| 53 | 27 Nov | page | Page 21 · Real-world test run | [21-real-world-tests.md](pages/21-real-world-tests.md) · `proto/real/` | Record. Folded into PKF 0.9 and Core r9. |
| 54 | 27 Nov | spec | PKF 0.9 · Plainkeep Format specification | [pkf-0.9.md](spec/pkf-0.9.md) | Current. |
| 55 | 27 Nov | engine | Core r9 · plainkeep-core engine design | [core-r9.md](engine/core-r9.md) | Current. |
| 56 | 27 Nov | page | [Page 22 · Format 0.9](https://claude.ai/artifact/AvudTqbm7uT8AWDRrqTUir) | [22-format-0.9.html](pages/22-format-0.9.html) | Current. |

Prototypes: `proto/kernel/` (Python reference), `proto/rust/` (Rust codec, kernel, benchmarks), `proto/sandbox/` (wasmtime modules), `proto/obsidian/` (real-Obsidian oracle), `proto/sync2/` (two machines), `proto/extract/` (OCR and speech), `proto/ios-probe/` (the iPhone), `proto/turso/`, `proto/pk2/`, `proto/media/`, `proto/storage/`, `proto/review2/`, `proto/review3/` and `proto/review4/` (the second, third and fourth reviews' tests). Reports exist for `sandbox`, `obsidian`, `sync2`, `extract`, `rust` and `ios-probe` (`REPORT.md`), Turso (`results/SUMMARY.md`) and each `review2`, `review3` and `review4` area (`RESULTS.txt`); `kernel`, `pk2`, `media` and `storage` are written up in the pages listed above.

The older proposals still in `docs/design/proposals/` (July to October 2026, including `core-design-v2`) belong to the previous engine, not to this redesign.
