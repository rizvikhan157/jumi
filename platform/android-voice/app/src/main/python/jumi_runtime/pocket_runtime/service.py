"""End-to-end Pocket Runtime service (repo-link -> inspect -> report -> approve -> run)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from .classifier import SupportLevel
from .importer import ImportAssessment, PocketRepoImporter
from .sandbox import ExecutionRequest, ExecutionResult, IsolatedWorkspaceRunner, ResourceLimits

_ALLOWED_SCHEMES = frozenset({"https"})
_FORBIDDEN_URL_CHARS = re.compile(r"[\s;&|`$<>]")


@dataclass(frozen=True)
class PocketInspectionCard:
    workspace_id: str
    source_label: str
    category: str
    support_level: str
    detected_languages: tuple[str, ...]
    detected_dependencies: tuple[str, ...]
    compatibility_reason: str
    security_overall_severity: str
    security_findings: tuple[dict[str, str], ...]
    run_approved: bool
    dependency_download_approved: bool
    can_run: bool
    block_reason: str
    network_policy: str = "denied_by_default"
    personal_memory_access: bool = False
    credentials_access: bool = False


@dataclass(frozen=True)
class PocketRunReceipt:
    workspace_id: str
    status: str
    exit_code: int | None
    stdout_log: str
    stderr_log: str
    duration_seconds: float
    killed_by_switch: bool
    timed_out: bool
    network_allowed: bool = False
    limits: dict[str, float | int] = field(default_factory=dict)


ClonerFn = Callable[[str, Path], None]


def validate_repo_link(repo_ref: str) -> tuple[str, str]:
    """Validate a user-submitted repository link or local snapshot path.

    Returns ("url", normalized_url) or ("local", path_str).
    Rejects unsafe schemes, embedded credentials, and shell metacharacters.
    """
    raw = repo_ref.strip()
    if not raw:
        raise ValueError("Repository link must not be empty.")
    if _FORBIDDEN_URL_CHARS.search(raw):
        raise ValueError("Repository link contains forbidden characters.")

    parsed = urlparse(raw)
    if parsed.scheme:
        if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
            raise ValueError(f"Unsupported repository scheme '{parsed.scheme}'; only https:// is allowed.")
        if parsed.username or parsed.password:
            raise ValueError("Embedded credentials in repository URLs are not allowed.")
        if not parsed.netloc or not parsed.path or parsed.path == "/":
            raise ValueError("Repository URL must include a host and repository path.")
        return "url", raw

    return "local", raw


class PocketRuntimeService:
    """High-level caller entry point for Jumi Pocket Runtime."""

    def __init__(
        self,
        app_private_workspaces_root: Path,
        *,
        cloner: ClonerFn | None = None,
    ) -> None:
        self.root = app_private_workspaces_root.resolve()
        self.importer = PocketRepoImporter(self.root)
        self.runner = IsolatedWorkspaceRunner(self.root)
        self._cloner = cloner
        self._assessments: dict[str, ImportAssessment] = {}

    @staticmethod
    def _to_card(assessment: ImportAssessment) -> PocketInspectionCard:
        can_run, reason = assessment.can_request_run()
        findings = tuple(
            {
                "code": f.code,
                "severity": f.severity.value,
                "file": f.file_rel_path,
                "detail": f.detail,
            }
            for f in assessment.security.findings
        )
        return PocketInspectionCard(
            workspace_id=assessment.workspace_id,
            source_label=assessment.source_label,
            category=assessment.compatibility.category.value,
            support_level=assessment.compatibility.support_level.value,
            detected_languages=assessment.compatibility.detected_languages,
            detected_dependencies=assessment.compatibility.detected_dependencies,
            compatibility_reason=assessment.compatibility.reason,
            security_overall_severity=assessment.security.overall_severity.value,
            security_findings=findings,
            run_approved=assessment.run_approved_by_user,
            dependency_download_approved=assessment.dependency_download_approved,
            can_run=can_run,
            block_reason="" if can_run else reason,
        )

    def submit_repo_link(self, repo_link: str) -> PocketInspectionCard:
        """Accept a repo link, stage into isolated workspace, classify and scan."""
        kind, value = validate_repo_link(repo_link)
        if kind == "local":
            assessment = self.importer.import_local_snapshot(Path(value), source_label=Path(value).name)
        else:
            if self._cloner is None:
                raise RuntimeError(
                    "Remote git clone transport is not wired in this offline runtime; "
                    "attach a sandboxed cloner or import a local snapshot."
                )
            staging = self.root / "_staging_clone"
            staging.mkdir(parents=True, exist_ok=True)
            clone_target = staging / f"clone_{len(self._assessments) + 1}"
            if clone_target.exists():
                import shutil

                shutil.rmtree(clone_target)
            clone_target.mkdir(parents=True, exist_ok=True)
            self._cloner(value, clone_target)
            assessment = self.importer.import_local_snapshot(clone_target, source_label=value)

        self._assessments[assessment.workspace_id] = assessment
        return self._to_card(assessment)

    def approve_inspection(
        self,
        workspace_id: str,
        *,
        user_confirmed: bool,
        allow_dependency_download: bool = False,
    ) -> PocketInspectionCard:
        if not user_confirmed:
            raise PermissionError("Explicit user approval is required before running any imported repository.")
        assessment = self._assessments.get(workspace_id)
        if assessment is None:
            raise KeyError(f"Unknown workspace: {workspace_id}")
        if assessment.compatibility.support_level == SupportLevel.UNSUPPORTED:
            raise ValueError(f"Unsupported repository cannot be approved: {assessment.compatibility.reason}")
        updated = self.importer.approve_run(assessment, allow_dependency_download=allow_dependency_download)
        self._assessments[workspace_id] = updated
        return self._to_card(updated)

    def run_workspace(
        self,
        workspace_id: str,
        command: tuple[str, ...],
        *,
        requires_dependency_download: bool = False,
        limits: ResourceLimits | None = None,
    ) -> PocketRunReceipt:
        assessment = self._assessments.get(workspace_id)
        if assessment is None:
            raise KeyError(f"Unknown workspace: {workspace_id}")
        if assessment.compatibility.support_level == SupportLevel.UNSUPPORTED:
            return PocketRunReceipt(
                workspace_id=workspace_id,
                status="denied:unsupported_repo",
                exit_code=None,
                stdout_log="",
                stderr_log=assessment.compatibility.reason,
                duration_seconds=0.0,
                killed_by_switch=False,
                timed_out=False,
            )

        effective_limits = limits or ResourceLimits()
        res: ExecutionResult = self.runner.run(
            ExecutionRequest(
                workspace_path=assessment.workspace_path,
                command=command,
                user_approved=assessment.run_approved_by_user,
                allow_network=False,
                requires_dependency_download=requires_dependency_download,
                dependency_download_approved=assessment.dependency_download_approved,
                limits=effective_limits,
            )
        )
        return PocketRunReceipt(
            workspace_id=workspace_id,
            status=res.status,
            exit_code=res.exit_code,
            stdout_log=res.stdout_log,
            stderr_log=res.stderr_log,
            duration_seconds=res.duration_seconds,
            killed_by_switch=res.killed_by_switch,
            timed_out=res.timed_out,
            network_allowed=res.network_allowed,
            limits={
                "max_cpu_seconds": effective_limits.max_cpu_seconds,
                "max_memory_mb": effective_limits.max_memory_mb,
                "max_wall_seconds": effective_limits.max_wall_seconds,
            },
        )

    def kill_workspace(self) -> None:
        self.runner.trigger_kill_switch()

    def get_inspection(self, workspace_id: str) -> PocketInspectionCard:
        assessment = self._assessments.get(workspace_id)
        if assessment is None:
            raise KeyError(f"Unknown workspace: {workspace_id}")
        return self._to_card(assessment)

    def list_workspaces(self) -> list[PocketInspectionCard]:
        return [self._to_card(a) for a in self._assessments.values()]
