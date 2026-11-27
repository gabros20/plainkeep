"""R20 differential tests: A vs B vs the kit reader, plus a check that the harness catches injected bugs.

    python3 -B test_differential.py            (about a minute; the full runs are diff_headers.py / diff_links.py)
"""
import random
import sys
import unittest

sys.path.insert(0, "kit")
import diff_headers  # noqa: E402
import diff_links  # noqa: E402
import gen_headers  # noqa: E402
import gen_links  # noqa: E402
import header_a  # noqa: E402
import links_a  # noqa: E402
import reader as K  # noqa: E402  (kit/reader.py)
import header_b  # noqa: E402
import links_b  # noqa: E402


class Differential(unittest.TestCase):
    def test_headers_a_b(self):
        st, bad = diff_headers.run(seed=20, n_valid=25000, n_mut=25000, show=3)
        self.assertEqual(st["docs"], 50000)
        self.assertEqual([k for k in st if k.startswith("disagree")], [], bad)

    def test_headers_kit_reader(self):
        n = 0
        for d in gen_headers.corpus(31, 15000, 15000):
            a, k = header_a.parse(d), K.parse(d)
            self.assertEqual(a, k, d)
            if a["ok"]:
                self.assertEqual(header_a.canonical(a["header"], a["body"]), K.canonical(k["header"], k["body"]), d)
            n += 1
        self.assertEqual(n, 30000)

    def test_links_a_b(self):
        st, bad = diff_links.run(seed=11, n_docs=5000, n_dests=15000, show=3)
        self.assertGreaterEqual(st["doc-occurrences"] + st["dest-cases"], 20000)
        self.assertEqual(st["disagree-doc"] + st["disagree-dest"], 0, bad)

    def test_links_kit_reader(self):
        r = random.Random(12)
        for _ in range(8000):
            c = gen_links.dest_case(r)
            if "wikilink" in c:
                a = links_a.resolve_wikilink(c["source"], c["wikilink"], c["inventory"])
                k = K.resolve_wikilink(c["source"], c["wikilink"], c["inventory"])
            else:
                a = links_a.resolve_markdown(c["source"], c["markdown"], c["inventory"])
                k = K.resolve_markdown(c["source"], c["markdown"], c["inventory"])
            self.assertEqual(a, k, c)


class HarnessCatchesBugs(unittest.TestCase):
    def test_injected_quoting_bug(self):
        orig = header_a.WORDS
        header_a.WORDS = orig - {"yes"}
        try:
            st, _ = diff_headers.run(seed=20, n_valid=4000, n_mut=0, show=0)
        finally:
            header_a.WORDS = orig
        self.assertGreater(st["disagree:canonical"], 0)

    def test_injected_resolver_bug(self):
        orig = links_a.strip_md
        links_a.strip_md = lambda p: p[:-3] if p.endswith(".md") else p      # case-sensitive .md
        try:
            st, _ = diff_links.run(seed=11, n_docs=0, n_dests=4000, show=0)
        finally:
            links_a.strip_md = orig
        self.assertGreater(st["disagree-dest"], 0)

    def test_injected_extraction_bug(self):
        orig = links_a.MD
        links_a.MD = links_a.MarkdownIt("commonmark")                        # no wikilink rule, stock backticks
        links_a.MD.normalizeLink = lambda u: u
        links_a.MD.validateLink = lambda u: True
        try:
            st, _ = diff_links.run(seed=11, n_docs=300, n_dests=0, show=0)
        finally:
            links_a.MD = orig
        self.assertGreater(st["disagree-doc"], 0)


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=1).result
    sys.exit(0 if r.wasSuccessful() else 1)
