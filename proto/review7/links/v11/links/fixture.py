"""The link fixture: inventory + cases, and the vault builder.

    FILES   vault-relative path -> kind ("md" | "bin"); NFD_ON_DISK names are written decomposed
    CASES   (source, written link, group)
    build(root) writes the vault (notes with one link per paragraph, attachments, .obsidian/app.json)
"""
import json
import unicodedata
from pathlib import Path

NFD_ON_DISK = {"case/café.md", "md/naïve idea.md"}

TARGETS_MD = [
    # A unique names
    "notes/alpha.md", "notes/Beta Note.md", "deep/a/b/c/gamma.md", "Café Menu.md", "md/naïve idea.md",
    "日本/メモ.md", "notes/emoji 🎉.md", "notes/v1.2 release.md",
    # B duplicates
    "dup/a/d1.md", "dup/b/d1.md",
    "sub/x/deep/d2.md", "other/d2.md",
    "pp/zz/d3.md", "q/d3.md",
    "short/d4.md", "longer/folder/d4.md",
    "t1/aa/d5.md", "t1/bb/d5.md", "t1/cc/d5.md",
    "tie2/zz/d6.md", "tie2/aa/d6.md",
    "d7.md", "f7/d7.md",
    "twin/x/d8.md", "twin/y/d8.md", "twin/d8.md",
    # C suffixes
    "sfx/p/sub/n6.md", "sfx/q/sub/n6.md", "only/one/n9.md",
    "cmp/a/b/x8.md", "cmp/ab/x8.md",
    "api/index7.md", "docs/api/index7.md",
    # E relative
    "rel/a/b/r1.md", "rel/a/r2.md", "rel/r3.md", "r4.md", "rel/a/c/r5.md", "xrel/a/b/r6.md", "rel/a/b/R7 Mixed.md",
    # F case and Unicode
    "case/Straße.md", "case/İstanbul.md", "case/ırmak.md", "case/ΟΔΟΣ.md", "case/ﬁlename.md", "case/\u1e9eig.md",
    "case/\u212aelvin.md", "case/café.md", "case/Ärger.md", "case/Σίσυφος.md", "case/Ωmega.md", "case/ＡＢＣ.md",
    "case/ǅemal.md", "case/Ꭰcherokee.md",
    # G Markdown-link targets
    "md/My Note.md", "md/sub/Other note.md", "md/100% done.md", "md/plus+sign.md", "md/semi;colon.md",
    "md/café.md", "mdshadow.md", "md/mdshadow.md", "md/(paren).md", "asub/x9.md", "md2/sub/x9.md", "md2sub/x9.md",
    # H aliases
    "al/aliased.md",
    # I attachments and dotted names
    "dot/a.b.md", "both/thing.md", "att/notes.v2.md",
]
TARGETS_BIN = ["att/img one.png", "att/doc.pdf", "att/data.xyz", "att/photo.png", "att2/photo.png",
               "att/board.canvas", "dot/a.b", "both/thing.png", "att/Report.PDF"]

CASES = []


def S(source, links, group):
    for l in links:
        CASES.append((source, l, group))


W = lambda *xs: ["[[%s]]" % x for x in xs]  # noqa: E731

# A unique names, headings, blocks, labels, embeds
S("s0.md", W("alpha", "Alpha", "ALPHA", "alpha.md", "alpha.MD", "Beta Note", "beta note", "gamma", "Café Menu",
             "café menu", "CAFÉ MENU", "naïve idea", unicodedata.normalize("NFD", "naïve idea"), "メモ", "日本/メモ",
             "emoji 🎉", " alpha ", "Beta\u00a0Note", "Beta%20Note", "v1.2 release", "notes"), "A-unique")
S("src/s1.md", W("alpha|label", "alpha#Heading", "alpha#^blk", "alpha#H#Sub", "alpha#Heading|lbl", "alpha\\|esc",
                 "#Local", "|nolabel", "alpha#", "gamma#Missing heading") +
  ["![[alpha]]", "![[alpha#Heading]]", "![[gamma#^blk]]"], "A-subpath")
S("deep/a/s2.md", W("gamma", "c/gamma", "b/c/gamma", "a/b/c/gamma", "deep/a/b/c/gamma"), "A-unique-path")

# B duplicates
S("dup/a/s.md", W("d1", "./d1", "../b/d1", "b/d1", "dup/b/d1"), "B-dup")
S("dup/b/s.md", W("d1", "../a/d1"), "B-dup")
S("dup/c/s.md", W("d1", "/dup/a/d1", "a/d1"), "B-dup")
S("dup/s.md", W("d1", "./a/d1"), "B-dup")
S("s0.md", W("d1", "d2", "d4", "d5", "d6", "d8"), "B-dup-from-root")
S("sub/x/s.md", W("d2", "other/d2"), "B-subfolder-of-source")
S("p/s.md", W("d3", "zz/d3", "q/d3"), "B-prefix-not-aligned")
S("elsewhere/s.md", W("d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8", "aa/d5", "t1/bb/d5"), "B-shortest-ties")
S("f7/s.md", W("d7", "./d7", "/d7", "f7/d7", "../d7"), "B-root-vs-folder")
S("twin/x/s.md", W("d8", "../d8", "y/d8"), "B-twin")
S("twin/s.md", W("d8", "x/d8"), "B-twin")

# C suffixes
S("elsewhere/s2.md", W("sub/n6", "p/sub/n6", "q/sub/n6", "sfx/p/sub/n6", "SUB/N6", "sub/n6.md", "one/n9", "ne/n9",
                       "e/n9", "only/one/n9", "zz/n9", "b/x8", "a/b/x8", "ab/x8", "api/index7", "index7", "docs/api/index7",
                       "pi/index7"), "C-suffix")
S("sfx/p/s.md", W("sub/n6", "n6"), "C-suffix-in-folder")
S("cmp/a/s.md", W("b/x8", "x8"), "C-suffix-in-folder")

# D root paths
S("src/s3.md", W("/notes/alpha", "/alpha", "/d7", "/notes/alpha.md", "/Notes/Alpha", "/only/one/n9", "/one/n9",
                 "/r4", "/日本/メモ"), "D-root")

# E relative paths
S("rel/a/b/s.md", W("./r1", "./r1.md", "../r2", "../../r3", "../../../r4", "../../../../r4", "../../../../../r1",
                    "../c/r5", "./nonexist", "./../r2", "./r2", "../b/r1", "./R1", "./r6", "../../a/b/r1", "././r1",
                    "./c/../r1", "rel/a/../r3", "./R7 mixed", "../../../d7", "../../../../d1"), "E-relative")
S("rel/a/s2.md", W("./c/r5", "c/r5", "./b/r1", "../r3", "./r2", "r2"), "E-relative")
S("s0.md", W("./r4", "../r4", "./rel/r3", "../rel/r3", "./d1"), "E-relative-root")

# F case and Unicode
S("case/s.md", W("Straße", "straße", "STRASSE", "strasse", "STRA\u1e9eE", "İstanbul", "istanbul", "i\u0307stanbul",
                 "İSTANBUL", "ISTANBUL", "ırmak", "Irmak", "IRMAK", "ΟΔΟΣ", "οδος", "οδοσ", "Οδος", "ΟΔΟΣ.md", "οδος.md",
                 "ﬁlename", "filename", "FILENAME", "\u1e9eig", "ßig", "ssig", "SSIG", "\u212aelvin", "kelvin", "Kelvin",
                 "café", unicodedata.normalize("NFD", "café"), "CAFÉ", "ärger", "Ärger", "ÄRGER",
                 unicodedata.normalize("NFD", "Ärger"), "σίσυφος", "ΣΊΣΥΦΟΣ", "σίσυφοσ", "ωmega", "\u2126mega", "ΩMEGA",
                 "ａｂｃ", "abc", "ǆemal", "Ǆemal", "Ꭰcherokee", "ꭰcherokee"), "F-case")

# G Markdown links
M = lambda *xs: ["[m](%s)" % x for x in xs]  # noqa: E731
S("md/s.md", M("My%20Note.md", "My Note.md", "<My Note.md>", "./My%20Note.md", "sub/Other%20note.md",
               "../md/My%20Note.md", "/md/My%20Note.md", "100%25%20done.md", "caf%C3%A9.md", "cafe%CC%81.md",
               "My%20Note", "My%20Note.md#Heading", "plus+sign.md", "plus%2Bsign.md", "semi;colon.md", "semi%3Bcolon.md",
               "bad%ZZ.md", "mdshadow.md", "./mdshadow.md", "%28paren%29.md", "(paren).md", "my%20note.md",
               "a:b.md", "https://example.com/x.md", "#Heading", "../notes/alpha.md", "../notes/alpha",
               "na%C3%AFve%20idea.md", "My%20Note.md \"title\"", "sub/x9.md", "100%%20done.md",
               "My%20Note.md 'single'", "My%20Note.md (paren title)", "My%20Note.md\"glued\"") +
  ["![m](../att/img%20one.png)", "![m](img%20one.png)"], "G-markdown")
S("elsewhere/s3.md", M("My%20Note.md", "d1.md", "alpha.md", "../notes/alpha.md", "notes/alpha.md", "/notes/alpha.md",
                       "img%20one.png", "./alpha.md", "../d7.md", "d7.md"), "G-markdown-by-name")
S("md2/s.md", M("sub/x9.md", "x9.md", "./sub/x9.md") + W("sub/x9", "x9", "md2/sub/x9"), "G-markdown-prefix-trap")

# H aliases (must not resolve)
S("s0.md", W("Nick", "Other Name", "nick"), "H-alias")

# I attachments and dotted names
S("att/s.md", W("img one.png", "IMG ONE.PNG", "img one", "doc.pdf", "doc.pdf#page=2", "data.xyz", "photo.png",
                "att2/photo.png", "photo", "board.canvas", "board", "notes.v2", "notes.v2.md", "report.pdf", "Report.PDF") +
  ["![[img one.png]]", "![[photo.png|100]]", "![[doc.pdf#page=3]]"], "I-attachment")
S("s0.md", W("a.b", "a.b.md", "dot/a.b", "thing", "thing.png", "thing.md", "photo.png"), "I-dotted")

# links from notes in different folders to the same names (cross-check of source-folder preference)
for src in ["notes/s4.md", "dup/a/deep/s5.md", "t1/s6.md", "t1/bb/s7.md", "sfx/s8.md", "sfx/q/s9.md"]:
    S(src, W("d1", "d5", "sub/n6", "alpha"), "K-cross-folder")

SOURCES = sorted({c[0] for c in CASES})
FILES = {p: "md" for p in TARGETS_MD + SOURCES}
FILES.update({p: "bin" for p in TARGETS_BIN})
INVENTORY = sorted(unicodedata.normalize("NFC", p) for p in FILES)

TARGET_BODY = "# Heading\n\nText. ^blk\n\n## H\n\n### Sub\n\nMore.\n"


def build(root):
    root = Path(root)
    root.mkdir(parents=True)
    ob = root / ".obsidian"
    ob.mkdir()
    (ob / "app.json").write_text(json.dumps({"alwaysUpdateLinks": False, "newLinkFormat": "shortest",
                                             "useMarkdownLinks": False, "showUnsupportedFiles": True,
                                             "promptDelete": False}, indent=2))
    (ob / "core-plugins.json").write_text(json.dumps(["file-explorer", "backlink", "outgoing-link", "properties",
                                                      "switcher", "global-search"]))
    by_src = {}
    for s, l, _ in CASES:
        by_src.setdefault(s, []).append(l)
    for p, kind in FILES.items():
        disk = unicodedata.normalize("NFD", p) if p in NFD_ON_DISK else p
        f = root / disk
        f.parent.mkdir(parents=True, exist_ok=True)
        if kind == "bin":
            f.write_bytes(b"\x89PNG\r\n\x1a\n" if p.endswith(".png") else b"%PDF-1.4\n" if p.lower().endswith(".pdf")
                          else b"{\"nodes\":[],\"edges\":[]}" if p.endswith(".canvas") else b"bin\n")
        elif p in by_src:
            f.write_text("# s\n\n" + "\n\n".join(by_src[p]) + "\n", encoding="utf-8")
        elif p == "al/aliased.md":
            f.write_text("---\naliases:\n  - Nick\n  - Other Name\n---\n" + TARGET_BODY, encoding="utf-8")
        else:
            f.write_text(TARGET_BODY, encoding="utf-8")
    return root


if __name__ == "__main__":
    print(len(CASES), "cases,", len(INVENTORY), "files,", len(SOURCES), "sources")
