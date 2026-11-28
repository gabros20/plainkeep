---
type: type
id: pk_a3c3a49b542c890be127
name: person
collection: people
path: "{slug}"
required: [title]
properties: ["organizations: links(organization)", "role: text", "relationship: list", "email: text", "website: url"]
append_only: [Log]
---
# person

## Meaning

A person you know, work with or read.

## Not this

- **organization**: a group of people
- **member**: a device that replicates the vault (built in)

## Template

```markdown
## Context

## Log
```
