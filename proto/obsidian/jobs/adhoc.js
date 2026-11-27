
const p=app.plugins.plugins["obsidian-excalidraw-plugin"]; const out={};
out.keys=Object.keys(p).slice(0,40);
out.ea = typeof window.ExcalidrawAutomate; out.lz = typeof window.LZString;
const txt = await app.vault.read(app.vault.getAbstractFileByPath("drawings/sketch.excalidraw.md"));
const m = txt.match(/```compressed-json\n([\s\S]*?)\n```/);
const comp = m[1].replace(/\s+/g,"");
for (const path of ["window.LZString","p.LZString","p.lz"]) { try { const o=eval(path); if(o&&o.decompressFromBase64){ const j=o.decompressFromBase64(comp); out.found=path; out.texts=[...j.matchAll(/"text":"([^"]*)"/g)].map(x=>x[1]); break;} } catch(e){} }
return out;