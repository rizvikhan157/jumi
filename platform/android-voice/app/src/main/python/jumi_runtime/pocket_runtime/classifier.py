"""Deterministic compatibility classifier + matrix for Jumi Pocket Runtime."""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class RepoCategory(str, Enum):
    STATIC_WEB = "static_web"
    REACT_VITE_NODE = "react_vite_node"
    PYTHON = "python"
    WASM = "wasm"
    ANDROID_GRADLE = "android_gradle"
    DOCKER_CONTAINER = "docker_container"
    WINDOWS_NATIVE = "windows_native"
    GPU_HEAVY_ML = "gpu_heavy_ml"
    UNKNOWN = "unknown"


class SupportLevel(str, Enum):
    SUPPORTED = "supported"
    CONDITIONAL = "conditional"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class CompatibilityReport:
    category: RepoCategory
    support_level: SupportLevel
    detected_languages: tuple[str, ...]
    detected_dependencies: tuple[str, ...]
    reason: str
    requires_explicit_approval: bool = True
    recommended_runtime: str = "none"


_GPU_MARKERS = ("torch", "tensorflow", "jax", "cuda", "cudnn", "triton", "bitsandbytes", "deepspeed")
_WINDOWS_EXTS = (".exe", ".dll", ".msi", ".bat", ".ps1", ".sln", ".vcxproj")
_STATIC_EXTS = (".html", ".css", ".svg")


def _iter_repo_files(repo_path: Path, max_files: int = 2000) -> list[Path]:
    files: list[Path] = []
    for path in repo_path.rglob("*"):
        if ".git" in path.parts or "node_modules" in path.parts:
            continue
        if path.is_file():
            files.append(path)
            if len(files) >= max_files:
                break
    return files


def _read_text_safe(path: Path, limit: int = 65536) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")[:limit]
    except OSError:
        return ""


def _parse_package_json(path: Path) -> list[str]:
    try:
        data = json.loads(_read_text_safe(path))
    except json.JSONDecodeError:
        return []
    deps: set[str] = set()
    for section in ("dependencies", "devDependencies"):
        block = data.get(section)
        if isinstance(block, dict):
            deps.update(str(k) for k in block.keys())
    return sorted(deps)


def _parse_requirements(path: Path) -> list[str]:
    deps: list[str] = []
    for raw in _read_text_safe(path).splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        pkg = line.split("==")[0].split(">=")[0].split("<=")[0].split("[")[0].strip()
        if pkg:
            deps.append(pkg)
    return sorted(set(deps))


def classify_repository(repo_path: Path) -> CompatibilityReport:
    """Classify a cloned repository for on-phone Android compatibility.

    Arbitrary repo execution is never promised; unsupported/unknown repos fail closed.
    """
    files = _iter_repo_files(repo_path)
    names = {f.name.lower() for f in files}
    exts = {f.suffix.lower() for f in files}

    languages: set[str] = set()
    dependencies: set[str] = set()

    if ".py" in exts:
        languages.add("python")
    if ".js" in exts or ".jsx" in exts or ".mjs" in exts:
        languages.add("javascript")
    if ".ts" in exts or ".tsx" in exts:
        languages.add("typescript")
    if ".html" in exts:
        languages.add("html")
    if ".css" in exts:
        languages.add("css")
    if ".wasm" in exts:
        languages.add("wasm")
    if ".kt" in exts or ".java" in exts:
        languages.add("kotlin/java")
    if ".rs" in exts:
        languages.add("rust")

    pkg_json = repo_path / "package.json"
    if pkg_json.is_file():
        dependencies.update(_parse_package_json(pkg_json))

    req_txt = repo_path / "requirements.txt"
    if req_txt.is_file():
        dependencies.update(_parse_requirements(req_txt))

    pyproject = repo_path / "pyproject.toml"
    pyproject_text = _read_text_safe(pyproject).lower() if pyproject.is_file() else ""

    # Hard unsupported checks first (fail closed).
    if any(ext in exts for ext in _WINDOWS_EXTS):
        return CompatibilityReport(
            category=RepoCategory.WINDOWS_NATIVE,
            support_level=SupportLevel.UNSUPPORTED,
            detected_languages=tuple(sorted(languages)),
            detected_dependencies=tuple(sorted(dependencies)),
            reason="Contains Windows-native binaries or build files (.exe/.dll/.sln/.ps1) unsupported on Android.",
            recommended_runtime="none",
        )

    if "dockerfile" in names or "docker-compose.yml" in names or "docker-compose.yaml" in names:
        return CompatibilityReport(
            category=RepoCategory.DOCKER_CONTAINER,
            support_level=SupportLevel.UNSUPPORTED,
            detected_languages=tuple(sorted(languages)),
            detected_dependencies=tuple(sorted(dependencies)),
            reason="Docker daemon and Linux kernel namespaces are unavailable on unrooted Android.",
            recommended_runtime="none",
        )

    lower_deps = {d.lower() for d in dependencies}
    if any(m in lower_deps for m in _GPU_MARKERS) or any(m in pyproject_text for m in ("cuda", "torch", "tensorflow")):
        return CompatibilityReport(
            category=RepoCategory.GPU_HEAVY_ML,
            support_level=SupportLevel.UNSUPPORTED,
            detected_languages=tuple(sorted(languages)),
            detected_dependencies=tuple(sorted(dependencies)),
            reason="Requires CUDA/desktop GPU acceleration or large VRAM incompatible with Pocket Runtime.",
            recommended_runtime="none",
        )

    if "build.gradle" in names or "build.gradle.kts" in names or "settings.gradle" in names or "settings.gradle.kts" in names:
        return CompatibilityReport(
            category=RepoCategory.ANDROID_GRADLE,
            support_level=SupportLevel.UNSUPPORTED,
            detected_languages=tuple(sorted(languages)),
            detected_dependencies=tuple(sorted(dependencies)),
            reason=(
                "Android Gradle builds require full JDK + Android SDK (multi-hundred-MB footprint) "
                "and exceed phone RAM/thermal budgets. AndroidIDE is GPLv3 and pattern-only."
            ),
            recommended_runtime="none",
        )

    # Supported / conditional categories.
    if ".wasm" in exts:
        return CompatibilityReport(
            category=RepoCategory.WASM,
            support_level=SupportLevel.SUPPORTED,
            detected_languages=tuple(sorted(languages)),
            detected_dependencies=tuple(sorted(dependencies)),
            reason="WebAssembly module suitable for capability-based sandboxing (Wasmtime Apache-2.0+LLVM pattern).",
            recommended_runtime="wasmtime_pattern",
        )

    if pkg_json.is_file():
        is_vite_or_react = any(d in lower_deps for d in ("react", "vite", "next", "vue"))
        label = "React/Vite/Node" if is_vite_or_react else "Node.js"
        return CompatibilityReport(
            category=RepoCategory.REACT_VITE_NODE,
            support_level=SupportLevel.CONDITIONAL,
            detected_languages=tuple(sorted(languages)),
            detected_dependencies=tuple(sorted(dependencies)),
            reason=(
                f"{label} project requires an isolated JS/Node runtime and explicit approval for "
                "dependency downloads; native C++ addons are unsupported."
            ),
            recommended_runtime="isolated_node_pending_eval",
        )

    if req_txt.is_file() or pyproject.is_file() or ".py" in exts:
        return CompatibilityReport(
            category=RepoCategory.PYTHON,
            support_level=SupportLevel.CONDITIONAL,
            detected_languages=tuple(sorted(languages)),
            detected_dependencies=tuple(sorted(dependencies)),
            reason=(
                "Pure-Python stdlib/compatible code can run in an isolated workspace with resource limits; "
                "C/CUDA extensions require explicit rejection or prebuilt Android wheels."
            ),
            recommended_runtime="isolated_python_restricted",
        )

    if "index.html" in names or any(ext in exts for ext in _STATIC_EXTS):
        return CompatibilityReport(
            category=RepoCategory.STATIC_WEB,
            support_level=SupportLevel.SUPPORTED,
            detected_languages=tuple(sorted(languages)),
            detected_dependencies=tuple(sorted(dependencies)),
            reason="Static web assets (HTML/CSS/SVG) can be previewed locally without server execution.",
            recommended_runtime="local_static_preview",
        )

    return CompatibilityReport(
        category=RepoCategory.UNKNOWN,
        support_level=SupportLevel.UNSUPPORTED,
        detected_languages=tuple(sorted(languages)),
        detected_dependencies=tuple(sorted(dependencies)),
        reason="Unrecognized repository type; Pocket Runtime fails closed.",
        recommended_runtime="none",
    )
