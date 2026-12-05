"""R20 adoption, globs, discovery and the observe-only index (GRAMMAR.md A1-A3, L3, L7).

- glob matching and adopted/unmanaged precedence (A1, A2);
- discovery of a real folder without following symlinks or crossing volumes (L7);
- the enrollment state machine: discovered -> previewed -> enrolled, one explicit act assigns the id (A3);
- observe(): rebuild the index from the files and compare it with the previous one. It NEVER writes a
  vault file; it classifies what it sees (moved, id-lost, unparseable, out-of-scope, absent, duplicate-id)
  and attaches a repair preview where one exists. This is the "safe to edit anywhere" side of R20.
"""
import base64
import hashlib
import json
import os
import secrets
import stat

import header_a as H
import links_a as L

RESERVED_ROOT = {"types", "attachments", "plainkeep", "Home.md"}


# ------------------------------------------------------------------ globs (A1, A2)
class GlobError(ValueError):
    pass


def check_glob(p):
    if not p or p.startswith("/") or "[" in p or "{" in p:
        raise GlobError(p)
    comps = p.rstrip("/").split("/")
    if any(c in ("", ".", "..") for c in comps):
        raise GlobError(p)
    return comps


def _match_comp(pat, name):
    """`*` any run, `?` one character; compared on name keys."""
    p, s = H.name_key(pat.replace("*", "\x00").replace("?", "\x01")), H.name_key(name)
    memo = {}

    def go(i, j):
        if (i, j) in memo:
            return memo[(i, j)]
        if i == len(p):
            r = j == len(s)
        elif p[i] == "\x00":
            r = go(i + 1, j) or (j < len(s) and go(i, j + 1))
        elif p[i] == "\x01":
            r = j < len(s) and go(i + 1, j + 1)
        else:
            r = j < len(s) and p[i] == s[j] and go(i + 1, j + 1)
        memo[(i, j)] = r
        return r
    return go(0, 0)


def glob_match(pattern, path):
    """True when the pattern matches the path or one of its ancestor folders."""
    pc = check_glob(pattern)
    sc = path.split("/")

    def go(i, j):
        if i == len(pc):
            return True                 # matched a prefix: a folder the pattern names covers its subtree
        if pc[i] == "**":
            return any(go(i + 1, k) for k in range(j, len(sc) + 1))
        return j < len(sc) and _match_comp(pc[i], sc[j]) and go(i + 1, j + 1)
    return go(0, 0)


def literal_prefix(pattern):
    n = 0
    for c in check_glob(pattern):
        if "*" in c or "?" in c:
            break
        n += 1
    return n


def classify(path, manifest):
    """-> (kind, diagnostics). kind: managed | adopted | unmanaged | stray | reserved."""
    comps = path.split("/")
    if comps[0] in RESERVED_ROOT or any(c.startswith(".") for c in comps):
        return "reserved", []
    diags = []
    for coll in manifest.get("collections", {}):
        if path.startswith(coll + "/"):
            hits = [g for g in manifest.get("adopted", []) + manifest.get("unmanaged", []) if glob_match(g, path)]
            if hits:
                diags.append("glob-ignored-reserved")
            return "managed", diags
    best = None
    for kind in ("adopted", "unmanaged"):
        for g in manifest.get(kind, []):
            try:
                if not glob_match(g, path):
                    continue
            except GlobError:
                diags.append("bad-glob")
                continue
            score = (literal_prefix(g), 1 if kind == "unmanaged" else 0)
            if best is None or score > best[0]:
                if best is not None and best[1] != kind:
                    diags.append("glob-overlap")
                best = (score, kind)
            elif best[1] != kind:
                diags.append("glob-overlap")
    if best is None:
        return "stray", diags
    return best[1], sorted(set(diags))


# ------------------------------------------------------------------ discovery (L7)
def discover(root, manifest):
    """Walk the vault without following links. -> list of (relpath, kind, info) and diagnostics."""
    root_dev = os.lstat(root).st_dev
    out, diags = [], []

    def walk(rel):
        full = os.path.join(root, rel) if rel else root
        for ent in sorted(os.scandir(full), key=lambda e: e.name):
            name = ent.name
            if name.startswith("."):
                continue
            rp = f"{rel}/{name}" if rel else name
            st = os.lstat(ent.path)
            if stat.S_ISLNK(st.st_mode):
                out.append((rp, "symlink", None))
                diags.append(("symlink-ignored", rp))
                continue
            if st.st_dev != root_dev:
                out.append((rp, "other-volume", None))
                diags.append(("other-volume", rp))
                continue
            if stat.S_ISDIR(st.st_mode):
                if rp == "plainkeep":
                    continue
                walk(rp)
            elif stat.S_ISREG(st.st_mode):
                out.append((rp, "file", st))
    walk("")
    return out, diags


# ------------------------------------------------------------------ the vault: enrollment and observation
def parse_md(data, headerless_ok):
    """D31: adopted Markdown may have no header at all; it then reads as an empty header and the whole
    text as body. A file whose first line is `---` must parse (no guessing)."""
    p = H.parse(data)
    if p["ok"] or not headerless_ok or p["code"] != "no-header":
        return p
    text = data.decode("utf-8", "strict") if isinstance(data, bytes) else data
    if text.startswith("\ufeff"):
        text = text[1:]
    return {"ok": True, "header": [], "body": text, "headerless": True}


def new_id():
    return "pk_" + base64.b32encode(secrets.token_bytes(15)).decode().lower()[:20]


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Vault:
    """Engine state lives in .plainkeep/engine/state.json (device-local). Vault files are written ONLY by
    enroll() and apply_repair(), each an explicit act."""

    def __init__(self, root, manifest):
        self.root = root
        self.manifest = manifest
        self.state_path = os.path.join(root, ".plainkeep", "engine", "state.json")
        if os.path.exists(self.state_path):
            self.state = json.load(open(self.state_path, encoding="utf-8"))
        else:
            self.state = {"bound": {}, "previews": {}, "index": {}}      # bound: id -> {path, kind}
        self.writes = []                                                # every vault-file write, for tests

    def _save(self):
        os.makedirs(os.path.dirname(self.state_path), exist_ok=True)
        with open(self.state_path, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, sort_keys=True)

    def read(self, rel):
        with open(os.path.join(self.root, rel), "rb") as f:
            return f.read()

    def _write(self, rel, data):
        self.writes.append(rel)
        with open(os.path.join(self.root, rel), "wb") as f:
            f.write(data)

    # ---- adoption
    def preview(self, rel):
        """Pure: no vault byte, no mtime, no index change. Records only the preview token."""
        data = self.read(rel)
        kind, diags = classify(rel, self.manifest)
        if kind != "adopted":
            return {"path": rel, "state": kind, "diagnostics": diags + ["not-adoptable"]}
        token = sha(data)
        bound = self._bound_id_for(rel)
        if bound:
            return {"path": rel, "state": "enrolled", "id": bound, "diagnostics": diags}
        p = H.parse(data)
        if not p["ok"] and p["code"] == "no-header":
            p = {"ok": False, "code": "no-header"}
        res = {"path": rel, "state": "previewed", "token": token, "diagnostics": list(diags)}
        if not p["ok"]:
            if data.startswith(b"---") or data.startswith(b"\xef\xbb\xbf---"):
                res["diagnostics"].append("unparseable:" + p["code"])
                res["state"] = "discovered"
                res.pop("token")
                return res
            res["proposed_id"] = "(minted at enrollment)"
            res["patch"] = "prepend header with id"
        else:
            existing = dict(p["header"]).get("id")
            if existing and existing[0] == "s":
                if existing[1] in self.state["bound"]:
                    res["diagnostics"].append("id-taken")
                    res["patch"] = "replace id (needs new_id=true)"
                else:
                    res["proposed_id"] = existing[1]
                    res["patch"] = "none: the existing id is kept"
            else:
                res["patch"] = "insert id line"
        self.state["previews"][rel] = token
        self._save()
        return res

    def enroll(self, rel, token, new_id_ok=False):
        data = self.read(rel)
        if self.state["previews"].get(rel) != token or sha(data) != token:
            return {"ok": False, "error": "stale-preview"}
        if self._bound_id_for(rel):
            return {"ok": False, "error": "already-enrolled"}
        p = H.parse(data)
        nl = b"\r\n" if data.split(b"\n", 1)[0].endswith(b"\r") else b"\n"
        if p["ok"]:
            existing = dict(p["header"]).get("id")
            if existing and existing[0] == "s" and existing[1] not in self.state["bound"]:
                rid, newdata = existing[1], data
            elif existing and not new_id_ok:
                return {"ok": False, "error": "id-taken"}
            else:
                rid = new_id()
                newdata = _set_id(data, rid, nl)
        elif data.startswith(b"---") or data.startswith(b"\xef\xbb\xbf---"):
            return {"ok": False, "error": "unparseable:" + p["code"]}
        else:
            rid = new_id()
            newdata = b"---" + nl + b"id: " + rid.encode() + nl + b"---" + nl + data
        if newdata != data:
            self._write(rel, newdata)
        self.state["bound"][rid] = {"path": rel, "kind": "adopted"}
        self.state["previews"].pop(rel, None)
        self._save()
        return {"ok": True, "id": rid, "written": newdata != data}

    def _bound_id_for(self, rel):
        for rid, b in self.state["bound"].items():
            if b["path"] == rel:
                return rid
        return None

    # ---- observation
    def observe(self):
        """Rebuild the index from disk. Never writes a vault file. -> {inventory, records, diagnostics}."""
        files, ddiags = discover(self.root, self.manifest)
        diags = [list(d) for d in ddiags]
        inv, seen_ids = [], {}
        parsed = {}
        for rel, k, st in files:
            if k != "file":
                inv.append({"path": rel, "kind": k, "id": None})
                continue
            kind, cd = classify(rel, self.manifest)
            for d in cd:
                diags.append([d, rel])
            if kind == "reserved":
                continue
            if not rel.endswith(".md"):
                coll = next((c for c in self.manifest.get("collections", {}) if rel.startswith(c + "/")), None)
                folder_scoped = coll and self.manifest["collections"][coll] == "folder"
                inv.append({"path": rel, "kind": "asset", "id": None,
                            "scope": L.folder(rel) if folder_scoped else ""})
                continue
            if kind in ("unmanaged", "stray"):
                if kind == "stray":
                    diags.append(["stray-markdown", rel])
                inv.append({"path": rel, "kind": "unmanaged", "id": None})
                continue
            data = self.read(rel)
            try:
                p = parse_md(data, kind == "adopted")
            except UnicodeDecodeError:
                p = {"ok": False, "code": "encoding", "line": -1}
            parsed[rel] = p
            hid = None
            if p["ok"]:
                v = dict(p["header"]).get("id")
                hid = v[1] if v and v[0] == "s" else None
            if kind == "managed":
                coll = next(c for c in self.manifest["collections"] if rel.startswith(c + "/"))
                scope = L.folder(rel) if self.manifest["collections"][coll] == "folder" else ""
            else:
                scope = L.folder(rel)
            bound = self._bound_id_for(rel)
            entry = {"path": rel, "scope": scope, "aliases": [], "headings": _headings(p), "blocks": []}
            if kind == "adopted" and not bound and not (hid and hid in self.state["bound"]):
                entry.update(kind="unenrolled", id=None)
                inv.append(entry)
                continue
            if not p["ok"]:
                rid = bound
                diags.append(["unparseable", rel, p["code"]] + ([rid] if rid else []))
                entry.update(kind="record", id=rid)
                inv.append(entry)
                if rid:
                    seen_ids.setdefault(rid, []).append(rel)
                continue
            if hid is None:
                if bound:
                    diags.append(["id-lost", rel, bound, "repair: re-insert id: " + bound])
                    entry.update(kind="record", id=bound)
                    seen_ids.setdefault(bound, []).append(rel)
                else:
                    diags.append(["missing-id", rel, "repair: explicit enroll/assign"])
                    entry.update(kind="record", id=None)
                inv.append(entry)
                continue
            if bound and hid != bound:
                diags.append(["id-changed", rel, bound, hid, "kept: " + bound])
                entry.update(kind="record", id=bound)
                seen_ids.setdefault(bound, []).append(rel)
                inv.append(entry)
                continue
            entry.update(kind="record", id=hid)
            seen_ids.setdefault(hid, []).append(rel)
            inv.append(entry)
            for k, v in p["header"]:                     # a relation written as a Markdown link is no relation
                for x in (v[1] if v[0] == "list" else [v]):
                    if x[0] == "s" and x[1].startswith("[") and x[1].endswith(")") and "](" in x[1]:
                        diags.append(["header-markdown-link", rel, k])
        # ids: duplicates, moves, absences. Nothing is minted or reassigned here.
        records = {}
        for rid, paths in seen_ids.items():
            if len(paths) > 1:
                diags.append(["duplicate-id", rid, sorted(paths), "kept on: " + self._keeper(rid, paths)])
            records[rid] = self._keeper(rid, paths)
        for rid, b in self.state["bound"].items():
            if rid not in records:
                diags.append(["absent", rid, b["path"], "review item: confirm delete or restore"])
            elif records[rid] != b["path"]:
                kind, _ = classify(records[rid], self.manifest)
                if b.get("kind") == "adopted" and kind != "adopted":
                    diags.append(["out-of-scope", rid, records[rid]])
                diags.append(["moved", rid, b["path"], records[rid]])
        for rid, path in records.items():                  # bind managed records the index has not seen
            if rid not in self.state["bound"]:
                kind, _ = classify(path, self.manifest)
                self.state["bound"][rid] = {"path": path, "kind": "managed" if kind == "managed" else "adopted"}
            else:
                self.state["bound"][rid]["path"] = path
        self._save()
        return {"inventory": inv, "records": records, "diagnostics": diags}

    def _keeper(self, rid, paths):
        b = self.state["bound"].get(rid)
        if b and b["path"] in paths:
            return b["path"]
        return sorted(paths)[0]

    def links(self, inv):
        out = {}
        for e in inv:
            if e["kind"] in ("record", "unenrolled") and e["path"].endswith(".md"):
                p = parse_md(self.read(e["path"]), classify(e["path"], self.manifest)[0] == "adopted")
                if p["ok"]:
                    out[e["path"]] = L.occurrences(e["path"], p["header"], p["body"], inv)
        return out


def _headings(p):
    if not p.get("ok"):
        return []
    hs = []
    fence = None
    for ln in p["body"].replace("\r\n", "\n").split("\n"):
        s = ln.lstrip(" ")
        if len(ln) - len(s) > 3:
            continue
        if s.startswith(("```", "~~~")):
            fence = None if fence and s.startswith(fence) else (fence or s[:3])
            continue
        if fence:
            continue
        n = len(s) - len(s.lstrip("#"))
        if 1 <= n <= 6 and (len(s) == n or s[n] in " \t"):
            hs.append([n, s[n:].strip(" \t").rstrip("#").strip(" \t")])
    return hs


def _set_id(data, rid, nl):
    """Insert `id: <rid>` as the first header line, or replace an existing id line; every other byte kept."""
    bom = b"\xef\xbb\xbf" if data.startswith(b"\xef\xbb\xbf") else b""
    rest = data[len(bom):]
    first, sep, tail = rest.partition(b"\n")
    lines = tail.split(b"\n")
    for i, ln in enumerate(lines):
        if ln.rstrip(b"\r") == b"---":
            break
        if ln.startswith(b"id:"):
            lines[i] = b"id: " + rid.encode() + (b"\r" if ln.endswith(b"\r") else b"")
            return bom + first + sep + b"\n".join(lines)
    return bom + first + sep + b"id: " + rid.encode() + nl + tail


# ------------------------------------------------------------------ stable path fields (D29)
def check_path_template(contract):
    """-> list of errors. `{p}` is allowed only for slug, created:yyyy|mm|date, kind (with kind_fixed),
    and properties listed in the contract's `stable` key."""
    errs = []
    t = contract.get("path", "{slug}")
    stable = set(contract.get("stable", []))
    i = 0
    while True:
        a = t.find("{", i)
        if a < 0:
            break
        b = t.find("}", a)
        if b < 0:
            errs.append("unclosed-placeholder")
            break
        ph = t[a + 1:b]
        if ph == "slug" or ph in ("created:yyyy", "created:mm", "created:date"):
            pass
        elif ph == "kind":
            if not contract.get("kind_fixed"):
                errs.append("kind-not-fixed")
        elif ph not in stable:
            errs.append("unstable-path-field:" + ph)
        i = b + 1
    return errs
