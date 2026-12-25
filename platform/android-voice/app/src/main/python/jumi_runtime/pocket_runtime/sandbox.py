"""Isolated execution contract for Jumi Pocket Runtime.

Security invariant:
    PRoot is NOT a security sandbox. Never run untrusted code in the privileged Jumi process.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from ..phone_control.audit import redact_payload

PROOT_SECURITY_WARNING = (
    "PRoot uses ptrace() syscall translation and is NOT a security sandbox. "
    "Never execute untrusted repositories inside the privileged Jumi process."
)

_FORBIDDEN_WORKSPACE_NAMES = frozenset({"memory", "credentials", "keystore", "shared_prefs", "jumi_personal"})


@dataclass(frozen=True)
class ResourceLimits:
    max_cpu_seconds: int = 10
    max_memory_mb: int = 256
    max_wall_seconds: float = 15.0
    max_log_bytes: int = 32768


@dataclass(frozen=True)
class ExecutionRequest:
    workspace_path: Path
    command: tuple[str, ...]
    user_approved: bool = False
    allow_network: bool = False
    requires_dependency_download: bool = False
    dependency_download_approved: bool = False
    limits: ResourceLimits = field(default_factory=ResourceLimits)


@dataclass(frozen=True)
class ExecutionResult:
    status: str
    exit_code: int | None
    stdout_log: str
    stderr_log: str
    duration_seconds: float
    killed_by_switch: bool = False
    timed_out: bool = False
    network_allowed: bool = False


class IsolatedWorkspaceRunner:
    """Runs approved commands inside a restricted workspace with kill switch & redacted logs."""

    def __init__(self, app_private_workspaces_root: Path) -> None:
        self.root = app_private_workspaces_root.resolve()
        self._cancel_event = threading.Event()
        self._active_proc: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()

    def trigger_kill_switch(self) -> None:
        """Immediately terminate any active sandboxed subprocess."""
        self._cancel_event.set()
        with self._lock:
            if self._active_proc is not None and self._active_proc.poll() is None:
                self._active_proc.kill()

    def reset_kill_switch(self) -> None:
        self._cancel_event.clear()

    def _validate_request(self, req: ExecutionRequest) -> tuple[bool, str]:
        if not req.user_approved:
            return False, "explicit_user_approval_required"
        if hasattr(sys, "getandroidapilevel") or (
            os.environ.get("ANDROID_ROOT") and os.environ.get("ANDROID_DATA")
        ):
            return False, "blocked_android_no_kernel_isolated_runner"
        if req.requires_dependency_download and not req.dependency_download_approved:
            return False, "dependency_download_requires_explicit_approval"
        if req.allow_network:
            return False, "network_denied_by_default"
        if not req.command:
            return False, "empty_command"

        ws = req.workspace_path.resolve()
        if not ws.is_relative_to(self.root):
            return False, "workspace_outside_isolated_root"
        if ws.name.lower() in _FORBIDDEN_WORKSPACE_NAMES:
            return False, "forbidden_privileged_directory"
        if not ws.is_dir():
            return False, "workspace_does_not_exist"
        return True, "ok"

    @staticmethod
    def _build_sanitized_env(workspace: Path) -> dict[str, str]:
        """Strip all Jumi credentials, tokens, and host environment variables."""
        tmp_dir = workspace / ".tmp"
        tmp_dir.mkdir(exist_ok=True)
        return {
            "HOME": str(workspace),
            "TMPDIR": str(tmp_dir),
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "JUMI_POCKET_NETWORK": "DENIED",
            "PYTHONDONTWRITEBYTECODE": "1",
        }

    def run(self, req: ExecutionRequest) -> ExecutionResult:
        ok, reason = self._validate_request(req)
        if not ok:
            return ExecutionResult(
                status=f"denied:{reason}",
                exit_code=None,
                stdout_log="",
                stderr_log=reason,
                duration_seconds=0.0,
                network_allowed=False,
            )

        if self._cancel_event.is_set():
            return ExecutionResult(
                status="killed_by_switch",
                exit_code=None,
                stdout_log="",
                stderr_log="Kill switch is active.",
                duration_seconds=0.0,
                killed_by_switch=True,
                network_allowed=False,
            )

        ws = req.workspace_path.resolve()
        env = self._build_sanitized_env(ws)
        start = time.monotonic()

        def _preexec() -> None:
            try:
                import resource

                resource.setrlimit(
                    resource.RLIMIT_CPU,
                    (req.limits.max_cpu_seconds, req.limits.max_cpu_seconds),
                )
                mem_bytes = req.limits.max_memory_mb * 1024 * 1024
                resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))
            except (ImportError, ValueError, OSError):
                # Enforce best-effort POSIX rlimits where supported.
                pass

        preexec_fn = _preexec if os.name == "posix" else None
        try:
            proc = subprocess.Popen(
                list(req.command),
                cwd=str(ws),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                preexec_fn=preexec_fn,
            )
        except OSError as exc:
            # No such executable on this host (e.g. desktop python3 on
            # Android): fail closed with an honest receipt, never raise.
            return ExecutionResult(
                status="failed:command_not_available",
                exit_code=None,
                stdout_log="",
                stderr_log=str(exc)[:200],
                duration_seconds=round(time.monotonic() - start, 4),
                network_allowed=False,
            )
        with self._lock:
            self._active_proc = proc

        timed_out = False
        killed = False
        try:
            stdout_raw, stderr_raw = proc.communicate(timeout=req.limits.max_wall_seconds)
            if self._cancel_event.is_set():
                killed = True
        except subprocess.TimeoutExpired:
            timed_out = True
            proc.kill()
            stdout_raw, stderr_raw = proc.communicate()
        finally:
            with self._lock:
                self._active_proc = None

        elapsed = time.monotonic() - start
        limit = req.limits.max_log_bytes
        safe_out = str(redact_payload((stdout_raw or "")[:limit], key_name="stdout"))
        safe_err = str(redact_payload((stderr_raw or "")[:limit], key_name="stderr"))

        if killed:
            status = "killed_by_switch"
        elif timed_out:
            status = "timed_out"
        elif proc.returncode == 0:
            status = "completed"
        else:
            status = "failed"

        return ExecutionResult(
            status=status,
            exit_code=proc.returncode,
            stdout_log=safe_out,
            stderr_log=safe_err,
            duration_seconds=round(elapsed, 4),
            killed_by_switch=killed,
            timed_out=timed_out,
            network_allowed=False,
        )
