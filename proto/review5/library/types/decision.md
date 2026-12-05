---
type: type
id: pk_6fd703fbd638625a285a
status: active
name: decision
collection: decisions
path: "{slug}"
statuses: [proposed, accepted, rejected, superseded]
required: [title]
properties: ["decided: date", "people: links(person)", "projects: links(project)", "superseded_by: link(any)"]
append_only: [Log]
frozen: ["## Decision"]
frozen_from: accepted
uses: [action]
library: "decision@1"
---
# decision

## Meaning

A choice and its reasons. Once accepted, ## Decision is not rewritten: a change is a new decision that supersedes it.

## Not this

- **note**: something true about the world, or a spec a decision may change

## Template

```markdown
## Context

## Options

## Decision

## Consequences

## Log
```
