---
type: type
id: pk_0d3eb67de3da4ac8544c
name: organization
collection: organizations
path: "{slug}"
kinds: [company, institution, nonprofit, community, government]
required: [title]
properties: ["relationship: list", "website: url"]
append_only: [Log]
---
# organization

## Meaning

A company, institution, nonprofit, community or public body. A client, vendor or employer is a relationship, never a type or a folder.

## Not this

- **person**: one person
- **project**: work you do for it

## Template

```markdown
## Context

## Log
```
