---
type: type
id: pk_06df5f455636b80af209
name: source
collection: sources
path: "{kind}/{created:yyyy}/{slug}"
kind_fixed: true
statuses: [queued, reading, read, dropped]
kinds: [bookmark, article, post, paper, book, image, video, podcast, course, pdf, product, recording, email, chat]
required: [title, kind, captured]
properties: ["origin: url", "captured: date", "published: date", "creators: list", "file: file", "rating: number", "projects: links(project)", "price: number @product", "isbn: text @book", "doi: text @paper", "publisher: text @article,paper,book", "citekey: text @article,paper,book,post,video,podcast"]
append_only: [Highlights]
---
# source

## Meaning

Something made by someone else, kept as it was or tracked while you read it. Choose the most specific kind: a paper received as PDF is `paper`, a podcast episode is `podcast`.

## Not this

- **capture**: your own quick thought
- **manuscript**: writing of your own
- **tool**: software you use (a product page about it is a source of kind product)

## Template

```markdown
## Content

## Highlights

## Notes
```
