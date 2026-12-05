---
type: type
name: entry
folder: Journal
template: "[[templates/Entry template]]"
name_format: "{period}"
ids: on-reference
kinds: [day, week, month, quarter, year]
required: [kind]
append_only: [Log]
uses: [journal]
library: "entry@2"
---
## Meaning

A journal entry for one period: a day, an ISO week, a month, a quarter or a year. Its name is the period (`2026-11-29`, `2026-W48`), which is also its date: the template sets no `created`, because Daily notes fills `{{date}}` with today even when it makes another day's note. The day entry is Obsidian's daily note: the journal convention reads the Daily notes folder, format and template.

## Not this

- **meeting**: one conversation
- **note**: a review written for others
