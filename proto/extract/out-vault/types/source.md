---
type: type
id: pk_60e81b2eabe6
name: source
collection: sources
path: "{kind}/{created:yyyy}/{slug}"
statuses: []
kinds: [bookmark, article, post, image, video, pdf, product, recording]
required: [title, kind, captured]
properties: ["origin: url", "captured: date", "sha256: text", "file: file", "file_sha256: text", "media_type: text", "bytes: number", "thumbnail: file", "width: number", "height: number", "colors: list", "duration: number", "pages: number @pdf", "site: text @article", "platform: text @post", "author_handle: text @post", "posted: date @post", "channel: text @video", "price: number @product", "currency: text @product", "brand: text @product", "projects: links(project)", "extracted_by: text", "extractor_model: text", "extractor_digest: text", "extractor_params: text", "extracted_at: datetime", "text_language: text", "text_confidence: number", "extracted_sha256: text", "speakers: number @recording"]
append_only: [Highlights]
sealed: [Content]
derived: [colors, width, height, bytes, media_type, duration, pages, "## Text in image", "## Summary", "## Text", "## Transcript", extracted_by, extractor_model, extractor_digest, extractor_params, extracted_at, text_language, text_confidence, extracted_sha256]
suffixes: []
---

Something made elsewhere and kept here: a link, article, post, image, video, PDF, product or recording. Its sealed sections (Content, Transcript) never change after capture and `sha256` covers them; a binary original is a twin file whose bytes `file_sha256` covers. Notes and highlights are yours and may change.

## Template
# {title}

{current}
