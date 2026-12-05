---
type: type
id: pk_3e738e5aa31c0063e13f
status: active
name: tool
collection: tools
path: "{slug}"
statuses: [evaluating, using, dropped]
required: [title]
properties: ["checked: date", "volatility: enum(stable, slow, medium, fast, live)", "website: url", "projects: links(project)"]
uses: [knowledge]
library: "tool@1"
---
# tool

## Meaning

Software or a service you use, evaluate or dropped, and what you know about it.

## Not this

- **source**: a page or review about the tool
- **agent**: an AI agent definition you run

## Template

```markdown
## Why

## How we use it
```
