"""Contract checks for PKF 0.11 (design sheet R44), round six. Reference for Part II "Adding and changing a type".

As in 0.10 (proto/review5/library/check10.py) **a contract is valid on its own**, and findings are split:
- errors stop a contract being used: they are about the contract itself, its template file, or the things that
  span contracts (one contract per name, one datatype per property name, one journal);
- warnings never stop it: a link to a type the vault lacks, a neighbour it lacks, a near-duplicate shape, a
  template key the contract does not know.

Gone with 0.11: everything about collections, paths, slugs, folder claiming and activation. A `folder` is only
where plainkeep creates records; several types may share one; it is checked as a portable name (R40) and must
not be a system folder. New: the template file (exists, `type` equals the contract name, no `id`, a header
that parses, only Obsidian core placeholders, defaults the contract accepts) and `name_format`.

Safe templates (round six): a template should give a value only to `type` (and `kind` for the journal);
Obsidian's "Insert template" into an existing note REPLACES the note's value with any template value that is set
(an empty string counts), keeps it for a null, and unions lists. A set value is the warning `template-overwrites`.
First-status rule: a record without `status` (absent, null or "") is in `first_status(contract, kind)`.
"""
import datetime as dt
import re
import sys
from pathlib import Path

from catalog11 import BUILT_IN, RESERVED_FOLDERS, CORE_KEYS, CONVENTIONS, PERIODS, OBSIDIAN_TYPE, CORE_OBSIDIAN
import names11 as N

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "review4" / "files"))
import header_a as H  # noqa: E402

DT = re.compile(r"^(text|number|boolean|date|datetime|url|file|list|enum\([^)]*\)|links?\([a-z_-]+\))$")
SCOPED = re.compile(r"^(.+?)(?:\s+@([\w,-]+))?$")
NAME_PLACE = re.compile(r"\{([^{}]*)\}")
OBS_PLACE = re.compile(r"\{\{([^{}]*)\}\}")
OBS_OK = re.compile(r"^(title|date|time|date:[^{}]+|time:[^{}]+)$")
WIKILINK = re.compile(r"^\[\[([^\[\]|#^]+)\]\]$")
REMOVED = {"collection": "a folder is `folder`, a creation default", "path": "records are never placed",
           "slug": "names are titles; use `name_format`", "names": "one name scope: the folder (R40)",
           "stable": "nothing is placed by a value", "status": "contracts have no draft/active state",
           "parts": "a part names its whole in a typed relation", "part_of": "a typed relation",
           "kind_fixed": "a kind is metadata", "collection_status": ""}
ERRORS = {"duplicate-type", "redefines-built-in", "no-meaning", "bad-property", "shadows-core-key",
          "unknown-kind-scope", "kind-names-type", "vocabulary-conflict", "bad-frozen", "bad-unique",
          "removed-key", "removed-section", "unknown-convention", "bad-folder", "reserved-folder",
          "bad-name-format", "period-not-journal", "two-journals", "bad-ids", "contract-id-policy",
          "bad-storage", "bad-suffix", "bad-template-link", "template-missing", "template-header-invalid",
          "template-type-mismatch", "template-has-id", "template-bad-placeholder", "template-bad-default"}
WARNINGS = {"type-absent", "neighbour-absent", "near-duplicate", "no-neighbours", "template-unknown-key",
            "template-date-in-journal", "template-overwrites"}
assert not ERRORS & WARNINGS


def scoped(s):
    """'archived @area' -> ('archived', ['area'])"""
    m = SCOPED.match(s.strip())
    return m.group(1), (m.group(2).split(",") if m.group(2) else [])


def prop(p):
    m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.+?)(?:\s+@([\w,-]+))?$", p)
    if not m:
        return None
    return m.group(1), m.group(2), (m.group(3).split(",") if m.group(3) else [])


def props_of(t):
    return {q[0]: q[1] for q in map(prop, t.get("properties", [])) if q}


# ---------------------------------------------------------------- Obsidian core Templates, emulated
def moment(fmt, when):
    """The moment.js tokens templates use: YYYY YY MM M DD D HH H mm ss dddd ddd; [literal]."""
    out, i = [], 0
    toks = [("YYYY", "%Y"), ("YY", "%y"), ("MMMM", "%B"), ("MMM", "%b"), ("MM", "%m"), ("DD", "%d"),
            ("dddd", "%A"), ("ddd", "%a"), ("HH", "%H"), ("mm", "%M"), ("ss", "%S")]
    while i < len(fmt):
        if fmt[i] == "[":
            j = fmt.find("]", i)
            j = len(fmt) if j < 0 else j
            out.append(fmt[i + 1:j]); i = j + 1
            continue
        for tok, sf in toks:
            if fmt.startswith(tok, i):
                out.append(when.strftime(sf)); i += len(tok)
                break
        else:
            single = {"M": str(when.month), "D": str(when.day), "H": str(when.hour)}
            out.append(single.get(fmt[i], fmt[i])); i += 1
    return "".join(out)


def fill(text, title, when, date_format="YYYY-MM-DD", time_format="HH:mm"):
    """What Obsidian's core Templates plugin does to a template's text before inserting it."""
    def sub(m):
        p = m.group(1)
        if p == "title":
            return title
        if p == "date":
            return moment(date_format, when)
        if p == "time":
            return moment(time_format, when)
        if p.startswith("date:") or p.startswith("time:"):
            return moment(p.split(":", 1)[1], when)
        return m.group(0)
    return OBS_PLACE.sub(sub, text)


# ---------------------------------------------------------------- value checks for template defaults
def value_ok(dtype, v):
    """v is a header_a value; null always passes."""
    if v[0] == "null":
        return True
    base = dtype.split("(")[0]
    if base in ("list", "links"):
        if v[0] != "list":
            return False
        return all(value_ok("link(any)" if base == "links" else "text", x) for x in v[1])
    if v[0] == "list":
        return False
    s = v[1] if v[0] in ("s", "n", "b") else None
    if base == "text":
        return True
    if base == "number":
        return v[0] == "n" or (v[0] == "s" and H.is_number(v[1]))
    if base == "boolean":
        return v[0] == "b"
    if base == "date":
        return v[0] == "s" and H.is_date(s)
    if base == "datetime":
        return v[0] == "s" and (H.is_datetime(s) or bool(re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d$", s)))
    if base == "url":
        return v[0] == "s" and bool(re.match(r"^[a-z][a-z0-9+.-]*:", s))
    if base == "enum":
        return v[0] == "s" and s in [x.strip() for x in dtype[5:-1].split(",")]
    if base in ("link", "file"):
        return v[0] == "s" and bool(WIKILINK.match(s))
    return False


def template_file(t):
    m = WIKILINK.match(t.get("template", "") or "")
    return (m.group(1) + ".md") if m else None


def check_template(t, files, add):
    n = t["name"]
    link = t.get("template")
    if link is None:
        return                                    # optional: records are created with `type:` alone
    path = template_file(t)
    if not path:
        add("bad-template-link", n, f"`{link}`: a template is a wikilink, `[[templates/<Name>]]`")
        return
    if path not in files:
        # Written by path; but Obsidian's rename rewrites it to the shortest form (`[[Meeting notes]]`, round six),
        # so a unique basename among the template files is accepted too. Never a note outside the templates.
        hits = [p for p in files if "/" not in path and p.rsplit("/", 1)[-1] == path]
        if len(hits) != 1:
            add("template-missing", n, f"{link} resolves to no template file" if not hits else f"{link} is ambiguous")
            return
        path = hits[0]
    text = files[path]
    for p in OBS_PLACE.findall(text):
        if not OBS_OK.match(p):
            add("template-bad-placeholder", n, f"{{{{{p}}}}} is not an Obsidian core placeholder")
    r = H.parse(text.encode("utf-8"))
    if not r["ok"]:
        add("template-header-invalid" if r["code"] != "no-header" else "template-type-mismatch", n,
            f"{path}: {r['code']}" + (" (quote every {{placeholder}} in the header)" if r["code"] == "not-flat-scalar" else ""))
        return
    h = dict(r["header"])
    if h.get("type") != ["s", n]:
        add("template-type-mismatch", n, f"{path} has type {h.get('type')}")
    if "id" in h:
        add("template-has-id", n, f"{path}: every record made from it would share one id (R43)")
    if t.get("name_format") == "{period}" and re.search(r"\{\{(date|time)", text):
        add("template-date-in-journal", n, "Daily notes fills {{date}} with today, not the entry's day; the name is the date")
    filled = H.parse(fill(text, "Probe", dt.datetime(2026, 11, 29, 10, 15)).encode("utf-8"))
    fh = dict(filled["header"]) if filled["ok"] else h
    props = props_of(t)
    kinds = t.get("kinds", [])
    kind = fh.get("kind", ["null"])
    for k, v in fh.items():
        if k in ("type",):
            continue
        if k == "kind":
            if v[0] != "null" and (v[0] != "s" or v[1] not in kinds):
                add("template-bad-default", n, f"kind {v}")
        elif k == "status":
            ok = [s for s, only in map(scoped, t.get("statuses", []))
                  if not only or kind[0] == "null" or kind[1] in only]
            if v[0] != "null" and (v[0] != "s" or v[1] not in ok):
                add("template-bad-default", n, f"status {v} (allowed: {ok})")
        elif k in props:
            if not value_ok(props[k], v):
                add("template-bad-default", n, f"{k}: {v} is not a {props[k]}")
        elif k in ("created", "updated"):
            if not value_ok("date", v):
                add("template-bad-default", n, f"{k}: {v} is not a date")
        elif k not in CORE_KEYS:
            add("template-unknown-key", n, f"{k} is not a property of {n}")
    journal_kind = t.get("name_format") == "{period}"
    for k, v in h.items():
        if k == "type" or (k == "kind" and journal_kind) or v[0] == "null" or v == ["list", []]:
            continue
        add("template-overwrites", n, f"{k}: {v[1]!r} would replace the value of a note the template is inserted into")


def check_name_format(t, add):
    n, nf = t["name"], t.get("name_format", "{title}")
    if not isinstance(nf, str) or not nf:
        add("bad-name-format", n, repr(nf)); return
    places = NAME_PLACE.findall(nf)
    literal = NAME_PLACE.sub("", nf)
    if not places:
        add("bad-name-format", n, f"`{nf}` has no placeholder: every record would get one name")
    if "{" in literal or "}" in literal:
        add("bad-name-format", n, f"`{nf}`: unbalanced braces")
    bad = [r for r in N.component_reasons(literal.replace(" ", "x") or "x", note=True)
           if r.split()[0] in ("forbidden-char", "link-breaker", "control-char")]
    if bad:
        add("bad-name-format", n, f"`{nf}`: literal text is not portable ({', '.join(bad)})")
    props = props_of(t)
    for p in places:
        if p in ("title", "date", "period"):
            continue
        dtype = props.get(p)
        if dtype in ("text", "number", "date") and p in t.get("required", []):
            continue
        add("bad-name-format", n, f"{{{p}}}: a placeholder is title, date, period, or a required text, number "
            "or date property")
    if "period" in places:
        if nf != "{period}":
            add("bad-name-format", n, "`{period}` is the whole name of a journal entry")
        if "journal" not in t.get("uses", []) or not t.get("kinds") or not set(t["kinds"]) <= set(PERIODS):
            add("period-not-journal", n, "a `{period}` type is the journal: uses [journal], kinds are periods")


def check_folder(t, add):
    n, f = t["name"], t.get("folder")
    if not isinstance(f, str) or not f:
        add("bad-folder", n, "folder is a vault-relative folder, `/` for the root"); return
    if f == "/":
        return
    parts = f.strip("/").split("/")
    for c in parts:
        for r in N.component_reasons(c):
            add("bad-folder", n, f"`{c}`: {r}")
    if N.key(parts[0]) in {N.key(r) for r in RESERVED_FOLDERS}:
        add("reserved-folder", n, f"`{parts[0]}/` is a system folder")


def check(lib, vault_types=None, files=None):
    """Check every contract in `lib`. `vault_types`: every type name the vault has (default: lib's).
    `files`: vault-relative path -> text of the template files the vault has (default: lib's own, rendered)."""
    if files is None:
        files = {template_path(t): render_template(t) for t in lib if t.get("template")}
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
    journals = [t["name"] for t in lib if t.get("name_format") == "{period}"]
    if len(journals) > 1:
        add("two-journals", ",".join(journals), "one type is the journal")
    vocab = {}
    for t in lib:
        n = t["name"]
        kinds = set(t.get("kinds", []))
        statuses = [scoped(s)[0] for s in t.get("statuses", [])]
        props = props_of(t)
        if not t.get("meaning"):
            add("no-meaning", n, "")
        if not t.get("not_this"):
            add("no-neighbours", n, "")
        if "## Template" in t.get("sections", []):
            add("removed-section", n, "`## Template` is a template file in 0.11 (`template:`)")
        for k, why in REMOVED.items():
            if k in t:
                add("removed-key", n, f"`{k}` is gone in 0.11: {why}")
        if "id" in t and t["id"] in ("required", "on-reference"):
            add("contract-id-policy", n, "`id` is the contract note's own id; the id policy is `ids`")
        if t.get("ids", "on-reference") not in ("required", "on-reference"):
            add("bad-ids", n, repr(t.get("ids")))
        if t.get("storage", "files") not in ("files", "table"):
            add("bad-storage", n, repr(t.get("storage")))
        for s in t.get("suffixes", []):
            if not re.match(r"^[a-z0-9]+$", s):
                add("bad-suffix", n, s)
        for c in t.get("uses", []):
            if c not in CONVENTIONS:
                add("unknown-convention", n, c)
        for other in t.get("not_this", {}):
            if other not in types:
                add("neighbour-absent", n, other)
        check_folder(t, add)
        check_name_format(t, add)
        check_template(t, files, add)

        def kscope(where, items):
            for s in items:
                for k in scoped(s)[1]:
                    if k not in kinds:
                        add("unknown-kind-scope", n, f"{where}: {s}")
        for where in ("statuses", "required", "append_only", "max_words"):
            kscope(where, t.get(where, []))
        for p in t.get("properties", []):
            q = prop(p)
            if not q or not DT.match(q[1]):
                add("bad-property", n, p)
                continue
            key, dtype, only = q
            if key in CORE_KEYS:
                add("shadows-core-key", n, key)
            vocab.setdefault(key, set()).add(dtype)
            for k in only:
                if k not in kinds:
                    add("unknown-kind-scope", n, f"{key} @{k}")
            m = re.match(r"links?\(([a-z_-]+)\)", dtype)
            if m and m.group(1) != "any" and m.group(1) not in types:
                add("type-absent", n, f"{key}: {dtype} validates as link(any) until the vault has `{m.group(1)}`")
        for k in kinds:
            if k in types and k != n:
                add("kind-names-type", n, k)
        fr = t.get("frozen", [])
        if fr:
            if t.get("frozen_from") not in statuses:
                add("bad-frozen", n, f"frozen_from `{t.get('frozen_from')}` is not a status")
            for f in fr:
                if not f.startswith("## ") and f not in set(props) | CORE_KEYS:
                    add("bad-frozen", n, f"`{f}` is neither a `## Section` nor a property")
        for u in t.get("unique", []):
            if u not in props:
                add("bad-unique", n, u)
    for key, dts in vocab.items():
        if len(dts) > 1:
            add("vocabulary-conflict", key, " vs ".join(sorted(dts)))

    def shape(t):
        return {scoped(s)[0] for s in t.get("statuses", [])} | set(props_of(t))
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


# ------------------------------- rendering: plainkeep/types/*.type.md and templates/* template.md
LIST_KEYS = ("statuses", "kinds", "required", "properties", "append_only", "max_words", "unique", "frozen",
             "suffixes")


def template_path(t):
    return template_file(t)


def _lst(xs):
    return H.render(("list", [("s", x) for x in xs]))


def render(t):
    """plainkeep/types/<name>.type.md: the contract. No `id` (a contract is addressed by its name; it gets one on reference,
    like any note), no `status`, no `## Template`."""
    s = lambda v: H.render(("s", v))  # noqa: E731
    lines = ["---", "type: type", f"name: {s(t['name'])}", f"folder: {s(t['folder'])}"]
    if t.get("template"):
        lines.append(f"template: {s(t['template'])}")
    lines.append(f"name_format: {s(t.get('name_format', '{title}'))}")
    lines.append(f"ids: {t.get('ids', 'on-reference')}")
    for k in LIST_KEYS:
        if t.get(k):
            lines.append(f"{k}: {_lst(t[k])}")
    if t.get("frozen_from"):
        lines.append(f"frozen_from: {t['frozen_from']}")
    if t.get("storage"):
        lines.append(f"storage: {t['storage']}")
    lines.append(f"uses: {_lst(t.get('uses', []))}")
    lines.append(f"library: {s(t['name'] + '@' + str(t['version']))}")
    lines.append("---")
    nt = "\n".join(f"- **{o}**: {why}" for o, why in t["not_this"].items())
    return "\n".join(lines) + "\n" + f"## Meaning\n\n{t['meaning']}\n\n## Not this\n\n{nt}\n"


def render_template(t):
    """templates/<Name> template.md: an ordinary Obsidian core template. Header: `type` and empty fields
    (null scalars, empty lists), `kind: day` for the journal; never `id`, never `created`.
    Placeholders in the header are quoted, so the template note's own header stays valid."""
    lines = ["---", f"type: {t['name']}"]
    for k, v in t.get("defaults", []):
        lines.append(f"{k}:" + (f" {v}" if v != "" else ""))
    lines.append("---")
    return "\n".join(lines) + "\n" + t.get("body", "")


def parse_contract(text):
    """A contract file back into the catalog's dict shape (header keys; `meaning`, `not_this`, `sections`)."""
    r = H.parse(text.encode("utf-8"))
    if not r["ok"]:
        return None
    d = {}
    for k, v in r["header"]:
        if v[0] == "list":
            d[k] = [x[1] for x in v[1]]
        elif v[0] == "null":
            d[k] = None
        else:
            d[k] = v[1]
    if "library" in d:
        d["version"] = int(d["library"].rsplit("@", 1)[1])
    body = r["body"]
    secs = re.split(r"^(## .+)$", body, flags=re.M)
    d["sections"] = [s.strip() for s in secs[1::2]]
    parts = dict(zip(d["sections"], [x.strip() for x in secs[2::2]]))
    d["meaning"] = parts.get("## Meaning", "")
    d["not_this"] = dict(re.findall(r"^- \*\*([^*]+)\*\*: (.*)$", parts.get("## Not this", ""), flags=re.M))
    return d


def parse_template(text):
    r = H.parse(text.encode("utf-8"))
    return (r["header"], r["body"]) if r["ok"] else None


TYPES_DIR = "plainkeep/types"     # feature configuration, written only when the types feature is enabled


def contract_path(t):
    return f"{TYPES_DIR}/{t['name']}.type.md"      # the dotted suffix: no bare link can hit a contract


def first_status(t, kind=None):
    """The status of a record that has none: the first of `statuses` that applies to its kind."""
    for s, only in map(scoped, t.get("statuses", [])):
        if not only or kind in only:
            return s
    return None


def write_library(lib, root):
    """render(): write plainkeep/types/<name>.type.md and templates/<Name> template.md under `root`."""
    root = Path(root)
    (root / TYPES_DIR).mkdir(parents=True, exist_ok=True)
    (root / "templates").mkdir(parents=True, exist_ok=True)
    out = []
    for t in lib:
        p = root / contract_path(t)
        p.write_text(render(t), encoding="utf-8", newline="")
        out.append(p)
        if t.get("template"):
            q = root / template_path(t)
            q.write_text(render_template(t), encoding="utf-8", newline="")
            out.append(q)
    return out


def roundtrip(lib, root):
    """Write, read back, compare with the catalog, and check the written files as a vault would."""
    write_library(lib, root)
    root = Path(root)
    bad = []
    parsed = []
    for t in lib:
        c = parse_contract((root / contract_path(t)).read_text(encoding="utf-8"))
        if c is None:
            bad.append((t["name"], "contract unparseable")); continue
        for k in ("name", "folder", "template", "name_format", "ids", "uses", "version", "meaning", "not_this",
                  "frozen_from") + LIST_KEYS:
            want = t.get(k) if t.get(k) not in ([], None, "") else None
            got = c.get(k) if c.get(k) not in ([], None, "") else None
            if want != got:
                bad.append((t["name"], f"{k}: {got!r} != {want!r}"))
        tp = parse_template((root / template_path(t)).read_text(encoding="utf-8"))
        if tp is None:
            bad.append((t["name"], "template unparseable")); continue
        hdr, body = tp
        if [k for k, _ in hdr] != ["type"] + [k for k, _ in t["defaults"]] or body != t.get("body", ""):
            bad.append((t["name"], "template differs"))
        parsed.append(c)
    files = {str(p.relative_to(root)): p.read_text(encoding="utf-8") for p in (root / "templates").glob("*.md")}
    F = check(parsed, files=files)
    return bad, F


def obsidian_types(lib):
    """.obsidian/types.json for the vault: the shared vocabulary as Obsidian property types."""
    out = dict(CORE_OBSIDIAN)
    for t in lib:
        for k, dtype in props_of(t).items():
            out[k] = OBSIDIAN_TYPE[dtype.split("(")[0]]
    return {"types": dict(sorted(out.items()))}


# ---------------------------------------------------------------- the name plainkeep gives a new record
def period_name(kind, day):
    if kind == "day":
        return day.isoformat()
    if kind == "week":
        y, w, _ = day.isocalendar()
        return f"{y}-W{w:02d}"
    if kind == "month":
        return f"{day.year}-{day.month:02d}"
    if kind == "quarter":
        return f"{day.year}-Q{(day.month - 1) // 3 + 1}"
    return str(day.year)


def new_record_name(t, title, header, day, existing):
    """(basename, None) or (None, reason). Expands `name_format`, then names11.name_for: forbidden characters
    removed, Obsidian's ` 1` suffix when taken. A `{period}` name is never suffixed: one entry per period."""
    def val(p):
        if p == "title":
            return title
        if p == "date":
            return day.isoformat()
        if p == "period":
            return period_name(header.get("kind", "day"), day)
        return str(header[p])
    raw = NAME_PLACE.sub(lambda m: val(m.group(1)), t.get("name_format", "{title}"))
    if t.get("name_format") == "{period}":
        return (raw, None) if N.key(raw + ".md") not in {N.key(e) for e in existing} else (None, "period-exists")
    return N.name_for(raw, t["folder"], existing), None
