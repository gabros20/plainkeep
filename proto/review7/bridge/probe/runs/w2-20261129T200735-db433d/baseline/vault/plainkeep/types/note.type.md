---
type: type
name: note
folder: Notes
template: "[[templates/Note template]]"
name_format: "{title}"
ids: on-reference
statuses: [draft, active, snapshot, superseded]
kinds: [topic, concept, guide, reference, howto, claim, question, answer, research, spec, runbook, policy]
properties: ["checked: date", "volatility: enum(stable, slow, medium, fast, live)", "superseded_by: link(any)", "projects: links(project)", "owner: link(person)"]
append_only: ["Evidence @claim", Reviews]
max_words: ["250 @claim"]
uses: [knowledge]
library: "note@2"
---
## Meaning

A page of your own: a topic, a concept, a guide, a reference, an answer, a spec. It grows by editing and may be one line or many sections. A `claim` is the strict form: one idea, titled as a sentence, short enough to stay current, with its evidence.

## Not this

- **source**: what someone else made
- **capture**: a thought not yet worked out
- **hub**: a page whose content is its links
- **decision**: a choice with its own lifecycle
- **manuscript**: writing you will publish or send to an audience
