
const v=app.vault; const files=v.getFiles().map(f=>f.path);
const a=v.adapter;
return {
 dotpk_in_getFiles: files.filter(p=>p.startsWith('.pk')||p.includes('/.')),
 dotpk_on_disk: (await a.list('.pk')).files.concat((await a.list('.pk')).folders),
 oracle_out_exists: await a.exists('.pk/oracle/out/loaded.json'),
 open_in_getFiles: files.filter(p=>p.startsWith('_open')),
 open_cache_fm: app.metadataCache.getFileCache(v.getAbstractFileByPath('_open/rec-open.md')).frontmatter,
 sqlite: files.filter(p=>p.endsWith('.sqlite')), sqlite_ext: v.getAbstractFileByPath('vault.sqlite').extension,
 should_not_index_in_cache: Object.keys(app.metadataCache.resolvedLinks).filter(p=>p.startsWith('.pk')),
 folders: v.getAllFolders().map(f=>f.path),
 total_files: files.length, md: v.getMarkdownFiles().length,
 searchHit: null
};