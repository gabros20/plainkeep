---
doc: page-25r
title: "Page 25 · The Obsidian-native format: decisions"
kind: decision
status: record
folded_into: [pkf-0.11, core-r11]
date: 2026-11-29
---
# Page 25 · The Obsidian-native format: decisions

**Status:** record, folded into [PKF 0.11](../spec/pkf-0.11.md) and [Core r11](../engine/core-r11.md) · **Date:** 29 Nov 2026

**See also:** [Page 25 · Review of the Obsidian-native plan (Codex, verbatim)](25-codex-review.md) · [PKF 0.10](../spec/pkf-0.10.md) · [Core r10](../engine/core-r10.md)

**Status:** x

After round five, experiments in real Obsidian (`proto/review5/obsidian-linkfirst/`) showed that a plugin can create
`kitchen-plan.md` at the moment a link is clicked, and that Obsidian's `FileManager.renameFile` rewrites every link form.
They also showed what it all cost: a hook on the link click, a second rule (the arrival rule) for every other way a note
is born, a rename while the person may still be typing, and a link rewrite after it, all to spell one file name
differently. The owner asked whether slug names solve a real problem, and decided:

> "Let's simplify the format design and core and modules by letting these work closer to how Obsidian works … reduce the
> friction to near zero between the format and Obsidian … with the least amount of plainkeep plugin post-processing … If it
> doesn't matter for the system and processability, why fight it."

A plan was written, reviewed by Sol 6.2 with the full context ([Page 25 · Review](25-codex-review.md)), amended, approved by
the owner, then built and tested in `proto/review6/`. This page records the decisions (R40–R50), what the tests changed, and
what is still untested. They are written into [PKF 0.11](../spec/pkf-0.11.md) and [Core r11](../engine/core-r11.md).

## The review, in short

Sol 6.2: "Make PKF Obsidian-native. Drop slugs and delete the arrival pipeline." It agreed with three of the four open
decisions and changed the fourth: navigation follows Obsidian, but anything plainkeep **acts** on needs one unambiguous
target, because the same link went to different files in Obsidian 1.14.4 and 1.15.1. It also asked for: ids required for
durable references, explicit admission to managed sync, a zero-write opening, a 0.10 conversion, the smaller carrier promise
stated, the safe write route kept exactly, and pinned header and hash rules. All were taken.

## Decisions

| | Decision | Where |
|---|---|---|
| R40 | **Names are titles.** No slugs. A portable-name check and a collision key that report and never rename; names plainkeep writes follow Obsidian's style (` 1`, ` 2`) | PKF §8 |
| R41 | **Two link functions.** `navigate` is Obsidian's resolver; `target` acts only on one target Obsidian also opens. Aliases never resolve | PKF §9 |
| R42 | **The header is Obsidian's YAML**, read by a pinned value model; the hash is computed from values; writers change only the keys they edit | PKF §6–7 |
| R43 | **Every Markdown file is a note.** `type` and `id` are optional; ids for durable references, written as a verified step; contested ids shown, never fixed silently | PKF §5, §12 |
| R44 | **Types are a feature**: contracts in `plainkeep/types/`, a creation folder, an ordinary Obsidian template, a naming format, an id rule; nothing is ever moved because of its type | PKF Part II |
| R45 | **The life of a note** is open, create, edit, retype, rename, retire; renames are the host's | PKF §13 |
| R46 | **Opening writes nothing**; the manifest appears with a feature; `ignore` globs; a previewed 0.10 conversion | PKF §4, §34.1 |
| R47 | **Obsidian settings are recommended, never forced**; renames become proposals while link updates are off; the plugin is a bridge with no hooks | PKF §27, Core §9 |
| R48 | **Carrier mode**: the carrier owns bytes and paths; the log carries rows and feature state only; the weaker promise stated | PKF §28.3, Core §7 |
| R49 | **The safe write route** (save the open views, then check the precondition inside one `Vault.process`) for every write while Obsidian is open | PKF §27, Core §4.6 |
| R50 | **A smaller kernel**: no arrivals, naming, placement or registry; types move into a `types` module | Core §2 |

## What the tests changed

Each finding was measured in real Obsidian 1.14.4 and 1.15.1 (isolated profiles, real key and mouse events) or in the
simulations, and changed the design before it was written down.

| Finding | Change |
|---|---|
| **Obsidian's tie order changes per launch**, not per version: three launches of one version gave three orders; deleting and re-creating a file moved it to the end (`links/`) | `navigate` returns the candidates for a tie; no version pin |
| `[[b/x8]]` has one aligned suffix, but Obsidian opens a shorter non-aligned match; two Markdown links were shadowed by Obsidian's name search (`links/`) | `target` adds `unaligned-competitor` and a final agreement check (`host-differs`); 0 disagreements with Obsidian wherever it resolves |
| `[[a.b]]` opens an attachment `a.b` even when `a.b.md` exists; `./` links fall through to the suffix search; a malformed `%` makes a Markdown link vanish (`links/`) | Written into `navigate` and the parse; plainkeep's written forms avoid the three cases where Obsidian's own forms miss their target |
| Link matching is ECMAScript `toLowerCase`, not a case fold (`links/`) | Pinned (`jscase.py`); collisions on disk use a full fold instead |
| Obsidian's two header readers disagree on a BOM, lone CRs and a loose closing fence, and its writer then damages the file; `processFrontMatter` rewrote 81 of 162 headers on a no-op call (`props/`) | Header location and diagnostics pinned; plainkeep never writes those headers and never uses `processFrontMatter` |
| YAML 1.2 core reading: `yes` is text, `0x1F` is 31, `017` is 17, big integers rounded (`props/`, 0 disagreements on 184 files and 3,134 probes) | The value model; non-portable numbers as quoted text; `yes`/`no`/`on` quoted for YAML 1.1 readers |
| A template value overwrites an existing note's value on *Insert template*, even `""` (`library/`) | Templates give a value only to `type`; other keys are `key:` or `[]`; a record without `status` is in its first status. Inserting into an existing meeting then only retyped it |
| `types/task.md` and `templates/Task.md` collided; `[[Task]]` with no note silently opened the template (`bridge/`, `library/`) | Contracts are `plainkeep/types/<name>.type.md`, templates `<Name> template.md`; `[[Task]]` stays unresolved until the person writes it |
| `id` in a contract is the contract's own identity (`library/`) | The key is `ids` |
| Daily notes creates nothing while its folder is missing (`library/`) | Enabling the journal creates the folder (a feature-enable write) |
| Obsidian's plain `Vault.process` moved unsaved typing into another paragraph 10 of 10 (`bridge/`) | The safe route, measured: 20 of 20 refused with typing kept, 20 of 20 applied with typing kept |
| A path and revision reference landed an agent's write in another note 12 of 12 when that note took the old path with identical bytes (`carrier/`) | Path references never outlive one operation; anything kept longer is by id |
| Resolving ids from bindings misdirected 611 references; device-local holds disagreed (`carrier/`) | Identity rules E1–E8: headers only, a settle hold, holds and resolutions in the log, confirmed deletes remembered, lost id lines detected |
| Deriving ids from bytes gave one id to two different notes (`carrier/`) | Not used; records plainkeep creates get their id at creation |
| A case-only pair on a git branch made a checkout delete another branch's note on APFS (`names/`) | Collisions checked in the git index and before a checkout; key NFC(fold(NFD)) on Unicode 16.0 |

## Not taken

- **Keeping slugs with a smarter plugin** (the 0.2 prototype worked in all six scenarios): it needs a hook on Obsidian, a
  rename after every other way a note is born, and noisier links, to buy a different spelling.
- **Ids on every note**: brings enrollment back; a note made on a phone with no plugin must simply work.
- **Following Obsidian's pick for duplicate names in every case** (the plan's first D4): an agent could edit the wrong note
  after a restart.
- **Byte-derived ids** for the first-id race: they collided on identical bytes.
- **Title display in the file list and tabs**: needs patching Obsidian's internal views; slugs are gone, so titles show
  natively anyway.

## Still untested

- Obsidian open with the bridge disabled (writes become proposals): detection in the real app.
- The first-id race and the identity rules on real carriers (iCloud, Obsidian Sync), not only modelled ones.
- Headers edited through the Properties panel (only `processFrontMatter` was measured), Bases cell edits, mobile.
- Windows and case-sensitive volumes for names and links.
- Week, month, quarter and year journal entries (Obsidian's core plugins only make daily notes).
