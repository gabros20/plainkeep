#!/usr/bin/env python3
"""Build a pk2 pilot vault from a plainkeep v1 vault, to test the design on real data.
Reads the source vault only.   python3 build_pilot.py SRC_VAULT OUT_DIR"""
import re, shutil, sys
from pathlib import Path

import pk2

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
if OUT.exists():
    shutil.rmtree(OUT)
pk2.init(OUT)
STATUS = {"superseded-in-part": "snapshot", "archived": "snapshot"}
skipped, counts = [], {}


def put(rel, fm, body):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(pk2.dump_fm({k: v for k, v in fm.items() if v not in (None, "", [])}) + "\n" + body.lstrip("\n"), encoding="utf-8")
    counts[rel.split("/")[0]] = counts.get(rel.split("/")[0], 0) + 1


def keep(fm, *keys):
    return {k: fm[k] for k in keys if k in fm}


hubs = []
for p in sorted(list((SRC / "wiki").rglob("*.md")) + list((SRC / "tasks").rglob("*.md")) +
                list((SRC / "journal").rglob("*.md")) + list((SRC / "inbox").rglob("*.md"))):
    fm, body = pk2.split_doc(p.read_text(encoding="utf-8", errors="replace"))
    rel, stem, old = p.relative_to(SRC).as_posix(), p.stem, fm.get("type", "")
    created = str(fm.get("created") or fm.get("date") or "")[:10]
    checked = str(fm.get("updated") or created)[:10]
    base = {"id": "pk-" + pk2.sha(rel)[:10], "title": fm.get("title") or stem, "created": created}
    meta = keep(fm, "description", "aliases", "tags", "related")
    st = STATUS.get(fm.get("status"), fm.get("status") or "active")
    if rel.startswith("journal/"):
        put(f"journal/{stem[:4]}/{stem[5:7]}/{stem}.md", {"type": "entry", "kind": "day", "created": stem}, body)
    elif rel.startswith("inbox/"):
        put(rel, {"type": "capture", "created": created}, body)
    elif old == "task":
        title = (re.search(r"^# (.+)$", body, re.M) or [None, stem])[1].strip()
        put(f"tasks/{created[:4]}/{pk2.slugify(title)}.md",
            {**base, "type": "task", "title": title, "status": fm.get("status"), "aliases": [stem]}, body)
    elif old == "research":
        put(f"reports/{stem}.md", {**base, "type": "report", "kind": "research", "status": st, "checked": checked, **meta}, body)
    elif old == "runbook":
        put(f"reports/{stem}.md", {**base, "type": "report", "kind": "runbook", "status": st, "checked": checked,
                                   "volatility": "slow", **meta}, body)
    elif old == "skill":
        put(f"reports/{stem}.md", {**base, "type": "report", "kind": "reference", "status": st, "checked": checked, **meta}, body)
    elif old == "note" and stem in ("conventions", "welcome"):
        skipped.append(rel)
    elif old == "note" and "hub" in stem:
        hubs.append(stem)
        put(f"maps/{stem}.md", {**base, "type": "map", "kind": "topic", **keep(fm, "description", "aliases", "tags")}, body)
    elif old in ("note", ""):
        n = pk2.words(body)
        if n <= 600:
            put(f"notes/{stem}.md", {**base, "type": "note", "kind": "concept", "status": "active", "checked": checked or "2026-07-06",
                                     "volatility": "medium", **meta}, body)
        else:
            put(f"reports/{stem}.md", {**base, "type": "report", "kind": "analysis", "status": st, "checked": checked, **meta}, body)
    elif old in ("project", "area"):
        put(f"projects/{stem}.md", {**base, "type": "project", "kind": old, "status": st if st in ("idea", "active", "paused", "done") else "active",
                                    **keep(fm, "description", "aliases", "tags", "repo")}, body)
    elif old == "client":
        put(f"companies/{stem}.md", {**base, "type": "company", "relationship": "client", **keep(fm, "aliases", "tags")}, body)
    elif old == "person":
        put(f"people/{stem}.md", {**base, "type": "person", **keep(fm, "aliases", "tags")}, body)
    elif old in ("file", "bookmark"):
        put(f"sources/{old}/{stem}.md", {**base, "type": "source", "kind": old, "origin": fm.get("path") or fm.get("url"),
                                         "captured": created, "sha256": pk2.sha(body.strip())}, body)
    else:
        skipped.append(rel)

home = OUT / "Home.md"
home.write_text(home.read_text() + "".join(f"- [[{h}]]\n" for h in hubs), encoding="utf-8")
print("pilot:", OUT)
print("records:", dict(sorted(counts.items())))
print("skipped:", skipped)
