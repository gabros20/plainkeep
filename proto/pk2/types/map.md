---
type: type
name: map
collection: maps
path: "{slug}"
statuses: [active]
kinds: [home, collection, topic]
required: [title, kind]
properties: [description, tags]
---
A map is a record whose only job is to link. `home` is the top map (Home.md). A `collection` map
introduces one collection and embeds its view. A `topic` map is curated: it introduces a subject
and links to its notes in sentences that say why each matters. Notes may appear in several maps.

When a note is created, add it to the topic map it belongs in. A note that no map links to is an
orphan and shows up in review.

## Template
# {title}

{current}
