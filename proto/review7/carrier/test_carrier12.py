"""D6 checks for the PKF 0.12 carrier identity and delivery proposal."""
import random
import json
import unittest

import carrier12 as c


def make_pair(name="peer"):
    p = c.IdentityPeer(name, attention_scans=4)
    ident = "pk_record_one"
    p.files["Record.md"] = c.FileValue(ident, "# Record\nbody", "inode-a")
    p.scan()
    return p, ident


class IdentityLifecycle(unittest.TestCase):
    def test_observed_duplicate_stays_held_after_one_copy_disappears(self):
        p, ident = make_pair()
        original = p.files["Record.md"]
        p.files["Record copy.md"] = c.FileValue(ident, original.body, "inode-b")
        events = p.scan()
        self.assertEqual(len(events), 1)
        self.assertEqual(p.resolve(ident), ("held-contested", None))
        self.assertNotIn(ident, p.attention)  # queue timing has no effect on the immediate hold
        for _ in range(4):
            p.scan()
        self.assertIn(ident, p.attention)
        del p.files["Record.md"]
        p.scan()
        self.assertEqual(p.local_status("Record.md"), "missing")
        self.assertEqual(p.resolve(ident), ("held-contested", None))
        self.assertEqual(p.tombstones, [])
        self.assertEqual(p.scan_mutations, 0)

    def test_unobserved_copy_delete_keeps_surviving_header_identity(self):
        p, ident = make_pair()
        original = p.files["Record.md"]
        p.files["Record copy.md"] = c.FileValue(ident, original.body, "inode-copy")
        del p.files["Record.md"]  # no scan ever observed both paths
        p.scan()
        self.assertNotIn(ident, p.conflicts)
        self.assertEqual(p.resolve(ident), ("ok", "Record copy.md"))

    def test_local_missing_is_not_global_removal_and_placeholder_is_unavailable(self):
        a, ident = make_pair("A")
        b = c.IdentityPeer("B")
        b.files["Record.md"] = c.FileValue(ident, "# Record\nbody", "inode-b")
        b.scan()
        del a.files["Record.md"]
        a.scan()
        self.assertEqual(a.local_status("Record.md"), "missing")
        self.assertEqual(a.resolve(ident), ("missing", None))
        self.assertEqual(b.resolve(ident), ("ok", "Record.md"))
        self.assertEqual(a.tombstones, [])

        q, other = make_pair("Q")
        old = q.files["Record.md"]
        q.files["Record.md"] = c.FileValue(other, old.body, old.instance, available=False, metadata=old.metadata)
        q.scan()
        self.assertEqual(q.local_status("Record.md"), "unavailable")
        self.assertEqual(q.resolve(other), ("pending-unavailable", None))
        self.assertEqual(q.tombstones, [])

    def test_placeholder_remembered_id_holds_but_cannot_create_shared_contest(self):
        hydrated, ident = make_pair("hydrated")
        hydrated.files["Record copy.md"] = c.FileValue(ident, hydrated.files["Record.md"].body, "inode-copy")
        event = hydrated.scan()
        self.assertEqual(len(event), 1)
        self.assertEqual(event[0]["kind"], "contest")
        self.assertEqual({x["path"] for x in event[0]["observed"]}, {"Record.md", "Record copy.md"})

        placeholder, ident = make_pair("placeholder")
        old = placeholder.files["Record.md"]
        placeholder.files["Record copy.md"] = c.FileValue(ident, old.body, "inode-copy")
        placeholder.files["Record.md"] = c.FileValue(
            ident, old.body, old.instance, available=False, metadata=old.metadata
        )
        events = placeholder.scan()
        self.assertEqual(events, [])
        self.assertNotIn(ident, placeholder.conflicts)
        self.assertEqual(placeholder.resolve(ident), ("pending-unavailable", None))

    def test_changed_placeholder_metadata_drops_identity_knowledge_without_tombstone(self):
        p, ident = make_pair()
        old = p.files["Record.md"]
        p.files["Record.md"] = c.FileValue(ident, old.body, old.instance, available=False, metadata="meta-2")
        p.scan()
        self.assertEqual(p.local_status("Record.md"), "unavailable")
        self.assertEqual(p.resolve(ident), ("pending-unavailable", None))
        self.assertEqual(p.tombstones, [])

    def test_managed_admission_and_delete_are_explicit(self):
        p, ident = make_pair()
        self.assertIsNone(p.explicit_delete([ident], explicit=True))
        with self.assertRaises(ValueError):
            p.admit_managed("profile-1", [ident], explicit=False)
        p.admit_managed("profile-1", [ident], explicit=True)
        outside = "pk_aaaaaaaaaaaaaaaaaaaa"
        p.files["Other.md"] = c.FileValue(outside, "# Other", "inode-other")
        p.scan()
        self.assertIsNone(p.explicit_delete([outside], explicit=True))
        outside_op = c.make_operation("other-member", 1, "explicit-delete", ids=[outside])
        p.receive_op(outside_op)
        self.assertNotIn(outside, p.deleted_ids)
        self.assertEqual(p.tombstones, [])
        original = p.files["Record.md"]
        p.files["Record.md"] = c.FileValue(
            ident, original.body, original.instance, available=False, metadata=original.metadata
        )
        p.scan()
        self.assertEqual(p.tombstones, [])
        p.files["Record.md"] = original
        p.scan()
        del p.files["Record.md"]
        p.scan()
        self.assertEqual(p.tombstones, [])
        p.explicit_delete([ident], explicit=True)
        self.assertEqual(len(p.tombstones), 1)
        self.assertEqual(p.resolve(ident), ("deleted", None))

    def test_similarity_and_hidden_versions_are_repair_evidence_only(self):
        p, ident = make_pair()
        p.files["Record copy.md"] = c.FileValue(ident, p.files["Record.md"].body, "inode-copy")
        p.scan()
        p.add_repair_evidence("similarity", "Record copy.md", "0.99 shared body")
        p.add_repair_evidence("hidden-version", "Record.md", "different header in hidden version")
        self.assertEqual(len(p.repair_evidence), 2)
        self.assertEqual(p.resolve(ident), ("held-contested", None))

    def test_header_write_uses_exact_host_precondition(self):
        p, _ = make_pair()
        observed = p.files["Record.md"]
        p.files["Record.md"] = c.FileValue(observed.record_id, observed.body + " edited", "inode-a")
        with self.assertRaises(c.PreconditionFailed):
            c.checked_header_change("Record.md", p.files["Record.md"], observed, "pk_new")

    def test_resolution_header_arrival_orders_and_idempotence(self):
        source, ident, before, after, resolution = c.fixed_resolution_fixture()
        event = source.events[0]
        op1 = c.make_operation("member-a", 1, "contest", source_id=ident, observed=event["observed"])
        op2 = c.make_operation("member-a", 2, "resolve", resolution=resolution)

        # Header edit first: the prior observed duplicate remains held until the explicit log intent arrives.
        source.files = dict(after)
        source.scan()
        self.assertEqual(source.resolve(ident), ("held-contested", None))
        source.receive_op(op2)
        self.assertEqual(source.resolve(ident), ("ok", "Project.md"))
        self.assertEqual(source.resolve("pk_split_record"), ("ok", "Project copy.md"))
        source.receive_op(op2)
        self.assertEqual(source.resolve(ident), ("ok", "Project.md"))

        # Log intent first: it stays pending and writes no Markdown until the exact post-header state arrives.
        peer = c.IdentityPeer("log-first")
        peer.receive_op(op1)
        peer.receive_op(op2)
        self.assertEqual(peer.resolve(ident), ("held-resolving", None))
        peer.files = dict(before)
        peer.scan()
        self.assertEqual(peer.resolve(ident), ("held-resolving", None))
        peer.files = dict(after)
        peer.scan()
        self.assertEqual(peer.resolve(ident), ("ok", "Project.md"))
        self.assertEqual(peer.scan_mutations, 0)

    def test_resolution_does_not_match_a_reused_path_with_different_bytes(self):
        source, ident, _before, after, resolution = c.fixed_resolution_fixture()
        event = source.events[0]
        peer = c.IdentityPeer("reused-path")
        peer.receive_op(c.make_operation("member-a", 1, "contest", source_id=ident, observed=event["observed"]))
        peer.receive_op(c.make_operation("member-a", 2, "resolve", resolution=resolution))
        reused = dict(after)
        split = reused["Project copy.md"]
        reused["Project copy.md"] = c.FileValue(split.record_id, "# Unrelated new note", "new-instance")
        peer.files = reused
        peer.scan()
        self.assertEqual(peer.resolve(ident), ("held-resolving", None))
        self.assertNotIn(ident, peer.resolutions)

    def test_reference_to_split_candidate_waits_for_reference_specific_repair(self):
        source = c.IdentityPeer("source")
        ident = "pk_conflicted_record"
        source.files["Project copy.md"] = c.FileValue(ident, "# Project\noriginal", "instance-B")
        source.scan()
        split_ref = source.save_reference(ident, "Project copy.md")
        id_only_ref = source.save_reference(ident)
        source.files["Project.md"] = c.FileValue(ident, "# Project\noriginal", "instance-A")
        before = dict(source.files)
        contest_events = source.scan()
        self.assertEqual(len(contest_events), 1)
        after = dict(before)
        after["Project.md"] = source.files["Project.md"]
        after["Project copy.md"], _receipt = c.checked_header_change(
            "Project copy.md", before["Project copy.md"], before["Project copy.md"], "pk_split_record"
        )
        resolution = c.make_resolution(ident, before, after, "Project.md")
        source.files = dict(after)
        source.receive_op(c.make_operation("member-a", 2, "resolve", resolution=resolution))
        source.scan()
        self.assertEqual(source.resolve(ident), ("ok", "Project.md"))
        self.assertEqual(source.reference_status(id_only_ref), ("ok", "Project.md"))
        self.assertEqual(source.reference_status(split_ref), ("held-reference-repair", None))
        repair = source.repair_reference(split_ref, "pk_split_record", explicit=True)
        self.assertEqual(repair["old_id"], ident)
        self.assertEqual(source.reference_status(split_ref), ("ok", "Project copy.md"))

    def test_conflicting_pending_resolutions_stay_held_in_either_arrival_order(self):
        source, ident, before, after_a, resolution_a = c.fixed_resolution_fixture()
        after_b = dict(before)
        after_b["Project copy.md"], _receipt = c.checked_header_change(
            "Project copy.md", before["Project copy.md"], before["Project copy.md"], "pk_other_split"
        )
        resolution_b = c.make_resolution(ident, before, after_b, "Project.md")
        contest = source.events[0]
        contest_op = c.make_operation("member-a", 1, "contest", source_id=ident, observed=contest["observed"])
        op_a = c.make_operation("member-a", 2, "resolve", resolution=resolution_a)
        op_b = c.make_operation("member-b", 2, "resolve", resolution=resolution_b)

        outcomes = []
        for ordered in ((op_a, op_b), (op_b, op_a)):
            peer = c.IdentityPeer("concurrent-resolution")
            peer.receive_op(contest_op)
            for op in ordered:
                peer.receive_op(op)
            peer.files = dict(after_a)
            peer.scan()
            outcomes.append(peer.resolve(ident))
            self.assertNotIn(ident, peer.resolutions)
            self.assertEqual(len(peer.resolution_conflicts[ident]), 2)
        self.assertEqual(outcomes, [("held-resolution-conflict", None)] * 2)

    def test_late_unlisted_duplicate_reopens_a_resolved_identity(self):
        source, ident, _before, after, resolution = c.fixed_resolution_fixture()
        source.files = dict(after)
        source.receive_op(c.make_operation("member-a", 2, "resolve", resolution=resolution))
        source.scan()
        self.assertEqual(source.resolve(ident), ("ok", "Project.md"))
        source.files["Late copy.md"] = c.FileValue(ident, "# Late copy", "late-instance")
        source.scan()
        self.assertEqual(source.resolve(ident), ("held-contested", None))


class FreshPeerReplay(unittest.TestCase):
    def test_checkpoint_rebuild_with_torn_late_duplicate_segments_row_and_resolution(self):
        source, ident, _before, after, resolution = c.fixed_resolution_fixture()
        contest = source.events[0]
        op1 = c.make_operation("member-a", 1, "contest", source_id=ident, observed=contest["observed"])
        publisher = c.Replica(source)
        publisher.receive_segment(c.encode_segment([op1]))
        checkpoint = publisher.checkpoint()

        row = c.make_operation("member-a", 2, "row", row="invoice-7", field="target_id", value=ident)
        resolve = c.make_operation("member-a", 3, "resolve", resolution=resolution)
        seg2 = c.encode_segment([row])
        seg3 = c.encode_segment([resolve])
        torn2 = c.corrupt_segment(seg2)

        def rebuilt(name):
            peer = c.IdentityPeer(name)
            replica = c.Replica(peer)
            replica.load_checkpoint(checkpoint)
            self.assertEqual(peer.resolve(ident), ("held-contested", None))
            self.assertTrue(replica.receive_segment(seg3))       # sequence 3 waits for sequence 2
            self.assertEqual(replica.cursor, 1)
            self.assertFalse(replica.receive_segment(torn2))    # torn segment cannot advance the cursor
            self.assertTrue(replica.receive_segment(seg3))       # duplicate pending op has no effect
            self.assertTrue(replica.receive_segment(seg2))
            self.assertEqual(replica.cursor, 3)
            self.assertEqual(replica.table["invoice-7"]["target_id"], ident)
            self.assertEqual(replica.effects["row"], 1)
            self.assertEqual(replica.effects["resolve"], 1)
            self.assertEqual(peer.resolve(ident), ("held-resolving", None))
            peer.files = dict(after)                             # Markdown arrives after feature log
            peer.scan()
            self.assertEqual(peer.resolve(ident), ("ok", "Project.md"))
            self.assertEqual(peer.resolve("pk_split_record"), ("ok", "Project copy.md"))
            return replica

        first = rebuilt("fresh-1")
        restarted = rebuilt("fresh-after-restart")
        self.assertEqual(first.table, restarted.table)
        self.assertEqual(first.effects, restarted.effects)
        self.assertEqual(first.identity.resolutions, restarted.identity.resolutions)
        self.assertGreaterEqual(first.duplicates, 1)
        self.assertEqual(first.rejected, 1)
        self.assertEqual(first.identity.scan_mutations, 0)


class RandomizedLifecycle(unittest.TestCase):
    def test_300_seeded_abstract_carrier_histories(self):
        carriers = ("syncthing", "dropbox", "obsidian-copy", "obsidian-merge", "icloud", "git")
        totals = {"histories": 0, "observed_duplicate_holds": 0, "unobserved_copy_delete": 0,
                  "silent_retargets_outside_exception": 0, "tombstones_from_absence": 0,
                  "scan_mutations": 0}
        for carrier_index, carrier in enumerate(carriers):
            for seed in range(1, 51):
                rng = random.Random(seed + 1000 * carrier_index)
                p = c.IdentityPeer(f"{carrier}-{seed}", attention_scans=rng.randint(2, 5))
                ident = f"pk_seed_{carrier_index}_{seed}"
                original = c.FileValue(ident, f"# Note\nseed {seed}", f"i-{carrier_index}-{seed}-a")
                p.files["Note.md"] = original
                p.scan()
                totals["histories"] += 1
                if seed % 2:
                    # An unobserved copy-delete is the documented identity-carry case.
                    p.files["Note copy.md"] = c.FileValue(ident, original.body, f"i-{carrier_index}-{seed}-b")
                    del p.files["Note.md"]
                    p.scan()
                    status, path = p.resolve(ident)
                    self.assertEqual((status, path), ("ok", "Note copy.md"), carrier)
                    totals["unobserved_copy_delete"] += 1
                else:
                    p.files["Note copy.md"] = c.FileValue(ident, original.body, f"i-{carrier_index}-{seed}-b")
                    p.scan()
                    pre_resolution = p.resolve(ident)
                    if pre_resolution != ("held-contested", None):
                        totals["silent_retargets_outside_exception"] += 1
                    self.assertEqual(pre_resolution, ("held-contested", None), carrier)
                    totals["observed_duplicate_holds"] += 1
                    for _ in range(rng.randrange(0, 7)):
                        p.scan()
                    before = dict(p.files)
                    changed, _receipt = c.checked_header_change(
                        "Note copy.md", before["Note copy.md"], before["Note copy.md"], f"pk_split_{seed}_{carrier_index}"
                    )
                    after = dict(before)
                    after["Note copy.md"] = changed
                    resolution = c.make_resolution(ident, before, after, "Note.md")
                    op = c.make_operation("person", seed, "resolve", resolution=resolution)
                    if rng.randrange(2):
                        p.receive_op(op)
                        self.assertEqual(p.resolve(ident)[0], "held-resolving", carrier)
                        p.files = after
                        p.scan()
                    else:
                        p.files = after
                        p.scan()
                        self.assertEqual(p.resolve(ident)[0], "held-contested", carrier)
                        p.receive_op(op)
                    old_result = p.resolve(ident)
                    split_result = p.resolve(f"pk_split_{seed}_{carrier_index}")
                    if old_result != ("ok", "Note.md") or split_result != ("ok", "Note copy.md"):
                        totals["silent_retargets_outside_exception"] += 1
                    self.assertEqual(old_result, ("ok", "Note.md"), carrier)
                    self.assertEqual(split_result, ("ok", "Note copy.md"), carrier)
                if p.tombstones:
                    totals["tombstones_from_absence"] += 1
                if p.scan_mutations:
                    totals["scan_mutations"] += 1
                self.assertEqual(p.tombstones, [])
                self.assertEqual(p.scan_mutations, 0)
        self.assertEqual(totals["histories"], 300)
        self.assertEqual(totals["observed_duplicate_holds"], 150)
        self.assertEqual(totals["unobserved_copy_delete"], 150)
        self.assertEqual(totals["silent_retargets_outside_exception"], 0)
        self.assertEqual(totals["tombstones_from_absence"], 0)
        self.assertEqual(totals["scan_mutations"], 0)
        print("MODEL_COUNTS " + json.dumps(totals, sort_keys=True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
