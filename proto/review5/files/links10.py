"""R28: resolution never prefers. The 0.9 resolver (v09/links_a.py, unchanged) with ONE step replaced:
the bare name (Appendix A L4 step 5). Everything else, extraction included, is the 0.9 code.

Bare name K: the candidates are every registry entry whose name key is K in a scope the link can see:
the vault scope, and the source's own folder scope when it has one, TOGETHER. One distinct target:
resolved. More: ambiguous. No scope has precedence; `shadows-folder-scoped` is gone. Folder-scoped names
in other scopes are still never reached by a bare link (`needs-path`, with hints).

The Tracker keeps each link's last target and reports `became-ambiguous` / `retargeted` with the old
target and a repair: the shortest path form that reaches the old target alone.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "v09"))
import header_a as H     # noqa: E402
import links_a as L09    # noqa: E402

WS = " \t"


def split(T):
    bar = T.find("|")
    before = T if bar < 0 else T[:bar]
    if bar >= 0 and before.endswith("\\"):
        before = before[:-1]
    h = before.find("#")
    P = (before if h < 0 else before[:h]).strip(WS)
    F = None if h < 0 else before[h + 1:]
    return P, F


def is_bare(T):
    P, _ = split(T)
    return P != "" and not P.startswith("/") and not P.startswith("./") and not P.startswith("../") \
        and "/" not in L09.strip_md(P)


def resolve_wikilink(source, T, inventory, kind="wikilink", ix=None):
    ix = ix or L09.Index(inventory)
    if not is_bare(T):
        return L09.resolve_wikilink(source, T, inventory, kind, ix)
    P, F = split(T)
    K = H.name_key(L09.strip_md(P))
    cands = [n for n in ix.names if n[1] == K]
    src = ix.by_path.get(source)
    S = L09.pkey(src["scope"]) if src and src["kind"] in ("record", "unenrolled") and src.get("scope") else None
    visible = [(t, via) for (_, _, sc, t, via) in cands if sc == "" or (S is not None and sc == S)]
    if visible:
        return L09.finish(kind, T, ix, visible, F)
    ff = sorted({t for (_, _, sc, t, _) in cands if sc != ""})
    if ff:
        return L09.occ(kind, T, "missing", candidates=ff, reason="needs-path")
    return L09.occ(kind, T, "missing", reason="no-such-name")


def occurrences(source, header, body, inventory):
    """L09.occurrences with the R28 wikilink resolver (Markdown links are unchanged)."""
    ix = L09.Index(inventory)
    out = []
    for _, v in header or []:
        for x in (v[1] if v[0] == "list" else [v]):
            if x[0] == "s" and L09.is_wikilink_string(x[1]):
                out.append(resolve_wikilink(source, x[1][2:-2], inventory, "header", ix))
    for kind, text in L09.extract(body):
        if kind in ("wikilink", "embed"):
            out.append(resolve_wikilink(source, text, inventory, kind, ix))
        else:
            r = L09.resolve_markdown(source, text, inventory, kind, ix)
            if r is not None:
                out.append(r)
    return out


# ------------------------------------------------------------------ the forms the engine writes
def path_form(source, target, inventory, ix=None):
    """The shortest path form (>= 2 components) that resolves to `target` alone; else root-anchored."""
    ix = ix or L09.Index(inventory)
    np = L09.strip_md(target)
    comps = np.split("/")
    for k in range(2, len(comps) + 1):
        t = "/".join(comps[-k:])
        r = L09.resolve_wikilink(source, t, inventory, "wikilink", ix)
        if r["status"] == "resolved" and r["target"] == target:
            return t
    return "/" + np


def link_text(source, target, inventory):
    """R28: the bare name when source and target share a scope and the name is unambiguous there; the
    path form for every link that crosses scopes."""
    ix = L09.Index(inventory)
    s, t = ix.by_path.get(source), ix.by_path[target]
    same = (s.get("scope") or "") == (t.get("scope") or "") if s else (t.get("scope") or "") == ""
    bare = t.get("name") or L09.strip_md(target).rsplit("/", 1)[-1]
    if same:
        r = resolve_wikilink(source, bare, inventory, "wikilink", ix)
        if r["status"] == "resolved" and r["target"] == target:
            return bare
    return path_form(source, target, inventory, ix)


# ------------------------------------------------------------------ the engine remembers what each link meant
class Tracker:
    """Index-side memory: (source key, kind, text) -> last resolved target (id, path). Reports are review
    items; the memory never changes a resolution."""

    def __init__(self):
        self.last = {}

    def observe(self, docs, inventory):
        """docs: {source path: (source id or None, header, body)} -> list of reports."""
        ix = L09.Index(inventory)
        reports, seen = [], {}
        for src, (sid, header, body) in sorted(docs.items()):
            skey = sid or "path:" + src
            for o in occurrences(src, header, body, inventory):
                if o["kind"] not in ("wikilink", "embed", "header"):
                    continue
                key = (skey, o["kind"], o["text"])
                if key in seen:
                    continue
                seen[key] = (src, o)
        for key, (src, o) in seen.items():
            prev = self.last.get(key)
            if prev and o["status"] == "ambiguous":
                reports.append({"code": "became-ambiguous", "source": src, "text": o["text"], "old": prev[1],
                                "candidates": o["candidates"], "repair": self._repair(src, prev, inventory, ix)})
            elif prev and o["status"] == "resolved" and (o["id"] or o["target"]) != prev[0]:
                reports.append({"code": "retargeted", "source": src, "text": o["text"], "old": prev[1],
                                "new": o["target"], "repair": self._repair(src, prev, inventory, ix)})
            if o["status"] == "resolved":
                self.last[key] = (o["id"] or o["target"], o["target"])
        return sorted(reports, key=lambda r: (r["source"], r["text"]))

    @staticmethod
    def _repair(src, prev, inventory, ix):
        rid, path = prev
        cur = next((e["path"] for e in inventory if (e.get("id") and e.get("id") == rid) or e["path"] == rid), None)
        if cur is None:
            return None                                  # the old target is gone: nothing to write
        return "[[" + path_form(src, cur, inventory, ix) + "]]"
