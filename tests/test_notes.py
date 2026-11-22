from pathlib import Path
import json
import os
import stat
import tempfile
import unittest
from unittest.mock import patch

from jumi_core.application import JumiApplication
from jumi_core.notes import ListNotesInput, SearchNotesInput

class NoteToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.notes = root / "notes"
        self.log = root / "actions.jsonl"
        self.app = JumiApplication(self.notes, self.log)

    def tearDown(self):
        self.app.close()
        self.tmp.cleanup()

    def create(self, note_id="meeting", title="Meeting", content="Discuss launch"):
        return self.app.run_note("create_note", {"note_id": note_id, "title": title, "content": content})

    def test_create_and_read_note_are_verified(self):
        created = self.create()
        self.assertEqual(created.status, "succeeded")
        self.assertEqual(created.permission.decision, "allow")
        self.assertEqual(created.verification["status"], "verified")
        read = self.app.run_note("read_note", {"note_id": "meeting"})
        self.assertEqual(read.status, "succeeded")
        self.assertEqual(read.execution["result"]["content"], "Discuss launch")
        self.assertEqual(read.verification["status"], "verified")
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(self.notes.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE((self.notes / "meeting.json").stat().st_mode), 0o600)

    def test_list_and_search_notes_are_deterministic(self):
        self.create("zeta", "Project Zeta", "roadmap and launch")
        self.create("alpha", "Project Alpha", "roadmap and launch")
        listed = self.app.run_note("list_notes", {})
        self.assertEqual(listed.status, "succeeded")
        self.assertEqual([n["note_id"] for n in listed.execution["result"]["notes"]], ["alpha", "zeta"])
        self.assertEqual(listed.verification["status"], "verified")
        searched = self.app.run_note("search_notes", {"query": "launch"})
        self.assertEqual(searched.status, "succeeded")
        self.assertEqual([n["note_id"] for n in searched.execution["result"]["notes"]], ["alpha", "zeta"])
        self.assertEqual(searched.verification["status"], "verified")

    def test_invalid_input_is_honest_failure(self):
        result = self.app.run_note("create_note", {"note_id": "bad"})
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "failed")
        self.assertEqual(result.verification["status"], "not_verified")
        result = self.app.run_note("search_notes", {"query": "   "})
        self.assertEqual(result.status, "failed")
        self.assertIn("must not be empty", result.execution["error"])

    def test_malformed_content_types_never_crash(self):
        for bad_content in (123, None, [], {"secret": "value"}):
            result = self.app.run_note("create_note", {"note_id": f"bad-{type(bad_content).__name__}", "title": "x", "content": bad_content})
            self.assertEqual(result.status, "failed")
            self.assertEqual(result.execution["status"], "failed")
            self.assertEqual(result.verification["status"], "not_verified")
        valid_string = self.create("valid-string", "Title", "plain string content")
        self.assertEqual(valid_string.status, "succeeded")

    def test_non_dictionary_arguments_never_crash(self):
        for arguments in (123, "secret argument", ["secret"], None):
            result = self.app.run_note("create_note", arguments)
            self.assertIn(result.status, {"failed", "blocked"})
            self.assertIsInstance(result.execution, dict)
            self.assertIsInstance(result.verification, dict)

    def test_unexpected_argument_types_are_rejected(self):
        cases = [
            ("read_note", {"note_id": 123}),
            ("read_note", {"note_id": ["meeting"]}),
            ("list_notes", {"unexpected": []}),
            ("search_notes", {"query": ["launch"]}),
            ("search_notes", {"query": None}),
        ]
        for operation, arguments in cases:
            result = self.app.run_note(operation, arguments)
            self.assertEqual(result.status, "failed")
            self.assertEqual(result.execution["status"], "failed")

    def test_path_traversal_and_unauthorized_path_are_rejected(self):
        for note_id in ("../escape", "..\\escape", "/tmp/escape", "nested/name"):
            result = self.create(note_id, "x", "y")
            self.assertEqual(result.status, "failed")
            self.assertIn("path", result.execution["error"])
        self.assertFalse((Path(self.tmp.name) / "escape.json").exists())

    def test_symlink_escape_is_rejected(self):
        outside = Path(self.tmp.name) / "outside.json"
        outside.write_text("{}", encoding="utf-8")
        link = self.notes / "link.json"
        link.symlink_to(outside)
        result = self.app.run_note("read_note", {"note_id": "link"})
        self.assertEqual(result.status, "failed")
        self.assertIn("path", result.execution["error"])

    def test_swapped_symlink_is_rejected_when_nofollow_is_supported(self):
        if not self.app.store._nofollow_supported or self.app.store._root_fd is None:
            self.skipTest("O_NOFOLLOW and pinned directory descriptors are unavailable")
        self.create("race", "Safe", "inside")
        outside = Path(self.tmp.name) / "outside-race.json"
        outside.write_text(json.dumps({"note_id": "race", "title": "Outside", "content": "secret", "created_at": "x", "updated_at": "x"}), encoding="utf-8")
        original_open = __import__("jumi_core.notes", fromlist=["os"]).os.open
        swapped = {"done": False}

        def swap_before_open(path, flags, *args, **kwargs):
            if path == "race.json" and not swapped["done"]:
                swapped["done"] = True
                (self.notes / "race.json").unlink()
                (self.notes / "race.json").symlink_to(outside)
            return original_open(path, flags, *args, **kwargs)

        with patch("jumi_core.notes.os.open", side_effect=swap_before_open):
            result = self.app.run_note("read_note", {"note_id": "race"})
        self.assertEqual(result.status, "failed")
        self.assertNotIn("secret", json.dumps(result.execution))

    def test_pinned_directory_descriptor_prevents_root_swap_write_escape(self):
        store = self.app.store
        if not store._dirfd_write_supported:
            self.skipTest("descriptor-relative create/link/unlink are unavailable")
        original_link = __import__("jumi_core.notes", fromlist=["os"]).os.link
        moved_root = Path(self.tmp.name) / "notes-pinned-original"
        outside_root = Path(self.tmp.name) / "outside"
        outside_root.mkdir()
        swapped = {"done": False}

        def swap_root_then_link(src, dst, *args, **kwargs):
            if not swapped["done"]:
                self.notes.rename(moved_root)
                self.notes.symlink_to(outside_root, target_is_directory=True)
                swapped["done"] = True
            return original_link(src, dst, *args, **kwargs)

        with patch("jumi_core.notes.os.link", side_effect=swap_root_then_link):
            result = self.create("pinned", "Pinned", "must stay in original root")

        self.assertEqual(result.status, "failed")
        self.assertTrue(result.execution.get("committed"))
        self.assertTrue((moved_root / "pinned.json").exists())
        self.assertFalse((outside_root / "pinned.json").exists())
        self.assertIn("read-after-write", result.execution["error"])

    def test_missing_note_is_reported(self):
        result = self.app.run_note("read_note", {"note_id": "missing"})
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "failed")
        self.assertIn("not found", result.execution["error"])

    def test_duplicate_creation_never_overwrites(self):
        self.create("same", "Original", "keep this")
        duplicate = self.create("same", "Changed", "do not overwrite")
        self.assertEqual(duplicate.status, "failed")
        self.assertIn("already exists", duplicate.execution["error"])
        read = self.app.run_note("read_note", {"note_id": "same"})
        self.assertEqual(read.execution["result"]["title"], "Original")
        self.assertEqual(read.execution["result"]["content"], "keep this")

    def test_atomic_write_failure_before_commit_leaves_no_final_note(self):
        with patch("jumi_core.notes.os.link", side_effect=OSError("injected link failure")):
            result = self.create("atomic-before", "Atomic", "must not appear partially")
        self.assertEqual(result.status, "failed")
        self.assertFalse(result.execution.get("committed", False))
        self.assertIn("atomically", result.execution["error"])
        self.assertFalse((self.notes / "atomic-before.json").exists())
        self.assertEqual(list(self.notes.glob("*.tmp")), [])

    def test_atomic_write_failure_after_commit_reports_committed_state(self):
        original_unlink = __import__("jumi_core.notes", fromlist=["os"]).os.unlink

        def fail_temp_cleanup(path, *args, **kwargs):
            if str(path).endswith(".tmp"):
                raise OSError("injected cleanup failure")
            return original_unlink(path, *args, **kwargs)

        with patch("jumi_core.notes.os.unlink", side_effect=fail_temp_cleanup):
            result = self.create("atomic-after", "Atomic", "committed content")
        self.assertEqual(result.status, "failed")
        self.assertTrue(result.execution.get("committed"))
        self.assertIn("committed", result.execution["error"])
        self.assertTrue((self.notes / "atomic-after.json").exists())
        self.assertEqual(self.app.run_note("read_note", {"note_id": "atomic-after"}).status, "succeeded")

    def test_malformed_stored_json_is_rejected(self):
        path = self.notes / "broken.json"
        path.write_text("{not-json", encoding="utf-8")
        result = self.app.run_note("read_note", {"note_id": "broken"})
        self.assertEqual(result.status, "failed")
        self.assertIn("malformed", result.execution["error"])

    def test_serialized_utf8_byte_limit_is_enforced_before_commit(self):
        # Character limits alone are insufficient for multi-byte UTF-8 text.
        result = self.create("oversized-bytes", "Title", "é" * 100_000)
        self.assertEqual(result.status, "failed")
        self.assertIn("byte storage limit", result.execution["error"])
        self.assertFalse((self.notes / "oversized-bytes.json").exists())
        self.assertEqual(list(self.notes.glob("*.tmp")), [])

    def test_lone_surrogate_unicode_is_rejected_without_temp_file(self):
        result = self.create("invalid-unicode", "Title", "\ud800")
        self.assertEqual(result.status, "failed")
        self.assertIn("invalid Unicode", result.execution["error"])
        self.assertFalse((self.notes / "invalid-unicode.json").exists())
        self.assertEqual(list(self.notes.glob("*.tmp")), [])

    def test_malformed_utf8_note_is_rejected(self):
        path = self.notes / "binary.json"
        path.write_bytes(b"\xff\xfe\x00")
        result = self.app.run_note("read_note", {"note_id": "binary"})
        self.assertEqual(result.status, "failed")
        self.assertIn("malformed", result.execution["error"])

    def test_stored_schema_requires_exact_fields_and_string_types(self):
        cases = [
            ({"note_id": "schema", "title": "T", "content": "C", "created_at": "x"}, "missing field"),
            ({"note_id": "schema", "title": "T", "content": "C", "created_at": "x", "updated_at": "x", "extra": "no"}, "extra field"),
            ({"note_id": "schema", "title": "T", "content": 3, "created_at": "x", "updated_at": "x"}, "wrong type"),
            ({"note_id": "bad/id", "title": "T", "content": "C", "created_at": "x", "updated_at": "x"}, "invalid id"),
        ]
        for raw, _label in cases:
            (self.notes / "schema.json").write_text(json.dumps(raw), encoding="utf-8")
            result = self.app.run_note("read_note", {"note_id": "schema"})
            self.assertEqual(result.status, "failed")
            self.assertIn("schema invalid", result.execution["error"])

    def test_stored_note_id_must_match_filename(self):
        raw = {"note_id": "other", "title": "T", "content": "C", "created_at": "x", "updated_at": "x"}
        (self.notes / "schema.json").write_text(json.dumps(raw), encoding="utf-8")
        result = self.app.run_note("read_note", {"note_id": "schema"})
        self.assertEqual(result.status, "failed")
        self.assertIn("match", result.execution["error"])

    def test_search_query_limit_matches_m0_schema(self):
        accepted = self.app.run_note("search_notes", {"query": "x" * 500})
        self.assertEqual(accepted.status, "succeeded")
        rejected = self.app.run_note("search_notes", {"query": "x" * 501})
        self.assertEqual(rejected.status, "failed")
        self.assertIn("exceeds", rejected.execution["error"])

    def test_note_count_limit_is_enforced(self):
        with patch.object(self.app.store, "MAX_NOTE_COUNT", 1):
            self.assertEqual(self.create("one").status, "succeeded")
            result = self.create("two")
        self.assertEqual(result.status, "failed")
        self.assertIn("count limit", result.execution["error"])

    def test_incomplete_list_is_not_verified(self):
        self.create("alpha", "Alpha", "one")
        self.create("beta", "Beta", "two")
        plan = self.app._plan("list_notes", {})
        full = self.app.store.as_dict(self.app.store.list(ListNotesInput()))
        incomplete = {"status": "succeeded", "tool": "list_notes", "result": {"notes": full["notes"][:1], "count": 1}}
        verification = self.app._verify(plan, incomplete)
        self.assertEqual(verification["status"], "failed")

    def test_incomplete_search_is_not_verified(self):
        self.create("alpha", "Launch Alpha", "shared query")
        self.create("beta", "Launch Beta", "shared query")
        plan = self.app._plan("search_notes", {"query": "shared"})
        full = self.app.store.as_dict(self.app.store.search(SearchNotesInput("shared")))
        incomplete = {"status": "succeeded", "tool": "search_notes", "result": {"notes": full["notes"][:1], "count": 1}}
        verification = self.app._verify(plan, incomplete)
        self.assertEqual(verification["status"], "failed")

    def test_permission_denial_prevents_execution(self):
        denied = JumiApplication(self.notes, self.log, denied_tools={"create_note"})
        result = denied.run_note("create_note", {"note_id": "blocked", "title": "No", "content": "write"})
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.permission.decision, "deny")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertFalse((self.notes / "blocked.json").exists())

    def test_action_log_is_structured_and_redacts_note_content(self):
        self.create("private", "Private", "secret text")
        events = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual([event["event"] for event in events], [
            "run_started", "plan_created", "permission_decision", "execution_result", "verification_result", "run_finished"
        ])
        raw = self.log.read_text()
        self.assertNotIn("secret text", raw)
        self.assertIn("REDACTED_FOR_ACTION_LOG", raw)

    def test_unknown_operation_uses_fixed_label_and_no_user_keys(self):
        result = self.app.run_note("delete_all_files_with_secret_payload", {"secret": "do not log this", "payload": {"token": "abc"}})
        self.assertEqual(result.status, "blocked")
        raw = self.log.read_text()
        self.assertNotIn("delete_all_files_with_secret_payload", raw)
        self.assertNotIn("secret", raw)
        self.assertNotIn("payload", raw)
        self.assertNotIn("abc", raw)
        self.assertIn("<unsupported-operation>", raw)
        self.assertIn("argument_count", raw)

    def test_non_string_operation_is_structured_failure(self):
        result = self.app.run_note(["delete"], {"secret": "do not log"})
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "failed")
        self.assertNotIn("do not log", self.log.read_text())

    def test_logging_failure_never_returns_success(self):
        calls = {"count": 0}
        original_record = self.app.logger.record

        def fail_on_execution_result(event, run_id, **data):
            calls["count"] += 1
            if event == "execution_result":
                raise OSError("injected logger failure")
            return original_record(event, run_id, **data)

        with patch.object(self.app.logger, "record", side_effect=fail_on_execution_result):
            result = self.create("logged-failure")
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["failure_stage"], "logging")
        self.assertTrue(result.execution.get("committed"))
        self.assertTrue((self.notes / "logged-failure.json").exists())

    def test_initial_logging_failure_stops_before_execution(self):
        with patch.object(self.app.logger, "record", side_effect=OSError("initial logger failure")):
            result = self.create("initial-log-failure")
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["failure_stage"], "logging")
        self.assertFalse((self.notes / "initial-log-failure.json").exists())

    def test_final_logging_failure_downgrades_verified_result(self):
        original_record = self.app.logger.record

        def fail_at_finish(event, run_id, **data):
            if event == "run_finished":
                raise OSError("final logger failure")
            return original_record(event, run_id, **data)

        with patch.object(self.app.logger, "record", side_effect=fail_at_finish):
            result = self.create("final-log-failure")
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.verification["status"], "not_verified")
        self.assertTrue(result.execution.get("committed"))
        self.assertTrue((self.notes / "final-log-failure.json").exists())

    def test_planning_and_verification_failures_are_structured(self):
        with patch.object(self.app, "_plan", side_effect=RuntimeError("planner failure")):
            planned = self.create("planner-failure")
        self.assertEqual(planned.status, "failed")
        self.assertIn("planning failed", planned.execution["error"])
        with patch.object(self.app, "_verify", side_effect=RuntimeError("verifier failure")):
            verified = self.create("verifier-failure")
        self.assertEqual(verified.status, "failed")
        self.assertEqual(verified.verification["status"], "failed")
        self.assertEqual(verified.execution["status"], "succeeded")

    def test_unknown_tool_is_blocked(self):
        result = self.app.run_note("delete_all_files", {})
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.plan.tool_name)
        self.assertEqual(result.execution["status"], "not_executed")

if __name__ == "__main__":
    unittest.main()
