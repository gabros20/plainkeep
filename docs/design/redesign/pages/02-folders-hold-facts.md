---
doc: page-02
title: "Page 02 · Folders hold facts"
kind: proposal
status: superseded
superseded_by: page-03
supersedes: page-01
date: 2026-11-24
page: https://claude.ai/artifact/A5D7q9yVTGN3xW9kL6EoQy
---
# Page 02 · Folders hold facts

**Status:** superseded by [Page 03 · Everything is a record](https://claude.ai/artifact/9wk8YxxyVdmNzUGp3rXnoP) · **Date:** 24 Nov 2026 · **Supersedes:** [Page 01 · Ten shelves](https://claude.ai/artifact/VNMUxEEP8d643wio5PdokL)

**See also:** [this page as a page](https://claude.ai/artifact/A5D7q9yVTGN3xW9kL6EoQy)

Clean-slate: it assumes the engine is rewritten
to fit and carries no migration or compatibility plan.

## 1. The problem

Opened in Obsidian, the vault root shows 17 items and only four are the owner's content. Under
`wiki/` everything is sorted by note type, 55 research notes sit in one flat list, tasks are named
`T-20261017-01.md` and change state by moving between folders, one project's material is spread
over three folders, and prompts, agents and workflows have no home. The structure is workable for
an agent and hard for a person to read or navigate.

## 2. What the first draft got wrong

The first draft ("ten shelves") sorted notes by what they are *for*: project, area, topic. Two
adversarial reviews tested it against the live vault.

- Filing 37 real notes by its placement rule gave two or more defensible folders for 27 of them
  (73%). A registry of broad topic folders gave 23 of 37 (62%). Purpose and topic are judgments, and
  a judgment stored as a path turns every disagreement into a file move.
- Research filed inside a project was archived with the project. Nothing could have two parents.
- The rule, the type registry and the worked examples contradicted each other for research,
  meetings, decisions and runbooks.
- Its status vocabulary ignored the states the vault actually uses (`active`, `snapshot`,
  `superseded`), and its nested header keys do not survive a simple parser or Obsidian's
  properties editor.

What survived: clearing the root, readable filenames, status as a property with a board as a view,
separating captured sources from your own writing, and trust keys written flat.

## 3. Three rules

1. **The path is a lookup, never a judgment.** A file's folder follows from its `type` alone (plus a
   date or its one parent where the type says so). A model chooses the type and the properties. The
   verb computes the path. Two filers who agree on the type always produce the same path.
2. **Meaning lives in properties and links.** Which projects a note serves, which topics it belongs
   to, what it supersedes: all of that is a property or a link, can hold several values, and shows
   up in a diff when it changes. A wrong guess is a one-line fix, not a move.
3. **Nothing moves when its state changes.** Draft to active, active to done, done to archived are
   status changes. Paths are stable for the life of a note, so links, ids and exports stay valid.

Where a judgment is unavoidable, it is made to land inside one folder. Whether something is a
`note` or a `report` is debatable; both live in `notes/`, so the debate never touches the tree.

## 4. The folders

| Folder | Holds | Path computed from |
|---|---|---|
| `inbox/` | Raw captures not yet typed | arrival time |
| `journal/` | Days, weeks, meetings: anything that happened on a date | the date |
| `maps/` | Topic maps: the human entry points into the notes | slug |
| `notes/` | Everything you or your agents wrote as knowledge, one flat folder | slug |
| `projects/` | One folder per project or ongoing area: its hub and its deliverables | slug |
| `tasks/` | Every task, one note each | year created |
| `records/` | Things in the world with properties: people, companies, tools, books, models | kind |
| `sources/` | What someone else made, captured and never edited | kind |
| `kit/` | What an agent loads or runs, in Pronto's layout | artifact type |
| `system/` | Type registry, tag list, templates, saved views, conventions | fixed |

Root files: `Home.md`, `AGENTS.md`, `CLAUDE.md`. Nothing else. Machine-local state stays in an
untracked dot-folder.

```
Home.md
inbox/      2026-11-24-1412-nvme-price-idea.md
journal/    2026/11/2026-11-24.md
            2026/11/2026-11-24 racehub-kickoff.md        type: meeting
            2026/2026-W48.md
maps/       ai-models.md   outreach.md   plainkeep.md   agent-infrastructure.md
notes/      hungarian-stt-models-2026.md                  type: report
            quantization-trades-accuracy-for-memory.md    type: note
            daily-linkedin-job-hunt.md                    type: runbook
projects/   anysource/anysource.md                        the hub
            anysource/design-0-1.md                       type: doc
            career/career.md                              type: area
tasks/      2026/qualify-core-against-synthetic-app.md
records/    people/  companies/  tools/  books/  models/
sources/    bookmarks/  files/  transcripts/  clips/
kit/        prompts/  skills/  agents/  instructions/  workflows/  resources/
system/     types.yaml  tags.md  conventions.md  templates/  views/
```

### The type registry is the only placement authority

```yaml
capture:  inbox/{date}-{time}-{slug}
day:      journal/{yyyy}/{mm}/{date}
week:     journal/{yyyy}/{yyyy}-W{ww}
meeting:  journal/{yyyy}/{mm}/{date} {slug}
map:      maps/{slug}
note:     notes/{slug}
report:   notes/{slug}
runbook:  notes/{slug}
decision: notes/{slug}
question: notes/{slug}
project:  projects/{slug}/{slug}
area:     projects/{slug}/{slug}
doc:      projects/{project}/{slug}      # the one type that needs a parent
task:     tasks/{yyyy}/{slug}
person:   records/people/{slug}          # company, tool, book, model alike
bookmark: sources/bookmarks/{slug}       # file, extract, transcript, clip alike
```

Adding a kind of record is one line. There is no prose rule beside this table.

### What each type is

| Family | Types | Test |
|---|---|---|
| Time | `day`, `week`, `meeting` | It happened on a date |
| Knowledge | `note` (one idea), `report` (a dated investigation, kept whole), `runbook`, `decision`, `question`, `map` | You or your agent wrote it to know something |
| Work | `project`, `area`, `task`, `doc` (letter, chapter, spec, anything written to hand over) | It is something to do or deliver |
| Records | `person`, `company`, `tool`, `book`, `model` | It is the thing itself, one file per thing |
| Sources | `bookmark`, `file`, `extract`, `transcript`, `clip` | Someone else wrote it; you captured it |
| Kit | `prompt`, `skill`, `agent`, `instruction`, `workflow`, `resource` | An agent loads or runs it |

Projects and areas share a folder on purpose. Whether the consultancy is a project or an area is
exactly the kind of call people disagree on, so it is a `type` value, not a location.

## 5. The header

Flat keys only. Every value is a scalar or a simple list, which is what Obsidian's properties
editor, Bases and a stdlib parser all handle.

```yaml
---
id: 01JDK7W2M8Q4
type: report
title: Hungarian STT models 2026
description: Which speech-to-text models handle Hungarian well enough for triage.
status: snapshot
created: 2026-11-02
updated: 2026-11-20
tags: [stt, hungarian]
projects: ["[[plainkeep]]"]
sources: ["[[whisper-large-v3-model-card]]"]
author: agent                      # human | agent | tool
written_by: claude-code/fable-5.2
verified_by: human:tamas
verified_at: 2026-11-20
review_after: 2027-05-01
superseded_by:
---
```

- **Identity.** The filename is the slug: readable, unique vault-wide, the link target. `id` never
  changes and is the database key. A task's `T-…` number is its `id`.
- **Membership.** `projects` is a list. A note can serve two projects or none.
- **Topics.** A note does not declare its topics. A map links to it, and backlinks show which maps
  do. Tags carry cross-cutting facets from a list kept in `system/tags.md`.
- **Trust.** `author` says which plane wrote it. `verified_by` empty means unverified; a `human:`
  value means you reviewed it.
- **Status by family**, taken from what the vault already uses:
  knowledge `draft | active | snapshot | superseded`; tasks `inbox | active | waiting | done |
  dropped`; projects `idea | active | paused | done`; sources have none.

## 6. How a person navigates

The file tree is no longer where topics live, so three things carry navigation.

- **`Home.md`** is the landing page: what this vault is for, the active projects, today's note, the
  open-task board, and the list of maps.
- **Maps** are the topics. A map is a short note that introduces a subject and links to its notes in
  sentences that say why each one matters. Maps overlap freely: the note on hardware limits appears
  in both the models map and the self-hosting map. `maps/` stays small enough to read as a table of
  contents.
- **Views** are saved Bases in `system/views/`: the task board grouped by status, tasks per project,
  notes per project, records per kind, notes awaiting review. Each project hub embeds its own.

### Atomic notes, distilled on demand

A long report stays whole, because its argument is the knowledge. Individual ideas are distilled
out of it into `note` files that link back with `sources`, and link to each other in prose that
states the relation:

```
This hardware ceiling is why [[quantization-trades-accuracy-for-memory]] decides which
[[open-weight-models-for-hungarian]] are usable on a single machine.
```

Distilling is proposed by the agent as drafts and applied by you, when a report gets touched or is
cited from a second topic. It is never a batch rewrite.

## 7. Projects and tasks

```
projects/anysource/
  anysource.md        hub: summary, status, repo: and files: pointers, timeline,
                      and embedded views of its tasks, notes and meetings
  design-0-1.md       type: doc
  relay-migration-plan.md
```

A project folder holds only what cannot outlive the project: its hub and its deliverables. Its
research is in `notes/` with `projects: ["[[anysource]]"]`, so finishing the project hides nothing.

```yaml
---
id: T-20261124-01
type: task
title: Qualify core against synthetic app
status: active
projects: ["[[anysource]]"]
priority: high
due: 2026-12-05
repeat:
---
```

- One folder for all tasks, bucketed by the year they were created, which never changes.
- The board is the Bases Kanban grouped by `status`. Dragging a card rewrites the property.
- A task with no project is simply a task with an empty `projects`. There is no second encoding.
- Checklists inside a note (`- [ ]`) stay checklists. A tracked task is a note.
- Finished projects and done tasks stay where they are. Views filter them out.
- Writing projects work the same way: a book is a project, its chapters are `doc` notes named in
  order, its research is in `notes/`.

## 8. Lifecycle

```
capture  →  source or draft  →  active  →  snapshot or superseded
inbox/      sources/ notes/     notes/     same file, status changes
```

A nightly scan may rank what recurs across the journal, inbox and recent notes and write proposals
to a review view. Applying one is a human act that changes a status and sets `verified_by`.
Nothing is promoted automatically, and a note with no status is treated as a draft, never as
settled.

## 9. The kit

`kit/` follows Pronto's canonical layout so Pronto can open it as its vault:
`prompts/<slug>.md`, `skills/<slug>/SKILL.md`, `agents/<slug>/AGENT.md`, `instructions/<slug>.md`,
`resources/`, plus `workflows/<slug>.yaml`, which Pronto ignores.

- Pronto owns these files. Plainkeep indexes them for search and reads identity from Pronto's
  catalog; it never rewrites them.
- A tool is a record, not a kit file: `records/tools/dagu.md` points at docs, package and repo.
- A workflow is a declaration: name, description, typed params, steps. Each step is a plainkeep verb
  or a kit prompt handed to a kit agent. A runner is a later decision.

## 10. For machines

- **Agents with the CLI:** `plainkeep search`, typed verbs, JSON out.
- **Agents without it:** `AGENTS.md`, then `Home.md` and `maps/`.
- **Scripts and databases:** `system/catalog.jsonl`, one line per object with id, type, slug, path,
  title, description, status, tags and links. One object is one row; one link is one edge.
- **OKF:** produced by an export that writes nested trust keys, standard links and `index.md`
  files. The vault itself does not claim conformance.
- **Search:** the full-text and embedding indexes are caches beside the vault, rebuilt from files.

## 11. The hard cases, refiled

| Note | First draft | Now |
|---|---|---|
| AnySource architecture research | project folder or library | `notes/`, `type: report`, `projects: [[anysource]]` |
| AnySource evidence ledger | sources or project | `notes/`, `type: note` |
| Daily LinkedIn job hunt | kit, library, area or project | `notes/`, `type: runbook`, `projects: [[career]]` |
| Web development consultancy | project or area | `projects/`; the type value settles it |
| HU NVMe SSD market 2026-11 | topic folder as lasting knowledge | `notes/`, `type: report`, `status: snapshot` |
| Architect studio cold emails | prompt, letters and research in one file | `notes/` whole; distilled when touched |

### Judgments that remain

- `note` or `report` or `runbook`: same folder, so a wrong call costs nothing.
- Record or note: the record is the thing (one file for Dagu); a note is something you think about
  it and links to the record.
- Source or report: who wrote it. Captured from outside is a source; produced here is a report.
- Which maps link to a note: additive, overlapping, and yours to curate.
- Map or note: this one does cross folders. The test is whether the file is mostly links to other
  notes (a map) or mostly its own content (a note). Today's five `*-hub` notes are maps.
- Note about a skill, or the skill itself: a `SKILL.md` package an agent loads is kit; a note
  describing how you use it stays in `notes/`.

### Check against the live vault

Reading the `type` already on each of the 125 notes and tasks: 102 map to a path with no decision
(55 research become `report`, 17 file shadows, 9 runbooks, 7 clients become `company`, 6 tasks,
5 projects, and the single area, person and bookmark). The other 23 need one decision each: the 21
`note` files split into notes and maps, the 6 `skill` notes are either kit or notes, and three
housekeeping files move to `system/` or go away. This counts paths only; it assumes the existing
types are right.

## 12. Decisions that are yours

1. **Kit inside the vault or its own root.** Recommended: inside, as `kit/`, since you asked for
   these objects to live with everything else. Cost: links to a skill package resolve through
   plainkeep but not by clicking in Obsidian.
2. **`notes/` flat or bucketed by year.** Recommended: flat until it passes a few thousand files,
   then by year created.
3. **Projects and areas in one folder.** Recommended: yes.
4. **Meetings in `journal/`.** Recommended: yes, because the date is a fact and the project is a
   property.
