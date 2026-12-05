# Plainkeep redesign · Design Map

Page: [Plainkeep · Design Map](https://claude.ai/artifact/JCivTMKVEA1yp55co948FB) · this file is the same map as text.

**Start here: [PKF Essentials 0.15 · The Plainkeep Format on one page](spec/pkf-essentials-0.15.md).** Then the full [PKF 0.15 · Plainkeep Format specification](spec/pkf-0.15.md), [Core r15 · plainkeep-core engine design](engine/core-r15.md), and [Page 30 · decisions](pages/30-review-response.md) for the last design round. The newest explainer page is [Page 26 · Format 0.11](https://claude.ai/artifact/3P1vzcWBdCsVUfNXR6qGC8).

## Latest versions

| Series | Latest | Older, kept |
|---|---|---|
| Format spec | [PKF 0.15 · Plainkeep Format specification](spec/pkf-0.15.md) · one page: [PKF Essentials 0.15](spec/pkf-essentials-0.15.md) | PKF 0.14 to 0.1; Essentials 0.14, 0.13 |
| Engine design | [Core r15 · plainkeep-core engine design](engine/core-r15.md) | Core r14 to r0 |
| Pages | [Page 30 · PKF 0.15 and Core r15 decisions](pages/30-review-response.md) · newest explainer [Page 26 · Format 0.11](https://claude.ai/artifact/3P1vzcWBdCsVUfNXR6qGC8) | Pages 01 to 29 |

## How docs are named

Three series. Each has one file pattern, one title pattern and one place in the folder.

| Series | File | Title (in the file and on the page) | New version |
|---|---|---|---|
| Format spec | `spec/pkf-X.Y.md` | `PKF X.Y · Plainkeep Format specification` | next file: `pkf-0.16.md` (Essentials: `pkf-essentials-0.16.md`) |
| Engine design | `engine/core-rN.md` | `Core rN · plainkeep-core engine design` | next file: `core-r16.md` |
| Pages | `pages/NN-slug.html` and/or `pages/NN-slug.md` | `Page NN · Title` | next number: `31-slug` |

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

1. **[PKF Essentials 0.15 · The Plainkeep Format on one page](spec/pkf-essentials-0.15.md)** (current). The format as ten rules, plus what a tool or agent must never do. Start here.
2. **[PKF 0.15 · Plainkeep Format specification](spec/pkf-0.15.md)** (current). The full specification: Obsidian-native files, types and contracts with presentation hints, defaults and inverses, bundles and collections, host profiles (Obsidian measured, Tolaria documented), replication with proposals and one applying member, tables, Git as history, and §34, the changes from 0.14.
3. **[Core r15 · plainkeep-core engine design](engine/core-r15.md)** (current). The engine: the checked write (target, exact bytes, owner), bundle writes through custody, topologies with an always-on node, `plainkeep serve` with scoped tokens, the build plan M0–M7 and the open questions.
4. **[Page 30 · PKF 0.15 and Core r15 decisions](pages/30-review-response.md)** (record). The last design round: what the two Codex reviewers found in 0.14 and how 0.15 answers it. Design reviews stop here; M0–M1 start. Rounds eight and seven are [Page 29](pages/29-review-response.md), [Page 28](pages/28-review-response.md) (from the [landscape review](pages/28-landscape-review.md)) and [Page 27](pages/27-review-response.md).
5. **[Page 26 · Format 0.11](https://claude.ai/artifact/3P1vzcWBdCsVUfNXR6qGC8)** (current explainer). The newest explainer page. 0.12 to 0.15 kept its file model and added to it; they have no explainer page yet.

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
| 54 | 27 Nov | spec | PKF 0.9 · Plainkeep Format specification | [pkf-0.9.md](spec/pkf-0.9.md) | Superseded by PKF 0.10. |
| 55 | 27 Nov | engine | Core r9 · plainkeep-core engine design | [core-r9.md](engine/core-r9.md) | Superseded by Core r10. |
| 56 | 27 Nov | page | [Page 22 · Format 0.9](https://claude.ai/artifact/AvudTqbm7uT8AWDRrqTUir) | [22-format-0.9.html](pages/22-format-0.9.html) | Superseded by Page 24. |
| 57 | 28 Nov | page | Page 23 · Fifth review (Codex, verbatim) | [23-codex-review.md](pages/23-codex-review.md) | Record. Answered by the Page 23 response. |
| 58 | 28 Nov | page | Page 23 · Foundation review (Fable, verbatim) | [23-fable-review.md](pages/23-fable-review.md) | Record. Answered by the Page 23 response. |
| 59 | 28 Nov | page | Page 23 · Response to the fifth review | [23-review-response.md](pages/23-review-response.md) · `proto/review5/` | Record. Folded into PKF 0.10 and Core r10. |
| 60 | 28 Nov | spec | PKF 0.10 · Plainkeep Format specification | [pkf-0.10.md](spec/pkf-0.10.md) | Superseded by PKF 0.11. |
| 61 | 28 Nov | engine | Core r10 · plainkeep-core engine design | [core-r10.md](engine/core-r10.md) | Superseded by Core r11. |
| 62 | 28 Nov | page | Page 24 · Format 0.10 | [24-format-0.10.html](pages/24-format-0.10.html) | Superseded by Page 26. |
| 63 | 29 Nov | page | Page 25 · Review of the Obsidian-native plan (Codex, verbatim) | [25-codex-review.md](pages/25-codex-review.md) | Record. Answered by the Page 25 decisions. |
| 64 | 29 Nov | page | Page 25 · The Obsidian-native format: decisions | [25-plan-response.md](pages/25-plan-response.md) · `proto/review6/` | Record. Folded into PKF 0.11 and Core r11. |
| 65 | 29 Nov | spec | PKF 0.11 · Plainkeep Format specification | [pkf-0.11.md](spec/pkf-0.11.md) | Superseded by PKF 0.12. |
| 66 | 29 Nov | engine | Core r11 · plainkeep-core engine design | [core-r11.md](engine/core-r11.md) | Superseded by Core r12. |
| 67 | 29 Nov | page | [Page 26 · Format 0.11](https://claude.ai/artifact/3P1vzcWBdCsVUfNXR6qGC8) | [26-format-0.11.html](pages/26-format-0.11.html) | Current explainer. 0.12 to 0.15 have no explainer page yet. |
| 68 | 29 Nov | page | Page 27 · Review of PKF 0.11 and Core r11 (Codex, verbatim) | [27-codex-review.md](pages/27-codex-review.md) | Record. Answered by the Page 27 decisions. |
| 69 | 29 Nov | page | Page 27 · PKF 0.12 and Core r12 decisions | [27-review-response.md](pages/27-review-response.md) · `proto/review7/` | Record. Folded into PKF 0.12 and Core r12. |
| 70 | 29 Nov | spec | PKF 0.12 · Plainkeep Format specification | [pkf-0.12.md](spec/pkf-0.12.md) | Superseded by PKF 0.13. |
| 71 | 29 Nov | engine | Core r12 · plainkeep-core engine design | [core-r12.md](engine/core-r12.md) | Superseded by Core r13. |
| 72 | 4 Dec | page | Page 28 · Landscape review: Tolaria, Anytype, Allume, pronto, utopia | [28-landscape-review.md](pages/28-landscape-review.md) | Record. Folded into PKF 0.13 and Core r13. |
| 73 | 5 Dec | page | Page 28 · PKF 0.13 and Core r13 decisions | [28-review-response.md](pages/28-review-response.md) | Record. Folded into PKF 0.13 and Core r13. |
| 74 | 5 Dec | spec | PKF 0.13 · Plainkeep Format specification | [pkf-0.13.md](spec/pkf-0.13.md) | Superseded by PKF 0.14. |
| 75 | 5 Dec | engine | Core r13 · plainkeep-core engine design | [core-r13.md](engine/core-r13.md) | Superseded by Core r14. |
| 76 | 5 Dec | spec | PKF Essentials 0.13 · The Plainkeep Format on one page | [pkf-essentials-0.13.md](spec/pkf-essentials-0.13.md) | Superseded by Essentials 0.14. |
| 77 | 5 Dec | page | Page 29 · Review of PKF 0.13 and Core r13 | [29-codex-review.md](pages/29-codex-review.md) | Record. Answered by the Page 29 decisions. |
| 78 | 5 Dec | page | Page 29 · PKF 0.14 and Core r14 decisions | [29-review-response.md](pages/29-review-response.md) | Record. Folded into PKF 0.14 and Core r14. |
| 79 | 5 Dec | spec | PKF 0.14 · Plainkeep Format specification | [pkf-0.14.md](spec/pkf-0.14.md) | Superseded by PKF 0.15. |
| 80 | 5 Dec | engine | Core r14 · plainkeep-core engine design | [core-r14.md](engine/core-r14.md) | Superseded by Core r15. |
| 81 | 5 Dec | spec | PKF Essentials 0.14 · The Plainkeep Format on one page | [pkf-essentials-0.14.md](spec/pkf-essentials-0.14.md) | Superseded by Essentials 0.15. |
| 82 | 5 Dec | page | Page 30 · Review of PKF 0.14 and Core r14 | [30-codex-review.md](pages/30-codex-review.md) | Record. Answered by the Page 30 decisions. |
| 83 | 5 Dec | page | Page 30 · PKF 0.15 and Core r15 decisions | [30-review-response.md](pages/30-review-response.md) | Record. Folded into PKF 0.15 and Core r15. |
| 84 | 5 Dec | spec | PKF 0.15 · Plainkeep Format specification | [pkf-0.15.md](spec/pkf-0.15.md) | Current. |
| 85 | 5 Dec | engine | Core r15 · plainkeep-core engine design | [core-r15.md](engine/core-r15.md) | Current. |
| 86 | 5 Dec | spec | PKF Essentials 0.15 · The Plainkeep Format on one page | [pkf-essentials-0.15.md](spec/pkf-essentials-0.15.md) | Current. |

Prototypes: `proto/kernel/` (Python reference), `proto/rust/` (Rust codec, kernel, benchmarks), `proto/sandbox/` (wasmtime modules), `proto/obsidian/` (real-Obsidian oracle), `proto/sync2/` (two machines), `proto/extract/` (OCR and speech), `proto/ios-probe/` (the iPhone), `proto/turso/`, `proto/pk2/`, `proto/media/`, `proto/storage/`, `proto/review2/` to `proto/review7/` (the review rounds' tests), `proto/real/` (the real-world run). Reports exist for `sandbox`, `obsidian`, `sync2`, `extract`, `rust` and `ios-probe` (`REPORT.md`), Turso (`results/SUMMARY.md`) and each `review2`, `review3` and `review4` area (`RESULTS.txt`); `kernel`, `pk2`, `media` and `storage` are written up in the pages listed above.

The older proposals still in `docs/design/proposals/` (July to October 2026, including `core-design-v2`) belong to the previous engine, not to this redesign.
