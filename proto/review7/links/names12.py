"""D9 name diagnostics and the additional generated-component rule."""
from __future__ import annotations

import re

LINK_DELIMITERS = set("#^[]|")
PERCENT_ESCAPE = re.compile(r"%[0-9A-Fa-f]{2}")


def d9_diagnostics(path: str) -> list[dict[str, str]]:
    """Report D9-sensitive components without changing inherited paths."""
    findings = []
    for component in path.split("/"):
        delimiters = "".join(sorted(set(component) & LINK_DELIMITERS))
        if delimiters:
            findings.append({"component": component, "reason": "link-delimiter", "characters": delimiters})
        if PERCENT_ESCAPE.search(component):
            findings.append({"component": component, "reason": "percent-escape"})
    return findings


def sanitize_generated_component(component: str) -> str:
    """Apply D9 to a component after the existing §8.3 portable-name mapping."""
    value = "".join(" " if c in LINK_DELIMITERS else c for c in component)
    value = PERCENT_ESCAPE.sub(" ", value)
    return " ".join(value.split()).strip()


def generated_component_is_safe(component: str) -> bool:
    return not (set(component) & LINK_DELIMITERS) and PERCENT_ESCAPE.search(component) is None


def checkout_preflight(source_tree: list[str], destination_tree: list[str], index: list[str], portable: object) -> dict:
    """Pure checkout model: check current/source tree, destination tree, and current Git index."""
    collisions = portable.collisions  # type: ignore[attr-defined]
    return {
        "source_tree": collisions(source_tree),
        "destination_tree": collisions(destination_tree),
        "index": collisions(index),
    }
