---
doc: page-27r
title: "Page 27 · PKF 0.12 and Core r12 decisions"
kind: decision
status: record
folded_into: [pkf-0.12, core-r12]
date: 2026-11-29
---
# Page 27 · PKF 0.12 and Core r12 decisions

**Status:** record, folded into [PKF 0.12](../spec/pkf-0.12.md) and [Core r12](../engine/core-r12.md) · **Date:** 29 Nov 2026

**See also:** [Page 27 · Review of PKF 0.11 and Core r11 (Codex, verbatim)](27-codex-review.md) · [PKF 0.11](../spec/pkf-0.11.md) · [Core r11](../engine/core-r11.md)

The review found gaps in write ownership, action targets, the codec, feature activation, replication,
lifecycle effects and table views. The controller kept the ordinary Obsidian file model and narrowed
what plainkeep can infer from the files or their history. The round-seven tests are in `proto/review7/`.

## Decisions

| | Decision | Where |
|---|---|---|
| R51 | Carry target, exact read precondition and owner into a checked commit. The bridge owns file writes in open Obsidian. Uncertain ownership yields a proposal. Obsidian owns the inbound writes from its renames. | PKF §§7, 12, 27. Core §§4.2, 4.4–4.6, 9. |
| R52 | Refuse a duplicate bare action target, including a root match. Verify explicit typed relation links. Keep citation ids and report a clickable path that disagrees. Show broken typed links on ordinary create and offer repair separately. | PKF §§9, 13, 23.1, Appendix A L. Core §4.4. |
| R53 | Render a required id in plainkeep's first create payload. Use `ids: required` in contracts. Native templates stay ID-free. | PKF §§12.2, 13.2, 18. Core §9. |
| R54 | Use exact decimals, tagged unsupported source and a raw-byte hash for unreadable files. Keep a semantic content hash and a separate byte precondition. Retain YAML 1.1 courtesy quoting. | PKF §§6–7, Appendix A C. Core §4.6. |
| R55 | Open with zero writes. Preview the activation of existing keys and folders before assigning them PKF meaning. | PKF §§3–5. Core §11.1. |
| R56 | A scan proves local absence only. Verify carrier delivery of feature state with an empty peer. Admit and delete managed records explicitly. Keep observed identity contests until verified resolution. | PKF §§12.3, 28. Core §7, Appendix C. |
| R57 | Use first status for display and for new plainkeep records. Lifecycle effects require explicit status. A backward step leaves a freeze until explicit unfreeze. Give recurring tasks one owner. | PKF §§16, 18, 20–21, 26. |
| R58 | Test every tables/2 view. Use one commit coordinator for row and file placement. Row targets address engine records by id. | PKF §29, Appendix B. Core §§4.3–4.4, 8. |
| R59 | Check the components of generated paths against link syntax. Preserve inherited filenames and report problems. Check the source and destination Git trees and the index before checkout. | PKF §8, Appendix A N/L. Core §7. |
| R60 | Record the settings each Obsidian feature or plugin needs and what was measured. | PKF §27. |
| R61 | Keep the previous version as the source for history. Retain numbered stubs where conversion sections were removed. | PKF §34. Core §16. |

## What the tests changed

The earlier real-host control moved unsaved text into another paragraph in 10 of 10 trials.
The save-then-transform route in round six used an optional precondition. Its results record
the reason to test live typing again using the byte precondition and actual owner submission.
[`proto/review6/bridge/`](../../../../proto/review6/bridge/RESULTS.txt)

The round-seven replay of the 0.11 bridge in isolated Obsidian 1.14.4 moved the marker
to the wrong paragraph twice. In the third raw write, the marker was absent from disk. The copied guarded
route refused one overlapping edit and applied one edit elsewhere, preserving typing
in both. The required-id create emitted a first file without the id and added it in a
separate modify event.
[Fresh 0.11 bridge replay](../../../../proto/review7/bridge/probe/runs/w2-20261129T201255-8aee28/baseline/evidence/repro_v11.json)


A byte-identical replacement passed a hash-only path check in 12 of 12 round-six trials. An
instance check refused six local cases. The remote observations could not distinguish the
replacement. The same carrier model recorded 23 copy misdirects with a four-scan hold and
five when it held immediately, at the cost of 420 more attention items per 300 adversarial
histories. The format now holds identity immediately. Core can delay notification.
[`proto/review6/carrier/`](../../../../proto/review6/carrier/RESULTS.txt)

On isolated Obsidian 1.14.4, a current request through the bridge listener applied once
and both observed panes matched disk. Input after saving started stayed in the edited
paragraph in one trial and in another paragraph in one trial. The overlap used CDP
text insertion after key dispatch did not type. The other trial used CDP key events.
Both requests became proposals. A fresh request that read the saved other-paragraph typing applied once and
kept it. The first driver had placed its markers elsewhere, so these counts use the
rerun that verified cursor placement. A byte-identical replacement changed the file
instance and held the request. Disabling the loaded bridge left a refused stale listener
and unchanged bytes. Obsidian updated the dirty inbound Markdown link and kept the
typing, while the competing edit held and the `.base` file stayed unchanged. A new
required-id record had both its id and first status in one initial create.
[Bridge run](../../../../proto/review7/bridge/probe/runs/w2-20261129T201255-8aee28/host/evidence/host_probe.json) ·
[Placement and unload rerun](../../../../proto/review7/bridge/probe/runs/w2-20261129T201255-8aee28/host/evidence/cursor_rerun_corrected.json)

With the plugin absent, two Properties edits and one Bases cell edit kept the quoted
20-digit value and the id text. A duplicate-key file showed no Properties and its bytes
stayed unchanged. A native template produced an id-free note with null status. A refused
or silent owner yielded a proposal in the local driver with no engine write. The closure
and OS lease checks are policy-model evidence.
[Native UI and absent bridge](../../../../proto/review7/bridge/probe/runs/w2-20261129T201255-8aee28/ui/evidence/ui_probe.json)

The write model reproduced the older owner fallback: the direct engine write ran in
300 of 300 disabled-bridge trials and garbled 163. A newline-only rewrite also passed
the semantic revision check. The new model passed 29 checks, with eight authorized
writes and zero wrong-target, fallback or duplicate writes. The platform still has to
prove closed-vault evidence before custody is available.
[`proto/review7/write/`](../../../../proto/review7/write/RESULTS.txt)

The 0.11 link resolver acted on root `Topic.md` when `notes/Topic.md` also existed. The
round-seven resolver held bare wikilink and Markdown actions before and after an index
rebuild, and verified explicit paths. The create fixture moved from one body rewrite to
one affected relation and zero rewrites. The checked native result exposed a citation
id mismatch even when action targeting held the bare link. All 18 checks passed.
[`proto/review7/links/`](../../../../proto/review7/links/RESULTS.txt)

The 0.11 name writer emitted `Q%231/Note.md` for an inherited path and the host resolver
model could not open it. The revised name and link fixture verified six generated forms.
The Git preflight fixture found one case collision in the source tree and index, with
zero in the destination. The APFS checkout that first exposed the deletion is recorded
in the earlier host evidence.
[`proto/review7/links/`](../../../../proto/review7/links/RESULTS.txt) ·
[`proto/review6/names/`](../../../../proto/review6/names/RESULTS.txt)

The 0.11 codec gave two duplicate-key files the same digest and rounded two distinct
30-digit decimals to the same value. Its written bare-string rule also collided with
a supported string. The revised codec passed 229 checks. Replay of the saved Obsidian
corpus reported zero failures. The independent reader passed 27 hand-derived probes and
all 31 shared cases, including the byte-preserving write. Matching canonical bytes required
pinning typed keys and unsupported source spans. The added large-exponent cases caught a
limit in the Decimal constructor and now preserve the source digits.
[`proto/review7/props/`](../../../../proto/review7/props/RESULTS.txt) ·
[`proto/review7/cleanroom/`](../../../../proto/review7/cleanroom/RESULTS.txt)

The revised carrier model passed 15 checks. In 300 abstract histories, 150 observed
duplicates stayed held, and the 150 unobserved copy-delete cases carried the surviving
header's id. There were zero other silent retargets, scan writes or absence tombstones.
An empty model peer rebuilt one row and one resolution exactly once despite a torn
segment, a gap, duplicate delivery and a restart. Remembered placeholder evidence held
local actions without creating shared contests. Concurrent incompatible resolutions stayed
held in both arrival orders.
[`proto/review7/carrier/`](../../../../proto/review7/carrier/RESULTS.txt)

The copied 0.11 status rule read identical note bytes as `inbox` or `active` after a
contract reorder. The new activation and lifecycle model passed 51 checks. Opening and
previewing wrote zero files. Confirmation created the contract and then the manifest,
with zero changes to pre-existing bytes. A changed note or an occupied destination
held activation. A backward status step kept the freeze through an index rebuild, and
retrying the same completion made no second successor.
[`proto/review7/library/`](../../../../proto/review7/library/RESULTS.txt)

Both 0.11 table views failed with `no such column: slug` after the old checker passed
all eight checks. On the revised SQLite schema, all 10 fixed and generated views queried.
The suite passed 53 checks. It held a generated view-name collision, rejected a stale row
token after a byte-only change, and let an unprivileged connection read the current token.
The placement model refused a file/row collision and kept row targets out of native links.
SQLite 3.42's base exact view still cannot extract some quoted unknown keys. The canonical
header retains their exact values.
[`proto/review7/tables/`](../../../../proto/review7/tables/RESULTS.txt)

## Not taken

- The reviewed 0.10 conversion and the tables/1 upgrade path were removed. No 0.10 vaults exist.
  The activation preview covers the existing Obsidian vaults the owner expects people to bring.
- A remembered path or a visibility timer cannot resolve a contested id. Similarity and hidden
  versions provide repair evidence. A stable absence cannot delete a managed record.
- The reviewed fallback from a refused bridge connection to a headless write was replaced by a
  proposal while ownership is uncertain.

## Still untested

- Live iCloud Drive and Obsidian Sync delivery of feature logs. The owner runs the fixture on
  a fresh vault, including offline rename and edit, competing first-id assignment, and a
  fresh-peer rebuild of a row and an identity resolution.
  [Owner carrier procedure](../../../../proto/review7/carrier/OWNER_TESTS.md)
- Phone tests for native template and property edits, concurrent typing and suspension around
  an acknowledged write. Earlier phone tests cover segment publication.
  [Owner phone procedure](../../../../proto/review7/bridge/probe/phone-script.md)
- The Rust-to-Obsidian slice and the third-party module ABI remain outside this round.
- Windows, case-sensitive volumes and longer journal periods remain acceptance targets.
