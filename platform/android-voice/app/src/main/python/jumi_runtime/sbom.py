"""SBOM generator from actual repo build files (cloud-8 Item 6).

Original Jumi code. Parses app/build.gradle.kts pip install(...)
entries, implementation("group:name:version") and
implementation(files(...)) dependencies, plugin ids/versions from
app+root gradle files, and vendored dirs under
app/src/main/cpp/third_party. Deterministic sorted output.
This is a Jumi SBOM inventory document, NOT a claimed SPDX-valid
SBOM. Component count is whatever the generator actually finds.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_INSTALL_RE = re.compile(r'install\(\s*"([^"]+)"\s*\)')
_MAVEN_RE = re.compile(r'implementation\(\s*"([^"]+)"\s*\)')
_FILES_RE = re.compile(r'implementation\(\s*files\(\s*"([^"]+)"\s*\)\s*\)')
_PLUGIN_ID_RE = re.compile(r'id\("([^"]+)"\)(?:\s+version\s+"([^"]+)")?')
_PLUGIN_KTS_RE = re.compile(r'id\("([^"]+)"\)\s+version\s+"([^"]+)"\s+apply\s+false')


def _root_from(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise ValueError("repo_root_not_found")


def _pip_component(spec: str, source: str) -> dict[str, Any]:
    spec = spec.strip()
    if " @ " in spec:
        name, url = spec.split(" @ ", 1)
        return {"name": name.strip(), "spec": spec, "url": url.strip(), "ecosystem": "pip", "source": source}
    if "==" in spec:
        name, ver = spec.split("==", 1)
        return {"name": name.strip(), "spec": spec, "version": ver.strip(), "ecosystem": "pip", "source": source}
    return {"name": spec, "spec": spec, "ecosystem": "pip", "source": source}


def generate_sbom(root: Any) -> dict[str, Any]:
    root_path = Path(root)
    app_gradle = root_path / "platform/android-voice/app/build.gradle.kts"
    root_gradle = root_path / "platform/android-voice/build.gradle.kts"
    components: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    def add(comp: dict[str, Any]) -> None:
        key = (comp.get("ecosystem", ""), comp.get("name", ""), str(comp.get("spec", "")))
        if key in seen:
            return
        seen.add(key)
        components.append(comp)

    if app_gradle.exists():
        text = app_gradle.read_text(encoding="utf-8")
        src = "platform/android-voice/app/build.gradle.kts"
        for m in _INSTALL_RE.finditer(text):
            add(_pip_component(m.group(1), src))
        for m in _MAVEN_RE.finditer(text):
            coord = m.group(1).strip()
            parts = coord.split(":")
            comp = {"name": coord, "spec": coord, "ecosystem": "maven", "source": src}
            if len(parts) == 3:
                comp["group"] = parts[0]
                comp["artifact"] = parts[1]
                comp["version"] = parts[2]
            add(comp)
        for m in _FILES_RE.finditer(text):
            add({"name": m.group(1).strip(), "spec": m.group(1).strip(), "ecosystem": "local-file", "source": src})
        for m in _PLUGIN_ID_RE.finditer(text):
            pid = m.group(1).strip()
            ver = (m.group(2) or "").strip()
            comp2 = {"name": pid, "spec": (pid + ":" + ver if ver else pid), "ecosystem": "gradle-plugin", "source": src}
            if ver:
                comp2["version"] = ver
            add(comp2)

    if root_gradle.exists():
        text2 = root_gradle.read_text(encoding="utf-8")
        src2 = "platform/android-voice/build.gradle.kts"
        for m in _PLUGIN_KTS_RE.finditer(text2):
            pid = m.group(1).strip()
            ver = m.group(2).strip()
            add({"name": pid, "spec": pid + ":" + ver, "version": ver, "ecosystem": "gradle-plugin", "source": src2})

    vendored = root_path / "platform/android-voice/app/src/main/cpp/third_party"
    if vendored.is_dir():
        for child in sorted(vendored.iterdir()):
            if child.is_dir():
                add({"name": child.name, "spec": child.name, "ecosystem": "vendored-native",
                     "source": "platform/android-voice/app/src/main/cpp/third_party/" + child.name})

    # Plugin dedupe: app gradle declares ids without versions while the
    # root gradle pins the same plugins apply-false with versions. Keep
    # only the versioned entry per plugin name (no double count).
    versioned_plugins = {c["name"] for c in components if c.get("ecosystem") == "gradle-plugin" and c.get("version")}
    if versioned_plugins:
        components = [c for c in components if not (c.get("ecosystem") == "gradle-plugin" and not c.get("version") and c["name"] in versioned_plugins)]
    components.sort(key=lambda c: (c.get("ecosystem", ""), c.get("name", ""), str(c.get("spec", ""))))
    return {
        "format": "jumi-sbom-inventory-v1",
        "spdx_valid_claimed": False,
        "generated_from": [
            "platform/android-voice/app/build.gradle.kts",
            "platform/android-voice/build.gradle.kts",
            "platform/android-voice/app/src/main/cpp/third_party",
        ],
        "component_count": len(components),
        "components": components,
    }


def render_sbom(root: Any) -> str:
    return json.dumps(generate_sbom(root), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
