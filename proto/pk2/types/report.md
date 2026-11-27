---
type: type
name: report
collection: reports
path: "{slug}"
statuses: [draft, active, snapshot, superseded]
kinds: [research, analysis, runbook, answer, reference, log]
required: [title, kind, status, checked]
properties: [aliases, tags, description, projects, volatility, checked, sources, superseded_by]
volatility: medium
---
A report is a long document written here, by you or an agent: an investigation, an analysis, a
runbook, a saved answer to a question. It is kept whole, because its argument is the knowledge.
A dated investigation becomes `snapshot` when it is no longer maintained.

Ideas worth keeping are distilled out of a report into notes that cite it. A report is never
rewritten into notes; the notes point back at it.

## Template
# {title}

{current}
