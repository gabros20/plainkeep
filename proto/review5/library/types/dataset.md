---
type: type
id: pk_4b508ee882d9dec6a458
status: active
name: dataset
collection: datasets
path: "{slug}"
required: [title]
properties: ["file: file", "origin: url", "projects: links(project)"]
uses: [media]
library: "dataset@1"
---
# dataset

## Meaning

A working table or database (.csv, .sqlite) kept as a twin; it changes, so it has no seal.

## Not this

- **canvas**: a board whose twin holds links
- **source**: data captured as it was, sealed

## Template

```markdown
## Schema

## Notes
```
