"""R5/R6/R10 names: slug grammar, platform component rules, name keys, scope keys, path expansion.

Pure functions. No database. The engine (store.py) and the tests use these.

Name key  = NFC( full case folding( NFD(s) ) ), folding from the SHIPPED table pinned to Unicode 15.0
            (casefold_pinned.json, copied from proto/review2/rules), never from the runtime.
Scope key = '' for vault-scoped names, else the folder path with every component name-keyed.
"""
import json
import unicodedata
from pathlib import Path

HERE = Path(__file__).parent
PIN_VERSION = "15.0.0"

WINDOWS_DEVICES_06 = ({"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)}
                      | {f"lpt{i}" for i in range(1, 10)})
# amended: Microsoft's current naming page also lists COM0, LPT0 and the superscript-digit forms
WINDOWS_DEVICES = WINDOWS_DEVICES_06 | {"com0", "lpt0", "com¹", "com²", "com³",
                                        "lpt¹", "lpt²", "lpt³"}
FORBIDDEN = set('<>:"/\\|?*')
SLUG_MAX_BYTES = 200
COMPONENT_MAX_BYTES = 255          # APFS, ext4 (bytes); NTFS is 255 UTF-16 units
PATH_MAX_BYTES = 1023              # vault-relative; macOS PATH_MAX is 1024 including the root
WINDOWS_PATH_WARN_UNITS = 200      # leaves 60 UTF-16 units of MAX_PATH (260) for the vault root
JOINERS = {"\u200c", "\u200d"}
SEPARATORS = {"\u00b7", "\u30fb"}
SLUG_CATS = {"Lu", "Ll", "Lt", "Lm", "Lo", "Mn", "Mc", "Nd"}

# ------------------------------------------------------------------ pinned folding
_FOLD = None


def _fold_table():
    global _FOLD
    if _FOLD is None:
        d = json.loads((HERE / "casefold_pinned.json").read_text(encoding="utf-8"))
        assert d["unidata_version"] == PIN_VERSION, d["unidata_version"]
        _FOLD = d["fold"]
    return _FOLD


def fold(s):
    t = _fold_table()
    return "".join(t.get(c, c) for c in s)


def name_key(s):
    """Canonical caseless key (Unicode D145 then NFC). Two names collide iff keys are equal."""
    return unicodedata.normalize("NFC", fold(unicodedata.normalize("NFD", s)))


def scope_key_of_folder(folder):
    return "/".join(name_key(c) for c in folder.split("/")) if folder else ""


def obsidian_key(s):
    """ASSUMPTION: Obsidian compares link text to file names with JavaScript toLowerCase(), which for
    these inputs equals Python str.lower() (full lowercase mapping incl. final sigma, no NFC, no ß→ss)."""
    return s.lower()


def runtime_report():
    rt = unicodedata.unidata_version
    differ = 0
    if rt == PIN_VERSION:
        t = _fold_table()
        for cp in range(0x110000):
            if 0xD800 <= cp < 0xE000:
                continue
            c = chr(cp)
            if t.get(c, c) != c.casefold():
                differ += 1
    return {"runtime_unidata": rt, "pin": PIN_VERSION, "runtime_equals_pin": rt == PIN_VERSION,
            "pinned_entries": len(_fold_table()), "casefold_differences_vs_pin": differ}


# ------------------------------------------------------------------ slugs (PKF 0.6 §10.1)
def _windows_device(name, table=None):
    base = name.split(".")[0].rstrip(" ")
    return base.lower() in (table or WINDOWS_DEVICES)


def validate_slug(s, suffixes=(), amended=True):
    """Error codes for a slug; [] = valid. amended=True adds the R6 amendments (joiner placement,
    first character a letter or digit, pinned-version check)."""
    if not s:
        return ["empty"]
    errs = []
    if unicodedata.normalize("NFC", s) != s:
        errs.append("not-nfc")
    if len(s.encode("utf-8")) > SLUG_MAX_BYTES:
        errs.append("too-long")
    if s[-1] in ". ":
        errs.append("trailing-dot-or-space")
    if any(c in FORBIDDEN for c in s):
        errs.append("forbidden-char")
    if any(unicodedata.category(c) == "Cc" for c in s):
        errs.append("control-char")
    if "--conflict-" in s.lower():
        errs.append("conflict-marker")
    base = s
    for suf in suffixes:
        if s.endswith("." + suf) and len(s) > len(suf) + 1:
            base = s[: -len(suf) - 1]
            break
    dev = WINDOWS_DEVICES if amended else WINDOWS_DEVICES_06
    if _windows_device(s, dev) or _windows_device(base, dev):
        errs.append("windows-device-name")
    if base.startswith("-") or base.endswith("-"):
        errs.append("hyphen-at-edge")
    if "--" in base:
        errs.append("double-hyphen")
    for c in base:
        if c == "-" or c in JOINERS or c in SEPARATORS:
            continue
        if c in FORBIDDEN or unicodedata.category(c) == "Cc":
            continue
        if unicodedata.category(c) not in SLUG_CATS:
            errs.append("disallowed-char")
            break
    if amended and base:
        if unicodedata.category(base[0]) not in {"Lu", "Ll", "Lt", "Lm", "Lo", "Nd"}:
            errs.append("bad-first-char")          # a leading mark or joiner attaches to the '/' before it
        for i, c in enumerate(base):
            if c in JOINERS:
                prev = base[i - 1] if i else ""
                nxt = base[i + 1] if i + 1 < len(base) else ""
                if not prev or not nxt or prev in "-" or nxt in "-" or prev in JOINERS or nxt in JOINERS:
                    errs.append("joiner-placement")
                    break
    return sorted(set(errs))


# ------------------------------------------------------------------ path components (R6 point 5)
def utf16_units(s):
    return len(s.encode("utf-16-le")) // 2


def validate_component(c, final=False):
    """Platform rules for ONE expanded path component (folder name, or the final file name with its
    extension). Returns (errors, warnings)."""
    errs, warns = [], []
    if c in ("", ".", ".."):
        return ["empty-or-dot-component"], warns
    if c.startswith("."):
        errs.append("dot-name-reserved")
    if unicodedata.normalize("NFC", c) != c:
        errs.append("not-nfc")
    if any(ch in FORBIDDEN for ch in c):
        errs.append("forbidden-char")
    if any(unicodedata.category(ch) == "Cc" for ch in c):
        errs.append("control-char")
    if c[-1] in ". ":
        errs.append("trailing-dot-or-space")
    if c[0] == " ":
        warns.append("leading-space")
    if _windows_device(c):
        errs.append("windows-device-name")
    if len(c.encode("utf-8")) > COMPONENT_MAX_BYTES:
        errs.append("component-too-long-bytes")
    if utf16_units(c) > 255:
        errs.append("component-too-long-utf16")
    if utf16_units(unicodedata.normalize("NFD", c)) > 255:
        warns.append("hfs-plus-nfd-too-long")      # HFS+ stores NFD, limit 255 UTF-16 units
    return errs, warns


def validate_path(rel_path, adopted=False):
    """Every component of a vault-relative path, plus whole-path limits. Adopted paths are
    reported, never rejected (they already exist and are never moved): errors become warnings."""
    errs, warns = [], []
    parts = rel_path.split("/")
    for i, p in enumerate(parts):
        e, w = validate_component(p, final=(i == len(parts) - 1))
        errs += [f"{x}:{p[:40]}" for x in e]
        warns += [f"{x}:{p[:40]}" for x in w]
    if len(rel_path.encode("utf-8")) > PATH_MAX_BYTES:
        errs.append("path-too-long-bytes")
    if utf16_units(rel_path) > WINDOWS_PATH_WARN_UNITS:
        warns.append("windows-max-path-risk")
    if adopted:
        return [], errs + warns
    return errs, warns


# ------------------------------------------------------------------ path templates (§9.3, R10)
class TemplateError(ValueError):
    pass


def expand(template, header, slug, fixed_kind=False):
    """Fill a path template. Every value that becomes a path component must itself be a valid
    component: a '/' inside a value is refused (it would invent a folder level)."""
    out = []
    i = 0
    while i < len(template):
        if template[i] == "{":
            j = template.index("}", i)
            ph = template[i + 1:j]
            if ph == "slug":
                v = slug
            elif ph == "kind":
                if not fixed_kind:
                    raise TemplateError("kind-not-fixed")      # R10: a status/kind edit never moves a file
                v = header.get("kind")
            elif ph.startswith("created:"):
                fmt = ph.split(":", 1)[1]
                d = str(header.get("created", ""))
                v = {"yyyy": d[:4], "mm": d[5:7], "date": d[:10]}[fmt]
            else:
                v = header.get(ph)
            if v is None or v == "":
                raise TemplateError(f"missing:{ph}")
            v = str(v)
            if "/" in v or "\\" in v:
                raise TemplateError(f"separator-in-value:{ph}")
            out.append(v)
            i = j + 1
        else:
            out.append(template[i])
            i += 1
    return "".join(out)
