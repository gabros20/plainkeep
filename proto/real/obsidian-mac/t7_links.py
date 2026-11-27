#!/usr/bin/env python3 -B
"""Rule/case 7 (link resolution). For every fixture link (make_vault.py, .plainkeep/links-fixture.json):
Obsidian's answer (the metadata cache's link entry, getFirstLinkpathDest, resolvedLinks/unresolvedLinks of the
source) against PKF 0.8's answer (Appendix A L4/L5 via the R20 kit reader, links_a-compatible)."""
import json
import unicodedata

import h

JS = r"""
const fx = JSON.parse(await app.vault.adapter.read('.plainkeep/links-fixture.json'));
const mc = app.metadataCache, out = [];
const byNfc = {}; for (const f of app.vault.getFiles()) byNfc[f.path.normalize('NFC')] = f.path;
const srcs = [...new Set(fx.cases.map(c => c.source))];
const per = {};
for (const s of srcs) {
  const f = app.vault.getAbstractFileByPath(byNfc[s] || s);
  const c = f && mc.getFileCache(f);
  per[s] = {real: f && f.path, links: (c && c.links || []).map(l => ({link: l.link, original: l.original,
             dest: (mc.getFirstLinkpathDest(obsidian.getLinkpath(l.link), f.path) || {}).path || null})),
            resolved: mc.resolvedLinks[f && f.path] || {}, unresolved: mc.unresolvedLinks[f && f.path] || {}};
}
return {per, files: Object.keys(byNfc)};
"""


def main():
    o = h.obs()
    fx = json.loads((h.VAULT / ".plainkeep" / "links-fixture.json").read_text())
    got = o.js(JS)
    inv = fx["inventory"]
    rows = []
    used = {}
    for c in fx["cases"]:
        s, t, k = c["source"], c["text"], c["kind"]
        if k == "wikilink":
            pk = h.reader.resolve_wikilink(s, t, inv)
            orig = f"[[{t}]]"
        else:
            pk = h.reader.resolve_markdown(s, t, inv)
            orig = f"[m]({t})"
        links = got["per"][s]["links"]
        i = used.get((s, orig), 0)
        match = [l for l in links if l["original"] == orig]
        used[(s, orig)] = i + 1
        ob = match[i] if i < len(match) else None
        od = unicodedata.normalize("NFC", ob["dest"]) if ob and ob["dest"] else None
        pkt = pk.get("target") if pk else None
        st = pk.get("status") if pk else None
        if st == "resolved" and od == pkt:
            v = "agree"
        elif st == "resolved" and od is None:
            v = "PKF-resolves/Obsidian-unresolved"
        elif st == "resolved":
            v = "DIFFERENT-TARGET"
        elif st == "ambiguous" and od:
            v = "PKF-ambiguous/Obsidian-picks" + ("-a-candidate" if od in pk.get("candidates", []) else "-OTHER")
        elif st == "ambiguous":
            v = "PKF-ambiguous/Obsidian-unresolved"
        elif st == "missing" and od:
            v = "PKF-missing/Obsidian-resolves"
        elif st == "missing":
            v = "agree-missing"
        else:
            v = "other:" + str(st)
        rows.append({"source": s, "kind": k, "text": t, "codepoints": [hex(ord(ch)) for ch in t] if any(ord(ch) > 127 for ch in t) else None,
                     "obsidian_link": ob and ob["link"], "obsidian_dest": od,
                     "pkf": {"status": st, "target": pkt, "candidates": pk.get("candidates") if pk else None, "reason": pk.get("reason") if pk else None,
                             "warnings": pk.get("warnings") if pk else None}, "verdict": v})
    summary = {}
    for r in rows:
        summary[r["verdict"]] = summary.get(r["verdict"], 0) + 1
    h.save("t7_links", {"summary": summary, "rows": rows, "obsidian_raw": got["per"]})
    for r in rows:
        print(f'{r["verdict"]:42} {r["source"]:22} {r["kind"]:8} {r["text"]!r:28} obs={r["obsidian_dest"]} pkf={r["pkf"]["status"]}:{r["pkf"]["target"] or r["pkf"]["candidates"] or r["pkf"]["reason"]}')
    print(summary)


if __name__ == "__main__":
    main()
