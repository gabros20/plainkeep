---
type: type
name: task
folder: Tasks
template: "[[templates/Task template]]"
name_format: "{title}"
ids: required
statuses: [inbox, active, waiting, done, dropped]
properties: ["projects: links(project)", "parent: link(task)", "due: date", "priority: enum(low, normal, high)", "repeat: text", "owner: link(person)"]
append_only: [Log]
uses: [action]
library: "task@2"
---
## Meaning

One thing to do.

## Not this

- **project**: an outcome made of tasks
- **capture**: something not yet decided to do
