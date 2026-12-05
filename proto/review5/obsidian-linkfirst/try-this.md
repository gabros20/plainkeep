---
type: note
id: pk_tryth1sprototypenote2
---

# Try this

Each step shows a short notice saying what plainkeep did. Every part can be switched off in
Settings → plainkeep prototype, so you can compare with plain Obsidian.

1. **Click a missing link.** [[Bathroom plan]] — the page opens as `notes/bathroom-plan.md`, and this
   link becomes `[[bathroom-plan|Bathroom plan]]` but still reads "Bathroom plan".
2. **Cmd+N.** Obsidian asks for the name in the title bar: type `Buy milk`, press Enter, type a line, then
   click back to this note. Nothing happens while you are in it; once you leave, it becomes
   `notes/buy-milk.md` with a `# Buy milk` heading.
3. **Quick switcher.** Cmd+O, type `Holiday ideas`, press Shift+Enter. Obsidian creates it the same way as a
   link click, so it is born as `notes/holiday-ideas.md` with its heading: no rename at all.
4. **A file from outside Obsidian.** In Finder or a terminal, create `notes/Shopping list.md` with a line
   of text. A couple of seconds later it becomes `notes/shopping-list.md`, and both links below update:
   - [[Shopping list]]
   - [the list as a Markdown link](notes/Shopping%20list.md)
5. **Rename a note yourself.** Right-click `kitchen-plan` in the file list → Rename → `kitchen-renovation`.
   Obsidian updates the links; plainkeep then fixes this Markdown link, which Obsidian writes by name only:
   [plan as a Markdown link](notes/kitchen-plan.md)
6. **New record.** Command palette → "plainkeep prototype: New record". It asks for the title first, so no
   renaming at all. You can bind it to Cmd+N under Settings → Hotkeys.
