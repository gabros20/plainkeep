---
type: type
name: dataset
folder: Datasets
template: "[[templates/Dataset template]]"
name_format: "{title}"
ids: on-reference
properties: ["file: file", "origin: url", "projects: links(project)"]
uses: [media]
library: "dataset@2"
---
## Meaning

A working table or database (.csv, .sqlite) kept as a twin; it changes, so it has no seal.

## Not this

- **canvas**: a board whose twin holds links
- **source**: data captured as it was, sealed
