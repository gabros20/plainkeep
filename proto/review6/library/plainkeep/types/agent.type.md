---
type: type
name: agent
folder: Agents
template: "[[templates/Agent template]]"
name_format: "{title}"
ids: on-reference
statuses: [draft, stable]
properties: ["model: text", "tools: list"]
uses: []
library: "agent@2"
---
## Meaning

An agent definition: its role, model, tools and instructions (a subagent file).

## Not this

- **tool**: software you use
- **skill**: a capability an agent loads
