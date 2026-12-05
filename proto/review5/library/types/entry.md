---
type: type
id: pk_192d9722ffa6a9e6bdb9
status: active
name: entry
collection: journal
path: "{created:yyyy}/{slug}"
slug: "{period}"
kinds: [day, week, month, quarter, year]
required: [kind]
append_only: [Log]
uses: [action]
library: "entry@1"
---
# entry

## Meaning

A journal entry for one period: a day, an ISO week, a month, a quarter or a year. Its name is the period and its `created` is the period's first day.

## Not this

- **meeting**: one conversation
- **note**: a review written for others

## Template

```markdown
## Log
```
