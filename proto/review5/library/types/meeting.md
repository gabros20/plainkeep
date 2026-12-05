---
type: type
id: pk_475818a8b17049cc8277
status: active
name: meeting
collection: meetings
path: "{created:yyyy}/{slug}"
slug: "{start:date}-{title}"
statuses: [scheduled, held, cancelled]
required: [title, start]
properties: ["start: datetime", "people: links(person)", "organizations: links(organization)", "projects: links(project)", "file: file"]
uses: [action]
library: "meeting@1"
---
# meeting

## Meaning

A conversation that is planned or happened, often with its recording as a twin.

## Not this

- **entry**: your day
- **decision**: a choice the meeting made (link it from ## Decisions)

## Template

```markdown
## Agenda

## Notes

## Decisions

## Actions
```
