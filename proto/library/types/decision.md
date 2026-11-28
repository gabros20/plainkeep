---
type: type
id: pk_6fd703fbd638625a285a
name: decision
collection: decisions
path: "{slug}"
statuses: [proposed, accepted, rejected, superseded]
required: [title]
properties: ["decided: date", "people: links(person)", "projects: links(project)", "superseded_by: link(any)"]
append_only: [Log]
---
# decision

## Meaning

A choice and its reasons. Once accepted, ## Decision is not rewritten: a change is a new decision that supersedes it.

## Not this

- **note**: something true about the world
- **doc**: a document such as a spec that a decision may change

## Template

```markdown
## Context

## Options

## Decision

## Consequences

## Log
```
