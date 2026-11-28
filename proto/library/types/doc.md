---
type: type
id: pk_d6fa13e8f092a1ecb0d8
name: doc
collection: docs
path: "{slug}"
statuses: [draft, active, snapshot, superseded]
kinds: [guide, reference, runbook, spec, policy, research, analysis, answer]
required: [title]
properties: ["checked: date", "volatility: enum(stable, slow, medium, fast, live)", "owner: link(person)", "superseded_by: link(any)", "projects: links(project)"]
append_only: [Reviews]
---
# doc

## Meaning

A document read whole or navigated by its sections: a guide, a spec, a runbook, a report. Maintained while `active`; a `snapshot` is kept as it was.

## Not this

- **note**: a single idea
- **manuscript**: writing you will publish or send to an audience
- **decision**: a choice with its own lifecycle
- **hub**: a page whose content is its links

## Template

```markdown
## Purpose

## Content

## Reviews
```
