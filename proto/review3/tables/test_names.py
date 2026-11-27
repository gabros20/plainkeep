"""R6/R10 names: vectors across scripts, pinned folding, the disk's view, scopes, assets, link
resolution (PKF result and what Obsidian would show), packages with members, adopted folders,
path components and platform limits.

Run: python3 -B test_names.py
"""
import json
import os
import shutil
import sys
import tempfile
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import names as N  # noqa: E402
from store import Engine, PKError, TypeDef  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="pk-review3-tables-names-", dir="/tmp")
V = json.load(open(os.path.join(HERE, "names_vectors.json"), encoding="utf-8"))
OUT = {}
ZWJ, ZWNJ = chr(0x200D), chr(0x200C)

TYPES = [
    TypeDef("note", "notes", storage="files"),
    TypeDef("doc", "docs", path="{area}/{slug}", names="folder", storage="files"),
    TypeDef("page", "docs", path="{area}/{slug}", names="vault", storage="files"),
    TypeDef("manuscript", "manuscripts", path="{slug}/MAIN", members=("chapter",), storage="files"),
    TypeDef("chapter", "chapters", path="{slug}", names="vault", storage="table"),
    TypeDef("client-doc", "clients", path="{client}/{slug}", names="folder", storage="table"),
    TypeDef("report", "reports", path="{kind}/{slug}", storage="table"),
    TypeDef("report-fixed", "reports-fixed", path="{kind}/{slug}", storage="table", fixed_kind=True),
]
_n = [0]


def fresh(**kw):
    _n[0] += 1
    return Engine(os.path.join(TMP, f"n{_n[0]}.sqlite"), "pk_vault00000000000000", TYPES, create=True, **kw)


def rid(tag):
    return "pk_" + (tag.encode().hex() + "0" * 20)[:20]


def code_of(fn, *a, **kw):
    try:
        fn(*a, **kw)
        return "ok"
    except PKError as e:
        return e.code


# ------------------------------------------------------------------ vectors
def test_runtime_pin():
    r = N.runtime_report()
    OUT["unicode"] = r
    assert r["runtime_equals_pin"] and r["casefold_differences_vs_pin"] == 0


def test_slug_vectors():
    bad_valid = {s: N.validate_slug(s, ("excalidraw",)) for s in V["slug_valid"] if N.validate_slug(s, ("excalidraw",))}
    bad_invalid = [s for s in V["slug_invalid"] if not N.validate_slug(s, ("excalidraw",))]
    spec06_accepts = sorted(repr(s) for s in V["slug_invalid"] if not N.validate_slug(s, ("excalidraw",), amended=False))
    warn = N.validate_component("ǖ" * 100 + ".md")
    OUT["slugs"] = {"valid_vectors": len(V["slug_valid"]), "invalid_vectors": len(V["slug_invalid"]),
                    "failures": [bad_valid, bad_invalid], "accepted by 0.6 as written, refused amended": spec06_accepts,
                    "200-byte 'ǖ' slug as a file name": warn}
    assert not bad_valid and not bad_invalid
    assert "hfs-plus-nfd-too-long" in warn[1] and not warn[0]


def test_collision_vectors():
    rows, wrong, diverge = [], [], []
    for a, b, expect, note in V["collisions"]:
        pk = N.name_key(a) == N.name_key(b)
        ob = N.obsidian_key(a) == N.obsidian_key(b)
        rows.append((note, pk, ob))
        if pk != expect:
            wrong.append(note)
        if pk != ob:
            diverge.append(f"{note}: PKF {'same' if pk else 'distinct'}, Obsidian {'same' if ob else 'distinct'}")
    OUT["collisions"] = {"vectors": len(rows), "wrong": wrong, "PKF vs Obsidian differ": diverge}
    assert not wrong


def test_fold_properties():
    """Over every assigned code point: the key is idempotent and normalisation-invariant."""
    not_idem, not_inv, n = [], [], 0
    for cp in range(0x110000):
        c = chr(cp)
        if unicodedata.category(c) in ("Cs", "Cn"):
            continue
        n += 1
        k = N.name_key(c)
        if N.name_key(k) != k:
            not_idem.append(f"U+{cp:04X}")
        if N.name_key(unicodedata.normalize("NFD", c)) != k or N.name_key(unicodedata.normalize("NFC", c)) != k:
            not_inv.append(f"U+{cp:04X}")
    OUT["fold_properties"] = {"code_points": n, "not_idempotent": not_idem[:20], "not_normalisation_invariant": not_inv[:20]}
    assert not not_idem and not not_inv


def test_disk_agrees():
    """What this machine's file system says, for each collision vector. Danger = the disk says one
    file but PKF says two names (two records would share one file)."""
    d = os.path.join(TMP, "disk")
    os.mkdir(d)
    probe = os.path.join(d, "CaseProbe")
    open(probe, "w").close()
    case_insensitive = os.path.exists(os.path.join(d, "caseprobe"))
    rows, danger, stricter = [], [], []
    for i, (a, b, expect, note) in enumerate(V["collisions"]):
        sub = os.path.join(d, str(i))
        os.mkdir(sub)
        fd = os.open(os.path.join(sub, a + ".md"), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
        try:
            fd = os.open(os.path.join(sub, b + ".md"), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            disk_same = False
        except FileExistsError:
            disk_same = True
        pk = N.name_key(a) == N.name_key(b)
        rows.append((note, disk_same, pk))
        if disk_same and not pk:
            danger.append(note)
        if pk and not disk_same:
            stricter.append(note)
    OUT["disk"] = {"volume_case_insensitive": case_insensitive, "vectors": len(rows),
                   "disk_says_same_name": sum(1 for r in rows if r[1]), "pkf_says_two_disk_says_one": danger,
                   "pkf_stricter_than_disk": stricter}
    assert not danger


# ------------------------------------------------------------------ scopes, assets, resolution
def build_docs_vault():
    e = fresh()
    e.register_file("docs/api/index.md", {"type": "doc", "id": rid("api")})
    e.register_file("docs/infra/index.md", {"type": "doc", "id": rid("infra")})
    e.register_file("docs/api/overview.md", {"type": "doc", "id": rid("ovr")})
    e.register_asset("docs/api/index.png", owner_id=rid("api"))
    e.register_asset("docs/infra/index.png", owner_id=rid("infra"))
    return e


def test_scoping_and_assets():
    e = build_docs_vault()
    res = {
        "api/index + infra/index (folder-scoped)": "ok",
        "api/index.png + infra/index.png (twins)": "ok",
        "third docs/api/Index (case)": code_of(e.register_file, "docs/api/Index.md", {"type": "doc", "id": rid("x1")}),
        "unowned attachments/index.png": code_of(e.register_asset, "attachments/index.png"),
        "unowned attachments/2026/INDEX.PNG": code_of(e.register_asset, "attachments/2026/INDEX.PNG"),
        "vault note 'index'": code_of(e.register_file, "notes/index.md", {"type": "note", "id": rid("ni")}),
        "twin of vault note: notes/index.png (vault scope, taken by attachments)":
            code_of(e.register_asset, "notes/index.png", owner_id=rid("ni")),
        "vault note 'Straße' then 'strasse'": (code_of(e.register_file, "notes/Straße.md", {"type": "note", "id": rid("s1")}),
                                              code_of(e.register_file, "notes/strasse.md", {"type": "note", "id": rid("s2")})),
    }
    OUT["scoping"] = res
    assert res["third docs/api/Index (case)"] == "name-taken"
    assert res["unowned attachments/index.png"] == "ok" and res["unowned attachments/2026/INDEX.PNG"] == "name-taken"
    assert res["vault note 'index'"] == "ok"
    assert res["twin of vault note: notes/index.png (vault scope, taken by attachments)"] == "name-taken"
    assert res["vault note 'Straße' then 'strasse'"] == ("ok", "name-taken")


def test_resolution_and_obsidian():
    e = build_docs_vault()
    src_api, src_notes = "docs/api/overview.md", "notes/home.md"
    links = ["[[docs/api/index]]", "[[api/index]]", "[[infra/index]]", "[[index]]", "![[index.png]]",
             "![[api/index.png]]", "[[docs/api/index#Setup]]", "[[DOCS/API/INDEX]]", "[[index|Index page]]"]

    def table(src):
        out = {}
        for l in links:
            r = e.resolve(l)
            out[l] = {"pkf": r["status"] + (":" + r.get("reason", "") if r.get("reason") else "")
                      + (" -> " + r["path"] if r.get("path") else ""),
                      "warnings": r.get("warnings"), "obsidian": e.obsidian(l, src)}
        return out
    before = table(src_api)
    e.register_file("notes/index.md", {"type": "note", "id": rid("ni")})
    after_api, after_notes = table(src_api), table(src_notes)

    def disagree(t):
        n = 0
        for l, v in t.items():
            pk = v["pkf"].split(" -> ")[1] if " -> " in v["pkf"] else None
            if pk != v["obsidian"]:
                n += 1
        return n
    OUT["resolution"] = {"before vault 'index' exists (from docs/api/overview)": before,
                         "after notes/index exists (from docs/api/overview)": after_api,
                         "after (from notes/home)": {k: v for k, v in after_notes.items() if k in ("[[index]]", "![[index.png]]")},
                         "links": len(links),
                         "PKF target != Obsidian file: before / after-from-api / after-from-notes":
                             (disagree(before), disagree(after_api), disagree(after_notes))}
    assert before["[[docs/api/index]]"]["pkf"] == "resolved -> docs/api/index.md"
    assert before["[[api/index]]"]["pkf"] == "resolved -> docs/api/index.md"
    assert before["[[index]]"]["pkf"] == "missing:needs-path"
    assert before["[[index]]"]["obsidian"] == "docs/api/index.md"          # same-folder rule
    assert before["![[index.png]]"]["pkf"] == "missing:needs-path"
    assert after_api["[[index]]"]["pkf"] == "resolved -> notes/index.md"
    assert "shadows-folder-scoped" in after_api["[[index]]"]["warnings"]
    assert after_api["[[index]]"]["obsidian"] == "docs/api/index.md"       # the documented difference
    assert after_notes["[[index]]"]["obsidian"] == "notes/index.md"


def test_relocation_and_alias():
    e = fresh()
    a, t = e.create({"type": "client-doc", "title": "A", "client": "acme"}, "", "index")
    b, _ = e.create({"type": "client-doc", "title": "B", "client": "globex"}, "", "index")
    res = {"move acme/index onto globex/index": code_of(e.put, t, {"type": "client-doc", "title": "A", "client": "globex"}, "")}
    _, t2 = e.put(t, {"type": "client-doc", "title": "A", "client": "initech"}, "")
    r_old = e.resolve("[[clients/acme/index]]")
    res["after move acme->initech: [[clients/acme/index]]"] = (r_old["status"], r_old["target"] == a, r_old["warnings"])
    res["new record at clients/acme/index"] = code_of(e.create, {"type": "client-doc", "title": "C", "client": "acme"}, "", "index")
    res["[[clients/initech/index]]"] = e.resolve("[[clients/initech/index]]")["target"] == a
    OUT["relocation"] = res
    assert res["move acme/index onto globex/index"] == "name-taken"
    assert res["after move acme->initech: [[clients/acme/index]]"] == ("resolved", True, ["stale-link"])
    assert res["new record at clients/acme/index"] == "name-reserved-by-alias"


def test_path_unique_across_scopes():
    e = fresh()
    e.register_file("docs/api/index.md", {"type": "page", "id": rid("p")})          # vault-scoped type
    r = code_of(e.register_file, "docs/api/index.md", {"type": "doc", "id": rid("d")})  # folder-scoped, same path
    r2 = code_of(e.register_file, "docs/API/Index.md", {"type": "doc", "id": rid("d2")})
    OUT["path_across_scopes"] = {"same path, vault scope vs folder scope": r, "case variant of the folder": r2}
    assert r == "path-taken" and r2 == "folder-case-collision"


# ------------------------------------------------------------------ packages (R10)
def test_packages():
    res = {}
    for mode in ("type", "package"):
        e = fresh(member_scope=mode)
        e.register_file("manuscripts/book-a/MAIN.md", {"type": "manuscript", "id": rid("ba")})
        e.register_file("manuscripts/book-b/MAIN.md", {"type": "manuscript", "id": rid("bb")})
        r1 = code_of(e.create, {"type": "chapter", "title": "Intro"}, "", "introduction", package_id=rid("ba"))
        r2 = code_of(e.create, {"type": "chapter", "title": "Intro"}, "", "introduction", package_id=rid("bb"))
        res[f"member_scope={mode}: book-a/introduction, book-b/introduction"] = (r1, r2)
        if mode == "package":
            res["paths"] = [x[0] for x in e.con.execute("SELECT path FROM records ORDER BY path")]
            res["[[introduction]]"] = e.resolve("[[introduction]]")
            res["[[book-a/chapters/introduction]]"] = e.resolve("[[book-a/chapters/introduction]]")["status"]
            res["[[chapters/introduction]]"] = e.resolve("[[chapters/introduction]]")["status"]
            res["[[book-a/MAIN]]"] = e.resolve("[[book-a/MAIN]]").get("path")
            res["[[book-a]] (package by its slug)"] = e.resolve("[[book-a]]").get("path")
            res["Obsidian [[book-a]]"] = e.obsidian("[[book-a]]", "notes/x.md")
            res["Obsidian [[introduction]] (rows are not files)"] = e.obsidian("[[introduction]]", "manuscripts/book-a/MAIN.md")
            res["second package named book-a elsewhere"] = code_of(
                e.register_file, "manuscripts-old/book-a/MAIN.md", {"type": "manuscript", "id": rid("bc")})
            res["non-member type in a package"] = code_of(e.create, {"type": "report", "kind": "x"}, "", "r1", package_id=rid("ba"))
            # move the package: its members' rows must follow (not automatic here: see AMENDMENTS)
    OUT["packages"] = res
    assert res["member_scope=type: book-a/introduction, book-b/introduction"] == ("ok", "name-taken")
    assert res["member_scope=package: book-a/introduction, book-b/introduction"] == ("ok", "ok")
    assert res["[[introduction]]"]["status"] == "missing" and res["[[chapters/introduction]]"] == "ambiguous"
    assert res["[[book-a/chapters/introduction]]"] == "resolved"
    assert res["second package named book-a elsewhere"] == "name-taken"
    assert res["non-member type in a package"] == "not-a-member-type"


# ------------------------------------------------------------------ adopted folders (R10)
def test_adopted():
    e = fresh()
    e2 = Engine(os.path.join(TMP, "adopted.sqlite"), "pk_vault00000000000000", TYPES, adopted=["research/legacy"],
                create=True)
    res = {
        "2019/notes + 2020/notes": (code_of(e2.register_file, "research/legacy/2019/notes.md", {"type": "note", "id": rid("a1")}),
                                    code_of(e2.register_file, "research/legacy/2020/notes.md", {"type": "note", "id": rid("a2")})),
        "'Meeting Notes 2019.md' adopted": e2.register_file("research/legacy/Meeting Notes 2019.md",
                                                            {"type": "note", "id": rid("a3")}),
        "'Meeting Notes 2019.md' managed": code_of(e.register_file, "notes/Meeting Notes 2019.md", {"type": "note", "id": rid("a4")}),
        "adopted 'CON.md'": e2.register_file("research/legacy/CON.md", {"type": "note", "id": rid("a5")}),
        "adopted 'Q3: plan.md'": e2.register_file("research/legacy/Q3: plan.md", {"type": "note", "id": rid("a6")}),
        "adopted 'Notes.md' beside 'notes.md' (from a case-sensitive disk)": (
            code_of(e2.register_file, "research/legacy/x/notes.md", {"type": "note", "id": rid("a7")}),
            code_of(e2.register_file, "research/legacy/x/Notes.md", {"type": "note", "id": rid("a8")})),
        "vault note 'notes' beside adopted 'notes'": code_of(e2.register_file, "notes/notes.md", {"type": "note", "id": rid("a9")}),
        "[[notes]]": e2.resolve("[[notes]]").get("path"),
        "[[2019/notes]]": e2.resolve("[[2019/notes]]").get("path"),
    }
    OUT["adopted"] = res
    assert res["2019/notes + 2020/notes"] == ("ok", "ok")
    assert res["'Meeting Notes 2019.md' managed"] == "bad-slug"
    assert any("windows-device-name" in w for w in res["adopted 'CON.md'"]["warnings"])
    assert any("forbidden-char" in w for w in res["adopted 'Q3: plan.md'"]["warnings"])
    assert res["adopted 'Notes.md' beside 'notes.md' (from a case-sensitive disk)"] == ("ok", "name-taken")


# ------------------------------------------------------------------ expanded path components
def test_path_components():
    e = fresh()
    cases = {
        "client 'ACME/Corp' (separator in value)": {"client": "ACME/Corp"},
        "client 'con'": {"client": "con"},
        "client 'COM0'": {"client": "COM0"},
        "client 'Acme ' (trailing space)": {"client": "Acme "},
        "client '.hidden'": {"client": ".hidden"},
        "client '..'": {"client": ".."},
        "client 'Q3: plan'": {"client": "Q3: plan"},
        "client 256 bytes": {"client": "a" * 256},
        "client 85 x 'ő' (170 B) ok": {"client": "ő" * 85},
        "client 'Acme'": {"client": "Acme"},
        "client 'acme' after 'Acme' (case collision of a folder)": {"client": "acme"},
    }
    res = {}
    for k, h in cases.items():
        r = code_of(e.create, {"type": "client-doc", "title": "t", **h}, "", "brief-" + str(len(res)))
        res[k] = r
    res["{kind} when kind is not fixed"] = code_of(e.create, {"type": "report", "kind": "weekly"}, "", "w1")
    res["{kind} when the contract fixes kind"] = code_of(e.create, {"type": "report-fixed", "kind": "weekly"}, "", "w1")
    errs, warns = N.validate_path("clients/" + "/".join(["d" * 200] * 4) + "/x.md")
    errs2, warns2 = N.validate_path("clients/" + "/".join(["d" * 40] * 5) + "/x.md")
    res["path 4x200-byte folders (813 B)"] = (errs, warns)
    res["path 5x40-byte folders (216 units)"] = (errs2, warns2)
    errs3, _ = N.validate_path("c/" + "/".join(["d" * 250] * 5) + "/x.md")
    res["path > 1023 bytes"] = errs3
    OUT["components"] = res
    assert res["client 'ACME/Corp' (separator in value)"] == "bad-path-template"
    for k in ("client 'con'", "client 'COM0'", "client 'Acme ' (trailing space)", "client '.hidden'", "client '..'",
              "client 'Q3: plan'", "client 256 bytes"):
        assert res[k] == "bad-path", (k, res[k])
    assert res["client 85 x 'ő' (170 B) ok"] == "ok" and res["client 'Acme'"] == "ok"
    assert res["client 'acme' after 'Acme' (case collision of a folder)"] == "folder-case-collision"
    assert res["{kind} when kind is not fixed"] == "bad-path-template" and res["{kind} when the contract fixes kind"] == "ok"
    assert "windows-max-path-risk" in warns2 and "path-too-long-bytes" in errs3


if __name__ == "__main__":
    fails = 0
    try:
        for name, fn in list(globals().items()):
            if name.startswith("test_"):
                try:
                    fn()
                    print("PASS", name)
                except Exception as x:
                    fails += 1
                    import traceback
                    traceback.print_exc()
                    print("FAIL", name, x)
        print(json.dumps(OUT, ensure_ascii=False, indent=1, default=str))
    finally:
        shutil.rmtree(TMP)
    sys.exit(1 if fails else 0)
