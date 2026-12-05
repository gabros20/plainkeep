---
type: type
name: person
folder: People
template: "[[templates/Person template]]"
name_format: "{title}"
ids: on-reference
properties: ["organizations: links(organization)", "role: text", "relationship: list", "email: text", "website: url", "projects: links(project)"]
append_only: [Log]
uses: [knowledge]
library: "person@2"
---
## Meaning

A person you know, work with or read.

## Not this

- **organization**: a group of people
- **member**: a device that replicates the vault (built in)
