---
type: type
name: source
folder: Sources
template: "[[templates/Source template]]"
name_format: "{title}"
ids: on-reference
statuses: [queued, reading, read, dropped]
kinds: [bookmark, article, post, paper, book, image, video, podcast, course, pdf, product, recording, email, chat]
required: [kind, captured]
properties: ["origin: url", "captured: date", "published: date", "creators: list", "file: file", "rating: number", "projects: links(project)", "price: number @product", "isbn: text @book", "doi: text @paper", "publisher: text @article,paper,book", "citekey: text @article,paper,book,post,video,podcast"]
append_only: [Highlights]
uses: [knowledge, media]
library: "source@2"
---
## Meaning

Something made by someone else, kept as it was or tracked while you read it. Choose the most specific kind; correcting it later is an edit.

## Not this

- **capture**: your own quick thought
- **manuscript**: writing of your own
- **tool**: software you use (a page about it is a source of kind product)
