"""R20 reproductions hold on the copied 0.7 code.   python3 -B test_repro.py"""
import sys
import unittest

import header_a
import links_a
import repro

# per (a) case: what the 0.7 codec does, what R20 does. "same" = they agree on the parse; the case then
# shows a canonical-form difference, a fixed-point failure, or a reading of the §6 text the codec ignores.
EXPECT_A = {
    "comment after a flow list holding a quoted wikilink": ("err", "ok"),
    "comment glued to a closing quote": ("ok", "err"),
    "bare wikilinks inside a flow list": ("err", "ok"),
    "no-break space right after the colon": ("ok", "err"),
    "trailing no-break space written bare by the 0.7 canonical form": ("ok", "ok"),
    "body ending in a lone CR: 0.7 canonical form is not a fixed point": ("ok", "ok"),
    "header-only record without a final LF": ("ok", "ok"),
    "whitespace-only body lines": ("ok", "ok"),
    "a whitespace-only body": ("ok", "ok"),
    "colon-space inside a plain value": ("err", "err"),
    "no space after the colon": ("ok", "err"),
    "zero-indented block list (PyYAML's default output)": ("err", "ok"),
    "trailing comma in a flow list": ("err", "ok"),
    "comment inside a flow list": ("ok", "err"),
    "comment as the whole value, then block items": ("err", "ok"),
    "a value that is only a comment": ("ok", "ok"),
    "raw TAB inside a double-quoted string": ("err", "ok"),
    "a lone dash": ("ok", "err"),
    "a value starting with ]": ("ok", "err"),
}


class Repro(unittest.TestCase):
    def test_a_header_cases(self):
        rows = {r["case"]: r for r in repro.run_a()}
        self.assertEqual(set(rows), set(EXPECT_A))
        for name, (o, n) in EXPECT_A.items():
            r = rows[name]
            self.assertTrue(r["codec07"].startswith(f"('{o}'"), name)
            self.assertTrue(r["r20"].startswith(f"('{n}'"), name)
        self.assertFalse(rows["body ending in a lone CR: 0.7 canonical form is not a fixed point"]["codec07_fixed_point"])
        self.assertIn("key: x \n", rows["trailing no-break space written bare by the 0.7 canonical form"]["codec07_canonical"])
        self.assertIn('key: "x "', rows["trailing no-break space written bare by the 0.7 canonical form"]["r20_canonical"])
        self.assertIn("\n---\n\n  \n\t\nx\n", rows["whitespace-only body lines"]["codec07_canonical"])
        self.assertTrue(rows["whitespace-only body lines"]["r20_canonical"].endswith("---\n\nx\n"))
        self.assertEqual(rows["a value that is only a comment"]["r20"], "('ok', {'type': 'note', 'id': 'pk_1', 'key': None}, '')")
        self.assertIn("'key': '#c'", rows["a value that is only a comment"]["codec07"])

    def test_b_yaml_11_vs_12(self):
        rows = repro.run_b()
        differ = [r for r in rows if r["yaml11"] != r["yaml12"]]
        self.assertGreaterEqual(len(differ), 15)
        wrong07 = [r["value"] for r in rows if r["codec07_bare"] and (r["yaml11"] != "str" or r["yaml12"] != "str")
                   and r["value"] != "2026-11-25"]
        self.assertEqual(sorted(wrong07), sorted(["1_000", "0b101", "+0x1F", "0x_1F", "=", "<<", "x y", "x\u0085y"]))
        self.assertFalse(any(r["r20_bare"] for r in rows if r["value"] != "2026-11-25"))
        st, bad, old_bad = repro.bare_sweep(n=60000, seed=5)
        self.assertEqual(bad, [])
        self.assertGreater(st["bare-checked"], 4000)
        self.assertGreater(sum(old_bad.values()), 0)

    def test_c_links(self):
        rows = {r["case"]: r["readings"] for r in repro.run_c()}
        self.assertEqual(rows["'..' above the root"]["RFC 3986 / urljoin clamps at the root"], "'x.md'")
        self.assertIn("outside-vault", rows["'..' above the root"]["R20"])
        s = rows["suffix path, then a full-path match appears"]
        self.assertEqual((s["0.7 prototype before"], s["0.7 prototype after"], s["R20 after"]),
                         ("docs/api/index", "api/index", "ambiguous"))
        self.assertEqual(repro.link_target_07("[[a\\|label]]"), "a\\")
        self.assertEqual(repro.link_target_07("[[C# tips]]"), "C")
        self.assertEqual(rows["reference label folding"]["R20 (pinned full case fold)"], "[]")
        self.assertEqual(rows["space in a Markdown destination"]["CommonMark (R20)"], "[]")

    def test_d_old_corpus(self):
        st, ex = repro.run_d(n_valid=4000, n_mut=4000, seed=42)
        causes = {k[1] for k in st if isinstance(k, tuple) and k[0] == "canonical-differs"}
        self.assertTrue({"body: lone CR", "body: whitespace-only lines", "quoting only (same values)"} <= causes)
        self.assertGreater(st["revision-differs-same-content"], 0)
        self.assertGreater(sum(v for k, v in st.items() if isinstance(k, tuple) and k[0] == "accept-differs"), 0)

    def test_d_checked_in_vectors(self):
        diffs = repro.run_vectors()
        self.assertEqual(len(diffs), 5)
        self.assertTrue(all("canonical differs" in d[2] for d in diffs))

    def test_markdown_it_divergences(self):
        md = links_a.MarkdownIt("commonmark")
        self.assertEqual(md.renderInline("[a`b] x `z`"), "[a`b] x `z`")          # stock: no code span (bug)
        self.assertEqual(links_a.MD.renderInline("[a`b] x `z`"), "[a<code>b] x </code>z`")
        from markdown_it.common.utils import normalizeReference as stock    # links_a patches the rule modules
        self.assertEqual(stock("ı"), stock("I"))                                  # stock: ı and I are one label
        self.assertNotEqual(links_a._norm_ref("ı"), links_a._norm_ref("I"))      # pinned full case fold: not
        self.assertEqual(links_a.extract("[ı][]\n\n[I]: x.md\n"), [])


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=1).result
    sys.exit(0 if r.wasSuccessful() else 1)
