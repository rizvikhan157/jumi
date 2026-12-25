"""End-to-end tests for Work 1: PocketRuntimeService repo-link flow."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime.pocket_runtime.service import PocketRuntimeService, validate_repo_link


class TestPocketRuntimeEndToEnd(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.workspaces = self.root / "workspaces"
        self.service = PocketRuntimeService(self.workspaces)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _make_repo(self, name: str, files: dict[str, str]) -> Path:
        repo = self.root / name
        repo.mkdir(parents=True, exist_ok=True)
        for rel, content in files.items():
            p = repo / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
        return repo

    def test_validate_repo_link_blocks_unsafe_schemes_and_credentials(self) -> None:
        kind, url = validate_repo_link("https://github.com/example/static-site")
        self.assertEqual(kind, "url")
        self.assertTrue(url.startswith("https://"))

        with self.assertRaises(ValueError):
            validate_repo_link("javascript:alert(1)")
        with self.assertRaises(ValueError):
            validate_repo_link("https://user:token@github.com/example/repo")
        with self.assertRaises(ValueError):
            validate_repo_link("https://github.com/example/repo;rm -rf /")
        for unsafe in (
            "https://github.com/example/repo/tree/main",
            "https://github.com/example/repo?tab=readme",
            "https://github.enterprise.test/example/repo",
            "https://127.0.0.1/example/repo",
            "https://github.com@example.com/example/repo",
        ):
            with self.assertRaises(ValueError):
                validate_repo_link(unsafe)

    def test_end_to_end_https_link_with_injected_cloner(self) -> None:
        sample = self._make_repo("sample_py", {"main.py": "print('pocket-e2e-ok')\n"})

        def _fake_clone(_url: str, target: Path) -> None:
            shutil.copytree(sample, target, dirs_exist_ok=True)

        svc = PocketRuntimeService(self.workspaces, cloner=_fake_clone)
        card = svc.submit_repo_link("https://github.com/example/sample_py")
        self.assertEqual(card.category, "python")
        self.assertFalse(card.can_run)
        self.assertFalse(card.personal_memory_access)
        self.assertEqual(card.network_policy, "denied_by_default")

        # Cannot run before explicit approval
        blocked = svc.run_workspace(card.workspace_id, (sys.executable, "main.py"))
        self.assertEqual(blocked.status, "denied:explicit_user_approval_required")

        approved = svc.approve_inspection(card.workspace_id, user_confirmed=True, allow_dependency_download=False)
        self.assertTrue(approved.can_run)

        receipt = svc.run_workspace(card.workspace_id, (sys.executable, "main.py"))
        self.assertEqual(receipt.status, "completed")
        self.assertEqual(receipt.exit_code, 0)
        self.assertIn("pocket-e2e-ok", receipt.stdout_log)
        self.assertFalse(receipt.network_allowed)

    def test_unsupported_docker_repo_fails_closed(self) -> None:
        docker_repo = self._make_repo("docker_app", {"Dockerfile": "FROM ubuntu:24.04\n"})
        card = self.service.submit_local_snapshot(docker_repo)
        self.assertEqual(card.support_level, "unsupported")
        self.assertFalse(card.can_run)

        with self.assertRaises(ValueError):
            self.service.approve_inspection(card.workspace_id, user_confirmed=True)

        receipt = self.service.run_workspace(card.workspace_id, (sys.executable, "-c", "print(1)"))
        self.assertEqual(receipt.status, "denied:unsupported_repo")

    def test_workspace_read_search_diff_apply_is_confined_and_explicit(self) -> None:
        repo = self._make_repo("editable", {"src/main.py": "print('before')\n"})
        card = self.service.submit_local_snapshot(repo)
        files = self.service.list_files(card.workspace_id)
        self.assertEqual(files, ["src/main.py"])
        content, digest = self.service.read_file(card.workspace_id, "src/main.py")
        self.assertIn("before", content)
        self.assertEqual(self.service.search_files(card.workspace_id, "before"), ["src/main.py"])
        _, new_digest, diff = self.service.preview_edit(
            card.workspace_id, "src/main.py", "print('after')\n",
        )
        self.assertIn("-print('before')", diff)
        self.assertNotEqual(digest, new_digest)
        with self.assertRaises(PermissionError):
            self.service.apply_edit(
                card.workspace_id, "src/main.py", "print('after')\n",
                expected_sha256=digest, user_confirmed=False,
            )
        applied = self.service.apply_edit(
            card.workspace_id, "src/main.py", "print('after')\n",
            expected_sha256=digest, user_confirmed=True,
        )
        self.assertEqual(applied, new_digest)
        self.assertIn("after", self.service.read_file(card.workspace_id, "src/main.py")[0])
        with self.assertRaises(ValueError):
            self.service.read_file(card.workspace_id, "../editable/src/main.py")

    def test_android_runner_is_blocked_without_kernel_isolation(self) -> None:
        repo = self._make_repo("runtime_check", {"main.py": "print(1)\n"})
        card = self.service.submit_local_snapshot(repo)
        self.service.approve_inspection(card.workspace_id, user_confirmed=True)
        import jumi_runtime.pocket_runtime.sandbox as sandbox

        old = getattr(sandbox.sys, "getandroidapilevel", None)
        sandbox.sys.getandroidapilevel = lambda: 35
        try:
            receipt = self.service.run_workspace(card.workspace_id, (sys.executable, "main.py"))
        finally:
            if old is None:
                del sandbox.sys.getandroidapilevel
            else:
                sandbox.sys.getandroidapilevel = old
        self.assertEqual(receipt.status, "denied:blocked_android_no_kernel_isolated_runner")


if __name__ == "__main__":
    unittest.main()
