
const fm = app.fileManager, v = app.vault;
const out = {alwaysUpdateLinks: app.vault.getConfig('alwaysUpdateLinks')};
await fm.renameFile(v.getAbstractFileByPath('notes/note-a.md'), 'notes/note-a-renamed.md');
await fm.renameFile(v.getAbstractFileByPath('attachments/photo.png'), 'attachments/photo-renamed.png');
await new Promise(r => setTimeout(r, 2500));
out.resolved_refs = app.metadataCache.resolvedLinks['notes/refs.md'];
out.unres_refs = app.metadataCache.unresolvedLinks['notes/refs.md'];
out.canvas_resolved = app.metadataCache.resolvedLinks['notes/board.canvas'];
return out;
