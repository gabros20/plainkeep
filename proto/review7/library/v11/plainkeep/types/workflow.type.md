---
type: type
name: workflow
folder: Agents
template: "[[templates/Workflow template]]"
name_format: "{title}"
ids: required
statuses: [active, paused]
properties: ["schedule: text", "steps: list"]
uses: [action]
library: "workflow@2"
---
## Meaning

A scheduled sequence of steps the engine runs.

## Not this

- **task**: one thing a person does
- **prompt**: a text an agent is given
