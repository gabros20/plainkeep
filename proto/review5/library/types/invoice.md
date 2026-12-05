---
type: type
id: pk_098125a3a4d00bff6023
status: active
name: invoice
collection: invoices
path: "{created:yyyy}/{slug}"
statuses: [draft, issued, paid, void]
kinds: [invoice, credit-note]
required: [title, client, currency]
properties: ["number: text", "client: link(organization)", "projects: links(project)", "issued: date", "due: date", "paid: date", "currency: text", "total: number", "tax: number", "corrects: link(invoice) @credit-note"]
append_only: [Log]
unique: [number]
frozen: ["## Lines", number, client, currency, issued, total, tax]
frozen_from: issued
uses: [action]
library: "invoice@1"
---
# invoice

## Meaning

A bill you issue. A person issues it; once issued its lines, amounts and parties are not edited, and a correction is a credit note. Amounts are exact decimals in the invoice currency.

## Not this

- **project**: the work billed
- **note**: a contract or a quote (kind reference), or a vault type `quote`

## Template

```markdown
## Lines

| Item | Quantity | Price | Amount |
|---|---|---|---|

## Log
```
