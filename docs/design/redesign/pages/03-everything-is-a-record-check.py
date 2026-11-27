#!/usr/bin/env python3
"""Mechanical checks for vault layout v2, draft 3 ("everything is a record").

Reads a real vault READ-ONLY, re-files every record under the draft-3 rules into a pilot folder,
and tests the design's claims against the data. Stdlib only.

    python3 03-everything-is-a-record-check.py <vault> <pilot-out-dir>

Each check prints PASS / WEAK / FAIL with the numbers behind it. A claim that cannot be tested
mechanically is listed at the end as NOT TESTED, so silence is never read as success.
"""
import json, re, shutil, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path

VAULT, OUT = Path(sys.argv[1]), Path(sys.argv[2])

# ---- the design under test, as data --------------------------------------------------------
# old type -> (new type, kind). None = the old type does not decide it (a human/model judgment).
TYPE_MAP = {
    "research": ("note", "report"), "note": ("note", "idea"), "runbook": ("note", "runbook"),
    "decision": ("note", "decision"), "client": ("company", "client"),
    "project": ("project", "project"), "area": ("project", "area"), "person": ("person", ""),
    "file": ("source", "file"), "bookmark": ("source", "bookmark"), "task": ("task", ""),
    "journal": ("journal", "day"), "skill": None, "index": None, "": None,
}
COLLECTION = {"note": "notes", "map": "maps", "company": "companies", "project": "projects",
              "person": "people", "source": "sources", "task": "tasks", "journal": "journal",
              "capture": "inbox"}
STATUS = {"note": {"draft", "active", "snapshot", "superseded"},
          "task": {"inbox", "active", "waiting", "done", "dropped"},
          "project": {"idea", "active", "paused", "done"}}
CORE_KEYS = {"id", "type", "kind", "title", "description", "status", "created", "updated", "tags",
             "projects", "sources", "author", "written_by", "verified_by", "verified_at",
             "review_after", "superseded_by"}
MAP_MIN_LINKS, MAP_DENSITY = 8, 2.0     # "mostly links": >= 8 links and >= 2 links per 100 words

LINK = re.compile(r"\[\[([^\]|#]+)(#[^\]|]*)?(\|[^\]]*)?\]\]")
RELLINK = re.compile(r"\]\((\.{1,2}/[^)\s]+\.md[^)]*)\)")


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:70]


def parse(text):
    """Flat frontmatter reader: scalars, flow lists, block lists, folded continuation lines.
    Returns (dict, body, unparsed_lines). Anything else is counted, not guessed at."""
    if not text.startswith("---"):
        return {}, text, []
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text, []
    fm, bad, key = {}, [], None
    for ln in text[3:end].splitlines():
        if not ln.strip():
            continue
        m = re.match(r"^([A-Za-z0-9_\-]+):\s*(.*)$", ln)
        if m:
            key, val = m.group(1), m.group(2).strip()
            fm[key] = [x.strip().strip("'\"") for x in val[1:-1].split(",") if x.strip()] \
                if val.startswith("[") and val.endswith("]") else (val.strip("'\"") if val else [])
        elif ln.lstrip().startswith("- ") and key and isinstance(fm.get(key), list):
            fm[key].append(ln.lstrip()[2:].strip().strip("'\""))
        elif ln.startswith((" ", "\t")) and key and isinstance(fm.get(key), str):
            fm[key] += " " + ln.strip()                    # folded scalar continuation
        elif ln.startswith((" ", "\t")) and key and fm.get(key) == []:
            fm[key] = ln.strip()                           # scalar that started on the next line
        else:
            bad.append(ln)
    return fm, text[end + 4:], bad


# ---- load ---------------------------------------------------------------------------------
recs = []
for root in ("wiki", "tasks", "journal", "inbox"):
    for p in sorted((VAULT / root).rglob("*.md")):
        fm, body, bad = parse(p.read_text(encoding="utf-8", errors="replace"))
        old = fm.get("type", "") if isinstance(fm.get("type", ""), str) else ""
        if root == "journal":
            old = "journal"
        words = len(re.findall(r"\w+", body))
        links = [m.group(1).strip().split("/")[-1] for m in LINK.finditer(body)]
        recs.append(dict(src=p, rel=str(p.relative_to(VAULT)), fm=fm, body=body, bad=bad, old=old,
                         words=words, links=links, rellinks=RELLINK.findall(body),
                         oldslug=p.stem, root=root))

# ---- re-file under draft 3 ------------------------------------------------------------------
undecided = []
for r in recs:
    fm = r["fm"]
    if r["root"] == "inbox":
        r["type"], r["kind"] = "capture", ""
    else:
        hit = TYPE_MAP.get(r["old"], None)
        if hit is None:
            undecided.append(r); r["type"], r["kind"] = None, ""
            continue
        r["type"], r["kind"] = hit
    r["density"] = 100.0 * len(r["links"]) / max(r["words"], 1)
    if r["type"] == "note" and len(r["links"]) >= MAP_MIN_LINKS and r["density"] >= MAP_DENSITY:
        r["type"], r["kind"] = "map", "topic"
    title = fm.get("title") if isinstance(fm.get("title"), str) else ""
    r["slug"] = slugify(title) if r["type"] == "task" and title else r["oldslug"]
    c = COLLECTION[r["type"]]
    if r["type"] == "task":
        year = str(fm.get("created", ""))[:4]
        r["path"] = f"{c}/{year or 'NOYEAR'}/{r['slug']}.md"
    elif r["type"] == "journal":
        r["path"] = f"{c}/{r['slug'][:4]}/{r['slug'][5:7]}/{r['slug']}.md"
    elif r["type"] == "source":
        r["path"] = f"{c}/{r['kind']}s/{r['slug']}.md"
    else:
        r["path"] = f"{c}/{r['slug']}.md"

filed = [r for r in recs if r["type"]]
by_slug = defaultdict(list)
for r in filed:
    by_slug[r["slug"]].append(r)
old2new = {r["oldslug"]: r["slug"] for r in filed}
results = []


def report(status, name, detail):
    results.append(status)
    print(f"\n[{status}] {name}\n  " + "\n  ".join(detail))


def pct(a, b):
    return f"{a}/{b} ({100 * a // max(b, 1)}%)"


# ---- 1. the path is a lookup ---------------------------------------------------------------
dup_paths = [p for p, n in Counter(r["path"] for r in filed).items() if n > 1]
dup_slugs = {s: [x["path"] for x in v] for s, v in by_slug.items() if len(v) > 1}
coll_clash = sorted(set(COLLECTION.values()) & set(by_slug))
noyear = [r["rel"] for r in filed if "NOYEAR" in r["path"]]
ok = not (dup_paths or dup_slugs or coll_clash or noyear)
report("PASS" if ok and len(undecided) < 0.1 * len(recs) else "WEAK" if ok else "FAIL",
       "1. A path follows from the type alone",
       [f"filed mechanically: {pct(len(filed), len(recs))}; old type does not decide: {len(undecided)}",
        f"  undecided by old type: {dict(Counter(r['old'] or 'NONE' for r in undecided))}",
        f"duplicate paths: {len(dup_paths)}; duplicate slugs across collections: {len(dup_slugs)} {list(dup_slugs)[:4]}",
        f"record slugs equal to a collection-map name (maps/tasks.md etc.): {coll_clash}",
        f"tasks with no `created` year for the split: {len(noyear)}"])

# ---- 2. links survive the re-filing --------------------------------------------------------
allslugs, total, broken, renamed, pathq = set(by_slug), 0, Counter(), 0, 0
for r in filed:
    for t in r["links"]:
        total += 1
        if t in allslugs:
            continue
        if old2new.get(t) in allslugs:
            renamed += 1
        else:
            broken[t] += 1
    pathq += sum(1 for m in LINK.finditer(r["body"]) if "/" in m.group(1))
rel = sum(len(r["rellinks"]) for r in filed)
report("PASS" if not (renamed or rel or broken) else "WEAK",
       "2. Moving files breaks no link",
       [f"wikilinks: {total}; resolve by filename after the move: {total - renamed - sum(broken.values())}",
        f"point at a file the design renames (readable task names): {renamed}  -> needs alias or rewrite",
        f"already dangling today: {sum(broken.values())} to {len(broken)} targets, e.g. {list(broken)[:4]}",
        f"relative markdown links ](../x.md) that break on ANY move: {rel}",
        f"path-qualified wikilinks [[folder/x]]: {pathq}"])

# ---- 3. "a map is mostly links" separates maps from notes -----------------------------------
notes = [r for r in filed if r["type"] in ("note", "map")]
ranked = sorted(notes, key=lambda r: -r["density"])[:10]
hubs = [r for r in notes if "hub" in r["oldslug"]]
missed = [r["oldslug"] for r in hubs if r["type"] != "map"]
extra = [r["oldslug"] for r in notes if r["type"] == "map" and "hub" not in r["oldslug"]]
report("PASS" if not missed and len(extra) <= 2 else "WEAK",
       "3. The map-or-note test (links per 100 words) is decidable",
       [f"threshold: >= {MAP_MIN_LINKS} links and >= {MAP_DENSITY} per 100 words",
        f"notes named *-hub classified as map: {len(hubs) - len(missed)}/{len(hubs)}; missed: {missed}",
        f"other notes the rule calls maps: {extra}",
        "densest notes: " + "; ".join(f"{r['oldslug'][:28]}={r['density']:.1f}/{len(r['links'])}L" for r in ranked[:6])])

# ---- 4. navigation: Home -> maps -> records ---------------------------------------------------
inbound = defaultdict(set)
for r in filed:
    for t in r["links"]:
        t = t if t in allslugs else old2new.get(t)
        if t and t != r["slug"]:
            inbound[t].add(r["slug"])
kind_of = {r["slug"]: r["type"] for r in filed}
knowledge = [r for r in filed if r["type"] == "note"]
from_map = [r for r in knowledge if any(kind_of[s] == "map" for s in inbound[r["slug"]])]
from_nav = [r for r in knowledge if any(kind_of[s] in ("map", "project") for s in inbound[r["slug"]])]
orphans = [r for r in knowledge if not inbound[r["slug"]]]
report("PASS" if len(from_nav) >= 0.8 * len(knowledge) else "WEAK" if len(from_nav) >= 0.5 * len(knowledge) else "FAIL",
       "4. Notes are reachable through curated maps",
       [f"notes linked from at least one topic map: {pct(len(from_map), len(knowledge))}",
        f"notes linked from a map or a project record: {pct(len(from_nav), len(knowledge))}",
        f"notes with no inbound link at all (only a collection view or search finds them): {pct(len(orphans), len(knowledge))}",
        f"topic maps existing in the data: {sum(1 for r in filed if r['type'] == 'map')}"])

# ---- 5. project membership exists as data ----------------------------------------------------
projects = {r["slug"] for r in filed if r["type"] == "project"}
linked = [r for r in filed if r["type"] in ("note", "task", "map") and
          (set(old2new.get(t, t) for t in r["links"]) & projects or inbound[r["slug"]] & projects)]
tagged = [r for r in filed if r["type"] in ("note", "task", "map") and
          set(r["fm"].get("tags") if isinstance(r["fm"].get("tags"), list) else []) & projects]
has_prop = [r for r in filed if r["fm"].get("projects") or r["fm"].get("project")]
pool = [r for r in filed if r["type"] in ("note", "task", "map")]
report("WEAK" if not has_prop else "PASS",
       "5. `projects:` can be filled in",
       [f"records carrying a project property today: {len(has_prop)}",
        f"derivable from a link to or from a project record: {pct(len(linked), len(pool))}",
        f"derivable from a tag equal to a project slug: {pct(len(tagged), len(pool))}",
        f"tasks with no derivable project: {sum(1 for r in pool if r['type'] == 'task' and r not in linked and r not in tagged)}/{sum(1 for r in pool if r['type'] == 'task')}"])

# ---- 6. "same contract, so one type with a kind" ---------------------------------------------
keys = defaultdict(Counter); n = Counter()
for r in filed:
    g = f"{r['type']}:{r['kind']}" if r["kind"] else r["type"]
    n[g] += 1
    for k in r["fm"]:
        keys[g][k] += 1
common = {g: {k for k, c in kc.items() if c >= 0.5 * n[g]} for g, kc in keys.items()}
pairs = [("note:report", "note:idea"), ("note:report", "note:runbook"), ("note:idea", "task"),
         ("note:report", "source:file"), ("project:project", "company:client")]
jac = [f"{a} ~ {b} = {len(common[a] & common[b]) / max(len(common[a] | common[b]), 1):.2f}"
       for a, b in pairs if a in common and b in common]
extra_keys = Counter(k for r in filed for k in r["fm"] if k not in CORE_KEYS)
report("PASS" if all(float(j.split("= ")[1]) >= 0.8 for j in jac[:2]) else "WEAK",
       "6. Kinds of one type share a header; different types do not",
       ["header overlap (1.0 = identical key sets): " + "; ".join(jac),
        f"keys in real headers that the draft-3 header does not define: {dict(extra_keys.most_common(12))}"])

# ---- 7. flat header, lossless as a row -------------------------------------------------------
badfiles = [r for r in recs if r["bad"]]
nofm = [r["rel"] for r in recs if not r["fm"]]
report("PASS" if not badfiles and not nofm else "WEAK",
       "7. Every header is flat and reads as one row",
       [f"files with header lines a flat parser cannot read: {len(badfiles)}",
        *(f"  {r['rel']}: {r['bad'][0][:60]!r}" for r in badfiles[:3]),
        f"files with no header at all: {len(nofm)} {nofm[:3]}"])

# ---- 8. status vocabulary ----------------------------------------------------------------------
out = Counter()
for r in filed:
    s = r["fm"].get("status")
    if r["type"] in STATUS and isinstance(s, str) and s not in STATUS[r["type"]]:
        out[f"{r['type']}:{s}"] += 1
nostat = sum(1 for r in filed if r["type"] in STATUS and not r["fm"].get("status"))
report("PASS" if not out else "WEAK", "8. Real status values fit the proposed vocabularies",
       [f"values outside the vocabulary: {dict(out) or 'none'}", f"records with no status: {nostat}"])

# ---- 9. notes are atomic (evergreen claim) -----------------------------------------------------
sizes = defaultdict(list)
for r in filed:
    if r["type"] == "note":
        sizes[r["kind"]].append(r["words"])
allw = [w for v in sizes.values() for w in v]
small = sum(1 for w in allw if w <= 400)
report("PASS" if small >= 0.5 * len(allw) else "FAIL",
       "9. The notes collection holds atomic notes",
       [f"notes of 400 words or fewer: {pct(small, len(allw))}; over 1500 words: {pct(sum(1 for w in allw if w > 1500), len(allw))}",
        *(f"  {k}: n={len(v)} median={int(statistics.median(v))} max={max(v)} words" for k, v in sizes.items()),
        f"titles that read as a claim (contain a verb-like word): "
        f"{pct(sum(1 for r in filed if r['type']=='note' and re.search(r'\\b(is|are|adds|beats|needs|decides|trades|means|should|cannot|does)\\b', str(r['fm'].get('title','')).lower())), len(allw))}"])

# ---- 10. the graph is readable with shell tools only -------------------------------------------
aliases = sum(1 for r in filed for m in LINK.finditer(r["body"]) if m.group(3))
sections = sum(1 for r in filed for m in LINK.finditer(r["body"]) if m.group(2))
typed = Counter(k for r in filed for k, v in r["fm"].items() if "[[" in json.dumps(v))
report("PASS" if not dup_slugs else "FAIL",
       "10. Backlinks are one grep; typed relations are header keys",
       [f"unique filenames (grep '[[slug' is unambiguous): {not dup_slugs}",
        f"links using |alias: {aliases}; using #section: {sections}  (both still match a prefix grep)",
        f"header keys already holding links (typed relations today): {dict(typed) or 'none'}"])

# ---- build the pilot ---------------------------------------------------------------------------
if OUT.exists():
    shutil.rmtree(OUT)
for r in filed:
    dst = OUT / r["path"]; dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(r["src"], dst)
counts = Counter(r["path"].split("/")[0] for r in filed)
for c in counts:
    (OUT / "maps").mkdir(exist_ok=True)
    (OUT / "maps" / f"{c}.md").write_text(f"---\ntype: map\nkind: collection\ntitle: {c.title()}\n---\n"
                                           f"All records in `{c}/` ({counts[c]}).\n", encoding="utf-8")
topic = sorted(r["slug"] for r in filed if r["type"] == "map")
(OUT / "Home.md").write_text("---\ntype: map\nkind: home\ntitle: Home\n---\n# Home\n\n## Collections\n"
                             + "\n".join(f"- [[{c}]] ({counts[c]})" for c in sorted(counts))
                             + "\n\n## Topic maps\n" + "\n".join(f"- [[{s}]]" for s in topic) + "\n", encoding="utf-8")
with (OUT / "catalog.jsonl").open("w", encoding="utf-8") as f:
    for r in filed:
        f.write(json.dumps({"slug": r["slug"], "type": r["type"], "kind": r["kind"], "path": r["path"],
                            "title": r["fm"].get("title", ""), "status": r["fm"].get("status", ""),
                            "links": sorted(set(r["links"]))}, ensure_ascii=False) + "\n")

print(f"\n== pilot written to {OUT}")
print("   " + "  ".join(f"{c}/={counts[c]}" for c in sorted(counts)))
print(f"== summary: {dict(Counter(results))}")
print("""== NOT TESTED by this script (needs a model or a person)
   - whether two filers pick the same TYPE for new material (run 2-3 models on the same inputs)
   - whether a person finds things faster (open the pilot in an editor)
   - meetings/, docs/, books/, tools/, prompts/, skills/, agents/, workflows/: no real records exist yet
   - the promotion loop, map upkeep in practice, the Pronto and OKF claims""")
