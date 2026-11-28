---
type: type
id: pk_7e54198f32775b81693f
name: project
collection: projects
path: "{slug}"
statuses: [idea, active, paused, done, dropped]
kinds: [project, area, goal]
required: [title]
properties: ["client: link(organization)", "owner: link(person)", "people: links(person)", "due: date", "target: text @goal", "period: text @goal"]
append_only: [Log]
---
# project

## Meaning

An outcome you commit to (`project`), a responsibility you keep (`area`, never done), or a measurable target for a period (`goal`).

## Not this

- **task**: one step
- **organization**: who the work is for

## Template

```markdown
## Outcome

## Log
```
