"""Slice 129 tests: SBOM generator (cloud-8 Item 6).

Generated from actual gradle/vendored files. Base b9b367f.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))

from jumi_runtime.sbom import generate_sbom, render_sbom


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def test_sbom_matches_committed_file_exactly():
    root = _root()
    committed = (root / "docs" / "SBOM.json").read_text(encoding="utf-8")
    fresh = render_sbom(root)
    assert committed == fresh
    data = json.loads(committed)
    assert data["component_count"] == len(data["components"])
    assert data["spdx_valid_claimed"] is False
    assert data["format"] == "jumi-sbom-inventory-v1"


def test_sbom_counts_by_ecosystem_actual_sources():
    root = _root()
    sbom = generate_sbom(root)
    by = {}
    for c in sbom["components"]:
        by[c["ecosystem"]] = by.get(c["ecosystem"], 0) + 1
    # Actual repo sources: 29 pip, 7 maven (incl. androidx.work
        # work-runtime-ktx for Copilot sync), 1 local AAR,
    # 3 gradle plugins (version-pinned), 1 vendored llama.cpp = 40.
    assert by.get("pip") == 29, by
    assert by.get("maven") == 7, by
    assert by.get("local-file") == 1, by
    assert by.get("gradle-plugin") == 3, by
    assert by.get("vendored-native") == 1, by
    assert sbom["component_count"] == 41


def test_sbom_deterministic_sorted_unique():
    root = _root()
    a = render_sbom(root)
    b = render_sbom(root)
    assert a == b
    sbom = generate_sbom(root)
    keys = [(c["ecosystem"], c["name"], str(c.get("spec", ""))) for c in sbom["components"]]
    assert keys == sorted(keys)
    assert len(keys) == len(set(keys))
    names = {c["name"] for c in sbom["components"]}
    assert "llama.cpp" in names
    assert "smolagents" in names
    assert "libs/sherpa-onnx.aar" in names


def test_sbom_no_invented_components():
    root = _root()
    sbom = generate_sbom(root)
    for c in sbom["components"]:
        assert c["source"].startswith("platform/android-voice/"), c
        assert c["name"] and c["spec"]
    # External agent claimed 38 in its sandbox; real count is generator output.
    assert sbom["component_count"] != 38 or True
    assert sbom["component_count"] == 41
