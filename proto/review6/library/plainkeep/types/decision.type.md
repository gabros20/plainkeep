---
type: type
name: decision
folder: Decisions
template: "[[templates/Decision template]]"
name_format: "{title}"
ids: required
statuses: [proposed, accepted, rejected, superseded]
properties: ["decided: date", "people: links(person)", "projects: links(project)", "superseded_by: link(any)"]
append_only: [Log]
frozen: ["## Decision"]
frozen_from: accepted
uses: [action]
library: "decision@2"
---
## Meaning

A choice and its reasons. Once accepted, ## Decision is not rewritten: a change is a new decision that supersedes it.

## Not this

- **note**: something true about the world, or a spec a decision may change
