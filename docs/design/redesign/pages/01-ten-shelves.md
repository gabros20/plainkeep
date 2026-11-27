---
doc: page-01
title: "Page 01 · Ten shelves"
kind: proposal
status: superseded
superseded_by: page-02
date: 2026-11-24
page: https://claude.ai/artifact/VNMUxEEP8d643wio5PdokL
---
# Page 01 · Ten shelves

**Status:** superseded by [Page 02 · Folders hold facts](https://claude.ai/artifact/A5D7q9yVTGN3xW9kL6EoQy) · **Date:** 24 Nov 2026

**See also:** [this page as a page](https://claude.ai/artifact/VNMUxEEP8d643wio5PdokL)

Nothing here is implemented.

## 1. The problem

Opened in Obsidian, the live vault root shows 17 items. Four are the owner's content (`inbox`,
`journal`, `tasks`, `wiki`). Thirteen are system or engine files (`docs`, `jobs`, `plugins`,
`templates`, `AGENTS`, `CHANGELOG`, `CLAUDE`, `CONTRIBUTING`, `LICENSE`, `plainkeep.json`, `README`,
two `requirements` files). Measured on the live vault on 2026-11-24:

| Friction | Evidence |
|---|---|
| The root is mostly not yours | 13 of 17 root items are engine or system files. Since ADR-017 a vault is data only, so most of these look like residue from when the vault was a clone of the engine repo. |
| `wiki/` is one drawer sorted by type | 11 type folders. `wiki/research` holds 55 flat files spanning models, outreach, hosting, Hermes and hardware. A human looks for a topic and finds a type. |
| Status is a folder | `tasks/active`, `tasks/waiting`, `tasks/done`. A status change is a file move. No Kanban or Bases view can drive it. |
| Filenames are ids | `T-20261017-01.md`, `brief-9.md`, `cap-20260812-222311-826.md`. Unreadable in a file tree. |
| Work is split across drawers | A project's hub is in `wiki/projects`, its tasks in `tasks/done`, its research in `wiki/notes` and `wiki/research`. Nothing shows a project as one place. |
| No raw/compiled boundary | Imported research, synthesized notes and shadow notes all sit under `wiki/`. |
| One hand-kept index | `wiki/index.md` lists a fraction of the notes and was last touched 2026-10-14. |
| No home for agent artifacts | Prompts, agents, instructions and workflows have no place. Skills exist only as wiki notes. |

Aside: 16 of the 17 `wiki/files/brief*.md` shadow notes point at `/var/folders/.../pk-originals-roots-*`
temp paths. They look like test fixtures that leaked into the live vault and should be reviewed.

## 2. What the sources agree on

| Source | Taken | Left out |
|---|---|---|
| Karpathy LLM wiki | Raw sources are immutable, the wiki is compiled, a schema file tells the agent the rules; `index.md` and `log.md`; ingest, query, lint | A single wiki layer owned entirely by the model |
| OKF v0.2 | Directory of markdown plus YAML; `type` is the only required key; `description`; `sources`, `generated`, `verified`, `status`, `stale_after`; actor convention; `index.md` and `log.md` reserved at any level; tolerant consumers | Attested computations; standard links as the authoring syntax |
| OpenKnowledge | Provisional versus canonical with an explicit promotion step; folder descriptions written for the agent | Separate `research/` and `articles/` folders (status carries it) |
| nvk/llm-wiki | An index in every directory; `inbox/`, `raw/`, `output/`; Concept → Idea → Project; inventory records; dataset manifests | One isolated wiki per topic; dual links in prose |
| nashsu/llm_wiki | `purpose.md` beside the schema; entities versus concepts versus sources; saved queries | App-owned chat state in the vault |
| OpenClaw dreaming | Short-term signals are scored and promoted into durable memory; a human-readable diary of what was promoted and why; provenance gates | Automatic rewrite of durable memory |
| PARA | Sort work by actionability: projects end, areas do not, archive mirrors | Resources as one undivided bucket |
| Johnny.Decimal (your Craft guide) | Ten numbered decades, stable addresses, never renumber, shallow depth; documents versus catalogs; folders say where, tags say what | Numbered categories below the top level |
| Zettelkasten | One idea per note, links over folders, stable ids | Folderless everything |
| Pronto §8–9 | `prompts/`, `skills/<slug>/SKILL.md`, `agents/<slug>/AGENT.md`, `instructions/`, `resources/`; UUID plus slug identity; portable versus machine-local state; a rebuildable catalog | A second vault for agent artifacts |
| Warp, Dagu | A workflow is a small YAML file: name, description, typed params, steps, optional schedule | A resident scheduler or server |

They converge on one shape: **plain files in a tree, a small typed header on each, links between
them, generated indexes at every level, and caches beside the tree that can be rebuilt.**

## 3. The model

Today plainkeep answers three questions with one mechanism, the folder. v2 separates them.

| Question | Carried by | Changes when |
|---|---|---|
| Where do I find it? | The folder (shelf, then the shelf's own sort key) | The thing's role in your life changes |
| What is it? | `type:` in frontmatter | Never |
| What state is it in? | `status:` and the trust keys in frontmatter | Often, with a one-line diff |
| What is it connected to? | `[[wikilinks]]` and typed frontmatter links | Freely |

Because slugs are already globally unique and links resolve by basename, moving a file between
folders breaks no link. That existing rule is what makes this redesign cheap.

## 4. The ten shelves

Each shelf is sorted by the key people actually use for that kind of thing.

| Shelf | Holds | Sorted by | Written by |
|---|---|---|---|
| `00-inbox/` | Anything not yet placed: captures, unparented tasks, proposals | Arrival | `capture`, humans |
| `10-journal/` | Days, weeks, the structural log | Date | `start`, `close`, `week`, every verb's log line |
| `20-projects/` | Work with an end. One folder per project: hub, tasks, notes, deliverables | Project | `new project`, `task add` |
| `30-areas/` | Ongoing responsibilities. Same anatomy as a project, no end | Area | `wiki new area`, `task add` |
| `40-library/` | Knowledge that stays true after the work ends: concepts, research, how-tos, decisions | Topic | `wiki new`, `consolidate` |
| `50-catalog/` | Records with properties: people, companies, tools, books, models | Type | `wiki new person`, and so on |
| `60-sources/` | What someone else made, kept as evidence: bookmarks, file shadows, extracts, transcripts | Kind | `bookmark`, `files ingest`, `files extract` |
| `70-kit/` | What an agent loads or runs: prompts, skills, agents, instructions, workflows, resources | Artifact type | Humans, Pronto, `new verb` |
| `80-system/` | How this vault works: conventions, type registry, templates, views | — | Humans, `setup` |
| `90-archive/` | Finished projects and retired areas, mirrored | Mirrors origin | `archive`, `sweep` |

Root files: `Home.md` (purpose and entry points, human-written), `index.md` (generated map),
`AGENTS.md`, `CLAUDE.md`. Machine state moves to `.plainkeep/` (marker, jobs registry, plugins,
`plainkeep.json`, `catalog.jsonl`). Caches stay in `.index/`, untracked.

### Placement rule (first hit wins)

1. Not sure yet → `00-inbox/`.
2. It is about a day or a week → `10-journal/`.
3. Someone else made it and you keep it as evidence → `60-sources/`.
4. An agent loads or runs it → `70-kit/`.
5. It is a thing with properties → `50-catalog/<type>/`.
6. It serves work that ends → `20-projects/<project>/`.
7. It serves a responsibility that does not end → `30-areas/<area>/`.
8. Otherwise it is knowledge → `40-library/<topic>/`.

The verb applies this rule. The caller supplies content and, where needed, a parent or a topic.

## 5. The envelope

Every object carries the same header. Plainkeep's existing keys stay; the additions are OKF's
trust family and a stable id.

```yaml
---
id: 01JDK7W2M8Q4          # stable across renames; minted by the verb
type: research             # required; the only key OKF requires
title: Hungarian STT models 2026
description: Which speech-to-text models handle Hungarian well enough for triage.
status: draft              # per-type vocabulary, declared in the registry
created: 2026-11-02
updated: 2026-11-20
tags: [stt, hungarian]
aliases: []
parent: "[[small-llms-hungarian-triage]]"     # optional typed link
sources:
  - { id: whisper-card, resource: /60-sources/bookmarks/whisper-large-v3-model-card.md }
generated: { by: claude-code/fable-5.2, at: 2026-11-02T10:14:00+01:00 }
verified:  { by: human:tamas, at: 2026-11-20T18:40:00+01:00 }
stale_after: 2027-05-01T00:00:00Z
---
```

- `generated.by` replaces `author: agent`. The three note planes become derivable: a `human:` actor
  is the human plane, a tool actor with `derived_from` is the derived plane, any other actor is the
  agent plane.
- Trust tier is derived, never stored: no `verified` is unverified, a non-human verifier is
  machine-confirmed, a `human:` verifier is human-reviewed.
- Status vocabularies: knowledge `draft | stable | deprecated`; tasks `inbox | active | waiting |
  done`; projects `idea | active | paused | done`.
- Typed relationships live in frontmatter (`parent`, `client`, `people`, `sources`). Body wikilinks
  are untyped mentions.

### Types

| Family | Types | Shelf |
|---|---|---|
| Time | `journal`, `week`, `meeting` | Journal; meetings sit with their project or area |
| Work | `project`, `area`, `task`, `decision`, `doc` (letter, chapter, report, spec), `idea` | Projects, Areas |
| Knowledge | `note`, `research`, `runbook`, `comparison`, `question`, `prediction` | Library |
| Records | `person`, `company`, `tool`, `book`, `model` | Catalog |
| Sources | `bookmark`, `file`, `extract`, `transcript`, `clip`, `dataset` | Sources |
| Kit | `prompt`, `skill`, `agent`, `instruction`, `workflow`, `resource` | Kit |

The registry stays data. Each entry gains a shelf, a placement key and a status vocabulary:

```yaml
research: { shelf: library, place: topic,  status: [draft, stable, deprecated] }
task:     { shelf: parent,  place: tasks/, status: [inbox, active, waiting, done] }
person:   { shelf: catalog, place: people/ }
project:  { shelf: projects, place: own-folder, hub: true, status: [idea, active, paused, done] }
```

## 6. Projects and tasks

A project is a folder, and the folder is the whole project.

```
20-projects/anysource/
  anysource.md            hub: compiled truth over an append-only timeline
  index.md                generated listing
  tasks/
    initialize-docs-repository.md      type: task, status: done, id: T-20261017-01
    qualify-core-against-synthetic-app.md
  architecture-research.md             type: research
  evidence-ledger.md                   type: note
  docs/                                deliverables: specs, letters, chapters
```

- A task is a note. Its status is a frontmatter value, never a folder. `plainkeep task move` becomes
  a one-line diff.
- A task lives beside what it serves: `<project>/tasks/` or `<area>/tasks/`. A task with no parent is
  untriaged by definition and stays in `00-inbox/`.
- The filename is the readable slug. The `T-…` id stays in frontmatter and as an alias.
- Boards are views, not files to maintain. Obsidian Bases has a native Kanban layout since 1.14 that
  groups by a property; dragging a card rewrites `status:`. Plainkeep ships `tasks.base` with Board,
  Due and Waiting views, and `plainkeep task list` reads the same frontmatter.
- Inline `- [ ]` lines stay legal as checklists inside a note. They are not tracked objects.
- Archiving a project is one folder move to `90-archive/projects/`. Its tasks and notes go with it.
- The same slug addresses the project in all three roots: the vault folder, `repo:` in `~/work`,
  `files:` in `~/files`.
- A client is a `company` record with `relationship: client`. Its projects point at it with
  `client:`. A Clients view filters the catalog.

## 7. How knowledge matures

```
signal            →  source          →  draft            →  stable          →  deprecated
capture, journal     ingest, bookmark    research, distill    consolidate        superseded_by
00-inbox             60-sources          40-library           40-library         stays, marked
```

This is the dreaming loop with plainkeep's existing consent rule. The scheduled part stays a scan:
`organize` and `consolidate` rank what recurs across the journal, inbox and recent notes and write
proposals. A human applies them. Each applied promotion appends one line to `10-journal/log.md`,
which doubles as the dream diary and as the OKF `log.md`. A model never promotes on its own.

## 8. The kit

```
70-kit/
  prompts/release-review.md
  skills/web-research/SKILL.md   (+ scripts/, references/, assets/)
  agents/research-lead/AGENT.md  (+ overlays/claude.yaml, overlays/codex.toml)
  instructions/coding-style.md
  workflows/weekly-review.yaml
  resources/
```

This is Pronto's canonical layout plus `workflows/`. Pronto can open `70-kit/` as its vault; its
`.pronto/` state sits inside that folder. Like Obsidian, it is an editor writing files directly, so
it needs the same treaty: plainkeep indexes and lints the shelf and never rewrites it.

A workflow is a declaration. Steps are plainkeep verbs or a kit prompt handed to a kit agent, so
every run still goes through the one door:

```yaml
name: weekly-review
description: Close the week, surface stale tasks, draft next week's plan.
params:
  - { name: week, type: string, default: current }
schedule: "0 17 * * 5"
steps:
  - { id: close,  run: plainkeep week --json }
  - { id: stale,  run: plainkeep task list --status waiting --json }
  - { id: plan,   agent: planner, prompt: weekly-plan, needs: [close, stale] }
```

The format can ship before a runner. A runner is a new verb and a separate decision; confirm-class
steps never run unattended.

## 9. One vault, many readers

| Reader | Reads | Needs |
|---|---|---|
| Obsidian, any editor | The tree, `Home.md`, Bases views | Nothing; hidden dot-folders keep machine state out of sight |
| Agents via CLI or MCP | `plainkeep search`, `orient`, verbs | The engine |
| An agent with no CLI | `AGENTS.md`, root `index.md`, per-folder `index.md` | `cat` |
| Scripts and databases | `.plainkeep/catalog.jsonl`: one line per object with id, type, slug, path, title, description, status, tags, links | A JSON parser |
| OKF consumers | The tree itself; `plainkeep export okf` rewrites wikilinks to bundle-absolute links | Nothing |
| Pronto | `70-kit/` | Its own app |

File to row and back: one object is one row (`id`, `type`, `slug`, `path`, frontmatter as JSON,
body). One link is one edge (`src`, `dst`, `rel`). `id` is the primary key, so a round trip through a
database survives renames. Embeddings and the FTS index stay disposable caches in `.index/`.

`index.md` files are generated by `plainkeep index` from each note's `title` and `description`
(which `enrich` already writes), are byte-deterministic, and are committed so the map exists without
the engine. The Obsidian pack lists them under excluded files so the quick switcher stays clean.

## 10. Migration map (live vault counts)

| Today | Count | Goes to |
|---|---|---|
| `wiki/projects` | 5 | `20-projects/<slug>/<slug>.md` |
| `tasks/{inbox,active,waiting,done}` | 6 | `<parent>/tasks/<slug>.md`, status in frontmatter |
| `wiki/areas` | 1 | `30-areas/go-to-market/` |
| `wiki/notes` | 21 | Split: `*-hub` to areas, `anysource-*` to its project, the rest to library topics |
| `wiki/research` | 55 | `40-library/<topic>/` or the owning project; topics proposed by `organize`, approved by you |
| `wiki/runbooks` | 9 | `40-library/<topic>/` or the owning area, type unchanged |
| `wiki/clients`, `wiki/people` | 7, 1 | `50-catalog/companies/`, `50-catalog/people/` |
| `wiki/bookmarks`, `wiki/files` | 1, 17 | `60-sources/bookmarks/`, `60-sources/files/` with readable slugs |
| `wiki/skills` | 6 | `70-kit/skills/<slug>/` if they are real skills, otherwise `50-catalog/tools/` |
| `wiki/conventions.md`, `templates/wiki`, `wiki/canvas` | — | `80-system/` |
| `journal`, `inbox` | 121, 3 | `10-journal/`, `00-inbox/` |
| `jobs`, `plugins`, `plainkeep.json` | — | `.plainkeep/` |
| `docs`, `CHANGELOG`, `CONTRIBUTING`, `LICENSE`, `README`, `requirements*.txt`, `templates/project-repo`, `templates/obsidian` | — | Out of the vault; they belong to the engine tree |

### Engine touchpoints

`templates/wiki/types.json` and `bin/lib/notetype.py` (registry v2), `bin/lib/filing.py` (task status
from frontmatter), `bin/lib/indexlib.py` (collections derived from shelf and type, old `--collection`
values kept as aliases), `bin/lib/wall.py` and both guardrails (protected paths), `doctor` (type
required, sources immutable by hash, plaintext-only vault-wide), `index` (generated `index.md` and
`catalog.jsonl`), `bin/lib/migrate.py` (layout migration), `vault init`, the Obsidian pack, the
`operate-plainkeep` manual. No verb spelling changes.

### Phases

1. **Decide.** An ADR for the layout and the envelope. Clear engine residue from the vault root.
2. **Layout as data.** The registry declares shelves; `vault.json` carries `layout: 1 | 2`; both
   resolve; the parity suite covers both.
3. **Migrate.** `plainkeep migrate layout --dry-run`, then apply with one commit per move batch.
   Tasks get status in frontmatter here.
4. **Maps and views.** Generated `index.md`, `catalog.jsonl`, the Bases pack, `Home.md`.
5. **Envelope.** `id`, `generated`, `verified`, `sources`; `export okf`.
6. **Kit.** The shelf, the Pronto treaty, the workflow format. A runner only if it earns an ADR.

## 11. Decisions that are yours

1. Numbered shelf prefixes (`20-projects`) or plain names (`projects`). Recommended: numbered, top
   level only, matching your Craft guide.
2. Tasks beside their parent, or one central `tasks/` folder. Recommended: beside the parent.
3. Clients as `company` records, or their own shelf. Recommended: records.
4. `index.md` (OKF) or `_index.md` (sorts first, never collides). Recommended: `index.md`.
5. Kit inside the vault, or a separate Pronto vault that plainkeep only indexes. Recommended: inside.

## 12. Risks

- Agent files at the root have no frontmatter, so strict in-place OKF conformance needs `type:` on
  `AGENTS.md` and `CLAUDE.md`. Whether every agent host tolerates frontmatter there is untested.
- `SKILL.md` and `AGENT.md` repeat across folders and break basename uniqueness. The kit shelf must
  be addressed by folder slug, and Obsidian links to a skill need the folder in the link.
- Topic folders can decay the way `wiki/research` did. The guard is a cap of roughly ten topics and
  a doctor warning past forty notes in one folder.
- The 59 recorded guardrail verdicts and the parity oracle depend on today's paths. Phase 2 has to
  re-record them deliberately.
