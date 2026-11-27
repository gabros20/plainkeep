
const pf = async (name, fn) => { const f = app.vault.getAbstractFileByPath(`records/${name}.md`); await app.fileManager.processFrontMatter(f, fn); };
await pf('x-header-noop', fm => {});
await pf('x-canon-noop', fm => {});
await pf('x-header-set', fm => { fm.flag = false; });
await pf('x-canon-set', fm => { fm.flag = false; });
await pf('x-header-add', fm => { fm.extra = 'added'; });
await pf('x-canon-add', fm => { fm.extra = 'added'; });
return 'done';
