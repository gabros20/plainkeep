"""PKF 0.11 R40: the portable-name check and the collision key. Python 3 stdlib only.

check_component(name, is_note)  -> list of reasons (empty = portable)
check_path(relpath)            -> list of (component index or None, reason, severity)
collision_key(name)            -> NFC(casefold(NFD(name)))   (see KEY NOTE below)
collisions(paths)              -> list of (folder, key, [names]) for files AND folders that share a key

Diagnostics: `name-unportable` (reason), `name-long` (a warning), `name-collision`.

KEY NOTE. R40 says "NFC + full Unicode case fold (pinned table)". str.casefold() is Unicode full case folding
(CaseFolding.txt status C + F, no T). Folding can leave a string that is not NFC (U+0130 folds to i + U+0307;
U+1E9E folds to "ss"; U+0345 folds to U+03B9 and changes canonical order), so the key is Unicode's canonical
caseless match (D145) kept in NFC: NFC(fold(NFD(x))). `unicode_report()` and the tests measure the variants.
"""
import sys
import unicodedata

FORBIDDEN = set('<>:"/\\|?*')
LINK_BREAKERS = set("#^[]|")           # Obsidian: in note names only
DEVICE = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(10)} | {f"LPT{i}" for i in range(10)} | \
         {"COM¹", "COM²", "COM³", "LPT¹", "LPT²", "LPT³"}
COMPONENT_BYTES = 255
PATH_BYTES = 1023
WARN_UTF16 = 200


def utf16_units(s):
    return len(s.encode("utf-16-le")) // 2


def device_stem(name):
    """The part Windows compares with device names: before the first dot, trailing spaces ignored
    (Win32 path normalisation strips them, so `CON .md` is CON)."""
    return name.split(".", 1)[0].rstrip(" ")


def check_component(name, is_note=False):
    reasons = []
    if name == "":
        return ["empty"]
    if name in (".", ".."):
        return ["dot-name"]
    bad = sorted({ch for ch in name if ch in FORBIDDEN})
    if bad:
        reasons.append("forbidden-char " + "".join(bad))
    ctl = sorted({f"U+{ord(ch):04X}" for ch in name if ord(ch) < 0x20 or ord(ch) == 0x7F})
    if ctl:
        reasons.append("control-char " + ",".join(ctl))
    if is_note:
        lb = sorted({ch for ch in name if ch in LINK_BREAKERS})
        if lb:
            reasons.append("link-breaker " + "".join(lb))
    if device_stem(name).upper() in DEVICE:
        reasons.append("windows-device-name")
    if name.startswith("."):
        reasons.append("leading-dot")
    if name.endswith((".", " ")):
        reasons.append("trailing-dot-or-space")
    if len(name.encode("utf-8")) > COMPONENT_BYTES:
        reasons.append(f"component-over-{COMPONENT_BYTES}-bytes ({len(name.encode('utf-8'))})")
    if unicodedata.normalize("NFC", name) != name:
        reasons.append("not-nfc")
    return reasons


def check_path(rel):
    """rel: vault-relative path with '/' separators. Note names (the last component of a .md) also get the
    link-breaker check."""
    out = []
    parts = rel.split("/")
    for n, comp in enumerate(parts):
        is_note = n == len(parts) - 1 and comp.lower().endswith(".md")
        for r in check_component(comp, is_note):
            out.append((n, r, "name-unportable"))
    b = len(rel.encode("utf-8"))
    if b > PATH_BYTES:
        out.append((None, f"path-over-{PATH_BYTES}-bytes ({b})", "name-unportable"))
    u = utf16_units(rel)
    if u > WARN_UTF16:
        out.append((None, f"path-over-{WARN_UTF16}-utf16 ({u})", "name-long"))
    return out


KEY_VARIANTS = {
    "as-written": lambda s: unicodedata.normalize("NFC", s).casefold(),                       # fold(NFC(x))
    "nfc-fold-nfc": lambda s: unicodedata.normalize("NFC", unicodedata.normalize("NFC", s).casefold()),
    "d145": lambda s: unicodedata.normalize("NFC", unicodedata.normalize("NFD", s).casefold()),  # NFC(fold(NFD(x)))
}


def collision_key(name, variant="d145"):
    """Default: NFC(fold(NFD(x))), i.e. Unicode D145 canonical caseless matching, kept in NFC. The literal R40
    reading fold(NFC(x)) splits canonically equivalent names (see RESULTS)."""
    return KEY_VARIANTS[variant](name)


def collisions(paths, variant="d145"):
    """paths: vault-relative file paths ('/'). Folders are entries of their parent too, so `Projects/` and
    `projects/` collide even when the files inside them differ."""
    entries = {}
    for p in paths:
        parts = p.split("/")
        for n in range(len(parts)):
            folder = "/".join(parts[:n])
            entries.setdefault(folder, set()).add(parts[n] + ("/" if n < len(parts) - 1 else ""))
    out = []
    for folder in sorted(entries):
        byk = {}
        for e in sorted(entries[folder]):
            byk.setdefault((e.endswith("/"), collision_key(e.rstrip("/"), variant)), []).append(e)
        # a file and a folder with one key collide too (a case-insensitive FS cannot hold both)
        merged = {}
        for (isdir, k), names in byk.items():
            merged.setdefault(k, []).extend(names)
        for k, names in sorted(merged.items()):
            if len(names) > 1:
                out.append((folder, k, sorted(names)))
    return out


def unicode_report():
    """Measured on the running Python: where the final NFC changes the key, and which code points have a full
    fold different from their simple fold (what APFS/NTFS-style simple folding would not merge)."""
    final_nfc_matters, full_not_simple = [], []
    for cp in range(0x110000):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        ch = chr(cp)
        a = unicodedata.normalize("NFC", ch).casefold()
        if unicodedata.normalize("NFC", a) != a:
            final_nfc_matters.append(cp)
        if len(ch.casefold()) > 1:
            full_not_simple.append(cp)
    return {"python": sys.version.split()[0], "unicode": unicodedata.unidata_version,
            "final_nfc_changes_key": len(final_nfc_matters),
            "final_nfc_examples": [f"U+{c:04X}" for c in final_nfc_matters[:12]],
            "multi_char_full_folds": len(full_not_simple),
            "multi_char_examples": [f"U+{c:04X}" for c in full_not_simple[:12]]}


def dump_table():
    """One line per code point whose key differs from the code point itself (for cross-version diffs)."""
    out = []
    for cp in range(0x110000):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        ch = chr(cp)
        k = collision_key(ch)
        if k != ch:
            out.append(f"{cp:06X} {' '.join(f'{ord(x):04X}' for x in k)}")
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "dump":
        sys.stdout.write("\n".join(dump_table()) + "\n")
    elif len(sys.argv) > 1 and sys.argv[1] == "report":
        import json
        print(json.dumps(unicode_report()))
    else:
        for p in sys.argv[1:]:
            print(p, check_path(p))
