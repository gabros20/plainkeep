---
type: type
id: pk_06df5f455636b80af209
status: active
name: source
collection: sources
path: "{created:yyyy}/{slug}"
statuses: [queued, reading, read, dropped]
kinds: [bookmark, article, post, paper, book, image, video, podcast, course, pdf, product, recording, email, chat]
required: [title, kind, captured]
properties: ["origin: url", "captured: date", "published: date", "creators: list", "file: file", "rating: number", "projects: links(project)", "price: number @product", "isbn: text @book", "doi: text @paper", "publisher: text @article,paper,book", "citekey: text @article,paper,book,post,video,podcast"]
append_only: [Highlights]
uses: [knowledge, media]
library: "source@1"
---
# source

## Meaning

Something made by someone else, kept as it was or tracked while you read it. Choose the most specific kind; correcting it later never moves the file.

## Not this

- **capture**: your own quick thought
- **manuscript**: writing of your own
- **tool**: software you use (a page about it is a source of kind product)

## Template

```markdown
## Content

## Highlights

## Notes
```
