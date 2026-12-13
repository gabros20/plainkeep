---
doc: pkf-0.16-conventions
title: "PKF 0.16 · Conventions"
kind: spec
status: superseded
superseded_by: pkf-0.17-conventions
supersedes: pkf-0.15
date: 2026-12-10
---
# PKF 0.16 · Conventions

**Status:** superseded by [Conventions 0.17](pkf-0.17-conventions.md) · **Date:** 10 Dec 2026 · **Part of:** [PKF 0.16](pkf-0.16.md) · **Replaces:** [PKF 0.15](pkf-0.15.md) §§23–26 (Part III)

**See also:** [PKF Essentials 0.16](pkf-essentials-0.16.md) · [Core r16](../engine/core-r16.md) · [Page 34 · Decisions](../pages/34-review-response.md) · [Files](pkf-0.16-files.md) · [Types](pkf-0.16-types.md) · [Operations](pkf-0.16-operations.md) · [Hosts](pkf-0.16-hosts.md)

This part defines the four conventions of PKF 0.16: `knowledge` (pages, citations, freshness, hubs, an LLM wiki, an
organisation's wiki and procedures), `action` (areas, tasks, recurrence, periods and the journal, locks), `evidence`
(reviews and corrections; **deferred**) and `media` (seals, captured and derived data, transcripts, drawings and
canvases). It is for implementers of the `knowledge`, `action` and `media` claims (§1.3), for authors of library
types (Types §10), and for anyone who keeps a wiki, a task list or a media archive in a PKF vault and wants other
tools to read it the same way. Everything here sits on [Files](pkf-0.16-files.md) and [Types](pkf-0.16-types.md): a
reader that implements neither convention still reads every note. MUST, SHOULD and MAY follow RFC 2119.

## 1. Scope

### 1.1 What a convention is

A **convention** gives meaning to type-note keys, record properties and body sections that some types use, and adds
checks an implementation runs on those records. It adds no types: the library's types name the conventions they use
in their `uses` key ([Types §§9–10](pkf-0.16-types.md)). A convention is plain data in notes. Every line it defines
is readable in Obsidian, in any Markdown editor and on GitHub without the convention being implemented, and a person
can follow it by hand at adoption level A0.

A convention never moves a file, never decides a type from a folder, and never writes behind a person: everything a
convention's implementation changes goes through [Operations](pkf-0.16-operations.md) with a preview.

### 1.2 Enabling a convention, and the write fence

A vault lists the conventions it uses in its manifest's `features`, with a version (`knowledge@0.16`; a bare name
means the suite version), [Files §4](pkf-0.16-files.md). Enabling one is an activation with a preview (Files §4).

- A reader that does not implement a listed convention MUST still read every note under Files and SHOULD say which
  conventions it ignores.
- An implementation that does not implement a listed convention MUST NOT make structured writes to the notes whose
  type uses it (Files §4's write fence). It MAY still append to or edit those notes when the person drives the edit
  (Operations level 1, the person running it).
- `evidence` is deferred (§4). An implementation of 0.16 is not expected to claim it; a vault that lists it fences the
  notes whose type uses it, as above.

### 1.3 Claims

An implementation claims a convention in its claim document ([Suite §3.2](pkf-0.16.md)):

| Claim | Part | Meaning |
|---|---|---|
| `knowledge` | Conventions | Implements §2: claims and `max_words`, citations and drift, freshness and owners, hubs, the LLM wiki's log line |
| `action` | Conventions | Implements §3: areas, recurrence of task notes, periods and their names, the journal line, locks and numbers through Types' behaviour keys |
| `media` | Conventions | Implements §5: the seal, `file_sha256`, derived data and its provenance, re-extraction, transcript anchors, the canvas reading |
| `evidence` | Conventions | Reserved while §4 is deferred |

Each claim depends on `files-read` and `types`, and on `checked-write` when the implementation writes. A claim's
evidence is the kit's `vectors/conventions/<name>/` (Suite §4). Until the kit exists, the vectors are those cited in
each section (`proto/…`); they migrate to the kit in M0–M2.

### 1.4 Diagnostics

Effects: **hold** stops the structured writes or actions that depend on the finding until a person resolves it;
**refuse** rejects the request; **report** informs and changes nothing.

| Code | Convention | Severity | Effect | Meaning |
|---|---|---|---|---|
| `claim-too-long` | knowledge | warning | report | A `claim`'s current text is longer than its type's `max_words` (§2.1) |
| `citation-drift` | knowledge | warning | report | A citation's target changed; `details.status` is one of the drift states of §2.2 other than `ok` |
| `citation-malformed` | knowledge | warning | report | A line in a citation section that starts like a citation does not match the grammar of §2.2; it is kept as text |
| `freshness-due` | knowledge | info | report | A page's `checked` plus its `volatility` window is on or before today; details: the page's `owners` (§2.3) |
| `owners-missing` | knowledge | info | report | A page whose type or the vault's policy expects review owners has no `owners` (§2.5) |
| `hub-orphan` | knowledge | info | report | A page is linked from no topic hub (§2.3) |
| `period-name` | action | warning | report | An `entry`'s name does not match its kind's period form (§3.3) |
| `recurrence-owner-unclear` | action | warning | hold | A task note's recurrence is claimed by more than one owner, or its owner is unclear; no successor is created until the person chooses (§3.2) |
| `seal-broken` | media | warning | report | A record's sealed sections no longer hash to its `sha256` (§5.1) |
| `file-digest-mismatch` | media | warning | report | A captured file's bytes no longer hash to its `file_sha256` (§5.2) |
| `derived-edited` | media | info | report | A derived fence's text no longer hashes to its `sha256`: a person edited it; re-extraction writes beside it (§5.4) |
| `canvas-unreadable` | media | warning | report | A `.canvas` file is not valid JSON Canvas; it is an opaque asset and contributes no links (§5.8) |
| `evidence-changed-since-review` | evidence | info | report | Deferred (§4.1) |
| `correction-conflict` | evidence | warning | report | Deferred (§4.2) |
| `purge-incomplete` | evidence | warning | report | Deferred (§4.2): a purge could not reach every copy; details list what it could not reach |

`id-path-mismatch` (a citation's link opens a note with another id) and `external-unavailable` are Files' codes
([Files §§9, 10.3, 15](pkf-0.16-files.md)); `lfs-pointer` is the `git` profile's ([Hosts §3](pkf-0.16-hosts.md)).
`template-date-in-journal` and `header-in-body` are Types' codes ([Types §7](pkf-0.16-types.md)); `frozen` and
`unique` violations are Types' behaviour-key codes ([Types §9](pkf-0.16-types.md)).

## 2. `knowledge`

Pages, sources, citations, freshness, owners and hubs: what a personal wiki, a knowledge base, an organisation's
wiki and procedures, and an LLM wiki need.

| Key | Where | Meaning |
|---|---|---|
| `max_words` | type note | The word limit of a `claim`'s current text, optionally scoped to kinds (`250 @claim`) |
| `superseded_by` | record, `link` | The record that replaces this one |
| `checked` | record, `date` | The day a person or an approved run last confirmed the page is still true |
| `volatility` | record, `enum(stable, slow, medium, fast, live)` | How fast the page goes stale (§2.3) |
| `owners` | record, `links(person)` | The people who answer for the page and review it when it is due (§2.3) |

### 2.1 Pages

A `note` is a page of your own and grows by editing: one line or many sections, a topic, a guide, an answer, a
procedure. Nothing about its length or shape changes its type.

**Claims.** The convention adds one strict form, the kind **`claim`**: one idea, titled as a sentence that states it.
Its current text (everything before the first `## `) is rewritten in place and stays within the type's `max_words`
(`250 @claim` in the library); longer text is `claim-too-long`. It has an append-only `## Evidence`
([Types §9](pkf-0.16-types.md) `append_only`) and a `## Related` section that links in sentences. A note may become
a claim, and a claim a note, by changing its kind; neither moves the file. `max_words` without a kind scope applies
to every record of the type. Words are counted as runs of non-whitespace characters, Unicode `White_Space`
separating them, in the current text with code spans counted and fenced blocks not counted.

**Supersession** (notes, decisions and any type with `superseded_by`): `status: superseded` plus
`superseded_by: "[[Name]]"` (or the Markdown-link form, [Files §9.4](pkf-0.16-files.md)); the record is kept.

### 2.2 Citations

A citation is one line in an append-only section:

```
- 2026-11-27 · [[/AI report#Results]] · revenue grew 12% · cite:pk_7d2ewkcq4ab35f6exd2k/3f2a9c1e5b7d0a42 · "grew 12% year on year" ^e7k2m9
```

In a vault whose manifest says `links: markdown` ([Files §9.4](pkf-0.16-files.md)), the same citation is written

```
- 2026-11-27 · [AI report › Results](../Reports/AI%20report.md#Results) · revenue grew 12% · cite:pk_7d2ewkcq4ab35f6exd2k/3f2a9c1e5b7d0a42 · "grew 12% year on year" ^e7k2m9
```

The grammar. Fields are separated by ` · ` (space, U+00B7, space):

```
citation  = "- " date " · " link " · " text " · " cite [ " · " quote ] " ^" anchor
date      = YYYY-MM-DD
link      = a wikilink or a Markdown link (Files §9.1) that names a section or a block of the target
text      = free text without " · "
cite      = "cite:" id "/" selector          ; id: Files §12; selector: Files §11
quote     = a JSON string in double quotes
anchor    = the line's block id (Files §11)
```

- The **link** is readable and is rewritten on rename by the host. It MUST name a section or block that exists when
  the citation is written. Writers use the vault's link form for new citations and keep the form of an existing one.
- **`cite:<target id>/<selector>`**: the target's id, which survives anything the link does not, and the selector
  of the cited section (Files §11) as it was when cited. An implementation compares the clickable link with the id:
  it uses `navigate` (Files §9.2) to see what the link opens, and if that note has a different id it reports
  `id-path-mismatch` ([Files §15](pkf-0.16-files.md)) with the expected id, the actual id and the observed path, and
holds actions through the
  citation. Ambiguous navigation is held for review. The citation keeps its durable id, and any change to the visible
  link is an explicit repair. **Writing a citation to a note without an id first gives the note one**, as a verified
  step of the same plan ([Files §12](pkf-0.16-files.md), [Operations §4](pkf-0.16-operations.md)). This is the
  reference that justifies minting it; nothing else in this convention mints ids.
- An optional exact **quote**, matched with whitespace collapsed (each run of Unicode `White_Space` is one space,
  and the ends are trimmed).
- The trailing ` ^id`, the line's identity.

A citation line is written in an append-only section (`## Evidence`, or any section a type note lists). Correcting
or retracting one is the `evidence` convention's business (§4); without it, a writer simply adds a new line. A line
in such a section that begins `- ` and a date but does not match the grammar is kept as text and reported
`citation-malformed`.

**Drift.** For each citation the implementation reports one state: `ok`; `moved` (the selector was found in another
section or block of the target); `text-changed`, with one of `quote-present`, `quote-moved`, `quote-gone` or
`no-quote`; `section-gone`; `target-deleted`; `target-missing`. Every state but `ok` is a `citation-drift`. Renames,
title edits, child sections and block anchors never drift.

Vectors: citations and drift (`proto/review4/`), citation mismatch (`proto/review7/links/`); they migrate to the
kit's `vectors/conventions/knowledge/`.

### 2.3 Freshness, owners and hubs

**Freshness.** `checked` (a date) and `volatility`. The windows are `stable` (never due), `slow` 365 days, `medium`
180, `fast` 90 and `live` 30. A record is due when `checked` plus its window is on or before today, where "today" is
the date in the manifest's `timezone` ([Files §4](pkf-0.16-files.md)) at the query's captured instant
([Query §2](pkf-0.16-query.md)). A record with `status: snapshot` or `status: superseded` is never due. A record with
`volatility` and no `checked` is due. A due record is `freshness-due`.

**Owners.** `owners` names the people who answer for a page: they are asked when it falls due, and they are the
reviewers of a proposed change to it. `owners` is content, like any relation: it grants nothing. Who may merge or
apply a change is decided by the Git host's permissions, the engine's policy or the hosted service
([Suite §2](pkf-0.16.md), Organisations). A due page's report names its owners.

**Confirming a page.** A person (or a run with an approved grant, §2.4) who checks that a page is still true sets
`checked` to today's date in the same edit as any correction. Setting `checked` without reading the page is not a
review, and an implementation MUST NOT set `checked` on its own initiative.

**Hubs** (`type: hub`, built in) are records whose job is to link. Kinds: `home` (the home page), `type` (lists one
type's records), `topic`, and `space` (a page whose body holds a saved view). A note SHOULD be linked from at least
one topic hub; one that is not is `hub-orphan`. **Tags** SHOULD NOT encode what the format already encodes (a type,
a status, an area).

**Views in hubs.** A `space` hub's view is the host's: an Obsidian ` ```base ` block or an embedded `.base` file,
evaluated by Obsidian ([Hosts §2](pkf-0.16-hosts.md)). PKF does not evaluate the Bases dialect. An implementation that
claims `query-1` MAY generate such a block from a level-1 filter ([Query §6](pkf-0.16-query.md)); the generated
block is the host's from then on. A hub that must work outside Obsidian, on GitHub or in another editor, also lists
its pages as links (an index, as in §2.4).

### 2.4 The LLM wiki

An agent-maintained wiki uses only the types above, so it works in any vault that has them and opens in Obsidian or
on GitHub as ordinary pages:

- **the wiki** is a topic hub, linked from the home hub, with a `## Index` the agent maintains (one line per page,
  grouped by topic) and an append-only `## Log`: one line per compile run,
  `- 2026-11-28 · run:<id> · 3 sources · 2 pages created, 5 extended · [[page]] … ^id`;
- **inputs** are `source` records, each with the version it was captured from (`captured`, a sealed `## Content` or a
  `file_sha256` twin, §5);
- **pages** are `note` records that cite sections of their sources (§2.2), linked from the index;
- **a run** searches before it creates, extends a page rather than duplicating it, and cites what it used. It is
  **proposed** by default ([Operations §6](pkf-0.16-operations.md)); a person may grant routine apply rights for that
  hub's scope ([Core r16 §6.2](../engine/core-r16.md)). The run's receipt (Operations §6) is the machine record; the
  `## Log` line is the one a person reads. In a Git-hosted vault a run's proposal MAY be a pull request
  ([Hosts §3](pkf-0.16-hosts.md)).

### 2.5 An organisation's wiki and procedures

An organisation that keeps its wiki and its standard operating procedures (SOPs) in a Git repository
([Hosts §3](pkf-0.16-hosts.md)) uses this convention unchanged. Nothing below needs plainkeep; at A0 people and
agents follow it by hand, at A1 the kit's `pkf lint` checks it.

| Need | How the convention serves it |
|---|---|
| Wiki pages, guides, references | `note` records of kinds `topic`, `concept`, `guide`, `reference` (Types §10 library), linked from topic hubs |
| Procedures and policies | `note` records of kinds `howto`, `runbook` and `policy`. A procedure is a page that grows by editing; its steps are ordinary Markdown lists |
| Who keeps a page true | `owners`, a list of `person` records (one per member who answers for the page) |
| Reviews on a cadence | `checked` and `volatility`. A runbook for a changing system is `fast` or `medium`; a policy `slow`. `pkf lint` (A1) or the knowledge module (A2 and up) lists `freshness-due` pages with their owners. A scheduled CI job MAY post that list where the organisation reads it |
| Changing a procedure | A pull request that edits the page and sets `checked`, reviewed by one of its `owners`. Whether an owner's approval is required is the Git host's rule (for example a code-owners file), not a key in the note |
| Replacing a policy | A new record; the old one gets `status: superseded` and `superseded_by` (§2.1). Its history stays in Git ([Hosts §3](pkf-0.16-hosts.md)) |
| A home page people find | The home hub, `kind: home`. On GitHub the folder's `README.md` is shown first; a repository MAY make `README.md` its home hub, since PKF prescribes no file name for it |
| Links that work on GitHub | The manifest says `links: markdown` ([Files §9.4](pkf-0.16-files.md)); hubs and citations use relative Markdown links |
| Agents | `AGENTS.md` at the root points agents to Essentials and the PKF skill ([Hosts §3](pkf-0.16-hosts.md)); an agent's changes arrive as proposals (pull requests) |

A vault's policy MAY expect `owners` on some kinds (for example every `runbook` and `policy`); the expectation is
the type note's `required` ([Types §3](pkf-0.16-types.md)) or, softer, a lint setting of the implementation, and a
page that lacks owners where they are expected is `owners-missing`.

## 3. `action`

What you do and track, at work and in the rest of life.

### 3.1 Areas

**One vault holds a person's whole life**, work and personal together, or an organisation's work. A meeting with a
client and coffee with a friend are both meetings; what part of life a record belongs to is an **area**: a `project`
of kind `area` (`health`, `family`, `home`, `finances`, a client, a team) that the record links in `projects`. A
project names its area, or its parent project, the same way, so everything under an area is reachable from it by
`projects` links. The engine's egress and access policy may follow those links ([Core r16 §5](../engine/core-r16.md));
the format gives them no access meaning. Folders never divide a vault by part of life, and no type is personal or
professional.

### 3.2 Recurrence

The enabled `action` convention owns **repeating task notes**: a task with a `repeat` property holding an RFC 5545
RRULE (`FREQ=WEEKLY;BYDAY=MO`). On a checked completion with an explicit applicable status
([Types §5](pkf-0.16-types.md): a displayed default never activates behaviour), it creates **one** successor with a
fresh id and a `parent` link to the done task, through a plan ([Operations §4](pkf-0.16-operations.md)). The done
task is kept. The successor is keyed by the completion's receipt, so a retried or replayed completion creates no
second successor.

The Obsidian Tasks plugin owns repeating **checkbox** tasks ([Hosts §2](pkf-0.16-hosts.md)). Each task has one
recurrence owner. Where ownership overlaps or is unclear (a task note that also carries a Tasks recurrence line, or
two implementations that both claim `action` on one vault without a single applier), plainkeep holds the recurrence,
reports `recurrence-owner-unclear`, and asks the person to choose.

### 3.3 Periods and the journal

`entry` records (kinds `day`, `week`, `month`, `quarter`, `year`) are named by `{period}`
([Types §7](pkf-0.16-types.md)): `2026-11-27`, `2026-W48` (ISO week), `2026-11`, `2026-Q4`, `2026`. A name that does
not match its kind is `period-name`. An entry's `created` is its period's first day, so an entry written late still
belongs to its period (an ISO week that starts in December, such as `2026-W01`, belongs to that December). When an
entry needs an id, it is derived from its period ([Files §12](pkf-0.16-files.md)), so two copies that each assign one
assign the same.

**Daily entries are Obsidian daily notes.** The `obsidian` host profile recommends configuring the core Daily notes
plugin with the journal's folder, the format `YYYY-MM-DD` and the entry template ([Hosts §2](pkf-0.16-hosts.md)), so
*Open today's daily note* creates the day's entry with no plugin. Other editors create the entry by name.

### 3.4 The journal line

A program that changes the vault MAY append one line per **run** to the day's entry, in its append-only `## Log`:

```
- HH:MM <what the run did> | [[Name]] … | run:<id> ^id
```

A deletion's line includes the record's id for people to read. In a `links: markdown` vault the names are Markdown
links. The line is a person's record of what agents did; the machine record is the run's receipt
([Operations §6](pkf-0.16-operations.md)) and, in a Git-hosted vault, the commit ([Hosts §3](pkf-0.16-hosts.md));
neither depends on this convention. On a node, lines go to the node's own log note, or to the day's entry as a
proposal ([Core r16 §6.6](../engine/core-r16.md)).

### 3.5 Locks and numbers

Decisions lock `## Decision` once accepted, and invoices lock their lines, amounts and parties once issued, with
`frozen` and `frozen_from`; invoice numbers are `unique` (both [Types §9](pkf-0.16-types.md)). A changed decision is
a new record that supersedes the old one (§2.1); a corrected invoice is a credit note that `corrects` it. Sending an
invoice, posting a manuscript and every other act that leaves the vault stay a person's.

### 3.6 Workflows and agent records

**Workflows** declare `schedule` (`hourly`, `daily HH:MM`, `weekly <day> HH:MM`, in the manifest's `timezone`) and
`steps`; which steps exist is the engine's business ([Core r16 §6.3](../engine/core-r16.md)). A procedure people
follow is a `runbook` note (§2.5), not a workflow. **Agent records** (`prompt`, `instruction`, `skill`, `agent`) are
what agents already load; writing them into an agent's own folders (`.claude/skills/`, Codex) is a projection of the
interop module ([Core r16 §6.6](../engine/core-r16.md)), and a bundle (`SKILL.md`) is read-only in 0.16
([Types §8](pkf-0.16-types.md)).

## 4. `evidence` (deferred)

**Deferred.** `evidence` is not part of the first product. No milestone builds it, an implementation of 0.16 is not
expected to claim it, and the vectors below are not yet normative. The text is kept complete so the work can resume
without rediscovery. A vault that lists `evidence` fences the notes whose type uses it (§1.2); their lines remain
ordinary text that any editor shows.

Opt-in, for vaults where people or agents attest to records and corrections must be traceable. It depends on
`knowledge`.

### 4.1 Reviews

A review is a line in `## Reviews`:

```
- 2026-11-27 · human:tamas · reviewed · vp2:3f2a9c1e5b7d0a42 · ev2:0c1d2e3f4a5b6c7d ^r1a2b3
```

- The verbs are `reviewed`, `checked` and `disputed`. The actor is a Files actor ([Files §14](pkf-0.16-files.md)).
- **`vp2` is the review projection** ([Files §11](pkf-0.16-files.md)): the canonical record, with the lines of
  `## Evidence`, `## Log` and `## Reviews` removed **one by one, only where they match this convention's line
  grammar**, then blank lines removed, and a heading removed when nothing else is left under it. Anything else under
  those headings (a nested `### Claim`, free text) is reviewed: in 0.7 a nested claim changed from "The bridge holds"
  to "The bridge failed" left the review current. The projection also leaves out the keys `verified_rev`,
  `verified_by`, `verified_at`, `checked` and `updated`. **What it leaves out is fixed by its version**, never read
  from a type note. `vp2` covers `_` host keys ([Files §6](pkf-0.16-files.md)): a changed `_color` shows the review
  as not current. A later projection version may leave them out; `vp2` does not.
- **`ev2`**, optional, is a digest over every live citation: its line id, the **whole evidence line** (its free text
  is a claim too), the target id, the selector and the match status. When it changes, the record shows
  `evidence-changed-since-review` without losing its review.
- **Trust is derived**: among attestations whose digest equals the current projection, any human `reviewed` makes the
  record *human-reviewed*, unless a `disputed` exists at the same or a later date; only agent or process attestations
  make it *machine-checked*; none matching makes it *reviewed-earlier-version*. Adding an attestation, or an evidence
  line, never changes the projection.
- 0.7's `vp1` attestations still count, but only while nothing other than valid lines sits under `## Evidence`,
  `## Log` and `## Reviews`. `verified_*` keys from 0.6 are read as one legacy attestation.
- Sixteen hex characters detect accidental change; attestations relied on between people SHOULD use 32.

### 4.2 Corrections, redactions and purge

A writer MUST NOT edit or remove an evidence line. **Corrections are new lines**: `corrects:^e7k2m9` replaces the
display of the line it names (chains are followed; concurrent corrections are a `correction-conflict`).
`redacts:^e7k2m9` **removes the named line from the current projection**, on every copy.

Removing it from history is a separate **purge** operation. A purge requires a prior redaction. It reaches every
place the vault's bytes are kept: the folder and its carrier's conflict copies, earlier manifests and objects of the
objects encoding ([Storage §§5, 9](pkf-0.16-storage.md)), backups, Git history ([Hosts §3](pkf-0.16-hosts.md)) and,
with managed replication, the log, checkpoints and custody ([Capabilities §2](pkf-0.16-capabilities.md)). Where
those commit to payload digests the purge is verified; stale copies are stripped when they arrive. A purge reports
what it could not reach, such as an offline backup or a clone of a Git repository, as `purge-incomplete`.

**Contested.** A record with a current `disputed` attestation is shown as *contested*; it is derived, not a status.

### 4.3 Resuming

Before `evidence` is claimed again: the review projection and drift vectors (`proto/review4/`) move into the kit and
pass in two implementations; `vp2`'s inclusion of `_` keys is confirmed or replaced by `vp3`; and the purge's reach
over the objects encoding and Git history is specified as an operation with its own outcome
([Operations §5](pkf-0.16-operations.md)).

## 5. `media`

Seals, captured and derived data, and the files whose links a vault understands: canvases, drawings, transcripts and
PDF pages.

| Key | Where | Meaning |
|---|---|---|
| `sealed` | record, `list` | The sections the seal covers, in order (§5.1) |
| `sha256` | record, `text` | The seal (§5.1) |
| `file`, `media_type`, `bytes` | record | The record's main asset, its IANA type and size ([Files §10](pkf-0.16-files.md)) |
| `file_sha256` | record, `text` | The SHA-256 of a captured file's bytes, lowercase hex (§5.2) |
| `captured` | record, `datetime` | When the original was captured |
| `creators` | record, `list` | The makers of a source (§5.5) |
| `derived` | type note | Properties and sections that a process writes and may rewrite (§5.3) |

### 5.1 Sealed sections

A record that keeps something captured has `sealed: [Content]` (the sections it seals, in order) and `sha256`, the
**seal**:

```
for each name in `sealed`:  part = name + "\n" + text
  text = the section's seal projection (Files §11): its whole subtree, normalised as own text,
         or the marker "\0absent" if the section is missing,
         with every link to an asset inside it ([[x.ext]], ![[x.ext]], [t](x.ext), ![t](x.ext)) replaced by
         [[sha256:<file hash>]] when the asset resolves (a root reference, Files §10, likewise)
seal = sha256( parts joined by "\n\0\n" )
```

Renaming a file keeps the seal. Replacing the file's bytes, editing the text, or deleting a sealed section breaks it
(`seal-broken`). Sections not named (`Notes`, `Highlights`) are free. Fenced blocks inside a sealed section belong to
it, including any `## ` lines inside them ([Files §6.2](pkf-0.16-files.md)).

**Seal only what was captured or accepted, never what a program extracted.** A seal pins exact bytes, and extraction
output depends on the engine, the model and the version:

- every extractor tested gave identical bytes when rerun (134 of 134 pairs);
- different engines, models or versions gave different bytes: Vision and tesseract agreed on 0 of 15 inputs, and
  whisper turbo and small on 4 of 16 (`proto/extract/`).

So a sealed machine transcript stops verifying the first time it is re-extracted. Sealable sections are text captured
as it was (an article snapshot, a platform's own captions) and a transcript a person has accepted.

### 5.2 Captured and working files

`file_sha256` (the SHA-256 of the bytes) seals a **captured original**, such as a photo, PDF or recording. A
**working file** (canvas, drawing, database) has none, because it is meant to change. A captured original whose bytes
no longer match is `file-digest-mismatch`.

**Where originals live.** A captured original is an asset in the vault ([Files §10](pkf-0.16-files.md)) or a file in
a **declared external root**: the manifest names the root (`roots: ["files: ~/files"]`) and the record's `file` holds a root
reference, `root:files/<path>` (Files §10). Large originals (recordings, client documents) SHOULD live in a declared
root when the vault's carrier or Git host should not hold them. Either way:

- the convention never edits, renames or replaces a captured original. A new version of an original is a new file
  with its own `file_sha256`, and a record that adopts it says so in the same edit;
- a whole-vault transfer captures a declared root's referenced files as objects and remaps them on restore
  ([Storage §7](pkf-0.16-storage.md)); an undeclared absolute path, a URL or a cloud placeholder is not part of the
  vault: Files reports it as `external-unavailable` ([Files §10.3](pkf-0.16-files.md));
- a file that cannot be read now (a placeholder, a Git LFS pointer, [Hosts §3](pkf-0.16-hosts.md), a root that is
  not mounted) leaves its seal **unverified**, not broken, and the report of `external-unavailable` or `lfs-pointer`
says so. Where the host gives the content's
  SHA-256 without the bytes (an LFS pointer's `oid sha256:`), an implementation MAY compare it with `file_sha256` and
  say so in the report.

### 5.3 Derived data and its provenance

A type note's `derived: [colors, duration, "## Text", "## Transcript"]` names properties and sections that a process
writes from the record's files and may rewrite. Derived text is written inside a fenced `text` block, with a longer
fence if the text contains one.

**Provenance of derived text** sits in the derived section itself, in the info string of its fence, so it travels
with the text it describes and never clutters the header (0.9 used eight header keys, which Obsidian's Properties
panel shows on every record):

````
## Text

```text pk-derived by="tesseract 5.3.4" model=hun digest=sha256:9c1e… params="route=ocr" at=2026-11-28T10:02Z lang=hu confidence=0.93 sha256=3f2a…
…the extracted text…
```
````

- the info string is `text`, the word `pk-derived`, then `key=value` pairs separated by spaces; a value is bare (no
  space, no `"`) or a JSON string in double quotes;
- keys: `by` (extractor name and version; for Apple frameworks, the OS version), `model`, `digest` (the model file's
  SHA-256, the ollama digest, or the tesseract data hashes), `params` (temperature, seed, `route=text-layer|ocr`,
  language mode), `at`, `lang` (BCP 47), `confidence` (0 to 1) and `sha256`, the SHA-256 of the text inside the fence
  as written (its UTF-8 bytes from the first byte after the info string's line ending to the last byte before the
  closing fence's line);
- unknown keys are kept. A reader without this convention, and GitHub, see an ordinary code block.

### 5.4 Re-extraction

If the fenced text still hashes to its `sha256`, a new extraction may replace it and its info string. If it does not,
a person has edited it (`derived-edited`): the new text is written beside it as `## Transcript (<extractor>)` (or
`## Text (<extractor>)`), and the edited section is kept.

### 5.5 Sources

**Kinds of source**: `bookmark`, `article`, `post`, `paper`, `book`, `image`, `video`, `podcast`, `course`, `pdf`,
`product`, `recording`, `email`, `chat`. The most specific kind wins: a paper received as a PDF is `paper`, a podcast
episode is `podcast`. A source you are reading or plan to has status `queued`, `reading`, `read` or `dropped`; one you
only keep has none. Its makers are `creators`, a list of names; `author` is the core key for who wrote the record
([Files §5](pkf-0.16-files.md)).

### 5.6 Transcripts and PDF pages

**Transcripts.** Transcript lines carry their time and an anchor: `- [00:01:12] **Anna:** … ^t0072`.

- The anchor is `t` plus the start second, at least 4 digits, with more allowed past 2.8 hours.
- A second line starting in the same second takes a letter suffix (`^t0072b`).
- One line is one recogniser segment: whisper's segments averaged 11.5 s on a 10-minute talk.
- Speaker labels are optional. None of the tested engines produced them reliably.
- Word timings are engine data in device state ([Core r16 §3](../engine/core-r16.md)), not vault content.

**PDF pages** are `### Page N` headings, linked as `[[doc#Page 2]]` or `[doc › p. 2](doc.md#Page%202)`.

### 5.7 Excalidraw drawings

**Excalidraw drawings** are records named `<name>.excalidraw.md` (suffix `excalidraw`,
[Types §3](pkf-0.16-types.md) `suffixes`). The record's own header and sections come first, then the plugin's
sections. Saving through Excalidraw 2.29.4 behaves as follows (tested, `proto/real/obsidian-mac/`):

- the header stays byte-identical, and the record's own sections, anchors and seal survive;
- the plugin adds a level-1 `# Excalidraw Data` heading, which ends any section before it;
- it may compress the scene and drop the final newline;
- links on the drawing are written as plain wikilinks under `## Text Elements`, so a reader needs no Excalidraw
  parser to see them.

### 5.8 JSON Canvas

**JSON Canvas 1.0** (`.canvas`) is an asset ([Files §10](pkf-0.16-files.md)) with an optional JSON reader. Storage
keeps its bytes like any file. With this convention:

- a canvas's file nodes, its node backgrounds and the wikilinks in its text nodes are links of the record that owns
  it, and of the canvas for backlinks;
- for **change detection** a canvas is compared as parsed JSON: its content hash ([Files §7](pkf-0.16-files.md)) is
  the SHA-256 of its RFC 8785 canonical JSON, so Obsidian's reformatting is not a change. Its **raw hash** is over its
  bytes, like any file, and is what a precondition and a transfer use;
- a canvas is one whole-document value: a write replaces the whole file under a raw-hash precondition, and
  concurrent versions are kept side by side, never merged node by node (per-node merging produced 1,017 invalid
  canvases in 2,500 random histories; [Capabilities §2.6.4](pkf-0.16-capabilities.md));
- Obsidian reformats the file and reorders nodes on every save, and keeps unknown keys, so `pk`-prefixed keys may
  carry engine data ([Hosts §2](pkf-0.16-hosts.md));
- a file that is not valid JSON Canvas is `canvas-unreadable` and stays an opaque asset;
- other formats (tldraw, Excalidraw JSON, SQLite schemas, EPUB) MAY be read by engine modules
  ([Core r16 §6.6](../engine/core-r16.md)); their links are then reported the same way.

A reader of Files alone treats a `.canvas` file as an opaque asset.

## 6. Changes from 0.15

**Changed**

- Part III became this part; sections renumbered: §23 → §2, §26 → §3, §24 → §4, §25 → §5 (R98).
- `evidence` is deferred: kept complete, not claimed in 0.16, fencing only its notes (R133).
- Each convention is a claim (`knowledge`, `action`, `media`; `evidence` reserved) with vectors in the kit
  (R100, R101).
- Citations may use the Markdown-link form in a `links: markdown` vault; the citation grammar is written out (R108).
- `space` hubs hold a host view; PKF no longer evaluates a portable Bases subset; a level-1 query may generate the
  block (R112).
- The machine record of a run is the receipt of Operations; in a Git-hosted vault also the commit. The replication
  log is no longer named as a run record (R115, R118, R131).
- Daily notes are configured by the `obsidian` host profile, not an `obsidian` convention (R129).
- A canvas has a raw hash over its bytes and a content hash over its canonical JSON; its whole-document conflict rule
  is stated here, and the managed-mode merge table moved to Capabilities (R103, R113, R132).
- Purge names the objects encoding and Git history among the places it must reach (R120, R126, R133).

**New**

- `owners` (`links(person)`) and the rules for confirming a page; §2.5 on an organisation's wiki and procedures in a
  Git repository (R127; the owner's statement).
- Captured originals may live in a declared external root, referenced as `root:<name>/<path>`; unavailable files
  leave a seal unverified (R123).
- Diagnostics registered with codes: `claim-too-long`, `citation-drift`, `citation-malformed`, `freshness-due`,
  `owners-missing`, `hub-orphan`, `recurrence-owner-unclear`, `seal-broken`, `file-digest-mismatch`,
  `derived-edited`, `canvas-unreadable`, `purge-incomplete` (R100). `period-name`, `evidence-changed-since-review`
  and `correction-conflict` keep their 0.15 meanings; `id-path-mismatch` is registered by Files (R100).
- The successor of a repeating task is keyed by its completion receipt (from Core r15 §6.6, now normative here)
  (R115).

**Removed**

- Evaluation of `space` hubs "in the portable subset of §27" (R112).
- "A canvas is replicated as one whole-document value (§28.6)" as a carrier-mode rule; it remains a managed-mode rule
  in Capabilities §2.6.4 (R132).
- "Writing agent records into an agent's own folders is a mapping (§32)": it is an interop projection (Core r16 §6.6)
  (R98).
