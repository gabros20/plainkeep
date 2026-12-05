from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "v11" / "names"))

import names12
import portable11
import resolver12
from resolver12 import LinkWriteError


class LinkAndNameContractTests(unittest.TestCase):
    def test_bare_name_changes_from_unique_to_ambiguous_even_with_root_match(self):
        source = "source.md"
        before = ["notes/Topic.md", source]
        after = ["Topic.md", "notes/Topic.md", source]
        self.assertEqual(resolver12.target("[[Topic]]", source, before)["path"], "notes/Topic.md")
        result = resolver12.target("[[Topic]]", source, after)
        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual(result["reason"], "same-name")
        self.assertEqual(result["candidates"], ["Topic.md", "notes/Topic.md"])

    def test_ambiguity_is_stable_after_index_rebuild_and_order_change(self):
        source = "source.md"
        inventory = ["Topic.md", "notes/Topic.md", source]
        rebuilt = list(reversed(inventory))
        a = resolver12.target("[[Topic]]", source, inventory)
        b = resolver12.target("[[Topic]]", source, rebuilt)
        self.assertEqual(a["status"], "ambiguous")
        self.assertEqual(a, b)

    def test_root_and_full_path_explicit_forms_resolve(self):
        inventory = ["Topic.md", "notes/Topic.md", "source.md"]
        self.assertEqual(resolver12.target("[[/Topic.md]]", "source.md", inventory)["path"], "Topic.md")
        self.assertEqual(resolver12.target("[[/notes/Topic.md]]", "source.md", inventory)["path"],
                         "notes/Topic.md")
        self.assertEqual(resolver12.explicit_wikilink("Topic.md", "source.md", inventory), "[[/Topic.md]]")
        self.assertEqual(resolver12.explicit_wikilink("notes/Topic.md", "source.md", inventory),
                         "[[/notes/Topic.md]]")

    def test_bare_markdown_basename_is_ambiguous_but_explicit_paths_resolve(self):
        source = "notes/source.md"
        inventory = ["Topic.md", "notes/Topic.md", source]
        bare = resolver12.target("[topic](Topic.md)", source, inventory)
        self.assertEqual(bare["status"], "ambiguous")
        self.assertEqual(bare["reason"], "same-name")
        self.assertEqual(resolver12.target("[topic](./Topic.md)", source, inventory).get("path"),
                         "notes/Topic.md")
        self.assertEqual(resolver12.target("[topic](/Topic.md)", source, inventory).get("path"), "Topic.md")
        generated = resolver12.explicit_markdown_link("notes/Topic.md", source, inventory)
        self.assertIn("(./Topic.md)", generated)

    def test_ordinary_create_lists_affected_relation_without_body_rewrite(self):
        source = "source.md"
        impact = resolver12.ordinary_create_impact("[[Topic]]", source,
                                                  ["notes/Topic.md", source],
                                                  ["Topic.md", "notes/Topic.md", source],
                                                  "notes/Topic.md")
        self.assertEqual(len(impact["affected_relations"]), 1)
        self.assertEqual(impact["affected_relations"][0]["repair"], "explicit step required")
        self.assertEqual(impact["body_rewrites"], [])

    def test_ordinary_create_omits_preexisting_unchanged_broken_relation(self):
        source = "source.md"
        impact = resolver12.ordinary_create_impact("[[Missing]]", source,
                                                  ["notes/Topic.md", source],
                                                  ["Topic.md", "notes/Topic.md", source],
                                                  "notes/Topic.md")
        self.assertEqual(impact["affected_relations"], [])
        self.assertEqual(impact["body_rewrites"], [])

    def test_clickable_path_and_citation_id_mismatch_is_reported(self):
        inventory = ["Topic.md", "notes/Topic.md", "source.md"]
        result = resolver12.check_clickable_id("[[/Topic.md]]", "source.md", inventory,
                                               {"Topic.md": "id-root", "notes/Topic.md": "id-notes"},
                                               "id-notes")
        self.assertEqual(result, {"status": "id-path-mismatch", "path": "Topic.md",
                                  "expected_id": "id-notes", "actual_id": "id-root"})

    def test_citation_diagnostic_uses_navigate_when_action_target_holds(self):
        source = "notes/cite.md"
        inventory = ["Topic.md", "notes/Topic.md", source]
        self.assertEqual(resolver12.target("[[Topic]]", source, inventory)["status"], "ambiguous")
        result = resolver12.check_clickable_id("[[Topic]]", source, inventory,
                                               {"Topic.md": "id-root", "notes/Topic.md": "id-notes"},
                                               "id-notes")
        self.assertEqual(result, {"status": "id-path-mismatch", "path": "Topic.md",
                                  "expected_id": "id-notes", "actual_id": "id-root"})

    def test_host_dependent_citation_navigation_is_held(self):
        source = "notes/source.md"
        inventory = ["notes/a/Topic.md", "notes/b/Topic.md", source]
        result = resolver12.check_clickable_id("[[Topic]]", source, inventory, {}, "some-id")
        self.assertEqual(result["status"], "held")
        self.assertEqual(result["reason"], "host-dependent")

    def test_link_delimiters_are_removed_from_generated_components(self):
        for delimiter in "#^[]|":
            with self.subTest(delimiter=delimiter):
                generated = names12.sanitize_generated_component(f"Title{delimiter}Part")
                self.assertNotIn(delimiter, generated)
                self.assertTrue(names12.generated_component_is_safe(generated))

    def test_valid_percent_escape_shape_is_removed_but_safe_literal_percent_stays(self):
        self.assertEqual(names12.sanitize_generated_component("Part%2FName"), "Part Name")
        self.assertEqual(names12.sanitize_generated_component("100% done"), "100% done")
        self.assertTrue(names12.generated_component_is_safe("100% done"))
        self.assertFalse(names12.generated_component_is_safe("Part%2FName"))

    def test_existing_names_are_reported_without_rewriting_them(self):
        paths = ["folder#old/Topic.md", "notes/Part%20Two.md", "notes/100% done.md"]
        original = list(paths)
        self.assertEqual(names12.d9_diagnostics(paths[0])[0]["reason"], "link-delimiter")
        self.assertEqual(names12.d9_diagnostics(paths[1])[0]["reason"], "percent-escape")
        self.assertEqual(names12.d9_diagnostics(paths[2]), [])
        self.assertEqual(paths, original)

    def test_generated_markdown_percent_escapes_round_trip_literal_names(self):
        inventory = ["source.md", "percent/100% done.md", "percent/Part%20Two.md",
                     "percent/Bad%G0Form.md", "percent/Q%23.md"]
        for path in inventory[1:]:
            with self.subTest(path=path):
                link = resolver12.explicit_markdown_link(path, "source.md", inventory)
                result = resolver12.target(link, "source.md", inventory)
                self.assertEqual(result.get("path"), path)
        self.assertIn("100%25%20done.md", resolver12.explicit_markdown_link(
            "percent/100% done.md", "source.md", inventory))
        self.assertIn("Part%2520Two.md", resolver12.explicit_markdown_link(
            "percent/Part%20Two.md", "source.md", inventory))

    def test_markdown_valid_reserved_and_malformed_escape_forms(self):
        inventory = ["source.md", "safe path.md", "literal/%23.md"]
        self.assertEqual(resolver12.target("[x](safe%20path.md)", "source.md", inventory)["path"],
                         "safe path.md")
        self.assertEqual(resolver12.target("[x](literal/%2523.md)", "source.md", inventory)["path"],
                         "literal/%23.md")
        self.assertEqual(resolver12.target("[x](safe%G0.md)", "source.md", inventory)["status"],
                         "not-a-link")
        self.assertEqual(resolver12.target("[x](literal/%23.md)", "source.md", inventory).get("path"),
                         "literal/%23.md")

    def test_unverifiable_delimiter_paths_are_rejected_not_emitted(self):
        inventory = ["source.md", "Q#1/Note.md"]
        with self.assertRaises(LinkWriteError):
            resolver12.explicit_wikilink("Q#1/Note.md", "source.md", inventory)
        with self.assertRaises(LinkWriteError):
            resolver12.explicit_markdown_link("Q#1/Note.md", "source.md", inventory)

    def test_all_inherited_link_delimiters_are_reported_and_only_verified_forms_emit(self):
        paths = [f"Q{delimiter}1/Note.md" for delimiter in "#^[]|"]
        inventory = ["source.md", *paths]
        for path, delimiter in zip(paths, "#^[]|"):
            with self.subTest(delimiter=delimiter):
                before = path
                findings = names12.d9_diagnostics(path)
                self.assertTrue(any(f["reason"] == "link-delimiter" for f in findings))
                self.assertEqual(path, before)
                for writer in (resolver12.explicit_wikilink, resolver12.explicit_markdown_link):
                    try:
                        spelling = writer(path, "source.md", inventory)
                    except LinkWriteError:
                        continue
                    self.assertEqual(resolver12.target(spelling, "source.md", inventory).get("path"), path)

    def test_checkout_preflight_checks_source_destination_and_index(self):
        source = ["Notes.md", "notes.md", "Kitchen plan.md"]
        destination = ["Notes.md", "Kitchen plan.md"]
        report = names12.checkout_preflight(source, destination, source, portable11)
        self.assertEqual(len(report["source_tree"]), 1)
        self.assertEqual(report["destination_tree"], [])
        self.assertEqual(len(report["index"]), 1)

    def test_generated_link_suite_has_zero_failures_for_safe_paths(self):
        inventory = ["source.md", "safe/Topic.md", "metrics/100% done.md", "metrics/Part%20Two.md"]
        result = resolver12.verify_generated_links(inventory[1:], "source.md", inventory)
        self.assertEqual(result["failures"], [])
        self.assertEqual(len(result["emitted"]), 6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
