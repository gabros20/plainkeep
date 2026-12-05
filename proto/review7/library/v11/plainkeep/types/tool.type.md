---
type: type
name: tool
folder: Tools
template: "[[templates/Tool template]]"
name_format: "{title}"
ids: on-reference
statuses: [evaluating, using, dropped]
properties: ["checked: date", "volatility: enum(stable, slow, medium, fast, live)", "website: url", "projects: links(project)"]
uses: [knowledge]
library: "tool@2"
---
## Meaning

Software or a service you use, evaluate or dropped, and what you know about it.

## Not this

- **source**: a page or review about the tool
- **agent**: an AI agent definition you run
