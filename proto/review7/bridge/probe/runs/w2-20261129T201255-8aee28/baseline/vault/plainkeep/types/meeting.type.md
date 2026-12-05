---
type: type
name: meeting
folder: Meetings
template: "[[templates/Meeting template]]"
name_format: "{date} {title}"
ids: on-reference
statuses: [scheduled, held, cancelled]
required: [start]
properties: ["start: datetime", "people: links(person)", "organizations: links(organization)", "projects: links(project)", "file: file"]
uses: [action]
library: "meeting@2"
---
## Meaning

A conversation that is planned or happened, often with its recording as a twin.

## Not this

- **entry**: your day
- **decision**: a choice the meeting made (link it from ## Decisions)
