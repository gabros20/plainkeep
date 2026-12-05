---
doc: page-28r
title: "Page 28 · PKF 0.13 and Core r13 decisions"
kind: decision
status: record
folded_into: [pkf-0.13, core-r13]
date: 2026-12-05
---
# Page 28 · PKF 0.13 and Core r13 decisions

**Status:** record, folded into [PKF 0.13](../spec/pkf-0.13.md) and [Core r13](../engine/core-r13.md) · **Date:** 5 Dec 2026

**See also:** [Page 28 · Landscape review](28-landscape-review.md) · [Page 27 · Decisions](27-review-response.md)

The landscape review compared the design with Tolaria, Anytype, Allume, pronto and utopia, and asked where the
vault lives when no laptop is open. It found that the file model was right. The changes below come from two gaps (the
always-on node, folder-shaped records), one adoption risk (spec length) and four smaller additions. No
prototype or test ran in this round. Every new rule is design until its tests in the list below pass.

## Decisions

| | Decision | Where |
|---|---|---|
| R62 | PKF Essentials states the format on one page. PKF 0.13 is the full specification behind it. | [Essentials](../spec/pkf-essentials-0.13.md), PKF preamble |
| R63 | `_`-prefixed keys belong to hosts. Writers preserve them, and they carry no meaning in PKF. | PKF §5 |
| R64 | Contracts carry presentation hints (`icon`, `color`, `label`, `order`, `display`) and creation `defaults`. Hints never affect validation or identity. | PKF §16 |
| R65 | The `set(…)` and `email` datatypes. Declared inverse names for link properties: computed and shown, never written. | PKF §17 |
| R66 | Bundles: a folder whose declared main file (`SKILL.md`) makes it one record. Its title is the folder name. It moves, recovers and hashes as one unit. This reverses 0.11's "skill folders are an export". | PKF §§16, 19.1. Core §4.3 |
| R67 | Collections: a hand-ordered `items` list, distinct from folders and from saved queries. Saved queries stay host-native. | PKF §19.2 |
| R68 | Host profiles: one structure for every editor. Obsidian is measured; Tolaria is documented, not run. The `interop` module applies mirrors, which are derived and never read back. Cloud editors are conversions. | PKF §§27.1–27.2. Core §§6.6, 11.1 |
| R69 | Git as history on a node, outside the carried folder. It only records, and restores are plans. | PKF §§28.1, 28.3, 32.2. Core §7 |
| R70 | Reference topologies. The recommended default is computer + phone + an always-on node. | Core §§11, 11.2 |
| R71 | Remote access through the node with named, scoped, revocable tokens on a private interface. | Core §11.3, PKF §14.1 |
| R72 | A copy that does not hold the person's editor creates and appends. It proposes edits to existing notes through the feature log. | Core §4.6 |

## Not taken

- Anytype's object store, CRDT per object and per-space keys. Files stay the truth.
- Allume's attribute-level last-writer-wins and scopes. Managed mode keeps record-level siblings.
- A query language in PKF. Hosts keep their own saved views. The `interop` module can generate them.
- utopia's bitemporal facts (`valid_from`, `valid_to`). They can be added to `knowledge` later if a use appears.

## Tests these decisions need

| Decision | Test |
|---|---|
| R66 | Bundle move, rename and delete with crash at every step. Tree hash vectors. Activation preview of existing `SKILL.md` folders. Obsidian navigation and `target` on many `SKILL.md` files. |
| R65 | Inverse vocabulary conflicts. `set` validation vectors. |
| R68 | The Tolaria profile on a real install, in an isolated vault: title, links, property writer, type notes, Git. |
| R69 | History commits under a live carrier. A `.git` outside the carried folder. A restore plan with an open editor. |
| R72 | A cross-copy proposal that arrives before and after the bytes it read, while a person types. Idempotent apply. |
| R71 | Token scope against egress policy. Revocation while a run is active. |
