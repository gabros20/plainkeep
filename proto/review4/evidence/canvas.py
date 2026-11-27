"""R22 · JSON Canvas and Excalidraw scenes as WHOLE-DOCUMENT values, with siblings on conflict.

PerNode (PKF 0.7 §16.5, reproduced): nodes and edges keyed by id, each its own register; node order one
more register written only by a reorder; delete removes the values it saw (observed-remove).

WholeDoc (R22): the parsed document is ONE multi-value register. A write carries the version vector it
saw and replaces every value that vector covers; concurrent writes stay as siblings, each exactly a
document some editor wrote and validated. Equality is on the parsed document (object keys sorted,
arrays in order), so Obsidian reformatting the file is not a change. Node order is array order (z-order)
and is part of the value.

valid(c): node ids unique; edge ids unique and distinct from node ids; every edge's fromNode/toNode is a
node; required fields present; and, for PerNode, the materialised order lists every node exactly once.
"""
import base64
import json
import zlib

NODE_TYPES = {"text", "file", "link", "group"}


def canon(doc):
    return json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def valid(c):
    problems = []
    ids = [n.get("id") for n in c.get("nodes", [])]
    if len(ids) != len(set(ids)):
        problems.append("duplicate node id")
    for n in c.get("nodes", []):
        if n.get("type") not in NODE_TYPES or not all(k in n for k in ("x", "y", "width", "height")):
            problems.append(f"bad node {n.get('id')}")
    nid = set(ids)
    eids = [e.get("id") for e in c.get("edges", [])]
    if len(eids) != len(set(eids)) or set(eids) & nid:
        problems.append("duplicate edge id")
    for e in c.get("edges", []):
        if e.get("fromNode") not in nid or e.get("toNode") not in nid:
            problems.append(f"dangling edge {e.get('id')}")
    return problems


# ---- version vectors and a multi-value register -------------------------------------------------------
def covers(vv, dot):
    r, n = dot
    return vv.get(r, 0) >= n


def vv_merge(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = max(out.get(k, 0), v)
    return out


class MVReg:
    """values: {dot: (value, ctx)} where ctx is the version vector the writer had seen."""

    def __init__(self):
        self.values = {}

    def write(self, dot, value, seen):
        self.values = {d: v for d, v in self.values.items() if not covers(seen, d)}
        self.values[dot] = (value, dict(seen))

    def merge(self, other):
        allv = dict(self.values)
        allv.update(other.values)
        out = {}
        for d, (v, ctx) in allv.items():
            if any(covers(c2, d) for d2, (_, c2) in allv.items() if d2 != d):
                continue
            out[d] = (v, ctx)
        self.values = out

    def copy(self):
        r = MVReg()
        r.values = dict(self.values)
        return r


# ---- whole-document replica ------------------------------------------------------------------------
class WholeDoc:
    def __init__(self, name, doc):
        self.name, self.vv, self.reg = name, {}, MVReg()
        self.reg.values[("init", 0)] = (canon(doc), {})

    def siblings(self):
        """Distinct documents, deduplicated by parsed equality."""
        return sorted({v for v, _ in self.reg.values.values()})

    def current(self):
        s = self.siblings()
        return json.loads(s[0]) if len(s) == 1 else None

    def write(self, doc):
        """An editor saves: it saw every sibling (resolving them if there were several)."""
        self.vv[self.name] = self.vv.get(self.name, 0) + 1
        seen = dict(self.vv)
        seen["init"] = 0
        for d in self.reg.values:
            seen[d[0]] = max(seen.get(d[0], 0), d[1])
        self.reg.write((self.name, self.vv[self.name]), canon(doc), seen)

    def merge(self, other):
        self.reg.merge(other.reg)
        self.vv = vv_merge(self.vv, other.vv)


# ---- per-node replica (0.7 §16.5) --------------------------------------------------------------------
class PerNode:
    def __init__(self, name, doc):
        self.name, self.vv = name, {}
        self.nodes, self.edges = {}, {}   # id -> MVReg of canonical json of the element
        self.order = MVReg()
        self.rest = {k: v for k, v in doc.items() if k not in ("nodes", "edges")}
        for n in doc["nodes"]:
            self.nodes[n["id"]] = MVReg()
            self.nodes[n["id"]].values[("init", 0)] = (canon(n), {})
        for e in doc["edges"]:
            self.edges[e["id"]] = MVReg()
            self.edges[e["id"]].values[("init", 0)] = (canon(e), {})
        self.order.values[("init", 0)] = (json.dumps([n["id"] for n in doc["nodes"]]), {})

    def _dot(self):
        self.vv[self.name] = self.vv.get(self.name, 0) + 1
        seen = dict(self.vv)
        return (self.name, self.vv[self.name]), seen

    def _seen_for(self, reg):
        dot, seen = self._dot()
        for d in reg.values:
            seen[d[0]] = max(seen.get(d[0], 0), d[1])
        return dot, seen

    def apply(self, before, after):
        """Turn an editor's save (before -> after, both valid documents) into per-element writes."""
        bn = {n["id"]: n for n in before["nodes"]}
        an = {n["id"]: n for n in after["nodes"]}
        be = {e["id"]: e for e in before["edges"]}
        ae = {e["id"]: e for e in after["edges"]}
        for kind, b, a, regs in (("node", bn, an, self.nodes), ("edge", be, ae, self.edges)):
            for i in a:
                if i not in b or canon(a[i]) != canon(b[i]):
                    reg = regs.setdefault(i, MVReg())
                    dot, seen = self._seen_for(reg)
                    reg.write(dot, canon(a[i]), seen)
            for i in b:
                if i not in a and i in regs:
                    reg = regs[i]
                    dot, seen = self._seen_for(reg)
                    reg.write(dot, None, seen)          # observed-remove: a tombstone value
        bo = [n["id"] for n in before["nodes"] if n["id"] in an]
        ao = [n["id"] for n in after["nodes"] if n["id"] in bn]
        if bo != ao:                                     # a reorder of existing nodes
            dot, seen = self._seen_for(self.order)
            self.order.write(dot, json.dumps([n["id"] for n in after["nodes"]]), seen)

    def merge(self, other):
        for mine, theirs in ((self.nodes, other.nodes), (self.edges, other.edges)):
            for i, reg in theirs.items():
                if i in mine:
                    mine[i].merge(reg)
                else:
                    mine[i] = reg.copy()
        self.order.merge(other.order)
        self.vv = vv_merge(self.vv, other.vv)

    def materialise(self):
        """Returns (doc, conflicts). Element with several live values: the first by canonical text,
        reported. Order: the first order value; nodes missing from it are appended in id order."""
        conflicts = []

        def pick(reg, i):
            vals = sorted({v for v, _ in reg.values.values()}, key=lambda v: (v is None, v or ""))
            live = [v for v in vals if v is not None]
            if len(vals) > 1:
                conflicts.append(i)
            if not live:
                return None
            if None in vals:
                return live[0]   # a concurrent edit survives a delete it did not see (0.7 §16.5)
            return live[0]
        nodes = {i: json.loads(v) for i, r in self.nodes.items() if (v := pick(r, i)) is not None}
        edges = [json.loads(v) for i, r in sorted(self.edges.items()) if (v := pick(r, i)) is not None]
        orders = sorted({v for v, _ in self.order.values.values()})
        if len(orders) > 1:
            conflicts.append("order")
        order = [i for i in json.loads(orders[0]) if i in nodes]
        order_ok = sorted(order) == sorted(nodes) and len(order) == len(set(order))
        order += sorted(i for i in nodes if i not in order)
        doc = dict(self.rest, nodes=[nodes[i] for i in order], edges=edges)
        return doc, conflicts, order_ok


# ---- Excalidraw scene inside a .excalidraw.md ------------------------------------------------------
def excalidraw_md(own_sections, scene, level=6):
    """The record's own part, then the plugin's level-1 heading and a compressed scene (zlib+base64
    stands in for the plugin's LZ-String)."""
    blob = base64.b64encode(zlib.compress(canon(scene).encode(), level)).decode()
    return own_sections.rstrip("\n") + "\n\n# Excalidraw Data\n## Drawing\n```compressed-json\n" + blob + "\n```\n"


def excalidraw_scene(text):
    blob = text.split("```compressed-json\n", 1)[1].split("\n```", 1)[0]
    return json.loads(zlib.decompress(base64.b64decode(blob)))


def scene_valid(s):
    ids = [e["id"] for e in s.get("elements", [])]
    if len(ids) != len(set(ids)):
        return ["duplicate element id"]
    idset = set(ids)
    out = []
    for e in s["elements"]:
        for b in e.get("boundElements") or []:
            if b["id"] not in idset:
                out.append(f"dangling binding {e['id']}->{b['id']}")
        for k in ("startBinding", "endBinding"):
            if e.get(k) and e[k]["elementId"] not in idset:
                out.append(f"dangling {k} {e['id']}")
    return out
