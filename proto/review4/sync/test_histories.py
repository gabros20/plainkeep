"""Random 3-replica histories (A, B desktops, C a phone) on the R13/R19 model, both modes, the invariants in
histories.py, then ablations and the review cost of R13. python3 -B test_histories.py   (about 3 minutes)"""
import json
import statistics
import unittest

import histories as H
import model as M

NOTES = []
N = 1500                 # per mode
N_ABL = 300              # per ablation and mode


def note(s):
    NOTES.append(s)
    print("  " + s)


KEYS = ["branch_switches", "git_resets", "branch_renames", "carrier_rewinds", "carrier_dups", "carrier_torn",
        "device_losses", "act_device_loss", "act_phone_kill", "act_power_loss", "rollbacks", "vm_restores",
        "copied_states", "copied_state_set_aside", "rollback_detected_by_marker", "forked_members", "invisible_forks",
        "fences", "rejoined_fenced", "rejoined_rolled_back", "rejoined_retired", "fork_segments_seen",
        "orphan_or_evidence_segments", "checkpoints", "custody_accepted", "custody_released", "segments_pruned",
        "ckpts_removed", "ckpt_gap_filled", "ckpt_republished", "ckpt_unverified", "ops_dropped_by_compaction",
        "prunes_checked", "prune_on_stale_receipt_of_lost_device", "digest_mismatch_exchanges", "own_republished",
        "peer_republished", "duplicate_segment", "chain_break_refused", "gap_waiting", "wire_refused_trailer",
        "own_segments_recovered", "file_exclusions", "folder_exclusions", "act_placeholder", "act_cleaner",
        "carrier_conflict_files", "carrier_conflicts_imported", "carrier_adapter_events", "carrier_adapter_rename_paired",
        "adapter_delete_was_move", "adapter_delete_already_logged", "adapter_mass_reviews", "suspect_bytes_held",
        "missing_cleared_by_return", "delete_via_engine", "delete_via_plugin", "delete_via_adapter",
        "delete_via_review", "delete_via_observed", "unknown_base_values", "stale_buffer_saves",
        "act_stale_plugin", "asset_hydrated", "asset_fetch_rejected", "asset_fetch_missing", "objects_torn_uploads",
        "objects_lost", "objects_repairs", "conflict_from_named", "conflict_from_omitted", "act_revoke",
        "written_not_received_unflushed", "written_not_received_rollback", "written_not_received_device_loss",
        "written_not_received_copied_over", "lost_written_not_received", "double_fault_ops", "double_fault_losses",
        "double_fault_revocations", "overwritten_before_any_engine_saw_it", "values_only_in_local_version_retention",
        "lost_by_cleaner_before_any_engine_imported", "orphan_asset_twin_after_lost_create",
        "asset_blob_unrecoverable_never_uploaded", "asset_blob_unrecoverable_held_by_lost_state",
        "exclusion_kept_unsynced_local"]


def summary(per, key):
    xs = [p[key] for p in per]
    return f"mean {statistics.mean(xs):.2f}, median {statistics.median(xs):g}, max {max(xs)}"


class Random(unittest.TestCase):
    def test_a_design(self):
        tot = 0
        for mode in ("managed", "carrier"):
            r = H.run_many(N, mode, seed0=0)
            tot += r["histories"]
            s = r["stats"]
            ex = {k: s.get(k, 0) for k in KEYS if s.get(k)}
            note(f"{mode}: {r['histories']} histories, violating {r['violating']} {r['violations']}, max settle "
                 f"rounds {r['max_rounds']}. Exercised: {json.dumps(ex)}")
            self.assertEqual(r["violating"], 0, r["examples"])
            per = r["per"]
            if mode == "carrier":
                for ad in (False, True):
                    sub = [p for p in per if p["adapter"] == ad]
                    fd = sum(p["finder_deleted"] for p in sub)
                    note(f"R13 cost, carrier mode, adapter {ad}, {len(sub)} histories: absence review items to answer "
                         f"per history {summary(sub, 'absence_reviews')} (raised on devices {summary(sub, 'absence_raised')}); "
                         f"person actions {summary(sub, 'person_actions')}; confirmed deletes "
                         f"{sum(p['confirmed'] for p in sub)}, dismissed {sum(p['dismissed'] for p in sub)}, "
                         f"'came back' kept deleted {sum(p['kept_deleted'] for p in sub)}, adapter deletes "
                         f"{sum(p['adapter_deletes'] for p in sub)}, records deleted in Finder {fd}; "
                         f"absence items per Finder-deleted record "
                         f"{sum(p['absence_reviews'] for p in sub) / max(1, fd):.2f}; histories needing no action "
                         f"{sum(1 for p in sub if p['person_actions'] == 0)}")
            else:
                ub = sum(p["unknown_base"] for p in per)
                ee = sum(p["edits_ext"] for p in per)
                note(f"managed cost: non-integrated edits {ee}, logged without a base (kept as siblings) {ub}; "
                     f"conflict review items per history {summary(per, 'conflicts')}; absence reviews {summary(per, 'absence_reviews')}")
        note(f"total random histories, design rules: {tot}, 0 violations")

    def test_b_ablations(self):
        abl = [("fence", False), ("lock_check", False), ("custody_gate", False), ("known_base", "heuristic"),
               ("known_base", "r7"), ("observed_ctx", False), ("state_marker", False), ("peer_repair", False)]
        for f, val in abl:
            for mode in ("managed", "carrier"):
                if f in ("known_base", "observed_ctx") and mode == "carrier":
                    continue
                r = H.run_many(N_ABL, mode, dict(M.DESIGN, **{f: val}), seed0=50_000)
                note(f"ablation {f}={val} {mode}: {r['violating']}/{N_ABL} violate {r['violations']}")


if __name__ == "__main__":
    unittest.main(verbosity=1, exit=False)
