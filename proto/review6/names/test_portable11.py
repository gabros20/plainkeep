"""Unit tests for portable11 (R40). Run: python3 -B test_portable11.py"""
import os
import sys
import unicodedata
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portable11 as pk  # noqa: E402

NFC = lambda s: unicodedata.normalize("NFC", s)  # noqa: E731
NFD = lambda s: unicodedata.normalize("NFD", s)  # noqa: E731


def reasons(name, note=True):
    return pk.check_component(name, note)


class Component(unittest.TestCase):
    def test_valid_names(self):
        for n in ("Buy milk.md", "Kitchen plan.md", NFC("Résumé ideas.md"), "メモ.md", "2026-11-29.md",
                  "Untitled 1.md", "a" * 252 + ".md", "CONSOLE.md", "COM10.md", "LPT.md", "con-call.md",
                  "Notes (draft).md", "naïve & co.md", "emoji 🙂.md"):
            self.assertEqual(reasons(n), [], n)

    def test_forbidden(self):
        for ch in '<>:"/\\|?*':
            self.assertTrue(any(r.startswith("forbidden-char") for r in reasons(f"a{ch}b.md")), ch)
        for cp in list(range(0x20)) + [0x7F]:
            self.assertTrue(any(r.startswith("control-char") for r in reasons(f"a{chr(cp)}b.md")), cp)
        self.assertFalse(any(r.startswith("control-char") for r in reasons("a\u0080b.md")))   # C1 is allowed

    def test_link_breakers_only_in_note_names(self):
        for ch in "#^[]|":
            self.assertTrue(any(r.startswith(("link-breaker", "forbidden")) for r in reasons(f"a{ch}b.md", True)))
        self.assertEqual(reasons("C# notes", note=False), [])
        self.assertEqual(reasons("[draft]", note=False), [])
        self.assertIn("link-breaker #", reasons("C# notes.md"))

    def test_device_names(self):
        for n in ("CON", "con", "Con.md", "PRN.txt", "aux.tar.gz", "NUL.md", "COM0.md", "com9", "LPT0.md",
                  "lpt9.md", "COM¹.md", "com²", "LPT³.md", "Lpt¹", "CON .md"):
            self.assertIn("windows-device-name", reasons(n), n)
        for n in ("CONSOLE.md", "COM10.md", "LPT10", "COM⁴.md", "xCON.md", "CON_1.md", ".CON"):
            self.assertNotIn("windows-device-name", reasons(n), n)

    def test_dots_and_spaces(self):
        self.assertIn("leading-dot", reasons(".obsidian", note=False))
        self.assertIn("leading-dot", reasons(".hidden.md"))
        self.assertIn("trailing-dot-or-space", reasons("Notes."))
        self.assertIn("trailing-dot-or-space", reasons("Notes ", note=False))
        self.assertIn("trailing-dot-or-space", reasons("Projects.", note=False))
        self.assertEqual(reasons("v1.2 notes.md"), [])

    def test_lengths(self):
        self.assertEqual(reasons("a" * 252 + ".md"), [])                        # 255 bytes
        self.assertTrue(any(r.startswith("component-over-255") for r in reasons("a" * 253 + ".md")))
        self.assertTrue(any(r.startswith("component-over-255") for r in reasons("é" * 127 + ".md")))  # 257
        self.assertEqual(reasons("é" * 126 + ".md"), [])                        # 255 bytes, 129 chars
        deep = "/".join(["d" * 100] * 10) + "/n.md"                              # 1009 bytes
        self.assertFalse(any("path-over-1023" in r for _, r, _ in pk.check_path(deep)))
        deeper = "/".join(["d" * 100] * 10) + "/" + "n" * 12 + ".md"            # 1024 bytes
        self.assertTrue(any("path-over-1023" in r for _, r, _ in pk.check_path(deeper)))
        self.assertFalse(any(s == "name-long" for _, _, s in pk.check_path("a" * 197 + ".md")))
        self.assertTrue(any(s == "name-long" for _, _, s in pk.check_path("a" * 198 + ".md")))   # 201 units
        self.assertTrue(any(s == "name-long" for _, _, s in pk.check_path("🙂" * 99 + ".md")))   # 198+3

    def test_nfc(self):
        self.assertIn("not-nfc", reasons(NFD("Café.md")))
        self.assertEqual(reasons(NFC("Café.md")), [])

    def test_empty(self):
        self.assertEqual(reasons(""), ["empty"])


class Collision(unittest.TestCase):
    def test_pairs(self):
        c = pk.collisions(["Notes.md", "notes.md", NFC("Café.md"), NFD("Café.md"), "Projects/a.md",
                           "projects/b.md", "Kitchen plan.md", "Kitchen  plan.md", "x/Notes.md"])
        got = {(f, tuple(sorted(n))) for f, _, n in c}
        self.assertIn(("", ("Notes.md", "notes.md")), got)
        self.assertIn(("", tuple(sorted([NFC("Café.md"), NFD("Café.md")]))), got)
        self.assertIn(("", ("Projects/", "projects/")), got)
        self.assertEqual(len(c), 3)                    # double space is distinct; other folders are separate

    def test_file_and_folder(self):
        c = pk.collisions(["notes", "Notes/x.md"])
        self.assertEqual(c, [("", "notes", ["Notes/", "notes"])])

    def test_full_fold(self):
        for a, b in (("Straße.md", "STRASSE.md"), ("ẞ.md", "ss.md"), ("ﬁle.md", "FILE.md"),
                     ("ς.md", "Σ.md"), ("K.md", "k.md"), ("Ω.md", "ω.md"), ("İ.md", "i̇.md"),
                     ("ǅ.md", "Ǆ.md"), ("ᾳ.md", "αι.md")):
            self.assertEqual(pk.collision_key(a), pk.collision_key(b), (a, b))
        self.assertNotEqual(pk.collision_key("ı.md"), pk.collision_key("i.md"))   # no Turkic (T) folding

    def test_key_variants(self):
        # long s + acute vs S-acute: the literal "fold(NFC(x))" splits them; D145 keeps them together
        a, b = "Ś.md", "ſ́.md"
        self.assertNotEqual(pk.collision_key(a, "as-written"), pk.collision_key(b, "as-written"))
        self.assertEqual(pk.collision_key(a, "nfc-fold-nfc"), pk.collision_key(b, "nfc-fold-nfc"))
        self.assertEqual(pk.collision_key(a), pk.collision_key(b))
        # ypogegrammeni reordering: even NFC(fold(NFC(x))) splits these canonical-caseless equals
        a, b = "ᾴ̣.md", "Ά̣ͅ.md"
        self.assertNotEqual(pk.collision_key(a, "nfc-fold-nfc"), pk.collision_key(b, "nfc-fold-nfc"))
        self.assertEqual(pk.collision_key(a), pk.collision_key(b))
        self.assertEqual(unicodedata.normalize("NFD", unicodedata.normalize("NFD", a).casefold()),
                         unicodedata.normalize("NFD", unicodedata.normalize("NFD", b).casefold()))

    def test_key_is_nfc_and_idempotent(self):
        for s in ("Café.md", NFD("Café.md"), "İ", "ẞ", "ǰ", "ǅ"):
            k = pk.collision_key(s)
            self.assertEqual(k, NFC(k))
            self.assertEqual(pk.collision_key(k), k)

    def test_unicode_version_recorded(self):
        r = pk.unicode_report()
        self.assertIn(r["unicode"], ("13.0.0", "15.0.0", "15.1.0", "16.0.0", "17.0.0"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
