"""Replication for PKF 0.3: each record is a small causal CRDT, so copies converge in any order.

Per record:
  fields   one multi-value register per header key   {dot: value}
  body     one multi-value register                  {dot: text}
  lines    one grow-only set per append-only section (evidence, log)
  alive    an enable-wins flag                       {dot}: an edit beats a concurrent delete
  ctx      every dot this copy has seen for the record

A dot is (session, counter). Every engine session takes a fresh session id, so a copy restored from
a backup can never reuse a dot. Joining two states is commutative, associative and idempotent, so
duplicated, reordered or dropped deliveries cannot make copies disagree.

What the files show is a pure function of the state (materialize): a key with concurrent values shows
the greatest and reports the rest; a body with concurrent values shows the greatest and the others
as conflict copies named <slug>--conflict-<hash8>. Saving any of them, or deleting a copy, resolves it.
"""
import copy
import hashlib

import json


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def h8(text):
    return sha(text)[:8]


def vkey(v):
    """A total order over every header value type: canonical rendering, then code point (PKF 0.3 §18).
    Raw Python values cannot be ordered: lists are unhashable and None, bool and str do not compare."""
    return json.dumps({"k": v}, sort_keys=True, ensure_ascii=False)


def uniq(values):
    seen, out = set(), []
    for v in values:
        k = vkey(v)
        if k not in seen:
            seen.add(k)
            out.append(v)
    return sorted(out, key=vkey)


def conflict_name(slug, text):
    """<slug>--conflict-<hash8>, the slug part cut so the whole name fits 80 characters."""
    suffix = f"--conflict-{h8(text)}"
    return slug[:80 - len(suffix)] + suffix


class DotReused(Exception):
    """Two different values carry the same dot: a copy reused a session after a restore."""


def join_fun(a, ca, b, cb):
    """Join two dot-to-value maps given each side's causal context."""
    for d in a.keys() & b.keys():
        if a[d] != b[d]:
            raise DotReused(f"{d}: {a[d]!r} vs {b[d]!r}")
    out = {d: v for d, v in a.items() if d in b or d not in cb}
    out.update({d: v for d, v in b.items() if d not in ca})
    return out


class Rec:
    def __init__(self):
        self.fields, self.body, self.lines, self.alive, self.ctx = {}, {}, {}, {}, set()

    def join(self, o):
        r = Rec()
        for k in set(self.fields) | set(o.fields):
            r.fields[k] = join_fun(self.fields.get(k, {}), self.ctx, o.fields.get(k, {}), o.ctx)
        r.body = join_fun(self.body, self.ctx, o.body, o.ctx)
        r.alive = join_fun(self.alive, self.ctx, o.alive, o.ctx)
        for s in set(self.lines) | set(o.lines):
            r.lines[s] = self.lines.get(s, set()) | o.lines.get(s, set())
        r.ctx = self.ctx | o.ctx
        return r

    def key(self):
        return (sorted((k, sorted(v.items())) for k, v in self.fields.items() if v), sorted(self.body.items()),
                sorted((s, sorted(x)) for s, x in self.lines.items()), sorted(self.alive), sorted(self.ctx))


def materialize(slug, rec):
    """The files a copy shows for one record, as a pure function of its state."""
    if not rec.alive:
        return {}
    header, report = {}, []
    for k, reg in sorted(rec.fields.items()):
        vals = uniq(reg.values())
        if vals:
            header[k] = vals[-1]
            if len(vals) > 1:
                report.append((k, vals[:-1]))
    bodies = sorted(set(rec.body.values()), key=sha)          # the greatest SHA-256 is shown
    main = bodies[-1] if bodies else ""
    lines = {s: sorted(x) for s, x in rec.lines.items()}
    out = {slug: (tuple(sorted(header.items())), main, tuple(sorted((s, tuple(v)) for s, v in lines.items())))}
    for other in bodies[:-1]:
        copy_header = dict(header, conflict_of=f"[[{slug}]]")
        if "id" in header:
            copy_header["id"] = f"{header['id']}--{h8(other)}"      # a derived id, the same on every copy
        out[conflict_name(slug, other)] = (tuple(sorted(copy_header.items())), other, ())
    return out


class Replica:
    def __init__(self, name):
        self.name, self.session, self.n, self.recs = name, f"{name}.0", 0, {}

    def restart(self, epoch):
        self.session, self.n = f"{self.name}.{epoch}", 0      # a fresh session id on every start

    def dot(self):
        self.n += 1
        return (self.session, self.n)

    def view(self, rid):
        return materialize(rid, self.recs[rid]).get(rid) if rid in self.recs else None

    def save(self, rid, header=None, body=None, append=None):
        """A local save, as the engine sees it after diffing the file: one dot for the whole save."""
        r = self.recs.setdefault(rid, Rec())
        d = self.dot()
        for k, v in (header or {}).items():
            r.fields[k] = {} if v is None else {d: v}
        if body is not None:
            r.body = {d: body}
        for s, line in (append or {}).items():
            r.lines.setdefault(s, set()).add(line)
        r.alive = {d: True}
        r.ctx.add(d)
        return d

    def delete(self, rid):
        """A delete is a change: it takes a dot, so a version vector can see it."""
        if rid in self.recs:
            self.recs[rid].alive = {}
            self.recs[rid].ctx.add(self.dot())

    def pull(self, other):
        for rid, r in other.recs.items():
            self.recs[rid] = self.recs[rid].join(r) if rid in self.recs else copy.deepcopy(r)

    def files(self):
        out = {}
        for rid, r in self.recs.items():
            out.update(materialize(rid, r))
        return out

    def state(self):
        return sorted((rid, r.key()) for rid, r in self.recs.items())
