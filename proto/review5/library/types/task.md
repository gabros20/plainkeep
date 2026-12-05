---
type: type
id: pk_750e2c1a5252ffc2b66c
status: active
name: task
collection: tasks
path: "{created:yyyy}/{slug}"
statuses: [inbox, active, waiting, done, dropped]
required: [title]
properties: ["projects: links(project)", "parent: link(task)", "due: date", "priority: enum(low, normal, high)", "repeat: text", "owner: link(person)"]
append_only: [Log]
uses: [action]
library: "task@1"
---
# task

## Meaning

One thing to do.

## Not this

- **project**: an outcome made of tasks
- **capture**: something not yet decided to do

## Template

```markdown
## Log
```
