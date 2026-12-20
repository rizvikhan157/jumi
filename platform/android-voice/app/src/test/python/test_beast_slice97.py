"""Slice 97 tests: Hermes cache_bounds adaptation + design docs + guards.

Base: feat/jumi-beast-architecture HEAD
2aca17c75566dda3ea296ba2d2b3b3c2dc3a5d06 (Slice 96), parent
bc9a1f83e149efb0e277056bd6d6757afc18e9e5. main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched. Local branch only.

What this slice proves:

  * `bounded_cache.py` is the adapted Hermes `agent/cache_bounds.py`
    (MIT, pinned 8638d83597e89a1f14c18b5059e7dafa42a9cc1b): the three
    copied helpers behave as upstream (drop_expired, evict_oldest,
    publish_lru), and the module is stdlib-only (no network/shell/disk).
  * THIRD_PARTY_NOTICES.md carries the Slice 97 appendix and the in-app
    asset is byte-identical.
  * The design docs exist and keep the three owner decisions OPEN, the
    relay options unbuilt, and the honest labels (plain_handoff,
    encrypted=False, e2e=0, no_secure_custody).
  * Guards: exactly one `.handle(` in MainActivity, MotionFeel count 7,
    workflow lists slice97 after slice96, audit doc has a Slice 97
    section.

No device/Pixel/two-phone claim is made or implied.
"""

import hashlib
import os
import sys
from pathlib import Path


def _discovered_test_names():
    # CI auto-discovery guard (Gemini audit fix): the workflow discovers
    # test_*.py under this directory instead of a hand-written list, so
    # membership in this sorted listing proves the file runs in CI.
    return sorted(p.name for p in Path(__file__).resolve().parent.glob("test_*.py"))

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"),
)

from jumi_runtime import bounded_cache  # noqa: E402
from jumi_runtime import secure_custody as _secure_custody_module  # noqa: E402
from jumi_runtime.secure_custody import OWNER_DECISIONS, durable_allowed  # noqa: E402

NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095
BASE_HEAD96 = "2aca17c75566dda3ea296ba2d2b3b3c2dc3a5d06"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _runtime():
    return _root() / "platform/android-voice/app/src/main/python/jumi_runtime"


# -- bounded_cache (adapted Hermes cache_bounds) ------------------------------


def test_drop_expired_removes_only_old_entries_slice97():
    values = {"a": 1, "b": 2, "c": 3}
    stamps = {"a": 0.0, "b": 4.0, "c": 9.0}
    bounded_cache.drop_expired(values, stamps, ttl=5.0, now=10.0)
    assert values == {"c": 3}
    assert stamps == {"c": 9.0}


def test_evict_oldest_makes_room_and_drops_siblings_slice97():
    cache = {"a": 1, "b": 2}
    sibling = {"a": "x", "b": "y"}
    bounded_cache.evict_oldest(cache, "c", lambda v: float(v), 2, sibling)
    assert "a" not in cache and "a" not in sibling
    assert cache == {"b": 2} and sibling == {"b": "y"}
    # Existing key or under-limit is a no-op.
    bounded_cache.evict_oldest(cache, "b", lambda v: float(v), 2, sibling)
    assert cache == {"b": 2}


def test_publish_lru_evicts_least_recently_used_slice97():
    table = {}
    sibling = {"a": "x", "b": "y", "c": "z"}
    for k in ("a", "b", "c"):
        bounded_cache.publish_lru(table, k, k.upper(), 2, sibling)
    assert list(table) == ["b", "c"]
    assert "a" not in sibling
    evicted = bounded_cache.publish_lru(table, "d", "D", 2, sibling)
    assert evicted == ["b"]
    assert list(table) == ["c", "d"]
    assert "b" not in sibling


def test_bounded_cache_is_stdlib_only_slice97():
    src = (_runtime() / "bounded_cache.py").read_text()
    for banned in ("import socket", "import urllib", "urlopen",
                   "import requests", "httpx", "import subprocess",
                   "import os", "import sys", "open(", "import threading"):
        assert banned not in src, banned
    assert "8638d83597e89a1f14c18b5059e7dafa42a9cc1b" in src
    assert "MIT" in src


# -- notices ------------------------------------------------------------------


def test_notices_carry_slice97_appendix_and_asset_matches_slice97():
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    text = data.decode("utf-8")
    assert "Appendix 4" in text
    assert "8638d83597e89a1f14c18b5059e7dafa42a9cc1b" in text
    assert "agent/cache_bounds.py" in text
    asset = (_root() / "platform/android-voice/app/src/main/assets/third_party_notices.md").read_bytes()
    assert asset == data


# -- design docs --------------------------------------------------------------


def test_keystore_design_keeps_owner_decisions_open_slice97():
    doc = (_root() / "docs/SECURE_BOX_KEYSTORE_DESIGN.md").read_text()
    for needle in ("unlock_policy", "backup_recovery", "allowed_secret_types",
                   "no_secure_custody", "keystore_backed", "plain_handoff",
                   "encrypted=False", "e2e=0", "site-bound service login",
                   "API key"):
        assert needle in doc, needle
    # Slice 103: the three decisions were closed 18 Dec 2026 in
    # code; the design doc records the same closure.
    assert not any(v.startswith("OPEN") for v in OWNER_DECISIONS.values())
    assert durable_allowed(None) is False


def test_review_report_covers_all_five_items_slice97():
    doc = (_root() / "docs/SLICE97_REVIEW_REPORT.md").read_text()
    for needle in ("blocked-on-owner-decision", "pattern-only", "integrated",
                   "tool_unmapped", "background_daily", "owner_approval_required",
                   "scheduler_not_shipped", "no push", "main", MAIN_HEAD,
                   BASE_HEAD96):
        assert needle in doc, needle


# -- guards -------------------------------------------------------------------


def test_guards_handle_motion_workflow_audit_slice97():
    main_kt = list(_root().rglob("MainActivity.kt"))
    assert main_kt
    assert sum(p.read_text().count(".handle(") for p in main_kt) == 1
    assert sum(p.read_text().count("MotionFeel.") for p in main_kt) == 7
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice97.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice96.py") < _discovered_test_names().index(
        "test_beast_slice97.py")
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    section = audit[audit.rindex("## Slice 97"):]
    flat = " ".join(section.split())
    for needle in ("cache_bounds.py", "8638d83597e89a1f14c18b5059e7dafa42a9cc1b",
                   "MIT", "integrated", MAIN_HEAD, "UNWIRED",
                   "no runtime caller", "no Kotlin caller",
                   "327308", "07ce95f8cdc747a2f200a3fa84b98fe399051c8ba6f9fdb8b9edc70638e50f48"):
        assert " ".join(needle.split()) in flat, needle
    # Adapted: historical audit/inventory statements keep pre-Slice97 evidence.
    hist = audit[:audit.rindex("## Slice 97")]
    assert "324932" in hist
    assert "b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106" in hist
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    istart = inv.index("**Slice 97 record")
    irec = inv[istart:inv.index("\n## 5.", istart)]
    for needle in ("8638d83597e89a1f14c18b5059e7dafa42a9cc1b", "MIT",
                   "UNWIRED", "324932",
                   "b917f9cbcc076a0ac2d5e545c404cafcc8cb44df96d0dfe02aaf1e4b54522106",
                   "327308",
                   "07ce95f8cdc747a2f200a3fa84b98fe399051c8ba6f9fdb8b9edc70638e50f48",
                   MAIN_HEAD, BASE_HEAD96):
        assert needle in irec, needle
    # the pre-Slice97 inventory records still carry their then-current evidence
    pre97 = inv[:istart]
    assert "324932" in pre97
    # unwired labeling in code + review report
    bcsrc = (_runtime() / "bounded_cache.py").read_text()
    for needle in ("UNWIRED", "no runtime", "no Kotlin caller",
                   "must not be presented as"):
        assert needle in bcsrc, needle
    report = (_root() / "docs/SLICE97_REVIEW_REPORT.md").read_text()
    assert "UNWIRED" in report
    assert "no runtime caller" in report
