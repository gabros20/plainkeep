---
type: type
id: pk_96ca3907e13786be6f78
status: active
name: canvas
collection: canvases
path: "{slug}"
required: [title]
properties: ["file: file", "projects: links(project)"]
uses: [media]
library: "canvas@1"
---
# canvas

## Meaning

A JSON Canvas board: the record, with its .canvas file as a twin whose file and text nodes are links.

## Not this

- **drawing**: a freehand drawing
- **dataset**: a working table or database; its twin has no links

## Template

```markdown
## Notes
```
