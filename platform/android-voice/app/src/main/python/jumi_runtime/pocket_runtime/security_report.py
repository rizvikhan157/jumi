"""Static pre-run security risk scanner for imported Pocket Runtime repositories."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class RiskSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class RiskFinding:
    code: str
    severity: RiskSeverity
    file_rel_path: str
    detail: str


@dataclass(frozen=True)
class SecurityRiskReport:
    findings: tuple[RiskFinding, ...]
    overall_severity: RiskSeverity
    safe_for_auto_run: bool = False  # Always False: explicit user approval required.


_PATTERNS: tuple[tuple[str, RiskSeverity, re.Pattern[str], str], ...] = (
    (
        "shell_exec",
        RiskSeverity.HIGH,
        re.compile(r"\b(subprocess\.|os\.system\(|child_process|Runtime\.getRuntime\(\)\.exec)"),
        "Spawns OS subprocesses or shell commands.",
    ),
    (
        "credential_env_access",
        RiskSeverity.HIGH,
        re.compile(r"(AWS_SECRET|OPENAI_API_KEY|GITHUB_TOKEN|ANDROID_KEYSTORE|/data/data/|shared_prefs)", re.IGNORECASE),
        "References credentials, tokens, or Android app-private paths.",
    ),
    (
        "network_access",
        RiskSeverity.MEDIUM,
        re.compile(r"\b(requests\.|urllib\.|httpx\.|fetch\(|axios\.|socket\.)"),
        "Performs network calls (denied by default in Pocket Runtime).",
    ),
    (
        "dynamic_eval",
        RiskSeverity.HIGH,
        re.compile(r"\b(eval\(|exec\(|new Function\()"),
        "Uses dynamic code evaluation.",
    ),
    (
        "postinstall_script",
        RiskSeverity.HIGH,
        re.compile(r'"(preinstall|install|postinstall)"\s*:'),
        "Defines npm install lifecycle script (runs automatically during npm install).",
    ),
)

_SCANNABLE_EXTS = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".json", ".sh", ".html"}


def scan_repository_security(repo_path: Path, *, max_files: int = 500) -> SecurityRiskReport:
    """Scan repo statically without executing any code."""
    root = repo_path.resolve()
    findings: list[RiskFinding] = []
    scanned = 0

    for path in root.rglob("*"):
        if ".git" in path.parts or "node_modules" in path.parts:
            continue
        if path.is_symlink():
            try:
                target = path.resolve()
                if not target.is_relative_to(root):
                    findings.append(
                        RiskFinding(
                            code="symlink_escape",
                            severity=RiskSeverity.HIGH,
                            file_rel_path=str(path.relative_to(root)),
                            detail="Symlink points outside isolated workspace root.",
                        )
                    )
            except OSError:
                findings.append(
                    RiskFinding(
                        code="broken_symlink",
                        severity=RiskSeverity.MEDIUM,
                        file_rel_path=str(path.relative_to(root)),
                        detail="Broken or unreadable symlink detected.",
                    )
                )
            continue

        if not path.is_file() or path.suffix.lower() not in _SCANNABLE_EXTS:
            continue
        if scanned >= max_files:
            break
        scanned += 1
        rel = str(path.relative_to(root))
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")[:131072]
        except OSError:
            continue
        for code, severity, pattern, detail in _PATTERNS:
            if pattern.search(content):
                findings.append(RiskFinding(code=code, severity=severity, file_rel_path=rel, detail=detail))

    if any(f.severity == RiskSeverity.HIGH for f in findings):
        overall = RiskSeverity.HIGH
    elif any(f.severity == RiskSeverity.MEDIUM for f in findings):
        overall = RiskSeverity.MEDIUM
    else:
        overall = RiskSeverity.LOW

    return SecurityRiskReport(
        findings=tuple(findings),
        overall_severity=overall,
        safe_for_auto_run=False,
    )
