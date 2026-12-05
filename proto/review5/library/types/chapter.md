---
type: type
id: pk_d7ebe5f4afe1ae6bba5e
status: active
name: chapter
collection: chapters
path: "{slug}"
statuses: [drafting, revising, final]
kinds: [chapter, scene, appendix, front, back]
required: [title]
properties: ["order: number"]
uses: [action]
library: "chapter@1"
---
# chapter

## Meaning

A part of a manuscript, in reading order. Only ever inside a manuscript's folder.

## Not this

- **manuscript**: the whole work

## Template

```markdown
Text.
```
