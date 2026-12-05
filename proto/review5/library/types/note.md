---
type: type
id: pk_dde1e7c3f5f41b3d4760
status: active
name: note
collection: notes
path: "{slug}"
statuses: [draft, active, snapshot, superseded]
kinds: [topic, concept, guide, reference, howto, claim, question, answer, research, spec, runbook, policy]
required: [title]
properties: ["checked: date", "volatility: enum(stable, slow, medium, fast, live)", "superseded_by: link(any)", "projects: links(project)", "owner: link(person)"]
append_only: ["Evidence @claim", Reviews]
max_words: ["250 @claim"]
uses: [knowledge]
library: "note@1"
---
# note

## Meaning

A page of your own: a topic, a concept, a guide, a reference, an answer, a spec. It grows by editing and may be one line or many sections. A `claim` is the strict form: one idea, titled as a sentence, short enough to stay current, with its evidence.

## Not this

- **source**: what someone else made
- **capture**: a thought not yet worked out
- **hub**: a page whose content is its links
- **decision**: a choice with its own lifecycle
- **manuscript**: writing you will publish or send to an audience

## Template

```markdown

```
