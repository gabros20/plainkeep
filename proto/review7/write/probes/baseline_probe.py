"""Focused reproductions against the copied review6/review5 baselines.

Run from the area root with:
  PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 python3 -B probes/baseline_probe.py

This is a new probe; the copies under v11/ are not modified.
"""
import hashlib
import json
import sys
from pathlib import Path

AREA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AREA / "v11" / "carrier"))
sys.path.insert(0, str(AREA / "v11" / "owner"))
sys.path.insert(0, "/Users/tamas/Documents/Personal/Projects/plainkeep/proto/review6/props")

import carrier11  # noqa: E402
import owner10  # noqa: E402
import props11  # noqa: E402


def legacy_revision(path: str, text: str) -> str:
    semantic = props11.content_hash(text)
    return hashlib.sha256(path.encode("utf-8") + b"\n" + semantic.encode("ascii")).hexdigest()


def main() -> None:
    out = []
    landed = 0
    for kind in carrier11.KINDS:
        for where in ("local", "remote"):
            result = carrier11.scenario_path_reuse(kind, "hash", True, where)
            wrong = result["edit_landed_in_new_Untitled_on"]
            landed += bool(wrong)
            out.append({"case": "carrier_S4_byte_identical_replacement", "carrier": kind,
                        "where": where, "same_content": True, "revision": "semantic_hash",
                        "agent_write": result["agent_write"], "wrong_target": wrong,
                        "edit_reached_renamed_note": result["edit_reached_renamed_note"]})

    old = "---\ntitle: Plan\n---\nkeep me\n"
    reserialized = "---\ntitle: Plan\n---\nkeep me\r\n"
    byte_old = hashlib.sha256(old.encode("utf-8")).hexdigest()
    byte_new = hashlib.sha256(reserialized.encode("utf-8")).hexdigest()
    sem_old = props11.content_hash(old)
    sem_new = props11.content_hash(reserialized)
    rev_old = legacy_revision("notes/plan.md", old)
    rev_new = legacy_revision("notes/plan.md", reserialized)
    assert sem_old == sem_new, (sem_old, sem_new)
    assert rev_old == rev_new, (rev_old, rev_new)
    assert byte_old != byte_new
    out.append({"case": "semantic_revision_byte_change", "change": "body LF to CRLF",
                "semantic_content_hash_equal": sem_old == sem_new,
                "legacy_revision_equal": rev_old == rev_new,
                "byte_sha256_equal": byte_old == byte_new,
                "byte_sha256_before": byte_old, "byte_sha256_after": byte_new,
                "consequence": "semantic revision accepts changed bytes; exact byte precondition refuses"})

    disabled = owner10.run("amended", "no_plugin", n=300)
    refused = owner10.run("amended", "crash", n=300)
    out.append({"case": "owner_refused_endpoint_fallthrough", "policy": "amended",
                "scenario": "no_plugin (Obsidian open, bridge disabled, no registration)",
                "garbled": disabled["garbled"], "done": disabled["done"],
                "direct_writes": disabled["stats"].get("direct_writes", 0),
                "out_of": disabled["trials"],
                "crash_control": {"scenario": "crash (owner process dead)",
                                  "garbled": refused["garbled"], "done": refused["done"],
                                  "direct_writes": refused["stats"].get("direct_writes", 0),
                                  "out_of": refused["trials"]},
                "consequence": "a missing registration while Obsidian is open falls through to direct engine writes"})

    print(json.dumps({"carrier_S4_wrong_target_writes": landed, "carrier_S4_cases": len(carrier11.KINDS) * 2,
                      "raw": out}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
