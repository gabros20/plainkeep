#!/usr/bin/env python3
"""pksync: a persistent PKF replica over the per-record causal CRDT (python 3.9, stdlib only).

A replica is a folder of PKF records (<slug>.md, flat) plus .pk/ state:
  .pk/state.json    the CRDT state of every record, the materialised-file table, the version of the format
  .pk/pending.json  crash journal for materialize (what we are about to write)
  .pk/lock          flock: every mutating command holds it for its whole run

Commands (all take -C DIR; init takes DIR):
  init DIR --name N      create a replica
  scan                   turn edits made to the files (as an editor would) into CRDT operations with fresh dots
  export [--since VV]    delta bundle (JSON lines) of every record with a dot the peer's version vector lacks
  import FILE|-          scan, join the bundle in (all or nothing), materialize
  materialize            write files atomically; never clobber a file that changed since the last scan
  digest                 sha256 over sorted (path, content hash) of the files, and a digest of the CRDT state
  vv / inspect / verify  version vector / registers as JSON / check the files against the state
Env: PK_SESSION_MODE=fresh (default: a new random session on every process start) | persist (reuse one session
and its counter, stored in the state: the failure mode a restore-from-backup exposes);
PK_SYNC_IMPL=fixed (default) | orig (kernel/sync.py unchanged); PK_PAUSE=point:seconds (test hook).
"""
import argparse
import bisect
import fcntl
import gzip
import hashlib
import json
import os
import re
import secrets
import sys
import time
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import codec  # noqa: E402

if os.environ.get("PK_SYNC_IMPL") == "orig":
    import sync as S  # noqa: E402

else:
    import sync_fixed as S  # noqa: E402

FORMAT = "pksync-1"
SECTIONS = ("Evidence", "Log")           # the append-only sections
SEC_RE = re.compile(r"^## (Evidence|Log)\s*$")
HEAD_RE = re.compile(r"^#{1,6} ")


class Refuse(Exception):
    """A command refused to run; the replica is unchanged."""


# ------------------------------------------------------------------ small helpers
def nfc(s):
    return unicodedata.normalize("NFC", s)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pause(point):
    spec = os.environ.get("PK_PAUSE", "")
    if spec.startswith(point + ":"):
        time.sleep(float(spec.split(":", 1)[1]))


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write(path, data, tmpdir):
    os.makedirs(tmpdir, exist_ok=True)
    tmp = os.path.join(tmpdir, "t%s" % secrets.token_hex(6))
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.rename(tmp, path)
    fsync_dir(os.path.dirname(path))


def enc(v):
    if isinstance(v, codec.Num):
        return {"$n": str(v)}
    if isinstance(v, list):
        return [enc(x) for x in v]
    return v


def dec(v):
    if isinstance(v, dict):
        return codec.Num(v["$n"])
    if isinstance(v, list):
        return [dec(x) for x in v]
    return v


def jdump(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def vkey(v):
    return codec.canonical({"k": v}, "")


def uniq(values):
    seen = {}
    for v in values:
        seen.setdefault(vkey(v), v)
    return [seen[k] for k in sorted(seen)]


# ------------------------------------------------------------------ dots, ranges, version vectors
def to_ranges(dots):
    by = {}
    for s, n in dots:
        by.setdefault(s, []).append(n)
    out = {}
    for s, ns in by.items():
        ns.sort()
        rs = []
        for n in ns:
            if rs and n == rs[-1][1] + 1:
                rs[-1][1] = n
            elif not rs or n > rs[-1][1]:
                rs.append([n, n])
        out[s] = rs
    return out


def from_ranges(r):
    return {(s, n) for s, rs in r.items() for lo, hi in rs for n in range(lo, hi + 1)}


def merge_ranges(a, b):
    return to_ranges(from_ranges(a) | from_ranges(b))


class VV:
    """The set of dots a replica has seen, as per-session ranges."""
    def __init__(self, ranges):
        self.r = {s: sorted(map(tuple, rs)) for s, rs in ranges.items()}
        self.los = {s: [lo for lo, _ in rs] for s, rs in self.r.items()}

    def has(self, dot):
        s, n = dot
        rs = self.r.get(s)
        if not rs:
            return False
        i = bisect.bisect_right(self.los[s], n) - 1
        return i >= 0 and rs[i][0] <= n <= rs[i][1]

    def covers(self, dots):
        return all(self.has(d) for d in dots)


# ------------------------------------------------------------------ record <-> JSON
def ser(rec):
    return {"f": {k: [[list(d), enc(v)] for d, v in sorted(reg.items())] for k, reg in sorted(rec.fields.items()) if reg},
            "b": [[list(d), t] for d, t in sorted(rec.body.items())],
            "l": {s: sorted(x) for s, x in sorted(rec.lines.items()) if x},
            "a": [list(d) for d in sorted(rec.alive)],
            "c": to_ranges(rec.ctx)}


def deser(o):
    r = S.Rec()
    r.fields = {k: {tuple(d): dec(v) for d, v in reg} for k, reg in o["f"].items()}
    r.body = {tuple(d): t for d, t in o["b"]}
    r.lines = {s: set(x) for s, x in o["l"].items()}
    r.alive = {tuple(d): True for d in o["a"]}
    r.ctx = from_ranges(o["c"])
    return r


# ------------------------------------------------------------------ record bodies: main text + append-only sections
def split_body(body):
    main, secs, cur = [], {}, None
    for ln in body.split("\n"):
        m = SEC_RE.match(ln)
        if m:
            cur = m.group(1)
            secs.setdefault(cur, [])
            continue
        if HEAD_RE.match(ln):
            cur = None
        if cur:
            if ln.strip():
                secs[cur].append(ln.rstrip())
        else:
            main.append(ln)
    return codec.canon_body("\n".join(main)), secs


def join_body(main, secs):
    parts = [main.rstrip("\n")] if main.strip() else []
    for name in sorted(secs):
        if secs[name]:
            parts.append("## %s\n%s" % (name, "\n".join(sorted(set(secs[name])))))
    return "\n\n".join(parts)


def view_of(header, body):
    main, secs = split_body(body)
    return {"h": header, "b": main, "l": secs}


def view_of_text(text):
    h, b = codec.parse(text)
    return view_of(h, b)


# ------------------------------------------------------------------ the store
class Store:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.pk = os.path.join(self.root, ".pk")
        self.report = []
        self.lockf = None

    # -- locking and persistence
    def lock(self):
        self.lockf = open(os.path.join(self.pk, "lock"), "a+")
        fcntl.flock(self.lockf, fcntl.LOCK_EX)

    def load(self):
        with open(os.path.join(self.pk, "state.json"), "rb") as f:
            o = json.loads(f.read().decode("utf-8"))
        if o.get("format") != FORMAT:
            raise Refuse("unknown state format")
        self.meta = o["meta"]
        self.recs = {rid: deser(r) for rid, r in o["recs"].items()}
        self.mat = o["mat"]
        mode = os.environ.get("PK_SESSION_MODE", "fresh")
        if mode == "persist":
            self.session, self.n = self.meta["session"], self.meta["n"]
        else:
            self.session, self.n = "%s.%s" % (self.meta["name"], secrets.token_hex(4)), 0
        self.mode = mode
        self.recover()

    def save(self):
        self.meta["n"] = self.n
        o = {"format": FORMAT, "meta": self.meta, "mat": self.mat, "recs": {rid: ser(r) for rid, r in sorted(self.recs.items())}}
        atomic_write(os.path.join(self.pk, "state.json"), json.dumps(o, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
                     os.path.join(self.pk, "tmp"))

    def recover(self):
        """A crash during materialize leaves pending.json: adopt every file that did get written."""
        p = os.path.join(self.pk, "pending.json")
        if not os.path.exists(p):
            return
        try:
            pend = json.load(open(p))
        except ValueError:
            os.remove(p)
            return
        for path, want in pend.items():
            full = os.path.join(self.root, path)
            if want is None:                                   # a removal
                if not os.path.exists(full):
                    self.mat.pop(path, None)
            elif os.path.exists(full) and sha(open(full, "rb").read()) == want["raw"]:
                self.mat[path] = want["entry"]
        os.remove(p)
        self.report.append(("recovered", "", "adopted files from an interrupted materialize"))

    def dot(self):
        self.n += 1
        return (self.session, self.n)

    # -- vv
    def seen(self):
        s = set()
        for r in self.recs.values():
            s |= r.ctx
        return to_ranges(s)

    # -- scan -----------------------------------------------------------------------------------
    def list_files(self):
        """Names are keyed NFC. A file named in another form is renamed to NFC (APFS treats the forms as one name;
        a byte-exact filesystem would otherwise hold two files for one name)."""
        out = set()
        for e in list(os.scandir(self.root)):
            if e.is_file(follow_symlinks=False) and e.name.endswith(".md") and not e.name.startswith("."):
                n = nfc(e.name)
                if n != e.name:
                    new = os.path.join(self.root, n)
                    try:
                        if not os.path.exists(new) or os.path.samefile(new, e.path):
                            os.rename(e.path, new)
                        else:
                            self.report.append(("nfc-collision", e.name, "another file already has the NFC name; ignored"))
                            continue
                    except OSError as ex:
                        self.report.append(("nfc-rename-failed", e.name, str(ex)))
                out.add(n)
        return sorted(out)

    def state_view(self, rid):
        rec = self.recs.get(rid)
        if not rec:
            return {"h": {}, "b": "", "l": {}}
        h = {}
        for k, reg in rec.fields.items():
            if reg and k != "_slug":
                h[k] = uniq(reg.values())[-1]
        bodies = sorted(set(rec.body.values()), key=lambda t: (S.h8(t), t))
        return {"h": h, "b": bodies[-1] if bodies else "", "l": {s: sorted(x) for s, x in rec.lines.items()}}

    def op(self, rid, sets=None, removes=(), body=None, lines=None):
        """One save of one record: one dot. Only changed fields get the dot, so concurrent edits to other keys survive."""
        rec = self.recs.setdefault(rid, S.Rec())
        d = self.dot()
        for k, v in (sets or {}).items():
            rec.fields[k] = {d: v}
        for k in removes:
            rec.fields[k] = {}
        if body is not None:
            rec.body = {d: body}
        for sec, ls in (lines or {}).items():
            rec.lines.setdefault(sec, set()).update(ls)
        rec.alive = {d: True}
        rec.ctx.add(d)
        self.counts["ops"] += 1

    def diff_save(self, rid, base, new, stem_changed):
        """Compare the file (new view) with what the user last saw (base view); write ops for the difference."""
        sets, removes = {}, []
        for k, v in new["h"].items():
            if k not in base["h"] or vkey(base["h"][k]) != vkey(v):
                sets[k] = v
        for k in base["h"]:
            if k not in new["h"]:
                removes.append(k)
        if stem_changed is not None:
            sets["_slug"] = stem_changed
        body = new["b"] if new["b"] != base["b"] else None
        lines = {}
        for sec, ls in new["l"].items():
            add = set(ls) - set(base["l"].get(sec, ()))
            if add:
                lines[sec] = add
        rec = self.recs.get(rid)
        was_alive = bool(rec and rec.alive)
        if sets or removes or body is not None or lines or not was_alive:
            self.op(rid, sets, removes, body, lines)
            return True
        return False

    def scan(self):
        self.counts = {"ops": 0, "new": 0, "edited": 0, "deleted": 0, "resolved": 0}
        disk = self.list_files()
        on_disk = set(disk)
        changed, new_files = [], []
        for path in disk:
            full = os.path.join(self.root, path)
            st = os.stat(full)
            m = self.mat.get(path)
            sig = [st.st_mtime_ns, st.st_size]
            if m and m["stat"] == sig:
                continue
            raw = open(full, "rb").read()
            rawh = sha(raw)
            if m and m["raw"] == rawh:
                m["stat"] = sig
                continue
            (changed if m else new_files).append((path, raw, rawh, sig))
        gone = {p: m for p, m in self.mat.items() if p not in on_disk}
        gone_by_rid = {m["rid"]: p for p, m in gone.items() if m["kind"] == "main"}
        handled_gone = set()
        main_paths = {m["rid"]: p for p, m in self.mat.items() if m["kind"] == "main" and p in on_disk}

        def parse(path, raw):
            try:
                h, b = codec.parse(raw)
            except (codec.CodecError, UnicodeDecodeError) as e:
                self.report.append(("unparseable", path, str(e)))
                return None
            return h, b

        def adopt(path, raw, rawh, sig, h, b, rid, kind, slugstem):
            self.mat[path] = {"rid": rid, "kind": kind, "raw": rawh, "stat": sig, "text": codec.canonical(h, b), "stem": slugstem}

        for path, raw, rawh, sig in changed:
            m = self.mat[path]
            pr = parse(path, raw)
            if pr is None:
                continue
            h, b = pr
            if m["kind"] == "conflict":                                  # saving a conflict copy resolves with its text
                _, nb = codec.parse(m["text"])
                if b != nb:
                    _, newbody = codec.parse(raw)
                    self.op(m["rid"], body=split_body(newbody)[0])
                    self.counts["resolved"] += 1
                adopt(path, raw, rawh, sig, h, b, m["rid"], "conflict", m["stem"])
                continue
            rid = h.get("id")
            if not isinstance(rid, str) or rid != m["rid"]:
                self.report.append(("id-changed", path, "kept as the old record's file; id edits are ignored"))
                continue
            base = view_of_text(m["text"])
            if self.diff_save(rid, base, view_of(h, b), None):
                self.counts["edited"] += 1
            adopt(path, raw, rawh, sig, h, b, rid, "main", m["stem"])
        for path, raw, rawh, sig in new_files:
            pr = parse(path, raw)
            if pr is None:
                continue
            h, b = pr
            rid = h.get("id")
            if not isinstance(rid, str) or not h.get("type"):
                self.report.append(("no-id", path, "a record needs type and id; ignored"))
                continue
            stem = path[:-3]
            if rid in gone_by_rid:                                       # same id, old path gone: a rename (maybe edited)
                op = gone_by_rid[rid]
                handled_gone.add(op)
                base = view_of_text(gone[op]["text"])
                if self.diff_save(rid, base, view_of(h, b), nfc(stem)):
                    self.counts["edited"] += 1
                adopt(path, raw, rawh, sig, h, b, rid, "main", stem)
                continue
            if rid in main_paths and main_paths[rid] != path:
                self.report.append(("duplicate-id", path, "id already has a file; ignored"))
                continue
            base = self.state_view(rid)
            if self.diff_save(rid, base, view_of(h, b), nfc(stem)):
                self.counts["new"] += 1
            main_paths[rid] = path
            adopt(path, raw, rawh, sig, h, b, rid, "main", stem)
        for path, m in gone.items():
            if path in handled_gone:
                continue
            if m["kind"] == "main":
                rec = self.recs.get(m["rid"])
                if rec and rec.alive:
                    rec.alive = {}
                    rec.ctx.add(self.dot())                              # a delete is a change: it gets a dot
                    self.counts["deleted"] += 1
                    self.counts["ops"] += 1
            else:                                                        # deleting a conflict copy keeps the main body
                rec = self.recs.get(m["rid"])
                if rec and len(set(rec.body.values())) > 1:
                    self.op(m["rid"], body=self.state_view(m["rid"])["b"])
                    self.counts["resolved"] += 1
            del self.mat[path]
        return self.counts

    # -- materialize --------------------------------------------------------------------------
    def desired(self):
        """path -> (rid, kind, stem, canonical text), a pure function of the state."""
        want, taken = {}, {}
        for rid in sorted(self.recs):
            rec = self.recs[rid]
            if not rec.alive:
                continue
            slugs = sorted(set(nfc(v) for v in rec.fields.get("_slug", {}).values()))
            slug = slugs[-1] if slugs else rid
            slug = re.sub(r'[/\\:\x00-\x1f]', "-", slug).lstrip(".") or rid
            key = nfc(slug).casefold()
            if key in taken and taken[key] != rid:                       # same name, different ids: the later id is suffixed
                slug = "%s--%s" % (slug[:60], S.h8(rid))
                key = nfc(slug).casefold()
            taken[key] = rid
            files = S.materialize(slug, rec)
            for name, (hdr, body, lines) in files.items():
                header = {k: v for k, v in hdr if k != "_slug"}
                secs = {s: list(v) for s, v in lines}
                kind = "main" if name == slug else "conflict"
                if kind == "conflict":
                    header["conflict_of"] = "[[%s]]" % slug
                    header["id"] = "%s--%s" % (rid, name.rsplit("-", 1)[1])
                text = codec.canonical(header, join_body(body, secs))
                path = name + ".md"
                want[path] = (rid, kind, name, text)
        return want

    def materialize(self):
        want = self.desired()
        todo = {}
        stats = {"written": 0, "removed": 0, "kept-local-edit": 0, "unchanged": 0}
        for path, (rid, kind, stem, text) in want.items():
            full = os.path.join(self.root, path)
            m = self.mat.get(path)
            exists = os.path.exists(full)
            raw_now = open(full, "rb").read() if exists else None
            if m and exists and m["text"] == text and sha(raw_now) == m["raw"]:
                stats["unchanged"] += 1
                continue
            if exists and (not m or sha(raw_now) != m["raw"]):
                # an unscanned edit, or an unknown file in the way: leave it for the next scan
                if m is None and sha(raw_now) == sha(text.encode("utf-8")):
                    pass
                else:
                    stats["kept-local-edit"] += 1
                    self.report.append(("kept-local-edit", path, "changed since the last scan; not overwritten"))
                    continue
            todo[path] = ("w", rid, kind, stem, text)
        for path, m in list(self.mat.items()):
            if path in want:
                continue
            full = os.path.join(self.root, path)
            if not os.path.exists(full):
                del self.mat[path]
            elif sha(open(full, "rb").read()) == m["raw"]:
                todo[path] = ("d",)
            else:
                stats["kept-local-edit"] += 1
                self.report.append(("kept-local-edit", path, "removed upstream but edited here; kept for the next scan"))
        if not todo:
            return stats
        pend = {}
        for path, t in todo.items():
            if t[0] == "d":
                pend[path] = None
            else:
                _, rid, kind, stem, text = t
                pend[path] = {"raw": sha(text.encode("utf-8")), "entry": {"rid": rid, "kind": kind, "raw": sha(text.encode("utf-8")),
                                                                           "stat": [0, 0], "text": text, "stem": stem}}
        atomic_write(os.path.join(self.pk, "pending.json"), json.dumps(pend).encode(), os.path.join(self.pk, "tmp"))
        for i, (path, t) in enumerate(sorted(todo.items())):
            full = os.path.join(self.root, path)
            if t[0] == "d":
                os.remove(full)
                self.mat.pop(path, None)
                stats["removed"] += 1
            else:
                _, rid, kind, stem, text = t
                atomic_write(full, text.encode("utf-8"), os.path.join(self.pk, "tmp"))
                st = os.stat(full)
                self.mat[path] = {"rid": rid, "kind": kind, "raw": sha(text.encode("utf-8")), "stat": [st.st_mtime_ns, st.st_size],
                                  "text": text, "stem": stem}
                stats["written"] += 1
            if i == len(todo) // 2:
                pause("materialize-mid")
        self.save()
        os.remove(os.path.join(self.pk, "pending.json"))
        return stats

    # -- bundles --------------------------------------------------------------------------------
    def export(self, since):
        vv = VV(since or {})
        lines = []
        for rid in sorted(self.recs):
            rec = self.recs[rid]
            if since is None or not vv.covers(rec.ctx):
                lines.append(jdump({"t": "rec", "rid": rid, "s": ser(rec)}) + "\n")
        body = "".join(lines).encode("utf-8")
        head = jdump({"t": "hdr", "fmt": FORMAT, "from": self.meta["name"], "count": len(lines)}) + "\n"
        tail = jdump({"t": "end", "count": len(lines), "sha256": sha(body)}) + "\n"
        return head.encode() + body + tail.encode()

    @staticmethod
    def parse_bundle(data):
        """Validate completely before touching anything: header, count, trailer, checksum."""
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise Refuse("bundle is not valid UTF-8")
        if not text.endswith("\n"):
            raise Refuse("bundle truncated (no final newline)")
        lines = text.split("\n")[:-1]
        if len(lines) < 2:
            raise Refuse("bundle truncated (too short)")
        try:
            head, tail = json.loads(lines[0]), json.loads(lines[-1])
        except ValueError:
            raise Refuse("bundle corrupt (bad header or trailer)")
        if head.get("t") != "hdr" or head.get("fmt") != FORMAT:
            raise Refuse("not a pksync bundle")
        if tail.get("t") != "end":
            raise Refuse("bundle truncated (no trailer)")
        body = lines[1:-1]
        raw = "".join(l + "\n" for l in body).encode("utf-8")
        if tail.get("count") != len(body) or head.get("count") != len(body):
            raise Refuse("bundle corrupt (record count)")
        if tail.get("sha256") != sha(raw):
            raise Refuse("bundle corrupt (checksum)")
        out = {}
        try:
            for l in body:
                o = json.loads(l)
                out[o["rid"]] = deser(o["s"])
        except (ValueError, KeyError, TypeError) as e:
            raise Refuse("bundle corrupt (record: %s)" % e)
        return out

    def join_in(self, incoming):
        """All or nothing: compute every joined record first, then swap them in."""
        joined = {}
        for rid, r in incoming.items():
            joined[rid] = self.recs[rid].join(r) if rid in self.recs else r
        pause("import-after-join")
        changed = sum(1 for rid, j in joined.items() if rid not in self.recs or j.key() != self.recs[rid].key())
        self.recs.update(joined)
        return changed


# ------------------------------------------------------------------ digests
def files_digest(root):
    items = []
    for e in sorted(os.listdir(root)):
        if e.startswith(".") or not e.endswith(".md"):
            continue
        raw = open(os.path.join(root, e), "rb").read()
        try:
            h, b = codec.parse(raw)
            ch = codec.content_hash(h, b)
        except Exception:
            ch = "RAW:" + sha(raw)
        items.append((nfc(e), ch))
    items.sort()
    return sha(jdump(items).encode()), len(items)


def state_digest(st):
    return sha(jdump({rid: ser(r) for rid, r in sorted(st.recs.items())}).encode())


def inspect(st):
    out = {}
    for rid, r in sorted(st.recs.items()):
        out[rid] = {"alive": bool(r.alive),
                    "fields": {k: sorted([enc(v) for v in reg.values()], key=jdump) for k, reg in sorted(r.fields.items()) if reg},
                    "body": sorted(set(r.body.values())),
                    "lines": {s: sorted(x) for s, x in sorted(r.lines.items()) if x}}
    return out


# ------------------------------------------------------------------ commands
def open_store(a, lock=True):
    st = Store(a.C)
    if not os.path.exists(os.path.join(st.pk, "state.json")):
        raise Refuse("not a pksync replica: %s" % a.C)
    if lock:
        st.lock()
    st.load()
    return st


def finish(st, out):
    out["report"] = st.report
    print(json.dumps(out))


def cmd_init(a):
    root = os.path.abspath(a.dir)
    pk = os.path.join(root, ".pk")
    if os.path.exists(os.path.join(pk, "state.json")):
        raise Refuse("already initialised")
    os.makedirs(pk, exist_ok=True)
    st = Store(root)
    st.meta = {"name": a.name, "session": "%s.%s" % (a.name, secrets.token_hex(4)), "n": 0}
    st.recs, st.mat, st.session, st.n = {}, {}, st.meta["session"], 0
    st.save()
    print(json.dumps({"init": root, "name": a.name}))


def cmd_scan(a):
    st = open_store(a)
    c = st.scan()
    st.save()
    finish(st, {"scan": c, "session": st.session})


def cmd_materialize(a):
    st = open_store(a)
    s = st.materialize()
    st.save()
    finish(st, {"materialize": s})


def cmd_export(a):
    st = open_store(a)
    if not a.no_scan:
        st.scan()
        st.save()
    since = None
    if a.since is not None:
        since = json.loads(sys.stdin.read() if a.since == "-" else a.since)
    data = st.export(since)
    if a.gzip:
        data = gzip.compress(data, 6)
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


def cmd_import(a):
    st = open_store(a)
    data = sys.stdin.buffer.read() if a.file == "-" else open(a.file, "rb").read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    pause("import-after-read")
    incoming = Store.parse_bundle(data)                       # raises Refuse: nothing has been touched
    c = st.scan() if not a.no_scan else {}
    try:
        changed = st.join_in(incoming)
    except S.DotReused as e:
        raise Refuse("DotReused: %s" % e)
    pause("import-before-persist")
    st.save()
    out = {"import": {"records": len(incoming), "changed": changed}, "scan": c}
    if not a.no_materialize:
        out["materialize"] = st.materialize()
        st.save()
    finish(st, out)


def cmd_digest(a):
    st = open_store(a)
    fd, n = files_digest(st.root)
    print(json.dumps({"files": fd, "n_files": n, "state": state_digest(st), "n_records": len(st.recs),
                      "alive": sum(1 for r in st.recs.values() if r.alive)}))


def cmd_vv(a):
    st = open_store(a, lock=False)
    print(jdump(st.seen()))


def cmd_inspect(a):
    st = open_store(a, lock=False)
    print(jdump(inspect(st)))


def cmd_verify(a):
    st = open_store(a)
    want = st.desired()
    bad = []
    for path, (rid, kind, stem, text) in want.items():
        full = os.path.join(st.root, path)
        if not os.path.exists(full):
            bad.append(["missing", path])
        elif open(full, "rb").read() != text.encode("utf-8"):
            bad.append(["differs", path])
    for p in st.list_files():
        if p not in want:
            bad.append(["extra", p])
    print(json.dumps({"verify": "ok" if not bad else "bad", "problems": bad}))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pksync")
    ap.add_argument("-C", default=".", help="replica directory")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("dir"); p.add_argument("--name", required=True); p.set_defaults(f=cmd_init)
    p = sub.add_parser("scan"); p.set_defaults(f=cmd_scan)
    p = sub.add_parser("materialize"); p.set_defaults(f=cmd_materialize)
    p = sub.add_parser("export"); p.add_argument("--since"); p.add_argument("--no-scan", action="store_true")
    p.add_argument("--gzip", action="store_true"); p.set_defaults(f=cmd_export)
    p = sub.add_parser("import"); p.add_argument("file"); p.add_argument("--no-scan", action="store_true")
    p.add_argument("--no-materialize", action="store_true"); p.set_defaults(f=cmd_import)
    for n, f in (("digest", cmd_digest), ("vv", cmd_vv), ("inspect", cmd_inspect), ("verify", cmd_verify)):
        p = sub.add_parser(n); p.set_defaults(f=f)
    a = ap.parse_args(argv)
    try:
        a.f(a)
    except Refuse as e:
        print("pksync: refused: %s" % e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
