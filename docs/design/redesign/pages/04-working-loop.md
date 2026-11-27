---
doc: page-04
title: "Page 04 · The working loop"
kind: proposal
status: current
date: 2026-11-25
page: https://claude.ai/artifact/288MvgXdYJR4Y2St5C7YwR
---
# Page 04 · The working loop

**Status:** current · **Date:** 25 Nov 2026

**See also:** [this page as a page](https://claude.ai/artifact/288MvgXdYJR4Y2St5C7YwR) · [Page 03 · Everything is a record](https://claude.ai/artifact/9wk8YxxyVdmNzUGp3rXnoP)

Clean-slate, with a working prototype: `proto/pk2/` (`pk2.py`, `types/`, `test_pk2.py`, `build_pilot.py`).

Pages 01 to 03 designed the layout. This page designs the operations that keep the layout true:
how material comes in, how it becomes atomic notes, how notes get updated instead of duplicated,
how stale facts are caught, and what runs on a schedule. Every rule below exists in the prototype
and has a test.

## 1. What the reference systems actually do

The earlier drafts borrowed folder names. The mechanisms are what matter.

| System | Mechanism | Taken into pk2 |
|---|---|---|
| Karpathy LLM wiki | Ingest touches 10-15 pages; answers are filed back; lint finds contradictions, stale claims, orphans, missing concepts; `index.md` read first; `log.md` with a greppable prefix | Context packet before writing; journal op lines `- HH:MM op \| [[target]]`; lint and review cover the same failure list |
| nashsu/llm_wiki | Two-step ingest (analyse, then generate); SHA-256 skip of unchanged sources; relevance = direct link, shared source, common neighbours; async review queue with a closed action set | `context` is the analysis step; source hashes; graph-expanded lookup; review queue; closed op set |
| nvk/llm-wiki | Raw immutable, compiled articles; per-directory indexes; `refresh --due`; thesis research; confidence per article | Immutable sources; per-record re-check windows; `confirm` op |
| OpenClaw dreaming | Light/REM/deep phases; promotion gated by score, recall count and query diversity; machine sessions excluded; the model returns operation decisions, not prose; prior entries preserved; source refs per entry; a diary | Review ranks recurring phrases by frequency and diversity; operation-log lines are excluded from mining; plans are typed ops; evidence is append-only; journal is the diary |
| OKF | `type` required; `sources`, `generated`, `verified`, `stale_after` | `type` required; evidence lines are per-claim sources; `checked` + `volatility` replace `stale_after` |
| OpenKnowledge | Draft versus canonical with an explicit promotion step | Notes start `active` with `author: agent`; supersession is explicit |
| Zettelkasten, evergreen, LYT | One idea per note, title as claim, dense links, maps of content | The note contract; word limit; maps as navigation; orphan check |
| Warp, Dagu | A workflow is a small declaration with params and a schedule | Workflow records with `schedule` and `steps` |

## 2. Collections (changes from draft 3)

- **`reports/` is split from `notes/`.** The pilot showed 48 of 80 "notes" were over 1,500 words.
  A report is a long document kept whole (research, analysis, runbook, saved answer). A note is
  one idea, at most 400 words. The split is by form, which is close to a fact.
- **The journal type is `entry`**, in `journal/`. A type and a collection map both named `journal`
  made `[[journal]]` ambiguous; lint now refuses any record named after a type or collection.
- **Maps have three kinds**: `home` (Home.md), `collection` (one per collection, embeds a Bases
  view), `topic` (curated, links in sentences).

Collections: `inbox`, `journal`, `notes`, `reports`, `maps`, `sources`, `tasks`, `projects`,
`people`, `companies`, `tools`, `skills`, `workflows`, plus `types/`. Others appear when needed.

## 3. The atomic note

```markdown
---
id: pk-a650db8fde
type: note
kind: fact                 # concept | fact | trend | howto | question
title: "128 GB unified-memory boxes buy capacity, not speed"
status: active             # draft | active | contested | superseded
volatility: fast           # stable | slow 365d | medium 180d | fast 90d | live 30d
checked: 2026-11-25        # last examination
author: agent
---
# 128 GB unified-memory boxes buy capacity, not speed

DGX Spark and AMD Strix Halo both offer 128 GB at roughly 256-273 GB/s. ...   <- current, rewritten

## Evidence                                                                    <- append-only
- 2026-11-25 · [[self-host-open-models-...#3. Hardware that can host]] · Spark $4,699, 273 GB/s
- 2026-11-25 · [[local-llm-clustering-...#3. NVIDIA: 2× Spark ...]] · two Sparks: 405B by capacity

## Related
- This is [[memory-bandwidth-sets-local-token-speed-...]] applied to today's hardware.
```

- **Current text** is the latest understanding, rewritten in place.
- **Evidence** is append-only, dated, and every line cites an existing record and heading.
  Facts accumulate re-checks; trends accumulate dated observations. History survives rewrites.
- **Freshness** is `checked` plus `volatility`. A due date is computed, never stored. SEO tactics
  are `fast`; a definition is `stable`; a model ranking is `live`.
- **Changing an idea**: if the claim still holds but details moved, `extend` with a new current text
  and an evidence line (a rewrite without evidence is refused). If the claim is no longer true,
  create the new claim and `supersede` the old one; maps that link the old note are flagged.

## 4. The loop

```
capture / ingest  →  context  →  plan (model)  →  apply (gates)  →  journal line
                                                        ↓
                    schedule → catalog · lint · review → queue → next agent session
```

| Step | Command | What it guarantees |
|---|---|---|
| Capture | `pk2 capture "..."` | Raw text in `inbox/`, untyped |
| Ingest | `pk2 ingest FILE --kind article` | Source stored once; body hash checked by lint forever |
| Look up | `pk2 context SLUG` | Sections of the record, each with the existing notes whose headline shares at least two words, plus notes already citing it |
| Propose | the model writes `{"ops": [...]}` | Only the closed set: create, extend, confirm, supersede, link, map_add, set, file_capture |
| Apply | `pk2 apply plan.json` | All or nothing; the path is computed; every gate below |
| Check | `pk2 lint` | Errors: broken links, reserved names, bad status or kind, changed sources. Warnings: not atomic, no evidence, orphan, due, map links a superseded note |
| Rank | `pk2 review` | Re-check, fix-map, add-to-map, distill, triage, recurring themes; at most four of each |
| Schedule | `pk2 run --due` | Workflows run read steps; `agent:` steps go to `.pk/queue.jsonl` |

### The gates on `create`, and the failure each one came from

| Gate | Came from |
|---|---|
| A note needs at least one evidence line citing an existing record and heading | Notes with no source become unverifiable claims |
| A note's current text is at most 400 words | Pilot: 60 percent of "notes" were over 1,500 words |
| Existing notes whose headline shares two or more words with the new title must be listed in `considered` | The agent must show it looked before writing |
| A title too close to an existing note's title is refused unless `why_new` is given | Pilot: a restated title passed once its original was listed as considered |
| A reserved slug (a type or collection name) is refused | Draft 3's `journal` collision |
| A map or link line must contain the target link in a sentence | Links should say why |

## 5. Review is the dreaming loop

Signals, each ranked, at most four per kind:

- **re-check**: notes and living reports past their window; notes rank above documents.
- **fix-map**: a map still links a superseded note.
- **add-to-map**: a note no map links to, with the best-matching topic map suggested.
- **distill**: a report over 800 words that no note cites, weighted by inbound links.
- **triage**: captures older than three days.
- **theme**: two-word phrases recurring in at least three journal days, captures or report headings,
  not covered by any note or map title. Operation-log lines and automated lines are excluded,
  phrases found in more than a quarter of all records are treated as boilerplate, and phrases from
  the same records are merged into one theme. If a report already covers the theme, the item says
  "distill notes from it" and names the report.

Promotion is never automatic. The review produces work; an agent session or a person does it
through `apply`.

## 6. Scheduling

A workflow is a record in `workflows/`:

```yaml
type: workflow
title: Nightly upkeep
schedule: "daily 03:00"            # hourly | daily HH:MM | weekly <day> HH:MM
steps: [catalog, lint, review, "agent: triage the inbox and work the top review items"]
```

`pk2 run --due` is the only thing a system scheduler calls (cron or launchd, every 15 minutes).
Read steps run; any other command is refused; `agent:` steps are appended to `.pk/queue.jsonl`,
and the next agent session starts with `pk2 queue`. Machine state (catalog, queue, last runs) is in
`.pk/`, untracked, rebuildable.

## 7. Test evidence

- **26 behavioural tests** (`python3 -m unittest test_pk2`), each named after the claim it checks.
- **Pilot on the real vault** (254 files, built read-only by `build_pilot.py`): 21 errors and 88
  warnings, all real (links to dropped files, test-fixture shadows without dates, 64 reports
  without a description, 12 relative links).
- **Two real reports compiled end to end**: 5 new notes, 1 topic map, 2 extends, 2 links. The second
  report extended existing notes instead of duplicating them.
- **Clock moved forward**: a `live` note came due after 30 days, `confirm` cleared it, a `fast` note
  came due after 90, a superseded fact flagged its map.
- **Flaws found by testing and fixed**: the journal name collision; links inside code spans counted
  as links; escaped table pipes broke links; automated journal lines dominated theme mining;
  one theme appeared as five bigrams; body-text matching demanded unrelated notes be considered;
  a restated title slipped past the duplicate check; research snapshots flooded the re-check queue;
  queued agent steps were printed and lost.
- **Two other models, same contract** (Haiku and Sonnet, separate copies, same real report): both
  extended the same existing note and wrote two of the same ideas almost word for word; they
  differed on fact versus trend for one idea and named their new map differently. Their reports
  found five usability flaws, now fixed: map creation from a note's maps entry, same-plan notes
  counted as must-consider, unpredictable truncated slugs (titles now work as references), lint
  limited to touched records, and unclear op numbering, undocumented evidence shape, missing help.

## 8. Still open

- The duplicate gate is lexical. Two titles that state the same idea in different words pass it.
  Semantic matching needs the embedding index, which is optional by design.
- Theme mining on bigrams finds topics, not ideas. It surfaces "company research" and "mac mini",
  which are real but broad.
- Review ranks by lateness, so a fast fact six days late sits behind medium notes 58 days late.
  `lint` lists all of them.
- Obsidian does not resolve `[[skill-name]]` to `skills/skill-name/SKILL.md`; pk2 does.
- Two agents filing in parallel can each create a map for one topic under different names.
- Scale is untested past 290 records; every command rebuilds the index in memory.
