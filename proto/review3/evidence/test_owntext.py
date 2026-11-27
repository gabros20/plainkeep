"""R7 own text: vectors on both implementations, >=5,000 random documents across both (0 disagreements),
and, when markdown-it-py happens to be installed, a CommonMark cross-check of heading detection on the
container-free subset. Run: python3 -B test_owntext.py"""
import random
import sys
import unittest

import owntext as A
import owntext_b as B
from owntext_vectors import VECTORS

N_DOCS = 6000
SEED = 20261127
STATS = {}

WORDS = ["alpha", "beta", "Notes", "Method", "Café", "Café", "crème", "rate", "4%", "x", "#", "##",
         "[[link]]", "`code`", "über", "Ünïcödé", "a  b", "tab\there", "^", "^^x", "end#", "\\#", "~", "`"]


def rnd_heading(r, oracle):
    lvl = r.choice([1, 1, 2, 2, 2, 3, 4, 5, 6, 7])
    ind = r.choice(["", "", "", " ", "  ", "   "] + ([] if oracle else ["    ", "\t"]))
    sep = r.choice([" ", " ", " ", "\t", "  ", ""])
    text = " ".join(r.choice(WORDS[:9]) for _ in range(r.randint(0, 2)))
    close = r.choice(["", "", "", " #", " ###", "#", " #  ", "\t##"])
    trail = r.choice(["", "", " ", "\t", "  "])
    return ind + "#" * lvl + sep + text + close + trail


def rnd_text(r, oracle):
    k = r.random()
    if k < 0.12:
        return r.choice(["", " ", "\t", "   "])
    if k < 0.2:
        return "^" + r.choice(["abc", "a1-b", "t0072", "X9"]) + r.choice(["", " ", "\t"])
    w = " ".join(r.choice(WORDS) for _ in range(r.randint(1, 5)))
    if not oracle and r.random() < 0.08:
        w = r.choice(["> ", "- ", "* ", "1. "]) + r.choice(["# ", ""]) + w
    if oracle:
        w = w.lstrip(" \t")
        if w[:1] in "-*+>0123456789<=_|":
            w = "w " + w
    tail = r.choice(["", "", "", "  ", " \t", "\\", " ^abc", " ^t0072", " ^a1-b", "^nope", " ^bad id"])
    return w + tail


def rnd_fence(r, oracle):
    ch = r.choice(["`", "~"])
    n = r.choice([3, 3, 4, 5])
    ind = r.choice(["", "", " ", "   "] + ([] if oracle else ["    "]))
    info = r.choice(["", "python", " js", "a`b" if ch == "`" else "a~b", "x `y`"])
    lines = [ind + ch * n + info]
    for _ in range(r.randint(0, 5)):
        lines.append(r.choice(["# inside", "## also inside", "", "   ", "code ^abc", "^def",
                               ch * (n - 1), ("~" if ch == "`" else "`") * (n + 1), "text  "]))
    k = r.random()
    if k < 0.75:
        lines.append(r.choice(["", " ", "  "]) + ch * r.choice([n, n + 1]) + r.choice(["", " ", "\t"]))
    elif k < 0.85:
        lines.append(ch * n + " trailing")  # not a closer
    return lines


def rnd_doc(r, oracle=False):
    lines = []
    for _ in range(r.randint(0, 30)):
        k = r.random()
        if k < 0.28:
            lines.append(rnd_heading(r, oracle))
        elif k < 0.4:
            lines.extend(rnd_fence(r, oracle))
        else:
            lines.append(rnd_text(r, oracle))
    if not oracle and r.random() < 0.05:
        lines.insert(r.randint(0, len(lines)), r.choice(["=====", "-----"]))
    eol = r.choice(["\n", "\n", "\r\n", "\r", "mixed"])
    if eol == "mixed":
        return "".join(ln + r.choice(["\n", "\r\n", "\r"]) for ln in lines)
    return eol.join(lines) + r.choice(["", eol])


def frags_for(summary, r):
    names = [t for _, t, _ in summary["headings"] if t]
    out = list(dict.fromkeys(names))
    for _ in range(3):
        if len(names) >= 2:
            out.append(r.choice(names) + "#" + r.choice(names))
    out += ["missing heading", "^abc", "^t0072", "^a1-b", "^X9", "^def"]
    return out


class Vectors(unittest.TestCase):
    def test_vectors_both_impls(self):
        for name, body, frag, want, _ in VECTORS:
            for impl in (A, B):
                got = impl.own_text(body, frag)
                self.assertEqual(got, want, f"{impl.__name__}: {name}")
        STATS["vectors"] = len(VECTORS)

    def test_codex_d9_case(self):
        body = "## Findings\nThe rate rose 4%.\n\n### Method\nSurvey of 200.\n"
        from legacy import cite06 as old
        t06, _n = old.section_text(body, "Findings")
        self.assertNotEqual(old.pin_of(t06), A.sel(A.own_text(body, "Findings")))
        self.assertEqual(A.sel(A.own_text(body, "Findings")), B.sel(B.own_text(body, "Findings")))


class Random(unittest.TestCase):
    def test_random_documents_two_impls(self):
        r = random.Random(SEED)
        disagreements, sections, anchors, lookups = [], 0, 0, 0
        for n in range(N_DOCS):
            doc = rnd_doc(r)
            sa, sb = A.summary(doc), B.summary(doc)
            sections += len(sa["headings"]) + 1
            anchors += len(sa["anchors"])
            if sa != sb:
                disagreements.append(("summary", n, doc))
                continue
            for fr in frags_for(sa, r):
                lookups += 1
                if A.own_text(doc, fr) != B.own_text(doc, fr):
                    disagreements.append(("lookup", n, fr, doc))
        STATS["random"] = (N_DOCS, sections, anchors, lookups, len(disagreements))
        self.assertEqual(disagreements[:3], [])

    def test_invariances(self):
        """Edits the rule says must NOT change the selector, applied to random documents."""
        r = random.Random(SEED + 1)
        checked = 0
        for _ in range(1500):
            doc = rnd_doc(r).replace("\r\n", "\n").replace("\r", "\n")
            d = A.Doc(doc)
            base = [A.sel(d.own_text(k)) for k in range(len(d.headings))]
            crlf = doc.replace("\n", "\r\n")
            ws = "\n".join(ln + ("  " if not f else "") for ln, f in zip(doc.split("\n"), d.fenced))
            for variant in (crlf, ws):
                d2 = A.Doc(variant)
                self.assertEqual([A.sel(d2.own_text(k)) for k in range(len(d2.headings))], base)
            checked += len(base)
        STATS["invariance-sections"] = checked

    def test_commonmark_oracle(self):
        try:
            from markdown_it import MarkdownIt
        except ImportError:
            STATS["oracle"] = "skipped (markdown-it-py not installed)"
            return
        md = MarkdownIt("commonmark")
        r = random.Random(SEED + 2)
        diffs, n = [], 2000
        for i in range(n):
            doc = A.prepare(rnd_doc(r, oracle=True))
            toks = md.parse(doc)
            want = []
            for j, t in enumerate(toks):
                if t.type == "heading_open" and t.level == 0 and t.markup.startswith("#"):
                    want.append((t.map[0], int(t.tag[1]), toks[j + 1].content))
            got = [(ln, lvl, txt) for ln, lvl, txt in A.Doc(doc).headings]
            if got != want:
                diffs.append((doc, got, want))
        STATS["oracle"] = f"markdown-it-py commonmark: {n} container-free docs, {len(diffs)} heading disagreements"
        self.assertEqual(diffs[:2], [])


if __name__ == "__main__":
    res = unittest.main(exit=False, verbosity=1).result
    print("STATS", STATS)
    sys.exit(0 if res.wasSuccessful() else 1)
