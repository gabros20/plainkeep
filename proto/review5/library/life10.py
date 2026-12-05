"""The parts of "the life of a record" (PKF 0.10, R26, R30-R32) that depend only on contracts:
naming on create, collisions, frozen edits, retype, area closure for the egress policy, and the name registry.

Pure functions over dicts; no files. 0.9 equivalents are given where a reproduction needs them.
"""
import datetime as _dt
import re
import unicodedata
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "files"))
import records10 as _files  # noqa: E402

from check10 import scoped, prop

# ---------------------------------------------------------------- naming
def fold_slug(text, limit=60):
    """The one fold of PKF 0.10 §17 (amendment F6 of proto/review5/files): shared, not reimplemented."""
    return _files.fold_slug(text, limit)


def period(kind, day):
    """The period name of a journal entry made on `day` (a date)."""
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


def period_start(kind, day):
    if kind == "week":
        y, w, _ = day.isocalendar()
        return _dt.date.fromisocalendar(y, w, 1)
    if kind == "month":
        return day.replace(day=1)
    if kind == "quarter":
        return day.replace(month=(day.month - 1) // 3 * 3 + 1, day=1)
    if kind == "year":
        return day.replace(month=1, day=1)
    return day


def base_slug(contract, header, today):
    """The slug a new record gets from its contract's `slug` template (default `{title}`)."""
    tpl = contract.get("slug", "{title}")
    def val(ph):
        if ph == "title":
            return fold_slug(header.get("title", "untitled"))
        if ph == "period":
            return period(header["kind"], today)
        if ph in ("created:date",):
            return today.isoformat()
        if ph == "created:yyyy":
            return str(today.year)
        name, fmt = ph.split(":")
        return str(header[name])[:10]                # a required date or datetime, as its date
    return re.sub(r"\{([^}]+)\}", lambda m: val(m.group(1)), tpl)


def name_for(contract, header, today, taken):
    """Collision rule: the base slug, else the smallest free `-2`, `-3`, ... `taken` holds name keys."""
    b = base_slug(contract, header, today)
    if contract.get("slug") == "{period}":
        return (b, None) if b.casefold() not in taken else (None, "period-exists")   # one entry per period
    if b.casefold() not in taken:
        return b, None
    n = 2
    while f"{b}-{n}".casefold() in taken:
        n += 1
    return f"{b}-{n}", None


def name_for_v09(contract, header, today, taken):
    """0.9 has no collision rule: §9.2 says a taken name is taken."""
    b = fold_slug(header.get("title", "untitled"))
    return (b, None) if b.casefold() not in taken else (None, "name-taken")


# ---------------------------------------------------------------- frozen sections and keys
def sections(body):
    """Own text per `## ` heading (enough for the check; the real function is PKF §11)."""
    out, cur = {}, None
    for line in body.split("\n"):
        if line.startswith("## "):
            cur = line[3:].strip(); out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def edit_findings(contract, old, new):
    """Findings for an edit of a record from `old` to `new` (dicts with header and body)."""
    F = []
    statuses = [scoped(s)[0] for s in contract.get("statuses", [])]
    frm = contract.get("frozen_from")
    if contract.get("frozen") and frm in statuses:
        st = old["header"].get("status")
        if st in statuses and statuses.index(st) >= statuses.index(frm):
            so, sn = sections(old["body"]), sections(new["body"])
            for f in contract["frozen"]:
                if f.startswith("## "):
                    s = f[3:]
                    if so.get(s) != sn.get(s):
                        F.append(("changed-after-" + st, f))
                elif old["header"].get(f) != new["header"].get(f):
                    F.append(("changed-after-" + st, f))
    return F


def unique_findings(contract, records):
    F, seen = [], {}
    for u in contract.get("unique", []):
        for r in records:
            v = r["header"].get(u)
            if v in (None, ""):
                continue
            if v in seen.setdefault(u, {}):
                F.append(("duplicate-" + u, v, seen[u][v], r["header"]["id"]))
            seen[u][v] = r["header"]["id"]
    return F


# ---------------------------------------------------------------- status and kind scopes
def allowed_statuses(contract, kind):
    out = []
    for s in contract.get("statuses", []):
        name, only = scoped(s)
        if not only or kind in only:
            out.append(name)
    return out


def path_of(contract, header, slug, v09=False):
    p = contract["path"]
    created = header.get("created", "2026-01-01")
    p = p.replace("{created:yyyy}", created[:4]).replace("{created:mm}", created[5:7]) \
         .replace("{created:date}", created[:10]).replace("{slug}", slug)
    if v09:
        p = p.replace("{kind}", str(header.get("kind")))
    return contract["collection"] + "/" + p + ".md"


# ---------------------------------------------------------------- retype
def retype(record, slug, old, new, kind=None, status=None):
    """R26: one plan. Keeps id, slug and every key the new contract does not forbid; asks for a kind or a
    status when the new contract requires one the record cannot keep. Returns (plan, questions)."""
    h = dict(record["header"])
    q = []
    k = kind if kind is not None else h.get("kind")
    if new.get("kinds"):
        if k not in new["kinds"]:
            if "kind" in [scoped(r)[0] for r in new.get("required", [])]:
                q.append(("kind", new["kinds"]))
            k = None
    else:
        k = None
    s = status if status is not None else h.get("status")
    al = allowed_statuses(new, k)
    if al and s not in al:
        s = al[0]                                   # the new type's first status, shown in the preview
    elif not al:
        s = None
    nh = {key: v for key, v in h.items() if key not in ("type", "kind", "status")}
    nh["type"] = new["name"]
    if k is not None:
        nh["kind"] = k
    if s is not None:
        nh["status"] = s
    moved_from = path_of(old, h, slug)
    moved_to = path_of(new, nh, slug)
    plan = {"op": "retype", "id": h["id"], "header": nh, "from": moved_from, "to": moved_to,
            "dropped": {key: h[key] for key in ("kind", "status") if key in h and nh.get(key) != h[key]}}
    return plan, q


# ---------------------------------------------------------------- the egress policy's area match
def withheld(records, area_ids, transitive=True):
    """Ids a rule "withhold everything linked to these areas" matches. A record matches when its
    `projects` links reach an area, directly or (0.10) through projects that link it in turn."""
    links = {r["id"]: set(r.get("projects", [])) for r in records}
    out = set(area_ids)
    changed = True
    while changed:
        changed = False
        for rid, ps in links.items():
            if rid not in out and ps & out and (transitive or ps & set(area_ids)):
                out.add(rid); changed = True
        if not transitive:
            break
    return out


# ---------------------------------------------------------------- the name registry: contracts' names
def registry_conflicts(record_slugs, contracts, v09):
    """Names a record cannot take. 0.9: a slug MUST NOT equal a type or a collection name (§9.2), and
    contracts are vault-scoped records. 0.10: `types/` is folder-scoped; no reservation."""
    if not v09:
        return set()
    reserved = {c["name"] for c in contracts} | {c["collection"] for c in contracts} | {"vault"}
    return {s for s in record_slugs if s in reserved}


# ---------------------------------------------------------------- amendments found by the tests
def retype_guarded(record, slug, old, new, **kw):
    """Amendment L1: a retype is an edit. A record in a frozen status cannot leave its contract, because the
    keys and sections its status locks would then be governed by another contract (or by none)."""
    st = record["header"].get("status")
    statuses = [scoped(s)[0] for s in old.get("statuses", [])]
    frm = old.get("frozen_from")
    if old.get("frozen") and frm in statuses and st in statuses and statuses.index(st) >= statuses.index(frm):
        return None, [("changed-after-" + st, "type")]
    return retype(record, slug, old, new, **kw)


def natural_id(vault_id, type_name, slug):
    """Amendment L3: a record named by `{period}` has a deterministic id from the claim
    `pkf-period:<type>:<period>`, derived as PKF §13 derives ids from external ids (Appendix A C5). Two copies
    that each create today's entry offline create one record, whose concurrent values replication combines
    (append-only sections as a union), instead of two records with one name."""
    import base64, hashlib
    claim = f"pkf-period:{type_name}:{slug}"
    d = hashlib.sha256(b"pkf-external-id/1\x00" + vault_id.encode() + b"\x00" + claim.encode()).digest()
    return "pk_" + base64.b32encode(d).decode().lower().rstrip("=")[:20]
