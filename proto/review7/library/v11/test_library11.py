"""Round six, the 0.11 type library (design sheet R44, names R40, ids R43): catalog, checker, names, rendering.

Run: PYTHONDONTWRITEBYTECODE=1 python3 test_library11.py
Writes results/library.txt; the Obsidian half is obsidian_templates.py (results/obsidian.txt).
"""
import datetime as dt
import json
import random
import sys
import tempfile
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import catalog11 as C  # noqa: E402
import check11 as K  # noqa: E402
import names11 as N  # noqa: E402

SCRATCH = Path("/private/tmp/claude-501/-Users-tamas-Documents-Personal-Projects-plainkeep/"
               "a5cf69e8-7f30-4453-b848-5059d8074f7e/scratchpad/r6-library")
ok = True
results = []


def expect(cond, msg):
    global ok
    line = ("PASS " if cond else "FAIL ") + msg
    print(line); results.append(line)
    ok &= bool(cond)


def section(title):
    print("\n== " + title); results.append("\n== " + title)


BY = C.BY
DAY = dt.date(2026, 11, 29)

# ====================================================================== 1. the library
section("1. The 0.11 library")
F = K.check(C.LIB)
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("catalog10", HERE.parents[1] / "review5" / "library" / "catalog10.py")
C10 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(C10)
expect(len(C.LIB) == 22 and [t["name"] for t in C.LIB] == [t["name"] for t in C10.LIB] and C.PACKS == C10.PACKS
       and C.STARTER == C10.STARTER, f"{len(C.LIB)} types, packs and the starter set are those of 0.10")
expect(not K.errors(F), f"full library: {len(K.errors(F))} errors {K.errors(F)[:3]}")
expect(not K.warnings(F), f"full library: {len(K.warnings(F))} warnings {K.warnings(F)[:3]}")
single = {t["name"]: K.errors(K.check([t])) for t in C.LIB}
expect(not any(single.values()), "every type installs alone with no error " + str({k: v for k, v in single.items() if v}))
for name, pack in C.PACKS.items():
    sub = [BY[n] for n in pack]
    expect(not K.errors(K.check(sub)), f"pack `{name}` alone: no error; {len(K.warnings(K.check(sub)))} warnings")
rng = random.Random(6)
bad = sum(1 for _ in range(3000) if K.errors(K.check(rng.sample(C.LIB, rng.randint(1, len(C.LIB))))))
expect(bad == 0, f"3,000 random subsets: {bad} with an error")
sw = K.warnings(K.check([BY[n] for n in C.STARTER]))
expect(not K.errors(K.check([BY[n] for n in C.STARTER])),
       f"the starter set ({', '.join(C.STARTER)} + hub) passes; warnings {sorted({c for c, _, _ in sw})}")

folders = {}
for t in C.LIB:
    folders.setdefault(t["folder"], []).append(t["name"])
shared = {f: ns for f, ns in folders.items() if len(ns) > 1}
expect(shared == {"Writing": ["manuscript", "chapter"], "Agents": ["workflow", "prompt", "skill", "agent", "instruction"]},
       f"folders are creation defaults and may be shared: {shared}")
req = sorted(t["name"] for t in C.LIB if t["ids"] == "required")
expect(req == ["decision", "invoice", "project", "task", "workflow"],
       f"`ids: required` for {req}; every other type gets an id on reference")
expect({t["name_format"] for t in C.LIB} == {"{title}", "{date} {title}", "{period}", "{number}"} and
       BY["meeting"]["name_format"] == "{date} {title}" and BY["entry"]["name_format"] == "{period}" and
       BY["invoice"]["name_format"] == "{number}", "name formats: {title} by default; meeting {date} {title}; entry "
       "{period}; invoice {number}")
expect(all("id" not in dict(K.parse_template(K.render_template(t))[0]) for t in C.LIB) and
       all(K.parse_template(K.render_template(t))[0][0] == ["type", ["s", t["name"]]] for t in C.LIB),
       "every template's header starts with its `type` and carries no `id`")
def _set(t):
    h = K.parse_template(K.render_template(t))[0]
    return {k: v for k, v in h if v[0] != "null" and v != ["list", []]}
sets = {t["name"]: _set(t) for t in C.LIB}
expect(all(v == {"type": ["s", n]} for n, v in sets.items() if n != "entry") and
       sets["entry"] == {"type": ["s", "entry"], "kind": ["s", "day"]} and
       not any("created" in K.render_template(t) or "{{" in K.render_template(t) for t in C.LIB),
       "safe templates: only `type` has a value (and `kind: day` for entry); every other key is empty; no `created`, "
       "no placeholder")
expect(K.first_status(BY["task"]) == "inbox" and K.first_status(BY["project"], "area") == "active" and
       K.first_status(BY["project"], "goal") == "idea" and K.first_status(BY["meeting"]) == "scheduled" and
       K.first_status(BY["person"]) is None,
       "first-status rule: a record without `status` is in its first applicable status (task inbox, area active, "
       "goal idea; person has none)")

# vocabulary
vocab = {}
for t in C.LIB:
    for k, d in K.props_of(t).items():
        vocab.setdefault(k, set()).add(d)
expect(all(len(v) == 1 for v in vocab.values()) and vocab["manuscript"] == {"link(manuscript)"},
       f"one name, one datatype across {len(vocab)} property names; `manuscript: link(manuscript)` replaces parts")

# ====================================================================== 2. what the checker refuses or advises
section("2. Errors and warnings")
base = dict(uses=[], folder="Recipes", template=None, name_format="{title}", ids="on-reference", meaning="m",
            not_this={"note": "x"}, kinds=[], statuses=[], required=[], properties=[], version=1, defaults=[], body="")


def codes(t, lib=C.LIB, files=None, warn=False):
    fs = {K.template_path(x): K.render_template(x) for x in lib if x.get("template")}
    fs.update(files or {})
    F = K.check(lib + [t], files=fs)
    return {c for c, _, _ in (F if warn else K.errors(F))}


def tpl(name, text):
    return {f"templates/{name}.md": text}


R = dict(base, name="recipe", properties=["servings: number", "rating: number"], template="[[templates/Recipe]]")
RT = tpl("Recipe", "---\ntype: recipe\nservings: 4\ncreated: \"{{date:YYYY-MM-DD}}\"\n---\n## Ingredients\n")
expect(not codes(R, files=RT), "a sound vault type (recipe, with its template) passes")
expect(not codes(dict(R, folder="People", name="contact", template=None, properties=["email: text"])),
       "a vault type may share another type's folder (`contact` in People): folders are not claimed")
expect(not codes(dict(R, template=None)), "a type without a template is valid: records are created with `type:` alone")
cases = [
    ("vocabulary-conflict", dict(R, properties=["client: text"]), None, "`client` reused as text"),
    ("removed-key", dict(R, collection="recipes"), None, "`collection`"),
    ("removed-key", dict(R, path="{slug}"), None, "`path`"),
    ("removed-key", dict(R, slug="{title}"), None, "`slug`"),
    ("removed-key", dict(R, status="active"), None, "contract `status`"),
    ("removed-key", dict(R, parts=["chapter"]), None, "`parts`"),
    ("removed-section", dict(R, sections=["## Meaning", "## Not this", "## Template"]), None, "a `## Template` section"),
    ("reserved-folder", dict(R, folder="templates"), None, "folder `templates`"),
    ("reserved-folder", dict(R, folder="plainkeep/recipes"), None, "folder `plainkeep/recipes`"),
    ("bad-folder", dict(R, folder=".recipes"), None, "folder `.recipes` (leading dot)"),
    ("bad-folder", dict(R, folder="Food: recipes"), None, "folder `Food: recipes`"),
    ("bad-folder", dict(R, folder="Food/CON"), None, "folder `Food/CON` (device name)"),
    ("bad-folder", dict(R, folder="Recipes."), None, "folder `Recipes.` (trailing dot)"),
    ("bad-name-format", dict(R, name_format="{kind} {title}"), None, "name_format `{kind}`"),
    ("bad-name-format", dict(R, name_format="{servings}"), None, "a property that is not required"),
    ("bad-name-format", dict(R, name_format="{title}: {date}"), None, "literal `:`"),
    ("bad-name-format", dict(R, name_format="Recipe"), None, "no placeholder"),
    ("period-not-journal", dict(R, name_format="{period}", kinds=["day"]), None, "`{period}` without uses [journal]"),
    ("two-journals", dict(R, name_format="{period}", kinds=["day"], uses=["journal"]), None, "a second journal"),
    ("bad-ids", dict(R, ids="always"), None, "`ids: always`"),
    ("contract-id-policy", dict(R, id="required"), None, "`id: required` (the contract's own id)"),
    ("bad-storage", dict(R, storage="sqlite"), None, "`storage: sqlite`"),
    ("bad-template-link", dict(R, template="templates/Recipe.md"), RT, "template not a wikilink"),
    ("template-missing", dict(R, template="[[templates/Soup]]"), RT, "template file absent"),
    ("template-type-mismatch", R, tpl("Recipe", "---\ntype: note\n---\n"), "template `type: note`"),
    ("template-type-mismatch", R, tpl("Recipe", "## Ingredients\n"), "template with no header"),
    ("template-has-id", R, tpl("Recipe", "---\ntype: recipe\nid: pk_aaaaaaaaaaaaaaaaaaaa\n---\n"), "template with an id"),
    ("template-header-invalid", R, tpl("Recipe", "---\ntype: recipe\ncreated: {{date}}\n---\n"), "unquoted {{date}}"),
    ("template-bad-placeholder", R, tpl("Recipe", "---\ntype: recipe\n---\n<% tp.date.now() %> {{tp.file.title}}\n"),
     "`{{tp.file.title}}`"),
    ("template-bad-default", R, tpl("Recipe", "---\ntype: recipe\nservings: many\n---\n"), "`servings: many`"),
]
for code, t, files, what in cases:
    got = codes(t, files=files)
    expect(code in got, f"error `{code}`: {what}" + ("" if code in got else f" (got {sorted(got)})"))
expect("template-bad-default" in codes(dict(BY["task"]), lib=[x for x in C.LIB if x["name"] != "task"],
                                        files=tpl("Task template", "---\ntype: task\nstatus: someday\n---\n")),
       "error `template-bad-default`: a status the type does not have")
expect("template-bad-default" in codes(dict(BY["project"]), lib=[x for x in C.LIB if x["name"] != "project"],
                                        files=tpl("Project template", "---\ntype: project\nkind: area\nstatus: done\n---\n")),
       "error `template-bad-default`: an area is never `done` (kind-scoped statuses reach templates)")
w = codes(R, files=RT, warn=True)
expect("template-overwrites" in w and "template-overwrites" not in codes(R, files=RT),
       "warning `template-overwrites`: a template value (servings: 4, created) would replace an existing note's value")
w = codes(R, files=tpl("Recipe", "---\ntype: recipe\nflavour: sweet\n---\n"), warn=True)
expect("template-unknown-key" in w and "template-unknown-key" not in codes(R, files=tpl("Recipe", "---\ntype: recipe\nflavour: sweet\n---\n")),
       "warning `template-unknown-key`: a template key the contract does not list (advice, not refused)")
J = dict(BY["entry"])
w = codes(J, lib=[x for x in C.LIB if x["name"] != "entry"],
          files=tpl("Entry template", "---\ntype: entry\nkind: day\ncreated: \"{{date:YYYY-MM-DD}}\"\n---\n"), warn=True)
expect("template-date-in-journal" in w, "warning `template-date-in-journal`: Daily notes fills {{date}} with today "
       "even for another day's note (found in Obsidian, round six)")
near = {c for c, _, _ in K.check(C.LIB + [dict(base, name="page", statuses=BY["note"]["statuses"],
                                               properties=BY["note"]["properties"], not_this={})])}
expect("near-duplicate" in near and "near-duplicate" not in K.ERRORS, "a copy of `note` is near-duplicate advice")
expect("type-absent" in {c for c, _, _ in K.check([BY["chapter"]])} and not K.errors(K.check([BY["chapter"]])),
       "`chapter` alone: `manuscript: link(manuscript)` is type-absent, a warning")

# ====================================================================== 3. rendering
section("3. Rendering and reading back")
bad, F = K.roundtrip(C.LIB, HERE)
expect(not bad and not K.errors(F) and not K.warnings(F),
       f"render() writes {len(C.LIB)} plainkeep/types/*.md and {len(C.LIB)} templates/*.md; they read back to the "
       f"catalog and the files check clean ({bad[:3]}, {K.errors(F)[:3]})")
snap = {p: p.read_bytes() for p in list((HERE / "plainkeep" / "types").iterdir()) + list((HERE / "templates").iterdir())}
K.roundtrip(C.LIB, HERE)
expect(snap == {p: p.read_bytes() for p in snap}, "rendering is deterministic")
txt = (HERE / "plainkeep" / "types" / "meeting.type.md").read_text()
expect("## Template" not in txt and "## Meaning" in txt and "## Not this" in txt and "\nid:" not in txt
       and "\nstatus:" not in txt and 'template: "[[templates/Meeting template]]"' in txt,
       "a contract has `## Meaning` and `## Not this`, no `## Template`, no `id`, no `status`; its template by path")
res = HERE / "results" / "obsidian-1.15.1.json"
if res.exists():
    o = json.loads(res.read_text())
    ren = o["cases"]["e_rename_contract"]
    c = K.parse_contract(ren)
    tf = {K.template_path(t): K.render_template(t) for t in C.LIB}
    tf["templates/Team meeting template.md"] = tf.pop("templates/Meeting template.md")
    expect(c and c["statuses"] == BY["meeting"]["statuses"] and not K.errors(K.check([c], files=tf)),
           "the contract as Obsidian re-serialised it after a template rename (block lists, "
           "`[[Team meeting template]]`) parses and checks clean")
    tf2 = dict(tf, **{"Other/Team meeting template.md": ""})
    expect("template-missing" in {x[0] for x in K.check([c], files=tf2)},
           "... and a bare-name template link that two template files answer is ambiguous (refused)")
    a = o["cases"]["a_meeting"]
    expect(a["text"] == K.render_template(BY["meeting"]),
           "what Obsidian wrote for `Weekly sync` is the rendered Meeting template, byte for byte")

# ====================================================================== 4. names (R40)
section("4. Names: portable check, collision key, name_for")
reasons = lambda p, note=True: {r.split()[0] for _, r in N.unportable(p, note)}  # noqa: E731
nf = lambda t, ex=(): N.name_for(t, "Notes", ex)  # noqa: E731
for dev in ["CON", "con", "Nul", "AUX.md", "com1", "LPT9", "COM¹", "lpt³", "CON.txt", "nul .md"]:
    expect("device-name" in reasons(dev if dev.endswith(".md") else dev + ".md"), f"`{dev}` is a Windows device name")
expect(not reasons("Console.md") and not reasons("COM10.md") and not reasons("Conference/Notes.md", note=False),
       "`Console`, `COM10`, `Conference/` are not device names")
expect("trailing-dot-or-space" in reasons("Done..md") and "trailing-dot-or-space" in reasons("Done .md") and
       "trailing-dot-or-space" in reasons("Folder./x.md") and "leading-dot" in reasons(".hidden.md"),
       "trailing dot or space (file or folder) and a leading dot are unportable")
expect("forbidden-char" in reasons("Re: budget.md") and "forbidden-char" in reasons('a"b.md') and
       "link-breaker" in reasons("#tag.md") and "link-breaker" in reasons("[x].md") and
       "link-breaker" not in reasons("#tags/x.md", note=False) and "control-char" in reasons("a\x07b.md"),
       "forbidden characters everywhere; `# ^ [ ]` only in note names; control characters")
expect("too-long" in reasons("é" * 128 + ".md") and not reasons("é" * 126 + ".md") and
       "path-too-long" in reasons("/".join(["a" * 200] * 6) + ".md") and N.long_path("a" * 201),
       "a component over 255 UTF-8 bytes (é counts 2), a path over 1023 bytes; warn above 200 UTF-16 units")
expect("not-nfc" in reasons(unicodedata.normalize("NFD", "café") + ".md"), "an NFD name is reported (writers write NFC)")
expect(N.key("Straße") == N.key("STRASSE") and N.key("Notes.md") == N.key("notes.md") and
       N.key(unicodedata.normalize("NFD", "Café")) == N.key("café") and N.key("ǅ") == N.key("ǆ"),
       f"collision key: NFC + full case fold (Unicode {N.UNICODE_VERSION}): Straße ~ STRASSE, Notes ~ notes, NFD ~ NFC")
expect(N.collisions(["Notes.md", "notes.md", "Other.md", "NOTES"]) == [["Notes.md", "notes.md"]],
       "`name-collision`: two entries of one folder with one key (`NOTES` the folder is a different name)")
cases = [("Weekly sync", "Weekly sync"), ("Re: budget", "Re budget"), ("Re: budget / Q4?", "Re budget Q4"),
         ("INV/2026/015", "INV 2026 015"), ("a/b", "a b"), ("  lots   of\tspace ", "lots of space"),
         ("Done.", "Done"), ("Trailing . ", "Trailing"), (".hidden", "hidden"), ("#tag", "tag"), ("[x] done", "x done"),
         ("", "Untitled"), ("???", "Untitled"), ("CON", "CON note"), ("nul.txt", "nul note.txt"), ("com¹", "com¹ note"),
         ("Kávé ☕️ 🚀", "Kávé ☕️ 🚀"), (unicodedata.normalize("NFD", "Café"), "Café"), ("a|b^c", "a b c"),
         ('Say "hi" <now>', "Say hi now"), ("x\x00y\x1fz", "x y z")]
outs = [(t, nf(t), want) for t, want in cases]
expect(all(got == want for _, got, want in outs), "name_for: " + "; ".join(f"{t!r} -> {got!r}" for t, got, _ in outs
                                                                        if got != _) if any(g != w for _, g, w in outs)
       else "name_for: " + ", ".join(f"{t!r} -> {got!r}" for t, got, _ in outs))
expect(unicodedata.is_normalized("NFC", nf(unicodedata.normalize("NFD", "Café"))), "name_for writes NFC")
expect(nf("Untitled", ["Untitled.md"]) == "Untitled 1" and nf("Untitled", ["Untitled.md", "untitled 1.md"]) == "Untitled 2"
       and nf("Weekly sync", ["weekly SYNC.md"]) == "Weekly sync 1" and nf("Plan", ["Plan"]) == "Plan",
       "taken names get Obsidian's ` 1`, ` 2` (by collision key); a folder `Plan` does not take `Plan.md`")
long = nf("x" * 400)
expect(len((long + ".md").encode()) <= 255 and len((N.name_for("é" * 300, "Notes", []) + ".md").encode()) <= 255,
       "long titles are cut at a code point to fit 255 bytes with the extension")
expect(all(not N.unportable(f"Notes/{nf(t)}.md") for t, _ in cases), "every name name_for writes passes the portable check")
apfs = Path(tempfile.mkdtemp(dir=SCRATCH))
(apfs / "Straße.md").write_text("a")
try:
    (apfs / "STRASSE.md").open("x").close(); ss = "two files"
except FileExistsError:
    ss = "one file"
try:
    (apfs / "straße.md").open("x").close(); lc = "two files"
except FileExistsError:
    lc = "one file"
expect(lc == "one file", f"this Mac's file system (APFS, case-insensitive): `Straße` and `straße` are {lc}; "
       f"`Straße` and `STRASSE` are {ss}" + (": APFS folds ß -> ss too, so the full case fold is the right key" if ss == "one file"
       else ": the full case fold over-reports against this file system"))

# ====================================================================== 5. the name of a new record
section("5. New record names (name_format + name_for)")
ex = []
a, _ = K.new_record_name(BY["meeting"], "Weekly sync", {}, DAY, ex); ex.append(a + ".md")
b, _ = K.new_record_name(BY["meeting"], "Weekly sync", {}, DAY, ex); ex.append(b + ".md")
c_, _ = K.new_record_name(BY["meeting"], "Weekly sync", {}, DAY + dt.timedelta(7), ex)
expect((a, b, c_) == ("2026-11-29 Weekly sync", "2026-11-29 Weekly sync 1", "2026-12-06 Weekly sync"),
       f"meetings: {a!r}, a same-day clash {b!r}, next week {c_!r}")
d1, _ = K.new_record_name(BY["entry"], "", {"kind": "day"}, DAY, [])
d2, err = K.new_record_name(BY["entry"], "", {"kind": "day"}, DAY, [d1 + ".md"])
wk, _ = K.new_record_name(BY["entry"], "", {"kind": "week"}, DAY, [d1 + ".md"])
expect((d1, d2, err, wk) == ("2026-11-29", None, "period-exists", "2026-W48"),
       f"journal: {d1}, a second day entry is refused ({err}), never suffixed; the week is {wk}")
i1, _ = K.new_record_name(BY["invoice"], "ignored", {"number": "2026-014"}, DAY, [])
i2, _ = K.new_record_name(BY["invoice"], "ignored", {"number": "INV/2026/015"}, DAY, [])
expect((i1, i2) == ("2026-014", "INV 2026 015"), f"invoices by number: {i1!r}; a `/` becomes a space: {i2!r}")
n1, _ = K.new_record_name(BY["note"], "Agent", {}, DAY, ["agent.md"])
expect(n1 == "Agent 1", "a note named `Agent` in a folder that already has `agent.md` becomes `Agent 1`; "
       "contracts are under plainkeep/types/ and never take a note's name")

print("\nALL PASS" if ok else "\nFAILURES")
(HERE / "results").mkdir(exist_ok=True)
(HERE / "results" / "library.txt").write_text("\n".join(results) + ("\n\nALL PASS\n" if ok else "\n\nFAILURES\n"))
sys.exit(0 if ok else 1)
