# COPY of proto/rust/diff/gen_cases.py; only the import was changed to the copied codec07.py
#!/usr/bin/env python3
"""Differential corpus for the PKF codec: random records over the full grammar plus mutated/invalid
inputs, each paired with what the reference codec (proto/kernel/codec.py) says about it.

    python3 gen_cases.py OUT.jsonl [--valid N] [--mutated N] [--rows N] [--seed S]

Each line: {"kind": "doc"|"row", "in": <hex of input bytes>, "slug": ..., "py": {...}}
  py = {"ok": true, "canonical": <hex>, "hash":..., "rev":..., "row": ..., "idem": bool}
     | {"ok": false, "err": <kind code>}
Error kinds use the same codes as pkf_codec::ErrorKind::code().
"""
import hashlib
import json
import random
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import codec07 as codec  # noqa: E402  (copied 0.7 codec)

PREFIXES = [
    ("no header", "no-header"), ("header not closed", "header-not-closed"),
    ("nested or stray line", "nested-or-stray"), ("null list item", "null-list-item"),
    ("bad key line", "bad-key-line"), ("duplicate key", "duplicate-key"), ("unclosed list", "unclosed-list"),
    ("bad double-quoted string", "bad-double-quoted"), ("text after string", "text-after-string"),
    ("bad single-quoted string", "bad-single-quoted"), ("not a flat scalar", "not-flat-scalar"),
    ("nested structure in a list", "nested-in-list"), ("unterminated string in a list", "unterminated-in-list"),
    ("empty list item", "empty-list-item"), ("not a PKF number", "not-a-number"),
    ("unsupported value", "unsupported-value"), ("control character in a header line", "control-char"),
    ("lone surrogate in string", "lone-surrogate"),
]


def kind_of(e):
    if isinstance(e, codec.CodecError):
        m = str(e)
        for p, k in PREFIXES:
            if m.startswith(p):
                return k
        return "other-codec:" + m[:30]
    if isinstance(e, (UnicodeDecodeError, UnicodeEncodeError)):
        return "encoding"
    return "python:" + type(e).__name__


def run_doc(data, slug):
    try:
        h, b = codec.parse(data)
        can = codec.canonical(h, b)
        raw = can.encode("utf-8")
        hs = hashlib.sha256(raw).hexdigest()
        rev = codec.revision(slug, h, b)
        row = codec.to_json(h)
        h2, b2 = codec.parse(raw)
        idem = codec.canonical(h2, b2) == can
        rt = codec.canonical(codec.from_json(row), b) == can
        return {"ok": True, "canonical": raw.hex(), "hash": hs, "rev": rev, "row": row, "idem": idem, "rt": rt}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "err": kind_of(e)}


def run_row(text):
    try:
        h = codec.from_json(text)
        can = codec.canonical(h, "")
        raw = can.encode("utf-8")
        return {"ok": True, "canonical": raw.hex(), "hash": hashlib.sha256(raw).hexdigest(), "row": codec.to_json(h)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "err": "any"}


# ------------------------------------------------------------------ value generators
WORDS = "alpha beta gamma delta note idea graph link tag agent model cache sync local first plan task review".split()
NASTY = ["true", "True", "TRUE", "false", "False", "yes", "No", "on", "OFF", "y", "N", "null", "Null", "NULL", "~",
         "1e3", "1E-3", "0x1F", "0X1f", "0o17", "+5", ".5", "5.", "-.5", ".inf", "-.Inf", "+.INF", ".nan", ".NaN",
         ".NAN", "ınf", ".ınf", ".İnf", "yeſ", "Yeſ", "truſ", "ſ", "no\u0131", "nuLL", "nuſſ", "Ｔrue", "1_000",
         "007", "00", "-0", "-0.0", "0.0", "1.50", "10.000", "-", "?", "- x", "? x", "a: b", "a:b", "a :b", "#x",
         "a #b", "a#b", "'q'", "\"q\"", "[x]", "{x}", "&a", "*a", "!a", "|a", ">a", "%a", "@a", "`a", "a,b", "a\tb",
         " lead", "trail ", "\u00a0nb", "nb\u00a0", "\u3000wide", "\u1680x", "x\u2028", "a\x1fb", "\x1fa", "a\x7fb",
         "2026-11-25", "2026-11-25T08:12", "2026-11-25T08:12:00Z", "2026-11-25T08:12:00.123+01:00",
         "2026-11-25T08:12:00.", "2026-11-25T08:12:", "2026-11-25T08:12Z", "2026-11-25 08:12", "2026-1-5",
         "\u0662\u0660\u0662\u0666-\u0661\u0661-\u0662\u0665", "2026-11-25T\u0660\u0668:12", "2026-11-25x",
         "[[a]]", "[[a|b]]", "[[a#h]]", "[[a]], [[b]]", "[[a]", "[a]]", "http://x.com/a?b=1#c", "C:\\path", "a\\b",
         "100%", "50% off", "$5", "a'b", "it's", "say \"hi\"", "e\u0301t\u0301e\u0301", "\u00e9t\u00e9", "\U0001F9EA",
         "\u202ertl", "\u200bzw", "日本語", "한국어", "ÀÉÎÕÜ", "straße", "İstanbul", "ΑΣ", "ǅ", "\ufb01", "x\u0000y"]
UNI = ["é", "e\u0301", "ñ", "n\u0303", "ß", "ǆ", "日", "語", "\U0001F600", "\U0001F9EA", "Σ", "ς", "İ", "ı", "ſ", "\u212a",
       "\u0660", "\u0966", "\u00a0", "\u3000", "\u2028", "\u1680", "\u180e", "\u200b", "\ufeff", "\U00010400"]


def rword(r):
    kind = r.random()
    if kind < 0.45:
        return r.choice(WORDS)
    if kind < 0.65:
        return r.choice(WORDS) + " " + r.choice(WORDS)
    if kind < 0.8:
        return r.choice(NASTY)
    if kind < 0.92:
        return "".join(r.choice(UNI + list("abc XYZ019-_.:#[]{},'\"\\ ")) for _ in range(r.randint(1, 10)))
    return unicodedata.normalize(r.choice(["NFC", "NFD", "NFKC", "NFKD"]), r.choice(NASTY + UNI) + r.choice(WORDS))


def rnum(r):
    k = r.random()
    if k < 0.3:
        return str(r.randint(-10**3, 10**6))
    if k < 0.5:
        return str(r.randint(10**15, 10**40)) * r.choice([1, 1, 1, 2]) if r.random() < .5 else "-" + str(r.randint(10**15, 10**30))
    if k < 0.8:
        return f"{r.choice(['', '-'])}{r.randint(0, 999)}.{''.join(r.choice('0123456789') for _ in range(r.randint(1, 30)))}"
    if k < 0.9:
        return f"{r.randint(0, 9)}.{r.choice(['0', '00', '500', '10', ''])}"
    return r.choice(["0", "-0", "0.0", "-0.00", "1.000", "100", "10.10", "9007199254740993", "0.1", "1.0000000000000000000001"])


def dq(s, r):
    return json.dumps(s, ensure_ascii=r.random() < 0.3)


def sq(s):
    return "'" + s.replace("'", "''") + "'"


def raw_scalar(r, allow_none=True):
    """A source form for one scalar, possibly with trailing comment."""
    k = r.random()
    if k < 0.12:
        t = rnum(r)
    elif k < 0.2:
        t = r.choice(["true", "false", "True", "FALSE", "TRUE", "False"])
    elif k < 0.25 and allow_none:
        t = r.choice(["", "~", "null", "Null", "NULL"])
    elif k < 0.55:
        t = rword(r)
        if r.random() < 0.5:
            t = dq(t, r)
        elif r.random() < 0.4:
            t = sq(t)
    elif k < 0.7:
        t = dq(rword(r), r)
    elif k < 0.8:
        t = sq(rword(r))
    elif k < 0.9:
        t = r.choice(WORDS) if r.random() < 0.5 else r.choice(["[[a]]", "[[x|y]]", "[[n#^anc]]", '"[[q]]"'])
    else:
        t = r.choice(NASTY)
    if r.random() < 0.06:
        t += r.choice([" # c", " #c", "# c", "\t# c", " # \"q\"", "  # [x]"])
    if r.random() < 0.03:
        t = r.choice([" ", "\t", "\u00a0", "\u3000", "\x1f"]) + t
    return t


KEYS = ["title", "tags", "aliases", "status", "kind", "created", "updated", "source", "rating", "up", "related",
        "price", "n", "k-1", "a_b", "Z9", "_x", "author", "url", "due"]


def raw_list_flow(r):
    n = r.randint(0, 5)
    items = []
    for _ in range(n):
        t = raw_scalar(r, allow_none=r.random() < 0.05)
        items.append(t)
    sep = r.choice([", ", ",", " , ", ",  "])
    pad = r.choice(["", "", " ", "  "])
    s = "[" + pad + sep.join(items) + pad + "]"
    if r.random() < 0.05:
        s = s[:-1] + ","
        s += "]"
    return s


def gen_header_lines(r):
    lines = []
    keys = r.sample(KEYS, r.randint(0, 9))
    if r.random() < 0.9:
        keys = ["type", "id"] + [k for k in keys if k not in ("type", "id")]
    for k in keys:
        form = r.random()
        pre = ""
        if r.random() < 0.03:
            pre = r.choice(["# comment\n", "\n", "   \n", "  # indented comment\n"])
        sp = r.choice([" ", " ", " ", "  ", "", "\t"]) if r.random() < 0.1 else " "
        if form < 0.55:
            v = raw_scalar(r)
            lines.append(pre + f"{k}:{sp}{v}" if v != "" else pre + f"{k}:")
        elif form < 0.75:
            lines.append(pre + f"{k}:{sp}{raw_list_flow(r)}")
        elif form < 0.9:
            lines.append(pre + f"{k}:")
            ind = r.choice(["  ", "  ", "    ", "\t", " "])
            for _ in range(r.randint(0, 4)):
                lines.append(f"{ind}- {raw_scalar(r, allow_none=r.random() < 0.03)}")
        else:
            lines.append(pre + f"{k}:{sp}{r.choice(['[]', '[ ]', '[  ]', '', '[[a]]', '[[a]] # c'])}")
            if r.random() < 0.15:
                lines.append(f"  - {raw_scalar(r)}")
    if lines and r.random() < 0.03:
        lines.append(lines[r.randrange(len(lines))])          # duplicate key line
    return lines


def gen_body(r):
    k = r.random()
    if k < 0.15:
        return ""
    parts = []
    for _ in range(r.randint(1, 6)):
        parts.append(r.choice(["# H", "## Sec", "text " + rword(r), "", "- item", "\ttabbed", "  spaced  ", "---",
                               "> quote", "[[link]] and ^anc", "\u00a0nbsp", "x\ry", "```", "line  "]))
    sep = r.choice(["\n", "\n", "\r\n", "\n\n"])
    body = sep.join(parts)
    pre = r.choice(["", "", "\n", "\n\n", "\r\n", "  \n"])
    post = r.choice(["", "\n", "\n\n\n", "\r\n", "\r\n\r\n", "  \n  "])
    return pre + body + post


def gen_doc(r):
    lines = gen_header_lines(r)
    nl = "\r\n" if r.random() < 0.12 else "\n"
    bom = "\ufeff" if r.random() < 0.06 else ""
    if r.random() < 0.01:
        bom = "\ufeff\ufeff"
    close = "---" if r.random() > 0.01 else r.choice(["--- ", "----", "---x", ""])
    sep_after = r.choice([nl, nl, nl + nl, ""]) if r.random() < 0.3 else nl
    body = gen_body(r)
    if nl == "\r\n":
        body = body.replace("\r\n", "\n").replace("\n", "\r\n")
    head = "---" + nl + "".join(ln.replace("\n", nl) + nl for ln in lines) + close
    return (bom + head + sep_after + body).encode("utf-8")


POOL = ['"', "'", "[", "]", ",", "#", ":", "\\", "\x00", "\r", "\x1f", "\u00a0", " ", "\t", "\n", "---", "- ", "[[", "]]",
        "\\ud800", "\\udc00", "\\ud800\\udc00", "\\u0041", "\\x41", "\\", ": ", " #", "'' ", "é", "\u0301", "\ufeff",
        "\U0001F600", "{", "}", "&", "*", "!", "|", ">", "%", "@", "`", "~", "null", "true", "0", "-", ".", "e", "T", "Z"]


def mutate(data, r):
    b = bytearray(data)
    for _ in range(r.choice([1, 1, 1, 2, 3])):
        k = r.random()
        pos = r.randrange(len(b) + 1) if b else 0
        if k < 0.35:
            b[pos:pos] = r.choice(POOL).encode("utf-8")
        elif k < 0.5 and b:
            del b[pos:pos + r.randint(1, 4)]
        elif k < 0.65 and b:
            b[pos:pos + 1] = r.choice(POOL).encode("utf-8")
        elif k < 0.72:
            b[pos:] = b[pos:][: r.randint(0, 8)]                      # truncate
        elif k < 0.8 and b:
            lines = bytes(b).split(b"\n")
            i = r.randrange(len(lines))
            lines.insert(r.randrange(len(lines)), lines[i])
            b = bytearray(b"\n".join(lines))
        elif k < 0.88 and b:
            b[pos % len(b)] = r.randrange(256)                          # may break UTF-8
        elif k < 0.93 and b:
            b[pos:pos] = bytes([r.choice([0xC0, 0xC1, 0xED, 0xF5, 0xFF, 0x80, 0xE2])])
        else:
            lines = bytes(b).split(b"\n")
            if len(lines) > 2:
                i, j = r.randrange(len(lines)), r.randrange(len(lines))
                lines[i], lines[j] = lines[j], lines[i]
                b = bytearray(b"\n".join(lines))
    return bytes(b)


def gen_slug(r):
    return r.choice(["note", "My Note", "ÉTÉ", "İstanbul", "ΑΣ", "straße", "e\u0301", "日本", "A-B_c", "x" * 3,
                     "ΑΣ ΑΣ", "ǅ"])


def rjson_value(r, depth=0):
    k = r.random()
    if k < 0.25:
        return json.dumps(rword(r), ensure_ascii=r.random() < 0.5)
    if k < 0.55:
        n = rnum(r)
        if r.random() < 0.3:
            n = r.choice([n, f"{r.randint(1, 99)}e{r.randint(-30, 30)}", f"{r.randint(1, 9)}.{r.randint(0, 99)}E{r.choice('+-')}{r.randint(0, 25)}",
                          "0e5", "-0e-3", "1E2", "0.5e1", "12.50e-1", "-1.0E+2"])
        return n
    if k < 0.65:
        return r.choice(["true", "false", "null"])
    if k < 0.72 and depth == 0:
        return "{" + '"a":1' + "}"                                    # nested map: must be rejected
    if k < 0.9 and depth == 0:
        return "[" + ",".join(rjson_value(r, 1) for _ in range(r.randint(0, 4))) + "]"
    return str(r.randint(0, 99))


def gen_row(r):
    n = r.randint(0, 8)
    ks = r.sample(KEYS + ["Created At", "x y", "é", "k\"q"], n)
    return "{" + ",".join(json.dumps(k, ensure_ascii=r.random() < 0.5) + ":" + rjson_value(r) for k in ks) + "}"


def main():
    a = sys.argv[1:]
    out = Path(a[0])
    opt = {"--valid": 60000, "--mutated": 60000, "--rows": 20000, "--seed": 1}
    for i in range(1, len(a), 2):
        opt[a[i]] = int(a[i + 1])
    r = random.Random(opt["--seed"])
    stats = {"doc-ok": 0, "doc-err": 0, "row-ok": 0, "row-err": 0}
    with out.open("w", encoding="utf-8") as f:
        def emit(kind, data, slug=""):
            res = run_doc(data, slug) if kind == "doc" else run_row(data.decode())
            stats[f"{kind}-{'ok' if res['ok'] else 'err'}"] += 1
            f.write(json.dumps({"kind": kind, "in": data.hex(), "slug": slug, "py": res}) + "\n")
        base = []
        for i in range(opt["--valid"]):
            d = gen_doc(r)
            base.append(d)
            emit("doc", d, gen_slug(r))
        accepted = [d for d in base if run_doc(d, "x")["ok"]]
        for i in range(opt["--mutated"]):
            src = r.choice(accepted if accepted and r.random() < 0.85 else base)
            emit("doc", mutate(src, r), gen_slug(r))
        for i in range(opt["--rows"]):
            emit("row", gen_row(r).encode("utf-8"))
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
