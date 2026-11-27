---
type: type
name: project
collection: projects
path: "{slug}"
statuses: [idea, active, paused, done]
kinds: [project, area]
required: [title, kind, status]
properties: [description, repo, files, client, tags]
---
A project is a commitment. kind `project` ends; kind `area` is ongoing. Its tasks, notes, reports
and meetings point at it with `projects: ["[[slug]]"]`; the project page shows them as views.

## Template
# {title}

{current}
