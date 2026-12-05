"""Property fixtures: one file per case. SCALARS are `v: <text>` headers; HEADERS are whole files (bytes as
text). WRITES are writer cases built from the parsed cases (props11.write) and checked in Obsidian."""
import random
from decimal import Decimal

SCALARS = [
    "yes", "no", "on", "off", "y", "n", "Yes", "NO", "true", "True", "TRUE", "tRUE", "false", "False", "FALSE",
    "~", "null", "Null", "NULL", "nUll", "", "1e3", "1E3", "1e+3", "1e-7", "0x1F", "0X1F", "0o17", "0O17", "017", "0b101",
    "1_000", ".5", "-.5", "+.5", "5.", "-0", "0", "-0.0", "0.0", "00", "12.50", "1.10", "+1", "+12.5", "-12",
    "9007199254740992", "9007199254740993", "12345678901234567890", "123456789012345", "1234567890123456",
    "1.0000000000000001", "0.1", "0.30000000000000004", "1e400", "-1e400", "1e-400", ".inf", "-.inf", "+.inf", ".Inf",
    ".nan", ".NaN", "2026-11-29", "2026-11-29T10:00:00Z", "2026-11-29 10:00", "2026-11-29T10:00:00+01:00",
    "10:30", "1:20:30", "190:20:30", "'[[link]]'", '"[[link]]"', "[[link]]", "[[a]], [[b]]", "[[a|b]]", '"[[a|b]]"',
    "[a, b]", '[a, "b c", 1, true, null]', "[]", "[ ]", "[a, [b]]", "[a, {b: 1}]", "{a: 1}", "{}",
    '""', "''", '"a\\tb\\u00e9\\n"', "'it''s'", '"say \\"hi\\""', "'a\\nb'", '"\\U0001F389"', '"\\x41"',
    "a # comment", "a#b", "a #b", "#notag", '"#tag"', "a:b", "https://example.com/x?y=1#z", "a: b",
    "&anc value", "*alias", "!!str 123", "!!int 3", "!custom x", "@x", "`x`", "%x", "=", "<<", "? x", "- x", "-x",
    ":x", "?x", ",x", "a, b", "'0012'", "0012", "Ünïcödé", "名前", "🎉", "a  b", "trailing  ", "\ttabbed",
    "x\ty", "|", ">", '"unclosed', "[a, b", "'unclosed", "a]", "a}", "{a",
]

H = []


def hdr(name, text):
    H.append((name, text))


hdr("block-list-indented", "---\nv:\n  - a\n  - b\n---\n\nBody.\n")
hdr("block-list-flush", "---\nv:\n- a\n- b\n---\n\nBody.\n")
hdr("block-list-mixed-types", "---\nv:\n  - 1\n  - true\n  - \n  - \"[[x]]\"\n  - 2026-11-29\n---\n\nBody.\n")
hdr("block-list-nested", "---\nv:\n  - a\n  - - b\n    - c\n---\n\nBody.\n")
hdr("block-list-of-maps", "---\nv:\n  - a: 1\n    b: 2\n---\n\nBody.\n")
hdr("block-list-comment", "---\nv:\n  # first\n  - a\n  - b # tail\n---\n\nBody.\n")
hdr("literal", "---\nv: |\n  line one\n  line two\n---\n\nBody.\n")
hdr("literal-strip", "---\nv: |-\n  line one\n  line two\n---\n\nBody.\n")
hdr("literal-keep", "---\nv: |+\n  line one\n\n---\n\nBody.\n")
hdr("folded", "---\nv: >\n  a\n  b\n\n  c\n---\n\nBody.\n")
hdr("folded-more-indented", "---\nv: >\n  a\n    b\n  c\n---\n\nBody.\n")
hdr("plain-multiline", "---\nv: first\n  second\n---\n\nBody.\n")
hdr("dq-multiline", "---\nv: \"first\n  second\"\n---\n\nBody.\n")
hdr("comments", "---\n# top comment\nv: a # trailing\n# between\nw: b\n---\n\nBody.\n")
hdr("key-spaces", "---\ndate created: 2026-11-29\nmy key: x\n---\n\nBody.\n")
hdr("key-quoted", "---\n\"quoted key\": 1\n'single key': 2\n\"a: b\": 3\n---\n\nBody.\n")
hdr("key-numeric", "---\n1: one\ntrue: t\nnull: n\n---\n\nBody.\n")
hdr("key-unicode", "---\nnév: Tamás\n名前: 値\n---\n\nBody.\n")
hdr("nested-map", "---\nv:\n  a: 1\n  b: [x]\nw: 2\n---\n\nBody.\n")
hdr("anchor-alias", "---\nbase: &b hello\ncopy: *b\n---\n\nBody.\n")
hdr("anchor-map", "---\nbase: &m\n  a: 1\ncopy: *m\n---\n\nBody.\n")
hdr("tag-str", "---\nv: !!str 123\nw: !!int \"7\"\n---\n\nBody.\n")
hdr("duplicate-key", "---\nv: 1\nv: 2\nw: 3\n---\n\nBody.\n")
hdr("duplicate-key-case", "---\nTitle: a\ntitle: b\n---\n\nBody.\n")
hdr("bom", "\ufeff---\nv: 1\n---\n\nBody.\n")
hdr("crlf", "---\r\nv: 1\r\nw: [a, b]\r\n---\r\n\r\nBody.\r\n")
hdr("lone-cr", "---\rv: 1\r---\r\rBody.\r")
hdr("tab-after-colon", "---\nv:\tx\n---\n\nBody.\n")
hdr("tab-indent", "---\nv:\n\t- a\n---\n\nBody.\n")
hdr("tab-in-value", "---\nv: a\tb\n---\n\nBody.\n")
hdr("empty-header", "---\n---\n\nBody.\n")
hdr("blank-header", "---\n\n---\n\nBody.\n")
hdr("only-comment", "---\n# nothing\n---\n\nBody.\n")
hdr("no-close", "---\nv: 1\n\nBody.\n")
hdr("close-at-eof", "---\nv: 1\n---")
hdr("close-trailing-space", "---\nv: 1\n--- \nw: 2\n---\n\nBody.\n")
hdr("open-trailing-space", "--- \nv: 1\n---\n\nBody.\n")
hdr("dots-end", "---\nv: 1\n...\n---\n\nBody.\n")
hdr("doc-marker-inside", "---\nv: 1\n---\nw: 2\n---\n\nBody.\n")
hdr("leading-blank-line", "\n---\nv: 1\n---\n\nBody.\n")
hdr("list-top-level", "---\n- a\n- b\n---\n\nBody.\n")
hdr("scalar-top-level", "---\njust text\n---\n\nBody.\n")
hdr("directive", "---\n%YAML 1.2\nv: 1\n---\n\nBody.\n")
hdr("long-string", "---\nv: " + "word " * 30 + "end\n---\n\nBody.\n")
hdr("tags-flow", "---\ntags: [alpha, beta/gamma, \"#hash\"]\naliases: [One, \"Two Words\"]\ncssclasses: wide\n---\n\nBody.\n")
hdr("tags-string", "---\ntags: alpha, beta\n---\n\nBody.\n")
hdr("rich", "---\n# a header comment\ntype: note\nid: pk_abcdefghijklmnopqrst\ntitle: \"Meeting: Q4\"\n"
    "tags: [alpha, beta]\nprice: 12.50\ncount: 3\nflag: \"yes\"\nwhen: 2026-11-27\nstamp: 2026-11-27T10:00:00Z\n"
    "big: \"12345678901234567890\"\ncode: \"0012\"\nup: \"[[Parent note]]\"\nrel:\n  - \"[[A]]\"\n  - \"[[B]]\"\n"
    "empty:\nquote: 'single'\nratio: 1.0\nneg: -0\nhexed: 0x1F\nlink md: \"[x](x.md)\"\n---\n\n# Body\n\nText.  \n\n\n")
hdr("body-whitespace", "---\nv: 1\n---\n\n\n\nBody with blank lines around.\n\n\n\n")
hdr("body-none", "---\nv: 1\n---\n")
hdr("body-crlf-mixed", "---\nv: 1\n---\r\nline one\r\nline two\n")

# each scalar case also carries the value under a key of its own (k000...), so the Properties type Obsidian
# infers for that key (vault-wide, per key name) is the type of this one value
CASES = [("s%03d" % i, ("---\nv: %s\nk%03d: %s\n---\n\nBody.\n" % (t, i, t)) if t else "---\nv:\nk%03d:\n---\n\nBody.\n" % i)
         for i, t in enumerate(SCALARS)] + H

# strings for the quoting probe (stringifyYaml) and the writer
QUOTE_PROBE = ["plain", "two words", "", " lead", "trail ", "yes", "no", "on", "off", "y", "n", "true", "True",
               "null", "~", "Null", "1", "-1", "1.5", "1e3", ".5", "0x1F", "0o17", "1_000", "2026-11-29",
               "2026-11-29T10:00:00Z", "10:30", "[[link]]", "[[a|b]]", "[x](y.md)", "#tag", "a #b", "a#b", "a: b",
               "a:b", "a:", ":a", "-a", "- a", "-", "?a", "? a", "@a", "`a`", "%a", "&a", "*a", "!a", "|a", ">a",
               "'a", '"a', "a'b", 'a"b', "a\nb", "a\tb", "{a}", "[a]", "a,b", "a, b", "=", "<<", "...", "---",
               "Ünïcödé", "名前", "🎉", "\u00a0nbsp", "a\u2028b", ".inf", ".nan", "+1", "007", "1.10",
               "https://x.y/z?q=1#f", "C:\\path", "100%", "a  b", "a\\b", "x" * 120]


def random_strings(n, seed=11):
    rnd = random.Random(seed)
    alpha = list("abcXYZ019 .-_:#[]{},&*!|>'\"%@`?=~<+\t") + ["\u00e9", "\u00a0", "🎉"]
    out = set()
    while len(out) < n:
        k = rnd.randint(1, 8)
        out.add("".join(rnd.choice(alpha) for _ in range(k)))
    return sorted(out)


# writer cases: (base case name, {key: new value}, [deleted keys])
WRITE_VALUES = [
    ("touch", {"touched": Decimal(1)}),
    ("str-quotes", {"v": "a: b # not a comment"}),
    ("str-yes", {"v": "yes"}),
    ("str-num", {"v": "0012"}),
    ("link", {"v": "[[Some Note]]"}),
    ("list", {"v": ["[[A]]", "plain", Decimal("1.5"), True, None]}),
    ("empty-list", {"v": []}),
    ("number", {"v": Decimal("12.50")}),
    ("big", {"v": Decimal("12345678901234567890")}),
    ("bool", {"v": False}),
    ("null", {"v": None}),
    ("date", {"v": "2026-11-29"}),
    ("unicode-key", {"date created": "2026-11-29", "név": "Tamás"}),
    ("multiline", {"v": "line1\nline2"}),
    ("delete-v", {}),
]
