"""Round five, library and types (R30-R32, the contract side of R26): reproduce on the 0.9 code, then check 0.10.

Run: PYTHONDONTWRITEBYTECODE=1 python3 test_library10.py
"""
import datetime as dt
import importlib.util
import itertools
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


# the 0.9 code, copied unchanged into v09/ (its check.py imports `catalog`)
sys.path.insert(0, str(HERE / "v09"))
cat9 = load("catalog", HERE / "v09" / "catalog.py")
chk9 = load("check09", HERE / "v09" / "check.py")
sys.path.pop(0)
import catalog10 as cat10
import check10 as chk10
import life10 as L

ok = True
results = []


def expect(cond, msg):
    global ok
    line = ("PASS " if cond else "FAIL ") + msg
    print(line); results.append(line)
    ok &= bool(cond)


def section(title):
    print("\n== " + title); results.append("\n== " + title)


TODAY = dt.date(2026, 11, 28)
by9 = {t["name"]: t for t in cat9.LIB}
by10 = cat10.BY

# ====================================================================== 1. reproductions on 0.9
section("1. Reproductions on the 0.9 library and rules")

prof9 = Counter(t["profile"] for t in cat9.LIB)
alone = {}
for p in prof9:
    sub = [t for t in cat9.LIB if t["profile"] == p]
    alone[p] = chk9.check(sub)
expect(all(alone[p] for p in ("knowledge", "action")),
       "repro (Sol 6, Fable F3): a profile installed alone fails its own checks: " +
       ", ".join(f"{p} {len(alone[p])}" for p in sorted(alone)))
expect(not chk9.check(cat9.LIB), "repro: the whole 24-type bundle passes (one bundle in practice)")

singles = sum(1 for t in cat9.LIB if chk9.check([t]))
expect(singles > 10, f"repro: {singles} of {len(cat9.LIB)} types fail when installed on their own")

# reserved names (Fable F8)
wanted = ["agent", "skill", "prompt", "workflow", "tool", "tasks", "notes", "people"]
r9 = L.registry_conflicts(wanted, cat9.LIB, v09=True)
expect(len(r9) == len(wanted), f"repro (Fable F8): notes named {wanted} are all refused: a slug may not equal a "
       f"type or collection name; the library reserves {len({c['name'] for c in cat9.LIB} | {c['collection'] for c in cat9.LIB})} words")

# two meetings called "Weekly sync"
meet9 = by9["meeting"]
s1, _ = L.name_for_v09(meet9, {"title": "Weekly sync"}, TODAY, set())
s2, e2 = L.name_for_v09(meet9, {"title": "Weekly sync"}, TODAY + dt.timedelta(7), {s1})
expect(e2 == "name-taken", "repro (Fable F8): the second `Weekly sync` meeting has no name: 0.9 has no create rule")

# a kind correction moves a source (kind_fixed)
src9 = by9["source"]
h = {"title": "Attention", "kind": "pdf", "created": "2026-03-01"}
p_before = L.path_of(src9, h, "attention", v09=True)
p_after = L.path_of(src9, dict(h, kind="paper"), "attention", v09=True)
expect(p_before != p_after, f"repro (both): correcting a source's kind moves it: {p_before} -> {p_after}; "
       "0.9 forbids the change (kind_fixed), so a wrong first guess is permanent")

# a note that grows must change type, folder and statuses
note9, doc9 = by9["note"], by9["doc"]
expect(note9.get("max_words") == 250 and note9["collection"] != doc9["collection"] and
       set(note9["statuses"]) != set(doc9["statuses"]),
       "repro (both): a note past 250 words or with sections becomes a doc: new type, folder (notes/ -> docs/) "
       "and status vocabulary")

# areas: no `projects` on project; status `done` allowed for an area
proj9 = by9["project"]
expect(not any(p.startswith("projects:") for p in proj9["properties"]),
       "repro (Fable F7): a project cannot name its area (no `projects` property)")
expect("done" in proj9["statuses"], "repro (Sol 5): an area, `never done`, may be `done`: statuses have no kind scope")
recs = [{"id": "health"}, {"id": "physio", "projects": []}, {"id": "t1", "projects": ["physio"]},
        {"id": "t2", "projects": ["physio"]}, {"id": "n1", "projects": ["health"]}]
w9 = L.withheld(recs, {"health"}, transitive=False)
expect("t1" not in w9 and "physio" not in w9,
       "repro (Fable F7): `withhold everything linked to health` misses the physio project and its tasks")

# special rules live in prose, not in contracts
expect(not any(k in by9["decision"] for k in ("frozen", "frozen_from")) and
       not any(k in by9["invoice"] for k in ("frozen", "unique")),
       "repro (R30): decision and invoice locks, and unique invoice numbers, exist only as profile prose: no "
       "contract key a checker or another implementation can read")

# ====================================================================== 2. the 0.10 library
section("2. The 0.10 library")

F = chk10.check(cat10.LIB)
expect(not chk10.errors(F), f"0.10 library: {len(chk10.errors(F))} errors ({chk10.errors(F)[:3]})")
expect(not chk10.warnings(F), f"0.10 library: {len(chk10.warnings(F))} warnings when complete")
expect(len(cat10.LIB) == 22 and "doc" not in by10, f"{len(cat10.LIB)} types: `doc` merged into `note`")

single_err = {t["name"]: chk10.errors(chk10.check([t])) for t in cat10.LIB}
expect(not any(single_err.values()), "every type installs alone with no error " +
       str({k: v for k, v in single_err.items() if v}))
for name, pack in cat10.PACKS.items():
    sub = [by10[n] for n in pack]
    e = chk10.errors(chk10.check(sub))
    expect(not e, f"pack `{name}` alone: no error; {len(chk10.warnings(chk10.check(sub)))} warnings")

rng = random.Random(5)
bad = 0
for _ in range(3000):
    k = rng.randint(1, len(cat10.LIB))
    sub = rng.sample(cat10.LIB, k)
    if chk10.errors(chk10.check(sub)):
        bad += 1
expect(bad == 0, f"3,000 random subsets of the library: {bad} with an error")
starter = [by10[n] for n in cat10.STARTER]
sw = chk10.warnings(chk10.check(starter))
expect(not chk10.errors(chk10.check(starter)), f"the starter set ({', '.join(cat10.STARTER)} + hub) passes; "
       f"warnings: {sorted({c for c, _, _ in sw})}")

# what still spans contracts: names, folders, one datatype per property name
def trial(t, lib=cat10.LIB):
    return {c for c, _, _ in chk10.errors(chk10.check(lib + [t]))}
base = dict(uses=[], meaning="m", template="t", kinds=[], statuses=[], required=["title"], version=1)
expect("shared-collection" in trial(dict(base, name="contact", collection="people", path="{slug}",
       not_this={"person": "x"}, properties=["email: text"])), "a vault type still cannot take another type's folder")
expect("vocabulary-conflict" in trial(dict(base, name="lead", collection="leads", path="{slug}",
       not_this={"organization": "x"}, properties=["client: text"])), "a vault type still cannot reuse `client` as text")
expect("vocabulary-conflict" in trial(dict(base, name="lead", collection="leads", path="{slug}",
       not_this={}, properties=["client: text"]), [by10["invoice"]]),
       "the vocabulary check spans only the contracts the vault has (invoice alone is enough)")
expect("removed-key" in trial(dict(base, name="clip", collection="clips", path="{kind}/{slug}", kind_fixed=True,
       kinds=["a"], not_this={"source": "x"})), "`kind_fixed` and `{kind}` are refused in 0.10")
expect(not trial(dict(base, name="recipe", collection="recipes", path="{slug}",
       not_this={"note": "a recipe is cooked and rated"}, properties=["servings: number", "rating: number"])),
       "a sound vault type (recipe) passes")
near = {c for c, _, _ in chk10.check(cat10.LIB + [dict(base, name="page", collection="pages", path="{slug}",
        not_this={}, statuses=by10["note"]["statuses"], properties=by10["note"]["properties"])])}
expect("near-duplicate" in near and "near-duplicate" not in chk10.ERRORS,
       "a copy of `note` is flagged near-duplicate, as advice, not refused")

out = HERE / "types"
rt = chk10.roundtrip(cat10.LIB, out)
expect(not rt, f"all {len(cat10.LIB)} contracts render as PKF Files records and read back ({rt})")
again = {p.name: p.read_bytes() for p in out.iterdir()}
chk10.roundtrip(cat10.LIB, out)
expect(again == {p.name: p.read_bytes() for p in out.iterdir()}, "rendering is deterministic")

# ====================================================================== 3. the life of a record, contract side
section("3. Naming, collisions, frozen edits, retype, areas, reserved names")

meet = by10["meeting"]
taken = set()
a, _ = L.name_for(meet, {"title": "Weekly sync", "start": "2026-11-28T10:00"}, TODAY, taken); taken.add(a)
b, _ = L.name_for(meet, {"title": "Weekly sync", "start": "2026-12-05T10:00"}, TODAY, taken); taken.add(b)
c, _ = L.name_for(meet, {"title": "Weekly sync", "start": "2026-12-05T15:00"}, TODAY, taken); taken.add(c)
expect((a, b, c) == ("2026-11-28-weekly-sync", "2026-12-05-weekly-sync", "2026-12-05-weekly-sync-2"),
       f"meetings are named `{{start:date}}-{{title}}`; a same-day clash gets -2: {a}, {b}, {c}")
n1, _ = L.name_for(by10["note"], {"title": "Agent"}, TODAY, set())
expect(n1 == "agent" and not L.registry_conflicts([n1], cat10.LIB, v09=False),
       "a note named `agent` is allowed: types/ is folder-scoped and nothing is reserved")
expect(L.fold_slug("Meeting with Anna Kovács") == "meeting-with-anna-kovács" and
       L.fold_slug("Untitled 3") == "untitled-3" and L.fold_slug("  ¿Qué?  ") == "qué" and
       L.fold_slug("メモ・ノート") == "メモ・ノート" and L.fold_slug("Grandma's Soup") == "grandmas-soup",
       "titles fold with the one §17 fold (files amendment F6): case lowered, any script kept, apostrophes dropped, single hyphens")
ent = by10["entry"]
taken = set()
d, _ = L.name_for(ent, {"kind": "day"}, TODAY, taken); taken.add(d)
w, _ = L.name_for(ent, {"kind": "week"}, TODAY, taken); taken.add(w)
again_d, err = L.name_for(ent, {"kind": "day"}, TODAY, taken)
expect((d, w, err) == ("2026-11-28", "2026-W48", "period-exists"),
       f"journal entries are named by `{{period}}`; a second entry for one period is refused, never -2: {d}, {w}, {err}")
expect(L.period("week", dt.date(2026, 12, 31)) == "2026-W53" and
       L.period_start("week", dt.date(2027, 1, 1)) == dt.date(2026, 12, 28),
       "ISO weeks across a year end (2026-W53 starts on 28 Dec 2026)")

dec = by10["decision"]
old = {"header": {"id": "d1", "status": "accepted"}, "body": "## Context\nx\n## Decision\nUse SQLite.\n## Log\n- a"}
f1 = L.edit_findings(dec, old, {"header": old["header"], "body": old["body"].replace("SQLite", "Postgres")})
f2 = L.edit_findings(dec, old, {"header": old["header"], "body": old["body"] + "\n- b"})
f3 = L.edit_findings(dec, dict(old, header={"id": "d1", "status": "proposed"}),
                     {"header": {"id": "d1", "status": "proposed"}, "body": old["body"].replace("SQLite", "Postgres")})
expect(f1 == [("changed-after-accepted", "## Decision")] and not f2 and not f3,
       "decision: `frozen: [## Decision]`, `frozen_from: accepted` flags a rewrite, allows a Log line, and allows "
       "edits while proposed")
inv = by10["invoice"]
oi = {"header": {"id": "i1", "status": "issued", "total": "1290.50", "number": "2026-014", "client": "[[acme]]",
                 "currency": "EUR", "issued": "2026-11-01"}, "body": "## Lines\n| a | 1 | 1290.50 | 1290.50 |\n## Log\n"}
paid = {"header": dict(oi["header"], status="paid", paid="2026-11-20"), "body": oi["body"] + "- paid"}
fixed = {"header": dict(oi["header"], total="1300"), "body": oi["body"]}
void_paid = {"header": dict(oi["header"], status="void"), "body": oi["body"]}
expect(not L.edit_findings(inv, oi, paid) and L.edit_findings(inv, oi, fixed) == [("changed-after-issued", "total")]
       and not L.edit_findings(inv, oi, void_paid),
       "invoice: marking it paid or void is allowed; changing its total after issue is flagged")
recs_i = [{"header": {"id": "i1", "number": "2026-014"}}, {"header": {"id": "i2", "number": "2026-014"}},
          {"header": {"id": "i3"}}, {"header": {"id": "i4", "number": ""}}]
expect(L.unique_findings(inv, recs_i) == [("duplicate-number", "2026-014", "i1", "i2")],
       "`unique: [number]` finds the duplicate and ignores drafts with no number")

proj = by10["project"]
expect(L.allowed_statuses(proj, "area") == ["active", "paused", "archived"] and
       "done" in L.allowed_statuses(proj, "project") and "archived" not in L.allowed_statuses(proj, "goal"),
       "kind-scoped statuses: an area is active, paused or archived, never done")

cap, note = by10["capture"], by10["note"]
rec = {"header": {"type": "capture", "id": "pk_c1", "title": "Bridges hold", "kind": "text", "status": "inbox",
                  "created": "2026-11-02", "mood": "curious", "projects": ["[[home]]"]}}
plan, qs = L.retype(rec, "bridges-hold", cap, note)
expect(plan["id"] == "pk_c1" and plan["header"]["mood"] == "curious" and plan["header"]["projects"] == ["[[home]]"]
       and plan["from"] == "captures/2026/bridges-hold.md" and plan["to"] == "notes/bridges-hold.md"
       and plan["header"].get("status") == "draft" and "kind" not in plan["header"] and not qs,
       "retype capture -> note keeps id, slug, unknown keys and links; drops the capture kind; status becomes "
       f"the first note status; one move ({plan['from']} -> {plan['to']}); dropped {plan['dropped']}")
plan2, qs2 = L.retype(rec, "bridges-hold", cap, by10["source"])
expect(qs2 == [("kind", by10["source"]["kinds"])], "retype into a type that requires a kind asks for one")
plan3, _ = L.retype({"header": dict(rec["header"], type="source", kind="pdf", status="read")}, "attention",
                    by10["source"], by10["source"], kind="paper")
expect(plan3["from"] == plan3["to"], "correcting a source's kind (pdf -> paper) no longer moves it")

recs = [{"id": "health"}, {"id": "physio", "projects": ["health"]}, {"id": "t1", "projects": ["physio"]},
        {"id": "t2", "projects": ["physio"]}, {"id": "n1", "projects": ["health"]}, {"id": "x", "projects": ["work"]},
        {"id": "loop1", "projects": ["loop2"]}, {"id": "loop2", "projects": ["loop1"]}]
w10 = L.withheld(recs, {"health"})
expect(w10 == {"health", "physio", "t1", "t2", "n1"},
       f"the egress rule follows `projects` transitively: {sorted(w10)}; a cycle terminates")


# ====================================================================== 4. amendments found by these tests
section("4. Amendments")
issued = {"header": dict(oi["header"])}
p_l1, f_l1 = L.retype_guarded(issued, "2026-014", inv, note)
p_ok, f_ok = L.retype_guarded({"header": dict(oi["header"], status="draft")}, "2026-014", inv, note)
plain, _ = L.retype(issued, "2026-014", inv, note)
expect(plain is not None and p_l1 is None and f_l1 == [("changed-after-issued", "type")] and p_ok is not None,
       "L1: as first written, retype moved an issued invoice into `note`, escaping its lock; a retype from a "
       "frozen status is now a frozen edit (refused, kept, reported); a draft retypes freely")
laptop = L.name_for(ent, {"kind": "day"}, TODAY, set())[0]
phone = L.name_for(ent, {"kind": "day"}, TODAY, set())[0]
expect(laptop == phone == "2026-11-28",
       "L3 repro: a laptop and a phone offline each create `2026-11-28` (each saw no entry for the day): with "
       "random ids that is two records with one name, `ambiguous` for every link to the day")
ids = {L.natural_id("pk_9f2c41aa07d3e5b1c2d4", "entry", s) for s in (laptop, phone)}
other = L.natural_id("pk_9f2c41aa07d3e5b1c2d4", "entry", "2026-W48")
expect(len(ids) == 1 and other not in ids and len(next(iter(ids))) == 23,
       f"L3: a `{{period}}` record gets a deterministic id from the claim pkf-period:<type>:<period> "
       f"({next(iter(ids))}); both copies create one record, and replication merges their values")

print("\nALL PASS" if ok else "\nFAILURES")
(HERE / "RESULTS.txt").write_text(
    "Round five · library and types (R30-R32, contract side of R26)\n"
    "Run: PYTHONDONTWRITEBYTECODE=1 python3 test_library10.py\n" + "\n".join(results) +
    ("\n\nALL PASS\n" if ok else "\n\nFAILURES\n"))
sys.exit(0 if ok else 1)
