# Plainkeep redesign · Design Map

Page: [Plainkeep · Design Map](https://claude.ai/artifact/JCivTMKVEA1yp55co948FB) · this file is the same map as text.

**Start here: [PKF Essentials 0.18 · The Plainkeep Format on one page](spec/pkf-essentials-0.18.md).** Then the suite [PKF 0.18 · Plainkeep Format specification](spec/pkf-0.18.md) and its fifteen parts, [Core r18 · plainkeep-core engine design](engine/core-r18.md) with its eight companion documents, the [worked product designs](products/README.md), and [Page 39 · decisions](pages/39-review-response.md) for the last design round (Astra's redesign: records, contracts, modules, replication and collaboration split). The explainer pages are [Page 40 · Format 0.18](https://claude.ai/artifact/T7ngDpgLcHBMnVHsiLzEu3), [Page 35 · Format 0.16](https://claude.ai/artifact/YXJmFn9Fk1w4b9LLXdC5LA) for the file rules, and [Page 36 · One vault, every level](https://claude.ai/artifact/Xz2FPt5PNoGxfBb2k6SSZy).

## Latest versions

| Series | Latest | Older, kept |
|---|---|---|
| Format spec | [PKF 0.18 · Plainkeep Format specification](spec/pkf-0.18.md) (the suite) and its parts [Files](spec/pkf-0.18-files.md) · [Records](spec/pkf-0.18-records.md) · [Types](spec/pkf-0.18-types.md) · [Contracts](spec/pkf-0.18-contracts.md) · [Query](spec/pkf-0.18-query.md) · [Operations](spec/pkf-0.18-operations.md) · [Inventory](spec/pkf-0.18-inventory.md) · [Storage](spec/pkf-0.18-storage.md) · [Transfer](spec/pkf-0.18-transfer.md) · [Store-SQL](spec/pkf-0.18-store-sql.md) · [Replication](spec/pkf-0.18-replication.md) · [Collaboration](spec/pkf-0.18-collaboration.md) · [Hosts](spec/pkf-0.18-hosts.md) · [Conventions](spec/pkf-0.18-conventions.md) · [Conformance](spec/pkf-0.18-conformance.md) · one page: [PKF Essentials 0.18](spec/pkf-essentials-0.18.md) | PKF 0.17 to 0.1; Essentials 0.17 to 0.13; Capabilities retired |
| Engine design | [Core r18 · plainkeep-core engine design](engine/core-r18.md) and its companions [Module SDK 1](engine/module-sdk-1.md) · [Runtime 1](engine/runtime-1.md) · [Application API 1](engine/application-api-1.md) · [Policy 1](engine/policy-1.md) · [Storage adapters 1](engine/storage-adapters-1.md) · [Live 1](engine/live-1.md) · [Replica 1](engine/replica-1.md) · [Deployments 1](engine/deployments-1.md) · [Products](products/README.md) (worked designs) | Core r17 to r0 |
| Pages | [Page 40 · Format 0.18](https://claude.ai/artifact/T7ngDpgLcHBMnVHsiLzEu3) · [Page 36 · One vault, every level](https://claude.ai/artifact/Xz2FPt5PNoGxfBb2k6SSZy) · decisions [Page 39](pages/39-review-response.md) | Pages 01 to 38 |

## How docs are named

Three series. Each has one file pattern, one title pattern and one place in the folder.

| Series | File | Title (in the file and on the page) | New version |
|---|---|---|---|
| Format spec | `spec/pkf-X.Y.md` (the suite) and `spec/pkf-X.Y-<part>.md` (its parts, from 0.16; a part that does not change keeps its version and file) | `PKF X.Y · Plainkeep Format specification`; a part is `PKF X.Y · <Part>` | next files: `pkf-0.19.md` and `pkf-0.19-<part>.md` for the parts that change (Essentials: `pkf-essentials-0.19.md`) |
| Engine design | `engine/core-rN.md`; companions `engine/<name>-N.md` | `Core rN · plainkeep-core engine design`; a companion is `<Name> N · <subject>` | next file: `core-r19.md`; a companion that changes gets its next number (`live-2.md`) |
| Pages | `pages/NN-slug.html` and/or `pages/NN-slug.md` | `Page NN · Title` | next number: `44-slug` |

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

1. **[PKF Essentials 0.18 · The Plainkeep Format on one page](spec/pkf-essentials-0.18.md)** (current). The eight invariants, the levels A0–A5, thirteen rules, what a tool or agent must never do, and a worked example. Start here.
2. **[PKF 0.18 · Plainkeep Format specification](spec/pkf-0.18.md)** (current). The suite: four products (PKF, the PKF Kit, Core, applications and modules), eight invariants, four promises (portability, replication, live collaboration, disaster recovery), levels as reference configurations, fifteen parts with one owner per rule, the claim set and profiles, peers, the four version systems and the changes from 0.17. Its parts: [Files](spec/pkf-0.18-files.md) · [Records](spec/pkf-0.18-records.md) · [Types](spec/pkf-0.18-types.md) · [Contracts](spec/pkf-0.18-contracts.md) · [Query](spec/pkf-0.18-query.md) · [Operations](spec/pkf-0.18-operations.md) · [Inventory](spec/pkf-0.18-inventory.md) · [Storage](spec/pkf-0.18-storage.md) · [Transfer](spec/pkf-0.18-transfer.md) · [Store-SQL](spec/pkf-0.18-store-sql.md) · [Replication](spec/pkf-0.18-replication.md) · [Collaboration](spec/pkf-0.18-collaboration.md) · [Hosts](spec/pkf-0.18-hosts.md) · [Conventions](spec/pkf-0.18-conventions.md) · [Conformance](spec/pkf-0.18-conformance.md).
3. **[Core r18 · plainkeep-core engine design](engine/core-r18.md)** (current). A smaller kernel in Rust crates, one write protocol for every source, capability handles and effects, the operation catalog, hybrid persistence, model checking and fault injection, and the build order M0–M11. Its companions: [Module SDK 1](engine/module-sdk-1.md) · [Runtime 1](engine/runtime-1.md) · [Application API 1](engine/application-api-1.md) · [Policy 1](engine/policy-1.md) · [Storage adapters 1](engine/storage-adapters-1.md) · [Live 1](engine/live-1.md) · [Replica 1](engine/replica-1.md) · [Deployments 1](engine/deployments-1.md).
4. **[Products · Worked designs on Core r18](products/README.md)** (current). Personal wiki, organisation wiki, research library, design collection, pronto, bookmarks, datasets and ledgers, agent context: each one built only from PKF and Core's public surfaces.
5. **[Page 43 · One vault, one app, many screens: decisions and plan](pages/43-one-vault-one-app-decisions.md)** (staged). R243–R255 and the updated plan after 0.19: Workspace becomes the primary product (one vault, one app, many screens), serving people who never write code and builders from day one; Q9a, then the price monitor as a Workspace screen. The 0.19 charter is unchanged.
6. **[Page 39 · PKF 0.18 and Core r18 decisions](pages/39-review-response.md)** (record). R158–R242: the owner's open decisions, Astra's design adopted part by part, with what Claude checked. The reviews are [Page 39 · Review](pages/39-advisor-review.md) (Fable 5.2 and Codex Astra 6.3) and the proposal [Page 39 · Design proposal](pages/39-design-proposal.md).
7. **[Page 40 · Format 0.18](https://claude.ai/artifact/T7ngDpgLcHBMnVHsiLzEu3)** (current explainer). What 0.18 changed, for people: records and representations, contracts, agent skills and modules, file ⇄ database, replication and collaboration, every level.
8. **[Page 37 · PKF 0.17 and Core r17 decisions](pages/37-live-editing-decisions.md)** (record). Notes in the database and live co-editing: R140–R157 (the Keyhive row is corrected).
9. **[Page 35 · Format 0.16](https://claude.ai/artifact/YXJmFn9Fk1w4b9LLXdC5LA)** (explainer, superseded by Pages 38 and 40; its file rules are still current) and **[Page 36 · One vault, every level](https://claude.ai/artifact/Xz2FPt5PNoGxfBb2k6SSZy)** (current explainer; its storage and live details are updated by Page 40).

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
| 67 | 29 Nov | page | [Page 26 · Format 0.11](https://claude.ai/artifact/3P1vzcWBdCsVUfNXR6qGC8) | [26-format-0.11.html](pages/26-format-0.11.html) | Superseded by Page 31. |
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
| 84 | 5 Dec | spec | PKF 0.15 · Plainkeep Format specification | [pkf-0.15.md](spec/pkf-0.15.md) | Superseded by PKF 0.16. |
| 85 | 5 Dec | engine | Core r15 · plainkeep-core engine design | [core-r15.md](engine/core-r15.md) | Superseded by Core r16. |
| 86 | 5 Dec | spec | PKF Essentials 0.15 · The Plainkeep Format on one page | [pkf-essentials-0.15.md](spec/pkf-essentials-0.15.md) | Superseded by Essentials 0.16. |
| 87 | 5 Dec | page | [Page 31 · Format 0.15](https://claude.ai/artifact/D9Bw4fESGoHU9BDfrD2fn8) | [31-format-0.15.html](pages/31-format-0.15.html) | Superseded by Page 35. |
| 88 | 5 Dec | page | Page 32 · Advisor review of PKF 0.15 and Core r15 against the goals | [32-advisor-review.md](pages/32-advisor-review.md) | Record. Answered by the Page 34 decisions. |
| 89 | 5 Dec | page | Page 33 · Building on the core | [33-building-on-core.html](pages/33-building-on-core.html) | Superseded by Page 36 (never published). |
| 90 | 10 Dec | page | Page 34 · Review of PKF 0.15 and Core r15 against mdbase and interoperable.md | [34-advisor-review.md](pages/34-advisor-review.md) | Record. Claude's comparison and proposal, Fable 5.2 and Astra 6.2 verbatim. Answered by the Page 34 decisions. |
| 91 | 10 Dec | page | Page 34 · PKF 0.16 and Core r16 decisions | [34-review-response.md](pages/34-review-response.md) | Record. R98–R139: the suite, adoption levels A0–A5, Operations and Storage as parts, the cuts. Folded into PKF 0.16 and Core r16. |
| 92 | 10 Dec | spec | PKF 0.16 · Plainkeep Format specification (suite) | [pkf-0.16.md](spec/pkf-0.16.md) | Superseded by PKF 0.17. |
| 93 | 10 Dec | spec | PKF 0.16 · Files | [pkf-0.16-files.md](spec/pkf-0.16-files.md) | Superseded by Files 0.17. |
| 94 | 10 Dec | spec | PKF 0.16 · Types | [pkf-0.16-types.md](spec/pkf-0.16-types.md) | Superseded by Types 0.18. |
| 95 | 10 Dec | spec | PKF 0.16 · Operations | [pkf-0.16-operations.md](spec/pkf-0.16-operations.md) | Superseded by Operations 0.17. |
| 96 | 10 Dec | spec | PKF 0.16 · Query | [pkf-0.16-query.md](spec/pkf-0.16-query.md) | Superseded by Query 0.17. |
| 97 | 10 Dec | spec | PKF 0.16 · Storage | [pkf-0.16-storage.md](spec/pkf-0.16-storage.md) | Superseded by Storage 0.17. |
| 98 | 10 Dec | spec | PKF 0.16 · Conventions | [pkf-0.16-conventions.md](spec/pkf-0.16-conventions.md) | Superseded by Conventions 0.17. |
| 99 | 10 Dec | spec | PKF 0.16 · Hosts | [pkf-0.16-hosts.md](spec/pkf-0.16-hosts.md) | Superseded by Hosts 0.17. |
| 100 | 10 Dec | spec | PKF 0.16 · Capabilities | [pkf-0.16-capabilities.md](spec/pkf-0.16-capabilities.md) | Superseded by Capabilities 0.17. |
| 101 | 10 Dec | spec | PKF Essentials 0.16 · The Plainkeep Format on one page | [pkf-essentials-0.16.md](spec/pkf-essentials-0.16.md) | Superseded by Essentials 0.17. |
| 102 | 10 Dec | engine | Core r16 · plainkeep-core engine design | [core-r16.md](engine/core-r16.md) | Superseded by Core r17. |
| 103 | 10 Dec | page | [Page 35 · Format 0.16](https://claude.ai/artifact/YXJmFn9Fk1w4b9LLXdC5LA) | [35-format-0.16.html](pages/35-format-0.16.html) | Superseded by Page 38; its file rules are still current. |
| 104 | 10 Dec | page | [Page 36 · One vault, every level](https://claude.ai/artifact/Xz2FPt5PNoGxfBb2k6SSZy) | [36-every-level.html](pages/36-every-level.html) | Current. Replaces Page 33; its A5 storage layout is updated by Page 38. |
| 105 | 10 Dec | page | Page 37 · PKF 0.17 and Core r17 decisions | [37-live-editing-decisions.md](pages/37-live-editing-decisions.md) | Record. R140–R157: notes in the database, binaries in the bucket; live co-editing on Automerge. |
| 106 | 10 Dec | spec | PKF 0.17 · Plainkeep Format specification (suite) | [pkf-0.17.md](spec/pkf-0.17.md) | Superseded by PKF 0.18. |
| 107 | 10 Dec | spec | PKF 0.17 · Files | [pkf-0.17-files.md](spec/pkf-0.17-files.md) | Superseded by Files 0.18. |
| 108 | 10 Dec | spec | PKF 0.17 · Operations | [pkf-0.17-operations.md](spec/pkf-0.17-operations.md) | Superseded by Operations 0.18 (live documents moved to Collaboration 0.18). |
| 109 | 10 Dec | spec | PKF 0.17 · Query | [pkf-0.17-query.md](spec/pkf-0.17-query.md) | Superseded by Query 0.18. |
| 110 | 10 Dec | spec | PKF 0.17 · Storage | [pkf-0.17-storage.md](spec/pkf-0.17-storage.md) | Superseded by Inventory, Storage, Transfer and Store-SQL 0.18. |
| 111 | 10 Dec | spec | PKF 0.17 · Conventions | [pkf-0.17-conventions.md](spec/pkf-0.17-conventions.md) | Superseded by Conventions 0.18. |
| 112 | 10 Dec | spec | PKF 0.17 · Hosts | [pkf-0.17-hosts.md](spec/pkf-0.17-hosts.md) | Superseded by Hosts 0.18. |
| 113 | 10 Dec | spec | PKF 0.17 · Capabilities | [pkf-0.17-capabilities.md](spec/pkf-0.17-capabilities.md) | Retired in PKF 0.18; its rules moved to Records, Replication and Collaboration. |
| 114 | 10 Dec | spec | PKF Essentials 0.17 · The Plainkeep Format on one page | [pkf-essentials-0.17.md](spec/pkf-essentials-0.17.md) | Superseded by Essentials 0.18. |
| 115 | 10 Dec | engine | Core r17 · plainkeep-core engine design | [core-r17.md](engine/core-r17.md) | Superseded by Core r18. |
| 116 | 10 Dec | page | [Page 38 · Format 0.17](https://claude.ai/artifact/FAhAWqmzMVUcsGFszP5fC1) | [38-format-0.17.html](pages/38-format-0.17.html) | Superseded by Page 40. |
| 117 | 13 Dec | page | Page 39 · Review of PKF 0.17 and Core r17: notes in the database, live co-editing, file ⇄ database interop | [39-advisor-review.md](pages/39-advisor-review.md) | Record. Round 13, Fable 5.2 and Codex Astra 6.3 verbatim. Answered by Page 39 decisions. |
| 118 | 13 Dec | page | Page 39 · Design proposal for PKF 0.18 and Core r18 (Astra) | [39-design-proposal.md](pages/39-design-proposal.md) | Record. Codex Astra 6.3, same session, given the owner's request verbatim; folded into PKF 0.18 and Core r18. |
| 119 | 13 Dec | page | Page 39 · PKF 0.18 and Core r18 decisions | [39-review-response.md](pages/39-review-response.md) | Record. R158–R242. |
| 120 | 13 Dec | spec | PKF 0.18 · Plainkeep Format specification (suite) | [pkf-0.18.md](spec/pkf-0.18.md) | Current. |
| 121 | 13 Dec | spec | PKF Essentials 0.18 · The Plainkeep Format on one page | [pkf-essentials-0.18.md](spec/pkf-essentials-0.18.md) | Current. |
| 122 | 13 Dec | spec | PKF 0.18 · Files | [pkf-0.18-files.md](spec/pkf-0.18-files.md) | Current. Appendices restored. |
| 123 | 13 Dec | spec | PKF 0.18 · Records | [pkf-0.18-records.md](spec/pkf-0.18-records.md) | Current. New part. |
| 124 | 13 Dec | spec | PKF 0.18 · Types | [pkf-0.18-types.md](spec/pkf-0.18-types.md) | Current. Replaces Types 0.16. |
| 125 | 13 Dec | spec | PKF 0.18 · Contracts | [pkf-0.18-contracts.md](spec/pkf-0.18-contracts.md) | Current. New part. |
| 126 | 13 Dec | spec | PKF 0.18 · Query | [pkf-0.18-query.md](spec/pkf-0.18-query.md) | Current. Round-13 SQL fixes reproduced on SQLite. |
| 127 | 13 Dec | spec | PKF 0.18 · Operations | [pkf-0.18-operations.md](spec/pkf-0.18-operations.md) | Current. |
| 128 | 13 Dec | spec | PKF 0.18 · Inventory | [pkf-0.18-inventory.md](spec/pkf-0.18-inventory.md) | Current. New part. |
| 129 | 13 Dec | spec | PKF 0.18 · Storage | [pkf-0.18-storage.md](spec/pkf-0.18-storage.md) | Current. Rewritten. |
| 130 | 13 Dec | spec | PKF 0.18 · Transfer | [pkf-0.18-transfer.md](spec/pkf-0.18-transfer.md) | Current. New part. |
| 131 | 13 Dec | spec | PKF 0.18 · Store-SQL | [pkf-0.18-store-sql.md](spec/pkf-0.18-store-sql.md) | Current. New part: `pkf-store/3`, DDL tested on SQLite and PostgreSQL 17 (200 checks, 100 per engine). |
| 132 | 13 Dec | spec | PKF 0.18 · Replication | [pkf-0.18-replication.md](spec/pkf-0.18-replication.md) | Current. New part. |
| 133 | 13 Dec | spec | PKF 0.18 · Collaboration | [pkf-0.18-collaboration.md](spec/pkf-0.18-collaboration.md) | Current. New part. |
| 134 | 13 Dec | spec | PKF 0.18 · Hosts | [pkf-0.18-hosts.md](spec/pkf-0.18-hosts.md) | Current. New `agent-skills` profile. |
| 135 | 13 Dec | spec | PKF 0.18 · Conventions | [pkf-0.18-conventions.md](spec/pkf-0.18-conventions.md) | Current. New `agent` and `collection` conventions. |
| 136 | 13 Dec | spec | PKF 0.18 · Conformance | [pkf-0.18-conformance.md](spec/pkf-0.18-conformance.md) | Current. New part, with the diagnostics registry. |
| 137 | 13 Dec | engine | Core r18 · plainkeep-core engine design | [core-r18.md](engine/core-r18.md) | Current. |
| 138 | 13 Dec | engine | Module SDK 1 · modules, WIT worlds and the developer kit | [module-sdk-1.md](engine/module-sdk-1.md) | Current. Companion of Core r18. |
| 139 | 13 Dec | engine | Runtime 1 · jobs, effects, recipes and processing | [runtime-1.md](engine/runtime-1.md) | Current. Companion of Core r18. |
| 140 | 13 Dec | engine | Application API 1 · the operation catalog, the record API and bindings | [application-api-1.md](engine/application-api-1.md) | Current. Companion of Core r18. |
| 141 | 13 Dec | engine | Policy 1 · principals, grants, egress, executable content and sharing | [policy-1.md](engine/policy-1.md) | Current. Companion of Core r18. |
| 142 | 13 Dec | engine | Storage adapters 1 · capability interfaces, guarantees and qualification | [storage-adapters-1.md](engine/storage-adapters-1.md) | Current. Companion of Core r18. |
| 143 | 13 Dec | engine | Live 1 · the collaborative document engine | [live-1.md](engine/live-1.md) | Current. Companion of Core r18. |
| 144 | 13 Dec | engine | Replica 1 · folder replicas, watchers and the merge engine | [replica-1.md](engine/replica-1.md) | Current. Companion of Core r18. |
| 145 | 13 Dec | engine | Deployments 1 · embedded, node, cloud and edge | [deployments-1.md](engine/deployments-1.md) | Current. Companion of Core r18. |
| 146 | 13 Dec | engine | Products · Worked designs on Core r18 (README and eight product designs) | [README.md](products/README.md) | Current. |
| 147 | 13 Dec | page | [Page 40 · Format 0.18](https://claude.ai/artifact/T7ngDpgLcHBMnVHsiLzEu3) | [40-format-0.18.html](pages/40-format-0.18.html) | Current. |
| 148 | 13 Dec | review | Page 41 · Design dialogue with Astra on PKF 0.18: review, challenges and the converged 0.19 plan | [41-advisor-review.md](pages/41-advisor-review.md) | Record. Round 14; converged (0 open disagreements): six turns, 0.19 proof charter P01–P09, later tests Q1–Q12 (Q11a/Q11b); first deliverable a `pkf-read` Kit slice read by Rust and an isolated TypeScript reader. |
| 149 | 13 Dec | review | Page 42 · Design dialogue with Astra: logs, streams and the personal data node | [42-advisor-review-streams.md](pages/42-advisor-review-streams.md) | Record. Round 14 turns 7–9; converged (0 open disagreements): opentunnel as the experimental native public-ingress adapter (OT01–OT26), portable streams (`dataset-append/1`), the personal node, the exposure ladder, first product a private price monitor (Q13a), Q8.1–Q8.9 and Q13a–d; the owner adopted the narrow owner-notification exception to Policy §4.2. |
| 150 | 18 Dec | review | Page 42, turn 10 · One vault, one app, many screens | [42-advisor-review-streams.md](pages/42-advisor-review-streams.md#turn-10--context-personal-software-fatigue) | Record. Triggered by a viral post on personal software fatigue. Astra: the clearest product articulation so far, no architecture change, 0.19 unchanged. Workspace becomes the primary product (use → customise → compose → develop); a screen descriptor in Workspace and its SDK only; a shared component system; upgradeable personal overrides instead of forks; portable personal solutions; an activity and costs screen; Q9a matched experiment; price monitor as a Workspace screen (PS01–PS08). 0 open disagreements, 3 owner decisions open. |
| 151 | 18 Dec | decision | Page 43 · One vault, one app, many screens: decisions and plan | [43-one-vault-one-app-decisions.md](pages/43-one-vault-one-app-decisions.md) | Staged. R243–R255: the product thesis "One vault. One app. Make it yours."; Workspace as the primary product, with four levels (use, customise, compose, develop); the first audience is both people who never write code and builders, from day one (owner); a screen primitive in Workspace and its SDK only; authored layouts are portable; a shared component system; personalising without forks; shareable declarative screens (owner); an open-source Workspace (owner); ownership promised only as far as tests prove it; an activity and costs screen; the open-source maintenance model. Plan: 0.19 unchanged, then a thin Workspace and Q9a, and the price monitor as a Workspace screen; former Q9 becomes Q9b. |

Prototypes: `proto/kernel/` (Python reference), `proto/rust/` (Rust codec, kernel, benchmarks), `proto/sandbox/` (wasmtime modules), `proto/obsidian/` (real-Obsidian oracle), `proto/sync2/` (two machines), `proto/extract/` (OCR and speech), `proto/ios-probe/` (the iPhone), `proto/turso/`, `proto/pk2/`, `proto/media/`, `proto/storage/`, `proto/review2/` to `proto/review7/` (the review rounds' tests), `proto/real/` (the real-world run). Reports exist for `sandbox`, `obsidian`, `sync2`, `extract`, `rust` and `ios-probe` (`REPORT.md`), Turso (`results/SUMMARY.md`) and each `review2`, `review3` and `review4` area (`RESULTS.txt`); `kernel`, `pk2`, `media` and `storage` are written up in the pages listed above.

The older proposals still in `docs/design/proposals/` (July to October 2026, including `core-design-v2`) belong to the previous engine, not to this redesign.
