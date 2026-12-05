---
type: type
name: capture
folder: Captures
template: "[[templates/Capture template]]"
name_format: "{title}"
ids: on-reference
statuses: [inbox, processed]
kinds: [text, voice, screenshot]
properties: ["file: file", "projects: links(project)"]
uses: [knowledge]
library: "capture@2"
---
## Meaning

Something caught quickly, to be processed later: a thought, a voice memo, a screenshot. Processing it retypes it (into a note, a task, a source) or marks it processed; nothing moves.

## Not this

- **note**: the worked-out idea it may become
- **task**: something to do
- **source**: something someone else made
