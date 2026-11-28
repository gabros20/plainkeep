---
type: type
id: pk_475818a8b17049cc8277
name: meeting
collection: meetings
path: "{created:yyyy}/{slug}"
statuses: [scheduled, held, cancelled]
required: [title]
properties: ["start: datetime", "people: links(person)", "organizations: links(organization)", "projects: links(project)", "file: file"]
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
