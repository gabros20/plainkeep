---
doc: page-03
title: "Page 03 · Everything is a record"
kind: proposal
status: superseded
superseded_by: page-05
supersedes: page-02
date: 2026-11-25
page: https://claude.ai/artifact/9wk8YxxyVdmNzUGp3rXnoP
---
# Page 03 · Everything is a record

**Status:** superseded by [Page 05 · Two primitives](https://claude.ai/artifact/JpVZcLaHmwEpqx15AnS22o) · **Date:** 25 Nov 2026 · **Supersedes:** [Page 02 · Folders hold facts](https://claude.ai/artifact/A5D7q9yVTGN3xW9kL6EoQy)

**See also:** [this page as a page](https://claude.ai/artifact/9wk8YxxyVdmNzUGp3rXnoP)

Clean-slate; no migration or compatibility plan.

## 1. The question draft 2 could not answer

Draft 2 had folders called `records/` (people, companies, tools, books) and `kit/` (prompts, skills,
agents, workflows), beside `projects/`, `tasks/` and `journal/`. The challenge to it was simple:
a prompt is a record of the same kind of thing as a person is. So is a task, a project, a journal
day. Why are some of them "records" and others not, and why "records" at all?

There was no good answer. Tracing each grouping back to its reason:

| Draft 2 folder | Why it was there | Verdict |
|---|---|---|
| `records/` | To keep the root short, and because Craft separates "catalogs" from documents | No principle. Everything in the vault is a record, so the name says nothing. |
| `kit/` | Pronto expects `prompts/`, `skills/`, `agents/`, `instructions/` side by side | An integration detail dressed up as a category. Pronto's layout is those folders at a vault root, which is what top-level collections already give. |
| `sources/` | Captured material must not be edited | A real difference in behaviour. It survives, as one collection. |
| `notes/` holding four types | So that note-versus-report disagreements cost nothing | Right outcome, wrong framing. They share one contract, so they are one type. |
| `projects/<p>/` as a folder | Habit from PARA | Unprincipled. A project is a record like any other. |
| `system/` | Somewhere for the registry and views | The registry is a set of records about types. Views are records too. |

The grouping folders were borrowed from the systems I was asked to study instead of derived.

## 2. Why have folders at all

A file has exactly one path, so a folder can state exactly one thing about it. That thing should be:

1. **a fact**, so two filers always agree;
2. **exclusive**, so the file has one answer;
3. **permanent**, so the file never moves;
4. **what a person would name** when asked "show me all my …".

Topic fails 1 and 2. Project fails 2. Status fails 3. **Type** passes all four: a person is a
person, a task is a task. So the folder states the type, and nothing else.

## 3. The model

Five words, each with one meaning.

| Word | Meaning | On disk | In a database |
|---|---|---|---|
| **Record** | One thing | One file (or one folder with a main file, when it carries attachments) | Row |
| **Collection** | All records of one type | One top-level folder | Table |
| **Type** | The contract a collection's records follow | One file in `types/` | Schema |
| **Property** | A fact about a record | A flat key in the header | Column |
| **Link** | A relation between records | `[[slug]]` in a property or in prose | Foreign key |

A **view** is a saved query over collections (a Base). `Home.md` and maps are records whose job is
to link. There is no other concept. A task, a person, a prompt, a journal day and a type
definition are all records in collections.

## 4. When does something deserve its own type

This is the judgment that decides the folder list, and it is made once per type by whoever designs
the vault, never per note by whoever files.

**A type exists when the system has to treat its records differently.** One of:

- different properties (a person has `company`, `role`; a task has `due`, `priority`);
- a different lifecycle (tasks: inbox to done; sources: none, they never change);
- different behaviour (a map is what Home lists and what an agent reads first; a skill is a package
  an agent loads).

Otherwise it is the same type with a `kind` property.

| Looked like a type | Is actually | Why |
|---|---|---|
| report, runbook, decision, question | `note` with a `kind` | Same properties, same lifecycle, only the body template differs |
| area | `project` with `kind: area` | Same contract; whether it ends is one value |
| client, prospect, employer | `company` with a `relationship` | Same thing, different relation to you |
| letter, chapter, spec | `doc` with a `kind` | All are written to hand over |
| bookmark, file shadow, transcript, clip | `source` with a `kind` | All captured, all immutable, all carry origin and hash |
| day, week | `journal` with a `kind` | Same periodic log |
| map | its own type | Different behaviour: navigation, not knowledge |

## 5. The collections

Top level, flat, plural nouns. A collection appears when its first record does.

| Collection | A record is | Split by |
|---|---|---|
| `inbox/` | a raw capture with no type yet | — |
| `journal/` | a day or a week | date |
| `meetings/` | a conversation that happened | date |
| `tasks/` | something to do | year created |
| `projects/` | a commitment: a project or an ongoing area | — |
| `docs/` | something written to hand over | project |
| `notes/` | something written to know: an idea, a report, a runbook, a decision | — |
| `maps/` | a topic's table of contents | — |
| `sources/` | something captured from elsewhere, never edited | kind |
| `people/` `companies/` `books/` `tools/` `models/` | a thing in the world | — |
| `prompts/` `skills/` `agents/` `instructions/` `workflows/` | something an agent loads or runs | — |
| `types/` | the contract for one collection | — |
| `views/` | a saved query | — |

Root files: `Home.md`, `AGENTS.md`, `CLAUDE.md`, and the generated `catalog.jsonl`.

### One optional split per collection

A collection may be divided by **one** property, if that property is single-valued and never
changes: the date for `journal/` and `meetings/`, the year created for `tasks/`, the kind for
`sources/`, the project for `docs/` (a chapter belongs to one book for good). This is declared on
the type and computed by the verb. Anything multi-valued or changeable stays a property.

So a book is `projects/my-book.md`, its chapters are `docs/my-book/01-opening.md`, and its research
is in `notes/` with `projects: ["[[my-book]]"]`.

### A type is a record

```yaml
---
type: type
name: task
collection: tasks
path: "{created.year}/{slug}"
status: [inbox, active, waiting, done, dropped]
properties: [projects, priority, due, repeat]
---
A task is one thing to do. It is tracked from capture to done or dropped.
Link it to a project when it serves one; leave `projects` empty when it does not.

## Template
## Intent
## Plan
## Outcome
## Log
```

The description is written for the agent, which reads it before creating a record of that type.
Adding a collection to the vault is adding one file here. Nothing in the engine names a type.

## 6. Where grouping went

Twenty-odd folders is a longer sidebar than six. Grouping them is useful to a person and means
nothing to the system, so by the design's own rule it is a link, not a path. `Home.md` presents the
collections under headings that are yours to rename:

```
Do      [[tasks]] · [[projects]] · [[docs]] · [[meetings]]
Know    [[maps]] · [[notes]] · [[sources]]
World   [[people]] · [[companies]] · [[books]] · [[tools]]
Agents  [[prompts]] · [[skills]] · [[agents]] · [[workflows]]
When    [[journal]] · [[inbox]]
```

The tree stays honest: every folder name is a plain noun that needs no explaining.

## 7. What the kit became

Draft 2's `kit/` wrapper is gone. `prompts/`, `skills/`, `agents/` and `instructions/` are ordinary
collections whose types happen to follow Pronto's formats (`skills/<slug>/SKILL.md`,
`agents/<slug>/AGENT.md`). Since Pronto's canonical layout is those folders at a vault root, the
plainkeep vault can be opened as a Pronto vault directly. This assumes Pronto ignores folders it
does not know, which is a property of your own app to confirm. `workflows/` is a collection Pronto
does not read.

A tool is a record in `tools/` pointing at docs, package and repo. A skill is a record in `skills/`.
The difference between them is their type contract, which is the only difference there ever is.

## 8. Carried over from draft 2, unchanged

- **Flat header keys**: `id`, `type`, `title`, `description`, `status`, `created`, `updated`, `tags`,
  `projects`, `sources`, `author`, `written_by`, `verified_by`, `verified_at`, `review_after`,
  `superseded_by`. Plus `kind` where the type defines kinds.
- **Meaning in properties and links.** `projects` is a list. Topics are maps that link to notes.
- **Nothing moves when state changes.** Done and archived are status values.
- **Navigation** through `Home.md`, maps and views. Long reports stay whole; single ideas are
  distilled into their own notes on demand, linked in sentences that state the relation.
- **The board is a view** over `tasks/` grouped by `status`.
- **For machines**: `catalog.jsonl` with one line per record; search and embedding indexes as
  rebuildable caches; OKF through an export.

## 9. Costs, stated plainly

- The sidebar is long and alphabetical. Home carries the grouping.
- A wrong `kind` costs nothing. A wrong `type` moves a file between collections. The remaining
  cross-collection calls are note or map, note or source, and note or doc.
- Skills and agents are folders with a main file named `SKILL.md` or `AGENT.md`, so a wikilink to
  one resolves through plainkeep but not by clicking in Obsidian.
- The type list is a design decision per vault. The contract test keeps it short, but a person who
  adds a type for every nuance will rebuild the mess one level up.

## 10. Decisions that are yours

1. **Flat collections with grouping in Home, or grouping folders.** Recommended: flat.
2. **`types/` and `views/` visible as collections, or hidden.** Recommended: visible; they are how
   you change the vault.
3. **Which collections to start with.** Recommended: inbox, journal, tasks, projects, notes, maps,
   sources, people, companies, types, views. Add the rest when the first record needs them.
4. **`docs/` split by project.** Recommended: yes; it is the one place a folder per project earns
   its keep.

## 11. What came from where

A synthesis, and not an equal one. Strongest influence first.

| System | Weight | Taken | Left |
|---|---|---|---|
| Zettelkasten | Strong | One idea per note; links carry structure; a stable identity per note | Numeric ids as filenames; no folders at all |
| Evergreen notes | Strong | Atomic, concept-oriented, densely linked, association over hierarchy | Not yet written as rules: titles as claims, notes revised in place |
| Linking Your Thinking | Strong | Maps of content as the way in; a note in several maps; Home as the top map | The Atlas / Calendar / Efforts folder split |
| Karpathy's LLM wiki | Strong | Untouched sources, notes compiled from them, rules the agent reads first, one catalogue | A wiki owned entirely by the model; hand-kept `index.md` and `log.md` |
| OpenKnowledge | Medium | Agent-readable rules kept beside what they govern (the type files); draft and settled as states | Separate folders for drafts and articles |
| Google OKF | Medium | `type` as the one required key; `description`; provenance and trust fields | Nested keys and standard links natively; conformance is an export |
| nvk/llm-wiki, nashsu/llm_wiki | Medium | Inbox as drop zone; entities, concepts and sources as different things; idea before project | One wiki per topic; app-owned chat state |
| Pronto | Medium | Formats and folder names for prompts, skills, agents, instructions; id beside slug; rebuildable catalogue | A separate vault for agent artifacts |
| The owner's Craft guide | Medium | Documents versus catalogs, which became "a type has its own properties"; folders say where, tags say what | Numbered areas; archive as a mirrored folder |
| Obsidian task tools | Medium | A task is a note, its state a property, the board a view | Board files and plugin-specific syntax |
| PARA | Light | Sorting work by whether it ends, as a `kind` and a status | The four top-level folders |
| Johnny.Decimal, Dewey | Light | Stable addresses and a shallow tree | The numbers, and classification by subject |
| Warp, Dagu | Light | A workflow as a small declaration | A scheduler or runner |
| OpenClaw dreaming | Thin | Recurring signals proposed for promotion, with a readable trail | Scoring, thresholds, automatic promotion; needs its own design |

### Fit

- **A person in an editor:** good, not perfect. Plain folder names, readable files, Home and maps.
  The sidebar is long, boards need Obsidian, and maps rot unless curated.
- **Agents through a CLI or MCP:** the best fit. Filing is a lookup, the type file states the
  contract, a wrong guess is usually one word.
- **Search without an index:** works through folders, filenames and descriptions. An index adds
  recall for fuzzy questions.
- **As a graph with shell tools only:** yes. A link is the target's filename, and `catalog.jsonl`
  holds the whole graph. No semantic matching; skill and agent packages break the filename rule.

### Unproven

Draft 3 has had no adversarial review and no real data. Map upkeep and a short type list depend on
habit. The promotion loop is one sentence.
