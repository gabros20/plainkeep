---
type: type
id: pk_0d3eb67de3da4ac8544c
status: active
name: organization
collection: organizations
path: "{slug}"
kinds: [company, institution, nonprofit, community, government]
required: [title]
properties: ["relationship: list", "website: url", "projects: links(project)"]
append_only: [Log]
uses: [knowledge]
library: "organization@1"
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
