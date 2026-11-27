---
type: type
name: note
collection: notes
path: "{slug}"
statuses: [draft, active, contested, superseded]
kinds: [concept, fact, trend, howto, question]
required: [title, kind, status, checked, volatility]
properties: [aliases, tags, description, projects, volatility, checked, superseded_by]
volatility: medium
max_words: 400
---
A note holds ONE idea, and its title states that idea as a sentence ("A cluster adds capacity, not
speed"), not a topic ("Clusters"). It is concept-oriented: about the idea, not about the report or
book it came from.

Body shape: the text under the title is the CURRENT understanding, kept short and rewritten in place
when thinking changes. `## Evidence` is append-only: one dated line per source that supports,
changes or re-checks the idea, citing a record (`[[report#Heading]]`). `## Related` holds links in
sentences that say how the ideas relate.

Kinds: concept (a definition or mechanism; usually stable), fact (true as of a date; re-check),
trend (a direction over time; every evidence line is a dated observation), howto (a short
procedure), question (open; becomes another kind when answered).

Evidence entries in a plan are {"cite": "[[record#Exact heading]]", "text": "what it shows",
"date": "YYYY-MM-DD"}; the date defaults to today. Refer to records by slug or exact title; `apply`
prints the slug of every record it creates (long titles are shortened at a word boundary).
Notes created earlier in the same plan need not be listed in `considered`.

Before creating a note, look up what exists. If an existing note states the same idea, extend it.
If new evidence changes an idea, rewrite the current text and add the evidence line. If an idea was
wrong, supersede it; do not delete it.

## Template
# {title}

{current}

## Evidence

## Related
