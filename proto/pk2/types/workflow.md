---
type: type
name: workflow
collection: workflows
path: "{slug}"
statuses: [active, paused]
kinds: []
required: [title, schedule, steps]
properties: [schedule, steps, description]
---
A declared sequence of steps. `schedule` is `hourly`, `daily HH:MM` or `weekly <day> HH:MM`.
Each step is a pk2 read command (catalog, lint, review) or `agent: <what to do>`, which is queued
for the next agent session and never run unattended.

## Template
# {title}

{current}
