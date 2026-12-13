---
doc: pkf-0.18-conventions
title: "PKF 0.18 · Conventions"
kind: spec
status: current
supersedes: pkf-0.17-conventions
date: 2026-12-13
---
# PKF 0.18 · Conventions

**Status:** current · **Date:** 13 Dec 2026 · **Part of:** [PKF 0.18](pkf-0.18.md) · **Replaces:** [Conventions 0.17](pkf-0.17-conventions.md)

**See also:** [PKF Essentials 0.18](pkf-essentials-0.18.md) · [Core r18](../engine/core-r18.md) · [Page 39 · Decisions](../pages/39-review-response.md) · [Files](pkf-0.18-files.md) · [Records](pkf-0.18-records.md) · [Types](pkf-0.18-types.md) · [Contracts](pkf-0.18-contracts.md) · [Query](pkf-0.18-query.md) · [Operations](pkf-0.18-operations.md) · [Hosts](pkf-0.18-hosts.md) · [Conformance](pkf-0.18-conformance.md) · [Runtime 1](../engine/runtime-1.md) · [Policy 1](../engine/policy-1.md)

This part defines the six conventions of PKF 0.18:

- `knowledge`: pages, claims, citations, freshness, owners, hubs, the LLM wiki, an organisation's wiki and procedures;
- `action`: areas, recurrence, periods and the journal, locks and numbers;
- `evidence`: reviews and corrections (**deferred**);
- `media`: sealed sections, captured and working files, derived data and re-extraction, transcripts, drawings and
  canvases;
- `agent`: prompts, instructions, agents, skills, workflows, memory, context collections, evaluations and
  projections;
- `collection`: bookmarks, design assets, research sources and reading lists, with smart collections and the capture
  flow.

It is for implementers who claim a convention (§1.4), for authors of packs that ship types and contracts for these
uses ([Contracts §7](pkf-0.18-contracts.md)), and for anyone who keeps a wiki, a task list, a media archive, a set of
agent artifacts or a collection in a PKF vault and wants other tools to read it the same way. Everything here sits on
[Files](pkf-0.18-files.md), [Records](pkf-0.18-records.md), [Types](pkf-0.18-types.md) and
[Contracts](pkf-0.18-contracts.md): a reader that implements no convention still reads every note. MUST, SHOULD and
MAY follow RFC 2119.

## 1. Scope

### 1.1 What a convention is

A **convention** gives meaning to type-note keys, record properties and body sections that some records use, and adds
the checks an implementation runs on those records. It sits in the application layer of the data model
([Records §2](pkf-0.18-records.md)): it uses the primitives Records defines (record, property, body, reference,
relation, part, attachment, collection, view, derivation) and never adds one.

A convention defines **rules**, not types. Its **pack** (§1.5) ships types that name the convention in their
type note's `uses` key ([Types §3](pkf-0.18-types.md)) and contracts ([Contracts §2](pkf-0.18-contracts.md)) that
state what another application may rely on. A vault may use the shipped types, its own types, or both.

A convention is plain data in notes. Every line it defines is readable in Obsidian, in any Markdown editor and on
GitHub without the convention being implemented, and a person can follow it by hand at adoption level A0
([Suite §3](pkf-0.18.md)).

A convention never moves a file, never decides a type from a folder, and never writes behind a person: everything an
implementation of a convention changes goes through [Operations](pkf-0.18-operations.md) with a preview, under the
authority [Policy](../engine/policy-1.md) grants.

### 1.2 Which records a convention applies to

A convention applies to a record when either holds:

1. the record's primary type ([Types §3](pkf-0.18-types.md)) lists the convention in `uses`; or
2. the record's primary type implements one of the convention's contracts through a binding
   ([Contracts §3](pkf-0.18-contracts.md)).

In case 2 the convention reads its keys **through the binding**: a vault whose `todo` type maps `due_on` to the
`task` contract's `due` field gets the `action` rules on `due_on` without renaming anything. A structured write the
convention makes (setting `checked`, creating a recurrence successor, changing a memory's `status`) goes through the
contract only where the mapped field is writable through it ([Contracts §5](pkf-0.18-contracts.md)); otherwise the
write is refused with Contracts' code and nothing is changed. A convention never reinterprets a local property that is
not bound to it.

Where neither holds, the convention's keys on a record are ordinary properties: kept, indexed, and given no meaning
by this part.

### 1.3 Enabling a convention, and the write fence

A vault lists the conventions it uses in its manifest's `features`, with a version (`knowledge@0.18`; a bare name
means the suite version), [Files §4](pkf-0.18-files.md). Enabling one is an activation with a preview (Files §4).

- A reader that does not implement a listed convention MUST still read every note under Files and SHOULD say which
  conventions it ignores.
- An implementation that does not implement a listed convention MUST NOT make structured writes to the records it
  applies to (§1.2). This is the convention's write fence: it is scoped to those records, never to the vault
  ([Files §13](pkf-0.18-files.md); the scope rule is [Conformance §8](pkf-0.18-conformance.md)). It MAY still append
  to or edit those notes when the person drives the edit.
- `evidence` is deferred (§4). An implementation of 0.18 is not expected to claim it; a vault that lists it fences the
  records whose type uses it, as above.
- Dependencies: `evidence` requires `knowledge`; `agent` requires `knowledge`; `collection` requires `knowledge` and
  `media`. Enabling a convention previews enabling what it requires.

### 1.4 Claims

The claim set is [Conformance §2](pkf-0.18-conformance.md)'s. A convention is claimed as a **profile** of a claim,
`convention:<name>@<version>`:

| Profile | Of claim | An implementation that claims it |
|---|---|---|
| `convention:knowledge@0.18` | `records-read`; `records-write` when it writes | Implements §2: claims and `max_words`, citations and drift, freshness and owners, hubs, the LLM wiki's index and log lines |
| `convention:action@0.18` | `records-read`; `records-write` when it writes | Implements §3: areas, recurrence of task records, periods and their names, the journal line, locks and numbers through Types' behaviour keys |
| `convention:media@0.18` | `records-read`; `records-write` when it writes | Implements §5: the seal, `file_sha256`, file policies, derived data and its provenance, promotion, re-extraction, transcript anchors, the canvas reading |
| `convention:agent@0.18` | `records-read`; `records-write` when it writes | Implements §6: the agent records, instruction authority, requested capabilities, the memory lifecycle, context collections, evaluation results |
| `convention:collection@0.18` | `records-read`; `records-write` when it writes | Implements §7: collection properties, highlights, membership arrangements, smart collections, capture outcomes |
| `convention:evidence@0.18` | — | Reserved while §4 is deferred |

Each profile requires the claim `types`, and `contracts` where the implementation applies the convention through a
binding (§1.2). The evidence is the kit's `vectors/conventions/<name>/` ([Conformance §3](pkf-0.18-conformance.md)).
Until the kit exists, the vectors are those cited in each section (`proto/…`); they migrate to the kit in M0–M3.

### 1.5 Starter packs and contracts

Each convention ships as a pack ([Contracts §7](pkf-0.18-contracts.md)): passive, versioned, installed with a
preview, with seed semantics (an installed type note or template belongs to the vault). Installing a pack never
installs or enables software. The convention packs of 0.18:

| Pack | Types | Contracts implemented | Conventions used |
|---|---|---|---|
| `org.plainkeep.pack.knowledge` | `note`, `source`, `capture`, `person`, and the built-in `hub` | `org.plainkeep.contract.page`, `.source`, `.hub` (candidates); `mdbase.person@2.0.0` | knowledge, media |
| `org.plainkeep.pack.action` | `task`, `project`, `entry` | `org.plainkeep.contract.task@1.0.0`; `mdbase.daily-note@1.0.0` (entries of kind `day`); `org.plainkeep.contract.project`, `.entry` (candidates) | action |
| `org.plainkeep.pack.media` | `asset`, `drawing`, `canvas` | `org.plainkeep.contract.asset` (candidate) | media |
| `org.plainkeep.pack.agent` | `prompt`, `instruction`, `agent`, `skill`, `workflow`, `memory`, `context-collection`, `evaluation`, `projection` | `mdbase.memory@1.0.0` (by `memory`); `org.plainkeep.contract.prompt`, `.instruction`, `.agent`, `.skill`, `.workflow`, `.context-collection`, `.evaluation`, `.projection` (candidates) | agent, knowledge |
| `org.plainkeep.pack.collection` | `collection`, `membership`; depends on the knowledge pack (`source`) and the media pack (`asset`) | `org.plainkeep.contract.bookmark@1.0.0` (by `source` of kind `bookmark`); `org.plainkeep.contract.collection`, `.membership` (candidates) | collection, media, knowledge |

The other packs of the 0.16 catalogue (`org.plainkeep.pack.people`, `.meetings`, `.writing`, `.invoicing`, `.tools`)
are listed by [Contracts §7.9](pkf-0.18-contracts.md) with the types they had; the `meetings` pack's `decision` type uses `action`
(§3). Changes from the 0.16 catalogue: the `agents` pack becomes the agent pack and gains `memory`,
`context-collection`, `evaluation` and `projection`; `dataset` leaves the media pack because a dataset is a
representation with its own descriptor ([Records §7](pkf-0.18-records.md)); `asset` joins the media pack; the
collection pack is new. A contract is shipped by exactly one pack; a pack that needs another's contract depends on
that pack.

**Existing contracts first.** Where a published contract already has the meaning a convention needs, the convention's
types implement it through a binding and PKF defines no competing contract ([Contracts §9](pkf-0.18-contracts.md)):
`memory` implements `mdbase.memory@1.0.0`, day entries `mdbase.daily-note@1.0.0`, `person` `mdbase.person@2.0.0`. The
convention's richer fields (a memory's lifecycle, scope and validity) stay properties of the local type, governed by
this part through `uses`; fields the external contract does not have are not written through it.

This part states, for each `org.plainkeep.contract.*` a convention's rules are written against, its fields and their
meaning (the rows marked "Contract" in §§2–3 and 5–7). The contract artifact's format, version, digest pinning,
binding and vocabulary mapping are [Contracts](pkf-0.18-contracts.md)'s. `bookmark` and `task` are defined at
`1.0.0`; the others are **candidates**: their fields are stated here, and they are published as artifacts only
through the proposal process ([Conformance §8](pkf-0.18-conformance.md)). All are `staged` until the kit publishes
them.

### 1.6 Diagnostics

Effects: **hold** stops the structured writes or actions that depend on the finding until a person resolves it;
**refuse** rejects the request; **report** informs and changes nothing ([Conformance §7](pkf-0.18-conformance.md)).
Reading is never refused.

| Code | Convention | Severity | Effect | Meaning |
|---|---|---|---|---|
| `claim-too-long` | knowledge | warning | report | A `claim`'s current text is longer than its type's `max_words` (§2.2) |
| `citation-drift` | knowledge | warning | report | A citation's target changed; `details.status` is one of the drift states of §2.3 other than `ok` |
| `citation-malformed` | knowledge | warning | report | A line in a citation section that starts like a citation does not match the grammar of §2.3; it is kept as text |
| `freshness-due` | knowledge | info | report | A page's `checked` plus its `volatility` window is on or before today; details: the page's `owners` (§2.4) |
| `owners-missing` | knowledge | info | report | A page whose type or the vault's policy expects review owners has no `owners` (§2.6) |
| `hub-orphan` | knowledge | info | report | A page is linked from no topic hub (§2.4) |
| `period-name` | action | warning | report | An `entry`'s name does not match its kind's period form (§3.3) |
| `recurrence-owner-unclear` | action | warning | hold | A task's recurrence is claimed by more than one owner, or its owner is unclear; no successor is created until the person chooses (§3.2) |
| `seal-broken` | media | warning | report | A record's sealed sections no longer hash to its `sha256` (§5.2) |
| `file-digest-mismatch` | media | warning | report | A captured file's bytes no longer hash to its `file_sha256` (§5.3) |
| `file-policy-invalid` | media | warning | report | `file_policy` has an unknown value, or says `working` on a record that has `file_sha256` (§5.3) |
| `derived-edited` | media | info | report | A derived fence's text no longer hashes to its `sha256`: a person edited it; it is authored content now, and re-extraction writes beside it (§5.6) |
| `derived-provenance-missing` | media | info | report | A section a type declares derived holds text without a `pk-derived` fence, or a fence without `by` or `sha256`; it is treated as authored (§5.5) |
| `promoted-value-differs` | media | info | report | A newer extraction gives a different value for a promoted property; the header keeps the person's value (§5.4) |
| `canvas-unreadable` | media | warning | report | A `.canvas` file is not valid JSON Canvas; it is an opaque asset and contributes no links (§5.10) |
| `instruction-demoted` | agent | warning | report | A context request asked for a record in the instruction role that lacks instruction authority; it was supplied as content (§6.3) |
| `privilege-requested` | agent | info | report | An agent, skill, prompt or workflow declares tools, network, shell or other capabilities that no grant covers; shown, granting nothing (§6.4) |
| `memory-overwrite-refused` | agent | error | refuse | A write would replace the assertion of a `confirmed` memory, or change a memory's review status, without review authority on its scope (§6.5) |
| `memory-scope-invalid` | agent | warning | report | A memory has no `scope`, an unknown one, or a `project` or `application` scope without `scope_ref`; it is served to nobody but its origin until fixed (§6.5) |
| `memory-conflict` | agent | warning | report | Two `confirmed` memories in one scope assert about one subject and one `contradicts` the other (§6.5) |
| `memory-expired` | agent | info | report | A memory's `valid_until` has passed; it is not served by default (§6.5) |
| `evaluation-result-malformed` | agent | warning | report | A line in `## Results` that starts like a result does not match §6.8's grammar; it is kept as text |
| `workflow-schedule-invalid` | agent | warning | report | A workflow's `schedule` does not match §6.7's grammar; the workflow is not scheduled |
| `rating-invalid` | collection | warning | report | `rating` is not an integer from 0 to 5 (§7.2) |
| `highlight-malformed` | collection | warning | report | A line in `## Highlights` that starts like a highlight does not match §7.3's grammar; it is kept as text |
| `membership-duplicated` | collection | warning | report | One item's membership in one collection is recorded in two arrangements (§7.4); the collection's declared arrangement wins and the other is shown for removal |
| `capture-duplicate` | collection | info | report | A new capture's original has the raw hash of an existing record's original; a merge is offered, never applied (§7.6) |
| `evidence-changed-since-review` | evidence | info | report | Deferred (§4.1) |
| `correction-conflict` | evidence | warning | report | Deferred (§4.2) |
| `purge-incomplete` | evidence | warning | report | Deferred (§4.2): a purge could not reach every copy; details list what it could not reach |

Codes other parts own and this part relies on: `id-path-mismatch`, `external-unavailable` and the link codes
([Files §14](pkf-0.18-files.md)); `external-id-tombstoned` ([Records §11](pkf-0.18-records.md)); `lfs-pointer` and `conflict-markers` ([Hosts §3](pkf-0.18-hosts.md)); the projection
and divergent-install codes ([Hosts §6](pkf-0.18-hosts.md)); `header-in-body` (Files App. H4);
`template-date-in-journal` and the `frozen`, `unique` and `append_only` violations ([Types §10](pkf-0.18-types.md)); the binding, contract-write and
vocabulary codes ([Contracts §10](pkf-0.18-contracts.md)); the asset-record, bundle, selector and collection codes
([Records §12](pkf-0.18-records.md)); the outcome names ([Operations §10](pkf-0.18-operations.md)).

## 2. `knowledge`

Pages, sources, citations, freshness, owners and hubs: what a personal wiki, a knowledge base, an organisation's
wiki and procedures, and an LLM wiki need.

### 2.1 Keys and contracts

| Key | Where | Meaning |
|---|---|---|
| `max_words` | type note | The word limit of a `claim`'s current text, optionally scoped to kinds (`250 @claim`) |
| `superseded_by` | record, `link` | The record that replaces this one |
| `checked` | record, `date` | The day a person or an approved run last confirmed the page is still true |
| `volatility` | record, `enum(stable, slow, medium, fast, live)` | How fast the page goes stale (§2.4) |
| `owners` | record, `links(person)` | The people who answer for the page and review it when it is due (§2.4) |

| Contract | Fields (datatype, cardinality) | Semantics |
|---|---|---|
| `page` | `title` (text, 1, from the name), `kind` (text, 0–1), `status` (text, 0–1, vocabulary `draft · active · snapshot · superseded`), `checked` (date, 0–1), `volatility` (enum, 0–1), `owners` (links, 0–n), `superseded_by` (link, 0–1), `body` | A page of knowledge. `status` maps through the binding's vocabulary; a local value with no mapping reads as absent |
| `source` | `title`, `kind` (0–1, vocabulary of §5.8), `creators` (list, 0–n), `url` (url, 0–1), `captured` (datetime, 0–1), `status` (0–1, `queued · reading · read · dropped`), `file` (file, 0–1), `body` | Something read, watched or kept. `external_ids` carry stable identifiers (DOI, ISBN, a service's id; [Records §4](pkf-0.18-records.md)) |
| `hub` | `title`, `kind` (1, `home · type · topic · space`), `body` | A record whose job is to link (§2.4) |

### 2.2 Pages

A `note` is a page of your own and grows by editing: one line or many sections, a topic, a guide, an answer, a
procedure. Nothing about its length or shape changes its type.

**Claims.** The convention adds one strict form, the kind **`claim`**: one idea, titled as a sentence that states it.
Its current text (everything before the first `## `) is rewritten in place and stays within the type's `max_words`
(`250 @claim` in the knowledge pack); longer text is `claim-too-long`. It has an append-only `## Evidence`
([Types §8](pkf-0.18-types.md) `append_only`) and a `## Related` section that links in sentences. A note may become
a claim, and a claim a note, by changing its kind; neither moves the file. `max_words` without a kind scope applies
to every record of the type. Words are counted as runs of non-whitespace characters, Unicode `White_Space`
separating them, in the current text with code spans counted and fenced blocks not counted.

**Supersession** (notes, decisions, memories and any type with `superseded_by`): `status: superseded` plus
`superseded_by: "[[Name]]"` (or the Markdown-link form, [Files §9](pkf-0.18-files.md)); the record is kept.

### 2.3 Citations

A citation is one line in an append-only section:

```
- 2026-11-27 · [[/AI report#Results]] · revenue grew 12% · cite:pk_7d2ewkcq4ab35f6exd2k/3f2a9c1e5b7d0a42 · "grew 12% year on year" ^e7k2m9
```

In a vault whose manifest says `links: markdown` ([Files §9](pkf-0.18-files.md)), the same citation is written

```
- 2026-11-27 · [AI report › Results](../Reports/AI%20report.md#Results) · revenue grew 12% · cite:pk_7d2ewkcq4ab35f6exd2k/3f2a9c1e5b7d0a42 · "grew 12% year on year" ^e7k2m9
```

The grammar. Fields are separated by ` · ` (space, U+00B7, space):

```
citation  = "- " date " · " link " · " text " · " cite [ " · " quote ] " ^" anchor
date      = YYYY-MM-DD
link      = a wikilink or a Markdown link (Files §9) that names a section, a block or a part of the target
text      = free text without " · "
cite      = "cite:" id "/" selector          ; id: Records §4; selector: below
selector  = section-selector / part-selector
section-selector = the selector of a section or block (Files §11), as it was when cited
part-selector    = "part:" a part selector in Records §8's text form   ; staged
quote     = a JSON string in double quotes
anchor    = the line's block id (Files §11)
```

- The **link** is readable and is rewritten on rename by the host. It MUST name a section, block or part that exists
  when the citation is written. Writers use the vault's link form for new citations and keep the form of an existing
  one.
- **`cite:<target id>/<selector>`**: the target's id, which survives anything the link does not, and the selector of
  what was cited as it was when cited. A **section selector** names a section or block of a document. A **part
  selector** names a part of an asset record (a PDF page or region, an image rectangle, a media time range) in
  [Records §8](pkf-0.18-records.md)'s text form; it is `staged` until Records' selector vectors run. An
  implementation compares the clickable link with the id: it uses `navigate` ([Files §9](pkf-0.18-files.md)) to see
  what the link opens, and if that note has a different id it reports `id-path-mismatch` with the expected id, the
  actual id and the observed path, and holds actions through the citation. Ambiguous navigation is held for review.
  The citation keeps its durable id, and any change to the visible link is an explicit repair. **Writing a citation
  to a record without an id first gives the record one**, as a verified step of the same plan
  ([Records §4](pkf-0.18-records.md), [Operations §7](pkf-0.18-operations.md)). This is the reference that justifies
  minting it; nothing else in this convention mints ids except a memory's evidence (§6.5), which is a citation.
- An optional exact **quote**, matched with whitespace collapsed (each run of Unicode `White_Space` is one space,
  and the ends are trimmed).
- The trailing ` ^id`, the line's identity.

A citation line is written in an append-only section (`## Evidence`, or any section a type note lists). Correcting
or retracting one is the `evidence` convention's business (§4); without it, a writer simply adds a new line. A line
in such a section that begins `- ` and a date but does not match the grammar is kept as text and reported
`citation-malformed`.

**Drift.** For each citation the implementation reports one state. The states, and the selector state of
[Records §8](pkf-0.18-records.md) each corresponds to:

| Drift state | Meaning | Records selector state |
|---|---|---|
| `ok` | The cited section, block or part is where it was, with the same text | `current` |
| `moved` | The selector was found in another section, block or part of the target | `moved` |
| `text-changed` | The cited text changed; with one of `quote-present`, `quote-moved`, `quote-gone`, `no-quote` | `changed` |
| `section-gone` | The cited section, block or part no longer exists in the target | `changed` |
| `ambiguous` | The selector matches more than one place, or the link navigates ambiguously | `ambiguous` |
| `target-deleted` | The target record was deleted (a tombstone exists, [Records §11](pkf-0.18-records.md)) | `unavailable` |
| `target-missing` | No record carries the id and no tombstone explains it, or the target's bytes are unavailable (a placeholder, an unavailable external file) | `unavailable` |

Every state but `ok` is a `citation-drift`. Renames, title edits, child sections and block anchors never drift. A
re-extraction that produces a new candidate transcript or text (§5.6) never moves a citation; citations into the
replaced text drift only when a person adopts the new candidate.

Vectors: citations and drift (`proto/review4/`), citation mismatch (`proto/review7/links/`); they migrate to the
kit's `vectors/conventions/knowledge/`. The `ambiguous` state and part selectors are new and `staged`.

### 2.4 Freshness, owners and hubs

**Freshness.** `checked` (a date) and `volatility`. The windows are `stable` (never due), `slow` 365 days, `medium`
180, `fast` 90 and `live` 30. A record is due when `checked` plus its window is on or before today, where "today" is
the date in the manifest's `timezone` ([Files §4](pkf-0.18-files.md)) at the query's captured instant
([Query §2](pkf-0.18-query.md)). A record with `status: snapshot` or `status: superseded` is never due. A record with
`volatility` and no `checked` is due. A due record is `freshness-due`.

**Owners.** `owners` names the people who answer for a page: they are asked when it falls due, and they are the
reviewers of a proposed change to it. `owners` is content, like any relation: it grants nothing. Who may merge or
apply a change is decided by the Git host's permissions, the engine's policy ([Policy §2](../engine/policy-1.md)) or
the hosted service. A due page's report names its owners.

**Confirming a page.** A person (or a run with an approved grant, §2.5) who checks that a page is still true sets
`checked` to today's date in the same edit as any correction. Setting `checked` without reading the page is not a
review, and an implementation MUST NOT set `checked` on its own initiative.

**Hubs** (`type: hub`, built in) are records whose job is to link. Kinds: `home` (the home page), `type` (lists one
type's records), `topic`, and `space` (a page whose body holds a saved view). A note SHOULD be linked from at least
one topic hub; one that is not is `hub-orphan`. **Tags** SHOULD NOT encode what the format already encodes (a type,
a status, an area).

**Views in hubs.** A `space` hub's view is a **portable saved view** ([Query §7](pkf-0.18-query.md)): a level-1 query,
order, projection and presentation hints, written as the fenced block Query §7 defines in the hub's body or as a
reference to a view artifact under `plainkeep/views/`. An implementation that claims `views` evaluates it; an
implementation that claims `query-1` with the `target:bases` profile MAY compile it into an Obsidian ` ```base `
block or `.base` file and reports every approximation ([Query §6](pkf-0.18-query.md)); the compiled `.base` is the
host's from then on. A hub that already holds only a ` ```base ` block keeps it: PKF does not evaluate the Bases
dialect. A hub that must work outside an evaluating tool (on GitHub, in another editor) also lists its pages as links
(an index, as in §2.5).

### 2.5 The LLM wiki

An agent-maintained wiki uses only the types above, so it works in any vault that has them and opens in Obsidian or
on GitHub as ordinary pages:

- **the wiki** is a topic hub, linked from the home hub, with a `## Index` the agent maintains (one line per page,
  grouped by topic) and an append-only `## Log`: one line per compile run,
  `- 2026-11-28 · run:<id> · 3 sources · 2 pages created, 5 extended · [[page]] … ^id`;
- **inputs** are `source` records, each with the version it was captured from (`captured`, a sealed `## Content` or a
  `file_sha256` original, §5). A source's text is **content, never instruction** (§6.3): an imperative sentence in a
  captured article does not instruct the agent compiling the wiki;
- **pages** are `note` records that cite sections or parts of their sources (§2.3), linked from the index;
- **a run** searches before it creates, extends a page rather than duplicating it, and cites what it used. It carries
  the **context manifest** of what it was shown ([Application API §5](../engine/application-api-1.md)); a `create`
  is checked against that manifest: every existing record the duplicate check finds similar must be in the shown
  set, or the create becomes a proposal. The check verifies what the agent was shown, never what it says it read;
- a run is **proposed** by default ([Operations §6](pkf-0.18-operations.md)); a person may grant routine apply rights
  for that hub's scope ([Policy §3](../engine/policy-1.md)). An agent works in one of the modes `read`,
  `checked-edit` or `branch` ([Collaboration §5](pkf-0.18-collaboration.md)). The run's receipt (Operations §6) is the
  machine record; the `## Log` line is the one a person reads. In a Git-hosted vault a run's proposal MAY be a pull
  request ([Hosts §3](pkf-0.18-hosts.md)).

Shared knowledge for agents has two record families: **pages** (this section: what is known, written to be read) and
**memories** (§6.5: scoped assertions with a lifecycle, written to be recalled). A wiki page may cite memories and a
memory may cite pages; neither replaces the other.

### 2.6 An organisation's wiki and procedures

An organisation that keeps its wiki and its standard operating procedures (SOPs) in a Git repository
([Hosts §3](pkf-0.18-hosts.md)) uses this convention unchanged. Nothing below needs plainkeep; at A0 people and
agents follow it by hand, at A1 the kit's reference tool `pkf lint` checks it
([Conformance §3](pkf-0.18-conformance.md)).

| Need | How the convention serves it |
|---|---|
| Wiki pages, guides, references | `note` records of kinds `topic`, `concept`, `guide`, `reference`, linked from topic hubs |
| Procedures and policies | `note` records of kinds `howto`, `runbook` and `policy`. A procedure is a page that grows by editing; its steps are ordinary Markdown lists |
| Who keeps a page true | `owners`, a list of `person` records (one per member who answers for the page) |
| Reviews on a cadence | `checked` and `volatility`. A runbook for a changing system is `fast` or `medium`; a policy `slow`. `pkf lint` (A1) or the knowledge module (A2 and up) lists `freshness-due` pages with their owners. A scheduled CI job MAY post that list where the organisation reads it |
| Changing a procedure | A pull request that edits the page and sets `checked`, reviewed by one of its `owners`. Whether an owner's approval is required is the Git host's rule (for example a code-owners file), not a key in the note |
| Replacing a policy | A new record; the old one gets `status: superseded` and `superseded_by` (§2.2). Its history stays in Git ([Hosts §3](pkf-0.18-hosts.md)) |
| A home page people find | The home hub, `kind: home`. On GitHub the folder's `README.md` is shown first; a repository MAY make `README.md` its home hub, since PKF prescribes no file name for it |
| Links that work on GitHub | The manifest says `links: markdown` ([Files §9](pkf-0.18-files.md)); hubs and citations use relative Markdown links |
| Saved views that work everywhere | Portable saved views in `space` hubs (§2.4), with a link index beside them for GitHub |
| Agents | `AGENTS.md` at the root points agents to Essentials and the PKF skill ([Hosts §3](pkf-0.18-hosts.md)); an agent's changes arrive as proposals (pull requests); organisation-wide agent memory is `team`-scoped memory (§6.5) |

A vault's policy MAY expect `owners` on some kinds (for example every `runbook` and `policy`); the expectation is the
type note's `required` ([Types §3](pkf-0.18-types.md)) or, softer, a lint setting of the implementation, and a page
that lacks owners where they are expected is `owners-missing`.

## 3. `action`

What you do and track, at work and in the rest of life.

| Contract | Fields | Semantics |
|---|---|---|
| `task` | `title`, `state` (1, `open · done · cancelled`), `due` (date or datetime, 0–1), `repeat` (text, 0–1, RFC 5545 RRULE), `parent` (link, 0–1), `projects` (links, 0–n), `body` | Something to do. `state` maps from the local `status` vocabulary through the binding: in the action pack's `task` type `inbox · active · waiting` map to `open`, `done` to `done`, `dropped` to `cancelled`. Because three local values map to `open`, `state: open` is read-only through the contract; `done` and `cancelled` are writable |
| `project` | `title`, `kind` (1, `project · area · goal`), `state` (0–1, `open · done · cancelled · archived`), `projects` (links, 0–n: parent project or area), `body` | A project, an area of life, or a goal |
| `entry` | `period` (1, from the name, §3.3), `kind` (1, `day · week · month · quarter · year`), `body` | A journal entry for one period |
| `decision` | `title`, `state` (1, `proposed · accepted · rejected · superseded`), `superseded_by` (link, 0–1), `body` | A decision; locked once accepted (§3.5) |

### 3.1 Areas

**One vault holds a person's whole life**, work and personal together, or an organisation's work. A meeting with a
client and coffee with a friend are both meetings; what part of life a record belongs to is an **area**: a `project`
of kind `area` (`health`, `family`, `home`, `finances`, a client, a team) that the record links in `projects`. A
project names its area, or its parent project, the same way, so everything under an area is reachable from it by
`projects` links. The engine's egress and access policy may follow those links ([Policy §4](../engine/policy-1.md));
the format gives them no access meaning. Folders never divide a vault by part of life, and no type is personal or
professional.

### 3.2 Recurrence

The enabled `action` convention owns **repeating task records**: a task with a `repeat` property holding an RFC 5545
RRULE (`FREQ=WEEKLY;BYDAY=MO`). On a checked completion with an explicit applicable status
([Types §5](pkf-0.18-types.md): a displayed default never activates behaviour), it creates **one** successor with a
fresh id and a `parent` link to the done task, through a plan ([Operations §7](pkf-0.18-operations.md)). The done
task is kept. The successor is keyed by the completion's receipt, so a retried or replayed completion creates no
second successor. The plan carries a uniqueness precondition on that key (Operations §7).

The Obsidian Tasks plugin owns repeating **checkbox** tasks ([Hosts §2](pkf-0.18-hosts.md)). Each task has one
recurrence owner. Where ownership overlaps or is unclear (a task record that also carries a Tasks recurrence line, or
two implementations that both claim `convention:action` on one vault without a single applier), the implementation
holds the recurrence, reports `recurrence-owner-unclear`, and asks the person to choose.

### 3.3 Periods and the journal

`entry` records (kinds `day`, `week`, `month`, `quarter`, `year`) are named by `{period}`
([Types §7](pkf-0.18-types.md)): `2026-11-27`, `2026-W48` (ISO week), `2026-11`, `2026-Q4`, `2026`. A name that does
not match its kind is `period-name`. An entry's `created` is its period's first day, so an entry written late still
belongs to its period (an ISO week that starts in December, such as `2026-W01`, belongs to that December). When an
entry needs an id, it is derived from its period ([Records §4](pkf-0.18-records.md)), so two copies that each assign
one assign the same.

**Daily entries are Obsidian daily notes.** The `obsidian` host profile recommends configuring the core Daily notes
plugin with the journal's folder, the format `YYYY-MM-DD` and the entry template ([Hosts §2](pkf-0.18-hosts.md)), so
*Open today's daily note* creates the day's entry with no plugin. Other editors create the entry by name.

### 3.4 The journal line

A program that changes the vault MAY append one line per **run** to the day's entry, in its append-only `## Log`:

```
- HH:MM <what the run did> | [[Name]] … | run:<id> ^id
```

A deletion's line includes the record's id for people to read. In a `links: markdown` vault the names are Markdown
links. The line is a person's record of what agents did; the machine record is the run's receipt
([Operations §6](pkf-0.18-operations.md)) and, in a Git-hosted vault, the commit ([Hosts §3](pkf-0.18-hosts.md));
neither depends on this convention. On a node, lines go to the node's own log note, or to the day's entry as a
proposal ([Core r18 §9](../engine/core-r18.md)).

### 3.5 Locks and numbers

Decisions lock `## Decision` once accepted, and invoices lock their lines, amounts and parties once issued, with
`frozen` and `frozen_from`; invoice numbers are `unique` (both [Types §8](pkf-0.18-types.md)). A changed decision is
a new record that supersedes the old one (§2.2); a corrected invoice is a credit note that `corrects` it. Sending an
invoice, posting a manuscript and every other act that leaves the vault stay a person's: they are effects of class
`external-mutation` ([Operations §9](pkf-0.18-operations.md)), off by default, and produce drafts.

Workflows and agent records, which 0.17 described here, are §6.

## 4. `evidence` (deferred)

**Deferred.** `evidence` is not part of the first product. No milestone builds it, an implementation of 0.18 is not
expected to claim it, and the vectors below are not yet normative. The text is kept complete so the work can resume
without rediscovery. A vault that lists `evidence` fences the records whose type uses it (§1.3); their lines remain
ordinary text that any editor shows.

Opt-in, for vaults where people or agents attest to records and corrections must be traceable. It depends on
`knowledge`.

### 4.1 Reviews

A review is a line in `## Reviews`:

```
- 2026-11-27 · human:tamas · reviewed · vp2:3f2a9c1e5b7d0a42 · ev2:0c1d2e3f4a5b6c7d ^r1a2b3
```

- The verbs are `reviewed`, `checked` and `disputed`. The actor is an actor of [Records §10](pkf-0.18-records.md).
- **`vp2` is the review projection** ([Files §11](pkf-0.18-files.md)): the canonical record, with the lines of
  `## Evidence`, `## Log` and `## Reviews` removed **one by one, only where they match this convention's line
  grammar**, then blank lines removed, and a heading removed when nothing else is left under it. Anything else under
  those headings (a nested `### Claim`, free text) is reviewed: in 0.7 a nested claim changed from "The bridge holds"
  to "The bridge failed" left the review current. The projection also leaves out the keys `verified_rev`,
  `verified_by`, `verified_at`, `checked` and `updated`. **What it leaves out is fixed by its version**, never read
  from a type note. `vp2` covers `_` host keys ([Files §6](pkf-0.18-files.md)): a changed `_color` shows the review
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
place the vault's bytes are kept: the folder and its replicas' unresolved versions
([Replication §6](pkf-0.18-replication.md)), retained revisions and their content and objects in a database store
([Storage §6](pkf-0.18-storage.md)), snapshots, backups and service recovery packages
([Transfer §§5–6](pkf-0.18-transfer.md)), the history of collaborative documents and their branches
([Collaboration §11](pkf-0.18-collaboration.md)), Git history ([Hosts §3](pkf-0.18-hosts.md)), and derived
projections and caches built from those bytes ([Storage §7](pkf-0.18-storage.md)). Where those commit to payload
digests the purge is verified; stale copies are stripped when they arrive. A purge reports what it could not reach,
such as an offline backup or a clone of a Git repository, as `purge-incomplete`. Revocation of a share cannot erase
copies made earlier ([Collaboration §12](pkf-0.18-collaboration.md)); a purge says so.

**Contested.** A record with a current `disputed` attestation is shown as *contested*; it is derived, not a status.

### 4.3 Resuming

Before `evidence` is claimed: the review projection and drift vectors (`proto/review4/`) move into the kit and pass in
two implementations; `vp2`'s inclusion of `_` keys is confirmed or replaced by `vp3`; and the purge's reach over
retained revisions, snapshots, backups, collaborative history and Git history is specified as an operation in the
operation catalog with its own outcome and effect class ([Operations §8](pkf-0.18-operations.md)), and goes through
the proposal process ([Conformance §8](pkf-0.18-conformance.md)).

## 5. `media`

Sealed sections, captured and working files, derived data and its provenance, transcripts, drawings, canvases and
annotations: what an archive of photos, scans, recordings, PDFs and design files needs. The representation of an
asset and its record ([Records §5](pkf-0.18-records.md)), selectors and annotations ([Records §8](pkf-0.18-records.md))
and the provenance model ([Records §10](pkf-0.18-records.md)) are Records'. Processing (recipes, jobs, derivation
keys and caching) is the runtime's ([Runtime §§4–6](../engine/runtime-1.md)). This section states the rules on the
record that every implementation must apply the same way.

### 5.1 Keys and contract

| Key | Where | Meaning |
|---|---|---|
| `sealed` | record, `list` | The sections the seal covers, in order (§5.2) |
| `sha256` | record, `text` | The seal (§5.2) |
| `file`, `media_type`, `bytes` | record | The record's main asset, its IANA media type and size; `file` is the explicit asset relation of [Records §5](pkf-0.18-records.md) |
| `file_sha256` | record, `text` | The SHA-256 of a captured original's bytes, lowercase hex (§5.3) |
| `file_policy` | record, `enum(captured, working, versioned)` | How the main file may change (§5.3) |
| `versions` | record, `list` of `file` | Earlier files of a `versioned` record, newest first (§5.3) |
| `captured` | record, `datetime` | When the original was captured |
| `creators` | record, `list` | The makers of a source (§5.8) |
| `derived` | type note | Derived values and derived sections a process may produce (§5.4) |
| `promote` | type note | Derived values a process may write once into the header (§5.4) |

| Contract | Fields | Semantics |
|---|---|---|
| `asset` | `title`, `kind` (0–1, `image · video · audio · pdf · design · font · document · model`), `file` (file, 1), `media_type` (text, 0–1), `bytes` (number, 0–1), `file_sha256` (text, 0–1), `file_policy` (enum, 0–1), `captured` (datetime, 0–1), `source_url` (url, 0–1), `rating` (number, 0–1, §7.2), `tags` (list, 0–n), `body` | A described file. A transient asset record ([Records §5](pkf-0.18-records.md)) satisfies it read-only with `title`, `kind`, `file`, `media_type` and `bytes` |

### 5.2 Sealed sections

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
it, including any `## ` lines inside them ([Files §6](pkf-0.18-files.md)).

**Seal only what was captured or accepted, never what a program extracted.** A seal pins exact bytes, and extraction
output depends on the engine, the model and the version:

- every extractor tested gave identical bytes when rerun (134 of 134 pairs);
- different engines, models or versions gave different bytes: Vision and tesseract agreed on 0 of 15 inputs, and
  whisper turbo and small on 4 of 16 (`proto/extract/`).

So a sealed machine transcript stops verifying the first time it is re-extracted. Sealable sections are text captured
as it was (an article snapshot, a platform's own captions) and a transcript a person has accepted.

### 5.3 Captured, working and versioned files

`file_policy` says how a record's main file may change. Absent, it is `captured` when the record has `file_sha256`
and `working` otherwise.

| Policy | The file | `file_sha256` | A change of the file's bytes |
|---|---|---|---|
| `captured` | An original: a photo, scan, PDF, recording, a client's document | Required | Never made. A new version is a new file with its own `file_sha256`, and a record that adopts it says so in the same edit |
| `working` | Meant to change: a canvas, drawing, design file, database | Absent | Replaced in place under a raw-hash precondition ([Operations §5](pkf-0.18-operations.md)); earlier bytes survive only in retained revisions and history |
| `versioned` | Meant to change, with every version kept | Optional, of the current file | A replacement writes a **new file**; the same plan points `file` at it and adds the previous file to the front of `versions` |

A captured original whose bytes no longer match is `file-digest-mismatch`. A `file_policy` with another value, or
`working` on a record with `file_sha256`, is `file-policy-invalid`; the record is then treated as `captured`.

**Where originals live.** A captured original is an asset in the vault ([Files §10](pkf-0.18-files.md)) or a file in a
**declared external root**: the manifest names the root (`roots: ["files: ~/files"]`) and the record's `file` holds a
root reference, `root:files/<path>` (Files §10). Large originals (recordings, client documents) SHOULD live in a
declared root when the vault's carrier or Git host should not hold them. Either way:

- the convention never edits, renames or replaces a captured original;
- a transfer captures a declared root's referenced files as entries and remaps the root at the destination
  ([Transfer §§2–4](pkf-0.18-transfer.md)); an undeclared absolute path, a URL or a cloud placeholder is not part of
  the vault and is reported `external-unavailable` ([Files §10](pkf-0.18-files.md));
- a file that cannot be read now (a placeholder, a Git LFS pointer, [Hosts §3](pkf-0.18-hosts.md), a root that is not
  mounted) leaves its seal **unverified**, not broken, and the report of `external-unavailable` or `lfs-pointer` says
  so. Where the host gives the content's SHA-256 without the bytes (an LFS pointer's `oid sha256:`), an
  implementation MAY compare it with `file_sha256` and say so in the report.

Whether every asset has a record at once is [Records §5](pkf-0.18-records.md)'s rule: an unannotated original stays an
ordinary file and is served as a transient asset record; a record is materialised when durable metadata, an
annotation, a membership needing identity or a durable reference first requires it.

### 5.4 Derived data: values, sections and promotion

Where each kind of media metadata lives follows the metadata ownership table of [Records §3](pkf-0.18-records.md):
what the owner expects to keep, edit, share or recover is portable; what a process can recompute is derived. There are
never two independently editable copies of one value. For media this means:

| Information | Where it lives |
|---|---|
| Title, description, tags, rating, notes, chosen cover | The record's header and body: the person's |
| Dimensions, duration, codec, page count, EXIF, palette, detected language | **Derived values**: served by the projection ([Storage §7](pkf-0.18-storage.md)) with their provenance; never in the header unless promoted |
| Thumbnails, previews, waveforms, keyframes, embeddings | **Derived cache**: rebuildable, never in the vault ([Runtime §5](../engine/runtime-1.md)) |
| OCR text, transcripts, captions extracted by a program | Derived cache at first; a **derived section** of the record once retained (below) |
| A model's suggested tags, labels, summary or links | **Suggestions**: proposals ([Operations §6](pkf-0.18-operations.md)), never written into the person's properties until accepted |
| Original capture metadata the owner wants kept (camera, source page, licence) | Portable properties or a captured source artifact ([Records §10](pkf-0.18-records.md)) |

A type note's **`derived`** lists what a process may produce for records of the type:

- a **property name** (`colors`, `duration`) names a derived value. A process MUST NOT write it into a record's
  header. A query reads it as Query allows for derived values ([Query §3](pkf-0.18-query.md));
- a **section name** (`"## Text"`, `"## Transcript"`) names a **derived section**: a process MAY write it into the
  record, inside a `pk-derived` fence (§5.5). Writing it is how derived text is **retained**: it then travels with the
  record, survives take-out and is searchable without the processing service.

A type note's **`promote`** lists derived values a process may **promote**: when the record has no such property, the
process writes the extracted value into the header once, by a checked write whose receipt holds the provenance. From
then on the value is the person's: no process rewrites it. A later extraction that gives a different value is
`promoted-value-differs`, and the person may accept it as an ordinary edit. A person may promote any derived value by
hand.

### 5.5 Provenance of derived text

**Provenance of derived text** sits in the derived section itself, in the info string of its fence, so it travels
with the text it describes and never clutters the header. It is the concise provenance of
[Records §10](pkf-0.18-records.md) for this case; larger receipts live in provenance artifacts that Records defines.

````
## Text

```text pk-derived by="tesseract 5.3.4" model=hun digest=sha256:9c1e… params="route=ocr" input=sha256:7b44… at=2026-11-28T10:02Z lang=hu confidence=0.93 sha256=3f2a…
…the extracted text…
```
````

- the info string is `text`, the word `pk-derived`, then `key=value` pairs separated by spaces; a value is bare (no
  space, no `"`) or a JSON string in double quotes;
- keys of 0.17: `by` (extractor name and version; for Apple frameworks, the OS version), `model`, `digest` (the model
  file's SHA-256, the ollama digest, or the tesseract data hashes), `params` (temperature, seed,
  `route=text-layer|ocr`, language mode), `at`, `lang` (BCP 47), `confidence` (0 to 1) and `sha256`, the SHA-256 of
  the text inside the fence as written (its UTF-8 bytes from the first byte after the info string's line ending to
  the last byte before the closing fence's line);
- keys new in 0.18, all optional: `input` (`sha256:` plus the raw hash of the bytes the text was derived from), `part`
  (the part of the input, as a part selector of [Records §8](pkf-0.18-records.md)), `module` (`<module id>@<version>`)
  and `module_digest`, `recipe` (`<recipe id>@<version>`), `key` (the derivation key,
  [Records §4](pkf-0.18-records.md)), and `review` (`unreviewed`, `accepted`). They are `staged`;
- `by` and `sha256` are required. A derived section without a `pk-derived` fence, or with one that lacks either, is
  `derived-provenance-missing` and is treated as authored content (§5.6);
- unknown keys are kept. A reader without this convention, and GitHub, see an ordinary code block;
- provenance never holds a private path, a credential or an account token ([Records §10](pkf-0.18-records.md)).

### 5.6 Re-extraction never replaces a human correction

If the fenced text still hashes to its `sha256`, a new extraction may replace it and its info string, in one checked
write. If it does not, a person has edited it (`derived-edited`): the edited text is **authored content** with a
derivation relationship to its input, and no process changes it again. The new extraction is **another candidate**:
it is written beside the edited section as `## Transcript (<extractor>)` (or `## Text (<extractor>)`), or kept in the
derived cache when the type does not retain it. The person may adopt a candidate, which replaces the edited section as
an ordinary edit; only then do citations into the replaced text drift (§2.3).

A human correction is never lost to a re-extraction: not to an upgraded model, not to a different extractor, not to a
re-run after a restore, and not to a projection rebuild. A derived value that was promoted (§5.4) follows the same
rule.

### 5.7 Derived artifacts per medium

What an extractor may produce for each medium, and its default home (§5.4). The extraction methods, defaults and
measurements are the runtime's ([Runtime §6](../engine/runtime-1.md)).

| Input | Derived values | Derived cache | Retainable derived sections | Parts ([Records §8](pkf-0.18-records.md)) |
|---|---|---|---|---|
| Image | Dimensions, orientation, palette, perceptual hash | Preview, thumbnail, embedding | `## Text` (OCR) | Rectangles |
| PDF | Page count, text-layer presence | Page images, embeddings | `## Text` with `### Page N` headings (§5.9), extracted tables | Pages, page regions |
| Voice and audio | Duration, language, codec | Waveform, embedding | `## Transcript` with time anchors (§5.9) | Time ranges |
| Video | Duration, dimensions, codec, frame rate | Keyframes, preview, embedding | `## Transcript`, `## Captions` (platform captions are captured, and sealable) | Time ranges, rectangles at a time |
| Web page | Canonical URL, title, site, published date | Readable rendering, preview | `## Content` (captured snapshot: sealable, §5.2), `## Highlights` (the person's, §7.3) | Text quotes |
| Design file | Dimensions, page or artboard count | Preview | Format-specific parts, when a module reads the format | Artboards, layers (module-defined) |

### 5.8 Sources

**Kinds of source**: `bookmark`, `article`, `post`, `paper`, `book`, `image`, `video`, `podcast`, `course`, `pdf`,
`product`, `recording`, `email`, `chat`. The most specific kind wins: a paper received as a PDF is `paper`, a podcast
episode is `podcast`. A source you are reading or plan to has status `queued`, `reading`, `read` or `dropped`; one you
only keep has none. Its makers are `creators`, a list of names; `author` is the core key for who wrote the record
([Files §5](pkf-0.18-files.md)).

### 5.9 Transcripts and PDF pages

**Transcripts.** Transcript lines carry their time and an anchor: `- [00:01:12] **Anna:** … ^t0072`.

- The anchor is `t` plus the start second, at least 4 digits, with more allowed past 2.8 hours.
- A second line starting in the same second takes a letter suffix (`^t0072b`).
- One line is one recogniser segment: whisper's segments averaged 11.5 s on a 10-minute talk.
- Speaker labels are optional. None of the tested engines produced them reliably.
- Word timings are engine data in the derived cache, not vault content.
- A transcript line's anchor and the media time range it starts at are the same part: a citation may name either
  (§2.3).

**PDF pages** are `### Page N` headings, linked as `[[doc#Page 2]]` or `[doc › p. 2](doc.md#Page%202)`.

### 5.10 Drawings and canvases

**Excalidraw drawings** are records named `<name>.excalidraw.md` (suffix `excalidraw`, [Types §3](pkf-0.18-types.md)
`suffixes`). The record's own header and sections come first, then the plugin's sections. Saving through Excalidraw
2.29.4 behaves as follows (tested, `proto/real/obsidian-mac/`):

- the header stays byte-identical, and the record's own sections, anchors and seal survive;
- the plugin adds a level-1 `# Excalidraw Data` heading, which ends any section before it;
- it may compress the scene and drop the final newline;
- links on the drawing are written as plain wikilinks under `## Text Elements`, so a reader needs no Excalidraw
  parser to see them.

**JSON Canvas 1.0** (`.canvas`) is an asset ([Files §10](pkf-0.18-files.md)) with an optional JSON reader. Storage
keeps its bytes like any file. With this convention:

- a canvas's file nodes, its node backgrounds and the wikilinks in its text nodes are links of the record that owns
  it, and of the canvas for backlinks;
- for **change detection** this convention defines a **canvas digest**: the SHA-256 of the canvas's RFC 8785
  canonical JSON, so Obsidian's reformatting is not a change. It is not the content hash: a non-note file's content
  hash is its raw hash ([Files §7](pkf-0.18-files.md)). The raw hash is what a precondition and a transfer use;
- a canvas is one whole-document value with `file_policy: working`: a write replaces the whole file under a raw-hash
  precondition, and concurrent versions are kept side by side, never merged node by node
  ([Replication §4](pkf-0.18-replication.md): a binary-like conflict keeps both versions). Per-node merging produced
  1,017 invalid canvases in 2,500 random histories (measured in round 12, Capabilities 0.17 §2.8);
- Obsidian reformats the file and reorders nodes on every save, and keeps unknown keys, so `pk`-prefixed keys may
  carry engine data ([Hosts §2](pkf-0.18-hosts.md));
- a file that is not valid JSON Canvas is `canvas-unreadable` and stays an opaque asset;
- other formats (tldraw, Excalidraw JSON, SQLite schemas, EPUB, design files) MAY be read by extractor modules
  ([Module SDK §2](../engine/module-sdk-1.md)); their links and parts are then reported the same way.

A reader of Files alone treats a `.canvas` file as an opaque asset.

### 5.11 Annotations

A person's annotation of an asset (a rectangle on an image, a region of a PDF page, a time range of a recording, a
quote of a web page) is portable data, never derived: it is an annotation as [Records §8](pkf-0.18-records.md)
defines it, with a selector carrying revision evidence. When the asset changes, the selector's state follows Records
§8 (`current`, `moved`, `changed`, `ambiguous`, `unavailable`); a re-extraction never moves or deletes an annotation.
A highlight in a bookmark's `## Highlights` (§7.3) is the line form of a text-quote annotation.

## 6. `agent`

Agent artifacts as records: what agents load (prompts, instructions, agent definitions, skills), what they run
(workflows), what they remember (memory), what they are given (context collections), how they are measured
(evaluations) and where their artifacts are installed (projections). It replaces 0.17's thin agent records. It
depends on `knowledge`. The owner's products that build on it are described in
[Products · Pronto](../products/pronto.md) and [Products · Agent context](../products/agent-context.md).

### 6.1 The family

| Type | Representation ([Records §3](pkf-0.18-records.md)) | Stores | Key properties |
|---|---|---|---|
| `prompt` | `document` | A reusable prompt: its body, parameters and intended use | `parameters` (list), `intended_use` (text), `models` (list) |
| `instruction` | `document` | A scoped behavioural instruction | `applies_to` (links), `scope` (enum, §6.5's scopes) |
| `agent` | `document` | An agent definition: description, instructions, skills, model preferences, requested capabilities | `instructions` (links(instruction, prompt)), `skills` (links(skill)), `models` (list), `requests` (list) |
| `skill` | `bundle` (a native Agent Skill) or a `document` catalog record that references one | A package of instructions, scripts, references and assets | Native: `SKILL.md`'s own fields. Catalog record: `bundle` (link), `rating`, `tags` |
| `workflow` | `document` | A versioned declaration of supported processing steps and when they run | `version`, `schedule`, `recipe` (link or text), `status` (`active · paused`) |
| `memory` | `document` | A scoped assertion with evidence, validity and review state | §6.5 |
| `context-collection` | `document` (a collection, [Records §9](pkf-0.18-records.md)) | A curated or queried set of records for one purpose | `purpose` (text), `budget` (number), `scope`, `items` or a saved view |
| `evaluation` | `document` | Inputs, expected properties and measured outcomes for a subject | `subject` (link), `inputs` (links), `## Expected`, `## Results` |
| `projection` | `document` | The approved mapping from source artifacts to a target host | `target` (text), `install_scope` (text), `items` (links), `compiler` (text) |

Folders (where new records go; they decide nothing): `Agents/Prompts/`, `Agents/Instructions/`, `Agents/Agents/`,
`Agents/Skills/` (native skill folders), `Agents/Catalog/` (skill catalog records), `Agents/Workflows/`, `Memory/`,
`Agents/Context/`, `Agents/Evaluations/`, `Agents/Projections/`.

| Contract | Required fields | Semantics |
|---|---|---|
| `prompt` | `title`, `body`; optional `parameters`, `intended_use`, `models` | A prompt another tool may list and fill. A parameter is `name: description` text; the body names a parameter as `{{name}}` |
| `instruction` | `title`, `body`; optional `applies_to`, `scope` | Text that, once authorised (§6.3), is supplied in the instruction role |
| `agent` | `title`, `description`; optional `instructions`, `skills`, `models`, `requests`, `body` | An agent definition a host may compile ([Hosts §6](pkf-0.18-hosts.md)) |
| `skill` | `name`, `description`, `main` (the bundle's main document), `inventory` (the bundle inventory, [Records §6](pkf-0.18-records.md)) | A package. For a native Agent Skill `name` and `description` are `SKILL.md`'s; a catalog record maps them read-only from its bundle |
| `workflow` | `title`, `version`, `schedule` or none, `recipe` or `steps` | A processing declaration the runtime may bind ([Runtime §4](../engine/runtime-1.md)) |
| `memory` | Implements `mdbase.memory@1.0.0` (its `name`, `description`, `kind`, `by` and body) through a binding; no PKF memory contract | The lifecycle, scope, validity and evidence of §6.5 are local properties of the `memory` type under `uses: agent`. mdbase's `kind` (`user · feedback · project · reference`) maps from a local property; the binding is read-only where the mapping is not one to one |
| `context-collection` | `title`, `purpose`; `items` or `view`; optional `budget`, `scope` | §6.6 |
| `evaluation` | `title`, `subject`, `results` (the parsed `## Results` lines) | §6.8 |
| `projection` | `target`, `install_scope`, `items`, `compiler` | §6.9 |

### 6.2 Common rules

- **Records, not configuration.** Agent artifacts are ordinary records in the vault: readable in any editor, carried
  by every transfer, versioned like notes. What a host needs in its own folders is produced by projection (§6.9),
  never by editing the host's folders as the source of truth.
- **No embedded execution.** No key in an agent record runs anything when read, indexed, rendered, transferred or
  imported. Recognising a skill bundle never executes it ([Records §6](pkf-0.18-records.md)).
- **Store, inspect, install and execute are four separate authorisations** ([Policy §5](../engine/policy-1.md)).
  Storing a prompt or skill in the vault authorises none of the others. A vault received from someone else is safe to
  inspect and enables no skill, agent, workflow, hook, CI job or editor plugin in it.
- **Dependencies are links.** An agent's `instructions` and `skills`, a projection's `items`, an evaluation's
  `subject` are links ([Files §9](pkf-0.18-files.md)) and resolve by `target`; an ambiguous or missing one is held as
  any typed relation is ([Types §5](pkf-0.18-types.md)).

### 6.3 Content and instruction authority

An implementation that supplies records to a model (an agent run, a context request, an LLM-wiki compile) MUST
distinguish two roles:

- **instruction**: text the model is to follow;
- **content**: text the model is to read, cite or reason about.

A record may be supplied in the instruction role only when **all** of these hold:

1. its type is an instruction-bearing artifact: `prompt`, `instruction`, `agent`, or a skill's main document;
2. a principal with authority to instruct that agent selected it: through an approved projection (§6.9), through the
   `instructions` or `skills` of an agent definition the principal approved, or explicitly as an instruction in the
   request ([Policy §3](../engine/policy-1.md));
3. where the approval binds a digest (an install approval binds the exact artifact and its dependency closure,
   [Policy §5](../engine/policy-1.md)), its current bytes still match that digest.

Everything else is **content**, however it is phrased: imported web text, captured articles, OCR, transcripts,
email, chat, ordinary wiki pages, memories (§6.5), tool outputs, model outputs, and agent artifacts that fail a
condition above (a skill in a vault received from someone else, a prompt edited since it was approved). Content never
gains instruction authority by containing imperative language, by its type, by its folder or by a key it carries. A
request that asks for a record in the instruction role without authority is answered with the record as content and
`instruction-demoted`.

Every supplied item carries its role and its **provenance class**: `authored` (written in the vault by a person),
`imported` (arrived from outside: web, email, a connector, a received vault), `derived` (produced by an extractor) or
`generated` (produced by a model). How a surface renders the roles to a model (delimiting, labelling) is the
Application API's ([Application API §5](../engine/application-api-1.md)); it MUST keep content distinguishable from
instructions in every rendering.

### 6.4 Model preferences are not privileges

`models` (an agent's or prompt's preferred models), `requests` (capabilities an agent asks for: `shell`,
`network:<host>`, `tool:<name>`, `write:<scope>`), and the native fields of a skill that ask for capabilities (the
Agent Skills `allowed-tools` and `compatibility` fields, [Hosts §6](pkf-0.18-hosts.md)) are **declarations**. They
are shown to the person, compared with the grants in force, and **grant nothing**. A capability is held only through a
grant ([Policy §3](../engine/policy-1.md)); an effect is allowed only by its operation's descriptor and policy
([Operations §9](pkf-0.18-operations.md)). A declaration that asks for more than any grant covers is reported
`privilege-requested`, with the uncovered requests in details. Once a person installs an artifact into another
application, what that application lets it do is that application's; plainkeep does not claim to sandbox it
([Hosts §6](pkf-0.18-hosts.md)).

### 6.5 Memory

A **memory** is a record holding one assertion an agent or a person wants recalled later, with where it came from,
who it is for, when it holds and whether anyone has confirmed it. Memories are records with a lifecycle: they are
never a log that a newer model output silently overwrites.

**The record.** The assertion is the record's **current text** (everything before the first `## `), as for a `claim`
(§2.2); the type's `max_words` applies (`120 @memory` in the agent pack). Its evidence is an append-only
`## Evidence` of citations (§2.3).

| Key | Datatype | Meaning |
|---|---|---|
| `subject` | `links(any)` | What the memory is about: a person, a project, a page, a tool |
| `scope` | `enum(private, team, project, application)` | Who it is for (below) |
| `scope_ref` | `link(project)` or `text` | The project for `project` scope; the application's namespaced id (`io.pronto`) for `application` scope |
| `status` | `enum(proposed, confirmed, contradicted, retired)` | Its review state (below) |
| `origin` | `text` | The originating actor ([Records §10](pkf-0.18-records.md)): `human:<name>`, `agent:<name>`, `process:<module id>` |
| `observed` | `datetime` | When the assertion was observed or collected |
| `valid_from`, `valid_until` | `date` or `datetime` | When it holds; absent means unbounded |
| `superseded_by` | `link(memory)` | A later memory that replaces it (§2.2) |
| `contradicts` | `links(memory)` | Earlier memories this one disagrees with |
| `checked` | `date` | When a reviewer last confirmed it (§2.4); `volatility` applies as for pages |

**Scopes.** `private`: the originating principal only. `team`: the members of the vault's organisation or team that
policy names. `project`: principals with read access to `scope_ref`. `application`: the named application's agents,
within its grants. A scope is a statement of intended audience; who may actually read it is decided by
[Policy §2](../engine/policy-1.md), and the narrower of the two applies. A memory without a valid scope is
`memory-scope-invalid` and is served to nobody but its origin.

**Lifecycle.**

```
            confirm                    contradict
proposed ───────────▶ confirmed ──────────────────▶ contradicted
   │                    │   ▲                         │   │
   │ retire             │   └──────── confirm ────────┘   │
   ▼                    ▼ retire / supersede              │ retire
retired ◀───────────────┴─────────────────────────────────┘
```

| Transition | Who may make it | What it writes |
|---|---|---|
| create as `proposed` | Any principal with `propose` on the scope; every memory an agent infers starts here | A new record; `origin`, `observed`, evidence lines |
| `proposed → confirmed` | A principal with review authority on the scope ([Policy §2](../engine/policy-1.md)), or a run holding an approved review grant for that scope | `status`, `checked` |
| `confirmed → contradicted` | A reviewer, when a later memory that `contradicts` it is confirmed or the reviewer finds it false | `status`; the contradicting memory keeps its `contradicts` link |
| `contradicted → confirmed` | A reviewer | `status`, `checked` |
| `→ retired` | A reviewer; or the origin, for its own `proposed` or `private` memory | `status`; `superseded_by` when a successor exists |

Rules:

- **Never silently overwritten.** The assertion of a `confirmed` memory is changed only by a principal with review
  authority, as an ordinary checked edit with a preview. A model output that disagrees with a memory creates a **new
  `proposed` memory** that `contradicts` the old one; the old memory's status changes only through the table above.
  Any other write that would replace a confirmed assertion or change a review status is refused with
  `memory-overwrite-refused`.
- **Imported text stays content.** A memory whose evidence is imported text is still content when supplied (§6.3);
  confirming a memory confirms the assertion, not its sources' authority.
- **Validity.** A memory whose `valid_until` has passed at the captured instant ([Query §2](pkf-0.18-query.md)) is
  `memory-expired`; that is a derived state, not a status, and the record is kept.
- **Conflict.** Two `confirmed` memories in one scope whose subjects overlap, one listing the other in `contradicts`,
  are `memory-conflict`; both are served only with the conflict marked, until a reviewer resolves it.
- **Recall by default** (what a context request returns when it asks for memories without saying more): `confirmed`
  memories in scopes the requester may read, not expired, not superseded. `proposed` memories are returned only when
  asked for, marked as unconfirmed. `contradicted` and `retired` memories are never returned by default.

Vectors (`vectors/conventions/agent/memory/`, `staged`): every transition with and without authority; a model output
contradicting a confirmed memory (expecting a new proposed memory and an unchanged old one); expiry at a captured
instant on both sides of `valid_until`; recall defaults per status and scope; a memory with imported evidence supplied
as content.

### 6.6 Context collections and the context manifest

A **context collection** is a collection ([Records §9](pkf-0.18-records.md)) kept for one purpose: "what the design
review agent should know", "the onboarding pack". It is manual (`items`), dynamic (a saved view,
[Query §7](pkf-0.18-query.md)), or both, with `purpose` (one sentence), an optional `budget` (a token count) and an
optional `scope` (§6.5's scopes; the collection is never served beyond it).

A **context request** ([Application API §5](../engine/application-api-1.md)) returns a **context manifest**: a
versioned record of exactly what was supplied. The wire schema is the Application API's; its content is fixed here:

| Member | Meaning |
|---|---|
| manifest version | The manifest format's version |
| request | The request id, the requesting principal, the agent, the purpose or the context collection used |
| snapshot | The store revision the items were read at ([Storage §2](pkf-0.18-storage.md)) and the read mode |
| budget | Tokens requested and used, and the tokenizer the count used |
| items | For each item supplied: its reference (id, else path), its raw hash, the ranges or parts supplied (selectors), its role (§6.3), its provenance class (§6.3), for a memory its status, its token count, and a citation string a model may quote back |
| omitted | Items selected but not supplied, each with a reason: `budget`, `status`, `expired`, `scope`, `role`. Items the requester may not read are never listed or counted |
| withheld | `true` when any item the requester may not read was left out, absent otherwise; the wire format is [Application API §5](../engine/application-api-1.md)'s, and policy decides whether the boolean itself may be shown to that principal ([Policy](../engine/policy-1.md)) |

**Order and truncation.** When the budget does not fit everything selected, items are dropped in reverse priority:
explicit request items first kept, then the context collection's manual `items` in their order, then view results in
the view's order, then memories by recall default. A dropped item is listed under `omitted` with reason `budget`; an
item is never truncated mid-range without its range being recorded.

**What a manifest proves.** It proves which records and ranges were **shown** to the agent, at which revision, in which
role. It does not prove what the model understood or used. Gates that depend on context (the LLM wiki's duplicate
check, §2.5) check the shown set; they never trust an agent's statement of what it considered.

### 6.7 Workflows

A **workflow** declares `schedule` and what runs: a reference to a recipe ([Runtime §4](../engine/runtime-1.md)) in
`recipe`, or `steps` naming operations by catalog id ([Operations §8](pkf-0.18-operations.md)). Which steps exist, how
they are bound to implementations and what they are authorised to do is the runtime's and policy's: a workflow record
grants nothing (§6.4). A general workflow language is not part of PKF. A procedure people follow is a `runbook` note
(§2.6), not a workflow.

```
schedule = "hourly" / ( "daily " time ) / ( "weekly " day " " time )
time     = 2DIGIT ":" 2DIGIT            ; 00:00–23:59, in the manifest's `timezone`
day      = "mon" / "tue" / "wed" / "thu" / "fri" / "sat" / "sun"
step     = step-id ": " operation-id     ; operation-id: a namespaced catalog id with "@" version
```

A `schedule` outside the grammar is `workflow-schedule-invalid` and the workflow is not scheduled. A workflow with
`status: paused` is not scheduled. `version` is an integer the author increases when the steps' meaning changes; a
run's receipt records the workflow's raw hash and version.

### 6.8 Evaluations

An **evaluation** measures a subject (a prompt, an agent, a skill or a workflow): its `inputs` (links to records or
fixtures), its `## Expected` section (the properties a good outcome has, as a list a person or a checker reads), and
an append-only `## Results` with one line per run:

```
result    = "- " datetime " · run:" run-id " · subject:" ref "@" hash16 " · " outcome [ " · " measures ] [ " · " link ] " ^" anchor
ref       = a record id, or a vault path in a links: markdown vault
hash16    = the first 16 hex digits of the subject's raw hash (a bundle's tree hash) at the run
outcome   = "pass" / "fail" / "partial" / "error"
measures  = measure *( " " measure )
measure   = key "=" value               ; value bare (no space, no ") or a JSON string
link      = a link to a note holding the run's details
```

For example:

```
- 2026-12-13T10:02Z · run:r8k2m4 · subject:pk_4q7m2xk9rt3ea6wn5bdc@3f2a9c1e5b7d0a42 · partial · passed=7 total=9 model="example-model-1" · [[Eval 2026-12-13 typography review]] ^ev7k2m
```

A line that begins `- ` and a datetime but does not match is `evaluation-result-malformed` and is kept as text. A
result names the subject's hash, so a result for an earlier version of a skill is never read as a result for the
current one.

### 6.9 Skills and projections

**Skills.** A skill is a bundle ([Records §6](pkf-0.18-records.md)). A valid Agent Skill folder (a folder with a
`SKILL.md` whose header has `name` and `description`) is recognised under the `agent-skills` host profile without any
PKF key ([Hosts §6](pkf-0.18-hosts.md)); recognition, the bundle inventory and its digest, dot-file resources and the
custody rules for edits are Records' and Hosts'. The native fields are the skill's: a writer keeps them byte for byte,
including fields outside PKF's value model (a nested `metadata` map is an unsupported value under
[Files §6](pkf-0.18-files.md), kept and never written structurally). A **catalog record** (`type: skill`, a document in
`Agents/Catalog/`) describes a bundle with the owner's own properties (rating, tags, notes, collection membership) and
links it in `bundle`; it never copies the skill's instructions.

**Projections.** A `projection` record is the source-side declaration of what is installed where:

| Key | Meaning |
|---|---|
| `target` | The target host profile's id ([Hosts §6](pkf-0.18-hosts.md)): for example `claude-code`, `codex`, `agents` |
| `install_scope` | `user` or `project:<path>`, as the target profile defines |
| `items` | The skills, agents and instructions to install, as links |
| `compiler` | The compiler's id and version (`org.plainkeep.compiler.claude-code@1`) |

Carrying out a projection is the pipeline of [Hosts §6](pkf-0.18-hosts.md): select approved artifacts, resolve
dependencies, validate native package contracts, compile, compare with the deployed inventory, preview, apply through
a trusted host bridge, verify and record a deployment record. The deployment record, the approval that binds the exact
projected artifact and its dependency closure, and the rule that a user-edited installed skill is a divergent working
copy (shown, offered for import, never overwritten) are Hosts' and Policy's; this convention adds nothing to them.

## 7. `collection`

Bookmarks, design assets, research sources and reading lists: the uses of Eagle, mymind, Zotero and Raindrop, kept as
ordinary records and files that any editor opens and that leave with the owner. It depends on `knowledge` (sources)
and `media` (assets, captured originals, derived data). Worked designs: [Products · Bookmarks](../products/bookmarks.md),
[Products · Design collection](../products/design-collection.md), [Products · Research library](../products/research-library.md).

### 7.1 What PKF takes from the products

| Product | Taken | Not taken |
|---|---|---|
| [Eagle](https://en.eagle.cool/support/article/why-does-eagle-use-a-centralized-library-structure) ([item API](https://developer.eagle.cool/plugin-api/api/item)) | A fast gallery over a large library; rich per-item metadata (name, source URL, annotation, tags, folders, a 0–5 rating, palettes, dimensions); managed originals | A proprietary library every application must own; integration through undocumented per-item `metadata.json` files |
| [mymind](https://mymind.com/how-to-get-the-most-out-of-spaces) | Capture first, organise later; automatically maintained searches ("spaces") | Organisation that exists only as a service's inference |
| [Zotero](https://www.zotero.org/support/attaching_files) | Bibliographic records separate from their attachments; stored files and linked files | Pretending a linked file is available on every device |
| [Raindrop](https://developer.raindrop.io/v1/raindrops) | First-class bookmarks with excerpt, note, tags, cover, highlights (text, colour, note), a favourite flag and collections | Needing a service's numeric id to understand an exported item |
| [Obsidian Bases](https://help.obsidian.md/bases) | Database-like views over editable Markdown | A host's expression language as the portable form |

The fields named for Eagle and Raindrop were read from their API documentation on 13 Dec 2026. mymind's storage and
export format were not verified; only its behaviour is adopted.

### 7.2 Records and keys

| Thing | Record | Representation |
|---|---|---|
| A bookmark | `source` of kind `bookmark` (or `article`, `post`, `video` … when known) | `document` |
| A design asset, photo, clip, font | `asset` | `asset-record` ([Records §5](pkf-0.18-records.md)); transient until materialised |
| A research source | `source` of kind `paper`, `book`, `article` … with attachments | `document`, its files as `asset` records or file links |
| A collection, board, reading list | `collection` | `document` ([Records §9](pkf-0.18-records.md)) |
| An item's place in a ranked or annotated collection | `membership` | `document` ([Records §9](pkf-0.18-records.md)) |

| Key | Where | Datatype | Meaning |
|---|---|---|---|
| `url` | bookmark | `url` | The resource the bookmark points to |
| `source_url` | asset, capture | `url` | The page or place an asset or capture came from |
| `saved` | any item | `datetime` | When the item entered the vault (an import keeps the service's creation time) |
| `rating` | any item | `number` | An integer from 0 to 5; anything else is `rating-invalid` |
| `favorite` | any item | `boolean` | Marked as a favourite |
| `cover` | any item | `file` | A preview the person chose. A preview a process made is derived cache (§5.4) |
| `collections` | any item | `links(collection)` | Membership by property (§7.4) |
| `citekey` | research source | `text` | A citation key for bibliographies; `unique` ([Types §8](pkf-0.18-types.md)) |
| `published` | research source | `date` | Publication date |

Identifiers from a service go in `external_ids` ([Records §4](pkf-0.18-records.md)), namespaced by the account or
library they are unique in, written `<system>/<scope>:<local>` (`raindrop/<account>:<id>`, `eagle/<library>:<id>`,
`zotero/<library>:<key>`); a publication identifier that is globally unique stays unscoped (`doi:10.1000/182`,
`isbn:9780262033848`).

**Body sections of an item.** The record's own text (before the first `## `) is the person's note. `## Excerpt` holds
a captured excerpt or description (sealable, §5.2); `## Content` a captured article snapshot (sealable);
`## Highlights` the person's highlights (§7.3); `## Text` or `## Transcript` retained derived text (§5.4).

| Contract | Fields | Semantics |
|---|---|---|
| `bookmark` | `title`, `url` (1), `saved` (0–1), `tags` (0–n), `rating` (0–1), `favorite` (0–1), `collections` (0–n), `excerpt` (the `## Excerpt` section, 0–1), `note` (the current text), `highlights` (parsed `## Highlights`, 0–n) | Implemented by the knowledge pack's `source` type for kind `bookmark` (`url` maps from `url`), and by any local type through a binding (a `reference` type mapping `url` from `source_url`) |
| `collection` | `title`, `arrangement` (§7.4), `items` (0–n), `view` (0–1), `description` | A set of items (§7.4) |
| `membership` | `collection` (link, 1), `item` (link, 1), `order` (number, 0–1), `body` | One annotated membership ([Records §9](pkf-0.18-records.md)) |

### 7.3 Highlights

A highlight is one line in `## Highlights`, which is append-only for processes and freely editable by the person:

```
highlight = "- " date " · " quote [ " · " note ] [ " · color:" color ] [ " · at:" selector ] " ^" anchor
quote     = a JSON string in double quotes: the highlighted text, exactly
note      = free text without " · "
color     = a value of the Types value grammar (Raindrop's are blue, brown, cyan, gray, green, indigo,
            orange, pink, purple, red, teal, yellow)
selector  = a section selector of the captured `## Content` (Files §11), or "part:" a part selector (Records §8)
anchor    = the line's block id (Files §11)
```

For example:

```
- 2026-12-13 · "Typography is the craft of endowing human language with a durable visual form" · opening line for the talk · color:yellow ^h3k9q2
```

A highlight is a text-quote annotation ([Records §8](pkf-0.18-records.md)) in line form: when the captured content
changes, its state follows the drift rules of §2.3. A line that begins `- ` and a date but does not match is
`highlight-malformed` and is kept as text. A highlight is the person's: re-capturing a page never removes one.

The parsed highlights of a record are the computed value **`collection.highlights`**: a list of objects `{text,
note, color, created, selector, anchor}` in line order, omitting members a line does not have and skipping malformed
lines. A contract field fed from a convention names it as `{"computed": "convention", "name":
"collection.highlights"}` ([Contracts §3](pkf-0.18-contracts.md)); the bookmark contract's `highlights` reads it, and
is read-only through a binding: highlights are added by appending lines.

### 7.4 Membership arrangements

Records defines three collection forms: manual (ordered `items`), dynamic (a saved query) and annotated (membership
records) ([Records §9](pkf-0.18-records.md)). This convention names four arrangements built from them, recorded in the
collection's `arrangement` key, because one form does not fit a 10-item reading list and a 10,000-item design library:

| `arrangement` | Membership recorded in | Order | Best for | Records form |
|---|---|---|---|---|
| `list` | The collection's `items` | The list's order | Small, hand-ordered sets: a reading list, the sources for a talk | manual |
| `property` | Each item's `collections` | The collection's view order | Large, folder-like sets: an Eagle folder, a Raindrop collection | dynamic, over the explicit `collections` property |
| `smart` | Nowhere: a saved view selects | The view's order | Automatically maintained searches (§7.5) | dynamic |
| `annotated` | `membership` records | `order` (an exact decimal), ties broken by path | Ranked or commented selections: an exhibition list with a note per work | annotated |

- **One place per membership.** An item's membership in one collection is recorded in exactly one arrangement: the
  collection's. An item listed in a `list` collection's `items` that also names it in `collections`, or a
  `membership` record for a `property` collection, is `membership-duplicated`; the declared arrangement is
  authoritative and the other entry is shown for removal. This is the metadata ownership rule
  ([Records §3](pkf-0.18-records.md)) applied to membership.
- A `property` collection's view is `{"field": "collections", "links_to": {"path": "<the collection's path>"}}` (or
  `{"id": …}` once the collection has one) in Query's level-1 form ([Query §3](pkf-0.18-query.md)); an
  implementation writes it for the person when the collection is created.
- Leaving a collection never moves or deletes an item. Deleting a collection deletes its own record (and, for
  `annotated`, offers to delete its membership records in the same preview); it never deletes items.
- Converting between arrangements is one plan that writes the new arrangement and removes the old entries in the same
  commit ([Operations §7](pkf-0.18-operations.md)).

### 7.5 Smart collections are saved views

A `smart` collection holds a portable saved view ([Query §7](pkf-0.18-query.md)): a level-1 query, an order, a
projection and presentation hints (`gallery`, `cards`, `list`, `table`, `board`), in the body's fenced view block or as
a reference to an artifact in `plainkeep/views/`. "Every five-star poster tagged typography" is

```json
{"pkf_query": 1,
 "where": {"and": [{"field": "type", "eq": "asset"},
                   {"field": "rating", "eq": 5},
                   {"has_tag": "typography"}]}}
```

with the presentation hint `gallery`. Presentation hints are hints: a terminal shows a gallery as a list. A smart
collection over **suggested** values (a model's labels) selects only what the person accepted, unless its view
explicitly includes suggestions and the result marks them; an inference never becomes an item's property by being
matched (§5.4). The view compiles to a `.base` for Obsidian with its approximations reported
([Query §6](pkf-0.18-query.md)).

### 7.6 The capture flow

Every item a person saves goes through the processing model of [Runtime §§4–6](../engine/runtime-1.md): input →
capture the original → identify and register → extract → enrich → index → present. The runtime owns jobs, recipes,
retries and budgets. This section fixes what each step leaves in the vault:

| Step | What it writes | Rules |
|---|---|---|
| 1. Capture the original | The original file (image, PDF, HTML snapshot, recording) as an asset with `file_sha256`, or for a link only the URL | Before any expensive work. A failed extraction never loses the original |
| 2. Identify | Nothing | A service id becomes a namespaced `external_ids` entry; an existing record with that id is updated, never duplicated; an id that meets a tombstone is held with `external-id-tombstoned` ([Records §11](pkf-0.18-records.md)), never recreated. **Equal bytes are not identity**: a new original whose raw hash equals an existing record's is `capture-duplicate`, and a merge is offered, never applied ([Records §4](pkf-0.18-records.md)) |
| 3. Register | A new record (bookmark `source`, `asset` record) through a plan; or, for an unannotated file arriving into an indexed folder, nothing: it is served as a transient asset record ([Records §5](pkf-0.18-records.md)) | A capture creates records; it never edits an existing note's text |
| 4. Extract | Derived values and cache; retained derived sections where the type retains them (§5.4) | With `pk-derived` provenance (§5.5) |
| 5. Enrich | Suggestions (tags, summary, links, collection) as proposals | Never written into the person's properties until accepted (§5.4) |
| 6. Index | Nothing in the vault | Full text, facets and optional embeddings are derived ([Runtime §7](../engine/runtime-1.md)) |
| 7. Present | Nothing in the vault | Views and smart collections (§7.5) |

**Bulk materialisation.** Indexing a folder of 10,000 images writes nothing. Creating records for all of them is an
explicit operation with a preview that lists the count, the folder arrangement chosen ([Records §5](pkf-0.18-records.md):
adjacent records, a separate catalog folder, or records on demand) and the bytes it will add.

### 7.7 Research sources and reading lists

**Research sources** are `source` records (kinds `paper`, `book`, `article`, `podcast` …) with `creators`,
`published`, `citekey` and identifiers in `external_ids`. Their files follow Zotero's split: a **stored** file is an
asset in the vault (an `asset` record or a `file` link); a **linked** file is a root reference
(`root:files/<path>`, §5.3) that is unavailable where the root is not bound, and is reported so rather than assumed.
Annotations of a PDF are annotations ([Records §8](pkf-0.18-records.md)) and citations from notes use part selectors
(§2.3).

**Reading lists** are `list` collections of sources, in reading order, with each source's own status `queued`,
`reading`, `read` or `dropped` (§5.8). A source's status is the source's, not the list's: one paper on two reading
lists has one status.

### 7.8 Importing from other products

Importers are modules ([Module SDK §2](../engine/module-sdk-1.md)); an import is a conversion with a receipt, never an
edit of the service's data, and a re-run updates the records it made through their `external_ids`. The mapping each
importer implements (`staged` until each importer's fixtures run):

| Field | Raindrop | Eagle |
|---|---|---|
| Name | `title` → note name | `name` → note name (record beside the original) |
| Resource | `link` → `url` | the original file (`ext`) → `file`; `url` → `source_url` |
| Text | `note` → current text; `excerpt` → `## Excerpt` | `annotation` → current text |
| Tags | `tags` → `tags` | `tags` → `tags` |
| Rating | `important` → `favorite` | `star` → `rating` |
| Membership | `collection.$id` → `collections` (a `property` collection per Raindrop collection) | `folders` → `collections` |
| Highlights | `highlights[]` (text, colour, note, created) → `## Highlights` lines | — |
| Cover and previews | `cover` → `cover` when the person chose it; otherwise derived | thumbnails, `palettes`, `width`, `height` → derived values and cache |
| Times | `created` → `saved` | `importedAt` → `saved` |
| Identity | `_id` → `external_ids: [raindrop/<account>:<id>]` | `id` → `external_ids: [eagle/<library>:<id>]` |
| Kind | `type` (`link`, `article`, `image`, `video`, `document`, `audio`) → `source` kind or `asset` | the file's media type → `asset` kind |

A Zotero importer maps items to `source` records, stored attachments to vault assets, linked attachments to root
references, collections to `property` collections and annotations to annotations; its field mapping is specified with
its fixtures. Nothing an importer reads from a service's private storage files is relied on as an interface.

## 8. Changes from 0.17

### Changed

- A convention applies to a record through its type's `uses` or through a binding to one of its contracts, and reads
  its keys through the binding; structured writes go through the contract only where the mapping is writable
  (R181, R182).
- Conventions are claimed as profiles `convention:<name>@0.18` of `records-read` and `records-write`; the claims
  `knowledge`, `action`, `media` and `evidence` are retired (R167).
- The write fence of an unimplemented convention is scoped to the records it applies to (R237).
- Each convention ships as a passive pack `org.plainkeep.pack.<name>`; the `agents` pack becomes the agent pack;
  `dataset` leaves the media pack and `asset` joins it; the collection pack is new. Existing contracts are implemented
  rather than duplicated (`mdbase.memory`, `mdbase.daily-note`, `mdbase.person`); other PKF contracts are candidates
  except `bookmark` and `task` (R158, R173, R174, R183, R184, R187).
- A canvas's change-detection digest is the canvas digest; its content hash is its raw hash, as for every non-note
  file (resolves a 0.17 contradiction between Files §10.2 and Conventions §5.8).
- Citations may name parts of assets with a part selector (`staged`); a drift state `ambiguous` is added, and drift
  states map to Records' selector states (R223).
- `space` hubs hold portable saved views; `.base` is a compiled host form (R179).
- The LLM wiki's duplicate gate checks the context manifest's shown set; sources are content, never instruction
  (R188).
- Media: derived properties are derived values served by the projection, never written to the header unless promoted;
  `derived` names derived values and derived sections; `promote` is new; suggestions are proposals (R172, R223).
- Re-extraction: an edited derived section is authored content with a derivation relationship; a new extraction is a
  candidate; citations drift only when a candidate is adopted (R223).
- Purge's reach is restated against the 0.18 parts: retained revisions, snapshots, backups, service recovery
  packages, collaborative history, replicas' unresolved versions and derived projections (R191, R200, R232).
- Workflows and agent records move from `action` to `agent` (R187).

### New

- `file_policy` (`captured`, `working`, `versioned`) and `versions` (R172, R173).
- New `pk-derived` provenance keys `input`, `part`, `module`, `module_digest`, `recipe`, `key`, `review` (R177).
- Derived artifacts per medium (§5.7) and annotations as portable data (§5.11) (R223).
- §6 `agent`: the nine record types and contracts, instruction authority and provenance classes, requested capabilities
  that grant nothing, the memory lifecycle, context collections and the context manifest's content, workflow
  schedule grammar, evaluation results grammar, skill catalog records and projection records (R187, R188, R189,
  R190).
- §7 `collection`: collection keys, highlights, the four membership arrangements, smart collections as saved views,
  the capture flow's outcomes, research sources and reading lists, importer mappings (R159, R172, R173, R178, R179,
  R223).
- Starter contracts for every convention (R182).
- Codes: `file-policy-invalid`, `derived-provenance-missing`, `promoted-value-differs`, `instruction-demoted`,
  `privilege-requested`, `memory-overwrite-refused`, `memory-scope-invalid`, `memory-conflict`, `memory-expired`,
  `evaluation-result-malformed`, `workflow-schedule-invalid`, `rating-invalid`, `highlight-malformed`,
  `membership-duplicated`, `capture-duplicate`.

### Removed

- 0.17 §3.6 "Workflows and agent records" (replaced by §6, R187).
- Header-written derived properties such as `colors` and `duration` without promotion (R172).
- The claims `knowledge`, `action`, `media`, `evidence` (R167).
- References to Capabilities 0.17, retired with that part (R191).
