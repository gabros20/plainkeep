"""Read-only reproductions against the copied PKF 0.11 link/name references."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "v11" / "links"))
sys.path.insert(0, str(ROOT / "v11" / "names"))

import resolver11  # noqa: E402
import portable11  # noqa: E402


def main() -> None:
    source = "Source.md"
    duplicate_inventory = ["Topic.md", "notes/Topic.md", source]
    print("D2 baseline: bare duplicate with root exact match")
    print("inventory:", duplicate_inventory)
    print("target:", resolver11.target("[[Topic]]", source, duplicate_inventory))

    print("\nD9 baseline: generated Markdown link for a # path component")
    qhash_inventory = ["Q#1/Note.md", source]
    emitted = resolver11.write_markdown_form("Q#1/Note.md", source, qhash_inventory)
    print("emitted destination:", emitted)
    print("target:", resolver11.target(f"[note]({emitted})", source, qhash_inventory))

    print("\nCore §4.4 baseline: ordinary create changes a bare typed-link target")
    before = ["notes/Topic.md", source]
    after = ["Topic.md", "notes/Topic.md", source]
    original_body = "related: [[Topic]]\n"
    bound = resolver11.target("[[Topic]]", source, before)
    after_create = resolver11.target("[[Topic]]", source, after)
    old_target_form = resolver11.write_form(bound["path"], source, after)
    rewritten_body = original_body.replace("[[Topic]]", f"[[{old_target_form}]]")
    print("before binding:", bound)
    print("after-create binding:", after_create)
    print("body before:", repr(original_body))
    print("body after implicit repair:", repr(rewritten_body))
    print("body rewrites in ordinary-create plan:", int(rewritten_body != original_body))

    print("\nD9 baseline: target-tree-only checkout preflight fixture (no Git commands)")
    source_tree = ["Notes.md", "notes.md", "Kitchen plan.md"]
    destination_tree = ["Notes.md", "Kitchen plan.md"]
    print("saved APFS evidence source collision:", portable11.collisions(source_tree))
    print("target-tree-only preflight result:", portable11.collisions(destination_tree))
    print("source-tree preflight result:", portable11.collisions(source_tree))
    print("fixture is pure; it does not create, mutate, or inspect a Git repository")


if __name__ == "__main__":
    main()
