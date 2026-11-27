"""R23 · Publish renders from a PINNED SNAPSHOT, and fails closed on content that can emit references.

pinned_publish(site, roots, mode):
  1. pin: an immutable copy of records, assets and module state at one instant, with a snapshot id
     (SHA-256 over the canonical copy); in the engine this is a snapshot read (Core §4.7), here a deep copy;
  2. evaluate the dependency closure on the snapshot (publish07.closure, unchanged);
  3. refuse any included record whose unfenced body holds content the closure cannot evaluate but a
     renderer could expand into references: a fenced block in UNSUPPORTED_BLOCKS, or an HTML element in
     UNSUPPORTED_HTML, or a Templater/Obsidian command (`<%`, `{{`);
  4. render from the SAME snapshot (publish07.render); the output names the snapshot id.
Live edits after step 1 cannot reach the output; the next publish sees them.
"""
import copy
import hashlib
import json
import re

import owntext
import publish07

UNSUPPORTED_BLOCKS = {"dataview", "dataviewjs", "query", "tasks", "js-engine", "tracker", "chart"}
UNSUPPORTED_HTML = re.compile(r"<(iframe|object|embed|script|link)\b", re.I)
COMMANDS = re.compile(r"<%|\{\{")


def pin(site):
    snap = copy.copy(site)
    snap.k = copy.deepcopy(site.k)
    snap.slugs = dict(site.slugs)
    snap.summaries = dict(site.summaries)
    blob = json.dumps({"records": snap.k.records, "assets": {n: {"b": a["bytes"], "o": a["owner"], "p": sorted(a["prov"])}
                                                             for n, a in snap.k.assets.items()},
                       "state": {"|".join(k): [v, sorted(p)] for k, (v, p) in snap.k.state.items()}},
                      sort_keys=True, default=str)
    return snap, hashlib.sha256(blob.encode()).hexdigest()[:16]


def unsupported(body):
    d = owntext.Doc(body)
    out = []
    for i, ln in enumerate(d.lines):
        if d.fenced[i]:
            m = re.match(r"^ {0,3}(`{3,}|~{3,})\s*([A-Za-z0-9_-]+)", ln)
            if m and (i == 0 or not d.fenced[i - 1]) and m.group(2).lower() in UNSUPPORTED_BLOCKS:
                out.append(f"block {m.group(2)}")
            continue
        if UNSUPPORTED_HTML.search(ln):
            out.append("html " + UNSUPPORTED_HTML.search(ln).group(1).lower())
        if COMMANDS.search(ln):
            out.append("command")
    return out


def pinned_publish(site, roots, mode="strict", after_pin=None, after_closure=None):
    snap, sid = pin(site)
    if after_pin:
        after_pin()
    included, refusals = publish07.closure(snap, roots)
    for t, n in sorted(included):
        if t == "record":
            for u in unsupported(snap.k.records[snap.slugs[n]]["body"]):
                refusals.append(([n, u], "unsupported content can emit references"))
    if after_closure:
        after_closure()
    out, hits = publish07.render(snap, included, refusals, mode)
    return out, refusals, hits, sid
