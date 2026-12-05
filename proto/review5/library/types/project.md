---
type: type
id: pk_7e54198f32775b81693f
status: active
name: project
collection: projects
path: "{slug}"
statuses: ["idea @project,goal", active, paused, "done @project,goal", "dropped @project,goal", "archived @area"]
kinds: [project, area, goal]
required: [title]
properties: ["projects: links(project)", "client: link(organization)", "owner: link(person)", "people: links(person)", "due: date @project,goal", "target: text @goal", "period: text @goal"]
append_only: [Log]
uses: [action]
library: "project@1"
---
# project

## Meaning

An outcome you commit to (`project`), a responsibility you keep (`area`: health, family, a client; never done), or a measurable target for a period (`goal`). A project names its area, or its parent project, in `projects`.

## Not this

- **task**: one step
- **organization**: who the work is for

## Template

```markdown
## Outcome

## Log
```
