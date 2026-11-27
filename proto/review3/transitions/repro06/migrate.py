"""D12: type-rename migration as a resumable plan: dependency scan, rollback snapshot, write fence, verify."""
import hashlib
import json
import os
import posixpath
import re
import shutil
from pathlib import Path
from urllib.parse import quote, unquote

import names
from fences import fenced_lines, mask_code

SKIP_DIRS = {".plainkeep", ".git"}
WIKI = re.compile(r"(!?\[\[)([^\]|#\n]+)((?:#[^\]|\n]*)?(?:\|[^\]\n]*)?)(\]\])")
MDLINK = re.compile(r"(\]\()(<?)([^)\s>]+)(>?)((?:\s+\"[^\"]*\")?\))")


class Rename:
    def __init__(self, old_type="map", new_type="hub", old_coll="maps", new_coll="hubs"):
        self.ot, self.nt, self.oc, self.nc = old_type, new_type, old_coll, new_coll
        self.slugs = {old_type: new_type, old_coll: new_coll}  # bare slugs that change (type contract, collection hub)

    def move_path(self, rel):
        if rel == f"types/{self.ot}.md":
            return f"types/{self.nt}.md"
        if rel.startswith(self.oc + "/"):
            rest = rel[len(self.oc) + 1:]
            if rest == self.oc + ".md":
                rest = self.nc + ".md"
            return f"{self.nc}/{rest}"
        return rel


# ---- file classification ------------------------------------------------------------------------------
def glob_re(g):
    out, i = "", 0
    while i < len(g):
        if g.startswith("**/", i):
            out += "(?:.*/)?"; i += 3
        elif g.startswith("**", i):
            out += ".*"; i += 2
        elif g[i] == "*":
            out += "[^/]*"; i += 1
        elif g[i] == "?":
            out += "[^/]"; i += 1
        else:
            out += re.escape(g[i]); i += 1
    return re.compile("^" + out + "$")


def parse_flow_list(v):
    v = v.strip()
    assert v.startswith("[") and v.endswith("]")
    return [x.strip().strip('"').strip("'") for x in re.findall(r'"[^"]*"|\'[^\']*\'|[^,\[\]]+', v[1:-1]) if x.strip()]


def header_of(text):
    if not text.startswith("---\n"):
        return None, 0
    j = text.find("\n---", 3)
    if j < 0:
        return None, 0
    end = j + 4
    return text[:end], end


def header_get(text, key):
    h, _ = header_of(text)
    if h is None:
        return None
    m = re.search(rf"^{re.escape(key)}:[ \t]*(.*)$", h, re.M)
    return m.group(1).strip() if m else None


def unmanaged_globs(root):
    t = (Path(root) / "plainkeep/vault.md").read_text(encoding="utf-8")
    v = header_get(t, "unmanaged")
    return parse_flow_list(v) if v else []


RESERVED = ("types/", "plainkeep/", "attachments/")


def validate_unmanaged(globs):
    errs = []
    for g in globs:
        if g.startswith(RESERVED) or g in ("Home.md", "**", "**/*.md"):
            errs.append(("unmanaged-overlaps-reserved", g))
    return errs


def all_files(root):
    root = Path(root)
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
        for f in sorted(fn):
            yield (Path(dp) / f).relative_to(root).as_posix()


def classify(rel, globs):
    if rel.endswith(".md"):
        if any(glob_re(g).match(rel) for g in globs):
            return "unmanaged"
        return "record"
    if rel.endswith(".base"):
        return "base"
    if rel.endswith(".canvas"):
        return "canvas"
    return "other"


def check_records(root):
    """PKF 3.3: every .md outside the unmanaged scope must be a record (header with type) or it is an error."""
    globs, errs = unmanaged_globs(root), []
    for rel in all_files(root):
        if classify(rel, globs) == "record":
            t = (Path(root) / rel).read_text(encoding="utf-8")
            if not header_get(t, "type"):
                errs.append(("not-a-record", rel))
    return errs


# ---- rewrite engine (shared by scan and apply, so scan == what apply changes) ---------------------------
def rewrite_wikilinks(text, mask, ctx, rel, refs, hend, edits):
    for m in WIKI.finditer(mask):
        pre, tgt, frag, post = m.group(1), m.group(2), m.group(3), m.group(4)
        raw = text[m.start():m.end()]
        pre, tgt, frag, post = (raw[: len(pre)], raw[len(pre): len(pre) + len(tgt)], raw[len(pre) + len(tgt): len(raw) - 2], "]]")
        ext = ".md" if tgt.endswith(".md") else ""
        base = tgt[:-3] if ext else tgt
        new = base
        if "/" in base:
            new = ctx.move_path(base + ".md")[:-3]
        elif base in ctx.slugs:
            new = ctx.slugs[base]
        kind = "header-link" if m.start() < hend else "wikilink"
        if "/" not in base and base in ctx.slugs:
            kind += "-bare-slug"
        elif "/" in base:
            kind += "-path"
        refs.append({"file": rel, "kind": kind, "before": raw, "after": pre + new + ext + frag + post, "affected": new != base})
        if new != base:
            edits.append((m.start(), m.end(), pre + new + ext + frag + post))


def rewrite_mdlinks(text, mask, ctx, rel, refs, edits):
    new_rel = ctx.move_path(rel)
    for m in MDLINK.finditer(mask):
        raw_path = text[m.start(3):m.end(3)]
        if re.match(r"^[a-z][a-z0-9+.-]*:", raw_path) or raw_path.startswith("#"):
            continue
        pth, hashpart = (raw_path.split("#", 1) + [""])[:2] if "#" in raw_path else (raw_path, None)
        if not unquote(pth).endswith(".md"):
            continue
        enc = "%" in pth
        target = posixpath.normpath(posixpath.join(posixpath.dirname(rel), unquote(pth)))
        nt = ctx.move_path(target)
        affected = nt != target or new_rel != rel
        newp = posixpath.relpath(nt, posixpath.dirname(new_rel) or ".")
        if pth.startswith("./") and not newp.startswith("."):
            newp = "./" + newp
        if enc:
            newp = quote(newp, safe="/")
        # only rewrite when the target moved, or the source moved to a place where the old string no longer resolves
        changed = newp != pth
        after_raw = newp + ("#" + hashpart if hashpart is not None else "")
        refs.append({"file": rel, "kind": "mdlink", "before": raw_path, "after": after_raw if changed else raw_path, "affected": changed})
        if changed:
            edits.append((m.start(3), m.end(3), after_raw))


BASE_RULES = None


def rewrite_base_text(text, ctx, rel, refs, edits, offset=0):
    rules = [
        (re.compile(r'(\btype\s*(?:==|!=)\s*)"%s"' % re.escape(ctx.ot)), r'\1"%s"' % ctx.nt, "base-filter-type"),
        (re.compile(r'(\binFolder\(\s*)"%s"' % re.escape(ctx.oc)), r'\1"%s"' % ctx.nc, "base-filter-folder"),
        (re.compile(r'"%s/' % re.escape(ctx.oc)), '"%s/' % ctx.nc, "base-path-string"),
    ]
    for rx, rep, kind in rules:
        for m in rx.finditer(text):
            after = rx.sub(rep, m.group(0))
            refs.append({"file": rel, "kind": kind, "before": m.group(0), "after": after, "affected": True})
            edits.append((offset + m.start(), offset + m.end(), after))


def rewrite_header(text, hend, ctx, rel, refs, edits):
    if hend == 0:
        return
    h = text[:hend]
    m = re.search(r"^(type:[ \t]*)(\"?)%s(\"?)([ \t]*(?:#.*)?)$" % re.escape(ctx.ot), h, re.M)
    if m:
        after = m.group(1) + m.group(2) + ctx.nt + m.group(3) + m.group(4)
        kind = "contract-name-ref" if False else "type-field"
        refs.append({"file": rel, "kind": kind, "before": m.group(0), "after": after, "affected": True})
        edits.append((m.start(), m.end(), after))
    if rel.startswith("types/"):
        for key, old, new, kind in (("name", ctx.ot, ctx.nt, "contract-name"), ("collection", ctx.oc, ctx.nc, "contract-collection")):
            m = re.search(r"^(%s:[ \t]*)(\"?)%s(\"?)[ \t]*$" % (key, re.escape(old)), h, re.M)
            if m:
                after = m.group(1) + m.group(2) + new + m.group(3)
                refs.append({"file": rel, "kind": kind, "before": m.group(0), "after": after, "affected": True})
                edits.append((m.start(), m.end(), after))
        for m in re.finditer(r"\b(links?)\(%s\)" % re.escape(ctx.ot), h):
            after = f"{m.group(1)}({ctx.nt})"
            refs.append({"file": rel, "kind": "contract-type-ref", "before": m.group(0), "after": after, "affected": True})
            edits.append((m.start(), m.end(), after))


def base_blocks(text):
    """(start_offset, end_offset) of the content of ```base fences."""
    out, pos, cur = [], 0, None
    for ln, inside in fenced_lines(text):
        if inside:
            st = ln.strip()
            if cur is None and st.startswith(("```", "~~~")):
                info = st.lstrip("`~").strip()
                if info == "base":
                    cur = pos + len(ln) + 1
            elif cur is not None and (st.startswith("```") or st.startswith("~~~")):
                out.append((cur, pos))
                cur = None
        pos += len(ln) + 1
    return out


def process(rel, text, kind, ctx):
    """Returns (new_text, refs). kind in record|unmanaged|base|canvas."""
    refs, edits = [], []
    if kind == "base":
        rewrite_base_text(text, ctx, rel, refs, edits)
    elif kind == "canvas":
        for m in re.finditer(r'("file"\s*:\s*")([^"]+)(")', text):
            nv = ctx.move_path(m.group(2))
            refs.append({"file": rel, "kind": "canvas-file", "before": m.group(2), "after": nv, "affected": nv != m.group(2)})
            if nv != m.group(2):
                edits.append((m.start(2), m.end(2), nv))
        sub = []
        rewrite_wikilinks(text, text, ctx, rel, sub, 0, edits)
        for r in sub:
            r["kind"] = "canvas-text-" + r["kind"]
        refs += sub
    else:
        mask = mask_code(text)
        _, hend = header_of(text)
        if kind == "record":
            rewrite_header(text, hend, ctx, rel, refs, edits)
            for a, b in base_blocks(text):
                rewrite_base_text(text[a:b], ctx, rel, refs, edits, offset=a)
        rewrite_wikilinks(text, mask, ctx, rel, refs, hend if kind == "record" else 0, edits)
        rewrite_mdlinks(text, mask, ctx, rel, refs, edits)
    new = text
    for a, b, s in sorted(edits, reverse=True):
        new = new[:a] + s + new[b:]
    return new, refs


def scan(root, ctx, rewrite_unmanaged=False):
    root = Path(root)
    globs = unmanaged_globs(root)
    moves, files, refs = [], {}, []
    for rel in all_files(root):
        kind = classify(rel, globs)
        if kind == "other":
            continue
        text = (root / rel).read_text(encoding="utf-8")
        new, r = process(rel, text, kind, ctx)
        for x in r:
            x["scope"] = kind
        refs += r
        dst = ctx.move_path(rel) if kind != "unmanaged" else rel
        if kind == "unmanaged" and not rewrite_unmanaged:
            new = text
        if dst != rel:
            moves.append((rel, dst))
        files[rel] = (dst, text, new)
    return {"moves": moves, "refs": refs, "files": files, "unmanaged_globs": globs}


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode("utf-8")).hexdigest()


def make_plan(root, ctx, rewrite_unmanaged=False, target_format="0.5"):
    s = scan(root, ctx, rewrite_unmanaged)
    steps = []
    for rel, (dst, old, new) in sorted(s["files"].items()):
        if dst != rel or new != old:
            steps.append({"src": rel, "dst": dst, "before_sha": sha(old), "after_sha": sha(new), "after_text": new})
    manifest = (Path(root) / "plainkeep/vault.md").read_text(encoding="utf-8")
    return {"id": "mig-" + sha(json.dumps([[x["src"], x["after_sha"]] for x in steps]))[:8],
            "rename": vars(ctx) | {"slugs": ctx.slugs}, "steps": steps, "target_format": target_format,
            "old_format": header_get(manifest, "format").strip('"'), "scan_summary": len(s["refs"])}


# ---- snapshot, fence, apply, rollback ---------------------------------------------------------------------
def mdir(root, plan):
    return Path(root) / ".plainkeep/engine/migrations" / plan["id"]


def tree_digest(root):
    root = Path(root)
    files, dirs = {}, set()
    for dp, dn, fn in os.walk(root):
        for d in dn:
            dirs.add((Path(dp) / d).relative_to(root).as_posix())
        for f in fn:
            p = Path(dp) / f
            files[p.relative_to(root).as_posix()] = sha(p.read_bytes())
    return {"files": files, "dirs": sorted(dirs)}


def set_format(root, value):
    p = Path(root) / "plainkeep/vault.md"
    t = p.read_text(encoding="utf-8")
    t2 = re.sub(r'^format:.*$', f'format: "{value}"', t, count=1, flags=re.M)
    p.write_text(t2, encoding="utf-8")


def can_write(root, engine_formats):
    t = (Path(root) / "plainkeep/vault.md").read_text(encoding="utf-8")
    return header_get(t, "format").strip('"') in engine_formats


class Interrupted(Exception):
    pass


def snapshot(root, plan):
    root, d = Path(root), mdir(root, plan)
    if (d / "state.json").exists():
        return
    dirs_before = sorted(x for x in tree_digest(root)["dirs"])
    (d / "snapshot").mkdir(parents=True)
    keep = {s["src"] for s in plan["steps"]} | {"plainkeep/vault.md"}
    for rel in keep:
        dst = d / "snapshot" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, dst)
    (d / "state.json").write_text(json.dumps({"done": [], "fence": "none", "dirs_before": dirs_before}))


def _state(root, plan):
    return json.loads((mdir(root, plan) / "state.json").read_text())


def _save(root, plan, st):
    (mdir(root, plan) / "state.json").write_text(json.dumps(st))


def apply(root, plan, stop_after=None):
    root = Path(root)
    snapshot(root, plan)
    st = _state(root, plan)
    if st["fence"] == "none":
        set_format(root, "migrating")  # FENCE FIRST: every engine that does not know this value opens read-only
        st["fence"] = "begun"
        _save(root, plan, st)
    for i, s in enumerate(plan["steps"]):
        if i in st["done"]:
            continue
        src, dst = root / s["src"], root / s["dst"]
        if dst.exists() and sha(dst.read_bytes()) == s["after_sha"]:
            if src != dst and src.exists():
                src.unlink()
        else:
            if sha(src.read_bytes()) != s["before_sha"]:
                raise RuntimeError("file changed since the scan: " + s["src"])
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(s["after_text"], encoding="utf-8")
            if src != dst:
                src.unlink()
        st["done"].append(i)
        _save(root, plan, st)
        if stop_after is not None and len(st["done"]) >= stop_after and len(st["done"]) < len(plan["steps"]):
            raise Interrupted(f"stopped after {len(st['done'])} steps")
    for s in plan["steps"]:  # tidy emptied folders
        p = (root / s["src"]).parent
        while p != root and p.exists() and not any(p.iterdir()):
            p.rmdir()
            p = p.parent
    set_format(root, plan["target_format"])  # format changes LAST
    st["fence"] = "done"
    _save(root, plan, st)
    return st


def commit(root, plan):
    shutil.rmtree(mdir(root, plan))
    p = mdir(root, plan).parent
    if p.exists() and not any(p.iterdir()):
        p.rmdir()


def rollback(root, plan):
    root, d = Path(root), mdir(root, plan)
    st = _state(root, plan)
    for s in plan["steps"]:
        if s["dst"] != s["src"] and (root / s["dst"]).exists():
            (root / s["dst"]).unlink()
    for f in (d / "snapshot").rglob("*"):
        if f.is_file():
            rel = f.relative_to(d / "snapshot")
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, root / rel)
    shutil.rmtree(d)
    before = set(st["dirs_before"])
    for dd in sorted((x for x in tree_digest(root)["dirs"] if x not in before), key=lambda x: -x.count("/")):
        p = root / dd
        if p.exists() and not any(p.iterdir()):
            p.rmdir()


# ---- verify ---------------------------------------------------------------------------------------------
def _records(root, globs):
    recs, types = [], set()
    for rel in all_files(root):
        k = classify(rel, globs)
        if k in ("record", "unmanaged"):
            t = (Path(root) / rel).read_text(encoding="utf-8")
            ty = header_get(t, "type") if k == "record" else "unmanaged"
            ty = (ty or "").strip('"')
            recs.append(names.Rec(rel, ty))
            if k == "record" and rel.startswith("types/"):
                types.add(header_get(t, "name").strip('"'))
    return recs, types


def verify(root):
    """Every reference in managed files must resolve; unmanaged files are checked separately (warnings)."""
    root = Path(root)
    globs = unmanaged_globs(root)
    recs, types = _records(root, globs)
    paths = {r.path for r in recs}
    bad, ubad, n = [], [], 0
    for rel in all_files(root):
        k = classify(rel, globs)
        if k == "other":
            continue
        text = (root / rel).read_text(encoding="utf-8")
        out = ubad if k == "unmanaged" else bad
        if k in ("record", "unmanaged"):
            mask = mask_code(text)
            for m in WIKI.finditer(mask):
                n += 1
                tgt = text[m.start(2):m.end(2)]
                if re.search(r"\.[A-Za-z0-9]+$", tgt) and not tgt.endswith(".md"):
                    continue
                r = names.resolve(tgt, recs)
                if r["status"] not in ("resolved",):
                    out.append((rel, "wikilink", text[m.start():m.end()], r["status"]))
            for m in MDLINK.finditer(mask):
                p = text[m.start(3):m.end(3)]
                if re.match(r"^[a-z][a-z0-9+.-]*:", p) or p.startswith("#"):
                    continue
                pp = unquote(p.split("#")[0])
                if pp.endswith(".md"):
                    n += 1
                    if posixpath.normpath(posixpath.join(posixpath.dirname(rel), pp)) not in paths:
                        out.append((rel, "mdlink", p, "missing"))
        if k == "record":
            ty = (header_get(text, "type") or "").strip('"')
            n += 1
            if ty != "type" and ty != "vault" and ty not in types:
                out.append((rel, "type-field", ty, "unknown-type"))
            if rel.startswith("types/"):
                h, _ = header_of(text)
                coll = (header_get(text, "collection") or "").strip('"')
                if coll and not (root / coll).is_dir():
                    out.append((rel, "collection", coll, "no-folder"))
                for m in re.finditer(r"\blinks?\((\w[\w-]*)\)", h or ""):
                    n += 1
                    if m.group(1) not in types:
                        out.append((rel, "contract-type-ref", m.group(0), "unknown-type"))
        blocks = [text] if k == "base" else [text[a:b] for a, b in base_blocks(text)] if k == "record" else []
        for b in blocks:
            for m in re.finditer(r'\btype\s*(?:==|!=)\s*"([^"]+)"', b):
                n += 1
                if m.group(1) not in types:
                    out.append((rel, "base-filter-type", m.group(0), "unknown-type"))
            for m in re.finditer(r'\binFolder\(\s*"([^"]+)"', b):
                n += 1
                if m.group(1) != "plainkeep" and not (root / m.group(1)).is_dir():
                    out.append((rel, "base-filter-folder", m.group(0), "no-folder"))
        if k == "canvas":
            for m in re.finditer(r'"file"\s*:\s*"([^"]+)"', text):
                n += 1
                if not (root / m.group(1)).exists():
                    out.append((rel, "canvas-file", m.group(1), "missing"))
            for m in WIKI.finditer(text):
                n += 1
                if names.resolve(m.group(2), recs)["status"] != "resolved":
                    out.append((rel, "canvas-wikilink", m.group(0), "unresolved"))
    return {"unresolved": bad, "unmanaged_unresolved": ubad, "checked": n}


# ---- fixture --------------------------------------------------------------------------------------------
FILES = {
"plainkeep/vault.md": '---\ntype: vault\nid: pk_fixture0000000000001\ntitle: Fixture\nformat: "0.5-draft"\nprofiles: [knowledge]\nunmanaged: [README.md, "docs/**"]\n---\nFixture vault.\n',
"Home.md": "---\ntype: map\nid: pk_home\ntitle: Home\nkind: home\n---\nStart at [[maps]] and [[ai-models]].\n",
"types/map.md": "---\ntype: type\nid: pk_t_map\nname: map\ncollection: maps\nkinds: [home, collection, topic, space]\n---\nA map links records. See [[types/note]].\n",
"types/note.md": '---\ntype: type\nid: pk_t_note\nname: note\ncollection: notes\nproperties: ["topic: link(map)", "related: links(map)", "summary: text"]\n---\nNotes. Hubs: see [[map]].\n',
"maps/maps.md": "---\ntype: map\nid: pk_m0\ntitle: Maps\nkind: collection\n---\nAll topic maps: [[ai-models]].\n",
"maps/ai-models.md": "---\ntype: map\nid: pk_m1\ntitle: AI models\nkind: topic\naliases: []\n---\n# AI models\n\n## Heading\nSee [[gpt-note]] and [back](../notes/gpt-note.md).\n",
"maps/ai-space.md": '---\ntype: map\nid: pk_m2\ntitle: AI space\nkind: space\n---\n```base\nfilters:\n  and:\n    - type == "map"\n    - file.inFolder("maps")\nviews:\n  - type: table\n    name: All\n```\n',
"notes/gpt-note.md": '---\ntype: note\nid: pk_n1\ntitle: GPT note\ntopic: "[[maps/ai-models]]"\nrelated: ["[[ai-models]]"]\n---\nBare [[ai-models]], label [[ai-models|AI models]], heading [[ai-models#Heading]], path [[maps/ai-models]], type [[types/map]], md [x](../maps/ai-models.md#Heading), titled [y](../maps/ai-models.md "title"), embed ![[maps/ai-models]].\nA map of the city is not a type. Inline code `[[maps/ai-models]]` stays.\n\n```md\n[[maps/ai-models]] and [z](../maps/ai-models.md) in a fence stay.\n```\n',
"views/ai.base": 'filters:\n  and:\n    - type == "map"\n    - kind == "topic"\n    - file.inFolder("maps")\nviews:\n  - type: table\n    name: Maps\n',
"boards/b.canvas": '{"nodes":[{"id":"1","type":"file","file":"maps/ai-models.md","x":0,"y":0,"width":1,"height":1},{"id":"2","type":"text","text":"see [[maps/ai-models]]"}]}',
"README.md": "# Readme\nSee [[maps/ai-models]] and [a](maps/ai-models.md)\n",
"docs/guide.md": "---\ntype: map\n---\nGuide: [[maps/ai-models]] and [g](../maps/ai-models.md)\n",
".plainkeep/engine/device-id": "dev-1\n",
}

EXPECTED = [  # (file, substring that must appear in a scanned affected ref's `before`)
    ("Home.md", "type: map"), ("Home.md", "[[maps]]"),
    ("types/map.md", "name: map"), ("types/map.md", "collection: maps"),
    ("types/note.md", "link(map)"), ("types/note.md", "links(map)"), ("types/note.md", "[[map]]"),
    ("maps/maps.md", "type: map"), ("maps/ai-models.md", "type: map"), ("maps/ai-space.md", "type: map"),
    ("maps/ai-space.md", 'type == "map"'), ("maps/ai-space.md", 'inFolder("maps"'),
    ("notes/gpt-note.md", "[[maps/ai-models]]"), ("notes/gpt-note.md", "[[types/map]]"),
    ("notes/gpt-note.md", "../maps/ai-models.md#Heading"), ("notes/gpt-note.md", "../maps/ai-models.md"),
    ("views/ai.base", 'type == "map"'), ("views/ai.base", 'inFolder("maps"'),
    ("boards/b.canvas", "maps/ai-models.md"), ("boards/b.canvas", "[[maps/ai-models]]"),
]


def build_fixture(root):
    root = Path(root)
    if root.exists():
        shutil.rmtree(root)
    for rel, txt in FILES.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")
    return root
