"""R19: the log's wire contract, version 1 (PKJ1).

A segment is UTF-8 text, LF line ends, ending in LF:
    line 0      header   {"pkj":1,"vault":V,"ctx":C,"author":M,"from":a,"to":b,"prev":H,"epoch":E}
    lines 1..n  one operation each
    line n+1    trailer  {"count":n,"sha256":<hex sha256 of every byte before the trailer line>}
File name: plainkeep/log/<author>/<from:010d>-<to:010d>-<sha256(file)[:16]>.pkj

Canonical bytes: every line is canonical JSON (keys sorted, no whitespace, ensure_ascii=False, strings in NFC,
integers only, |n| < 2^53, no duplicate keys, no floats). A reader re-encodes each parsed line and refuses the
segment if the bytes differ, so one content has exactly one byte string and one hash.

Counter ranges: 1 <= from <= to < 2^53, to - from + 1 == count, operation i carries dot "<author>:<from+i>".
Head rule: segment S extends the chain at head (to, hash) iff S.from == to + 1 and S.prev == hash; the first
segment of a member has from == 1 and prev == "".
Fork rule: two valid segments of one author and context that carry the same dot with different operation
bytes (equivalently: overlapping counter ranges and different hashes, or the same prev and different hashes).
An operation's identity is its uid "<dot>#<sha256(canonical op)[:16]>"; causal contexts name uids, so a fork
can never make a reference ambiguous.

Limits are scaled in the model (real values in brackets): an op <= 4 KiB [1 MiB], <= 64 ops [10,000] and
<= 32 KiB [4 MiB] per segment, 128-char ids. Checkpoint chunks are 1,500 bytes [4 MiB].
"""
import hashlib
import json
import re
import unicodedata

VERSION = 1
MAX_OP = 4096
MAX_OPS = 64
MAX_SEG = 32 * 1024
MAX_COUNTER = (1 << 53) - 1
MAX_ID = 128
CHUNK = 1500
KINDS = {"create", "put", "move", "delete", "restore", "resolve", "revert", "join", "retire", "fence", "revoke"}
REGS = {"body", "loc", "exist", "row", "blob"}
UID_RE = re.compile(r"^[A-Za-z0-9_~.-]{1,64}:[1-9][0-9]{0,15}#[0-9a-f]{16}$")
MEMBER_RE = re.compile(r"^[A-Za-z0-9_~.-]{1,64}$")


class WireError(Exception):
    def __init__(self, code, msg=""):
        super().__init__(f"{code}: {msg}")
        self.code = code


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def _nfc(o):
    if isinstance(o, str):
        return unicodedata.normalize("NFC", o)
    if isinstance(o, list):
        return [_nfc(x) for x in o]
    if isinstance(o, dict):
        return {_nfc(k): _nfc(v) for k, v in o.items()}
    return o


def _check_values(o):
    if isinstance(o, bool) or o is None or isinstance(o, str):
        return
    if isinstance(o, float):
        raise WireError("noncanonical", "float")
    if isinstance(o, int):
        if abs(o) > MAX_COUNTER:
            raise WireError("range", "integer out of range")
        return
    if isinstance(o, list):
        for x in o:
            _check_values(x)
        return
    if isinstance(o, dict):
        for k, v in o.items():
            _check_values(v)
        return
    raise WireError("schema", f"type {type(o)}")


def canon(o):
    return json.dumps(_nfc(o), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _no_dups(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise WireError("dup_key", k)
        out[k] = v
    return out


def parse_line(line):
    try:
        o = json.loads(line, object_pairs_hook=_no_dups, parse_float=lambda s: (_ for _ in ()).throw(
            WireError("noncanonical", "float")), parse_constant=lambda s: (_ for _ in ()).throw(
            WireError("noncanonical", s)))
    except WireError:
        raise
    except ValueError as e:
        raise WireError("encoding", str(e)[:60])
    _check_values(o)
    if canon(o) != line:
        raise WireError("noncanonical", line[:40])
    return o


def op_hash(op):
    return sha(canon(op))[:16]


def uid(op):
    return f"{op['dot']}#{op_hash(op)}"


def dot_member(d):
    return d.rsplit(":", 1)[0]


def dot_n(d):
    return int(d.split("#")[0].rsplit(":", 1)[1])


def uid_dot(u):
    return u.split("#")[0]


def check_op(op, author, n):
    if not isinstance(op, dict):
        raise WireError("schema", "op not an object")
    for k in ("dot", "kind", "rid", "w", "ctx", "depth"):
        if k not in op:
            raise WireError("schema", f"missing {k}")
    if op["dot"] != f"{author}:{n}":
        raise WireError("dot_order", f"{op['dot']} != {author}:{n}")
    if op["kind"] not in KINDS:
        raise WireError("schema", f"kind {op['kind']}")
    if not isinstance(op["rid"], str) or not (0 < len(op["rid"]) <= MAX_ID):
        raise WireError("schema", "rid")
    if not isinstance(op["w"], dict) or not set(op["w"]) <= REGS:
        raise WireError("schema", "registers")
    if not isinstance(op["ctx"], dict) or not set(op["ctx"]) <= REGS:
        raise WireError("schema", "ctx registers")
    for reg, refs in op["ctx"].items():
        if not isinstance(refs, list) or refs != sorted(set(refs)) or not refs:
            raise WireError("schema", "ctx refs not sorted/unique/non-empty")
        for r in refs:
            if not isinstance(r, str) or not UID_RE.match(r):
                raise WireError("schema", f"ctx ref {r!r} is not a uid")
    if not isinstance(op["depth"], dict) or set(op["depth"]) != set(op["w"]):
        raise WireError("schema", "depth keys")
    for v in op["depth"].values():
        if not isinstance(v, int) or isinstance(v, bool) or v < 1:
            raise WireError("schema", "depth")
    if len(canon(op).encode()) > MAX_OP:
        raise WireError("limit_op", str(len(canon(op))))


def encode(vault, ctx, author, frm, prev, epoch, ops):
    if not MEMBER_RE.match(author):
        raise WireError("schema", "author")
    if not ops or len(ops) > MAX_OPS:
        raise WireError("limit_seg", "op count")
    to = frm + len(ops) - 1
    if frm < 1 or to > MAX_COUNTER:
        raise WireError("range", "counter")
    for i, o in enumerate(ops):
        check_op(o, author, frm + i)
    head = canon({"pkj": VERSION, "vault": vault, "ctx": ctx, "author": author, "from": frm, "to": to,
                  "prev": prev, "epoch": epoch})
    body = head + "\n" + "".join(canon(o) + "\n" for o in ops)
    t = body + canon({"count": len(ops), "sha256": sha(body)}) + "\n"
    if len(t.encode()) > MAX_SEG:
        raise WireError("limit_seg", str(len(t)))
    return t


def seg_name(author, frm, to, text):
    return f"plainkeep/log/{author}/{frm:010d}-{to:010d}-{sha(text)[:16]}.pkj"


def name_fields(path):
    """(author, from, to, hash16) from a segment path, or None."""
    m = re.match(r"^plainkeep/log/([^/]+)/(\d{10})-(\d{10})-([0-9a-f]{16})\.pkj$", path)
    if not m:
        return None
    return m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)


def decode(t, vault=None):
    """Return (header, ops) for a valid segment, or raise WireError with a code."""
    if t is None:
        raise WireError("missing")
    if len(t.encode()) > MAX_SEG:
        raise WireError("limit_seg", "bytes")
    if not t.endswith("\n"):
        raise WireError("trailer", "no final LF")
    lines = t[:-1].split("\n")
    if len(lines) < 3:
        raise WireError("trailer", "too short")
    head = parse_line(lines[0])
    if head.get("pkj") != VERSION:
        raise WireError("version", str(head.get("pkj")))
    if set(head) != {"pkj", "vault", "ctx", "author", "from", "to", "prev", "epoch"}:
        raise WireError("schema", "header keys")
    tr = parse_line(lines[-1])
    if set(tr) != {"count", "sha256"}:
        raise WireError("trailer", "keys")
    body = "\n".join(lines[:-1]) + "\n"
    if tr["sha256"] != sha(body):
        raise WireError("trailer", "sha256")
    ops = [parse_line(x) for x in lines[1:-1]]
    if tr["count"] != len(ops) or len(ops) > MAX_OPS:
        raise WireError("count")
    a, frm, to = head["author"], head["from"], head["to"]
    if not isinstance(a, str) or not MEMBER_RE.match(a):
        raise WireError("schema", "author")
    if not (isinstance(frm, int) and isinstance(to, int) and 1 <= frm <= to <= MAX_COUNTER):
        raise WireError("range", f"{frm}-{to}")
    if to - frm + 1 != len(ops):
        raise WireError("range", "count")
    if (frm == 1) != (head["prev"] == ""):
        raise WireError("range", "first segment and prev")
    if vault is not None and head["vault"] != vault:
        raise WireError("vault")
    for i, o in enumerate(ops):
        check_op(o, a, frm + i)
    return head, ops


def extends(head, prev_to, prev_hash):
    return head["from"] == prev_to + 1 and head["prev"] == prev_hash


# ---------------------------------------------------------------- checkpoints
def ckpt_files(owner, state_data, meta):
    """A checkpoint: chunks of canonical state bytes plus a manifest written last. Its id is the sha256 of
    the state bytes; custody receipts name that exact id."""
    data = canon(state_data)
    cid = sha(data)
    chunks = [data[i:i + CHUNK] for i in range(0, len(data), CHUNK)] or [""]
    base = f"plainkeep/ckpt/{owner}/{cid[:16]}/"
    files = {base + f"c{i:04d}": c for i, c in enumerate(chunks)}
    man = dict(meta, pkc=VERSION, owner=owner, id=cid, chunks=[sha(c) for c in chunks], bytes=len(data))
    files[base + "manifest.json"] = canon(man)
    return cid, base, files


def ckpt_read(tree, man_path):
    """(manifest, state_data) of a verified checkpoint, or None."""
    try:
        man = parse_line(tree.get(man_path) or "")
    except WireError:
        return None
    if man.get("pkc") != VERSION:
        return None
    base = man_path[:-len("manifest.json")]
    parts = [tree.get(base + f"c{i:04d}") for i in range(len(man.get("chunks", [])))]
    if any(p is None or sha(p) != h for p, h in zip(parts, man["chunks"])):
        return None
    data = "".join(parts)
    if sha(data) != man["id"] or len(data) != man["bytes"]:
        return None
    try:
        return man, json.loads(data)
    except ValueError:
        return None
