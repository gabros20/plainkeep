---
type: type
name: organization
folder: Organizations
template: "[[templates/Organization template]]"
name_format: "{title}"
ids: on-reference
kinds: [company, institution, nonprofit, community, government]
properties: ["relationship: list", "website: url", "projects: links(project)"]
append_only: [Log]
uses: [knowledge]
library: "organization@2"
---
## Meaning

A company, institution, nonprofit, community or public body. A client, vendor or employer is a relationship, never a type or a folder.

## Not this

- **person**: one person
- **project**: work you do for it
