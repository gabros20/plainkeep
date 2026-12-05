"""Focused reproductions against the unchanged copied PKF 0.11 carrier model."""
import json
import sys

sys.path.insert(0, "../v11")
import carrier11 as old  # noqa: E402


def false_settle():
    w = old.make_world("syncthing", devices=("A",))
    d = w.devices["A"]
    ident = "pk_sharedidentity00000000"
    original = w.new_truth()
    body = f"---\nid: {ident}\n---\n# Original"
    d.put("Original.md", body, original, "user")
    ref = d.engine.agent_save("Original.md", "id")
    copy = w.new_truth()
    w.copy_of[copy] = original
    d.put("Original copy.md", body, copy, "finder-copy")
    d.engine.scan()
    during_duplicate = d.engine.resolve(ident)[0]
    d.delete("Original.md", "finder")
    d.engine.scan()
    after_one_copy_disappears, target_path = d.engine.resolve(ident)
    write = d.engine.agent_write(ref)
    landed_truth = d.fs[target_path].truth if target_path else None
    return {
        "id": ident,
        "reference_intended_truth": original,
        "duplicate_scan_resolution": during_duplicate,
        "settled_after_original_disappeared": ident in w.settled_ids,
        "post_disappearance_resolution": after_one_copy_disappears,
        "post_disappearance_path": target_path,
        "post_disappearance_truth": landed_truth,
        "saved_id_reference_write": write,
        "agent_misdirects": w.stats.get("agent-misdirect-id", 0),
    }


def main():
    out = {
        "label": "historical model reproduction; not a live carrier measurement",
        "false_four_scan_settle": false_settle(),
        "path_reuse_hash_only_remote": old.scenario_path_reuse(
            "syncthing", revision="hash", same_content=True, where="remote"
        ),
        "local_absence_and_placeholder": old.scenario_absence("syncthing"),
        "fresh_peer_rows": old.scenario_fresh_peer("syncthing"),
        "saved_random_comparison": {
            "default_hold_four_scans": {
                "adversarial_histories": 300,
                "misdirects": 23,
                "misdirects_inside_settle_hold": 18,
                "id_contested_items": 1382,
                "source": "../v11/RESULTS.txt",
            },
            "hold_zero": {
                "adversarial_histories": 300,
                "misdirects": 5,
                "extra_id_contested_items": 420,
                "source": "../v11/RESULTS.txt",
            },
        },
    }
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
