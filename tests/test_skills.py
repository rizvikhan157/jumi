from pathlib import Path
import json
import os
import stat
import multiprocessing
import tempfile
import unittest
from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from unittest.mock import patch

from jumi_core.agent_runtime import AgentRuntime
from jumi_core.application import JumiApplication
from jumi_core.brain_adapter import MockBrainAdapter
from jumi_core.execution_contract import PermissionDecision
from jumi_core.notes import ListNotesInput
from jumi_core.skills import (
    InvalidReminderInput, InvalidWorkspacePath, ReminderCommitError, ReminderConflict, ReminderError, ReminderStore,
    SkillDefinition, SkillRegistry, UnsupportedWorkspaceItem, WorkspaceFileStore,
    WorkspaceFileTooLarge,
)


def _create_reminder_in_process(root: str, _index: int) -> dict:
    store = ReminderStore(root)
    try:
        return store.create({
            "reminder_id": "process-shared", "title": "One",
            "due_at": "2026-11-17T09:00:00+06:00",
        })
    finally:
        store.close()


class SkillRegistryTests(unittest.TestCase):
    def test_builtin_registry_is_static_and_covers_expected_tools(self):
        registry = SkillRegistry.builtins()
        self.assertEqual(
            registry.skill_ids,
            frozenset({"jumi.calculator", "jumi.notes", "jumi.workspace_files", "jumi.reminders"}),
        )
        self.assertTrue({"file_list", "file_read", "reminder_create", "note_create"}.issubset(registry.tool_names))
        self.assertEqual(registry.for_tool("file_read").permission_scope, "workspace.read")
        self.assertTrue(registry.for_tool("file_read").read_only)
        self.assertFalse(registry.for_tool("reminder_create").read_only)

    def test_duplicate_skill_ids_are_rejected(self):
        definition = SkillDefinition("jumi.demo", "1.0.0", "Demo", "Test", ("demo_tool",), "demo.run")
        with self.assertRaises(ValueError):
            SkillRegistry((definition, definition))

    def test_duplicate_tool_names_are_rejected(self):
        first = SkillDefinition("jumi.first", "1.0.0", "First", "Test", ("same_tool",), "first.run")
        second = SkillDefinition("jumi.second", "1.0.0", "Second", "Test", ("same_tool",), "second.run")
        with self.assertRaises(ValueError):
            SkillRegistry((first, second))

    def test_risky_skill_must_require_confirmation(self):
        with self.assertRaises(ValueError):
            SkillDefinition("jumi.medium", "1.0.0", "Medium", "Test", ("medium_tool",), "medium.run", risk="medium")
        confirmed = SkillDefinition("jumi.medium", "1.0.0", "Medium", "Test", ("medium_tool",),
                                    "medium.run", risk="medium", requires_confirmation=True)
        self.assertTrue(confirmed.requires_confirmation)

    def test_non_local_skill_definition_is_rejected_in_this_milestone(self):
        with self.assertRaises(ValueError):
            SkillDefinition("jumi.remote", "1.0.0", "Remote", "Test", ("remote_tool",), "remote.run", local_only=False)

    def test_registry_rejects_malformed_tool_types_without_type_error_leak(self):
        with self.assertRaises(ValueError):
            SkillDefinition("jumi.demo", "1.0.0", "Demo", "Test", (["bad"],), "demo.run")
        with self.assertRaises(ValueError):
            SkillDefinition("jumi.demo", "1.0.0", "Demo", "Test", ("demo_tool",), "demo.run", risk=[])

    def test_skill_definitions_are_immutable(self):
        definition = SkillRegistry.builtins().for_tool("file_read")
        with self.assertRaises(Exception):
            definition.name = "Changed"
        with self.assertRaises(AttributeError):
            SkillRegistry.builtins().tool_names.add("not_allowed")


class WorkspaceFileStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "workspace"
        self.root.mkdir()
        (self.root / "readme.txt").write_text("Jumi workspace", encoding="utf-8")
        (self.root / "docs").mkdir()
        (self.root / "docs" / "guide.md").write_text("Guide", encoding="utf-8")
        (self.root / ".env").write_text("API_KEY=secret", encoding="utf-8")
        (self.root / "private.key").write_text("PRIVATE KEY", encoding="utf-8")
        (self.root / "credentials.txt").write_text("credentials", encoding="utf-8")
        (self.root / "secret.txt").write_text("secret", encoding="utf-8")
        self.store = WorkspaceFileStore(self.root)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_list_only_returns_visible_regular_files_and_directories(self):
        result = self.store.list_files()
        names = {entry["name"] for entry in result["entries"]}
        self.assertEqual(names, {"docs", "readme.txt"})
        self.assertEqual(result["count"], 2)
        self.assertFalse(result["truncated"])

    def test_list_nested_directory(self):
        result = self.store.list_files("docs")
        self.assertEqual([entry["name"] for entry in result["entries"]], ["guide.md"])

    def test_read_utf8_text_file(self):
        result = self.store.read_file("docs/guide.md")
        self.assertEqual(result["content"], "Guide")
        self.assertEqual(result["encoding"], "utf-8")
        self.assertEqual(result["size_bytes"], 5)

    def test_traversal_absolute_and_malformed_paths_are_rejected(self):
        for path in ("../outside", "/etc/passwd", "docs/../readme.txt", "docs//guide.md", "docs/./guide.md", ""):
            with self.subTest(path=path):
                with self.assertRaises(InvalidWorkspacePath):
                    self.store.read_file(path)

    def test_hidden_and_credential_paths_are_blocked(self):
        for path in (".env", "private.key", ".git/config", ".ssh/id_rsa", "docs/.hidden"):
            with self.subTest(path=path):
                with self.assertRaises(InvalidWorkspacePath):
                    self.store.read_file(path)

    def test_symlink_file_is_not_read_or_listed(self):
        outside = Path(self.tmp.name) / "outside.txt"
        outside.write_text("do not read", encoding="utf-8")
        (self.root / "linked.txt").symlink_to(outside)
        names = {entry["name"] for entry in self.store.list_files()["entries"]}
        self.assertNotIn("linked.txt", names)
        with self.assertRaises((UnsupportedWorkspaceItem, OSError)):
            self.store.read_file("linked.txt")
        self.assertEqual(outside.read_text(encoding="utf-8"), "do not read")

    def test_symlink_directory_is_not_traversed(self):
        outside = Path(self.tmp.name) / "outside-dir"
        outside.mkdir()
        (outside / "public.txt").write_text("outside", encoding="utf-8")
        (self.root / "linked-dir").symlink_to(outside, target_is_directory=True)
        with self.assertRaises((UnsupportedWorkspaceItem, OSError)):
            self.store.list_files("linked-dir")
        with self.assertRaises((UnsupportedWorkspaceItem, OSError)):
            self.store.read_file("linked-dir/public.txt")

    def test_parent_directory_symlink_swap_is_blocked_by_descriptor_traversal(self):
        if not self.store._descriptor_mode:
            self.skipTest("descriptor-relative no-follow access is unavailable")
        outside = Path(self.tmp.name) / "outside-race"
        outside.mkdir()
        (outside / "data.txt").write_text("must not read", encoding="utf-8")
        original = self.root / "swap"
        original.mkdir()
        (original / "public.txt").write_text("inside", encoding="utf-8")
        real_open = os.open
        swapped = {"done": False}

        def racing_open(file, flags, *args, **kwargs):
            if file == "swap" and kwargs.get("dir_fd") is not None and not swapped["done"]:
                original.rename(self.root / "swap-original")
                original.symlink_to(outside, target_is_directory=True)
                swapped["done"] = True
            return real_open(file, flags, *args, **kwargs)

        with patch("jumi_core.skills.workspace.os.open", side_effect=racing_open):
            with self.assertRaises(OSError):
                self.store.read_file("swap/data.txt")
        self.assertEqual((outside / "data.txt").read_text(encoding="utf-8"), "must not read")

    def test_file_symlink_swap_is_blocked_by_nofollow_open(self):
        if not self.store._descriptor_mode:
            self.skipTest("descriptor-relative no-follow access is unavailable")
        outside = Path(self.tmp.name) / "outside-secret.txt"
        outside.write_text("must not read", encoding="utf-8")
        target = self.root / "swap-file.txt"
        target.write_text("safe", encoding="utf-8")
        real_open = os.open
        swapped = {"done": False}

        def racing_open(file, flags, *args, **kwargs):
            if file == "swap-file.txt" and kwargs.get("dir_fd") is not None and not swapped["done"]:
                target.unlink()
                target.symlink_to(outside)
                swapped["done"] = True
            return real_open(file, flags, *args, **kwargs)

        with patch("jumi_core.skills.workspace.os.open", side_effect=racing_open):
            with self.assertRaises(UnsupportedWorkspaceItem):
                self.store.read_file("swap-file.txt")
        self.assertEqual(outside.read_text(encoding="utf-8"), "must not read")

    def test_oversized_file_fails_before_returning_content(self):
        (self.root / "large.txt").write_bytes(b"x" * (self.store.MAX_READ_BYTES + 1))
        with self.assertRaises(WorkspaceFileTooLarge):
            self.store.read_file("large.txt")

    def test_binary_file_is_rejected(self):
        (self.root / "binary.txt").write_bytes(b"\xff\x00\x81")
        (self.root / "nul-in-utf8.txt").write_bytes(b"valid utf8\x00with embedded NUL")
        for path in ("binary.txt", "nul-in-utf8.txt"):
            with self.subTest(path=path), self.assertRaises(UnsupportedWorkspaceItem):
                self.store.read_file(path)

    def test_fifo_is_not_opened_as_a_regular_text_file(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("FIFO is unavailable on this platform")
        os.mkfifo(self.root / "pipe")
        with self.assertRaises(UnsupportedWorkspaceItem):
            self.store.read_file("pipe")

    def test_listing_scan_work_is_bounded_and_reports_truncation(self):
        for index in range(self.store.MAX_SCAN_ENTRIES + 5):
            (self.root / f".hidden-{index:04d}").touch()
        result = self.store.list_files()
        self.assertLessEqual(result["count"], 2)
        self.assertTrue(result["truncated"])

    def test_listing_is_bounded_and_reports_truncation(self):
        for index in range(self.store.MAX_LIST_ENTRIES + 5):
            (self.root / f"item-{index:03d}.txt").write_text("x", encoding="utf-8")
        result = self.store.list_files()
        self.assertEqual(result["count"], self.store.MAX_LIST_ENTRIES)
        self.assertTrue(result["truncated"])

    def test_workspace_root_symlink_is_rejected(self):
        alias = Path(self.tmp.name) / "workspace-alias"
        alias.symlink_to(self.root, target_is_directory=True)
        broken_alias = Path(self.tmp.name) / "broken-workspace-alias"
        broken_alias.symlink_to(Path(self.tmp.name) / "missing-target", target_is_directory=True)
        for candidate in (alias, broken_alias):
            with self.subTest(candidate=candidate), self.assertRaises(Exception):
                WorkspaceFileStore(candidate)

    def test_closed_workspace_store_refuses_further_access(self):
        self.store.close()
        with self.assertRaises(Exception):
            self.store.list_files()

    def test_hard_link_to_external_file_is_not_exposed(self):
        outside = Path(self.tmp.name) / "outside-hardlink.txt"
        outside.write_text("outside data", encoding="utf-8")
        linked = self.root / "linked-inside.txt"
        try:
            os.link(outside, linked)
        except OSError:
            self.skipTest("hard links are unavailable on this platform")
        names = {entry["name"] for entry in self.store.list_files()["entries"]}
        self.assertNotIn("linked-inside.txt", names)
        with self.assertRaises(UnsupportedWorkspaceItem):
            self.store.read_file("linked-inside.txt")
        self.assertEqual(outside.read_text(encoding="utf-8"), "outside data")

    def test_workspace_store_has_no_mutation_methods(self):
        self.assertFalse(hasattr(self.store, "write_file"))
        self.assertFalse(hasattr(self.store, "delete_file"))

    def test_path_checked_fallback_mode_reads_lists_and_rejects_symlinks(self):
        # Simulate a platform without O_NOFOLLOW so the documented weaker path
        # fallback is exercised on the Linux test host.
        with patch.object(os, "O_NOFOLLOW", 0):
            fallback = WorkspaceFileStore(self.root)
        try:
            self.assertFalse(fallback._descriptor_mode)
            self.assertEqual(fallback.read_file("docs/guide.md")["content"], "Guide")
            names = {entry["name"] for entry in fallback.list_files()["entries"]}
            self.assertIn("readme.txt", names)
            outside = Path(self.tmp.name) / "fallback-outside.txt"
            outside.write_text("outside", encoding="utf-8")
            (self.root / "fallback-link.txt").symlink_to(outside)
            with self.assertRaises(UnsupportedWorkspaceItem):
                fallback.read_file("fallback-link.txt")
            self.assertEqual(outside.read_text(encoding="utf-8"), "outside")
        finally:
            fallback.close()


class ReminderStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "reminders"
        self.store = ReminderStore(self.root)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_create_is_persisted_and_explicitly_not_scheduled(self):
        value = self.store.create({
            "reminder_id": "rem-1", "title": "Study", "due_at": "2026-11-17T09:00:00+06:00",
            "note": "private reminder detail",
        })
        self.assertEqual(value["notification_status"], "not_scheduled")
        self.assertEqual(self.store.read("rem-1")["title"], "Study")
        self.assertEqual(stat.S_IMODE((self.root / "rem-1.json").stat().st_mode), 0o600)

    def test_exact_replay_is_idempotent(self):
        request = {"reminder_id": "same", "title": "Study", "due_at": "2026-11-17T09:00:00+06:00"}
        self.store.create(request)
        replay = self.store.create(request)
        self.assertTrue(replay["idempotent_replay"])
        self.assertEqual(self.store._count(), 1)

    def test_conflicting_replay_never_overwrites_record(self):
        self.store.create({"reminder_id": "same", "title": "Original", "due_at": "2026-11-17T09:00:00+06:00"})
        with self.assertRaises(ReminderConflict):
            self.store.create({"reminder_id": "same", "title": "Changed", "due_at": "2026-11-17T09:00:00+06:00"})
        self.assertEqual(self.store.read("same")["title"], "Original")

    def test_timezone_is_required_and_calendar_value_is_validated(self):
        for due_at in ("2026-11-17T09:00:00", "2026-13-40T09:00:00+06:00", "not-a-date"):
            with self.subTest(due_at=due_at):
                with self.assertRaises(InvalidReminderInput):
                    self.store.create({"reminder_id": "bad", "title": "T", "due_at": due_at})

    def test_unknown_fields_and_wrong_types_are_rejected(self):
        with self.assertRaises(InvalidReminderInput):
            self.store.create({"reminder_id": "bad", "title": "T", "due_at": "2026-11-17T09:00:00+06:00", "extra": True})
        with self.assertRaises(InvalidReminderInput):
            self.store.create({"reminder_id": "bad", "title": "T", "due_at": "2026-11-17T09:00:00+06:00", "note": 5})

    def test_symlinked_reminder_record_is_not_followed(self):
        outside = Path(self.tmp.name) / "outside.json"
        outside.write_text("{}", encoding="utf-8")
        (self.root / "linked.json").symlink_to(outside)
        with self.assertRaises(Exception):
            self.store.read("linked")
        self.assertEqual(outside.read_text(encoding="utf-8"), "{}")

    def test_fifo_reminder_record_is_rejected_without_blocking(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("FIFO is unavailable on this platform")
        os.mkfifo(self.root / "pipe.json")
        with self.assertRaises(ReminderError):
            self.store.read("pipe")

    def test_reminder_root_symlink_and_broken_symlink_are_rejected(self):
        alias = Path(self.tmp.name) / "reminders-alias"
        alias.symlink_to(self.root, target_is_directory=True)
        broken_alias = Path(self.tmp.name) / "broken-reminders-alias"
        broken_alias.symlink_to(Path(self.tmp.name) / "missing-reminder-target", target_is_directory=True)
        for candidate in (alias, broken_alias):
            with self.subTest(candidate=candidate), self.assertRaises(Exception):
                ReminderStore(candidate)

    def test_inherited_store_rejects_use_after_process_fork(self):
        original_pid = os.getpid()
        with patch("jumi_core.skills.reminders.os.getpid", return_value=original_pid + 1):
            with self.assertRaisesRegex(ReminderError, "reopen it in the child process"):
                self.store.read("not-created")

    def test_store_recovery_cleans_orphaned_atomic_temp_link_after_interrupted_commit(self):
        request = {
            "reminder_id": "crash-window", "title": "Recover me",
            "due_at": "2026-11-17T09:00:00+06:00",
        }
        with patch.object(self.store, "_cleanup", return_value="simulated crash-window cleanup failure"):
            with self.assertRaises(ReminderCommitError) as raised:
                self.store.create(request)
        self.assertTrue(raised.exception.committed)
        orphaned = list(self.root.glob(".*.tmp"))
        self.assertEqual(len(orphaned), 1)
        self.assertEqual((self.root / "crash-window.json").stat().st_nlink, 2)

        self.store.close()
        recovered = ReminderStore(self.root)
        try:
            self.assertEqual(recovered.read("crash-window")["title"], "Recover me")
            self.assertEqual(list(self.root.glob(".*.tmp")), [])
            self.assertEqual((self.root / "crash-window.json").stat().st_nlink, 1)
        finally:
            recovered.close()

    def test_directory_sync_failure_reports_committed_but_not_fully_durable(self):
        original_fsync = os.fsync
        calls = {"count": 0}

        def fail_directory_sync(fd):
            calls["count"] += 1
            if calls["count"] == 2:
                raise OSError("simulated directory fsync failure")
            return original_fsync(fd)

        request = {"reminder_id": "sync-failure", "title": "Persist", "due_at": "2026-11-17T09:00:00+06:00"}
        with patch("jumi_core.skills.reminders.os.fsync", side_effect=fail_directory_sync):
            with self.assertRaises(ReminderCommitError) as raised:
                self.store.create(request)
        self.assertTrue(raised.exception.committed)
        self.assertEqual(self.store.read("sync-failure")["title"], "Persist")

    def test_concurrent_exact_creates_produce_one_record(self):
        request = {"reminder_id": "concurrent", "title": "One", "due_at": "2026-11-17T09:00:00+06:00"}
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.store.create(request), range(8)))
        self.assertEqual(self.store._count(), 1)
        self.assertEqual(sum(1 for item in results if item.get("idempotent_replay")), 7)

    def test_concurrent_creates_across_store_instances_are_serialized(self):
        request = {"reminder_id": "multi-instance", "title": "One", "due_at": "2026-11-17T09:00:00+06:00"}
        root = self.root

        def create_from_new_instance(_index):
            store = ReminderStore(root)
            try:
                return store.create(request)
            finally:
                store.close()

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(create_from_new_instance, range(8)))
        self.assertEqual(self.store._count(), 1)
        self.assertEqual(sum(1 for item in results if item.get("idempotent_replay")), 7)

    def test_reminder_store_rejects_symlinked_lock_file(self):
        lock_root = Path(self.tmp.name) / "lock-root"
        lock_root.mkdir()
        outside_lock = Path(self.tmp.name) / "outside-lock"
        outside_lock.write_text("not a lock", encoding="utf-8")
        (lock_root / ".jumi-reminders.lock").symlink_to(outside_lock)
        with self.assertRaises(Exception):
            ReminderStore(lock_root)
        self.assertEqual(outside_lock.read_text(encoding="utf-8"), "not a lock")

    def test_concurrent_creates_across_processes_are_serialized_on_posix(self):
        if os.name != "posix" or "spawn" not in multiprocessing.get_all_start_methods():
            self.skipTest("POSIX advisory locks and a spawn-capable process context are required")
        context = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=4, mp_context=context) as pool:
            results = list(pool.map(_create_reminder_in_process, [str(self.root)] * 4, range(4)))
        self.assertEqual(self.store._count(), 1)
        self.assertEqual(sum(1 for item in results if item.get("idempotent_replay")), 3)

    def test_path_based_reminder_fallback_is_atomic_and_readable(self):
        fallback_root = Path(self.tmp.name) / "fallback-reminders"
        with patch.object(os, "supports_dir_fd", set()):
            fallback = ReminderStore(fallback_root)
        try:
            self.assertIsNone(fallback._root_fd)
            value = fallback.create({
                "reminder_id": "fallback", "title": "Read me", "due_at": "2026-11-17T09:00:00+06:00",
            })
            self.assertEqual(value["title"], "Read me")
            self.assertEqual(fallback.read("fallback")["notification_status"], "not_scheduled")
        finally:
            fallback.close()

    def test_reminder_count_cap_is_enforced(self):
        self.store.MAX_REMINDERS = 1
        request = {"reminder_id": "one", "title": "One", "due_at": "2026-11-17T09:00:00+06:00"}
        self.store.create(request)
        with self.assertRaises(ReminderError):
            self.store.create({"reminder_id": "two", "title": "Two", "due_at": "2026-11-17T09:00:00+06:00"})

    def test_closed_reminder_store_refuses_further_access(self):
        self.store.close()
        with self.assertRaises(Exception):
            self.store.read("missing")


class M3RuntimeIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.workspace = root / "workspace"
        self.workspace.mkdir()
        (self.workspace / "hello.txt").write_text("hello from Jumi", encoding="utf-8")
        self.app = JumiApplication(root / "notes", root / "actions.jsonl",
                                   workspace_dir=self.workspace, reminders_dir=root / "reminders")

    def tearDown(self):
        self.app.close()
        self.tmp.cleanup()

    @staticmethod
    def step(step_id, tool, arguments):
        return {"step_id": step_id, "tool": tool, "arguments": arguments,
                "risk": "low", "expected_postcondition": "tool-specific result is independently verified"}

    def run_plan(self, candidate, instruction="M3 integration", confirmed=False):
        """Run a candidate.

        ``confirmed`` states that the user approved this exact action. It is
        required for any tool the per-tool policy gates with ``confirm``
        (today ``reminder_create``), because the approved permission policy
        says a sensitive write must not execute without explicit approval.
        The default is ``False`` so an accidental call cannot silently act as
        if approval had been given.
        """
        runtime = AgentRuntime(MockBrainAdapter({instruction: candidate}), self.app)
        if not confirmed:
            return runtime.run(instruction)
        return runtime.run_plan(instruction, candidate, confirmation_granted=True)

    def plan(self, *steps):
        return {"schema_version": "1.0", "status": "ready", "steps": list(steps)}

    def test_m0_file_read_works_through_runtime_and_is_verified(self):
        result = self.run_plan(self.plan(self.step("read", "file_read", {"relative_path": "hello.txt"})))
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.result[0]["content"], "hello from Jumi")
        self.assertEqual(result.execution["steps"][0]["verification"]["status"], "verified")

    def test_m0_file_list_works_through_runtime(self):
        result = self.run_plan(self.plan(self.step("list", "file_list", {})))
        self.assertEqual(result.status, "succeeded")
        names = {entry["name"] for entry in result.result[0]["entries"]}
        self.assertIn("hello.txt", names)

    def test_m0_reminder_create_works_with_plan_bound_stable_id(self):
        plan = self.plan(self.step("reminder", "reminder_create", {
            "title": "Revise chemistry", "due_at": "2026-11-17T19:00:00+06:00", "note": "chapters 1-2"
        }))
        # reminder_create requires explicit approval under the approved
        # permission policy, so each run states that the user approved it.
        first = self.run_plan(plan, confirmed=True)
        second = self.run_plan(plan, confirmed=True)
        self.assertEqual(first.status, "succeeded")
        self.assertEqual(second.status, "succeeded")
        self.assertTrue(second.execution["steps"][0]["execution"]["result"]["idempotent_replay"])
        self.assertEqual(second.result[0]["notification_status"], "not_scheduled")

    def test_workspace_permission_scope_can_be_denied(self):
        self.app.denied_tools.add("workspace.read")
        result = self.run_plan(self.plan(self.step("read", "file_read", {"relative_path": "hello.txt"})))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["steps"][0]["execution"]["status"], "not_executed")

    def test_hidden_file_in_later_step_blocks_before_prior_note_side_effect(self):
        plan = self.plan(
            self.step("note", "note_create", {"title": "Must not save", "content": "blocked plan"}),
            self.step("secret", "file_read", {"relative_path": ".env"}),
        )
        result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_confirmation_required_later_skill_preflights_entire_plan(self):
        original_for_tool = self.app.skill_registry.for_tool

        def require_confirmation(tool_name):
            definition = original_for_tool(tool_name)
            if tool_name == "file_read":
                return replace(definition, risk="high", requires_confirmation=True)
            return definition

        plan = self.plan(
            self.step("note", "note_create", {"title": "Must not save", "content": "confirmation pending"}),
            self.step("read", "file_read", {"relative_path": "hello.txt"}),
        )
        with patch.object(self.app.skill_registry, "for_tool", side_effect=require_confirmation):
            result = self.run_plan(plan)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_preflight_audit_failure_is_reported_as_failure_not_permission_block(self):
        self.app.denied_tools.add("workspace.read")
        original = self.app.logger.record

        def fail_step_audit(event, run_id, **data):
            if event == "m0_step_result":
                raise OSError("simulated preflight audit failure")
            return original(event, run_id, **data)

        plan = self.plan(
            self.step("note", "note_create", {"title": "Must not save", "content": "audit failure"}),
            self.step("read", "file_read", {"relative_path": "hello.txt"}),
        )
        with patch.object(self.app.logger, "record", side_effect=fail_step_audit):
            result = self.run_plan(plan)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(result.execution["audit_log_status"], "failed")
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_later_permission_denial_preflights_entire_plan_before_any_side_effect(self):
        self.app.denied_tools.add("workspace.read")
        plan = self.plan(
            self.step("note", "note_create", {"title": "Must not save", "content": "denied later step"}),
            self.step("read", "file_read", {"relative_path": "hello.txt"}),
        )
        result = self.run_plan(plan)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["status"], "not_executed")
        self.assertEqual(result.execution["completed_steps"], 0)
        self.assertEqual(result.execution["executed_steps"], 0)
        self.assertEqual([step["execution"]["status"] for step in result.execution["steps"]],
                         ["not_executed", "not_executed"])
        self.assertEqual(self.app.store.as_dict(self.app.store.list(ListNotesInput()))["count"], 0)

    def test_direct_application_skill_honors_permission_scope_without_side_effect(self):
        self.app.denied_tools.add("reminders.create")
        result = self.app.run_skill("reminder_create", {
            "reminder_id": "must-not-exist", "title": "No save",
            "due_at": "2026-11-17T19:00:00+06:00",
        })
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.execution["status"], "not_executed")
        from jumi_core.skills import ReminderNotFound
        with self.assertRaises(ReminderNotFound):
            self.app.reminders.read("must-not-exist")

    def test_direct_application_skill_audit_redacts_all_user_result_fields(self):
        private_content = "PRIVATE_DIRECT_FILE_CONTENT"
        private_title = "PRIVATE_DIRECT_REMINDER_TITLE"
        private_note = "PRIVATE_DIRECT_REMINDER_NOTE"
        (self.workspace / "direct-private.txt").write_text(private_content, encoding="utf-8")

        file_result = self.app.run_skill("file_read", {"relative_path": "direct-private.txt"})
        reminder_result = self.app.run_skill("reminder_create", {
            "reminder_id": "direct-private", "title": private_title,
            "due_at": "2026-11-17T19:00:00+06:00", "note": private_note,
        })
        self.assertEqual(file_result.status, "succeeded")
        self.assertEqual(reminder_result.status, "succeeded")
        raw = self.app.logger.path.read_text(encoding="utf-8")
        for secret in (private_content, private_title, private_note, "direct-private.txt"):
            self.assertNotIn(secret, raw)
        self.assertGreaterEqual(raw.count("REDACTED_FOR_ACTION_LOG"), 2)

    def test_skill_payloads_are_not_written_to_audit_log(self):
        plan = self.plan(self.step("reminder", "reminder_create", {
            "title": "PRIVATE_TITLE_TEXT", "due_at": "2026-11-17T19:00:00+06:00", "note": "PRIVATE_NOTE_TEXT"
        }))
        result = self.run_plan(plan, confirmed=True)
        self.assertEqual(result.status, "succeeded")
        raw = self.app.logger.path.read_text(encoding="utf-8")
        self.assertNotIn("PRIVATE_TITLE_TEXT", raw)
        self.assertNotIn("PRIVATE_NOTE_TEXT", raw)
        self.assertNotIn("PRIVATE_FILE_CONTENT", raw)

    def test_file_read_result_is_not_written_to_audit_log(self):
        (self.workspace / "sensitive-looking.txt").write_text("PRIVATE_FILE_CONTENT", encoding="utf-8")
        result = self.run_plan(self.plan(self.step("read", "file_read", {"relative_path": "sensitive-looking.txt"})))
        self.assertEqual(result.status, "succeeded")
        self.assertNotIn("PRIVATE_FILE_CONTENT", self.app.logger.path.read_text(encoding="utf-8"))

    def test_audit_failure_after_reminder_create_reports_failed_but_preserves_commit(self):
        original = self.app.logger.record
        def fail_on_execution(event, run_id, **data):
            if event == "execution_result":
                raise OSError("simulated logging failure")
            return original(event, run_id, **data)
        plan = self.plan(self.step("reminder", "reminder_create", {
            "title": "Persisted", "due_at": "2026-11-17T19:00:00+06:00"
        }))
        with patch.object(self.app.logger, "record", side_effect=fail_on_execution):
            result = self.run_plan(plan, confirmed=True)
        self.assertEqual(result.status, "failed")
        self.assertTrue(result.execution["steps"][0]["execution"]["committed"])
        self.assertEqual(self.app.reminders._count(), 1)

    def test_independent_file_verification_detects_changed_content(self):
        original = self.app.workspace.read_file
        calls = {"count": 0}
        def changing_read(path):
            calls["count"] += 1
            result = original(path)
            if calls["count"] == 2:
                result["content"] = "changed after initial read"
            return result
        with patch.object(self.app.workspace, "read_file", side_effect=changing_read):
            result = self.run_plan(self.plan(self.step("read", "file_read", {"relative_path": "hello.txt"})))
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["steps"][0]["verification"]["status"], "failed")

    def test_registry_confirmation_requirement_blocks_without_user_confirmation(self):
        self.app.skill_registry = SkillRegistry((SkillDefinition(
            skill_id="jumi.workspace_files", version="1.0.0", name="Workspace Files",
            description="Test confirmation gate", tools=("file_list", "file_read"),
            permission_scope="workspace.read", risk="high", requires_confirmation=True,
        ),))
        result = self.run_plan(self.plan(self.step("read", "file_read", {"relative_path": "hello.txt"})))
        self.assertEqual(result.status, "blocked")
        self.assertTrue(result.execution["steps"][0]["permission"]["required_confirmation"])
        self.assertEqual(result.execution["steps"][0]["execution"]["status"], "not_executed")

    def test_permission_binding_tamper_prevents_file_access(self):
        instruction = "tampered file access"
        candidate = self.plan(self.step("read", "file_read", {"relative_path": "hello.txt"}))
        runtime = AgentRuntime(MockBrainAdapter({instruction: candidate}), self.app)
        original = runtime._permission
        def tampered(plan):
            decision = original(plan)
            return PermissionDecision(decision.decision, decision.reason, decision.required_confirmation,
                                      decision.plan_id, "0" * 64)
        with patch.object(runtime, "_permission", side_effect=tampered):
            result = runtime.run(instruction)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.execution["steps"][0]["execution"]["status"], "not_executed")


if __name__ == "__main__":
    unittest.main()
