---
doc: page-23r
title: "Page 23 · Response to the fifth review"
kind: decision
status: record
folded_into: [pkf-0.10, core-r10]
date: 2026-11-28
---
# Page 23 · Response to the fifth review

**Status:** record, folded into [PKF 0.10](../spec/pkf-0.10.md) and [Core r10](../engine/core-r10.md) · **Date:** 28 Nov 2026

**See also:** [Page 23 · Fifth review (Codex, verbatim)](23-codex-review.md) · [Page 23 · Foundation review (Fable, verbatim)](23-fable-review.md) · [PKF 0.9](../spec/pkf-0.9.md) · [Core r9](../engine/core-r9.md)

The fifth round asked two reviewers the same question: is PKF 0.9 / Core r9 the right **foundation** for an
adopt-and-forget, Obsidian-compatible wiki, knowledge base and LLM wiki for people and agents? Sol 6.2
(Codex, its fifth review) and Fable 5.2 (a first, independent review) both answered **yes, with changes**.

The decisions below were staged first, then each was tested in `proto/review5/` after the reviewer's
failure was reproduced on copied 0.9 code, and folded into PKF 0.10 and Core r10 as amended by the tests. The results are in "Tests
and what they changed" at the end.

## Verdict

| Area | Sol 6.2 | Fable 5.2 |
|---|---|---|
| Logical structure of the format | 8 | 7 |
| Topology | 7 | 7 |
| Ontology | 7 | 6 |
| Flexibility and expandability | 7 | 6 |
| Adopt-and-forget for a non-expert | 6 | 5 |
| Agents and the LLM wiki | 8 | 7 |
| Obsidian fit | 7 | 6 |
| Engine, core and modules | 8 | 7 |
| Simplicity | 6 | 4 |

Both keep the small required part: a record is an id, a type, a flat header and a Markdown body; types are
records; paths come from stable values; one name registry; three-valued link resolution; safe to edit
anywhere. Sol's second pass on its fourth review finds 7 of 13 critical and high gaps fixed and 6 partly
fixed, none open.

Both say the same two things against it:
- **the rare, hard problems are solved in depth, and the daily, easy ones are not**: making a note in
  Obsidian, naming it, turning a capture into a note, growing a note into a page, choosing among 24 types;
- **the optional machinery reads as foundation**: tables, managed sync, transitions, attestations and the
  module sandbox sit beside the parts every vault uses, and the library is one bundle.

## Four root causes

A patch per finding would add a fourteenth mechanism to each of thirteen. The findings have four causes,
and the redesign removes those instead.

1. **The spec is organised by mechanism, not by what happens to a record.** Creating, naming, enrolling,
   retyping and moving a record are spread over adoption (§3.3, A3), names (§9), types (§8.6) and
   transitions (§21), and the commonest of them, a new file from an editor, is in none. *Fix:* one section,
   **the life of a record**, owns every step from creation to retirement (R26).
2. **Facts about a record live outside the record.** Whether a file is enrolled is device state (Sol 3);
   which file a bare link means depends on a precedence rule and on what was discovered first (Sol 4);
   where a record lives after a collection rename depends on a cohort of devices agreeing (Fable F5).
   *Fix:* **the file says what it is** (R27), **resolution never prefers** (R28), and **ids make a path
   change an ordinary plan** (R33).
3. **Types were bundled with behaviour.** A profile held both rules (citations, recurrence) and types, so a
   profile could not be adopted alone (both reviewers ran the checker: `knowledge` alone fails), and the
   special rules of `decision`, `invoice` and `entry` were prose in a profile. *Fix:* **types are data,
   behaviour is contract keys** (R30): a few generic keys that profiles define, and a library of types
   installed one at a time (R31).
4. **Foundation and options were not separated, in the format or the engine.** *Fix:* the spec is
   rebuilt in **tiers** (R37) — Files, Types, Conventions, Capabilities — with a table of what an
   adopt-and-forget vault uses; the kernel loses what is not kernel (R35); one process owns writes while
   an editor is open (R34); one queue holds everything that waits for a person (R36).

## Owner's decisions

- **File names stay kebab-case slugs.** Fable F2 proposed spaces. Declined: whitespace is a poor idea for
  file names and for processing them; a record's human title is its `# ` heading, and Obsidian can hide the
  file name (inline title off). What follows from it is R26's naming rule: an editor's unnamed file
  (`Untitled 3.md`) is named from its heading when it is enrolled. Adopted files keep their names (§9.1 now
  says so).
- **Tables stay, as an opt-in capability.** Fable F4 proposed removing them from 1.0. Declined: database
  interop is the point of a flexible format and engine. They move out of the foundation (R37) and out of
  every path an ordinary vault takes; managed sync and live transitions become optional capabilities with
  them.

## The decisions

Numbering continues from round four (R13–R25).

### R26 · The life of a record (Sol 1, Fable F1, F6, F8) · high

**Holds.** Cmd+N in Obsidian, or an agent writing `notes/foo.md`, makes a file with no id and no type: a
stray, never indexed as a record (§3.3, §8.6). Retyping one record is defined nowhere. Two meetings called
`weekly-sync` have no rule.

**Staged.** A new section, *the life of a record*, with one rule per step:
- **create** through the engine: type, title and body in; id, slug, path out. The slug comes from the
  contract's `slug` template (default `{title}`), folded to the slug grammar; when it is taken, the smallest
  free `-2`, `-3`… is appended;
- **arrive** from an editor: a new `.md` file with no id **inside a collection folder** is enrolled with
  that collection's type on first sight, automatically (it already sits where that type lives). A new file
  anywhere else (the root, Obsidian's default location) goes to the manifest's `inbox` collection
  (default `notes/`). An unnamed file (`Untitled`, `Untitled 3`, any name that is not a valid slug) is named
  from its title at enrollment, once, before anything links to it. Files that were **not** new (an
  imported folder, an adopted glob) keep the explicit, previewed batch enrollment;
- **retype**: `retype(id, type)` is one plan: validate against the new contract, keep id, slug and unknown
  keys, move when placed, ask for a kind or status the new type requires;
- **move, rename, supersede, archive, delete** keep their 0.9 rules, now in one place;
- **first run**: `init` writes the manifest, `Home.md` and the starter types, and with consent sets
  Obsidian's new-note location to the inbox collection.

### R27 · The file says what it is (Sol 3) · high

**Holds.** Sol enrolled `legacy/example.md`, which wrote no byte; a fresh copy of the vault saw it as
unenrolled, because enrollment was device state. A new `recipe` contract claiming an occupied `recipes/`
turned an adopted file into a managed one under the reader.

**Staged.** **A file is a record when its header has a `type` that names a contract and an `id`**, and
nothing else decides it: no device state, no history. A3's five states shrink to two facts read from the
bytes (has a valid `type` and `id`, or not) and one review state (`duplicate-id`: two files with one id;
the later path gets a new id on confirmation). A contract whose collection folder already holds files
that are not its records is **refused activation** until a previewed batch enrollment takes them over or
the contract chooses another folder.

### R28 · Resolution never prefers (Sol 4) · high

**Holds.** A bare `[[setup]]` in adopted `legacy/guide.md` reached `notes/setup.md`, then silently
switched to a newly discovered `legacy/setup.md`, because L4 looks in the linking record's own folder scope
first.

**Staged.** A bare name's candidates are **every record whose name key matches in a scope the link can
see**, folder and vault together; more than one is `ambiguous`. No scope has precedence, as no path
suffix already has over a full path. The engine keeps each link's last target id in its index, and a
change that makes a resolved link ambiguous or point elsewhere is reported (`became-ambiguous`,
`retargeted`) with the old target and a repair (write the path form). The engine writes the path form for
every link that crosses scopes. `shadows-folder-scoped` goes.

### R29 · Drafts are normal (Sol 1) · medium

**Holds.** §14's Typed level requires that "every link resolves", and Core §4.4 validates a plan's result
against Typed conformance, so an unrelated broken link anywhere can stop an agent filing a source.

**Staged.** Body links may be unresolved: a link to a page not yet written is a diagnostic (`unresolved`),
as in Obsidian. Typed requires typed relations (link-valued properties) to resolve. A plan is refused only
for faults it introduces, on records it changes.

### R30 · Types are data; behaviour is contract keys (both) · high

**Holds.** `decision-changed-after-accept`, `invoice-changed-after-issue`, `duplicate-invoice-number`, the
journal's period slugs and the note's word limit are special rules in profile prose; `kind_fixed` exists
for one type; a contract that links a type the vault does not have fails (both reviewers' checker runs).

**Staged.** A small set of generic contract keys, each defined once in Part II:
- `frozen`: sections and keys a status locks (`frozen: ["Decision @accepted"]`, `frozen: ["* @issued"]`);
  an edit keeps its bytes and raises `changed-after-<status>`;
- `unique`: properties unique across the vault from a status on (`unique: ["number @issued"]`);
- `slug`: the naming template (R26); `{period}` for journal entries, `{start:date}-{title}` for meetings;
- **kind scopes everywhere**: `statuses`, `required` and contract limits take `@kind` the way properties
  already do, so an area can have `active paused archived` and never `done`;
- `kind_fixed` and the `{kind}` placeholder are removed: a kind is metadata and a correction never moves a
  file;
- **a contract is valid on its own**: `link(t)` to a type the vault lacks is a warning (`type-absent`) and
  validates as `link(any)`; a neighbour named in `## Not this` may be absent. The near-duplicate check is
  advice. Only uniqueness and the shared property vocabulary span contracts.

### R31 · The library: one page type, installed a type at a time (both) · high

**Staged.**
- **`note` is the one page type** and absorbs `doc`: no word limit, a plain template, kinds `topic concept
  guide reference howto claim question answer research spec runbook policy`, statuses `draft active
  snapshot superseded`. The atomic-claim discipline (one idea, a title that states it, `## Evidence`, a
  word limit) is the kind `claim` under the `knowledge` convention. `contested` is derived from reviews,
  not a status;
- **`source`** at `{created:yyyy}/{slug}`;
- **areas**: `projects: links(project)` on `project` (its area or parent), `person` and `organization`;
  the engine's egress policy follows `projects` links transitively;
- **the library is a catalogue of types, not profiles.** Each type is one installable item with the
  conventions it uses. `init` installs the **starter set**: `note`, `hub`, `source`, `capture`, `task`,
  `project`, `entry`, `person`. Others are added when first used. A contract in `types/` is the vault's
  own copy and authoritative; it records `library: note@1`, and a newer library version is offered as a
  diff, never applied.

### R32 · No reserved names (Fable F8) · medium

**Staged.** `types/` is folder-scoped (`[[types/task]]` links a contract), so a vault about agents can have
notes named `agent`, `skill` and `prompt`. The rule "a slug MUST NOT equal a type or collection name" goes;
a collection's hub is an ordinary hub. The slug `vault` stays the manifest's.

### R33 · A path change is a plan (Fable F5) · high

**Holds.** Renaming `docs/` to `wiki/`, changing a path template or dropping a used kind is a §21
transition: a frozen cohort, every member's promise, a phone in a drawer blocking it, and in carrier mode
a cutover that hides the collection.

**Staged.** Ids are stable, so **a change of path is a batch of verified moves in one ordinary plan**, in
both sync modes. **A late edit at a former path** (an offline device saves the old file after the move
arrives) is recognised by its id: a value against the moved record's base, imported as an edit or a
sibling, and the stray old path is cleared through custody. Transitions remain only for what changes how
records are stored or read: files ↔ rows, and format upgrades.

### R34 · One write owner per context (Sol 2) · high

**Holds.** The CLI or MCP server can open a vault with its own engine while Obsidian holds unsaved text
in an open note; the writer lock orders plans but cannot see an editor buffer.

**Staged.** Each context has at most one **write owner**, registered in device state with a heartbeat.
While Obsidian runs with the plugin, the plugin's engine is the owner, and every other engine (CLI, MCP,
scheduler) **submits** plans to it over a local socket and reads freely. No owner: an engine takes the
writer lease itself. An owner that is registered but does not answer: the plan becomes a proposal, never a
direct write.

### R35 · A smaller kernel (both) · medium

**Staged.** The journal writer becomes the `journal` module (part of `action`): it subscribes to committed
plans and writes **one line per run**. JSON Canvas leaves Part I for `media`; Part I keeps assets opaque.
The kernel graph uses **one resolver, PKF's**; Obsidian's measured choice is a host diagnostic from the
`obsidian` profile.

### R36 · One attention queue (Fable F10) · medium

**Staged.** Every outcome that waits for a person (absences, `unreadable`, conflicts and siblings,
`overwritten-after-apply`, `id-lost`, `duplicate-id`, `became-ambiguous`, contested and partial plans,
proposals, `changed-after-<status>`, unverified retention) is an item in one queue, `attention()` in the
editor API, with a **class**, a **default action** and, where the default is harmless, an **age-out**
(an absence in carrier mode defaults to "stays deleted" after 30 days). The test histories report items per
month.

### R37 · The spec in tiers (both) · high

**Staged.** PKF 0.10 is rebuilt, not amended:
- **Part I · Files**: the vault, records, the header, names, links, assets, sections, the life of a
  record, conformance. Nothing optional;
- **Part II · Types**: contracts, datatypes, paths, the generic contract keys, the property vocabulary,
  adding and changing a type, the library;
- **Part III · Conventions**: `knowledge` (citations, freshness, hubs, claims), `evidence` (reviews,
  corrections, redaction, purge: opt-in, split from `knowledge`), `media` (seals, derived data, canvases,
  drawings), `action` (recurrence, periods, the journal), `obsidian` (the host);
- **Part IV · Capabilities**: `replication` (carrier mode; managed mode an option inside it), `tables`,
  transitions;
- **Part V · Around the format**: versions, exports and backups, the conformance suite;
- **a foundation table** first: what an adopt-and-forget vault uses (Files, Types, the starter set,
  `knowledge`, `action`, `obsidian`, carrier replication when it has more than one device) and what it
  never needs to know about.

Extraction provenance moves from eight header keys into the derived section's fence info, where it
travels with the text it describes.

### R38 · The LLM wiki as a recipe (Sol 7) · medium

**Staged.** No new type. A wiki is a topic hub linked from `Home.md` with a maintained `## Index` and an
append-only `## Log`, one line per compile run; sources are `source` records with a captured version;
pages are `note` records citing sections. The agent searches before it creates, proposes by default, and
a person can grant routine apply rights for that hub's scope.

### R39 · Loose ends from the second pass (Sol 0) · low

**Staged.** Appendix C's canonical JSON is RFC 8785 (JCS); a snapshot during a partial plan shows only
committed steps and the plan's state; an MCP consumer is a destination of the egress policy, local or
remote; the lone-CR vectors (W49) are regenerated.

## Not taken

- **Spaces in slugs** (Fable F2) and **removing tables** (Fable F4): the owner's decisions above.
- **Removing managed sync** (Fable §4): it stays, as an option of the `replication` capability that no
  ordinary vault turns on.
- **Removing the module sandbox** (Fable §4): it stays in Core as the third-party path, marked as not
  needed for first-party modules.

## Tests and what they changed

Three areas in `proto/review5/`. Each reviewer's failure was first reproduced on copied 0.9 code, then each
staged decision was built and tested, and the tests changed 28 of the rules as first written: F1–F16 (files),
S1–S9 (sync) and L1–L3 (library). Every rule below is in [PKF 0.10](../spec/pkf-0.10.md) or
[Core r10](../engine/core-r10.md) as amended.

| Area | Reproduced on 0.9 | Redesign | Amendments that changed the staged rule |
|---|---|---|---|
| **Library** (`library/`, R30–R32, the contract side of R26) | Each profile alone failed its checks (knowledge 11 findings, action 19, media 4) and every one of the 24 types failed alone; 48 words reserved; a second `Weekly sync` had no name; a kind correction moved a source; a grown note had to become a doc; an area could be `done`; an area rule missed a project's tasks; locks and unique numbers existed only in prose | 22 types; every type, every pack and 3,000 random subsets install with no error; behaviour keys `slug`, `frozen`, `unique` and kind-scoped statuses tested; retype; transitive area matching | **L1** a retype from a frozen status is a frozen edit (an issued invoice escaped its lock); **L2** a slug is computed once, and later edits never rename; **L3** journal entries get ids derived from their period (a laptop and a phone each made today's entry) |
| **Files** (`files/`, R26 arrival and naming, R27, R28, R29) | 9 failures: an enrolled file unenrolled on a fresh copy; a new contract turning an adopted file managed; a discovered sibling silently taking `[[setup]]`; Cmd+N and agent files with no way in; an unrelated draft link refusing a plan | 39 tests: membership from bytes on every copy; activation over an occupied folder refused until a batch; arrivals enrolled by one plan; `became-ambiguous` with repairs; plans judged by what they introduce. 35 of the kit's link vectors change outcome, each classified | **F1** a record needs a string `type` and `id`, not a present contract; **F2** one keeper rule for duplicate ids; **F3** activation is `status: active` in the contract; **F4** arrival ids derived from bytes; **F5** repository convention files unmanaged; **F6** one slug fold with vectors; **F7** title order; **F8** plugin files; **F9** only the root and the new-note folder go to the inbox; **F10** an arrival keeps its name only if it is its own fold and free; **F11** a renamed arrival keeps its name as an alias and its links follow; **F12** the activation preview lists records elsewhere; **F13** a plan is refused for faults on typed relations it breaks, and rewrites body links it would retarget; **F14** templates are unmanaged and carry no id; **F15** an engine-chosen name is free in every scope that could see it; **F16** candidates are every registry entry |
| **Sync** (`sync/`, R33, R34, R36) | Plain moves under 0.9's rules: 15 silent duplicate ids for 5 late edits, `docs/` back; a transition unadmitted 300 of 300 rounds with one silent member; an independent engine garbling 163 of 300 trials under unsaved text | Path plans: 0 duplicates, 0 lost, and 200 random histories with 0 violations (0.9's baseline: 1,770 silent duplicates). Write owner: 0 garbled, 0 lost, 0 applied twice for a healthy owner, a crash, a hang, a race and an exit mid-plan. Attention: 4.0 absences, 22.0 conflict items and 0.1 duplicates a month | **S1** the `former` chain; **S2** concurrent locations resolved per collection; **S3** a hold before `duplicate-id`; **S4** multi-segment plans, bounded deletes; **S5** a refused connection means no owner, an unanswered one a silent owner; **S6** deadlines; **S7** exclusive registration, view hosts, idempotency ids; **S8** an absence ages out only when no member still has the record; **S9** an unanswered conflict closes without logging a resolve |

**What the tests showed about the decisions themselves.** R33 as staged judged a late edit against the
record's current base, which overwrote an edit made between two moves; it is the hash recorded for that path.
R34 as staged could not tell a crashed owner from a hung one. R36's only named default was unsafe: it
reproduced 0.7's tombstone failure. Each is fixed by the amendment named above.

**Still untested**: the plugin as a real socket owner in Obsidian; Obsidian running without the plugin (a
`workspace.json` guard is proposed, Core r10 §4.6); arrivals in the real app (inline-title timing, localised
placeholder names, the core Templates plugin); real carriers renaming 50 or more files; the cost of
resolution without precedence on real adopted wikis; two devices naming two arrivals of one title
differently.
