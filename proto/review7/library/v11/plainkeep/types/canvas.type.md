---
type: type
name: canvas
folder: Canvases
template: "[[templates/Canvas template]]"
name_format: "{title}"
ids: on-reference
properties: ["file: file", "projects: links(project)"]
uses: [media]
library: "canvas@2"
---
## Meaning

A JSON Canvas board: the record, with its .canvas file as a twin whose file and text nodes are links.

## Not this

- **drawing**: a freehand drawing
- **dataset**: a working table or database; its twin has no links
