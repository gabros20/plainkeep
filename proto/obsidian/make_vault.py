#!/usr/bin/env python3
"""Regenerate the Obsidian compatibility-oracle test vault.

    python3 make_vault.py [vault_dir]      (default: <scratchpad>/obsidian-oracle-vault)

Writes fixtures for cases 1-9 (see REPORT.md) and installs the pk-oracle plugin. Existing vault content is
replaced, except .obsidian/workspace*.json and installed community plugins other than pk-oracle.
Excalidraw fixtures (case 5) are written by drive.py once the plugin's native format is known.
"""
import json
import shutil
import sqlite3
import struct
import sys
import unicodedata
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "kernel"))
import codec  # noqa: E402

SP = "/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad"
DEFAULT = Path(SP) / "obsidian-oracle-vault"


def png(path, rgb):
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes(rgb) * 8 for _ in range(8))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)) +
                     chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def w(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="")
    return p


def note(root, rel, header, body):
    """Header lines are written verbatim (hand-written, possibly non-canonical)."""
    w(root, rel, "---\n" + "\n".join(header) + "\n---\n\n" + body.strip("\n") + "\n")


TYPES = {
    "note": "notes", "record": "records", "archivednote": "archive", "drawing": "drawings",
}


def build(root):
    root = Path(root)
    for child in list(root.iterdir()) if root.exists() else []:
        if child.name == ".obsidian":
            continue
        if child.name == ".pk":                     # keep the oracle's own job/out folders
            for sub in child.iterdir():
                if sub.name != "oracle":
                    shutil.rmtree(sub) if sub.is_dir() else sub.unlink()
            continue
        shutil.rmtree(child) if child.is_dir() else child.unlink()
    root.mkdir(parents=True, exist_ok=True)

    # ---- .obsidian config
    ob = root / ".obsidian"
    ob.mkdir(exist_ok=True)
    (ob / "app.json").write_text(json.dumps({"alwaysUpdateLinks": True, "newLinkFormat": "shortest", "useMarkdownLinks": False,
                                             "showUnsupportedFiles": True}, indent=2))
    (ob / "core-plugins.json").write_text(json.dumps(
        ["file-explorer", "global-search", "switcher", "graph", "backlink", "canvas", "outgoing-link", "tag-pane",
         "properties", "page-preview", "bases", "command-palette", "editor-status", "file-recovery"], indent=2))
    cp = ob / "community-plugins.json"
    have = json.loads(cp.read_text()) if cp.exists() else []
    cp.write_text(json.dumps(sorted(set(have) | {"pk-oracle"}), indent=2))
    plug = ob / "plugins" / "pk-oracle"
    plug.mkdir(parents=True, exist_ok=True)
    for f in ("main.js", "manifest.json"):
        shutil.copy(HERE / "pk-oracle" / f, plug / f)

    # ---- type contracts (so proto/media/pkmedia.py can load the vault)
    for t, coll in TYPES.items():
        w(root, f"types/{t}.md", f"---\ntype: type\nname: {t}\ncollection: {coll}\npath: \"{{slug}}\"\nproperties: [aliases, tags]\n---\nFixture type.\n")

    # ---- assets
    (root / "attachments").mkdir(exist_ok=True)
    png(root / "attachments" / "photo.png", (200, 30, 30))
    png(root / "attachments" / "photo-2.png", (30, 200, 30))
    db = root / "vault.sqlite"
    con = sqlite3.connect(db)
    con.execute("create table t(a)")
    con.execute("insert into t values (1)")
    con.commit()
    con.close()

    # ---- notes (link targets)
    body_a = "# Note A\n\n## Heading\n\nSome text under the heading.\n\nA block line. ^block\n"
    for slug, title in (("note-a", "Note A"), ("note-b", "Note B")):
        note(root, f"notes/{slug}.md", ["type: note", f"id: pk_{slug.replace('-', '')}000", f"title: {title}"],
             body_a.replace("Note A", title))
    for rel, typ, ident in (("notes/alpha.md", "note", "pk_alphanotes0001"), ("archive/alpha.md", "archivednote", "pk_alphaarch0001")):
        hdr = ["type: " + typ, "id: " + ident, "title: Alpha (" + rel.split("/")[0] + ")"]
        if rel.startswith("notes"):
            hdr.append("aliases: [first-alpha]")
        note(root, rel, hdr, "# Alpha\n\n## Heading\n\nText.\n\nA block line. ^block\n")

    note(root, "notes/zeta.md", ["type: note", "id: pk_zeta00000001", "title: Zeta", "aliases: [old-zeta]"], "# Zeta\n")
    # ---- case 3: every link form, from two different folders
    forms = """
# Links from {where}

- plain: [[alpha]]
- upper: [[ALPHA]]
- label: [[alpha|x]]
- heading: [[alpha#Heading]]
- block: [[alpha#^block]]
- with ext: [[alpha.md]]
- path: [[notes/alpha]]
- archive path: [[archive/alpha]]
- alias: [[first-alpha]]
- alias of a unique record: [[old-zeta]]
- note-a heading: [[note-a#Heading]]
- missing heading: [[note-a#Nope]]
- note-b: [[note-b]]
- embed image: ![[photo.png]]
- link image: [[photo-2.png]]
- missing note: [[missing]]
- missing image: ![[missing.png]]
- md link: [md](note-a.md)
- in code: `[[in-code]]`

```
[[in-fence]]
```
"""
    note(root, "notes/links-notes.md", ["type: note", "id: pk_linksnotes001", "title: Links from notes"], forms.format(where="notes"))
    note(root, "archive/links-archive.md", ["type: archivednote", "id: pk_linksarch0001", "title: Links from archive"],
         forms.format(where="archive"))

    # ---- case 1/2: header fixtures
    nfd = unicodedata.normalize("NFD", "Café Ünï")
    hand = [
        "type: record",
        "id: pk_header0000001",
        f"title: {nfd}",
        "created: 2026-11-26",
        "at: 2026-11-26T10:00:00Z",
        "price: 12.50",
        "n: 12345678901234567890",
        'code: "007"',
        "flag: true",
        "off: false",
        "due:",
        "tags: [a, b]",
        "authors:",
        "  - Ann",
        "  - Bob",
        'source: "[[note-a]]"',
        'related: ["[[note-a]]", "[[note-b]]"]',
        'yes: "yes"',
        'sci: "1e3"',
        'colon: "a: b"',
    ]
    note(root, "records/rec-header.md", hand, "# Header fixture\n\nBody text with [[note-b]].\n")
    hdr, body = codec.parse("\n".join(["---"] + hand + ["---", "", "# Header fixture", "", "Body text with [[note-b]].", ""]))
    w(root, "records/rec-canon.md", codec.canonical({**hdr, "id": "pk_canon0000001"}, body))

    # ---- case 6: records for Bases
    rows = [
        ("rec-01", "9.99", "12345678901234567890", "2026-11-20", "[a, b]"),
        ("rec-02", "12.50", "12345678901234567891", "2026-11-26", "[b]"),
        ("rec-03", "100", "9007199254740993", "2026-12-01", "[a]"),
        ("rec-04", "2.5", "9007199254740992", "", "[c]"),
        ("rec-05", "12.5", "5", "2026-11-26T10:00:00Z", "[a, c]"),
    ]
    for slug, price, n, due, tags in rows:
        note(root, f"records/{slug}.md",
             ["type: record", f"id: pk_{slug.replace('-', '')}000", f"title: {slug}", f"due: {due}".rstrip(), f"n: {n}",
              f"price: {price}", f"tags: {tags}"], f"Row {slug}.")
    note(root, "records/other-note.md", ["type: note", "id: pk_othernote0001", "title: Other", "tags: [a]", "price: 1"], "Not a record.")
    note(root, "_open/rec-open.md", ["type: record", "id: pk_recopen00001", "title: Checked out", "due: 2026-11-26", "n: 1", "price: 1", "tags: [a]"],
         "A checkout of a table row.")
    note(root, ".pk/should-not-index.md", ["type: note", "id: pk_dotpk0000001", "title: dot folder"], "x")
    w(root, "records/records.base", """filters:
  and:
    - note.type == "record"
views:
  - type: table
    name: "all by price"
    order:
      - file.name
      - price
      - n
      - due
      - tags
    sort:
      - property: price
        direction: ASC
  - type: table
    name: "tag a"
    filters:
      and:
        - file.hasTag("a")
    order:
      - file.name
      - tags
  - type: table
    name: "tags contains b"
    filters:
      and:
        - 'tags.contains("b")'
    order:
      - file.name
      - tags
  - type: table
    name: "by n desc"
    order:
      - file.name
      - n
    sort:
      - property: n
        direction: DESC
  - type: table
    name: "due since 2026-11-25"
    filters:
      and:
        - 'due >= date("2026-11-25")'
    order:
      - file.name
      - due
    sort:
      - property: due
        direction: ASC
""")
    w(root, "notes/note-a.base", """filters:
  and:
    - file.name == "note-a"
views:
  - type: table
    name: "note-a"
    order:
      - file.name
""")
    w(root, "notes/links-to-a.base", """filters:
  and:
    - 'file.hasLink(link("note-a"))'
views:
  - type: table
    name: "links to note-a"
    order:
      - file.name
""")

    # ---- case 7: files that reference note-a and photo.png
    note(root, "notes/refs.md", ["type: note", "id: pk_refs00000001", "title: Refs", 'source: "[[note-a]]"', 'related: ["[[note-a]]", "[[note-b]]"]'],
         "# Refs\n\n[[note-a]] and [[note-a#Heading]] and [[note-a|shown]] and [[note-a#^block]]\n\n![[photo.png]]\n\n[md](note-a.md)\n")

    # ---- case 4: canvas
    canvas = {
        "nodes": [
            {"id": "n1file0000000001", "type": "file", "file": "notes/note-a.md", "x": 0, "y": 0, "width": 300, "height": 200},
            {"id": "n2image000000002", "type": "file", "file": "attachments/photo.png", "x": 400, "y": 0, "width": 200, "height": 200},
            {"id": "n3subpath0000003", "type": "file", "file": "notes/note-b.md", "subpath": "#Heading", "x": 0, "y": 300, "width": 300, "height": 200,
             "pk": {"kept": "node-level unknown key"}},
            {"id": "n4text00000000004", "type": "text", "text": "mentions [[note-a]] and [[alpha]]", "x": 400, "y": 300, "width": 300, "height": 100},
            {"id": "n5link00000000005", "type": "link", "url": "https://example.com", "x": 800, "y": 0, "width": 300, "height": 200},
            {"id": "n6group0000000006", "type": "group", "label": "Group", "x": -50, "y": -50, "width": 700, "height": 600},
        ],
        "edges": [{"id": "e1000000000000001", "fromNode": "n1file0000000001", "toNode": "n4text00000000004", "fromSide": "bottom", "toSide": "top"}],
        "pk": {"id": "pk_board0000001", "note": "top-level unknown key"},
    }
    note(root, "notes/board.md", ["type: note", "id: pk_board0000001", "title: Board"], "# Board\n\nOwner of [[board.canvas]].\n")
    w(root, "notes/board.canvas", json.dumps(canvas, indent="\t") + "\n")

    # ---- case 5: an Excalidraw drawing with PKF keys (the plugin's own Markdown format, uncompressed json)
    write_drawing(root)

    # ---- case 8: live-editor notes
    for n in ("live-a", "live-b", "live-c", "live-d", "live-e"):
        note(root, f"notes/{n}.md", ["type: note", f"id: pk_{n.replace('-', '')}0001", f"title: {n}"], "# Live\n\nLine one.\nLine two.\n")
    w(root, "README.md", "# oracle vault\n\nGenerated by proto/obsidian/make_vault.py. Do not edit by hand.\n")


def write_drawing(root):
    sys.path.insert(0, str(HERE.parent / "media"))
    sys.path.insert(0, str(HERE.parent / "pk2"))
    import pkmedia
    scene = {"type": "excalidraw", "version": 2, "source": "https://excalidraw.com", "elements": [
        {"id": "rect0001", "type": "rectangle", "x": 0, "y": 0, "width": 200, "height": 100, "angle": 0, "strokeColor": "#1e1e1e",
         "backgroundColor": "transparent", "fillStyle": "solid", "strokeWidth": 2, "strokeStyle": "solid", "roughness": 1, "opacity": 100,
         "groupIds": [], "frameId": None, "index": "a0", "roundness": {"type": 3}, "seed": 1, "version": 1, "versionNonce": 1,
         "isDeleted": False, "boundElements": None, "updated": 1, "link": None, "locked": False},
        {"id": "txt00001", "type": "text", "x": 10, "y": 150, "width": 120, "height": 25, "angle": 0, "strokeColor": "#1e1e1e",
         "backgroundColor": "transparent", "fillStyle": "solid", "strokeWidth": 2, "strokeStyle": "solid", "roughness": 1, "opacity": 100,
         "groupIds": [], "frameId": None, "index": "a1", "roundness": None, "seed": 2, "version": 1, "versionNonce": 2, "isDeleted": False,
         "boundElements": None, "updated": 1, "link": None, "locked": False, "text": "see [[note-a]]", "rawText": "see [[note-a]]",
         "fontSize": 20, "fontFamily": 5, "textAlign": "left", "verticalAlign": "top", "containerId": None,
         "originalText": "see [[note-a]]", "autoResize": True, "lineHeight": 1.25}],
        "appState": {"gridSize": None, "viewBackgroundColor": "#ffffff"}, "files": {}}
    body = ("## Notes\n\nOur own section. It mentions [[note-a]]. ^anchor\n\n"
            "==⚠  Switch to EXCALIDRAW VIEW in the MORE OPTIONS menu of this document. ⚠==\n\n"
            "## Text Elements\nsee [[note-a]] ^txt00001\n\n%%\n## Drawing\n```json\n" + json.dumps(scene) + "\n```\n%%\n")
    hdr = {"type": "drawing", "id": "pk_sketch0000001", "title": "Sketch", "tags": ["excalidraw", "sketch"], "excalidraw-plugin": "parsed",
           "sealed": ["Notes"], "custom-key": "kept?", "rank": codec.Num("3")}
    hdr["sha256"] = pkmedia.seal(body, ["Notes"], lambda name: None)
    w(root, "drawings/sketch.excalidraw.md", codec.canonical(hdr, body))


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else DEFAULT)
    print("built", sys.argv[1] if len(sys.argv) > 1 else DEFAULT)
