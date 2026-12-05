# Try 0.11

plainkeep 0.11 follows Obsidian. The bridge plugin hooks nothing and renames nothing, so most of this page is about
what does *not* happen any more. Your notes from the earlier tests stay as they were: their slug names are valid names.

1. **Cmd+N, name it "Buy bread"**, type a line, leave it. It stays `Buy bread.md`. No header, no rename.
2. **Click a link to a page that does not exist yet:** [[Garden shed]]. Obsidian creates `Garden shed.md` and the link
   stays as it is.
3. **A typed record with Obsidian alone:** Cmd+N, name it "Weekly sync", then Cmd+P → *Templates: Insert template* →
   *Meeting template*. The note gets `type: meeting` and empty fields; Obsidian applies no folder or name format.
4. **The same with plainkeep:** Cmd+P → *plainkeep bridge prototype: New record* → `task` → "Call the plumber". It lands in
   `Tasks/`, from the Task template, with an id (tasks need one).
5. **Insert a template into a note that already has properties:** open the task from step 4, set `status: waiting`, then
   insert *Task template*. Only `type` and the empty keys it lacked are added; your status stays.
6. **Rename a note** in the file list (with *Automatically update internal links* on): Obsidian rewrites every link to it.
   Nothing else is needed.
7. **Today's daily note:** Cmd+P → *Daily notes: Open today's daily note*. It is `Journal/<today>.md`, typed `entry`.
8. **Check vault:** Cmd+P → *plainkeep bridge prototype: Check vault*. It lists names that would break on other systems,
   same-name pairs, and notes sharing an id. It changes nothing.

Contracts are in `plainkeep/types/`, templates in `templates/`. Both are configuration: a bare `[[Task]]` never reaches
them.
