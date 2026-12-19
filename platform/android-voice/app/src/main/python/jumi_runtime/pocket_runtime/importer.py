"""Isolated repository import & assessment pipeline (no execution before approval)."""

from __future__ import annotations

import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

from .classifier import CompatibilityReport, SupportLevel, classify_repository
from .security_report import SecurityRiskReport, scan_repository_security


@dataclass(frozen=True)
class ImportAssessment:
    workspace_id: str
    workspace_path: Path
    source_label: str
    compatibility: CompatibilityReport
    security: SecurityRiskReport
    run_approved_by_user: bool = False
    dependency_download_approved: bool = False

    def can_request_run(self) -> tuple[bool, str]:
        if self.compatibility.support_level == SupportLevel.UNSUPPORTED:
            return False, f"unsupported_repo:{self.compatibility.reason}"
        if not self.run_approved_by_user:
            return False, "explicit_user_approval_required_before_run"
        return True, "approved"


class PocketRepoImporter:
    """Imports a repo into an isolated app-private workspace and produces reports."""

    def __init__(self, app_private_workspaces_root: Path) -> None:
        self.root = app_private_workspaces_root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _allocate_workspace(self) -> tuple[str, Path]:
        workspace_id = uuid.uuid4().hex[:12]
        dest = (self.root / workspace_id).resolve()
        if not dest.is_relative_to(self.root):
            raise ValueError("Workspace path escaped app-private root.")
        return workspace_id, dest

    def import_local_snapshot(self, source_dir: Path, *, source_label: str = "") -> ImportAssessment:
        """Copy a local repo snapshot into an isolated workspace (symlinks NOT followed)."""
        src = source_dir.resolve()
        if not src.is_dir():
            raise FileNotFoundError(f"Source repository directory not found: {src}")

        workspace_id, dest = self._allocate_workspace()
        shutil.copytree(
            src,
            dest,
            symlinks=True,
            ignore=shutil.ignore_patterns(".git", "__pycache__"),
        )
        compat = classify_repository(dest)
        security = scan_repository_security(dest)
        return ImportAssessment(
            workspace_id=workspace_id,
            workspace_path=dest,
            source_label=source_label or src.name,
            compatibility=compat,
            security=security,
            run_approved_by_user=False,
            dependency_download_approved=False,
        )

    def approve_run(
        self,
        assessment: ImportAssessment,
        *,
        allow_dependency_download: bool = False,
    ) -> ImportAssessment:
        if assessment.compatibility.support_level == SupportLevel.UNSUPPORTED:
            raise ValueError(f"Cannot approve unsupported repository: {assessment.compatibility.reason}")
        return ImportAssessment(
            workspace_id=assessment.workspace_id,
            workspace_path=assessment.workspace_path,
            source_label=assessment.source_label,
            compatibility=assessment.compatibility,
            security=assessment.security,
            run_approved_by_user=True,
            dependency_download_approved=allow_dependency_download,
        )
