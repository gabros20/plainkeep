"""D2/D9 link policy prototype layered on the unchanged PKF 0.11 resolver."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

_BASE_DIR = Path(__file__).parent / "v11" / "links"
if str(_BASE_DIR) not in sys.path:
    sys.path.insert(0, str(_BASE_DIR))

import resolver11 as r11  # noqa: E402


class LinkWriteError(ValueError):
    """No host-verified link spelling exists for the requested path."""


def target(link: str | dict[str, Any], source: str, inventory: list[str]) -> dict[str, Any]:
    """Resolve a target, refusing all duplicate bare names, including a root exact match."""
    parsed = r11.parse_link(link) if isinstance(link, str) else link
    if parsed.get("not_a_link"):
        return {"status": "not-a-link", "reason": parsed["not_a_link"]}
    if parsed.get("kind") in ("wiki", "markdown"):
        value = parsed["path"]
        bare = value and "/" not in value and not value.startswith("/")
        if bare:
            _o, _a, candidates = r11._lookup(value, inventory)
            if len(candidates) > 1:
                return {
                    "status": "ambiguous",
                    "reason": "same-name",
                    "candidates": sorted(candidates),
                }
    return r11.target(parsed, source, inventory)


def explicit_wikilink(target_path: str, source: str, inventory: list[str]) -> str:
    """Return a root-anchored full path only after checking it reaches the requested file."""
    path = target_path.lstrip("/")
    spelling = f"[[/{path}]]"
    result = target(spelling, source, inventory)
    if result.get("status") != "resolved" or result.get("path") != target_path.lstrip("/"):
        raise LinkWriteError(f"unverified wikilink for {target_path!r}: {result}")
    return spelling


def explicit_markdown_link(target_path: str, source: str, inventory: list[str], label: str = "link") -> str:
    """Return a Markdown path only when Obsidian's decodeURI/link resolver reaches the target."""
    destination = r11.write_markdown_form(target_path, source, inventory)
    if r11.dirname(target_path) == r11.dirname(source) and not destination.startswith(("./", "../", "/")):
        destination = "./" + destination
    spelling = f"[{label}]({destination})"
    result = target(spelling, source, inventory)
    if result.get("status") != "resolved" or result.get("path") != target_path:
        raise LinkWriteError(f"unverified Markdown link for {target_path!r}: {result}")
    return spelling


def check_clickable_id(link: str, source: str, inventory: list[str], ids_by_path: dict[str, str],
                       expected_id: str) -> dict[str, Any]:
    """Compare the clickable Obsidian path with a durable id, even when actions must hold."""
    parsed = r11.parse_link(link) if isinstance(link, str) else link
    navigation = r11.navigate(parsed, source, inventory)
    if navigation.get("status") != "resolved":
        return {"status": "held", "reason": navigation.get("status"),
                "navigation": navigation}
    actual_id = ids_by_path.get(navigation["path"])
    if actual_id != expected_id:
        return {"status": "id-path-mismatch", "path": navigation["path"],
                "expected_id": expected_id, "actual_id": actual_id}
    return {"status": "ok", "path": navigation["path"], "id": expected_id}


def ordinary_create_impact(link: str, source: str, before: list[str], after: list[str],
                           bound_path: str) -> dict[str, Any]:
    """Report changed typed relations while keeping ordinary creates body-write-free."""
    old_result = target(link, source, before)
    new_result = target(link, source, after)
    affected = []
    def resolution_key(result: dict[str, Any]) -> tuple:
        return (result.get("status"), result.get("path"), result.get("reason"),
                tuple(result.get("candidates", [])), result.get("subpath"))

    if resolution_key(old_result) != resolution_key(new_result):
        affected.append({"link": link, "bound_path": bound_path,
                         "before": old_result, "after": new_result,
                         "repair": "explicit step required"})
    return {"affected_relations": affected, "body_rewrites": []}


def verify_generated_links(paths: list[str], source: str, inventory: list[str]) -> dict[str, Any]:
    """Exercise full-path wikilinks and Markdown links; report paths with no safe spelling."""
    failures = []
    emitted = []
    for path in paths:
        for kind, writer in (("wikilink", explicit_wikilink), ("markdown", explicit_markdown_link)):
            try:
                spelling = writer(path, source, inventory)
                emitted.append({"kind": kind, "path": path, "spelling": spelling})
            except LinkWriteError as exc:
                failures.append({"kind": kind, "path": path, "reason": str(exc)})
    return {"emitted": emitted, "failures": failures}


if __name__ == "__main__":
    raise SystemExit("import resolver12 from the local conformance probes")
