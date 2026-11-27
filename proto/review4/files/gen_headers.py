"""Seeded generator of PKF header documents for the R20 differential (valid, near-valid and mutated).

It aims at the places where two readers of PKF 0.7 §6 disagreed: comments after quoted strings and lists,
bare wikilinks in scalars and lists, Unicode spaces, CRLF and lone CR, header-only files with and without a
final LF, whitespace-only body lines, zero-indented and tab-indented block items, trailing commas, '#'
inside flow lists, YAML 1.1/1.2 scalars, and every error code.
"""
import json
import random

WORDS = "alpha beta gamma note idea link tag agent plan task review x".split()
YAMLY = ["yes", "No", "on", "OFF", "y", "N", "1e3", "1E-3", "0x1F", "0o17", "0b101", "1_000", "017", "1:20",
         "+5", ".5", "5.", "-.5", ".inf", "-.Inf", ".nan", "=", "<<", "1.2.3", ".", "~", "null", "Null", "NULL",
         "true", "True", "TRUE", "false", "FALSE", "tRue", "2026-11-25", "2026-11-25T08:12", "2026-11-25T08:12:00Z",
         "2026-11-25T08:12:00.5+01:00", "2026-11-25 08:12", "2026-1-5", "2nd", "3d-print", "-0", "-0.0", "0.0",
         "1.50", "10.000", "00", "-", "?", ":", "- x", "? x", ": x", "a: b", "a:b", "a:", "x #c", "x#c", "#x",
         "100%", "a,b", "a, b", "it's", 'say "hi"', "[[a]]", "[[a|b]]", "[[a#h]]", "[[a, b]]", "[[a]], [[b]]",
         "[[]]", "[[a]", "[a]]", "[[[a]]]", "]x", "}x", ",x", "{x}", "&a", "*a", "!a", "|a", ">a", "%a", "@a", "`a",
         "http://x.com/a?b=1#c", "C:\\p", "a\\b", "\u00a0nb", "nb\u00a0", "\u3000w", "x\u2028y", "x\u0085y",
         "\ufeffz", "a\ufeffb", "\u200bzw", "e\u0301", "\u00e9", "\U0001F9EA", "ΑΣ", "straße", "İ", "ı",
         "\u202ertl", "日本語", "a\tb", "\ta", "a\t"]
UNI = ["é", "e\u0301", "ß", "日", "\U0001F600", "Σ", "ς", "İ", "ı", "ſ", "\u212a", "\u0660", "\u00a0", "\u3000",
       "\u2028", "\u2029", "\u0085", "\u1680", "\u180e", "\u200b", "\ufeff", "\uffff", "\u009f", "\u0080"]
PUNCT = list("abc XYZ019-_.:#[]{},'\"\\|&*!>%@`~?=<+ \t")
KEYS = ["title", "tags", "aliases", "status", "kind", "created", "source", "rating", "up", "related", "price", "n",
        "k-1", "a_b", "Z9", "_x", "author", "url", "due", "type", "id"]
BADKEYS = ["Kéy", "1k", "-k", "k k", "k.k", "", " k", "k ", "K\u00a0"]


def rword(r):
    k = r.random()
    if k < 0.35:
        return r.choice(WORDS)
    if k < 0.5:
        return r.choice(WORDS) + " " + r.choice(WORDS)
    if k < 0.8:
        return r.choice(YAMLY)
    return "".join(r.choice(UNI + PUNCT) for _ in range(r.randint(1, 8)))


def rnum(r):
    k = r.random()
    if k < 0.4:
        return str(r.randint(-1000, 10 ** 6))
    if k < 0.6:
        return str(r.randint(10 ** 15, 10 ** 30))
    if k < 0.9:
        return f"{r.choice(['', '-'])}{r.randint(0, 99)}.{''.join(r.choice('0123456789') for _ in range(r.randint(1, 20)))}"
    return r.choice(["0", "-0", "0.0", "-0.00", "1.000", "9007199254740993", "0.000000000000000000001"])


def dq(s, r):
    if r.random() < 0.2:
        # hand-written escapes, some invalid
        return '"' + r.choice(["\\u00e9", "\\ud83d\\ude00", "\\ud800", "\\udc00", "\\ud800x", "\\x41", "\\/",
                               "\\t", "\\'", "\\u12", "\\U0041", "\\u2028", "a\tb", "\\"]) + s.replace('"', "") + '"'
    return json.dumps(s, ensure_ascii=r.random() < 0.3)


def sq(s):
    return "'" + s.replace("'", "''") + "'"


COMMENTS = [" # c", " #c", "# c", "\t# c", " # \"q\"", "  # [x]", "#", " #", ' # "x" # y']


def scalar(r, flow=False):
    k = r.random()
    if k < 0.12:
        t = rnum(r)
    elif k < 0.18:
        t = r.choice(["true", "false", "True", "FALSE", "~", "null", ""])
    elif k < 0.5:
        t = rword(r)
    elif k < 0.68:
        t = dq(rword(r), r)
    elif k < 0.78:
        t = sq(rword(r))
    elif k < 0.9:
        t = r.choice(["[[a]]", "[[x|y]]", "[[n#^anc]]", '"[[q]]"', "[[a b]]", "[[a #h]]", "[[Smith, John]]",
                      "[[a]]x", "[[a]] x", "[[a]]#c"])
    else:
        t = r.choice(YAMLY)
    if r.random() < 0.08:
        t += r.choice(COMMENTS)
    if r.random() < 0.03:
        t = r.choice([" ", "\t", "\u00a0", "\u3000"]) + t
    return t


def flow_list(r):
    items = [scalar(r, True) for _ in range(r.randint(0, 4))]
    sep = r.choice([", ", ",", " , ", ",\t"])
    pad = r.choice(["", "", " ", "\t"])
    s = "[" + pad + sep.join(items) + pad
    tail = r.random()
    if tail < 0.85:
        s += "]"
    elif tail < 0.9:
        s += ",]"
    elif tail < 0.93:
        s += ""
    elif tail < 0.96:
        s += "] x"
    else:
        s += "]" + r.choice(COMMENTS)
    return s


def header_lines(r):
    lines = []
    keys = r.sample(KEYS, r.randint(0, 8))
    if r.random() < 0.85:
        keys = ["type", "id"] + [k for k in keys if k not in ("type", "id")]
    for k in keys:
        if r.random() < 0.02:
            k = r.choice(BADKEYS)
        if r.random() < 0.05:
            lines.append(r.choice(["# comment", "", "   ", "  # indented", "\t", "---x", "...", "-x", "- stray"]))
        sp = r.choice([" ", " ", " ", "  ", "\t", "", "\u00a0"]) if r.random() < 0.1 else " "
        form = r.random()
        if form < 0.5:
            v = scalar(r)
            lines.append(f"{k}:{sp}{v}" if v != "" else f"{k}:")
        elif form < 0.72:
            lines.append(f"{k}:{sp}{flow_list(r)}")
        elif form < 0.9:
            lines.append(f"{k}:" + (r.choice(COMMENTS) if r.random() < 0.15 else ""))
            ind = r.choice(["  ", "  ", "    ", "\t", " ", ""])
            for _ in range(r.randint(0, 4)):
                if r.random() < 0.08:
                    lines.append(r.choice(["", "  # c", "#c"]))
                it = scalar(r)
                dash = r.choice(["- ", "- ", "-\t", "-", "-  "]) if r.random() < 0.15 else "- "
                lines.append(f"{ind}{dash}{it}")
        else:
            lines.append(f"{k}:{sp}" + r.choice(["[]", "[ ]", "[,]", "[a,,b]", "", "[[a]]", "[[a]] # c", "[a,]"]))
            if r.random() < 0.15:
                lines.append(f"  - {scalar(r)}")
    if lines and r.random() < 0.03:
        lines.append(lines[r.randrange(len(lines))])
    return lines


BODY_PARTS = ["# H", "## Sec", "text", "", "  ", "\t", "- item", "  spaced  ", "---", "x\ry", "```", "line  ",
              "[[link]] ^anc", "\u00a0", "\u3000", "trail\t"]


def body(r):
    if r.random() < 0.15:
        return ""
    parts = [r.choice(BODY_PARTS) for _ in range(r.randint(1, 6))]
    sep = r.choice(["\n", "\n", "\r\n", "\n\n"])
    pre = r.choice(["", "", "\n", "\n\n", "\r\n", "  \n", "\t\n \n"])
    post = r.choice(["", "\n", "\n\n\n", "\r\n", "\r\n\r\n", "  \n  ", " \t", "\n\r", "\r"])
    return pre + sep.join(parts) + post


_SAFE = None


def _safe_yamly():
    """The YAMLY forms that are valid as a key value, so that 'clean' documents are mostly accepted.
    Uses only the grammar's own error list, applied by the A reader; it never decides expected outputs."""
    global _SAFE
    if _SAFE is None:
        import header_a
        _SAFE = [y for y in YAMLY if header_a.parse(("---\nk: " + y + "\n---\n").encode())["ok"]]
    return _SAFE


def clean_lines(r):
    """A header with no deliberate error (most such documents are accepted)."""
    safe = _safe_yamly()
    lines = ["type: " + r.choice(["note", "source", '"note"', "'task'"]), "id: pk_" + str(r.randint(1, 10 ** 6))]
    for k in r.sample(KEYS[:-2], r.randint(0, 7)):
        f = r.random()
        if f < 0.45:
            v = r.choice([rnum(r), r.choice(WORDS), r.choice(safe), json.dumps(rword(r), ensure_ascii=r.random() < .3),
                          sq(rword(r)), "[[a b|c]]", "", "~"])
            lines.append(f"{k}: {v}".rstrip(" ") + (r.choice(COMMENTS[:4]) if r.random() < 0.1 else ""))
        elif f < 0.75:
            items = [r.choice([r.choice(WORDS), rnum(r), json.dumps(rword(r)), sq(rword(r)), "[[x]]", "true"])
                     for _ in range(r.randint(0, 4))]
            lines.append(f"{k}: [" + ", ".join(items) + ("," if items and r.random() < 0.05 else "") + "]"
                         + (" # c" if r.random() < 0.1 else ""))
        else:
            lines.append(f"{k}:")
            ind = r.choice(["  ", "  ", "    ", "", "\t"])
            for _ in range(r.randint(0, 3)):
                lines.append(ind + "- " + r.choice([r.choice(WORDS), rnum(r), json.dumps(rword(r)), "[[y|z]]",
                                                    "a, b", r.choice(safe)]))
    return lines


def document(r):
    nl = "\r\n" if r.random() < 0.12 else "\n"
    ls = clean_lines(r) if r.random() < 0.6 else header_lines(r)
    bom = "\ufeff" if r.random() < 0.05 else ""
    if r.random() < 0.01:
        bom = "\ufeff\ufeff"
    open_ = "---" if r.random() > 0.01 else r.choice(["--- ", "----", ""])
    close = "---" if r.random() > 0.01 else r.choice(["--- ", "----", "---\r", ""])
    b = body(r)
    end = r.random()
    head = bom + open_ + nl + "".join(x + (nl if r.random() > 0.01 else "\r\n") for x in ls) + close
    if end < 0.08:
        return (head).encode("utf-8")                     # header-only, no final LF
    if nl == "\r\n":
        b = b.replace("\r\n", "\n").replace("\n", "\r\n")
    return (head + nl + b).encode("utf-8")


POOL = ['"', "'", "[", "]", ",", "#", ":", "\\", "\x00", "\r", "\x1f", "\u00a0", " ", "\t", "\n", "---", "- ", "[[",
        "]]", "\\ud800", "\\u0041", "\\x41", " #", "'' ", "é", "\ufeff", "{", "}", "&", "`", "~", "null", "0", "-",
        ".", "e", "T", "Z", "\u2028", "\u0085"]


def mutate(data, r):
    b = bytearray(data)
    for _ in range(r.choice([1, 1, 2, 3])):
        k = r.random()
        pos = r.randrange(len(b) + 1) if b else 0
        if k < 0.4:
            b[pos:pos] = r.choice(POOL).encode("utf-8")
        elif k < 0.55 and b:
            del b[pos:pos + r.randint(1, 4)]
        elif k < 0.7 and b:
            b[pos:pos + 1] = r.choice(POOL).encode("utf-8")
        elif k < 0.75:
            del b[pos:]
        elif k < 0.85 and b:
            ls = bytes(b).split(b"\n")
            i = r.randrange(len(ls))
            ls.insert(r.randrange(len(ls)), ls[i])
            b = bytearray(b"\n".join(ls))
        elif k < 0.92 and b:
            b[pos % len(b)] = r.randrange(256)
        else:
            b[pos:pos] = bytes([r.choice([0xC0, 0xED, 0xF5, 0xFF, 0x80])])
    return bytes(b)


def corpus(seed, n_valid, n_mut):
    r = random.Random(seed)
    base = []
    for _ in range(n_valid):
        d = document(r)
        base.append(d)
        yield d
    for _ in range(n_mut):
        yield mutate(r.choice(base), r)
    # (the mutated half draws its sources from every generated document, accepted or not)
