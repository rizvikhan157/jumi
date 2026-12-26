"""Contract tests for 2026-12-21 Jumi phone-control audit fixes and horizontal live overlay."""
from pathlib import Path

APP = Path(__file__).resolve().parents[3]
PC = APP / "src/main/java/dev/jumi/voice/phonecontrol"


def _read(name: str) -> str:
    return (PC / name).read_text(encoding="utf-8")


def test_sessions_plan_approved_scoped_inside_agent_queue_turn():
    src = _read("JumiPhoneSessions.kt")
    # Parallel hidden screens: the global device mutex is gone; the typed-plan
    # flag is scoped to the agent's own FIFO queue turn instead.
    assert "deviceMutex" not in src
    lock_idx = src.index("s.queue.enqueue(")
    set_idx = src.index("s.planApproved = planReason.isNotBlank()")
    try_idx = src.index("return try {", set_idx)
    finally_idx = src.index("finally {", try_idx)
    reset_idx = src.index("s.planApproved = false", finally_idx)
    assert lock_idx < set_idx < try_idx < finally_idx < reset_idx
    gate_idx = src.index("s.gate.declare(")
    assert set_idx < gate_idx < finally_idx


def test_sessions_status_uses_horizontal_orientation():
    src = _read("JumiPhoneSessions.kt")
    assert '"horizontal" else "vertical"' in src
    assert "orientation=$orient;w=${d.width};h=${d.height}" in src


def test_screen_port_gates_snapshot_and_screenshot():
    src = _read("JumiScreenPort.kt")
    snap_body = src.split("override suspend fun snapshot()", 1)[1].split("override suspend fun screenshotPng()", 1)[0]
    assert "permissionsProvider().revoked" in snap_body
    assert "nodeByRef.clear()" in snap_body
    assert '"permissions_revoked"' in snap_body

    shot_body = src.split("override suspend fun screenshotPng()", 1)[1].split("private suspend fun dispatchStroke", 1)[0]
    assert "val (ok, _) = gate(null)" in shot_body
    assert "if (!ok) return null" in shot_body


def test_settings_update_permissions_preserves_revoked():
    src = _read("PhoneControlSettingsActivity.kt")
    assert "val alreadyRevoked" in src
    assert "revoked = alreadyRevoked" in src


def test_horizontal_preview_sizing_pure_math_no_new_deps():
    src = _read("JumiHorizontalPreviewSizing.kt")
    assert "object JumiHorizontalPreviewSizing" in src
    assert "fun isHorizontal(" in src
    assert "HORIZONTAL_EXPANDED_WIDTH_DP = 380f" in src
    assert "HORIZONTAL_COLLAPSED_WIDTH_DP = 340f" in src
    assert "fun fit(" in src
    assert "import androidx." not in src
    assert "import okhttp3" not in src


def test_horizontal_live_overlay_contract():
    src = _read("JumiHorizontalLiveOverlay.kt")
    assert "class JumiHorizontalLiveOverlay" in src
    assert "Settings.canDrawOverlays(context)" in src
    assert "JumiHorizontalPreviewSizing.isHorizontal" in src
    assert "JumiHorizontalPreviewSizing.fit(" in src
    assert "Live · Horizontal" in src
    assert 'dispatchControl("pause")' in src
    assert 'dispatchControl("resume")' in src
    assert 'dispatchControl("take_control")' in src
    assert 'dispatchControl("stop")' in src
    assert "FRESHNESS_POLL_MS" in src
    assert 'badgeView?.text = "Disconnected"' in src
    assert "import androidx." not in src


def test_access_onboarding_gate_default_deny_and_revoke():
    src = _read("JumiAccessOnboardingGate.kt")
    assert "object JumiAccessOnboardingGate" in src
    assert "fun checkHiddenScreenReady(" in src
    assert "WIRELESS_DEBUGGING_PAIRING" in src
    assert "ACTION_APPLICATION_DEVELOPMENT_SETTINGS" in src
    assert "permissions_revoked" in src
    assert "missing_required_access:" in src


def test_shell_helper_bridge_gated_and_no_root_shizuku():
    src = _read("JumiShellHelperBridge.kt")
    assert "interface JumiShellHelperTransport" in src
    assert "class JumiShellHelperBridge(" in src
    assert "JumiAccessOnboardingGate.checkHiddenScreenReady" in src
    assert "payment_action_needs_user_takeover" in src
    assert "password_field_blocked" in src
    assert "fun revokeAll()" in src
    assert "su " not in src
    assert "Shizuku" not in src or "no Shizuku" in src


def test_shell_aidl_and_binder_client_contract():
    aidl = (APP / "src/main/aidl/dev/jumi/voice/phonecontrol/shell/IJumiShell.aidl").read_text(encoding="utf-8")
    assert "interface IJumiShell" in aidl
    assert "createDisplay(" in aidl
    assert "resizeDisplay(" in aidl
    assert "releaseDisplay(" in aidl
    assert "injectTap(" in aidl
    assert "injectKey(" in aidl
    assert "identity()" in aidl
    assert "runSystemCommand" not in aidl
    assert "setClipText" not in aidl

    gradle = (APP / "build.gradle.kts").read_text(encoding="utf-8")
    assert "aidl = true" in gradle

    client = _read("JumiShellHelperClient.kt")
    assert "class JumiShellHelperClient(" in client
    assert "SHELL_UID = 2000" in client
    assert "id[0] == SHELL_UID" in client
    assert "isBinderAlive" in client


def test_settings_wires_onboarding_gate_and_live_overlay_cleanup():
    src = _read("PhoneControlSettingsActivity.kt")
    assert "fun hiddenScreenAccessCheck(" in src
    assert "JumiAccessOnboardingGate.checkHiddenScreenReady(" in src
    assert "private var liveOverlay: JumiHorizontalLiveOverlay?" in src
    assert "hideLivePreview()" in src


def test_knowledge_loader_pure_kotlin_and_bounded():
    src = _read("JumiKnowledgeLoader.kt")
    assert "object JumiKnowledgeLoader" in src
    assert "data class JumiKnowledgeEntry(" in src
    assert "fun parse(" in src
    assert "fun matchApp(" in src
    assert "fun matchSite(" in src
    assert "MAX_CONTENT_CHARS" in src
    assert "import android." not in src
    assert "import okhttp3" not in src


def test_shell_service_main_and_wireless_pairing_contract():
    shell_dir = PC / "shell"
    svc = (shell_dir / "JumiShellService.kt").read_text(encoding="utf-8")
    svc_code = "\n".join(l for l in svc.splitlines() if not l.strip().startswith("//"))
    assert "class JumiShellService(" in svc_code
    assert "IJumiShell.Stub()" in svc_code
    assert "SHELL_UID = 2000" in svc_code
    assert "injectInputEvent" in svc_code
    assert "FLAG_SUPPORTS_TOUCH" in svc_code
    assert "runSystemCommand" not in svc_code
    assert "su " not in svc_code

    main = (shell_dir / "JumiShellHelperMain.kt").read_text(encoding="utf-8")
    assert "object JumiShellHelperMain" in main
    assert "if (uid != JumiShellService.SHELL_UID)" in main
    assert "jumi_shell_handoff" in main

    pair = (shell_dir / "JumiWirelessDebugPairingConfig.kt").read_text(encoding="utf-8")
    assert "object JumiWirelessDebugPairing" in pair
    assert "loopback_host_required" in pair
    assert "buildHelperLaunchCommand(" in pair
    assert "import android." not in pair


def test_shell_handoff_provider_and_manifest_registration():
    handoff = (PC / "shell" / "JumiShellHandoffProvider.kt").read_text(encoding="utf-8")
    assert "class JumiShellHandoffProvider : ContentProvider()" in handoff
    assert "Binder.getCallingUid()" in handoff
    assert "JumiShellService.SHELL_UID" in handoff
    assert "constantTimeEquals" in handoff
    assert "pendingToken = null" in handoff
    assert "expectToken(" in handoff
    assert "clearPendingToken(" in handoff

    manifest = (APP / "src" / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")
    assert "android.permission.SYSTEM_ALERT_WINDOW" in manifest
    assert ".phonecontrol.shell.JumiShellHandoffProvider" in manifest
    assert "${applicationId}.shell.handoff" in manifest


def test_end_to_end_wiring_sessions_and_settings():
    sessions = _read("JumiPhoneSessions.kt")
    assert "val shellHelperBridge: JumiShellHelperBridge" in sessions
    assert "fun attachShellHelper(" in sessions
    assert "fun currentDisplayFrames(" in sessions
    assert "JumiShellHandoffProvider.clearPendingToken()" in sessions
    assert "shellHelperBridge.revokeAll()" in sessions
    for op in ("\"shell_status\"", "\"shell_tap\"", "\"shell_key\"", "\"shell_launch\"", "\"knowledge_hint\""):
        assert op in sessions

    settings = _read("PhoneControlSettingsActivity.kt")
    assert "fun prepareShellHandoffToken(" in settings
    assert "fun showLivePreview(" in settings
    assert "JumiHorizontalLiveOverlay" in settings
    assert "hideLivePreview()" in settings

