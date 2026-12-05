---
type: type
id: pk_05a05ba24a5a16958f6e
status: active
name: agent
collection: agents
path: "{slug}/AGENT"
statuses: [draft, stable]
required: [title]
properties: ["model: text", "tools: list"]
uses: []
library: "agent@1"
---
# agent

## Meaning

An agent definition: its role, model, tools and instructions (a subagent file).

## Not this

- **tool**: software you use
- **skill**: a capability an agent loads

## Template

```markdown
## Role

## How it works
```
