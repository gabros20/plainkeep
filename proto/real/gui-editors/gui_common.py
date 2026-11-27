"""Shared measurement for REAL GUI editor saves (Typora, Cursor). python3 -B, imported by the drivers.

Measurement approach reused from proto/real/git-vim/vim_saves.py: inode before/after (in place vs a new
file), which parts of the Core r8 4.7 catch-up signature changed (size, mtime_ns, ctime_ns, inode), whether
two user xattrs survive (a custom one and real Finder tags as a binary plist), the exact byte change, and
whether the PKF content hash (review4/files header_a canonical form) changed. Added here: line-ending
census (CRLF / lone CR / LF), trailing-space lines, smart punctuation counts, link occurrences
(review4/files links_a.extract), block anchors, and a folder poller that records names that appear while
the editor saves (temp files, backups).
"""
import difflib
import hashlib
import json
import os
import plistlib
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
R4 = os.path.normpath(os.path.join(HERE, "..", "..", "review4"))
sys.path.insert(0, os.path.join(R4, "files"))
sys.path.insert(0, os.path.join(R4, "mutation"))
import header_a as HA  # noqa: E402
import links_a as LA  # noqa: E402

XA_CUSTOM = "org.plainkeep.test"
XA_TAGS = "com.apple.metadata:_kMDItemUserTags"

# One rich PKF record. Every line exercises something an editor might rewrite.
FIXTURE_LINES = [
    "---",
    "type: note",
    "id: pk_gui_alpha",
    "title: \"Alpha: a test\"",
    "tags: [x, y] # topics",
    "up: \"[[beta]]\"",
    "n: 12.50",
    "aliases:",
    "  - Alpha One",
    "---",
    "# Alpha",
    "",
    "See [[beta]], [[beta#Details|the details]], [[beta#^blk1]] and [[beta|Beta alias]].",
    "A path link: [one](beta.md) and [two](<sub dir/gamma.md>) and ![[pic.png]].",
    "It's \"straight\" and “curly” and ‘single’ -- dash — em ... dots",
    "Hard break here  ",
    "trailing tab\t",
    "trailing spaces   ",
    "",
    "* star item",
    "+ plus item",
    "1) paren list",
    "",
    "A paragraph with a block anchor. ^blk1",
    "",
    "Setext heading",
    "==============",
    "",
    "| a | b |",
    "|---|:-:|",
    "| 1 | 2 |",
    "",
    "<!-- an html comment -->",
    "_under_ and *star* emphasis, __strong__, `code`, a\\_escaped\\_word",
    "Footnote ref[^1].",
    "",
    "[^1]: The footnote.",
    "",
    "- [ ] task open",
    "- [x] task done",
    "",
    "last line",
]


def fixture(eol="\n", final=True):
    t = eol.join(FIXTURE_LINES)
    return t + (eol if final else "")


BETA = "---\ntype: note\nid: pk_gui_beta\ntitle: Beta\n---\n# Beta\n\n## Details\n\nA paragraph. ^blk1\n"

VARIANTS = {
    "lf": fixture("\n"),
    "crlf": fixture("\r\n"),
    "cr": fixture("\r"),
    "noeol": fixture("\n", final=False),
}


def tag_plist():
    return plistlib.dumps(["PK-Test\n0", "Red\n6"], fmt=plistlib.FMT_BINARY)


def set_xattrs(p):
    subprocess.run(["xattr", "-w", XA_CUSTOM, "keep-me", p], check=True)
    subprocess.run(["xattr", "-wx", XA_TAGS, tag_plist().hex(), p], check=True)


def xattrs(p):
    r = subprocess.run(["xattr", p], capture_output=True, text=True)
    return sorted(x for x in r.stdout.split("\n") if x)


def chash(data):
    r = HA.parse(data)
    if not r["ok"]:
        return "ERR:" + r["code"]
    return HA.content_hash(HA.canonical(r["header"], r["body"]))[:16]


def census(data):
    t = data.decode("utf-8", "replace")
    crlf = t.count("\r\n")
    cr = t.count("\r") - crlf
    lf = t.count("\n") - crlf
    lines = re.split(r"\r\n|\r|\n", t)
    return {
        "crlf": crlf, "lone_cr": cr, "lf": lf,
        "final_eol": t.endswith("\n") or t.endswith("\r"),
        "trailing_ws_lines": sum(1 for x in lines if x != x.rstrip(" \t")),
        "curly": sum(t.count(c) for c in "“”‘’"),
        "straight_dq": t.count('"'), "apostrophe": t.count("'"),
        "emdash": t.count("—"), "endash": t.count("–"), "double_hyphen": t.count("--"),
        "ellipsis_char": t.count("…"),
        "bom": t.startswith("﻿"),
        "anchors": re.findall(r"\^[A-Za-z0-9-]+\s*$", t, flags=re.M),
    }


def pkf(data):
    r = HA.parse(data)
    if not r["ok"]:
        return {"ok": False, "code": r["code"]}
    h = r["header"]
    return {"ok": True, "id": dict(h).get("id"), "keys": [k for k, _ in h],
            "header": [[k, v] for k, v in h], "links": LA.extract(r["body"])}


def sig(st):
    return {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns, "ino": st.st_ino}


def snap(p):
    st = os.stat(p)
    with open(p, "rb") as f:
        data = f.read()
    return {"sig": sig(st), "nlink": st.st_nlink, "xattrs": xattrs(p), "data": data,
            "sha": hashlib.sha256(data).hexdigest()[:16]}


def compare(before, after):
    b, a = before["data"], after["data"]
    pb, pa = pkf(b), pkf(a)
    rec = {
        "in_place": before["sig"]["ino"] == after["sig"]["ino"],
        "sig_changed": [k for k in ("size", "mtime_ns", "ctime_ns", "ino") if before["sig"][k] != after["sig"][k]],
        "xattrs_before": before["xattrs"], "xattrs_after": after["xattrs"],
        "xattrs_lost": sorted(set(before["xattrs"]) - set(after["xattrs"])),
        "bytes_equal": b == a,
        "census_before": census(b), "census_after": census(a),
        "pkf_before": {k: v for k, v in pb.items() if k != "header"},
        "pkf_after": {k: v for k, v in pa.items() if k != "header"},
        "header_equal": pb.get("header") == pa.get("header"),
        "links_equal": pb.get("links") == pa.get("links"),
        "content_hash_before": chash(b), "content_hash_after": chash(a),
    }
    rec["content_hash_changed"] = rec["content_hash_before"] != rec["content_hash_after"]
    rec["diff"] = list(difflib.unified_diff(
        [repr(x) for x in re.split(r"(?<=\n)|(?<=\r)(?!\n)", b.decode("utf-8", "replace")) if x],
        [repr(x) for x in re.split(r"(?<=\n)|(?<=\r)(?!\n)", a.decode("utf-8", "replace")) if x],
        lineterm="", n=0))[2:80]
    return rec


class DirWatch:
    """Polls a folder (and optional extra folders) every ~1 ms; records every name seen that was not there
    at the start, and every inode the target path had."""

    def __init__(self, folders, target=None):
        self.folders = folders
        self.target = target
        self.base = {d: set(os.listdir(d)) for d in folders}
        self.seen = {d: set() for d in folders}
        self.inodes = []
        self.missing_at = 0
        self.stop = False
        self.t = threading.Thread(target=self.run, daemon=True)

    def run(self):
        while not self.stop:
            for d in self.folders:
                try:
                    for n in os.listdir(d):
                        if n not in self.base[d]:
                            self.seen[d].add(n)
                except OSError:
                    pass
            if self.target:
                try:
                    ino = os.stat(self.target).st_ino
                    if not self.inodes or self.inodes[-1] != ino:
                        self.inodes.append(ino)
                except FileNotFoundError:
                    self.missing_at += 1
            time.sleep(0.001)

    def __enter__(self):
        self.t.start()
        return self

    def __exit__(self, *a):
        self.stop = True
        self.t.join()

    def report(self):
        return {"names_seen": {d: sorted(v) for d, v in self.seen.items() if v},
                "target_inodes": self.inodes, "target_missing_polls": self.missing_at}


def write(p, text_or_bytes):
    data = text_or_bytes.encode() if isinstance(text_or_bytes, str) else text_or_bytes
    with open(p, "wb") as f:
        f.write(data)


def dumpj(path, obj):
    def enc(o):
        if isinstance(o, bytes):
            return o.decode("utf-8", "replace")
        if isinstance(o, set):
            return sorted(o)
        raise TypeError(type(o))
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=enc, ensure_ascii=False)
