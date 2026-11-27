"""Shared harness helpers. The base dir (/tmp/pk-real-obsidian-<ts>) is read from $PKRO_BASE or the
scratchpad pointer file; the CDP port from $PKRO_PORT (default 9555)."""
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "review4" / "files" / "kit"))
from cdp import Obs  # noqa: E402
import reader  # noqa: E402  (the R20 conformance-kit reader: PKF header, canonical form, hash, resolver)

_PTR = Path("/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/pkro_base.txt")
BASE = Path(os.environ.get("PKRO_BASE") or _PTR.read_text().strip())
VAULT = BASE / "vault"
PORT = int(os.environ.get("PKRO_PORT", "9555"))
RUN = os.environ.get("PKRO_RUN", "1.14.4")          # label of the Obsidian app version under test
RESULTS = HERE / "results" / RUN
RESULTS.mkdir(parents=True, exist_ok=True)


def obs():
    return Obs(PORT)


def save(name, data):
    p = RESULTS / f"{name}.json"
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    return p


def pk_parse(text):
    r = reader.parse(text.encode("utf-8"))
    return r


def pk_hash(text):
    r = pk_parse(text)
    if not r["ok"]:
        return None
    return reader.content_hash(reader.canonical(r["header"], r["body"]))


def header_dict(text):
    r = pk_parse(text)
    return dict((k, v) for k, v in r["header"]) if r["ok"] else None


def classify(before, after, other_ids=()):
    """Authoritative (kit-reader) classification of one external change. other_ids: ids held by other files."""
    if before == after:
        return ["unchanged-bytes"]
    rb, ra = pk_parse(before), pk_parse(after)
    if not ra["ok"]:
        return ["unparseable:" + ra["code"]]
    if not rb["ok"]:
        return ["before-unparseable"]
    if pk_hash(before) == pk_hash(after):
        return ["presentation-only"]
    hb, ha = dict((k, v) for k, v in rb["header"]), dict((k, v) for k, v in ra["header"])
    out = []
    if "id" in hb and "id" not in ha:
        out.append("id-removed")
    elif hb.get("id") != ha.get("id"):
        out.append("id-changed")
    if ha.get("id") and ha["id"][1] in other_ids:
        out.append("id-duplicated")
    for k in sorted(set(hb) | set(ha)):
        if k == "id":
            continue
        if k not in ha:
            out.append("property-removed:" + k)
        elif k not in hb:
            out.append("property-added:" + k)
        elif hb[k] != ha[k]:
            a, b = hb[k], ha[k]
            lossy = a[0] == "n" and b[0] == "n" and float(a[1]) == float(b[1])
            out.append(("property-coerced:" if a[0] != b[0] or lossy else "property-edited:") + f"{k}:{a}->{b}")
    import re
    def anchors(body):
        res, sec = {}, ""
        for ln in body.split("\n"):
            m = re.match(r" {0,3}#{1,6}[ \t]+(.*?)[ \t]*$", ln)
            if m:
                sec = m.group(1)
            a = re.search(r"(?:^|[ \t])\^([A-Za-z0-9-]+)[ \t]*$", ln)
            if a:
                res[a.group(1)] = sec
        return res
    ab, aa = anchors(rb["body"]), anchors(ra["body"])
    for a in ab:
        if a not in aa:
            out.append("anchor-removed:" + a)
        elif aa[a] != ab[a]:
            out.append("anchor-moved:" + a)

    def sect(body, name):
        lines, keep, lvl = body.split("\n"), None, 0
        for ln in lines:
            m = re.match(r" {0,3}(#{1,6})[ \t]+(.*?)[ \t]*$", ln)
            if m and keep is not None and len(m.group(1)) <= lvl:
                break
            if keep is not None:
                keep.append(re.sub(r"[ \t]*\^[A-Za-z0-9-]+[ \t]*$", "", ln).rstrip(" \t"))
            if m and m.group(2) == name and keep is None:
                keep, lvl = [], len(m.group(1))
        return "\0absent" if keep is None else re.sub(r"\n{3,}", "\n\n", "\n".join(keep)).strip("\n")
    sealed = hb.get("sealed")
    if sealed and sealed[0] == "list":
        for s in sealed[1]:
            if s[0] == "s" and sect(rb["body"], s[1]) != sect(ra["body"], s[1]):
                out.append("sealed-changed:" + s[1])
    if reader.canonical([], rb["body"]) != reader.canonical([], ra["body"]) and not any(c.startswith(("anchor", "sealed")) for c in out):
        out.append("body-edited")
    return out or ["content-changed"]


def wait(s):
    time.sleep(s)
