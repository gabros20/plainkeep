"""R27 (the file says what it is) and R26 (arrive, naming) on an in-memory vault: {path: bytes}.

Everything here is a pure function of the vault's bytes. The only inputs that are not bytes are the
`events` of one device's watcher (path -> seconds since its last change, used to wait for a settled file
and to recognise a burst) and `now`/`today`. Nothing reads or writes device state.

Two rule sets live side by side so the tests can show where the staged text fails:
  staged=True   the rules as staged in page 23 (R26, R27), read literally;
  staged=False  the amended rules (F-numbers in RESULTS.txt).
"""
import base64
import hashlib
import os
import re
import secrets
import sys
import unicodedata

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "v09"))
import adopt as A09      # noqa: E402  (globs, precedence, headings: unchanged 0.9 code)
import header_a as H     # noqa: E402  (the 0.9 header codec, unchanged)
import links_a as L09    # noqa: E402

VAULT = "plainkeep/vault.md"
TODAY = "2026-11-28"
SETTLE = 2.0             # seconds a file must be unchanged before an arrival is enrolled (§14 rule 5)
BURST = 3                # more arrivals than this into one folder within BURST_WINDOW = an import
BURST_WINDOW = 5.0
PLACEHOLDER = re.compile(r"^Untitled(?: [0-9]+)?$")       # obsidian profile; the host adds its localised forms
HOST_MARKERS = ("excalidraw-plugin", "kanban-plugin")      # obsidian profile: header keys of plugin-owned files
CONVENTION_FILES = ["README.md", "AGENTS.md", "CLAUDE.md", "GEMINI.md", "CONTRIBUTING.md", "CHANGELOG.md",
                    "LICENSE.md"]                          # F5: init writes these as unmanaged
DEVICE = {"con", "prn", "aux", "nul"} | {f"{p}{i}" for p in ("com", "lpt") for i in "0123456789¹²³"}
APOSTROPHES = "'’ʼ"


# ------------------------------------------------------------------ reading bytes
def parse(data):
    """0.9 codec; a file with no header reads as an empty header plus the whole text (D31)."""
    p = H.parse(data)
    if p["ok"] or p["code"] != "no-header":
        return p
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return {"ok": False, "code": "encoding", "line": -1}
    return {"ok": True, "header": [], "body": text.lstrip("﻿"), "headerless": True}


def hstr(p, key):
    """A header key's string value, or None."""
    if not p.get("ok"):
        return None
    v = dict((k, v) for k, v in p["header"]).get(key)
    return v[1] if v and v[0] == "s" and v[1].strip() else None


def hlist(p, key):
    if not p.get("ok"):
        return []
    v = dict((k, v) for k, v in p["header"]).get(key)
    if not v:
        return []
    if v[0] == "list":
        return [x[1] for x in v[1] if x[0] == "s"]
    return [v[1]] if v[0] == "s" else []


def has_key(p, key):
    return p.get("ok") and any(k == key for k, _ in p["header"])


def folder(p):
    return p.rsplit("/", 1)[0] if "/" in p else ""


def stem(p):
    n = p.rsplit("/", 1)[-1]
    return n[:-3] if n.endswith(".md") else n


def is_scratch(name):
    return name.endswith("~.md") or ".md.sb-" in name or name.endswith(".swp") or name.endswith(".tmp")


# ------------------------------------------------------------------ the vault as bytes
class Snap:
    """What the bytes say. staged=True reads R27 literally: a record needs a `type` that NAMES A CONTRACT."""

    def __init__(self, files, staged=False):
        self.files = files
        self.staged = staged
        m = parse(files.get(VAULT, b"---\ntype: vault\n---\n"))
        self.vault_id = hstr(m, "id") or "pk_vault"
        self.adopted = hlist(m, "adopted")
        self.unmanaged = hlist(m, "unmanaged")
        self.inbox = hstr(m, "inbox") or "notes"
        self.contracts = {}
        for p, data in files.items():
            if p.startswith("types/") and p.endswith(".md") and p.count("/") == 1:
                c = parse(data)
                if hstr(c, "type") == "type" and hstr(c, "name") and hstr(c, "collection"):
                    self.contracts[hstr(c, "name")] = {
                        "name": hstr(c, "name"), "collection": hstr(c, "collection"),
                        "path": hstr(c, "path") or "{slug}", "names": hstr(c, "names") or "vault",
                        "status": hstr(c, "status") or "draft", "suffixes": hlist(c, "suffixes"), "file": p}
        # a collection folder is claimed only by an ACTIVE contract (F3: activation is a byte in the contract)
        self.collections = {c["collection"]: c for c in self.contracts.values() if c["status"] == "active"}
        self.host = host_config(files)
        self.entries = {}
        for p in sorted(files):
            e = self._entry(p)
            if e:
                self.entries[p] = e

    def location(self, p):
        comps = p.split("/")
        if p == "Home.md" or comps[0] in ("types", "attachments"):
            return "reserved"
        if len(comps) > 1 and comps[0] in self.collections:
            return "collection"
        manifest = {"collections": {}, "adopted": self.adopted, "unmanaged": self.unmanaged}
        kind, _ = A09.classify(p, manifest)            # 0.9 globs and precedence, unchanged
        if kind in ("adopted", "unmanaged"):
            return kind
        return "root" if len(comps) == 1 else "folder"

    def _entry(self, p):
        comps = p.split("/")
        if any(c.startswith(".") for c in comps) or comps[0] == "plainkeep" or is_scratch(comps[-1]):
            return None
        loc = self.location(p)
        if not p.endswith(".md"):
            return {"path": p, "kind": "asset", "loc": loc}
        if loc == "unmanaged":
            return {"path": p, "kind": "unmanaged", "loc": loc}
        pr = parse(self.files[p])
        t, i = hstr(pr, "type"), hstr(pr, "id")
        rec = bool(pr.get("ok") and t and i)
        if rec and self.staged and t not in self.contracts and t not in ("type", "vault", "hub"):
            rec = False                                  # R27 as staged: the type must name a contract
        return {"path": p, "kind": "record" if rec else "candidate", "loc": loc, "type": t, "id": i if rec else None,
                "raw_id": i, "parsed": pr}

    # ---- views
    def records(self):
        return [e for e in self.entries.values() if e["kind"] == "record"]

    def contract_for_path(self, p):
        top = p.split("/", 1)[0]
        return self.collections.get(top) if "/" in p else None

    def scope_of(self, e):
        if e["loc"] == "adopted":
            return folder(e["path"])
        if e["path"].startswith("types/"):
            return "types"                                # R32: types/ is folder-scoped
        c = self.contract_for_path(e["path"]) if e["loc"] == "collection" else None
        if c and c["names"] == "folder":
            return folder(e["path"])
        return ""

    def inventory(self):
        """Entries in the 0.9 resolver's shape (Appendix A L3)."""
        inv = []
        for e in self.entries.values():
            if e["kind"] == "asset":
                inv.append({"path": e["path"], "kind": "asset", "id": None, "scope": self.scope_of(e)})
            elif e["kind"] == "unmanaged":
                inv.append({"path": e["path"], "kind": "unmanaged", "id": None})
            elif e["kind"] == "record":
                inv.append({"path": e["path"], "kind": "record", "id": e["id"], "scope": self.scope_of(e),
                            "aliases": hlist(e["parsed"], "aliases"), "headings": A09._headings(e["parsed"]),
                            "blocks": []})
            elif e["loc"] == "adopted":                  # an adopted file not yet a record: a pending name
                inv.append({"path": e["path"], "kind": "unenrolled", "id": None, "scope": self.scope_of(e),
                            "aliases": [], "headings": A09._headings(e["parsed"]), "blocks": []})
            else:
                inv.append({"path": e["path"], "kind": "unmanaged", "id": None})
        return inv

    def ids(self):
        return {e["id"] for e in self.records()}

    def computed_path(self, e):
        c = self.collections.get(next((c["collection"] for c in self.contracts.values() if c["name"] == e["type"]), None))
        if not c:
            return None
        st = stem(e["path"])
        sfx = suffix_of(e["path"], self)
        base = st[: -len(sfx) - 1] if sfx else st
        slug = (base if valid_slug(base) else fold_slug(base)) + ("." + sfx if sfx else "")
        return c["collection"] + "/" + expand(c["path"], slug, hstr(e["parsed"], "created")) + ".md"


def host_config(files):
    """The obsidian profile reads the host's own settings, which are bytes in the vault (.obsidian/app.json)."""
    import json
    raw = files.get(".obsidian/app.json")
    cfg = json.loads(raw) if raw else {}
    return {"location": cfg.get("newFileLocation", "root"), "folder": cfg.get("newFileFolderPath", "")}


def expand(template, slug, created):
    y = (created or TODAY)[:4]
    return template.replace("{created:yyyy}", y).replace("{created:mm}", (created or TODAY)[5:7]).replace("{slug}", slug)


# ------------------------------------------------------------------ membership and review (R27)
def diagnose(files, staged=False):
    """-> sorted list of (code, path, detail). Pure function of the bytes."""
    s = Snap(files, staged)
    out = []
    for g in duplicates(s):
        out.append(("duplicate-id", g["id"], {"paths": g["paths"], "keeper": g["keeper"], "why": g["why"]}))
    for e in s.records():
        if e["type"] not in s.contracts and e["type"] not in ("type", "vault", "hub"):
            out.append(("type-absent", e["path"], e["type"]))
        cp = s.computed_path(e)
        if cp and cp != e["path"] and e["loc"] != "adopted" and e["path"] != "Home.md":
            out.append(("misplaced", e["path"], cp))
    for e in s.entries.values():
        if e["kind"] == "candidate" and e["loc"] == "collection" and e["raw_id"] and not e["type"]:
            out.append(("needs-type", e["path"], e["raw_id"]))
    return sorted(out, key=lambda x: (x[0], x[1]))


def duplicates(s):
    """Two files with one id. The proposed keeper is chosen from BYTES (F2), so every device proposes the
    same one: the file at its computed path, then the earliest `created`, then the smallest path."""
    by = {}
    for e in s.records():
        by.setdefault(e["id"], []).append(e)
    out = []
    for rid, es in sorted(by.items()):
        if len(es) < 2:
            continue

        def rank(e):
            return (0 if s.computed_path(e) == e["path"] else 1, hstr(e["parsed"], "created") or "9999", e["path"])
        es = sorted(es, key=rank)
        why = "computed-path" if rank(es[0])[0] < rank(es[1])[0] else (
            "earliest-created" if rank(es[0])[1] < rank(es[1])[1] else "smallest-path")
        out.append({"id": rid, "paths": sorted(e["path"] for e in es), "keeper": es[0]["path"], "why": why})
    return out


def resolve_duplicate(files, rid, confirm):
    """The review's default action, applied only on confirmation: every file but the keeper gets a new id."""
    if not confirm:
        return {}
    s = Snap(files)
    g = next(g for g in duplicates(s) if g["id"] == rid)
    writes, taken = {}, s.ids()
    for p in g["paths"]:
        if p != g["keeper"]:
            nid = derived_id(s.vault_id, "reid", p, files[p], taken)
            taken.add(nid)
            writes[p] = set_keys(files[p], [("id", nid)], replace=True)
    return writes


# ------------------------------------------------------------------ ids
def derived_id(vault_id, purpose, path, data, taken):
    """F4: an id minted on arrival is derived from what every device sees (vault id, path, bytes), so two
    engines that enroll the same arrival write the same bytes. The smallest n that makes it free is used."""
    n = 0
    while True:
        h = hashlib.sha256(b"\0".join([b"pkf-" + purpose.encode() + b"/1", vault_id.encode(), path.encode(),
                                       data, str(n).encode()])).digest()
        rid = "pk_" + base64.b32encode(h).decode().lower()[:20]
        if rid not in taken:
            return rid
        n += 1


def random_id():
    return "pk_" + base64.b32encode(secrets.token_bytes(15)).decode().lower()[:20]


# ------------------------------------------------------------------ naming (R26)
def valid_slug(s):
    """PKF 0.9 §9.1, without the dotted suffix."""
    if not s or len(s.encode()) > 200 or unicodedata.normalize("NFC", s) != s:
        return False
    if s.lower() in DEVICE or s.startswith("-") or s.endswith("-") or "--" in s:
        return False
    if unicodedata.category(s[0])[0] not in "LN" or unicodedata.category(s[0]) not in ("Lu", "Ll", "Lt", "Lm", "Lo", "Nd"):
        return False
    for i, c in enumerate(s):
        cat = unicodedata.category(c)
        if cat[0] == "L" or cat in ("Mn", "Mc", "Nd") or c in "-·・":
            continue
        if c in "‌‍" and 0 < i < len(s) - 1 and unicodedata.category(s[i - 1])[0] in "LM" \
                and unicodedata.category(s[i + 1])[0] in "LM":
            continue
        return False
    return True


def fold_slug(title, limit=60):
    """F6: the fold that 'folded to the slug grammar' needs. NFC, lowercase, apostrophes dropped, every run
    of other non-slug characters one hyphen, cut at a hyphen at or before `limit` characters."""
    s = unicodedata.normalize("NFC", title).lower()
    s = "".join(c for c in s if c not in APOSTROPHES)
    out = []
    for i, c in enumerate(s):
        cat = unicodedata.category(c)
        ok = cat[0] == "L" or cat in ("Mn", "Mc", "Nd") or c in "·・"
        if c in "‌‍" and 0 < i < len(s) - 1:
            ok = unicodedata.category(s[i - 1])[0] in "LM" and unicodedata.category(s[i + 1])[0] in "LM"
        out.append(c if ok else "-")
    s = re.sub("-+", "-", "".join(out)).strip("-")
    while s and unicodedata.category(s[0]) in ("Mn", "Mc"):
        s = s[1:].lstrip("-")
    if len(s) > limit:
        cut = s.rfind("-", 0, limit + 1)
        s = s[:cut] if cut >= limit // 3 else s[:limit]
        s = s.rstrip("-")
    while len(s.encode()) > 200:
        s = s[:-1].rstrip("-")
    s = unicodedata.normalize("NFC", s)
    return s or "untitled"


def first_heading(body):
    for ln in body.replace("\r\n", "\n").split("\n"):
        if ln.startswith("# ") and ln[2:].strip():
            return ln[2:].strip().rstrip("#").strip()
    return None


def first_line(body):
    for ln in body.replace("\r\n", "\n").split("\n"):
        t = re.sub(r"^\s*(?:#+|[-*+]|>|\d+\.)\s+", "", ln).strip()
        if t:
            return t
    return None


def title_of(path, pr, staged=False, base=None, plugin=False):
    """-> (title, source). Staged: first `# ` heading, else the first line. Amended (F7): `title`, then
    the first `# ` heading, then the FILE NAME unless it is an editor placeholder, then the first line."""
    body = pr.get("body") or ""
    st = base or stem(path)
    if staged:
        h = first_heading(body)
        return (h, "heading") if h else (first_line(body), "first-line")
    if hstr(pr, "title"):
        return hstr(pr, "title"), "title"
    if plugin:                                          # F8: a plugin owns the body; the name is the title
        return st, "file-name"
    h = first_heading(body)
    if h:
        return h, "heading"
    if not PLACEHOLDER.match(st):
        return st, "file-name"
    return first_line(body), "first-line"


HOST_SUFFIXES = {"excalidraw"}                             # obsidian profile: suffixes plugins write


def suffix_of(path, s=None):
    """A dotted suffix only when a contract or the host lists it: `Meeting 10.15.md` has none."""
    st = stem(path)
    if "." not in st:
        return None
    sfx = st.rsplit(".", 1)[1]
    known = HOST_SUFFIXES | ({x for c in s.contracts.values() for x in c["suffixes"]} if s else set())
    return sfx if sfx in known else None


# ------------------------------------------------------------------ arrival (R26)
def arrivals(files, events=None, now=0.0, staged=False, today=TODAY):
    """-> {"enroll": [...], "hold": [(path, reason)], "writes": {path: bytes or None}}.

    An ARRIVAL is a Markdown file that is not a record and has no `id`, found where new notes appear:
    directly in an active collection folder (or a folder its path template makes), or at the root /
    the host's new-note folder (-> the inbox collection). Because a contract is activated only when its
    folder holds nothing but its own records (F3), every id-less file in an active collection folder
    arrived after activation: "new" is read from the bytes, not from a device's memory. Events only make
    the engine wait (unsettled, empty) or ask (a burst = an import)."""
    s = Snap(files, staged)
    events = events or {}
    plan = {"enroll": [], "hold": [], "writes": {}}
    reg = registry_keys(s)
    taken_ids = s.ids()
    cand = []
    for e in s.entries.values():
        if e["kind"] != "candidate":
            continue
        p, pr = e["path"], e["parsed"]
        if e["loc"] in ("reserved", "unmanaged"):
            continue
        if e["loc"] == "adopted":
            plan["hold"].append((p, "adopted-batch"))
            continue
        if not pr.get("ok"):
            plan["hold"].append((p, "unparseable"))
            continue
        if e["raw_id"]:
            plan["hold"].append((p, "id-taken" if e["raw_id"] in taken_ids else "needs-type"))
            continue
        if not (pr.get("body") or "").strip() and not hstr(pr, "title"):
            plan["hold"].append((p, "empty"))
            continue
        if p in events and now - events[p] < SETTLE:
            plan["hold"].append((p, "settling"))
            continue
        dest = destination(s, e, staged)
        if isinstance(dest, str):
            plan["hold"].append((p, dest))
            continue
        cand.append((e, dest))
    # a burst into one folder is an import: previewed batch enrollment, never automatic
    by_folder = {}
    for e, dest in cand:
        by_folder.setdefault(folder(e["path"]), []).append((e, dest))
    for f, group in by_folder.items():
        times = sorted(events.get(e["path"], -1e9) for e, _ in group)
        burst = len(group) > BURST and (not events or times[-1] - times[0] <= BURST_WINDOW)
        for e, dest in group:
            if burst:
                plan["hold"].append((e["path"], "burst-batch"))
                continue
            step = enroll_step(s, e, dest, reg, taken_ids, staged, today)
            if isinstance(step, str):
                plan["hold"].append((e["path"], step))
                continue
            plan["enroll"].append(step)
            taken_ids.add(step["id"])
            reg.add((step["scope"], H.name_key(stem(step["new_path"]))))
            for k, v in step["writes"].items():
                plan["writes"][k] = v
    plan["hold"].sort()
    return plan


def destination(s, e, staged):
    """-> {"collection", "contract"} or a hold reason."""
    p, pr = e["path"], e["parsed"]
    sfx = suffix_of(p, s)
    marker = any(has_key(pr, k) for k in HOST_MARKERS)
    if not staged and (sfx or marker):                 # F8: plugin-owned files go to the type that lists them
        c = next((c for c in s.collections.values() if sfx and sfx in c["suffixes"]), None)
        return {"collection": c["collection"], "contract": c} if c else "host-file"
    if e["loc"] == "collection":
        c = s.contract_for_path(p)
        rel = p[len(c["collection"]) + 1:]
        if not staged and "/" in rel and not template_folder(c, folder(rel)):
            return "import-subfolder"                   # F9: a subfolder the template never makes
        return {"collection": c["collection"], "contract": c}
    in_host_folder = (s.host["location"] == "folder" and s.host["folder"]
                      and folder(p) == s.host["folder"].strip("/"))
    if e["loc"] == "root" or in_host_folder or staged:
        c = s.collections.get(s.inbox)
        return {"collection": s.inbox, "contract": c} if c else "no-inbox"
    return "stray-new"                                  # F9: a folder the person made: never moved silently


def template_folder(c, rel_folder):
    pat = c["path"].rsplit("/", 1)[0] if "/" in c["path"] else ""
    if not pat:
        return rel_folder == ""
    rx = "^" + re.escape(pat).replace(re.escape("{created:yyyy}"), r"\d{4}").replace(re.escape("{created:mm}"), r"\d{2}") + "$"
    return bool(re.match(rx, rel_folder))


def registry_keys(s):
    """(scope, name key) of every registry entry: records, aliases, adopted pending names, assets."""
    out = set()
    for e in s.inventory():
        if e["kind"] in ("record", "unenrolled", "asset"):
            sc = e.get("scope") or ""
            nm = stem(e["path"]) if e["kind"] != "asset" else e["path"].rsplit("/", 1)[-1]
            out.add((sc, H.name_key(nm)))
            for a in e.get("aliases") or []:
                out.add((sc, H.name_key(a)))
    return out


def free(reg, scope, key):
    """F15: a name the ENGINE chooses never makes an existing bare link ambiguous. A vault-scope name is
    free only when no scope holds its key (every folder-scoped source also sees the vault); a folder-scope
    name only when neither its folder nor the vault holds it."""
    if scope == "":
        return all(k != key for _, k in reg)
    return (scope, key) not in reg and ("", key) not in reg


def enroll_step(s, e, dest, reg, taken_ids, staged, today):
    p, pr, data = e["path"], e["parsed"], s.files[e["path"]]
    c = dest["contract"]
    rtype = e["type"] or c["name"]                      # a declared `type` is the file's own word: kept
    scope = folder(p) if c["names"] == "folder" else ""
    st = stem(p)
    sfx = None if staged else suffix_of(p, s)
    base = st[: -len(sfx) - 1] if sfx else st
    title, tsrc = title_of(p, pr, staged, base, plugin=bool(sfx) or any(has_key(pr, k) for k in HOST_MARKERS))
    if staged:
        keep = valid_slug(base) and not PLACEHOLDER.match(base)   # R26 as staged: `Untitled N` or a non-slug name
    else:
        keep = fold_slug(base) == base and free(reg, scope, H.name_key(st))        # F10, F15
    if keep:
        slug = base
    else:
        if not title:
            return "untitled-empty"
        slug0 = fold_slug(title)
        slug, n = slug0, 1
        full = lambda x: x + ("." + sfx if sfx else "")          # noqa: E731
        taken = (lambda k: (scope, k) in reg) if staged else (lambda k: not free(reg, scope, k))   # noqa: E731
        while taken(H.name_key(full(slug))) or (not staged and slug.lower() in DEVICE) or \
                (not staged and (s.files.get(dest["collection"] + "/" + full(slug) + ".md") is not None)):
            n += 1
            slug = f"{slug0}-{n}"
    name = slug + ("." + sfx if sfx else "")
    created = hstr(pr, "created") or today
    new_path = dest["collection"] + "/" + expand(c["path"], name, created) + ".md"
    if staged and new_path != p and new_path in s.files:
        return "path-taken"                             # the staged rule has no answer: two files, one path
    rid = random_id() if staged else derived_id(s.vault_id, "arrival", p, data, taken_ids)
    keys = [("type", rtype), ("id", rid)]
    if not staged and tsrc == "file-name" and not hstr(pr, "title") and name != st:
        keys.append(("title", title))                   # the name is about to change: keep the person's title
    if "{created" in c["path"] and not hstr(pr, "created"):
        keys.append(("created", created))
    writes = {}
    rewrites = []
    if not staged and name != st:                       # F11: links that reach the former name follow it
        if not PLACEHOLDER.match(base):
            keys.append(("aliases", [st]))
        rewrites = rewrite_links_to(s, st, p, new_path[:-3], scope)
        for src, newdata in rewrites:
            writes[src] = newdata
    newdata = set_keys(data, keys)
    if new_path != p:
        writes[p] = None
    writes[new_path] = newdata if new_path not in writes else writes[new_path]
    return {"path": p, "new_path": new_path, "type": rtype, "id": rid, "title": title, "title_from": tsrc,
            "scope": scope, "writes": writes, "rewrote": [r[0] for r in rewrites]}


WIKI = re.compile(r"(!?)\[\[([^\[\]`\n\r]+)\]\]")


def rewrite_links_to(s, old_stem, old_path, new_np, new_scope):
    """Every wikilink in another file whose bare name is the arrival's former name, rewritten to the new
    name with the former text as its label. Only when the text-level count equals the parsed count (no
    copy of the link inside code), else that file is left and the alias carries it."""
    k = H.name_key(old_stem)
    out = []
    for e in s.entries.values():
        if e["kind"] not in ("record", "candidate") or e["path"] == old_path:
            continue
        pr = e["parsed"]
        if not pr.get("ok"):
            continue
        hits = [t for kind, t in L09.extract(pr["body"]) if kind in ("wikilink", "embed")
                and H.name_key(L09.strip_md(t.split("|")[0].split("#")[0].strip())) == k]
        if not hits:
            continue
        raw = s.files[e["path"]].decode("utf-8")
        same = s.scope_of(e) == new_scope
        new_name = new_np.rsplit("/", 1)[-1] if same else "/".join(new_np.split("/")[-2:])   # R28: path form across scopes

        def sub(m):
            t = m.group(2)
            P = t.split("|")[0].split("#")[0].strip()
            if H.name_key(L09.strip_md(P)) != k:
                return m.group(0)
            rest = t[len(t.split("|")[0]):]
            frag = t.split("|")[0][len(t.split("|")[0].split("#")[0]):]
            label = rest if rest else "|" + P
            return f"{m.group(1)}[[{new_name}{frag}{label}]]"
        if len([m for m in WIKI.finditer(raw) if H.name_key(L09.strip_md(m.group(2).split("|")[0].split("#")[0].strip())) == k]) != len(hits):
            continue
        out.append((e["path"], WIKI.sub(sub, raw).encode("utf-8")))
    return out


# ------------------------------------------------------------------ writing header keys, bytes kept
def set_keys(data, keys, replace=False):
    """Add keys at the top of the header (type, id, title, ... order as given); an existing key is left
    alone unless replace=True. Every other byte is kept; a headerless file gets a header."""
    text = data.decode("utf-8")
    bom = "﻿" if text.startswith("﻿") else ""
    text = text[len(bom):]
    nl = "\r\n" if text.split("\n", 1)[0].endswith("\r") else "\n"
    p = H.parse(data)
    present = {k for k, _ in p["header"]} if p["ok"] else set()

    def line(k, v):
        if isinstance(v, list):
            return f"{k}: " + H.render(["list", [["s", x] for x in v]])
        return f"{k}: " + H.render(["s", v])
    if not p["ok"]:
        return (bom + "---" + nl + "".join(line(k, v) + nl for k, v in keys) + "---" + nl + text).encode()
    first, _, rest = text.partition("\n")
    lines = rest.split("\n")
    add = []
    for k, v in keys:
        if k in present:
            if replace or k == "aliases":
                for i, ln in enumerate(lines):
                    if ln.rstrip("\r") == "---":
                        break
                    if ln.startswith(k + ":"):
                        if k == "aliases":
                            old = hlist(p, "aliases")
                            v = old + [x for x in v if x not in old]
                        lines[i] = line(k, v) + ("\r" if ln.endswith("\r") else "")
            continue
        add.append(line(k, v) + nl)
    return (bom + first + "\n" + "".join(add) + "\n".join(lines)).encode()


def apply(files, writes):
    out = dict(files)
    for p, d in writes.items():
        if d is None:
            out.pop(p, None)
        else:
            out[p] = d
    return out


# ------------------------------------------------------------------ contracts: activation (R27)
def contract_file(name, collection, path="{slug}", status=None, names=None, suffixes=None, cid=None):
    lines = ["---", "type: type", f"id: {cid or 'pk_type_' + name}", f"name: {name}", f"collection: {collection}",
             f"path: \"{path}\""]
    if names:
        lines.append(f"names: {names}")
    if suffixes:
        lines.append("suffixes: [" + ", ".join(suffixes) + "]")
    if status:
        lines.append(f"status: {status}")
    lines += ["---", f"## Meaning\nA {name}.\n## Not this\n- note\n## Template\n"]
    return "\n".join(lines).encode()


def activate(files, name, staged=False):
    """R27: a contract whose collection folder holds files that are not its records is refused activation
    until a previewed batch enrollment takes them over. Activation is written into the contract
    (`status: active`, F3) so every copy agrees on it. -> {"ok", "writes", "occupants", "elsewhere", "preview"}."""
    s = Snap(files, staged)
    c = s.contracts[name]
    col = c["collection"] + "/"
    occupants = sorted(e["path"] for e in s.entries.values()
                       if e["path"].startswith(col) and e["kind"] in ("candidate", "record")
                       and not (e["kind"] == "record" and e["type"] == name))
    # F12: files ANYWHERE whose header already names the type are shown too: activation changes how they validate
    elsewhere = sorted(e["path"] for e in s.entries.values()
                       if not e["path"].startswith(col) and e.get("type") == name)
    if occupants:
        return {"ok": False, "code": "collection-occupied", "occupants": occupants, "elsewhere": elsewhere,
                "preview": batch_preview(files, occupants, name), "writes": {}}
    return {"ok": True, "occupants": [], "elsewhere": elsewhere, "preview": [],
            "writes": {c["file"]: set_keys(files[c["file"]], [("status", "active")], replace=True)}}


def batch_preview(files, paths, type_name):
    """Pure. For each file: the keys it would get, its token (SHA-256 of its bytes), or why it cannot."""
    s = Snap(files)
    out, taken = [], s.ids()
    for p in paths:
        e = s.entries[p]
        tok = hashlib.sha256(files[p]).hexdigest()
        if e["kind"] == "record":
            out.append({"path": p, "token": tok, "blocked": f"a {e['type']} record: retype or move it"})
            continue
        if not e["parsed"].get("ok"):
            out.append({"path": p, "token": tok, "blocked": "unparseable"})
            continue
        rid = e["raw_id"] if e["raw_id"] and e["raw_id"] not in taken else derived_id(s.vault_id, "batch", p, files[p], taken)
        taken.add(rid)
        out.append({"path": p, "token": tok, "keys": [("type", type_name), ("id", rid)], "keeps_name": True})
    return out


def batch_enroll(files, preview):
    """Applies a preview whose tokens still match; a changed file is `stale-preview`. Names are kept:
    an enrolled file that is not a valid slug is reported, never renamed by the batch."""
    writes, stale = {}, []
    for it in preview:
        if "blocked" in it:
            continue
        if hashlib.sha256(files[it["path"]]).hexdigest() != it["token"]:
            stale.append(it["path"])
            continue
        writes[it["path"]] = set_keys(files[it["path"]], it["keys"])
    return writes, stale


# ------------------------------------------------------------------ init (R26 first run, only what arrival needs)
def init_files(staged=False, extra_unmanaged=()):
    um = ([] if staged else list(CONVENTION_FILES)) + list(extra_unmanaged)
    man = ["---", "type: vault", "id: pk_vault_r5", 'format: "0.10"', "epoch: 1", "inbox: notes",
           "adopted: [\"legacy/**\"]", "unmanaged: [" + ", ".join(um) + "]", "---", "A test vault."]
    return {VAULT: "\n".join(man).encode() + b"\n",
            "Home.md": b"---\ntype: hub\nid: pk_home\n---\n# Home\n",
            "types/note.md": contract_file("note", "notes", status="active"),
            "types/source.md": contract_file("source", "sources", "{created:yyyy}/{slug}", status="active")}
