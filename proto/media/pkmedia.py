"""The Plainkeep Format 0.3 proposal for media, drawings, boards and data files, as a thin layer over
the pk2 prototype. Each rule below is one the 0.2 spec lacks; the tests show why each is needed.

  assets      non-Markdown files; a link with a file extension resolves to one by file name
  twins       an asset a record owns sits beside it, named <slug>.<ext> or <slug>-<n>.<ext>
  file        datatype: a link to an asset; file_sha256, when present, seals a captured original
  sealed      sections that never change after capture; sha256 covers only them
  derived     properties and sections a process may rewrite; on merge either side is fine
  kind scope  "price: number @product": a property valid only for some kinds
  anchors     [[slug#^id]] targets a line ending in ^id (Obsidian block reference)
  suffixes    a type may allow one dotted suffix in slugs (drawing: .excalidraw)
  parts       readers for twin formats contribute links and text (JSON Canvas, tldraw, SQLite)
  conflicts   <slug>--conflict-<replica>-<yyyymmddthhmm>, which is a valid slug
"""
import hashlib
import json
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pk2"))
import pk2  # noqa: E402

OBSIDIAN_EXT = {"md", "base", "canvas", "avif", "bmp", "gif", "jpeg", "jpg", "png", "svg", "webp", "flac", "m4a",
                "mp3", "ogg", "wav", "webm", "3gp", "mkv", "mov", "mp4", "ogv", "pdf"}
IMAGE_EXT = {"avif", "bmp", "gif", "jpeg", "jpg", "png", "svg", "webp"}
MEDIA_TYPE = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "pdf": "application/pdf",
              "mp4": "video/mp4", "m4a": "audio/mp4", "sqlite": "application/vnd.sqlite3"}
SLUG = re.compile(r"^[a-z0-9-]+$")  # PKF 0.2 §7.1: lowercase letters, digits, hyphens
ANCHOR = re.compile(r"\s\^([A-Za-z0-9-]+)\s*$", re.M)
SIDES = {"top", "right", "bottom", "left"}


def anchors(body):
    """Block anchors of a body; fenced blocks are opaque (PKF 0.3)."""
    return ANCHOR.findall(pk2.blank_fences(body))


def sha_bytes(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def section(body, name):
    out, on = [], False
    for ln, fenced in pk2.fenced_lines(body):
        if not fenced and (ln.startswith("# ") or ln.startswith("## ")):
            on = ln.startswith("## ") and ln[3:].strip().lower() == name.lower()
            continue
        if on:
            out.append(ln)
    return "\n".join(out).strip()


def has_section(body, name):
    return any(not fenced and ln.startswith("## ") and ln[3:].strip().lower() == name.lower()
               for ln, fenced in pk2.fenced_lines(body))


ABSENT = "\x00absent"
ASSET_REF = re.compile(r"(!?\[\[)([^\]|#]+?\.([A-Za-z0-9]+))((?:[#|][^\]]*)?\]\])")


def seal(body, names, resolve=lambda name: None):
    """PKF 0.3 seal: the named sections, in order; a missing section is hashed as missing; every link to
    a file inside them is replaced by that file's sha256, so renaming a file keeps the seal and
    swapping its bytes breaks it."""
    parts = []
    for n in names:
        if not has_section(body, n):
            parts.append(f"{n}\n{ABSENT}")
            continue

        def ref(m):
            if m.group(3).lower() == "md":
                return m.group(0)
            h = resolve(m.group(2).strip())
            return m.group(1) + (f"sha256:{h}" if h else m.group(2)) + m.group(4)
        parts.append(f"{n}\n" + ASSET_REF.sub(ref, section(body, n)))
    return hashlib.sha256("\n\x00\n".join(parts).encode()).hexdigest()


def wikilinks(text):
    return [(m.group(1).strip(), (m.group(2) or "").strip() or None) for m in pk2.LINK.finditer(pk2.strip_code(text))]


def slug_02(slug):
    return bool(SLUG.match(slug)) and len(slug) <= 80


# ---------------------------------------------------------------- part readers (engine modules)
def read_canvas(path):
    j = json.loads(Path(path).read_text(encoding="utf-8"))
    links, text, errors, ids = [], [], [], set()
    need = {"text": "text", "file": "file", "link": "url"}
    for n in j.get("nodes", []):
        for k in ("id", "type", "x", "y", "width", "height"):
            if k not in n:
                errors.append(f"node missing {k}")
        if n.get("id") in ids:
            errors.append(f"duplicate node id {n.get('id')}")
        ids.add(n.get("id"))
        t = n.get("type")
        if t in need and need[t] not in n:
            errors.append(f"{t} node {n.get('id')} missing {need[t]}")
        if t not in ("text", "file", "link", "group"):
            errors.append(f"unknown node type {t}")
        if t == "file":
            links.append((n["file"], (n.get("subpath") or "").lstrip("#") or None))
        if t == "text":
            text.append(n["text"])
            links += wikilinks(n["text"])
        if t == "group" and n.get("label"):
            text.append(n["label"])
        if t == "link":
            text.append(n["url"])
    for e in j.get("edges", []):
        if e.get("fromNode") not in ids or e.get("toNode") not in ids:
            errors.append(f"edge {e.get('id')} points at a missing node")
        for s in ("fromSide", "toSide"):
            if s in e and e[s] not in SIDES:
                errors.append(f"edge {e.get('id')} bad {s}")
        if e.get("label"):
            text.append(e["label"])
    return {"links": links, "text": "\n".join(text), "errors": errors, "meta": {"nodes": len(ids)}}


def read_tldr(path):
    j = json.loads(Path(path).read_text(encoding="utf-8"))
    text = []

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "text" and isinstance(v, str):
                    text.append(v)
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    for r in j.get("records", []):
        if r.get("typeName") == "shape":
            walk(r.get("props", {}))
    t = "\n".join(text)
    errors = [] if "tldrawFileFormatVersion" in j else ["not a .tldr file"]
    return {"links": wikilinks(t), "text": t, "errors": errors, "meta": {"shapes": len(text)}}


def read_sqlite(path):
    con = sqlite3.connect(f"file:{Path(path)}?mode=ro&immutable=1", uri=True)
    try:
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        schema = [f"{t}({', '.join(c[1] for c in con.execute(f'PRAGMA table_info({t})'))})" for t in tables]
    except sqlite3.DatabaseError as e:
        return {"links": [], "text": "", "errors": [f"not a readable SQLite database: {e}"], "meta": {}}
    finally:
        con.close()
    return {"links": [], "text": "\n".join(schema), "errors": [], "meta": {"tables": tables, "schema": schema}}


PART_READERS = {"canvas": read_canvas, "tldr": read_tldr, "sqlite": read_sqlite}


# ---------------------------------------------------------------- the vault, 0.3 view
class Vault:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.v = pk2.Vault(self.root)
        self.recs = self.v.recs
        self.cross_dupes = []
        for r in self.extra_records():  # records kept somewhere other than Markdown files
            if r.slug in self.recs:     # never let one encoding silently hide the other
                self.cross_dupes.append((r.slug, self.recs[r.slug].rel, r.rel))
                continue
            self.recs[r.slug] = r
        self.contracts = {}
        for p in (self.root / "types").glob("*.md"):
            fm, body = pk2.split_doc(p.read_text(encoding="utf-8"))
            if fm.get("type") == "type":
                self.contracts[fm["name"]] = fm
        self.alias = {}
        for r in self.recs.values():
            for a in pk2.as_list(r.fm.get("aliases")):
                self.alias[str(a).lower()] = r
        self.assets, self.asset_dupes = {}, []
        for p in sorted(self.root.rglob("*")):
            rel = p.relative_to(self.root)
            if not p.is_file() or p.suffix == ".md" or any(x.startswith(".") for x in rel.parts):
                continue
            k = p.name.lower()
            if k in self.assets:
                self.asset_dupes.append((k, self.assets[k], rel.as_posix()))
            self.assets[k] = rel.as_posix()
        self.by_path = {r.rel.lower(): r for r in self.recs.values()}
        self._parts = {}

    def extra_records(self):
        return []

    # -- contracts
    def contract(self, r):
        return self.contracts.get(r.type, {})

    def props(self, r):
        """{name: (datatype, kinds or None)} from "name: datatype @kind,kind"."""
        out = {}
        for d in pk2.as_list(self.contract(r).get("properties")):
            name, _, rest = str(d).partition(":")
            dtype, _, scope = rest.strip().partition("@")
            out[name.strip()] = (dtype.strip(), {k.strip() for k in scope.split(",")} if scope else None)
        return out

    # -- resolution
    def resolve(self, target):
        t = target.strip()
        low = t.lower()
        if low.endswith(".md") and low in self.by_path:
            return "record", self.by_path[low]
        base = low.split("/")[-1].removesuffix(".md")
        r = self.recs.get(base) or self.alias.get(base)
        if r:
            return "record", r
        if low in {a.lower() for a in self.assets.values()}:
            return "asset", next(a for a in self.assets.values() if a.lower() == low)
        if base in self.assets:
            return "asset", self.assets[base]
        return None, None

    def parts(self, r):
        """Assets this record owns: twins by name, plus whatever its file properties point at."""
        if r.slug in self._parts:
            return self._parts[r.slug]
        folder = Path(r.rel).parent.as_posix()
        stem = r.slug
        out = []
        for name, rel in self.assets.items():
            if Path(rel).parent.as_posix() != folder:
                continue
            if name.startswith(stem + ".") or re.match(re.escape(stem) + r"-\d+\.", name):
                out.append(rel)
        for k, (dtype, _) in self.props(r).items():
            if dtype == "file":
                kind, a = self.resolve(pk2.link_target(r.fm.get(k) or "") or "") if r.fm.get(k) else (None, None)
                if kind == "asset" and a not in out:
                    out.append(a)
        self._parts[r.slug] = sorted(out)
        return self._parts[r.slug]

    def read_part(self, rel):
        f = PART_READERS.get(rel.rsplit(".", 1)[-1].lower())
        return f(self.root / rel) if f else None

    def links(self, r):
        """(target, anchor, where) for body, header and part links."""
        out = [(t, a, "body") for t, a in wikilinks(r.body)]
        for k, val in r.fm.items():
            for x in pk2.as_list(val):
                for t, a in wikilinks(str(x)):
                    out.append((t, a, f"header:{k}"))
        for p in self.parts(r):
            got = self.read_part(p)
            if got:
                out += [(t, a, f"part:{p}") for t, a in got["links"]]
        return out

    def backlinks(self, slug):
        hits = set()
        for r in self.recs.values():
            for t, _, _ in self.links(r):
                kind, x = self.resolve(t)
                if kind == "record" and x.slug == slug and r.slug != slug:
                    hits.add(r.slug)
        return hits

    def search(self, query, k=5):
        class Doc:
            def __init__(s, r, extra):
                s.rec, s.fm, s.title, s.body = r, r.fm, r.title, r.body + "\n" + extra
        docs = []
        for r in self.recs.values():
            extra = "\n".join((self.read_part(p) or {}).get("text", "") for p in self.parts(r))
            docs.append(Doc(r, extra))
        return [d.rec.slug for _, d in pk2.Index(docs).search(query, k)]

    def card_image(self, r):
        """What a grid view shows for a card: its own image, its thumbnail, or its first embedded image."""
        for k in ("file", "thumbnail"):
            t = pk2.link_target(r.fm.get(k) or "") if r.fm.get(k) else None
            if t and t.rsplit(".", 1)[-1] in IMAGE_EXT:
                return self.resolve(t)[1]
        for t, _ in wikilinks(r.body):
            if t.rsplit(".", 1)[-1].lower() in IMAGE_EXT:
                return self.resolve(t)[1]
        return None

    # -- saved views: the subset of Obsidian Bases filters a Smart Space needs
    def space(self, slug):
        r = self.recs[slug]
        m = re.search(r"```base\n(.*?)```", r.body, re.S)
        if not m:
            raise ValueError(f"{slug} has no base block")
        block = m.group(1)
        flt = block.split("views:")[0]
        mode = "or" if re.search(r"^\s+or:", flt, re.M) else "and"
        exprs = [x.strip() for x in re.findall(r"^\s+- (.+)$", flt, re.M)]

        def atom(a, rec):
            a = a.strip()
            m1 = re.match(r'^(?:note\.)?([\w-]+)\s*(==|!=)\s*"([^"]*)"$', a)
            if m1:
                got = str(rec.fm.get(m1.group(1), ""))
                return (got == m1.group(3)) == (m1.group(2) == "==")
            m2 = re.match(r'^file\.(inFolder|hasTag)\("([^"]*)"\)$', a)
            if m2 and m2.group(1) == "inFolder":
                return rec.rel.startswith(m2.group(2).rstrip("/") + "/")
            if m2:
                return m2.group(2) in pk2.as_list(rec.fm.get("tags"))
            raise ValueError(f"unsupported filter: {a}")

        def ok(rec):
            res = [any(atom(x, rec) for x in e.split("||")) for e in exprs]
            return all(res) if mode == "and" else any(res)
        return {r.slug for r in self.recs.values() if r.type != "type" and ok(r)}


# ---------------------------------------------------------------- lint: what 0.3 adds to 0.2
def lint(vault):
    E, W = [], []
    V = vault
    for slug, a, b in getattr(V, "cross_dupes", []):
        E.append(("duplicate-across-encodings", b, f"{slug} is also {a}"))
    for name, a, b in V.asset_dupes:
        E.append(("duplicate-asset-name", b, f"{a} has the same name"))
    owned = set()
    for r in V.recs.values():
        if r.type in ("type",):
            continue
        c = V.contract(r)
        sfx = [s.lower() for s in pk2.as_list(c.get("suffixes"))]
        base = r.slug
        for s in sfx:
            base = base.removesuffix("." + s)
        if not slug_02(base):
            E.append(("bad-slug", r.rel, r.slug))
        for t, anchor, where in V.links(r):
            kind, x = V.resolve(t)
            if kind is None:
                E.append(("broken-link", r.rel, f"{t} ({where})"))
                continue
            if kind == "asset":
                owned.add(x)
            if kind == "record" and anchor:
                if anchor.startswith("^"):
                    if anchor[1:] not in anchors(x.body):
                        E.append(("broken-anchor", r.rel, f"{t}#{anchor}"))
                elif pk2.norm_heading(anchor) not in x.headings():
                    E.append(("broken-heading", r.rel, f"{t}#{anchor}"))
        for p in V.parts(r):
            owned.add(p)
            got = V.read_part(p)
            for e in (got or {}).get("errors", []):
                E.append(("bad-part", p, e))
        kind = r.fm.get("kind")
        for k, (dtype, kinds) in V.props(r).items():
            if k not in r.fm:
                continue
            val = r.fm[k]
            if kinds and kind not in kinds:
                E.append(("property-not-for-kind", r.rel, f"{k} is only for {sorted(kinds)}"))
            if dtype == "number" and not re.match(r"^-?\d+(\.\d+)?$", str(val)):
                E.append(("bad-number", r.rel, k))
            if dtype == "date" and not re.match(r"^\d{4}-\d{2}-\d{2}$", str(val)):
                E.append(("bad-date", r.rel, k))
            if dtype == "file":
                ak, a = V.resolve(pk2.link_target(str(val)) or "")
                if ak != "asset":
                    E.append(("file-not-asset", r.rel, f"{k}: {val}"))
                elif k == "file":
                    if r.fm.get("file_sha256") and r.fm["file_sha256"] != sha_bytes(V.root / a):
                        E.append(("file-changed", r.rel, a))
                    if Path(a).parent != Path(r.rel).parent or not Path(a).name.lower().startswith(r.slug):
                        W.append(("not-a-twin", r.rel, a))
                    mt = MEDIA_TYPE.get(a.rsplit(".", 1)[-1].lower())
                    if r.fm.get("media_type") and mt and r.fm["media_type"] != mt:
                        E.append(("media-type-mismatch", r.rel, f"{r.fm['media_type']} vs {mt}"))
        if r.fm.get("sha256"):
            names = pk2.as_list(r.fm.get("sealed")) or pk2.as_list(c.get("sealed"))

            def resolve(name):
                a = V.assets.get(name.lower())
                return sha_bytes(V.root / a) if a else None
            if r.fm["sha256"] != seal(r.body, names, resolve):
                E.append(("sealed-changed", r.rel, ", ".join(names)))
        elif any(has_section(r.body, s) for s in pk2.as_list(c.get("sealed"))):
            E.append(("sealed-without-hash", r.rel, ""))
        if r.type == "map" and r.fm.get("kind") == "space":
            try:
                V.space(r.slug)
            except ValueError as ex:
                E.append(("bad-space", r.rel, str(ex)))
    for name, rel in V.assets.items():
        ext = name.rsplit(".", 1)[-1]
        if ext not in OBSIDIAN_EXT:
            W.append(("needs-plugin", rel, f".{ext} does not open in Obsidian without a plugin"))
        if rel not in owned:
            W.append(("orphan-asset", rel, "no record links or owns it"))
    return E, W


# ---------------------------------------------------------------- engine operations the tests exercise
def rename(V, old, new):
    """Rename a record and its twins together; rewrite every link to a moved asset; keep the old slug."""
    r = V.recs[old]
    folder = r.path.parent
    moves = {}
    for rel in V.parts(r):
        p = V.root / rel
        if p.parent == folder and p.name.lower().startswith(old):
            moves[p.name] = new + p.name[len(old):]
    for a, b in moves.items():
        (folder / a).rename(folder / b)
    for p in V.root.rglob("*.md"):
        if any(x.startswith(".") for x in p.relative_to(V.root).parts):
            continue
        s = p.read_text(encoding="utf-8")
        t = s
        for a, b in moves.items():
            t = re.sub(r"\[\[" + re.escape(a), "[[" + b, t, flags=re.I)
        if t != s:
            p.write_text(t, encoding="utf-8")
    for p in V.root.rglob("*.canvas"):
        j = json.loads(p.read_text(encoding="utf-8"))
        changed = False
        for n in j.get("nodes", []):
            f = n.get("file", "")
            fp = Path(f)
            if n.get("type") == "file" and (V.root / fp.parent) == folder and fp.name in moves:
                n["file"] = (fp.parent / moves[fp.name]).as_posix()
                changed = True
            if n.get("type") == "file" and f == r.rel:
                n["file"] = (Path(r.rel).parent / f"{new}.md").as_posix()
                changed = True
        if changed:
            p.write_text(json.dumps(j, indent=1), encoding="utf-8")
    fm, body = pk2.split_doc(r.path.read_text(encoding="utf-8"))
    fm["aliases"] = pk2.as_list(fm.get("aliases")) + [old]
    r.path.unlink()
    (folder / f"{new}.md").write_text(pk2.dump_fm(fm) + "\n" + body.lstrip("\n"), encoding="utf-8")
    return moves


def merge_header(base, ours, theirs, derived, ours_replica, theirs_replica):
    """Per-key three-way merge (PKF 0.2 §18.3) plus the 0.3 rule: a derived key never conflicts."""
    out, conflicts = {}, []
    for k in sorted(set(base) | set(ours) | set(theirs)):
        b, o, t = base.get(k), ours.get(k), theirs.get(k)
        if o == t or t == b:
            out[k] = o
        elif o == b:
            out[k] = t
        elif k in derived:
            out[k] = t if theirs_replica > ours_replica else o
        else:
            out[k] = o
            conflicts.append(k)
    return {k: v for k, v in out.items() if v is not None}, conflicts


def binary_conflict(V, slug, their_bytes, replica, stamp):
    """Both copies changed an owned binary: keep ours, write theirs as a sibling asset and record."""
    r = V.recs[slug]
    a = V.resolve(pk2.link_target(r.fm["file"]))[1]
    ext = a.rsplit(".", 1)[-1]
    cslug = f"{slug}--conflict-{replica}-{stamp}".lower()
    asset = r.path.parent / f"{cslug}.{ext}"
    asset.write_bytes(their_bytes)
    fm = dict(r.fm)
    fm.update({"id": "pk_" + hashlib.sha256(cslug.encode()).hexdigest()[:12],
               "title": f"{r.title} (conflict copy from {replica})", "file": f"[[{cslug}.{ext}]]",
               "conflict_of": f"[[{slug}]]"})
    if "file_sha256" in fm:  # a sealed original keeps its seal; a working file has none
        fm["file_sha256"] = hashlib.sha256(their_bytes).hexdigest()
    (r.path.parent / f"{cslug}.md").write_text(pk2.dump_fm(fm) + "\n" + r.body.lstrip("\n"), encoding="utf-8")
    return cslug
