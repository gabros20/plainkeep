---
doc: page-43
title: "Page 43 · One vault, one app, many screens: decisions and plan"
kind: decision
status: staged
date: 2026-12-18
page: 43
---
# Page 43 · One vault, one app, many screens: decisions and plan

**Status:** staged. The decisions are made but not yet tested or folded into a spec or engine revision. The 0.19 cut is unchanged · **Date:** 18 Dec 2026

**See also:** [Page 42, turn 10 · the dialogue](42-advisor-review-streams.md#turn-10--context-personal-software-fatigue) · [Page 41 · the 0.19 charter and start plan](41-advisor-review.md) · [Page 39 · decisions R158–R242](39-review-response.md) · [Products](../products/README.md) · [Module SDK 1](../engine/module-sdk-1.md) · [Application API 1](../engine/application-api-1.md) · [PKF 0.18 Query §7](../spec/pkf-0.18-query.md)

This page turns Page 42 turn 10 into decisions R243–R255 and an updated plan. The dialogue went like this:
1. A viral post about personal-software fatigue (Brett, @BrettFromDJ, 16 Dec 2026) led the owner to state the product thesis.
2. Claude challenged it.
3. Astra (`gpt-6.3-astra`, xhigh, session `01a26c8b`) answered with proposals PS01–PS08 and three open questions.
4. The owner decided the questions: the first audience on 18 Dec, after being asked; shareable screens and an open-source Workspace by adopting the shared recommendation of Astra and Claude.

The owner's request, verbatim:

```text
yeah update the plan so it carries the new desisitions and direction.
```

On the first audience, where Astra said people who never write code and Claude said builders tired of building, the owner chose: **"Both, from day one."**

## The direction

> **One vault. One app. Make it yours.**
>
> Keep your notes, collections, projects and personal tools together. Change how they work without rebuilding the software underneath. Run locally, sync when you want, and take your information with you.

**Plainkeep is personal software.** People own three things:
- their data;
- their solutions;
- their deployment.

**One vault, one app, many screens:**
- **One vault:** one coherent, portable vault, as files or as a database plus assets.
- **One app:** the main app, Plainkeep Workspace.
- **Many screens:** composed from one design system and one component system, on a provided node, with an optional hosted service and sync.
- **A new need becomes a new screen, not a new app.**

**Success test:** *someone wants a new personal tool on Saturday, has it working on Saturday, and has nothing new to administer on Monday.*

**What this changes.** It changes the product built on the architecture, not the architecture itself. PKF, Core and the 0.19 proof charter stand as converged in Page 41.

## Decisions

| # | Decision | Source |
|---|---|---|
| R243 | **Product thesis adopted.** "One vault, one app, many screens": personal software in which the owner owns their data, solutions and deployment. The tagline above is the working public line. | Owner (Page 42 turn 10); Astra §4 |
| R244 | **Workspace is the primary consumer product.** It is the default way people experience Plainkeep, no longer one app among several. Independent applications stay first-class: specialist editors, native integrations and different trust environments still justify them. P09 stays an independent-application proof, so outsiders never get a weaker API than our own shell. | PS01; Astra §2, §6 |
| R245 | **Four levels of personalisation:** use a supplied screen; customise its filters, fields, layout and actions; compose a new screen from existing components and information; develop a component, module or app, with or without an agent. Levels 1–3 need no programming, no deployment and no AI subscription. | Astra §2 |
| R246 | **The first audience is both, from day one.** Levels 1–3 are designed and tested with people who never write code. Level 4 is designed and tested with builders, including those tired of maintaining their own tools. The first Workspace release is judged by both groups, and neither level may depend on the other being finished first. Developers remain first-class for Core and the Kit. | **Owner, 18 Dec** (Astra: people who never write code; Claude: tired builders) |
| R247 | **A screen is a first-class primitive in Workspace and its SDK, not in the PKF data model.** Responsibilities: a record is what the owner knows about or manages; an asset is original media; a stream is what happened; a view is a saved selection and presentation; a **screen** is an interactive workspace composed from views, components and actions; a rule is behaviour that continues while the screen is closed. A screen descriptor is prototyped with these members: identity, requirements, content, layout, actions, authority, state, dependencies, compatibility. It reuses the existing package and permission machinery, and a screen never gains authority through a button or an inherited login (Page 41 turn 6 F4). | PS02; Astra §2 |
| R248 | **Authored layout is portable information; presentation preference is not.** An arranged moodboard (positions, connections, annotations) is original work. It is stored as portable state under Module SDK §7 and survives removing the screen and exporting the vault. A gallery's zoom level is disposable. Query §7.4's presentation hints alone cannot carry authored work. | Astra §2 |
| R249 | **A shared design and component system is a named deliverable.** It starts small: navigation, tabs, search, commands, record pickers; tables, lists, cards, galleries, property inspectors; forms and one shared Markdown editor; dashboard layouts and basic charts; loading, empty, offline, conflict, permission and recovery states; accessibility, keyboard navigation and design tokens. Components are built for real screens and promoted when patterns repeat. There is no universal UI language; a great editor, canvas or 3D viewer can stay specialised inside a consistent host. | PS03; Astra §2 |
| R250 | **Personalise without forking.** Supplied screens are versioned bases. Personal changes are recorded separately as overrides on stable component identifiers. An upgrade previews any incompatible overrides and keeps the last working version. Full forks stay available for deeper changes. | PS04; Astra §3 |
| R251 | **Declarative personal screens are shareable as editable packages from the start.** Sharing includes explicit dependency and permission review. A public marketplace waits. | **Owner, 18 Dec** (Astra and Claude: yes) |
| R252 | **The official Workspace app is open source.** "Own your solutions" is credible only when the default experience can be inspected, maintained and forked. | **Owner, 18 Dec** (Astra and Claude: yes) |
| R253 | **Ownership is promised only as far as tests prove it.** Own your data: complete independent recovery (G1–G3). Own your solutions: export saved views, authored layouts, rules, configuration and module sources or reproducible packages. A customised Workspace must restore on a clean machine without the hosted account; portable configuration stays readable when a renderer is missing; credentials are re-established separately; missing components and external dependencies are reported. Own your deployment: run independently and replace hosted services. Hosted levels disclose the operator's access (R161) and outstanding ingress custody (Page 42). A proprietary model or API is never called portable. | PS05; Astra §4 |
| R254 | **Activity, dependency and cost visibility.** A shared screen shows every background job, provider, storage use, recent failure and attributable cost. Removing a screen reports which automations continue, which are shared and which can be stopped. | PS06; Astra §5 |
| R255 | **Open-source maintenance model.** One distribution mechanism for screens, components, workflows and processors (Module SDK §8). Every maintained package has a named maintainer, support status, compatibility range and abandonment procedure. Upgrades are locked, previewed and can roll back, and grant changes are explicit. The previous package generation is tested against every host release. Contributions follow: issue or reproducer → fixture → implementation → compatibility evidence → review → release. Agent-authored changes meet the same bar in isolated CI, without release credentials, and privileged changes need an accountable human's approval. Packages are declarative by default and sandboxed when necessary; trusted native code is the exception. Distribution separates first-party, independently reviewed and unreviewed packages, and a signature proves provenance, not quality. The kernel grows only for an operation with two independent consumers (Application API 1 §6.3). | Astra §3 |

## The plan, updated

| Stage | Deliverable | What changed |
|---|---|---|
| **0.19 (now)** | Charter P01–P09 and gates G1–G3, as converged in Page 41. Step 0 spec fixes, then the `pkf-read` Kit slice (16 hand-reviewed cases, Rust + isolated TS reader). | Unchanged |
| **Immediately after 0.19** | A thin Workspace host (open source, R252), the first shared components (R249), a prototype screen descriptor (R247), and **Q9a** run on the P09 task-board brief. | New. The Workspace host was previously Q9-only. |
| **In parallel** | Q8 stream qualification; the independent gallery and Pronto application experiments. | Unchanged |
| **First complete product** | The private price monitor (Page 42 Q13a), **delivered as a Workspace screen backed by the node**. It exercises an editable record, a stream, evidence assets, scheduling, a rule, an alert, a dashboard and the activity-and-costs screen (R254). | Now a Workspace screen (PS07) |
| **Next** | Gallery, editable moodboard (R248), notes and dashboard composition; **Q9b**; personalisation without forks (R250); sharing declarative screens (R251); restoring personal solutions (R253). | New order |
| **Later** | Mobile, broader ingestion, collaboration, hosted operation and public ingress, each behind its existing evidence gate. | Unchanged |

**Every stage serves both audiences (R246).** Each Workspace milestone ships its level 1–3 path for people who never write code and its level 4 path for builders together.

## Qualification changes

| Test | Question | Status |
|---|---|---|
| P09 (0.19) | Can an agent build an independent application through the published interfaces? | Unchanged |
| **Q9a** | Can a person produce the same useful task board inside Workspace without building an application? | **New** |
| **Q9b** | Can several screens coexist, update, upgrade and disappear without losing information or leaking privilege? This is the former Q9, the Workspace host (Page 41). | Renamed; scope as in Page 41 |
| Q13a | Can an always-running service and a screen together deliver real daily value? | Now delivered inside Workspace |

**Q9a is a matched experiment (PS08).** It uses the same two local schemas, external edits, permissions and correctness requirements as P09, and builds one generated application and one Workspace screen side by side. It then adds a second screen, changes a requirement, upgrades the host and removes the first screen.

- **Recorded for each side:** creation time, corrections, tokens, infrastructure, maintenance interventions and failures.
- **Pass condition for the supplied declarative screen:** zero new deployments, databases, domains, infrastructure credentials and mandatory model calls. Every safety criterion still holds.
- **Afterwards:** a 30-day test with people who have built small personal apps, covering what they replace and whether they still use it.
- **Headline metric:** the ongoing cost of adding and keeping one more useful personal tool.

## What does not change

- **The PKF format, Core r18 and the 0.19 cut.** This post is evidence for a product experiment, not grounds to reopen the architecture (Astra §5).
- **Astra's turn-6 rule still holds.** A new architecture round needs evidence: a failed fixture, implementations that disagree, a measurement, or an app that cannot work through the public surface.

## What Claude checked before recording

The sections Astra cites exist and say what it relies on:
- Query §7, saved views, including §7.4 Presentation hints;
- Module SDK §2.2 (the twelve kinds, including declarative `schema-pack` views), §5.3 (the WIT worlds for sandboxed modules), §7 (state classes) and §8 (distribution, locks and registries);
- Application API §6.3 (the upstream path) and §7.2 (Core API rules).

The descriptor members and the component list are Astra's proposal, staged until Q9a runs them.

## Pages

[Design Map](../README.md) · previous: [Page 42 · logs, streams and the personal data node](42-advisor-review-streams.md) · next: none yet · current format: [Page 40 · Format 0.18](https://claude.ai/artifact/T7ngDpgLcHBMnVHsiLzEu3)
