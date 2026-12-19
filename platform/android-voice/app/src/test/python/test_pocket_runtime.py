"""Unit tests for Jumi Feature 2: Jumi Pocket Runtime."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "main" / "python"))

from jumi_runtime.pocket_runtime import (
    PROOT_SECURITY_WARNING,
    ExecutionRequest,
    IsolatedWorkspaceRunner,
    PocketRepoImporter,
    RepoCategory,
    ResourceLimits,
    RiskSeverity,
    SupportLevel,
    classify_repository,
    scan_repository_security,
)


class TestPocketRuntime(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.workspaces = self.root / "workspaces"
        self.importer = PocketRepoImporter(self.workspaces)
        self.runner = IsolatedWorkspaceRunner(self.workspaces)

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

    def test_classifier_matrix(self) -> None:
        static_repo = self._make_repo("static", {"index.html": "<h1>hi</h1>"})
        self.assertEqual(classify_repository(static_repo).category, RepoCategory.STATIC_WEB)
        self.assertEqual(classify_repository(static_repo).support_level, SupportLevel.SUPPORTED)

        wasm_repo = self._make_repo("wasm", {"mod.wasm": "wasm"})
        self.assertEqual(classify_repository(wasm_repo).category, RepoCategory.WASM)
        self.assertEqual(classify_repository(wasm_repo).support_level, SupportLevel.SUPPORTED)

        node_repo = self._make_repo(
            "node",
            {"package.json": json.dumps({"dependencies": {"react": "^18.0.0", "vite": "^5.0.0"}})},
        )
        self.assertEqual(classify_repository(node_repo).category, RepoCategory.REACT_VITE_NODE)
        self.assertEqual(classify_repository(node_repo).support_level, SupportLevel.CONDITIONAL)

        py_repo = self._make_repo("py", {"main.py": "print('ok')\n", "requirements.txt": "click>=8\n"})
        self.assertEqual(classify_repository(py_repo).category, RepoCategory.PYTHON)
        self.assertEqual(classify_repository(py_repo).support_level, SupportLevel.CONDITIONAL)

        gradle_repo = self._make_repo("gradle", {"build.gradle.kts": "plugins {}"})
        self.assertEqual(classify_repository(gradle_repo).category, RepoCategory.ANDROID_GRADLE)
        self.assertEqual(classify_repository(gradle_repo).support_level, SupportLevel.UNSUPPORTED)

        docker_repo = self._make_repo("docker", {"Dockerfile": "FROM ubuntu:24.04\n"})
        self.assertEqual(classify_repository(docker_repo).category, RepoCategory.DOCKER_CONTAINER)
        self.assertEqual(classify_repository(docker_repo).support_level, SupportLevel.UNSUPPORTED)

        win_repo = self._make_repo("win", {"app.exe": "MZ"})
        self.assertEqual(classify_repository(win_repo).category, RepoCategory.WINDOWS_NATIVE)
        self.assertEqual(classify_repository(win_repo).support_level, SupportLevel.UNSUPPORTED)

        gpu_repo = self._make_repo("gpu", {"requirements.txt": "torch>=2.0\ncuda-python\n"})
        self.assertEqual(classify_repository(gpu_repo).category, RepoCategory.GPU_HEAVY_ML)
        self.assertEqual(classify_repository(gpu_repo).support_level, SupportLevel.UNSUPPORTED)

        unknown_repo = self._make_repo("unknown", {"README.bin": "data"})
        self.assertEqual(classify_repository(unknown_repo).category, RepoCategory.UNKNOWN)
        self.assertEqual(classify_repository(unknown_repo).support_level, SupportLevel.UNSUPPORTED)

    def test_security_scan_flags_high_risk_patterns(self) -> None:
        repo = self._make_repo(
            "risky",
            {
                "run.py": "import subprocess, requests\nsubprocess.run(['ls'])\nrequests.get('https://x.test')\n",
                "package.json": json.dumps({"scripts": {"postinstall": "node evil.js"}}),
            },
        )
        report = scan_repository_security(repo)
        self.assertEqual(report.overall_severity, RiskSeverity.HIGH)
        self.assertFalse(report.safe_for_auto_run)
        codes = {f.code for f in report.findings}
        self.assertIn("shell_exec", codes)
        self.assertIn("network_access", codes)
        self.assertIn("postinstall_script", codes)

    def test_import_requires_approval_and_blocks_unsupported(self) -> None:
        py_repo = self._make_repo("hello_py", {"main.py": "print('hello pocket')\n"})
        assessment = self.importer.import_local_snapshot(py_repo)
        self.assertFalse(assessment.run_approved_by_user)
        can_run, reason = assessment.can_request_run()
        self.assertFalse(can_run)
        self.assertEqual(reason, "explicit_user_approval_required_before_run")

        approved = self.importer.approve_run(assessment)
        self.assertTrue(approved.can_request_run()[0])

        docker_repo = self._make_repo("docker_bad", {"Dockerfile": "FROM python:3.11\n"})
        bad_assessment = self.importer.import_local_snapshot(docker_repo)
        with self.assertRaises(ValueError):
            self.importer.approve_run(bad_assessment)

    def test_sandbox_enforces_approval_network_deps_and_executes_isolated(self) -> None:
        py_repo = self._make_repo("safe_py", {"main.py": "import os\nprint(os.environ.get('JUMI_POCKET_NETWORK'))\n"})
        assessment = self.importer.import_local_snapshot(py_repo)

        # Denied without approval
        unapproved = self.runner.run(
            ExecutionRequest(workspace_path=assessment.workspace_path, command=("python3", "main.py"), user_approved=False)
        )
        self.assertEqual(unapproved.status, "denied:explicit_user_approval_required")

        # Denied with network requested
        net = self.runner.run(
            ExecutionRequest(
                workspace_path=assessment.workspace_path,
                command=("python3", "main.py"),
                user_approved=True,
                allow_network=True,
            )
        )
        self.assertEqual(net.status, "denied:network_denied_by_default")

        # Denied when dependency download lacks explicit approval
        dep = self.runner.run(
            ExecutionRequest(
                workspace_path=assessment.workspace_path,
                command=("python3", "main.py"),
                user_approved=True,
                requires_dependency_download=True,
                dependency_download_approved=False,
            )
        )
        self.assertEqual(dep.status, "denied:dependency_download_requires_explicit_approval")

        # Runs isolated with sanitized env
        ok = self.runner.run(
            ExecutionRequest(
                workspace_path=assessment.workspace_path,
                command=(sys.executable, "main.py"),
                user_approved=True,
                limits=ResourceLimits(max_cpu_seconds=5, max_memory_mb=256, max_wall_seconds=5.0),
            )
        )
        self.assertEqual(ok.status, "completed")
        self.assertEqual(ok.exit_code, 0)
        self.assertIn("DENIED", ok.stdout_log)
        self.assertFalse(ok.network_allowed)

    def test_sandbox_kill_switch_and_timeout(self) -> None:
        py_repo = self._make_repo("sleep_py", {"sleep.py": "import time\ntime.sleep(10)\n"})
        assessment = self.importer.import_local_snapshot(py_repo)

        self.runner.trigger_kill_switch()
        killed = self.runner.run(
            ExecutionRequest(
                workspace_path=assessment.workspace_path,
                command=(sys.executable, "sleep.py"),
                user_approved=True,
            )
        )
        self.assertTrue(killed.killed_by_switch)
        self.assertEqual(killed.status, "killed_by_switch")

        self.runner.reset_kill_switch()
        timed_out = self.runner.run(
            ExecutionRequest(
                workspace_path=assessment.workspace_path,
                command=(sys.executable, "sleep.py"),
                user_approved=True,
                limits=ResourceLimits(max_cpu_seconds=5, max_memory_mb=256, max_wall_seconds=0.3),
            )
        )
        self.assertTrue(timed_out.timed_out)
        self.assertEqual(timed_out.status, "timed_out")

    def test_proot_warning_present(self) -> None:
        self.assertIn("NOT a security sandbox", PROOT_SECURITY_WARNING)


if __name__ == "__main__":
    unittest.main()
