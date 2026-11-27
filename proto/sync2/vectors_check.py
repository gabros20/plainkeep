#!/usr/bin/env python3
"""Run the codec conformance vectors and a Unicode probe on this machine; print one JSON document.
Usage: vectors_check.py [vectors.json]   (the driver runs it on both machines and diffs the output)"""
import hashlib
import json
import os
import platform
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import codec  # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "vectors", "codec.json")
vecs = json.load(open(path, encoding="utf-8"))
cases, fails = [], []
for v in vecs:
    if "error" in v:
        try:
            codec.parse(v["input"])
            res, ok = "ACCEPTED", False
        except codec.CodecError:
            res, ok = "rejected", True
        cases.append([v["name"], res])
    else:
        h, b = codec.parse(v["input"])
        canon = codec.canonical(h, b)
        ch = codec.content_hash(h, b)
        h2, b2 = codec.parse(canon)
        row = codec.to_json(h)
        ok = (canon == v["canonical"] and ch == v["hash"] and row == v["row_header"]
              and codec.canonical(h2, b2) == canon and codec.to_json(codec.from_json(row)) == row)
        cases.append([v["name"], ch, hashlib.sha256(row.encode()).hexdigest()[:16]])
    if not ok:
        fails.append(v["name"])

# normalisation forms: the codec must NOT normalise, so NFC and NFD titles hash differently, identically on every machine
nf = {}
for label, s in (("cafe", "Café"), ("hangul", "각"), ("angstrom", "Å"), ("kelvin", "K"), ("a-ring", "Å")):
    for form in ("NFC", "NFD", "NFKC"):
        t = unicodedata.normalize(form, s)
        nf["%s/%s" % (label, form)] = [codec.content_hash({"type": "note", "id": "x", "title": t}, ""),
                                       hashlib.sha256(t.encode("utf-8")).hexdigest()[:12]]

# every code point's NFC and NFD, digested: shows where two Unicode database versions disagree
d = {"NFC": hashlib.sha256(), "NFD": hashlib.sha256()}
changed = {"NFC": [], "NFD": []}
for cp in range(0x110000):
    if 0xD800 <= cp <= 0xDFFF:
        continue
    c = chr(cp)
    for form in d:
        r = unicodedata.normalize(form, c)
        d[form].update(("%x>%s;" % (cp, ",".join("%x" % ord(x) for x in r))).encode())
        if r != c:
            changed[form].append(cp)
out = {"python": platform.python_version(), "machine": platform.machine(), "unidata": unicodedata.unidata_version,
       "n_cases": len(cases), "failures": fails, "cases": cases, "nf": nf,
       "unicode_nfc_all": d["NFC"].hexdigest(), "unicode_nfd_all": d["NFD"].hexdigest(),
       "nfc_changes": len(changed["NFC"]), "nfd_changes": len(changed["NFD"]),
       "nfd_set_sha": hashlib.sha256(",".join("%x" % c for c in changed["NFD"]).encode()).hexdigest()}
print(json.dumps(out, sort_keys=True))
