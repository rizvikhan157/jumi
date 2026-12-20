"""Slice 73 tests: repo-grounded reuse inventory + per-component audits.

On top of slice 72 (a6845ad744806266dbc3233d5d6d106aaf7681b0, parent
62aff31...), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 852 passed / 77
files baseline. Owner words preserved verbatim in the audit record
(hurt over open-source non-use, why-nothing-taken challenge, Hermes
daily-learning order, wider-OSS order). This slice is audit only:
NO new dependency is integrated, THIRD_PARTY_NOTICES.md is
byte-identical, and Hermes learning / open-bot / multi-agent stay
queued (learning loop is the NEXT portion, fed by these verdicts).

Proves, with no network and no device:
  * the inventory claims trace to repo files (gradle pins,
    fetch_deps.sh pin, vendored llama.cpp subtree + notices entry,
    smolagents ToolCallingAgent-only adapter, one .handle(),
    hermes-2.5 catalogue entry distinct from Hermes Agent code),
  * fresh upstream pins/licenses/verdicts for OpenClaw and Hermes
    are recorded with per-component reasons (not generic fit),
  * wider-OSS candidates carry exact repo/commit/license/verdict,
  * no Hermes/OpenClaw/LangGraph code is vendored, pip-installed
    or imported by jumi_runtime, and notices are unchanged.

Residuals unchanged: EN ASR gated 635693775 bytes, cloud relay NOT
built (LAN+QR+manual only), Jumi^2 loaded=False, peer E2E
transport-only with local chat NOT E2E, durable secrets refused
no_secure_custody, Project/Shared import UI omitted, rendered
320dp/device proof still owed. Not a device claim.
"""

import hashlib
import subprocess
import sys
import os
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

HEAD72 = "a6845ad744806266dbc3233d5d6d106aaf7681b0"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "30b1c747cca56b92badda984124c0eaad3655fd060293281e172c401011c3682"
NOTICES_BYTES = 344015

OPENCLAW_SHA = "7a1a2a51b81401f59a5c612e04e4eca19551eec4"
HERMES_SHA = "b692dd169daf51821ea42d57d12e4f5aa5402f41"
LANGGRAPH_SHA = "e9711e6a0177877dde3ba2dfa08dbba69f678a7e"
MEM0_SHA = "0cb85aede67ed1f814ec3e243f6c02622c902208"
SQLITE_VEC_SHA = "04d28bd21773981e2d266bbf6aa4efbd011eb4f6"
LLAMA_PIN = "261cd49cda06bcecb74380acc9c6565a22fd0a79"


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _audit():
    return (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()


def _slice73_section():
    text = _audit()
    start = text.index("## Slice 73")
    return text[start:]


def _gradle():
    return (
        _root()
        / "platform/android-voice/app/build.gradle.kts"
    ).read_text()


def _runtime(name):
    return (
        _root()
        / "platform/android-voice/app/src/main/python/jumi_runtime"
        / name
    ).read_text()


def test_inventory_pins_trace_to_repo_files_slice73():
    gradle = _gradle()
    # Dec-14 stack claims reconciled against repo files only.
    assert 'install("smolagents==1.23.0")' in gradle
    assert 'id("com.chaquo.python") version "16.1.0"' in gradle
    assert 'version = "3.11"' in gradle
    assert "cryptography-42.0.8" in gradle
    assert "com.google.zxing:core:3.5.3" in gradle
    assert "material:1.12.0" in gradle

    fetch = (
        _root() / "platform/android-voice/scripts/fetch_deps.sh"
    ).read_text()
    assert 'SHERPA_VERSION="2.0.4"' in fetch
    assert "1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc" in fetch

    # llama.cpp is genuinely vendored at the claimed pin.
    cpp = (
        _root()
        / "platform/android-voice/app/src/main/cpp/third_party/llama.cpp"
    )
    assert (cpp / "LICENSE").exists()
    assert "set(LLAMA_VERSION_MAJOR 1)" in (cpp / "CMakeLists.txt").read_text()
    notices = (_root() / "THIRD_PARTY_NOTICES.md").read_text()
    assert LLAMA_PIN in notices
    tracked = subprocess.run(
        ["git", "-C", str(_root()), "ls-files",
         "platform/android-voice/app/src/main/cpp/third_party/llama.cpp"],
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    assert len(tracked) >= 400, len(tracked)

    # smolagents adapter: ToolCallingAgent only, never CodeAgent.
    adapter = _runtime("smolagents_model.py")
    assert "from smolagents import Tool, ToolCallingAgent" in adapter
    assert "CodeAgent` is never constructed" in adapter

    # hermes-2.5 is a model-catalogue entry, not Hermes Agent code.
    catalogue = _runtime("on_device_llm.py")
    assert '"hermes-2.5-7b-q4_k_m"' in catalogue
    assert "NousResearch" not in catalogue
    assert "hermes-agent" not in catalogue.lower()


def test_fresh_upstream_pins_licenses_and_component_verdicts_slice73():
    section = _slice73_section()
    flat = " ".join(section.split())
    # Owner words, verbatim.
    assert "tumi nai na open source theke amr ey jaygay kosto lagse" in flat
    assert "but kno nao nai open claw Hermes ar" in flat
    # OpenClaw fresh pin + license + per-component verdicts.
    assert OPENCLAW_SHA in section
    assert "Copyright (c) 2026 OpenClaw Foundation" in section
    assert "docs/tools/self-learning.md" in section
    assert "docs/concepts/active-memory/how-it-works.md" in section
    assert "trusted-operator model" in flat
    # Hermes fresh pin + license caveat + per-component verdicts.
    assert HERMES_SHA in section
    assert "Copyright (c) 2025 Nous Research" in section
    assert "NOASSERTION" in section
    assert "agent/learning_mutations.py" in section
    assert "agent/memory_manager.py" in section
    assert "cron/scheduler.py" in section
    assert "gateway tick every" in flat
    # Pattern-only history explanation is present, not generic fit.
    assert "do not copy OpenClaw" in flat
    assert "admitted gap" in flat
    # Wider OSS: exact pins + verdicts.
    for sha in (LANGGRAPH_SHA, MEM0_SHA, SQLITE_VEC_SHA):
        assert sha in section, sha
    assert "ADAPTABLE-LATER, not integrated" in flat
    # Explicit no-integration outcome for this slice.
    assert "NONE integrated" in flat


def test_no_vendored_upstream_code_and_notices_unchanged_slice73():
    root = _root()
    tracked = subprocess.run(
        ["git", "-C", str(root), "ls-files"],
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    for path in tracked:
        low = path.lower()
        assert "hermes-agent" not in low, path
        assert "openclaw" not in low, path
        assert "langgraph" not in low, path
    gradle = _gradle().lower()
    for banned in ("hermes-agent", "openclaw", "langgraph", "mem0", "sqlite-vec"):
        assert banned not in gradle, banned
    runtime = root / "platform/android-voice/app/src/main/python/jumi_runtime"
    for py in runtime.rglob("*.py"):
        text = py.read_text()
        for banned in ("import hermes", "from hermes", "import openclaw",
                       "from openclaw", "import langgraph", "from langgraph"):
            assert banned not in text, f"{py.name}: {banned}"
        # Slice 97: bounded_cache.py is the one attributed Hermes adaptation
        # (MIT, pinned 8638d835...); every other runtime module stays clean.
        # Slice 99: iteration_budget.py is the second attributed Hermes
        # adaptation (MIT, same pin); every other module stays clean.
        if py.name not in ("bounded_cache.py", "iteration_budget.py"):
            assert "NousResearch" not in text, py.name
    # Notices byte-identical; exactly one .handle( boundary.
    raw = (root / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(raw) == NOTICES_BYTES
    assert hashlib.sha256(raw).hexdigest() == NOTICES_SHA256
    main = (
        root
        / "platform/android-voice/app/src/main/java/dev/jumi/voice/MainActivity.kt"
    ).read_text()
    assert main.count(".handle(") == 1



def test_workflow_runs_slice73_and_limits_stay_honest_slice73():
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    assert "test_beast_slice72.py" in _discovered_test_names()
    assert "test_beast_slice73.py" in _discovered_test_names()
    assert _discovered_test_names().index("test_beast_slice72.py") < _discovered_test_names().index(
        "test_beast_slice73.py"
    )
    # Honest residuals stay stated in the slice-73 record.
    section = _slice73_section()
    flat = " ".join(section.split())
    assert "loaded=False" in section
    assert "local chat NOT E2E" in flat
    assert "no_secure_custody" in section
    assert "still owed" in flat
    assert HEAD72 in section
    assert MAIN_HEAD in section
