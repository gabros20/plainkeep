---
type: type
name: task
collection: tasks
path: "{yyyy}/{slug}"
statuses: [inbox, active, waiting, done, dropped]
kinds: []
required: [title, status]
properties: [projects, priority, due, repeat, tags]
---
A task is one thing to do, tracked from capture to done or dropped. Link it to a project with
`projects` when it serves one; leave it empty when it does not. The folder is the year it was
created and never changes; state is the `status` property.

## Template
# {title}

{current}

## Log
