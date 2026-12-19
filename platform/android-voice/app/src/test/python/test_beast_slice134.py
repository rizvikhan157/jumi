"""Slice 134: fail-closed runtime compatibility and local SDK signing status."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "main", "python"))
from jumi_runtime.engine_abstraction import runtime_compatibility_status
from jumi_runtime.tool_registry import build_typed_registry, mcp_tools_export, validate_mcp_export, mcp_export_status, signed_tool_registry_status, sign_tool_registry

def test_android_runtime_candidates_are_explicitly_rejected_or_off():
    status=runtime_compatibility_status()
    for name in ("cedar_policy", "google_tink", "gpu_runtime", "npu_runtime", "speculative_decoding"):
        assert status[name]["integrated"] is False
        assert status[name]["status"] in ("rejected_pending_android_proof", "rejected_no_phone_runtime_proof", "not_wired")
    assert status["llguidance"]["enabled"] is False
    assert status["llguidance"]["build_flag"] == "LLAMA_LLGUIDANCE=OFF"
    assert status["engine_registry"] == "existing_engine_abstraction_only"

def test_local_sdk_schema_subset_is_registry_derived_and_shape_only():
    registry=build_typed_registry()
    exported=mcp_tools_export(registry)
    assert validate_mcp_export(exported, registry) == []
    status=mcp_export_status()
    assert status["shape_only"] is True and status["mcp_server"] is False
    assert status["transport"] == "none"

def test_signed_registry_fails_closed_without_key_proof():
    for result in (signed_tool_registry_status(), signed_tool_registry_status(object()), sign_tool_registry({"fake":"key"})):
        assert result["signed"] is False
        assert result["verified"] is False
        assert result["registry_backend"] is False
        assert result["reason"] == "signing_key_and_signature_proof_unavailable"

def test_bluetooth_sync_remains_unimplemented_and_unprivileged():
    from pathlib import Path
    root=Path(__file__).resolve().parents[3]
    manifest=(root/"src"/"main"/"AndroidManifest.xml").read_text(encoding="utf-8")
    assert "BLUETOOTH" not in manifest.upper()
    runtime=root/"src"/"main"/"python"/"jumi_runtime"
    # The only allowed runtime mention is an explicit fail-closed status
    # function; no adapter, transport, discovery or permission claim exists.
    mentions = [p for p in runtime.glob("*.py") if "bluetooth" in
                p.read_text(encoding="utf-8", errors="ignore").lower()]
    assert {p.name for p in mentions} == {"android_bridge.py", "pairing.py"}
    bridge = next(p.read_text(encoding="utf-8") for p in mentions if p.name == "android_bridge.py")
    assert bridge.count("def bluetooth_transport_status(") == 1
    from jumi_runtime.android_bridge import bluetooth_transport_status
    status = bluetooth_transport_status()
    assert status["implemented"] is False and status["available"] is False
    assert status["permission_requested"] is False and status["transport"] == "none"

def test_langgraph_and_goose_remain_pattern_only_no_dependency_added():
    from pathlib import Path
    app=Path(__file__).resolve().parents[3]
    gradle=(app/"build.gradle.kts").read_text(encoding="utf-8").lower()
    runtime=(app/"src"/"main"/"python"/"jumi_runtime")
    assert "langgraph" not in gradle and "goose" not in gradle
    assert not any(("langgraph" in p.name.lower() or "goose" in p.name.lower())
                   for p in runtime.iterdir())
    report=(app.parents[2]/"docs"/"SLICE132-134_REVIEW_REPORT.md").read_text(encoding="utf-8")
    assert "Pattern-only; no code copied." in report
