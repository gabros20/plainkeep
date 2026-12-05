---
type: type
id: pk_09f6a903b57aeab9a6b7
status: active
name: capture
collection: captures
path: "{created:yyyy}/{slug}"
statuses: [inbox, processed]
kinds: [text, voice, screenshot]
required: [title]
properties: ["file: file", "projects: links(project)"]
uses: [knowledge]
library: "capture@1"
---
# capture

## Meaning

Something caught quickly, to be processed later: a thought, a voice memo, a screenshot. Processing it retypes it (into a note, a task, a source) or marks it processed.

## Not this

- **note**: the worked-out idea it may become
- **task**: something to do
- **source**: something someone else made

## Template

```markdown
Text.
```
