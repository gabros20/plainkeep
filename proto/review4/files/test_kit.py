"""The Files conformance kit passes on the standalone kit reader and on both implementations.
python3 -B test_kit.py"""
import subprocess
import sys
import unittest


class Kit(unittest.TestCase):
    def run_kit(self, impl):
        r = subprocess.run([sys.executable, "-B", "kit/run_kit.py", "--impl", impl], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_kit_reader(self):
        self.assertIn('"fail": 0', self.run_kit("kit"))

    def test_a(self):
        self.assertIn('"fail": 0, "skipped": 0', self.run_kit("a"))

    def test_b(self):
        self.assertIn('"fail": 0', self.run_kit("b"))

    def test_id_and_revision_vectors_are_tables4s(self):
        import json
        with open("kit/vectors/revision_vectors.json", "rb") as a, open("../tables/revision_vectors.json", "rb") as b:
            self.assertEqual(a.read(), b.read())
        with open("kit/vectors/external_id.json", encoding="utf-8") as a, open("../tables/id_vectors.json", encoding="utf-8") as b:
            ext, tab = json.load(a), json.load(b)
        self.assertEqual(ext["id"], tab)
        codes = {v["expect"] for v in ext["ingest"] if str(v["expect"]).startswith("error:")}
        self.assertEqual(codes, {"error:claim-required", "error:claim-not-in-external-ids",
                                 "error:bad-external-id", "error:bad-vault-id"})

    def test_no_default_claim(self):
        import header_a
        self.assertFalse(hasattr(header_a, "default_claim"))
        src = open("kit/reader.py", encoding="utf-8").read()
        self.assertNotIn("def claim(", src)

    def test_reader_is_standalone(self):
        src = open("kit/reader.py", encoding="utf-8").read()
        for mod in ("header_a", "header_b", "links_a", "links_b", "adopt", "markdown_it"):
            self.assertNotIn("import " + mod, src)


if __name__ == "__main__":
    r = unittest.main(exit=False, verbosity=1).result
    sys.exit(0 if r.wasSuccessful() else 1)
