"""Heading-path chunks, a DERIVED index (page 19r "chunks" idea, Core r8 §4.7), built on the normative
own-text definition (owntext.py, copied unchanged from proto/review3/evidence).

One chunk per section: the text before the first heading (if its own text is non-empty) and every
ATX heading outside fences. A chunk carries:
  target     record id                 rev       the record's revision (stale chunks are detectable)
  seq        0.. in document order     path      heading path, outermost first (JSON list of texts)
  start,end  UTF-8 byte offsets into the canonical body: the heading line through the line before the
             next heading of ANY level (so a parent's span excludes its children, like its own text)
  selector   first 16 hex of SHA-256 of the section's OWN TEXT (PKF §11): what a citation would carry
  breadcrumb title > ancestors > heading
  tokens     ceil(span bytes / 4): a retrieval hint only, never part of the record
Lone CR line endings: own text treats them as LF; offsets are then into the LF-normalised body and the
chunk says so (flag lf_normalised). Canonical bodies written by plainkeep never contain one.
"""
import json
import math

import owntext


def chunks_of(title, body):
    lf_norm = "\r" in body
    text = body.replace("\r\n", "\n").replace("\r", "\n") if lf_norm else body
    d = owntext.Doc(text)
    lines = text.split("\n")
    starts, off = [], 0
    for ln in lines:
        starts.append(off)
        off += len(ln.encode("utf-8")) + 1
    total = len(text.encode("utf-8"))

    def at(i):
        return starts[i] if i < len(starts) else total

    out = []
    first = d.headings[0][0] if d.headings else len(lines)
    root = d.own_text(None)
    if root:
        out.append({"path": [], "start": 0, "end": at(first), "selector": owntext.sel(root)})
    for k, (line, lvl, htext) in enumerate(d.headings):
        nxt = d.headings[k + 1][0] if k + 1 < len(d.headings) else len(lines)
        path = [d.headings[a][2] for a in d.ancestors(k)] + [htext]
        out.append({"path": path, "start": at(line), "end": min(at(nxt), total), "selector": owntext.sel(d.own_text(k))})
    for i, c in enumerate(out):
        c["seq"] = i
        c["breadcrumb"] = " > ".join([str(title or "")] + c["path"])
        c["tokens"] = math.ceil((c["end"] - c["start"]) / 4)
        c["lf_normalised"] = lf_norm
    return out


def rows_for(rid, rev, title, body):
    return [(rid, rev, c["seq"], json.dumps(c["path"], ensure_ascii=False), c["start"], c["end"], c["selector"],
             c["breadcrumb"], c["tokens"]) for c in chunks_of(title, body)]
