---
type: type
id: pk_596a498653d1
name: capture
collection: captures
path: "{created:yyyy}/{slug}"
statuses: [inbox, triaged]
kinds: [text, voice, screenshot]
required: [kind, status]
properties: ["file: file", "file_sha256: text", "media_type: text", "duration: number", "extracted_by: text", "extractor_model: text", "extractor_digest: text", "extractor_params: text", "extracted_at: datetime", "text_language: text", "text_confidence: number", "extracted_sha256: text"]
append_only: []
sealed: []
derived: [duration, media_type, "## Transcript", extracted_by, extractor_model, extractor_digest, extractor_params, extracted_at, text_language, text_confidence, extracted_sha256]
suffixes: []
---

Something you put in quickly, to be triaged into notes, tasks or sources.

## Template
# {title}

{current}
