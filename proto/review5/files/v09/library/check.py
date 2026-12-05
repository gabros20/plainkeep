"""Collision and completeness checks for a PKF type library (PKF 0.9 §8.6, Appendix: the standard type library).

Each check returns findings as (code, type, detail). The same checks are what an engine runs when a person
or an agent adds or changes a contract (`check_type`, Core r9 §11.1): a library is a set of contracts.
"""
import hashlib, re, sys
from pathlib import Path
from catalog import BUILT_IN, BUILT_IN_FOLDERS, CORE_KEYS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "review4" / "files"))
import header_a as H  # noqa: E402

PLACE = re.compile(r"\{([^}]+)\}")
DT = re.compile(r"^(text|number|boolean|date|datetime|url|file|list|enum\([^)]*\)|links?\([a-z_-]+\))$")
PACKAGE_MAIN = re.compile(r"\{slug\}/[A-Z]+$")


def prop(p):
    """'price: number @product' -> ('price', 'number', ['product'])"""
    m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.+?)(?:\s+@([\w,-]+))?$", p)
    if not m:
        return None
    return m.group(1), m.group(2), (m.group(3).split(",") if m.group(3) else [])


def check(lib, contracts_only=False):
    F = []
    add = lambda code, t, d: F.append((code, t, d))
    names = {}
    for t in lib:
        names.setdefault(t["name"], []).append(t)
    types = set(names) | BUILT_IN
    # C1 one contract per name; built-ins are not redefined (hub is both built in and in knowledge)
    for n, ts in names.items():
        if len(ts) > 1:
            add("duplicate-type", n, f"{len(ts)} contracts")
        if n in BUILT_IN - {"hub"}:
            add("redefines-built-in", n, "")
    # C2 collections are unique and never a reserved folder
    cols = {}
    for t in lib:
        cols.setdefault(t["collection"], []).append(t["name"])
        if t["collection"] in BUILT_IN_FOLDERS:
            add("reserved-collection", t["name"], t["collection"])
    for c, ns in cols.items():
        if len(ns) > 1:
            add("shared-collection", ",".join(ns), c)
    vocab = {}
    for t in lib:
        n = t["name"]
        kinds = set(t.get("kinds", []))
        # C3 a contract is a contract: meaning, neighbours, template, and some shape
        if not t.get("meaning"):
            add("no-meaning", n, "")
        if not t.get("template"):
            add("no-template", n, "")
        if not t.get("not_this"):
            add("no-neighbours", n, "the contract never says which type to use instead")
        if not (kinds or t.get("statuses") or t.get("properties")):
            add("name-only", n, "no kinds, statuses or properties")
        for other in t.get("not_this", {}):
            if other not in types:
                add("neighbour-unknown", n, other)
        # C4/C5 properties: well-formed, never a core key, one datatype per name across the library
        for p in t.get("properties", []):
            q = prop(p)
            if not q or not DT.match(q[1]):
                add("bad-property", n, p)
                continue
            key, dt, only = q
            if key in CORE_KEYS:
                add("shadows-core-key", n, f"{key}: core key `{key}` already means something else (§5)")
            vocab.setdefault(key, set()).add(dt)
            for k in only:
                if k not in kinds:
                    add("unknown-kind-scope", n, f"{key} @{k}")
            m = re.match(r"links?\(([a-z_-]+)\)", dt)
            if m and m.group(1) != "any" and m.group(1) not in types:
                add("link-to-unknown-type", n, dt)
        # C6 paths: allowed placeholders only, and every path ends in the slug or a package's main file
        path = t["path"]
        for ph in PLACE.findall(path):
            if ph == "slug" or ph in ("created:yyyy", "created:mm", "created:date"):
                continue
            if ph == "kind" and t.get("kind_fixed"):
                continue
            if ph in t.get("stable", []):
                continue
            add("bad-placeholder", n, ph)
        if not (path.endswith("{slug}") or PACKAGE_MAIN.search(path)):
            add("path-not-unique", n, f"{path}: two records can get the same path")
        # C8 packages and parts
        is_pkg = bool(PACKAGE_MAIN.search(path))
        if t.get("parts") and not is_pkg:
            add("parts-on-non-package", n, "")
        for p in t.get("parts", []):
            if p not in names:
                add("part-type-unknown", n, p)
        for uses in t.get("used_as_package_in_examples", []):
            if not is_pkg:
                add("package-and-plain", n, uses)
        # C9 contract keys must not reuse the words of built-in machinery
        for k in t.get("extra_keys", []):
            if k in BUILT_IN or k in BUILT_IN_FOLDERS:
                add("key-reuses-built-in-word", n, f"`{k}` is also the built-in `member` type and plainkeep/{k}/")
        # C10 a kind never names another type
        for k in kinds:
            if k in types and k != n:
                add("kind-names-type", n, k)
    for key, dts in vocab.items():
        if len(dts) > 1:
            add("vocabulary-conflict", key, " vs ".join(sorted(dts)))
    # C11 near-duplicates (PKF §8.5) must name each other as neighbours
    def shape(t):
        return set(t.get("statuses", [])) | {prop(p)[0] for p in t.get("properties", []) if prop(p)}
    for i, a in enumerate(lib):
        for b in lib[i + 1:]:
            sa, sb = shape(a), shape(b)
            if sa and sb and len(sa & sb) / len(sa | sb) >= 0.8:
                if b["name"] not in a.get("not_this", {}) and a["name"] not in b.get("not_this", {}):
                    add("near-duplicate", f"{a['name']},{b['name']}", "same shape and no stated difference")
    # C12 types referenced by the docs but not in the library
    for t in lib:
        for u in t.get("examples_reference", []):
            if u not in types:
                add("undefined-type-used", t["name"], u)
    return F


# ---------------------------------------------------------------- rendering to real type records
def render(t, i):
    def lst(xs):
        return H.render(("list", [("s", x) for x in xs]))
    lines = ["---", "type: type", f"id: pk_{hashlib.sha256(('pkf-library/1' + chr(0) + t['name']).encode()).hexdigest()[:20]}", f"name: {t['name']}",
             f"collection: {t['collection']}", f"path: {H.render(('s', t['path']))}"]
    if t.get("kind_fixed"):
        lines.append("kind_fixed: true")
    for k in ("statuses", "kinds", "required", "properties", "append_only", "suffixes", "parts"):
        if t.get(k):
            lines.append(f"{k}: {lst(t[k])}")
    for k in ("max_words", "sensitivity"):
        if t.get(k):
            lines.append(f"{k}: {t[k]}")
    lines.append("---")
    nt = "\n".join(f"- **{o}**: {why}" for o, why in t["not_this"].items())
    body = (f"# {t['name']}\n\n## Meaning\n\n{t['meaning']}\n\n## Not this\n\n{nt}\n\n"
            f"## Template\n\n```markdown\n{t['template']}\n```\n")
    return "\n".join(lines) + "\n" + body


def roundtrip(lib, out):
    """Write every contract as types/<name>.md, parse it with the Files implementation, compare."""
    out.mkdir(parents=True, exist_ok=True)
    bad = []
    for i, t in enumerate(lib):
        data = render(t, i).encode()
        (out / f"{t['name']}.md").write_bytes(data)
        r = H.parse(data)
        if not r["ok"]:
            bad.append((t["name"], r.get("code")))
            continue
        h = dict(r["header"])
        got = [v[1] for v in h["properties"][1]] if "properties" in h else []
        if got != t.get("properties", []) or h["name"][1] != t["name"]:
            bad.append((t["name"], "read-back differs"))
    return bad
