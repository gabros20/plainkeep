#!/usr/bin/env python3 -B
"""Build the throwaway test vault and the isolated Obsidian profile for the real-app contract test.

    python3 -B make_vault.py <base>      base = /tmp/pk-real-obsidian-<ts>

Writes <base>/vault (fixtures, .obsidian config, pk-contract + community plugins from <base>/dl) and
<base>/userdata/obsidian.json (only this vault, CLI on, updates off). Link fixtures and their PKF
inventory go to <base>/vault/.plainkeep/links-fixture.json for t7_links.py.
"""
import json
import shutil
import sys
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
VAULT_ID = "5ca1ab1e0badc0de"


def w(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="")
    return p


def rec(root, rel, rid, body, extra=(), typ="note"):
    title = rel.rsplit("/", 1)[-1].removesuffix(".md")
    head = ["---", f"type: {typ}", f"id: {rid}", f"title: {json.dumps(title, ensure_ascii=False) if any(c in title for c in ':#[]') else title}"]
    head += list(extra) + ["---", ""]
    return w(root, rel, "\n".join(head) + "\n" + body.strip("\n") + "\n")


SEAL_BODY = "Captured text, line one.\n\nCaptured text, line two."


def rename_fixture(root, i):
    """rename/tNN: a target and 3 sources in different link forms, a .base and a canvas that reference it."""
    ids = iter(f"pk_r{i:02d}{k:014x}" for k in range(10))
    nid = lambda _prefix: next(ids)  # noqa: E731
    t = f"rename/t{i:02d}/target-{i:02d}.md"
    rec(root, t, nid("pk_r"), f"# Target {i}\n\n## Sec\n\nText. ^tb{i}")
    rec(root, f"rename/t{i:02d}/src-a.md", nid("pk_r"), f"# A\n\nSee [[target-{i:02d}]] and [[target-{i:02d}|label]] and [[target-{i:02d}#Sec]].")
    rec(root, f"rename/t{i:02d}/src-b.md", nid("pk_r"), f"# B\n\nMarkdown [md](target-{i:02d}.md). Embed ![[target-{i:02d}#^tb{i}]].",
        extra=[f'up: "[[target-{i:02d}]]"', "big: 12345678901234567890"])
    rec(root, f"rename/t{i:02d}/src-c.md", nid("pk_r"), f"# C\n\nFrom far: [[rename/t{i:02d}/target-{i:02d}]].")
    w(root, f"rename/t{i:02d}/view.base", "filters:\n  or:\n" f"    - file.name == \"target-{i:02d}\"\n"
      f"    - file.hasLink(link(\"target-{i:02d}\"))\nviews:\n  - type: table\n    name: T\n")
    w(root, f"rename/t{i:02d}/board.canvas", json.dumps({"nodes": [
        {"id": "n1", "type": "file", "file": t, "x": 0, "y": 0, "width": 400, "height": 300},
        {"id": "n2", "type": "text", "text": f"see [[target-{i:02d}]]", "x": 500, "y": 0, "width": 250, "height": 60}],
        "edges": [], "pk": {"note": "unknown top-level key"}}, indent="\t"))



WRITERS = ["props-1", "props-2", "props-3", "bases-1", "bases-2", "linter-1", "linter-2", "linter-3", "tpl-insert-1",
           "dataview-1", "processfm-1"]


def writer_rec(root, name):
    """writers/<name>.md: a hand-written PKF header with a comment, flow list, decimals, quoted strings, a seal."""
    rid = "pk_w" + name.replace("-", "").ljust(16, "0")
    hdr = ["---", "type: note", f"id: {rid}", f"title: {name}", "status: open", "# a header comment",
           "tags: [alpha, beta]", "price: 12.50", "count: 3", 'flag: "yes"', "when: 2026-11-27",
           "stamp: 2026-11-27T10:00:00Z", 'big: "12345678901234567890"', 'code: "0012"', "sealed: [Content]",
           "sha256: SEAL", "---", "",
           f"# {name}", "", "## Facts", "", "First fact.   ", "Second fact. ^f1", "", "",
           "## Content", "", SEAL_BODY, "", "## notes", "", "Trailing text  "]
    w(root, f"writers/{name}.md", "\n".join(hdr) + "\n")


def build(base):
    base = Path(base)
    root = base / "vault"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    n = [0]

    def nid(prefix="pk_t"):
        n[0] += 1
        return f"{prefix}{n[0]:016x}"

    # ---- .obsidian
    ob = root / ".obsidian"
    (ob / "plugins").mkdir(parents=True)
    (ob / "app.json").write_text(json.dumps({"alwaysUpdateLinks": True, "newLinkFormat": "shortest", "useMarkdownLinks": False,
                                             "showUnsupportedFiles": True, "promptDelete": False, "userIgnoreFilters": []}, indent=2))
    (ob / "core-plugins.json").write_text(json.dumps(["file-explorer", "global-search", "switcher", "graph", "backlink", "canvas",
                                                      "outgoing-link", "tag-pane", "properties", "page-preview", "bases",
                                                      "command-palette", "editor-status", "file-recovery"], indent=2))
    plugins = ["pk-contract", "obsidian-excalidraw-plugin", "dataview", "templater-obsidian", "obsidian-linter"]
    (ob / "community-plugins.json").write_text(json.dumps(plugins, indent=2))
    shutil.copytree(HERE / "pk-contract", ob / "plugins" / "pk-contract")
    for p in plugins[1:]:
        shutil.copytree(base / "dl" / p, ob / "plugins" / p)
    (ob / "plugins" / "templater-obsidian" / "data.json").write_text(json.dumps({"templates_folder": "templates", "trigger_on_file_creation": False}))
    (ob / "plugins" / "dataview" / "data.json").write_text(json.dumps({"enableDataviewJs": True, "enableInlineDataviewJs": True}))

    # ---- system folders and home
    w(root, "plainkeep/vault.md", f"---\ntype: vault\nid: pk_vault0000000000001\ntitle: Test vault\nformat: pkf/0.8\n---\n\nManifest. zebracornsys\n")
    w(root, "plainkeep/types/note.md", "---\ntype: contract\nid: pk_contractnote000001\ntitle: note\n---\n\nThe note contract. zebracornsys\n")
    w(root, ".plainkeep/README", "device-only\n")
    rec(root, "Home.md", "pk_home0000000000001", "# Home\n\nStart here. See [[alpha]]. Mentions [[vault]] once.")

    # ---- general records
    rec(root, "notes/alpha.md", "pk_alpha000000000001", "# Alpha\n\nLinks [[beta]] and [[gamma]].")
    rec(root, "notes/beta.md", "pk_beta0000000000001", "# Beta\n\n## Facts\n\nA fact. ^b1\n\n## Content\n\n" + SEAL_BODY)
    rec(root, "notes/gamma.md", "pk_gamma000000000001", "# Gamma\n\nText.")

    # ---- writers (case 3): one record per writer, hand-written PKF headers with comments and flow lists
    for nm in ["props-1", "props-2", "props-3", "bases-1", "bases-2", "linter-1", "linter-2", "linter-3", "tpl-insert-1",
               "dataview-1", "processfm-1"]:
        writer_rec(root, nm)
    w(root, "writers/table.base", "filters:\n  and:\n    - file.inFolder(\"writers\")\nviews:\n  - type: table\n    name: Table\n"
      "    order:\n      - file.name\n      - status\n      - price\n      - count\n      - flag\n")
    w(root, "writers/dv.md", "---\ntype: note\nid: pk_dv00000000000001\ntitle: dv\n---\n\n# DV\n\n```dataview\nTABLE status, price FROM \"writers\"\n```\n\n"
      "```dataviewjs\ndv.table([\"f\",\"p\"], dv.pages('\"writers\"').map(p => [p.file.name, p.price]))\n```\n\n`= this.file.name`\n")
    w(root, "templates/tpl-note.md", "---\ntype: note\nid: pk_template000000000001\ntitle: <% tp.file.title %>\ncreated: <% tp.date.now(\"YYYY-MM-DD\") %>\n---\n\n"
      "# <% tp.file.title %>\n\nFrom the template.\n")
    w(root, "templates/tpl-snippet.md", "Inserted on <% tp.date.now(\"YYYY-MM-DD\") %> ^ins1\n")
    w(root, "templates/tpl-with-header.md", "---\nstatus: templated\nid: pk_template000000000002\n---\nBody from a template with a header.\n")

    # ---- renames (case 2): N targets, each with 3 sources in different link forms, plus base/canvas references
    for i in range(1, 13):
        rename_fixture(root, i)

    # ---- canvas (case 4)
    w(root, "canvas/board.canvas", json.dumps({
        "nodes": [
            {"id": "b2", "type": "text", "text": "second", "x": 400, "y": 0, "width": 200, "height": 60, "pk_node": "kept?"},
            {"id": "a1", "type": "file", "file": "notes/alpha.md", "x": 0, "y": 0, "width": 300, "height": 200},
            {"id": "g0", "type": "group", "label": "G", "x": -50, "y": -50, "width": 800, "height": 400}],
        "edges": [{"id": "e1", "fromNode": "a1", "fromSide": "right", "toNode": "b2", "toSide": "left"}],
        "pk": {"top": "unknown top-level key"}}, indent=2))

    # ---- link resolution fixtures (case 7)
    inv = []

    def L(rel, body="", kind="record", scope="", nfd=False):
        rid = nid("pk_l")
        p = rec(root, rel, rid, body or "# x")
        if nfd:
            d = p.parent / unicodedata.normalize("NFD", p.name)
            p.rename(d)
            rel = rel.rsplit("/", 1)[0] + "/" + unicodedata.normalize("NFD", p.name)
        inv.append({"path": unicodedata.normalize("NFC", rel), "kind": kind, "id": rid, "scope": scope, "aliases": [], "headings": [[1, "x"]], "blocks": []})
        return rel

    cases = []  # (source, link text, kind wikilink|link)

    def S(rel, links, scope=""):
        body = "# s\n\n" + "\n\n".join(("[[%s]]" % t) if k == "wikilink" else ("[m](%s)" % t) for k, t in links)
        L(rel, body, scope=scope)
        for k, t in links:
            cases.append({"source": unicodedata.normalize("NFC", rel), "text": t, "kind": k})

    # t1 same name in two folders
    L("links/t1/a/dup1.md"); L("links/t1/b/dup1.md")
    S("links/t1/a/s.md", [("wikilink", "dup1"), ("wikilink", "./dup1"), ("link", "dup1.md")])
    S("links/t1/b/s.md", [("wikilink", "dup1"), ("wikilink", "../a/dup1"), ("link", "../a/dup1.md")])
    S("links/t1/c/s.md", [("wikilink", "dup1"), ("wikilink", "/links/t1/a/dup1"), ("wikilink", "b/dup1"), ("wikilink", "../../t4/dup4"),
                          ("link", "dup1.md"), ("link", "/links/t1/a/dup1.md"), ("link", "../b/dup1.md")])
    S("links/t1/s.md", [("wikilink", "dup1"), ("wikilink", "./a/dup1"), ("wikilink", "../t1/b/dup1")])
    S("s-root-t1.md", [("wikilink", "dup1"), ("wikilink", "../dup1"), ("wikilink", "dup1.md")])
    # t2 depth
    L("links/t2/deep/er/dup2.md"); L("links/t2/z/dup2.md")
    S("links/t2/s.md", [("wikilink", "dup2")])
    S("links/t2/deep/s.md", [("wikilink", "dup2")])
    # t3 creation order against alphabetical order
    L("links/t3/zz/dup3.md"); time.sleep(1.1); L("links/t3/aa/dup3.md")
    S("links/t3/s.md", [("wikilink", "dup3")])
    L("links/t3b/aa/dup3b.md"); time.sleep(1.1); L("links/t3b/zz/dup3b.md")
    S("links/t3b/s.md", [("wikilink", "dup3b")])
    # t4 root file against folder file
    L("dup4.md"); L("links/t4/dup4.md")
    S("links/t4/s.md", [("wikilink", "dup4"), ("wikilink", "/dup4")])
    S("links/t4/x/s.md", [("wikilink", "dup4"), ("wikilink", "../dup4")])
    # case folding
    L("links/case/Straße.md"); L("links/case/İstanbul.md"); L("links/case/ırmak.md"); L("links/case/ΟΔΟΣ.md")
    L("links/case/ﬁlename.md"); L("links/case/ẞig.md"); L("links/case/Kelvin.md"); L("links/case/café.md", nfd=True)
    L("links/case/Ärger.md")
    S("links/case-src.md", [("wikilink", w_) for w_ in [
        "Straße", "straße", "STRASSE", "strasse", "İstanbul", "istanbul", "i̇stanbul", "İSTANBUL", "ırmak", "Irmak", "IRMAK",
        "ΟΔΟΣ", "οδος", "οδοσ", "Οδος", "ﬁlename", "filename", "FILENAME", "ẞig", "ßig", "ssig", "Kelvin", "kelvin",
        "café", unicodedata.normalize("NFD", "café"), "ärger", "Ärger"]] +
        [("link", "case/Stra%C3%9Fe.md"), ("link", "case/strasse.md"), ("link", "case/caf%C3%A9.md"), ("link", "case/kelvin.md")])
    # suffix paths
    L("links/sfx/p/sub/n6.md"); L("links/sfx/q/sub/n6.md"); L("api/index7.md"); L("links/sfx/docs/api/index7.md")
    L("links/sfx/only/one/n9.md")
    S("links/sfx/s.md", [("wikilink", "sub/n6"), ("wikilink", "p/sub/n6"), ("wikilink", "api/index7"), ("wikilink", "index7"),
                         ("wikilink", "one/n9"), ("wikilink", "ne/n9"), ("wikilink", "sub/n6.md"), ("wikilink", "SUB/N6")])
    # folder scope (adopted folder) against vault scope
    L("links/scoped/readme8.md", scope="links/scoped"); L("links/other/readme8.md")
    L("links/scoped2/guide8.md", scope="links/scoped2")
    S("links/scoped/s.md", [("wikilink", "readme8")], scope="links/scoped")
    S("links/s8.md", [("wikilink", "readme8"), ("wikilink", "guide8"), ("wikilink", "scoped2/guide8")])
    # the rest of the vault, for the inventory (records only; they never share a name with a case above)
    w(root, ".plainkeep/links-fixture.json", json.dumps({"inventory": inv, "cases": cases}, ensure_ascii=False, indent=1))

    # ---- excluded-files probe (case 6): a note outside plainkeep/ that links into it
    rec(root, "probe/links-in.md", "pk_probe00000000001", "# Probe\n\nSee [[vault]] and [[note]]. zebracornout")

    # ---- profile
    ud = base / "userdata"
    ud.mkdir(exist_ok=True)
    (ud / "obsidian.json").write_text(json.dumps({"vaults": {VAULT_ID: {"path": str(root), "ts": int(time.time() * 1000), "open": True}},
                                                  "cli": True, "updateDisabled": True}))
    return root


if __name__ == "__main__":
    print(build(sys.argv[1]))
