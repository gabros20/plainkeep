---
type: type
name: entry
collection: journal
path: "{yyyy}/{mm}/{date}"
statuses: []
kinds: [day, week]
required: []
properties: []
---
One file per day. Every operation appends one line: `- HH:MM op | [[target]] | detail`, so the
log can be read with grep. People write here too.

## Template
# {date}
