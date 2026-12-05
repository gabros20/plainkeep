---
type: type
name: prompt
folder: Agents
template: "[[templates/Prompt template]]"
name_format: "{title}"
ids: on-reference
properties: ["inputs: list"]
uses: []
library: "prompt@2"
---
## Meaning

A reusable text you give a model for one job, with named inputs (a slash command, a .prompt.md).

## Not this

- **instruction**: a rule an agent always follows in a scope
- **skill**: a packaged capability with files
