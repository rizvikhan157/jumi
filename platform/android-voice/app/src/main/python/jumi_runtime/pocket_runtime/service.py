"""End-to-end Pocket Runtime service (repo-link -> inspect -> report -> approve -> run)."""

from __future__ import annotations

import re
import difflib
import hashlib
import os
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from .classifier import SupportLevel
from .importer import ImportAssessment, PocketRepoImporter
from .sandbox import ExecutionRequest, ExecutionResult, IsolatedWorkspaceRunner, ResourceLimits

_ALLOWED_SCHEMES = frozenset({"https"})
_FORBIDDEN_URL_CHARS = re.compile(r"[\s;&|`$<>]")
_GITHUB_PART = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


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
    """Accept only a public github.com owner/repository URL."""
    raw = repo_ref.strip()
    if not raw:
        raise ValueError("Repository link must not be empty.")
    if _FORBIDDEN_URL_CHARS.search(raw):
        raise ValueError("Repository link contains forbidden characters.")

    parsed = urlparse(raw)
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES:
        raise ValueError("Only https:// GitHub repository links are accepted.")
    if "@" in parsed.netloc or parsed.username or parsed.password:
        raise ValueError("Embedded credentials in repository URLs are not allowed.")
    if (parsed.hostname or "").lower() != "github.com" or parsed.port not in (None, 443):
        raise ValueError("Only the public github.com host is allowed.")
    if parsed.query or parsed.fragment:
        raise ValueError("Query strings and fragments are not accepted in repository links.")
    parts = parsed.path.strip("/").split("/")
    if len(parts) != 2:
        raise ValueError("Repository URL must contain exactly owner/repository.")
    owner, repo = parts
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not _GITHUB_PART.fullmatch(owner) or not _GITHUB_PART.fullmatch(repo):
        raise ValueError("Repository owner or name is invalid.")
    if owner in {".", ".."} or repo in {".", ".."}:
        raise ValueError("Repository path is invalid.")
    return "url", f"https://github.com/{owner}/{repo}"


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
        if kind != "url":
            raise ValueError("Only GitHub URLs can be imported from Pocket Runtime.")
        if self._cloner is None:
            raise RuntimeError("GitHub archive import transport is unavailable.")
        staging = self.root / "_staging_import"
        staging.mkdir(parents=True, exist_ok=True)
        clone_target = staging / f"import_{len(self._assessments) + 1}"
        if clone_target.exists():
            import shutil

            shutil.rmtree(clone_target)
        clone_target.mkdir(parents=True, exist_ok=True)
        self._cloner(value, clone_target)
        assessment = self.importer.import_local_snapshot(clone_target, source_label=value)

        self._assessments[assessment.workspace_id] = assessment
        return self._to_card(assessment)

    def submit_local_snapshot(self, source_dir: Path, *, source_label: str = "") -> PocketInspectionCard:
        """Import a caller-selected snapshot; the Android repo-link screen does not expose this path."""
        assessment = self.importer.import_local_snapshot(source_dir, source_label=source_label)
        self._assessments[assessment.workspace_id] = assessment
        return self._to_card(assessment)

    def _file_path(self, workspace_id: str, relative_path: str) -> tuple[ImportAssessment, Path]:
        assessment = self._assessments.get(workspace_id)
        if assessment is None:
            raise KeyError("unknown_workspace")
        if not relative_path or "\\" in relative_path or "\x00" in relative_path:
            raise ValueError("invalid_relative_path")
        parts = relative_path.split("/")
        if any(p in ("", ".", "..") for p in parts) or parts[0] in {".git", ".tmp"}:
            raise ValueError("invalid_relative_path")
        root = assessment.workspace_path.resolve()
        current = root
        for part in parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("symlink_path_rejected")
        resolved = current.resolve(strict=False)
        if not resolved.is_relative_to(root):
            raise ValueError("workspace_path_escape")
        return assessment, resolved

    def list_files(self, workspace_id: str, *, limit: int = 500) -> list[str]:
        assessment = self._assessments.get(workspace_id)
        if assessment is None:
            raise KeyError("unknown_workspace")
        root = assessment.workspace_path.resolve()
        out: list[str] = []
        for path in sorted(root.rglob("*")):
            rel = path.relative_to(root)
            if any(part in {".git", ".tmp", "node_modules"} for part in rel.parts):
                continue
            if path.is_symlink() or not path.is_file():
                continue
            out.append(rel.as_posix())
            if len(out) >= max(1, min(limit, 1000)):
                break
        return out

    def read_file(self, workspace_id: str, relative_path: str, *, max_bytes: int = 512 * 1024) -> tuple[str, str]:
        _, path = self._file_path(workspace_id, relative_path)
        if not path.is_file() or path.stat().st_size > max_bytes:
            raise ValueError("file_missing_or_too_large")
        data = path.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("file_is_not_utf8_text") from exc
        return text, hashlib.sha256(data).hexdigest()

    def search_files(self, workspace_id: str, query: str, *, limit: int = 100) -> list[str]:
        needle = query.strip().lower()
        if not needle:
            raise ValueError("search_query_required")
        hits: list[str] = []
        for rel in self.list_files(workspace_id, limit=1000):
            try:
                text, _ = self.read_file(workspace_id, rel, max_bytes=256 * 1024)
            except (OSError, ValueError):
                continue
            if needle in text.lower():
                hits.append(rel)
                if len(hits) >= max(1, min(limit, 200)):
                    break
        return hits

    def preview_edit(self, workspace_id: str, relative_path: str, replacement: str) -> tuple[str, str, str]:
        old, old_sha = self.read_file(workspace_id, relative_path)
        if len(replacement.encode("utf-8")) > 512 * 1024:
            raise ValueError("replacement_too_large")
        diff = "".join(difflib.unified_diff(
            old.splitlines(keepends=True), replacement.splitlines(keepends=True),
            fromfile=f"a/{relative_path}", tofile=f"b/{relative_path}",
        ))
        new_sha = hashlib.sha256(replacement.encode("utf-8")).hexdigest()
        return old_sha, new_sha, diff[:128 * 1024]

    def apply_edit(
        self, workspace_id: str, relative_path: str, replacement: str,
        *, expected_sha256: str, user_confirmed: bool,
    ) -> str:
        if not user_confirmed:
            raise PermissionError("explicit_edit_approval_required")
        assessment, path = self._file_path(workspace_id, relative_path)
        old, actual_sha = self.read_file(workspace_id, relative_path)
        if actual_sha != expected_sha256:
            raise RuntimeError("edit_conflict_file_changed_since_preview")
        del old
        payload = replacement.encode("utf-8")
        if len(payload) > 512 * 1024:
            raise ValueError("replacement_too_large")
        fd, tmp_name = tempfile.mkstemp(prefix=".jumi-edit-", dir=str(path.parent))
        try:
            with os.fdopen(fd, "wb") as out:
                out.write(payload)
                out.flush()
                os.fsync(out.fileno())
            os.replace(tmp_name, path)
        finally:
            try:
                os.unlink(tmp_name)
            except FileNotFoundError:
                pass
        # Re-run scans after an approved edit so the displayed risk report cannot go stale.
        from .classifier import classify_repository
        from .security_report import scan_repository_security
        updated = replace(
            assessment,
            compatibility=classify_repository(assessment.workspace_path),
            security=scan_repository_security(assessment.workspace_path),
            run_approved_by_user=False,
            dependency_download_approved=False,
        )
        self._assessments[workspace_id] = updated
        return hashlib.sha256(payload).hexdigest()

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
