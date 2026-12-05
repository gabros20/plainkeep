import unittest

from d1_write import CheckedWriter, Precondition, Request, Store, Target, byte_sha256, note, record_id


def fixture(*, instance_observable=True):
    store = Store(instance_observable=instance_observable)
    original = note("Plan", "old body\n", "pk_plan")
    store.add_file("notes/plan.md", original)
    return store, CheckedWriter(store), original


def update(store, request_id="r1", *, target=None, payload=None, semantic_revision="sem-1",
           closed_receipt=None):
    target = target or Target.file_id("pk_plan", "notes/plan.md")
    payload = payload if payload is not None else note("Plan", "new body\n", "pk_plan")
    return Request.replace(store, request_id, target, payload,
                          semantic_revision=semantic_revision, closed_receipt=closed_receipt)


class CheckedCommit(unittest.TestCase):
    def test_unique_id_commits_and_receipt_echoes_checked_fields(self):
        store, writer, _ = fixture()
        request = update(store)
        receipt = writer.commit(request)
        self.assertEqual(receipt["status"], "applied")
        self.assertEqual(receipt["store"], "file")
        self.assertEqual(receipt["owner"], {"kind": "bridge", "epoch": 1})
        self.assertEqual(receipt["precondition"]["byte_sha256"], byte_sha256(note("Plan", "old body\n", "pk_plan")))
        self.assertEqual(receipt["committed_byte_sha256"], byte_sha256(store.files["notes/plan.md"].data))
        self.assertEqual(receipt["observed"]["id"], "pk_plan")
        self.assertEqual(len(store.commit_writes), 1)

    def test_same_request_id_retries_as_receipt_without_duplicate_write(self):
        store, writer, _ = fixture()
        request = update(store)
        first = writer.commit(request)
        replay = writer.commit(request)
        self.assertEqual(first["status"], "applied")
        self.assertTrue(replay["replayed"])
        self.assertEqual(len(store.commit_writes), 1)

    def test_request_id_cannot_be_reused_for_another_payload(self):
        store, writer, _ = fixture()
        request = update(store)
        writer.commit(request)
        reused = Request(request.request_id, request.target, request.operation,
                         note("Plan", "different\n", "pk_plan"), request.precondition,
                         request.owner, request.semantic_revision)
        receipt = writer.commit(reused)
        self.assertEqual((receipt["status"], receipt["reason"]), ("refused", "idempotency-key-reused"))
        self.assertEqual(len(store.commit_writes), 1)

    def test_same_bytes_new_instance_is_not_the_same_read_precondition(self):
        store, writer, original = fixture()
        request = update(store)
        store.external_replace("notes/plan.md", original)
        receipt = writer.commit(request)
        self.assertEqual((receipt["status"], receipt["reason"]), ("refused", "file-instance-mismatch"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_semantic_revision_does_not_authorize_changed_bytes(self):
        store, writer, _ = fixture()
        before = note("Plan", "line\n", "pk_plan")
        after = note("Plan", "line\r\n", "pk_plan")
        store.external_replace("notes/plan.md", before)
        request = update(store, semantic_revision="same-semantic-revision")
        store.external_replace("notes/plan.md", after)
        self.assertEqual(request.semantic_revision, "same-semantic-revision")
        self.assertNotEqual(request.precondition.byte_sha256, byte_sha256(after))
        receipt = writer.commit(request)
        self.assertEqual((receipt["status"], receipt["reason"]), ("refused", "byte-precondition-mismatch"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_changed_id_does_not_fall_back_to_the_old_path(self):
        store, writer, _ = fixture()
        request = update(store)
        store.external_replace("notes/plan.md", note("Plan", "old body\n", "pk_other"))
        receipt = writer.commit(request)
        self.assertEqual((receipt["status"], receipt["reason"]), ("refused", "target-id-missing"))
        self.assertEqual(record_id(store.files["notes/plan.md"].data), ("one", "pk_other"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_contested_id_is_held_and_never_written(self):
        for target_mode in ("id", "path"):
            with self.subTest(target_mode=target_mode):
                store, writer, _ = fixture()
                target = (Target.file_id("pk_plan", "notes/plan.md") if target_mode == "id" else
                          Target.file_path("notes/plan.md", one_operation=True))
                request = update(store, target=target)
                store.add_file("archive/copy.md", store.files["notes/plan.md"].data)
                receipt = writer.commit(request)
                self.assertEqual((receipt["status"], receipt["reason"]), ("proposal", "id-contested"))
                self.assertEqual(len(store.commit_writes), 0)

    def test_feature_held_id_proposes_even_when_only_one_header_is_present(self):
        store, writer, _ = fixture()
        request = update(store)
        store.held_ids.add("pk_plan")
        receipt = writer.commit(request)
        self.assertEqual((receipt["status"], receipt["reason"]), ("proposal", "id-held"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_id_target_re_resolves_after_native_move(self):
        store, writer, _ = fixture()
        request = update(store)
        store.move_file("notes/plan.md", "archive/plan.md", actor="bridge", cause="native-move")
        receipt = writer.commit(request)
        self.assertEqual(receipt["status"], "applied")
        self.assertEqual(receipt["observed"]["path"], "archive/plan.md")
        self.assertNotIn("notes/plan.md", store.files)
        self.assertEqual(len(store.commit_writes), 1)

    def test_one_operation_path_does_not_hit_byte_identical_replacement(self):
        store = Store()
        original = note("Untitled", "\n")
        store.add_file("Untitled.md", original)
        writer = CheckedWriter(store)
        request = Request.replace(store, "path-1", Target.file_path("Untitled.md", one_operation=True),
                                  note("Untitled", "changed\n"))
        store.move_file("Untitled.md", "archive/Untitled.md", actor="bridge", cause="native-move")
        store.add_file("Untitled.md", original)
        receipt = writer.commit(request)
        self.assertEqual((receipt["status"], receipt["reason"]), ("refused", "file-instance-mismatch"))
        self.assertEqual(store.files["Untitled.md"].data, original)
        self.assertEqual(len(store.commit_writes), 0)

    def test_unscoped_path_is_refused(self):
        store, writer, _ = fixture()
        file = store.files["notes/plan.md"]
        request = Request("unscoped-path", Target.file_path("notes/plan.md", one_operation=False),
                          "replace", note("Plan", "new body\n", "pk_plan"),
                          Precondition(byte_sha256(file.data), file.instance), store.owner_claim())
        receipt = writer.commit(request)
        self.assertEqual((receipt["status"], receipt["reason"]), ("refused", "path-target-not-one-operation"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_unobservable_instance_with_unidentified_path_becomes_proposal(self):
        store = Store(instance_observable=False)
        original = note("Plan", "old body\n")
        store.add_file("notes/plan.md", original)
        writer = CheckedWriter(store)
        request = Request.replace(store, "path-unobservable",
                                  Target.file_path("notes/plan.md", one_operation=True),
                                  note("Plan", "new body\n"), semantic_revision="sem-1")
        store.external_replace("notes/plan.md", original)
        receipt = writer.commit(request)
        self.assertEqual((receipt["status"], receipt["reason"]), ("proposal", "path-instance-unobservable"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_missing_fresh_id_is_refused_but_stale_index_is_proposal(self):
        store, writer, _ = fixture()
        request = update(store)
        store.external_replace("notes/plan.md", note("Plan", "old body\n", "pk_other"))
        fresh = writer.commit(request)
        self.assertEqual((fresh["status"], fresh["reason"]), ("refused", "target-id-missing"))

        stale_store, stale_writer, _ = fixture()
        stale_request = update(stale_store)
        stale_store.external_replace("notes/plan.md", note("Plan", "old body\n", "pk_other"))
        stale_store.index_fresh = False
        stale = stale_writer.commit(stale_request)
        self.assertEqual((stale["status"], stale["reason"]), ("proposal", "target-index-not-fresh"))
        self.assertEqual(len(store.commit_writes) + len(stale_store.commit_writes), 0)

    def test_bridge_unavailability_states_propose_without_engine_fallback(self):
        for state in ("refused", "timeout", "disabled", "stale-workspace", "unknown"):
            with self.subTest(state=state):
                store, writer, _ = fixture()
                request = update(store)
                store.set_bridge_state(state)
                receipt = writer.commit(request)
                self.assertEqual(receipt["status"], "proposal")
                self.assertEqual(len(store.commit_writes), 0)

    def test_lease_change_before_commit_proposes(self):
        store, writer, _ = fixture()
        request = update(store)
        store.change_lease("bridge", bridge_state="active", editor_open=True)
        receipt = writer.commit(request)
        self.assertEqual((receipt["status"], receipt["reason"]), ("proposal", "owner-or-lease-changed"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_lease_is_rechecked_at_publish(self):
        store, writer, _ = fixture()
        request = update(store)
        receipt = writer.commit(request, before_publish=lambda current: current.change_lease(
            "bridge", bridge_state="active", editor_open=True))
        self.assertEqual((receipt["status"], receipt["reason"]), ("proposal", "owner-or-lease-changed"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_active_views_are_saved_before_commit(self):
        store, writer, _ = fixture()
        store.add_view("desktop", "notes/plan.md")
        store.add_view("second-pane", "notes/plan.md")
        receipt = writer.commit(update(store))
        self.assertEqual(receipt["status"], "applied")
        self.assertEqual(len(store.commit_writes), 1)
        self.assertFalse(any(event["cause"] == "save-open-view" for event in store.audit))

    def test_dirty_active_view_is_kept_and_stale_edit_is_refused(self):
        store, writer, _ = fixture()
        dirty = note("Plan", "person typed\n", "pk_plan")
        store.add_view("desktop", "notes/plan.md", buffer=dirty)
        receipt = writer.commit(update(store))
        self.assertEqual((receipt["status"], receipt["reason"]), ("refused", "byte-precondition-mismatch"))
        self.assertEqual(store.files["notes/plan.md"].data, dirty)
        self.assertTrue(any(event["cause"] == "save-open-view" for event in store.audit))
        self.assertEqual(len(store.commit_writes), 0)

    def test_silent_registered_view_host_proposes(self):
        store, writer, _ = fixture()
        store.add_view("desktop", "notes/plan.md")
        store.add_view("second-host", "notes/plan.md", responds=False)
        receipt = writer.commit(update(store))
        self.assertEqual((receipt["status"], receipt["reason"]), ("proposal", "view-host-unresponsive"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_verified_fresh_closed_host_receipt_allows_engine_custody(self):
        store, writer, _ = fixture()
        closed = store.close_and_transfer()
        request = update(store, closed_receipt=closed)
        receipt = writer.commit(request)
        self.assertEqual(receipt["status"], "applied")
        self.assertEqual(receipt["owner"], {"kind": "engine", "epoch": store.lease.epoch})
        self.assertEqual(store.commit_writes[0]["actor"], "engine")

    def test_reopen_invalidates_closed_receipt_and_forces_bridge_route(self):
        store, writer, _ = fixture()
        closed = store.close_and_transfer()
        request = update(store, closed_receipt=closed)
        store.reopen_bridge()
        receipt = writer.commit(request)
        self.assertEqual(receipt["status"], "proposal")
        self.assertEqual(len(store.commit_writes), 0)

    def test_missing_or_wrong_scope_closed_evidence_proposes(self):
        store, writer, _ = fixture()
        store.change_lease("engine", bridge_state="closed", editor_open=False)
        without = update(store)
        self.assertEqual(writer.commit(without)["status"], "proposal")

        store2, writer2, _ = fixture()
        closed = store2.close_and_transfer()
        wrong_scope = type(closed)(closed.vault_id, "other-context", closed.lease_epoch,
                                   closed.session_generation, closed.evidence_id)
        request = update(store2, closed_receipt=wrong_scope)
        receipt = writer2.commit(request)
        self.assertEqual((receipt["status"], receipt["reason"]),
                         ("proposal", "closed-host-evidence-unverified"))
        self.assertEqual(len(store2.commit_writes), 0)

    def test_adapter_without_closed_state_capability_cannot_fall_back_to_engine(self):
        store = Store(closed_evidence_capable=False)
        store.add_file("notes/plan.md", note("Plan", "old body\n", "pk_plan"))
        writer = CheckedWriter(store)
        store.change_lease("engine", bridge_state="closed", editor_open=False)
        request = update(store, closed_receipt=None)
        receipt = writer.commit(request)
        self.assertEqual((receipt["status"], receipt["reason"]),
                         ("proposal", "closed-host-evidence-unverified"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_create_writes_complete_payload_and_id_in_first_write(self):
        store = Store()
        writer = CheckedWriter(store)
        payload = note("Task", "initial\n", "pk_task")
        request = Request.create(store, "create-1", "tasks/task.md", payload, required_id=True)
        receipt = writer.commit(request)
        self.assertEqual(receipt["status"], "applied")
        self.assertEqual(store.files["tasks/task.md"].data, payload)
        self.assertEqual(record_id(store.files["tasks/task.md"].data), ("one", "pk_task"))
        self.assertEqual(len(store.commit_writes), 1)

    def test_create_refuses_occupied_path_even_when_bytes_match(self):
        store = Store()
        payload = note("Task", "initial\n", "pk_task")
        store.add_file("tasks/task.md", payload)
        writer = CheckedWriter(store)
        receipt = writer.commit(Request.create(store, "create-occupied", "tasks/task.md", payload,
                                               required_id=True))
        self.assertEqual((receipt["status"], receipt["reason"]), ("refused", "destination-occupied"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_create_refuses_missing_or_existing_id_in_initial_payload(self):
        store = Store()
        writer = CheckedWriter(store)
        missing = writer.commit(Request.create(store, "create-missing-id", "tasks/no-id.md",
                                               note("Task", "initial\n"), required_id=True))
        self.assertEqual((missing["status"], missing["reason"]),
                         ("refused", "id-required-in-initial-payload"))
        store.add_file("tasks/existing.md", note("Existing", "x\n", "pk_task"))
        duplicate = writer.commit(Request.create(store, "create-duplicate-id", "tasks/new.md",
                                                 note("Task", "initial\n", "pk_task"), required_id=True))
        self.assertEqual((duplicate["status"], duplicate["reason"]), ("refused", "id-already-present"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_path_collision_with_row_does_not_fall_back_to_file_or_create(self):
        store = Store()
        store.rows.add("tasks/task.md")
        writer = CheckedWriter(store)
        receipt = writer.commit(Request.create(store, "row-path-collision", "tasks/task.md",
                                               note("Task", "initial\n", "pk_task"), required_id=True))
        self.assertEqual((receipt["status"], receipt["reason"]), ("refused", "destination-occupied"))
        row_target = Request("row-1", Target.row_id("row-1"), "replace", b"x",
                             Precondition(),
                             store.owner_claim())
        row_receipt = writer.commit(row_target)
        self.assertEqual((row_receipt["status"], row_receipt["reason"]),
                         ("proposal", "row-target-requires-shared-commit-coordinator"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_native_rename_owns_inbound_rewrite_and_stales_competing_engine_edit(self):
        store, writer, _ = fixture()
        store.add_file("notes/links.md", note("Links", "See [[plan]]\n", "pk_links"))
        competing = Request.replace(store, "competing-engine-edit", Target.file_id("pk_links", "notes/links.md"),
                                    note("Links", "See [[plan]]\nengine annotation\n", "pk_links"))
        rewritten = store.native_rename("notes/plan.md", "notes/renamed.md", "pk_plan")
        self.assertEqual(rewritten, ["notes/links.md"])
        self.assertIn(b"[[renamed]]", store.files["notes/links.md"].data)
        host_events = [event for event in store.audit
                       if event["cause"] == "native-rename-inbound-link-rewrite"]
        self.assertEqual(len(host_events), 1)
        self.assertEqual(host_events[0]["actor"], "bridge")
        receipt = writer.commit(competing)
        self.assertEqual((receipt["status"], receipt["reason"]), ("refused", "byte-precondition-mismatch"))
        self.assertEqual(store.files["notes/links.md"].data, note("Links", "See [[renamed]]\n", "pk_links"))
        self.assertEqual(len(store.commit_writes), 0)

    def test_deliberate_reread_retry_commits_current_base_once(self):
        store, writer, _ = fixture()
        stale = update(store, request_id="old-request")
        store.external_replace("notes/plan.md", note("Plan", "person edit\n", "pk_plan"))
        first = writer.commit(stale)
        self.assertEqual(first["reason"], "byte-precondition-mismatch")
        retry = update(store, request_id="new-request", payload=note("Plan", "person edit\nplus safe change\n", "pk_plan"))
        second = writer.commit(retry)
        self.assertEqual(second["status"], "applied")
        self.assertEqual(len(store.commit_writes), 1)
        self.assertEqual(store.files["notes/plan.md"].data,
                         note("Plan", "person edit\nplus safe change\n", "pk_plan"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
