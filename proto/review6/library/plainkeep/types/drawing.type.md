---
type: type
name: drawing
folder: Drawings
template: "[[templates/Drawing template]]"
name_format: "{title}"
ids: on-reference
kinds: [excalidraw, tldraw]
properties: ["projects: links(project)"]
suffixes: [excalidraw]
uses: [media]
library: "drawing@2"
---
## Meaning

A drawing kept by the Excalidraw or tldraw plugin; links on it count as links of the record. The plugin names and places its own files (Excalidraw: `Excalidraw/Drawing <date>.excalidraw.md`); the folder here is only where plainkeep creates one.

## Not this

- **canvas**: a board of cards and links (JSON Canvas)
