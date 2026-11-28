---
type: type
id: pk_192d9722ffa6a9e6bdb9
name: entry
collection: journal
path: "{created:yyyy}/{slug}"
kinds: [day, week, month, quarter, year]
required: [kind]
append_only: [Log]
---
# entry

## Meaning

A journal entry for one period. Its slug is the period: 2026-11-27, 2026-W48, 2026-11, 2026-Q4, 2026; its `created` is the period's first day.

## Not this

- **meeting**: one conversation
- **doc**: a review written for others

## Template

```markdown
## Log
```
