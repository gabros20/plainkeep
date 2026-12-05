---
type: type
name: chapter
folder: Writing
template: "[[templates/Chapter template]]"
name_format: "{title}"
ids: on-reference
statuses: [drafting, revising, final]
kinds: [chapter, scene, appendix, front, back]
required: [manuscript]
properties: ["manuscript: link(manuscript)", "order: number"]
uses: [action]
library: "chapter@2"
---
## Meaning

A part of a manuscript, in reading order. It names its manuscript in `manuscript`; it shares the manuscript's folder by default.

## Not this

- **manuscript**: the whole work
