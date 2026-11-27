"""R8 · Publish computes its dependency closure and refuses private items with the path that reached them.

The closure of a published record covers:
  transclusions ![[note]] / ![[note#H]] (content included, walked recursively), embedded and linked assets
  (![[x.png]], ![](x.png), <img src>, [[x.pdf]]), header values that are a wikilink or an embed, JSON
  Canvas files (file nodes, text nodes' links, group `background` images), cached summaries a template
  renders (module state, judged by kernel provenance), `base` query results (each result's name is
  published), and the NAMES of linked records (a plain [[link]] publishes its target's name or a
  rewritten filename even though the content is left out).
Each item is judged by kernel provenance (provenance.Kernel.is_private), never by a module's claim.
"""
import json
import re

import owntext

EMBED = re.compile(r"!\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
WLINK = re.compile(r"(?<!!)\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
MDIMG = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
MDLINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
HTMLIMG = re.compile(r"<img\b[^>]*\bsrc=\"([^\"]+)\"")
INLINE_CODE = re.compile(r"(`+)(.+?)\1")


class Site:
    """Names over a provenance.Kernel: slug -> record id; assets by name; cached summaries."""

    def __init__(self, kernel):
        self.k = kernel
        self.slugs = {}
        self.summaries = {}  # record id -> (module, state key) a publish template renders

    def add(self, slug, rid, header, body, type_="note"):
        self.k.put_record(rid, header, body, type_)
        self.slugs[slug] = rid

    def resolve(self, name):
        name = name.strip()
        if name in self.k.assets or name.split("/")[-1] in self.k.assets:
            return "asset", name if name in self.k.assets else name.split("/")[-1]
        base = name[:-3] if name.endswith(".md") else name
        base = base.split("/")[-1]
        if base in self.slugs:
            return "record", base
        return None, name


def _unfenced(body):
    d = owntext.Doc(body)
    out = [("" if f else INLINE_CODE.sub("", ln)) for ln, f in zip(d.lines, d.fenced)]
    return "\n".join(out)


def _base_blocks(body):
    d = owntext.Doc(body)
    out, cur = [], None
    for ln, f in zip(d.lines, d.fenced):
        if f and cur is None and ln.strip().startswith("```base"):
            cur = []
        elif f and cur is not None and ln.strip().startswith("```"):
            out.append("\n".join(cur))
            cur = None
        elif cur is not None:
            cur.append(ln)
    return out


def refs_of_body(body):
    """[(kind, target)] with kind in transclude|embed|link|query."""
    text = _unfenced(body)
    out = [("embed", m.group(1)) for m in EMBED.finditer(text)]
    out += [("link", m.group(1)) for m in WLINK.finditer(text)]
    out += [("embed", m.group(1)) for m in MDIMG.finditer(text)]
    out += [("embed", m.group(1)) for m in HTMLIMG.finditer(text)]
    out += [("link", m.group(1)) for m in MDLINK.finditer(text) if not m.group(1).startswith(("http:", "https:"))]
    for q in _base_blocks(body):
        out.append(("query", q))
    return out


def refs_of_header(header):
    out = []
    for k, v in header.items():
        for x in (v if isinstance(v, list) else [v]):
            if isinstance(x, str):
                m = re.fullmatch(r"(!?)\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]", x)
                if m:
                    out.append(("embed" if m.group(1) else "link", m.group(2), k))
    return out


def refs_of_canvas(data):
    c = json.loads(data)
    out = []
    for n in c.get("nodes", []):
        nid = n.get("id", "?")
        if n.get("type") == "file":
            out.append(("embed", n["file"], f"node {nid} file"))
        if n.get("type") == "text":
            for kind, tgt in refs_of_body(n.get("text", "")):
                out.append((kind, tgt, f"node {nid} text"))
        if n.get("background"):
            out.append(("embed", n["background"], f"node {nid} background"))
    return out


def run_query(site, q):
    """A tiny Bases-like filter: `tag: <t>` lines; results are the records carrying every tag."""
    tags = [ln.split(":", 1)[1].strip() for ln in q.split("\n") if ln.strip().startswith("tag:")]
    return sorted(s for s, rid in site.slugs.items() if all(t in site.k.records[rid]["header"].get("tags", []) for t in tags))


def closure(site, roots):
    """Returns (included {('record'|'asset', name)}, refusals [(path list, reason)])."""
    k = site.k
    included, refusals, seen = set(), [], set()
    todo = [("record", r, [r]) for r in roots]

    def refuse(path, reason):
        refusals.append((path, reason))

    while todo:
        kind, name, path = todo.pop(0)
        if (kind, name) in seen:
            continue
        seen.add((kind, name))
        if kind == "record":
            rid = site.slugs[name]
            if k.own_private(rid):
                refuse(path, "private record")
                continue
            if k.is_private({rid}):
                refuse(path + ["derived_from " + ",".join(_private_sources(k, {rid}))], "derived from a private record")
                continue
            included.add(("record", name))
            rec = k.records[rid]
            refs = [(a, b, None) for a, b in refs_of_body(rec["body"])] + refs_of_header(rec["header"])
            if rid in site.summaries:
                v, prov = k.state[site.summaries[rid]]
                if k.is_private(prov):
                    refuse(path + [f"cached summary {site.summaries[rid][0]}:{site.summaries[rid][1]}",
                                   "derived_from " + ",".join(_private_sources(k, prov))], "summary derived from a private record")
            for rk, tgt, via in refs:
                step = path + ([f"header {via}"] if via else []) + [f"{rk} {tgt}"]
                _follow(site, rk, tgt, step, todo, refuse)
        else:
            a = k.assets[name]
            if a["owner"] and k.is_private({a["owner"]}):
                refuse(path + [f"owner {a['owner']}"], "asset of a private record")
                continue
            if k.is_private(a["prov"]):
                refuse(path + ["derived_from " + ",".join(_private_sources(k, a["prov"]))], "asset derived from a private record")
                continue
            included.add(("asset", name))
            if name.endswith(".canvas"):
                for rk, tgt, via in refs_of_canvas(a["bytes"]):
                    _follow(site, rk, tgt, path + [via, f"{rk} {tgt}"], todo, refuse)
    return included, refusals


def _follow(site, rk, tgt, step, todo, refuse):
    if rk == "query":
        for slug in run_query(site, tgt):
            if site.k.is_private({site.slugs[slug]}):
                refuse(step + [f"result {slug}"], "query result is private (its name would be published)")
        return
    t, nm = site.resolve(tgt)
    if t is None:
        return
    if t == "record" and rk == "link":
        if site.k.is_private({site.slugs[nm]}):
            refuse(step, "link to a private record (its name would be published)")
        return
    todo.append((t, nm, step))


def _private_sources(k, prov):
    return sorted(x for x in k.closure(prov) if not x.startswith("declassified:") and k.own_private(x))


# ---- the 0.6 exporter (PKF 0.6 §19 'publish' + §10.2 link set + module-declared derivations) -------
def publish06(site, roots, declared, effective_private):
    """declared: {node: [ids]} as modules CLAIM them (0.6 had no kernel provenance). Returns output
    {path: text} the way a straightforward 0.6 exporter would write it."""
    k = site.k
    nodes = {}
    for slug, rid in site.slugs.items():
        h = k.records[rid]["header"]
        nodes[rid] = {"private": h.get("sensitivity") == "private" or k.records[rid]["type"] in k.private_types,
                      "derived": bool(h.get("generated_by")), "derived_from": declared.get(rid, h.get("derived_from", []))}
    for name, a in k.assets.items():
        gen = "asset:" + name in declared
        nodes["asset:" + name] = {"private": False, "derived": gen,
                                  "derived_from": declared.get("asset:" + name, [a["owner"]] if a["owner"] else [])}
    for key in k.state:
        sk = "state:" + ":".join(key)
        nodes[sk] = {"private": False, "derived": True, "derived_from": declared.get(sk, [])}
    priv = effective_private(nodes)
    out = {}
    for slug in roots:
        rid = site.slugs[slug]
        if priv[rid]:
            continue
        body = k.records[rid]["body"]
        if rid in site.summaries and not priv["state:" + ":".join(site.summaries[rid])]:
            v, _ = k.state[site.summaries[rid]]
            body = f"> Summary: {v}\n\n" + body  # template renders the cached summary
        out[slug + ".md"] = body
        refs = refs_of_body(k.records[rid]["body"]) + [(a, b) for a, b, _ in refs_of_header(k.records[rid]["header"])]
        for kind, tgt in refs:
            t, nm = site.resolve(tgt)
            if t == "asset" and not priv["asset:" + nm]:
                out[nm] = k.assets[nm]["bytes"]
                if nm.endswith(".canvas"):  # 0.6 §11: file nodes and text-node links are the canvas's links
                    for n in json.loads(k.assets[nm]["bytes"]).get("nodes", []):
                        targets = [n["file"]] if n.get("type") == "file" else \
                            [b for _, b in refs_of_body(n.get("text", ""))] if n.get("type") == "text" else []
                        for x in targets:
                            t2, nm2 = site.resolve(x)
                            if t2 == "asset" and not priv["asset:" + nm2]:
                                out[nm2] = k.assets[nm2]["bytes"]
    return out


# ---- writing the output -------------------------------------------------------------------------
def render(site, included, refusals, mode="strict"):
    """strict: any refusal, or any name hit, -> nothing is written (returns None). omit: write what is included, with every
    container REWRITTEN so it no longer names what was left out (embeds and links dropped, canvas nodes
    and group backgrounds removed, query results filtered, refused summaries not rendered); then scan the
    output for the names and titles of everything excluded (an author may have typed one in prose).
    Returns (output, name_hits)."""
    if mode == "strict" and refusals:
        return None, []
    k = site.k
    inc_names = {n for _, n in included}
    excluded = {}
    for slug, rid in site.slugs.items():
        if slug not in inc_names and k.is_private({rid}):
            excluded[slug] = [slug] + [k.records[rid]["header"].get("title", "")]
    for n, a in k.assets.items():
        if n not in inc_names and ((a["owner"] and k.is_private({a["owner"]})) or k.is_private(a["prov"])):
            excluded[n] = [n, n.rsplit(".", 1)[0]]
    out = _write(site, included, set(excluded))
    hits = sorted({(p, nm) for p, data in out.items() for nm, names in excluded.items()
                   for x in names if x and x in str(data)})
    if mode == "strict" and hits:
        return None, hits  # a private record's name typed in prose: refuse, a person reviews it
    return out, hits


def _strip(text, excluded, site):
    def keep(m):
        t, nm = site.resolve(m.group(1))
        return "" if nm in excluded or m.group(1) in excluded else m.group(0)
    for rx in (EMBED, WLINK, MDIMG, HTMLIMG):
        text = rx.sub(keep, text)
    return text


def _write(site, included, excluded):
    k = site.k
    out = {}
    for t, n in sorted(included):
        if t == "asset":
            data = k.assets[n]["bytes"]
            if n.endswith(".canvas"):
                c = json.loads(data)
                nodes = []
                for node in c.get("nodes", []):
                    if node.get("type") == "file" and site.resolve(node["file"])[1] in excluded:
                        continue
                    node = dict(node)
                    if node.get("background") and site.resolve(node["background"])[1] in excluded:
                        del node["background"]
                    if node.get("type") == "text":
                        node["text"] = _strip(node["text"], excluded, site)
                    nodes.append(node)
                ids = {x["id"] for x in nodes}
                c["nodes"] = nodes
                c["edges"] = [e for e in c.get("edges", []) if e.get("fromNode") in ids and e.get("toNode") in ids]
                data = json.dumps(c)
            out[n] = data
            continue
        rid = site.slugs[n]
        body = k.records[rid]["body"]
        lines = []
        for ln in body.split("\n"):
            lines.append(_strip(ln, excluded, site))
        body = "\n".join(lines)
        for q in _base_blocks(body):
            res = [s for s in run_query(site, q) if not k.is_private({site.slugs[s]})]
            body = body.replace("```base\n" + q + "\n```", "\n".join(f"- [[{s}]]" for s in res))
        if rid in site.summaries:
            v, prov = k.state[site.summaries[rid]]
            if not k.is_private(prov):
                body = f"> Summary: {v}\n\n" + body
        hdr = {key: val for key, val in k.records[rid]["header"].items()
               if not (isinstance(val, str) and _strip(val, excluded, site) != val)}
        out[n + ".md"] = codec_like(hdr) + body
    return out


def codec_like(h):
    return "---\n" + "".join(f"{k}: {v}\n" for k, v in h.items()) + "---\n"
