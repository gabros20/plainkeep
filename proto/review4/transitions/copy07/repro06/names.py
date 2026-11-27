"""D8: names. Unicode slugs, portable path profile, pinned case folding, qualified resolution, alias release."""
import json
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).parent
WINDOWS_DEVICES = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(10)} | {f"lpt{i}" for i in range(10)}
FORBIDDEN = set('<>:"/\\|?*')
MAX_BYTES = 200
ALLOWED_CATS = ("L", "M", "Nd")  # letters, combining marks (needed by Indic/Arabic/Thai/Vietnamese), decimal digits


def validate_slug(s, suffixes=()):
    """Return a list of error codes; empty list = valid."""
    errs = []
    if not s:
        return ["empty"]
    if unicodedata.normalize("NFC", s) != s:
        errs.append("not-nfc")
    if len(s.encode("utf-8")) > MAX_BYTES:
        errs.append("too-long")
    if s[-1] in ". ":
        errs.append("trailing-dot-or-space")
    if any(c in FORBIDDEN for c in s):
        errs.append("forbidden-char")
    if any(unicodedata.category(c) == "Cc" for c in s):
        errs.append("control-char")
    if "--conflict-" in s.casefold():
        errs.append("conflict-marker")
    base, suffix = s, ""
    for suf in suffixes:
        if s.endswith("." + suf):
            base, suffix = s[: -len(suf) - 1], suf
    if base.split(".")[0].casefold() in WINDOWS_DEVICES or base.casefold() in WINDOWS_DEVICES:
        errs.append("windows-device-name")
    # Windows reserves "CON.anything": check the part before the first dot of the whole name too
    if s.split(".")[0].rstrip(" ").casefold() in WINDOWS_DEVICES and "windows-device-name" not in errs:
        errs.append("windows-device-name")
    for c in base:
        if c == "-":
            continue
        if c in FORBIDDEN or unicodedata.category(c) == "Cc":
            continue  # already reported
        cat = unicodedata.category(c)
        if not (cat[0] in "LM" or cat == "Nd"):
            errs.append("disallowed-char")
            break
    return errs


# ---- case folding, pinned -------------------------------------------------------------------------
def build_casefold_table():
    """Everything str.casefold() (Unicode full case folding: CaseFolding.txt statuses C+F) changes, for one Unicode version."""
    table = {}
    for cp in range(0x110000):
        if 0xD800 <= cp < 0xE000:
            continue
        c = chr(cp)
        f = c.casefold()
        if f != c:
            table[c] = f
    return {"unidata_version": unicodedata.unidata_version, "fold": table}


def write_pinned_table(path=HERE / "casefold_pinned.json"):
    t = build_casefold_table()
    Path(path).write_text(json.dumps(t, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return t


def load_pinned_table(path=HERE / "casefold_pinned.json"):
    if not Path(path).exists():
        write_pinned_table(path)
    return json.loads(Path(path).read_text(encoding="utf-8"))


_PINNED = None


def pinned():
    global _PINNED
    if _PINNED is None:
        _PINNED = load_pinned_table()
    return _PINNED


def fold_pinned(s):
    """Fold using the SHIPPED table, never the language runtime's. Canonical caseless matching: NFD, fold, NFD."""
    t = pinned()["fold"]
    d = unicodedata.normalize("NFD", s)
    f = "".join(t.get(c, c) for c in d)
    return unicodedata.normalize("NFC", unicodedata.normalize("NFD", f))


def ukey(s):
    """Uniqueness key. Two names collide iff their keys are equal."""
    return fold_pinned(s)


# ---- resolution -----------------------------------------------------------------------------------
class Rec:
    def __init__(self, path, type_, aliases=()):
        self.path = path  # 'docs/api/index.md' relative, NFC
        self.type = type_
        self.aliases = tuple(aliases)

    @property
    def stem(self):
        return self.path[:-3] if self.path.endswith(".md") else self.path

    @property
    def leaf(self):
        return self.stem.rsplit("/", 1)[-1]


def _target(link):
    t = link.strip()
    if t.startswith("[[") and t.endswith("]]"):
        t = t[2:-2]
    t = re.split(r"[#|]", t, 1)[0].strip()
    if t.endswith(".md"):
        t = t[:-3]
    return t


def resolve(link, records, qualified_types=()):
    """Return {'status': 'resolved'|'ambiguous'|'alias'|'missing', 'candidates': [...paths], 'warnings': [...]}.
    Never guesses: more than one candidate is 'ambiguous'."""
    t = ukey(_target(link))
    if "/" in t:
        segs = t.split("/")
        cands = []
        for r in records:
            rs = ukey(r.stem).split("/")
            if len(rs) >= len(segs) and rs[-len(segs):] == segs:
                cands.append(r)
    else:
        cands = [r for r in records if ukey(r.leaf) == t]
    warn = []
    if len(cands) > 1:
        return {"status": "ambiguous", "candidates": sorted(r.path for r in cands), "warnings": warn}
    if len(cands) == 1:
        c = cands[0]
        if c.type in qualified_types and "/" not in t:
            warn.append("unqualified-link-to-qualified-type")
        return {"status": "resolved", "candidates": [c.path], "warnings": warn}
    al = [r for r in records if any(ukey(a) == t for a in r.aliases)]
    if len(al) == 1:
        return {"status": "alias", "candidates": [al[0].path], "warnings": ["stale-link"]}
    if len(al) > 1:
        return {"status": "ambiguous", "candidates": sorted(r.path for r in al), "warnings": []}
    return {"status": "missing", "candidates": [], "warnings": []}


def check_uniqueness(records, qualified_types=()):
    """Vault-wide: non-qualified types need globally unique keys (names + aliases); qualified types only per folder."""
    errs = []
    seen = {}
    for r in records:
        if r.type in qualified_types:
            continue
        for n in (r.leaf, *r.aliases):
            k = ukey(n)
            if k in seen and seen[k] != r.path:
                errs.append(("collision", n, seen[k], r.path))
            seen[k] = r.path
    perfolder = {}
    for r in records:
        if r.type not in qualified_types:
            continue
        folder = r.path.rsplit("/", 1)[0] if "/" in r.path else ""
        k = (folder, ukey(r.leaf))
        if k in perfolder and perfolder[k] != r.path:
            errs.append(("collision-in-folder", r.leaf, perfolder[k], r.path))
        perfolder[k] = r.path
    return errs


def release_alias(record, alias, links, records, qualified_types=()):
    """links: iterable of (source_path, link_text). Release succeeds only if no link resolves THROUGH this alias.
    A link that resolves to a real record by its own name never uses the alias."""
    users = []
    for src, text in links:
        r = resolve(text, records, qualified_types)
        if r["status"] == "alias" and record.path in r["candidates"] and ukey(_target(text)) == ukey(alias):
            users.append(src)
    if users:
        return {"released": False, "used_by": sorted(users)}
    record.aliases = tuple(a for a in record.aliases if ukey(a) != ukey(alias))
    return {"released": True, "used_by": []}
