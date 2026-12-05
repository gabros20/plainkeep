---
type: type
name: skill
folder: Agents
template: "[[templates/Skill template]]"
name_format: "{title}"
ids: on-reference
statuses: [draft, stable]
uses: []
library: "skill@2"
---
## Meaning

A capability an agent loads on demand (Agent Skills). The note is the SKILL.md text; exporting it as a `<name>/SKILL.md` folder with scripts is module `interop`.

## Not this

- **prompt**: one text for one job
- **agent**: who does the work
