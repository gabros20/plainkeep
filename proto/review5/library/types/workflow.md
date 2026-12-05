---
type: type
id: pk_1ab1e3c6be0fff6c35f4
status: active
name: workflow
collection: workflows
path: "{slug}"
statuses: [active, paused]
required: [title]
properties: ["schedule: text", "steps: list"]
uses: [action]
library: "workflow@1"
---
# workflow

## Meaning

A scheduled sequence of steps the engine runs.

## Not this

- **task**: one thing a person does
- **prompt**: a text an agent is given

## Template

```markdown
## Steps
```
