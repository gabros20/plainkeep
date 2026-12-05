---
type: type
id: pk_b0e310e7a702d1929014
status: active
name: prompt
collection: prompts
path: "{slug}"
required: [title]
properties: ["inputs: list"]
uses: []
library: "prompt@1"
---
# prompt

## Meaning

A reusable text you give a model for one job, with named inputs (a slash command, a .prompt.md).

## Not this

- **instruction**: a rule an agent always follows in a scope
- **skill**: a packaged capability with files

## Template

```markdown
Prompt text with {inputs}.
```
