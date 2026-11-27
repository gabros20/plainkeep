"""D6 prototype: explicit conflict resolution, coupled-field units, validation after merge, canvas order.

State per record: named registers, each a multi-value register {dot: value}.
  plain registers   tags, title                      (one header key each)
  unit "kind"       {"kind", "props"}                kind with its kind-scoped properties, one value
  unit "seal"       {"sealed", "sections", "sha256"} sealed sections with their seal, one value
  unit "file"       {"file_sha256", "media_type", "bytes", "content"}
  register "body"   the free text
  canvas records    "node:<id>" (one register per node, the node is one value) and "order" (z-order)

A save supersedes only the value(s) it was made from (default: the value shown). Siblings survive.
resolve() is explicit, names the siblings seen, and fails if one was not seen.
"""
import hashlib
import json
import re

PLEN = 16  # hex characters of a sibling id; extended on collision
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")  # single hyphens only: "--" is outside the grammar


def canon(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def hid(v):
    return hashlib.sha256(canon(v).encode()).hexdigest()


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def valid_slug(s):
    return 1 <= len(s) <= 80 and bool(SLUG_RE.match(s))


def conflict_name(slug, sid):
    suffix = f"--conflict-{sid}"
    return slug[:80 - len(suffix)].rstrip("-") + suffix


class ResolveError(Exception):
    pass


class UnseenSibling(ResolveError):
    pass


class StaleSeen(ResolveError):
    pass


class AmbiguousSeen(ResolveError):
    pass


class NoConflict(ResolveError):
    pass


class DotReused(Exception):
    pass


# ---------------------------------------------------------------- registers

def join_fun(a, ca, b, cb):
    for d in a.keys() & b.keys():
        if a[d] != b[d]:
            raise DotReused(d)
    out = {d: v for d, v in a.items() if d in b or d not in cb}
    out.update({d: v for d, v in b.items() if d not in ca})
    return out


def siblings(m, plen=PLEN):
    """[(sid, full_hash, value)] sorted by hash. sid = shortest prefix >= plen unique among the siblings."""
    byh = {}
    for v in m.values():
        byh[hid(v)] = v
    hs = sorted(byh)
    out = []
    for h in hs:
        L = plen
        while L < len(h) and any(o != h and o.startswith(h[:L]) for o in hs):
            L += 1
        out.append((h[:L], h, byh[h]))
    return out


def shown(reg, m):
    """The value a copy shows: greatest SHA-256 for the body (PKF 0.5 §18), greatest canonical form otherwise."""
    if not m:
        return None
    vals = {hid(v): v for v in m.values()}
    if reg == "body":
        return vals[max(vals)]
    return max(vals.values(), key=canon)


# ---------------------------------------------------------------- validation

KINDS = {
    "note": dict(props={"rev"}, req=set(), file=False, seal=False),
    "task": dict(props={"rev", "status", "due"}, req={"status"}, file=False, seal=False),
    "clip": dict(props={"rev", "url"}, req={"url"}, file=False, seal=True),
    "photo": dict(props={"rev", "taken"}, req=set(), file=True, seal=False),
}


def seal_of(sealed, sections):
    return sha("\n\0\n".join(n + "\n" + sections.get(n, "\0absent") for n in sealed))


def make_seal(sections):
    names = sorted(sections)
    return {"sealed": names, "sections": dict(sections), "sha256": seal_of(names, sections)}


def make_file(content, media="application/octet-stream"):
    return {"file_sha256": sha(content), "media_type": media, "bytes": len(content.encode()), "content": content}


def validate(view):
    errs = []
    ku = view["kind"]
    if ku is None or ku["kind"] not in KINDS:
        return ["kind missing or unknown"]
    spec = KINDS[ku["kind"]]
    for p in ku["props"]:
        if p not in spec["props"]:
            errs.append(f"property {p} not in kind {ku['kind']}")
    for p in spec["req"]:
        if p not in ku["props"]:
            errs.append(f"property {p} missing for kind {ku['kind']}")
    if ku["kind"] == "task" and ku["props"].get("status") not in (None, "open", "done"):
        errs.append("bad status")
    s, f = view["seal"], view["file"]
    if s is not None:
        if s["sha256"] != seal_of(s["sealed"], s["sections"]):
            errs.append("seal does not verify")
        if not spec["seal"]:
            errs.append(f"kind {ku['kind']} has a seal")
    elif spec["seal"]:
        errs.append(f"kind {ku['kind']} needs a seal")
    if f is not None:
        if f["file_sha256"] != sha(f["content"]) or f["bytes"] != len(f["content"].encode()):
            errs.append("file hash or size mismatch")
        if not spec["file"]:
            errs.append(f"kind {ku['kind']} has a file")
    elif spec["file"]:
        errs.append(f"kind {ku['kind']} needs a file")
    return errs


# ---------------------------------------------------------------- record state

class Rec:
    def __init__(self):
        self.regs, self.alive, self.ctx = {}, {}, set()

    def join(self, o):
        r = Rec()
        for k in set(self.regs) | set(o.regs):
            r.regs[k] = join_fun(self.regs.get(k, {}), self.ctx, o.regs.get(k, {}), o.ctx)
        r.alive = join_fun(self.alive, self.ctx, o.alive, o.ctx)
        r.ctx = self.ctx | o.ctx
        return r

    def key(self):
        return (sorted((k, sorted((d, canon(v)) for d, v in m.items())) for k, m in self.regs.items() if m),
                sorted(self.alive), sorted(self.ctx))

    def copy(self):
        r = Rec()
        r.regs = {k: dict(m) for k, m in self.regs.items()}
        r.alive, r.ctx = dict(self.alive), set(self.ctx)
        return r


def is_canvas(rid):
    return rid.startswith("canvas/")


def record_view(rec):
    g = lambda reg: shown(reg, rec.regs.get(reg, {}))
    return {"kind": g("kind"), "seal": g("seal"), "file": g("file"), "body": g("body") or "",
            "tags": g("tags"), "title": g("title")}


def materialize(rid, rec, plen=PLEN):
    """The visible files of one record: name -> view. A pure function of the state."""
    if not rec.alive:
        return {}
    conflicts = {}
    for reg, m in sorted(rec.regs.items()):
        sib = siblings(m, plen)
        if len(sib) > 1:
            conflicts[reg] = [s[0] for s in sib]
    if is_canvas(rid):
        nodes = {r[5:]: shown(r, m) for r, m in rec.regs.items() if r.startswith("node:") and m}
        order = shown("order", rec.regs.get("order", {})) or []
        seen, final = set(), []
        for n in order:
            if n in nodes and n not in seen:
                seen.add(n)
                final.append(n)
        final += sorted(n for n in nodes if n not in seen)  # nodes the order register does not name go on top
        return {rid: {"canvas": {"nodes": nodes, "order": final}, "conflicts": conflicts, "record_conflict": None}}
    view = record_view(rec)
    errs = validate(view)
    header = {"id": rid}
    if view["kind"]:
        header["kind"] = view["kind"]["kind"]
        header.update(view["kind"]["props"])
    for k in ("tags", "title"):
        if view[k] is not None:
            header[k] = view[k]
    out = {rid: {"header": header, "body": view["body"], "seal": view["seal"], "file": view["file"],
                 "conflicts": conflicts,
                 "record_conflict": {"id": view_id(view), "errors": errs} if errs else None}}
    sib = siblings(rec.regs.get("body", {}), plen)
    if len(sib) > 1:
        main = hid(view["body"])
        for sid, h, v in sib:
            if h != main:
                out[conflict_name(rid, sid)] = {"header": dict(header, conflict_of=f"[[{rid}]]", id=f"{rid}--{sid}"),
                                                "body": v, "seal": None, "file": None, "copy": True,
                                                "conflicts": {}, "record_conflict": None}
    return out


def view_id(view):
    return hid({k: view[k] for k in sorted(view)})


def record_view_id(rid, rec):
    """Id of a record-level conflict: the hash of the merged view (there is no sibling to name)."""
    return view_id(record_view(rec))


# ---------------------------------------------------------------- replica

class Replica:
    def __init__(self, name, plen=PLEN):
        self.name, self.session, self.n, self.recs, self.plen = name, f"{name}.0", 0, {}, plen

    def restart(self, epoch):
        self.session, self.n = f"{self.name}.{epoch}", 0

    def dot(self):
        self.n += 1
        return (self.session, self.n)

    def siblings(self, rid, reg):
        return siblings(self.recs[rid].regs.get(reg, {}), self.plen) if rid in self.recs else []

    def files(self):
        out = {}
        for rid, r in self.recs.items():
            out.update(materialize(rid, r, self.plen))
        return out

    def state(self):
        return sorted((rid, r.key()) for rid, r in self.recs.items())

    def pull(self, other):
        for rid, r in other.recs.items():
            self.recs[rid] = self.recs[rid].join(r) if rid in self.recs else r.copy()

    def save(self, rid, parts, base=None):
        """A local save: parts maps register -> new value (None removes). Supersedes only `base[reg]`
        (full hashes; default the value shown). Returns {reg: hashes removed}."""
        r = self.recs.setdefault(rid, Rec())
        d = self.dot()
        removed = {}
        for reg, v in parts.items():
            m = r.regs.setdefault(reg, {})
            if base and reg in base:
                kill = set(base[reg])
            else:
                s = shown(reg, m)
                kill = {hid(s)} if s is not None else set()
            for dd in [dd for dd, val in m.items() if hid(val) in kill]:
                del m[dd]
            if v is not None:
                m[d] = v
            removed[reg] = kill
        r.alive = {d: True}
        r.ctx.add(d)
        return removed

    def delete(self, rid):
        if rid in self.recs:
            self.recs[rid].alive = {}
            self.recs[rid].ctx.add(self.dot())

    def resolve(self, rid, part, value, seen):
        """Explicit resolution. `seen` are the sibling ids the person was shown. Fails if a sibling exists
        that no seen id names. part == "record" resolves a record-level conflict: value is {reg: value},
        seen is [record view id]."""
        r = self.recs[rid]
        if part == "record":
            vid = record_view_id(rid, r)
            if list(seen) != [vid]:
                raise UnseenSibling(f"record changed since seen: {vid}")
            d = self.dot()
            for m in r.regs.values():
                m.clear()
            for reg, v in value.items():
                if v is not None:
                    r.regs.setdefault(reg, {})[d] = v
            r.alive = {d: True}
            r.ctx.add(d)
            return
        sibs = siblings(r.regs.get(part, {}), self.plen)
        if len(sibs) < 2:
            raise NoConflict(part)
        covered = set()
        for s in seen:
            m = [h for sid, h, _ in sibs if h.startswith(s)]
            if not m:
                raise StaleSeen(s)
            if len(m) > 1:
                raise AmbiguousSeen(s)
            covered.add(m[0])
        unseen = [sid for sid, h, _ in sibs if h not in covered]
        if unseen:
            raise UnseenSibling(unseen)
        d = self.dot()
        r.regs[part] = {} if value is None else {d: value}
        r.alive = {d: True}
        r.ctx.add(d)
