---
type: type
id: pk_dde1e7c3f5f41b3d4760
name: note
collection: notes
path: "{slug}"
statuses: [draft, active, contested, superseded]
kinds: [concept, fact, trend, howto, question]
required: [title]
properties: ["checked: date", "volatility: enum(stable, slow, medium, fast, live)", "superseded_by: link(any)", "projects: links(project)"]
append_only: [Evidence, Reviews]
max_words: 250
---
# note

## Meaning

One idea, titled as a sentence, short enough to stay current (max_words).

## Not this

- **doc**: anything longer, or with several sections a reader navigates
- **capture**: a thought not yet worked out
- **source**: what someone else wrote

## Template

```markdown
Current text.

## Evidence

## Related

## Reviews
```
