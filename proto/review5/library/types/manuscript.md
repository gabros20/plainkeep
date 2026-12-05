---
type: type
id: pk_84bdcceadd90ba66157f
status: active
name: manuscript
collection: manuscripts
path: "{slug}/MAIN"
statuses: [idea, drafting, revising, final, published]
kinds: [book, paper, article, essay, post, newsletter, talk, proposal, letter]
required: [title]
properties: ["projects: links(project)", "client: link(organization)", "due: date", "published: date", "published_url: url"]
parts: [chapter]
uses: [action]
library: "manuscript@1"
---
# manuscript

## Meaning

Writing of your own for an audience: a book, paper, essay, post, newsletter, talk, proposal or letter. A package: chapters, figures and drafts live in its folder. `published` means released to its audience.

## Not this

- **note**: a page you maintain or keep for reference
- **source**: writing by someone else

## Template

```markdown
## Brief

## Draft
```
