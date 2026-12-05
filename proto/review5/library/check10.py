"""Contract checks for PKF 0.10 (Part II, "Adding and changing a type"), round five.

The change from 0.9 (v09/check.py): **a contract is valid on its own.** Findings are split into
- errors, which stop a contract being used: they are about the contract itself, or about the two things that
  span contracts (unique names and folders, one datatype per property name);
- warnings, which never stop it: a link to a type the vault does not have (validated as link(any)), a
  neighbour in `## Not this` the vault does not have, a near-duplicate shape (advice).
"""
import hashlib, re, sys
from pathlib import Path
from catalog10 import BUILT_IN, BUILT_IN_FOLDERS, CORE_KEYS, CONVENTIONS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "review4" / "files"))
import header_a as H  # noqa: E402

PLACE = re.compile(r"\{([^}]+)\}")
DT = re.compile(r"^(text|number|boolean|date|datetime|url|file|list|enum\([^)]*\)|links?\([a-z_-]+\))$")
PACKAGE_MAIN = re.compile(r"\{slug\}/[A-Z]+$")
SCOPED = re.compile(r"^(.+?)(?:\s+@([\w,-]+))?$")
SLUG_PLACE = {"title", "period", "created:date", "created:yyyy"}
ERRORS = {"duplicate-type", "redefines-built-in", "reserved-collection", "shared-collection", "no-meaning",
          "no-template", "bad-property", "shadows-core-key", "unknown-kind-scope", "bad-placeholder",
          "path-not-unique", "parts-on-non-package", "kind-names-type", "vocabulary-conflict",
          "bad-slug-template", "bad-frozen", "bad-unique", "removed-key", "unknown-convention"}
WARNINGS = {"type-absent", "neighbour-absent", "near-duplicate", "no-neighbours", "part-type-absent"}


def scoped(s):
    """'archived @area' -> ('archived', ['area'])"""
    m = SCOPED.match(s.strip())
    return m.group(1), (m.group(2).split(",") if m.group(2) else [])


def prop(p):
    m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.+?)(?:\s+@([\w,-]+))?$", p)
    if not m:
        return None
    return m.group(1), m.group(2), (m.group(3).split(",") if m.group(3) else [])


def check(lib, vault_types=None):
    """Check every contract in `lib`. `vault_types` is every type name the vault has (default: lib's)."""
    F = []
    add = lambda code, t, d: F.append((code, t, d))
    names = {}
    for t in lib:
        names.setdefault(t["name"], []).append(t)
    types = set(vault_types if vault_types is not None else names) | BUILT_IN
    for n, ts in names.items():
        if len(ts) > 1:
            add("duplicate-type", n, f"{len(ts)} contracts")
        if n in BUILT_IN - {"hub"}:
            add("redefines-built-in", n, "")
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
        statuses = [scoped(s)[0] for s in t.get("statuses", [])]
        if not t.get("meaning"):
            add("no-meaning", n, "")
        if "template" not in t:
            add("no-template", n, "")
        if not t.get("not_this"):
            add("no-neighbours", n, "")
        for c in t.get("uses", []):
            if c not in CONVENTIONS:
                add("unknown-convention", n, c)
        for k in ("kind_fixed",):
            if k in t:
                add("removed-key", n, f"`{k}` is gone in 0.10: a kind is metadata and never moves a file")
        for other in t.get("not_this", {}):
            if other not in types:
                add("neighbour-absent", n, other)
        # kind scopes everywhere: properties, statuses, required, append_only, max_words
        def kscope(where, items, split=scoped):
            for s in items:
                for k in split(s)[-1]:
                    if k not in kinds:
                        add("unknown-kind-scope", n, f"{where}: {s}")
        kscope("statuses", t.get("statuses", []))
        kscope("required", t.get("required", []))
        kscope("append_only", t.get("append_only", []))
        kscope("max_words", t.get("max_words", []))
        for p in t.get("properties", []):
            q = prop(p)
            if not q or not DT.match(q[1]):
                add("bad-property", n, p)
                continue
            key, dt, only = q
            if key in CORE_KEYS:
                add("shadows-core-key", n, key)
            vocab.setdefault(key, set()).add(dt)
            for k in only:
                if k not in kinds:
                    add("unknown-kind-scope", n, f"{key} @{k}")
            m = re.match(r"links?\(([a-z_-]+)\)", dt)
            if m and m.group(1) != "any" and m.group(1) not in types:
                add("type-absent", n, f"{key}: {dt} validates as link(any) until the vault has `{m.group(1)}`")
        path = t["path"]
        for ph in PLACE.findall(path):
            if ph in ("slug", "created:yyyy", "created:mm", "created:date") or ph in t.get("stable", []):
                continue
            add("bad-placeholder", n, ph + (" (removed in 0.10)" if ph == "kind" else ""))
        if not (path.endswith("{slug}") or PACKAGE_MAIN.search(path)):
            add("path-not-unique", n, path)
        is_pkg = bool(PACKAGE_MAIN.search(path))
        if t.get("parts") and not is_pkg:
            add("parts-on-non-package", n, "")
        for p in t.get("parts", []):
            if p not in types:
                add("part-type-absent", n, p)
        for k in kinds:
            if k in types and k != n:
                add("kind-names-type", n, k)
        # generic contract keys
        st = t.get("slug")
        if st is not None:
            props = {prop(p)[0]: prop(p)[1] for p in t.get("properties", []) if prop(p)}
            for ph in PLACE.findall(st):
                base = ph.split(":")[0]
                if ph in SLUG_PLACE or (ph.endswith(":date") and props.get(base) in ("date", "datetime")
                                         and base in t.get("required", [])):
                    continue
                add("bad-slug-template", n, f"{{{ph}}}: a slug placeholder is title, period, created, or a required date")
            if "{period}" in st and not kinds <= {"day", "week", "month", "quarter", "year"}:
                add("bad-slug-template", n, "{period} needs kinds that are periods")
        fr = t.get("frozen", [])
        if fr:
            if t.get("frozen_from") not in statuses:
                add("bad-frozen", n, f"frozen_from `{t.get('frozen_from')}` is not a status")
            keys = {prop(p)[0] for p in t.get("properties", []) if prop(p)} | CORE_KEYS
            for f in fr:
                if not f.startswith("## ") and f not in keys:
                    add("bad-frozen", n, f"`{f}` is neither a `## Section` nor a property")
        for u in t.get("unique", []):
            if u not in {prop(p)[0] for p in t.get("properties", []) if prop(p)}:
                add("bad-unique", n, u)
    for key, dts in vocab.items():
        if len(dts) > 1:
            add("vocabulary-conflict", key, " vs ".join(sorted(dts)))

    def shape(t):
        return {scoped(s)[0] for s in t.get("statuses", [])} | {prop(p)[0] for p in t.get("properties", []) if prop(p)}
    for i, a in enumerate(lib):
        for b in lib[i + 1:]:
            sa, sb = shape(a), shape(b)
            if sa and sb and len(sa & sb) / len(sa | sb) >= 0.8:
                if b["name"] not in a.get("not_this", {}) and a["name"] not in b.get("not_this", {}):
                    add("near-duplicate", f"{a['name']},{b['name']}", "advice: say how they differ")
    return F


def errors(F):
    return [f for f in F if f[0] in ERRORS]


def warnings(F):
    return [f for f in F if f[0] in WARNINGS]


# ---------------------------------------------------------------- rendering to real type records
def render(t):
    def lst(xs):
        return H.render(("list", [("s", x) for x in xs]))
    tid = "pk_" + hashlib.sha256(("pkf-library/1" + chr(0) + t["name"]).encode()).hexdigest()[:20]
    lines = ["---", "type: type", f"id: {tid}", "status: active", f"name: {t['name']}", f"collection: {t['collection']}",
             f"path: {H.render(('s', t['path']))}"]
    if t.get("slug"):
        lines.append(f"slug: {H.render(('s', t['slug']))}")
    for k in ("statuses", "kinds", "required", "properties", "append_only", "max_words", "unique", "frozen",
              "suffixes", "parts"):
        if t.get(k):
            lines.append(f"{k}: {lst(t[k])}")
    if t.get("frozen_from"):
        lines.append(f"frozen_from: {t['frozen_from']}")
    lines.append(f"uses: {lst(t.get('uses', []))}")
    lines.append(f"library: {H.render(('s', t['name'] + '@' + str(t['version'])))}")
    lines.append("---")
    nt = "\n".join(f"- **{o}**: {why}" for o, why in t["not_this"].items())
    body = (f"# {t['name']}\n\n## Meaning\n\n{t['meaning']}\n\n## Not this\n\n{nt}\n\n"
            f"## Template\n\n```markdown\n{t['template']}\n```\n")
    return "\n".join(lines) + "\n" + body


def roundtrip(lib, out):
    out.mkdir(parents=True, exist_ok=True)
    bad = []
    for t in lib:
        data = render(t).encode()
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
