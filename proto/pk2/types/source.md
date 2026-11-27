---
type: type
name: source
collection: sources
path: "{kind}/{slug}"
statuses: []
kinds: [article, bookmark, file, transcript, clip, extract]
required: [title, kind, captured, sha256]
properties: [origin, captured, sha256, tags, projects]
---
A source is something someone else made, captured as text. It is never edited after capture; the
sha256 of its body is checked by lint. Notes and reports cite sources.

## Template
# {title}

{current}
