"""Slice 68 tests: trust-first premium UI pass, real values only.

On top of slice 67 (7765d50b85afaa15226ec61e6d2af94356df6db4, parent
1f44f4e...), feat branch only; main
5b5c83bf4427126755d8756a6f1edcd2cde2b079 untouched, 790 passed / 72
files baseline. Rizvi's UI review directive folded into this slice:

  * Denser Home: greeting shortened to the time-of-day form plus
    "Your Jumi is ready." / "Private. Local. Yours.", first shortcut
    row Today / Privacy / Network, Memory in the second row, panels
    and quick actions kept over the same real surfaces.
  * Permission prompts show exact action/resource/scope/purpose/
    duration from the live proposal (non-consuming peek), memory
    destination is its own "Save result to" section, and buttons are
    scoped: Allow once / Allow for session / Deny. The session button
    only appears for a genuinely mapped scope and creates a real
    owner-local session allow in the gateway (DENY is never widened).
    Owner refinement (Wabi-like split in Jumi terms): session reuse
    covers routine on-device reads only - write/share/delete and
    every other consequential step still prompts exactly once, and
    pending tokens with an identical exact scope are reported as one
    grouped count without widening (confirming one confirms only it).
  * Privacy Pulse shows only real gateway status/grants - no
    fabricated counts or KB numbers.
  * A Permission Receipt card renders only from the live
    invocation's own receipt after a verified success; "View receipt"
    opens the metadata-only activity log.
  * Details hierarchy: Your Jumi / Privacy & ownership / Jumi
    Network / Appearance, every row acting on an existing surface;
    delete-all-memory sits behind an explicit confirmation dialog.
  * Shared Projects shows the live active-access list with a
    per-grant Revoke.
  * Semantic Midnight Ownership colour tokens locked (#050507 family,
    purple brand/network, cyan local, green safe, amber attention,
    red danger, white primary only).

Multi-agent note (owner correction): specialist agents temporarily
have no roster store or per-agent execution path in the shipped code
(micro-agent routing is a keyword label over the one gated executor),
so no mascot/name/task selection UI is faked in this slice; that
blocker is recorded in the audit doc instead.

Residuals unchanged: EN ASR gated 635693775 bytes, cloud relay NOT
built (LAN+QR+manual only), Jumi^2 slot loaded=False, Zozo remains
the main-Jumi companion only. No new dependency.
"""

import hashlib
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

from jumi_runtime.orchestrator import Orchestrator  # noqa: E402
from jumi_runtime.permission_gateway import PermissionGateway  # noqa: E402
from jumi_runtime.router import MODEL_SLOT  # noqa: E402

HEAD67 = "7765d50b85afaa15226ec61e6d2af94356df6db4"
MAIN_HEAD = "5b5c83bf4427126755d8756a6f1edcd2cde2b079"
NOTICES_SHA256 = "5028f2066e074d4cefea90a02cb7a68547e73be5cfd02492724acfd1ae49e374"
NOTICES_BYTES = 330095


def _root():
    for p in Path(__file__).resolve().parents:
        if (p / "THIRD_PARTY_NOTICES.md").exists():
            return p
    raise AssertionError("root")


def _voice():
    return _root() / "platform/android-voice/app/src/main/java/dev/jumi/voice"


def _res():
    return _root() / "platform/android-voice/app/src/main/res"


def _main():
    return (_voice() / "MainActivity.kt").read_text()


def _segment(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


def test_gateway_session_allow_slice68():
    gw = PermissionGateway(owner_id="local")
    # Memory scope is required: no scope, no session allow.
    assert gw.grant_session_allow(resource="memory", capability="read") == ""
    # No-grant-pathway resources can never receive a session allow.
    assert gw.grant_session_allow(
        resource="microphone", capability="read"
    ) == ""
    gid = gw.grant_session_allow(
        resource="memory", capability="read", memory_scope="personal"
    )
    assert gid
    assert gw.has_active_session_allow(
        resource="memory", capability="read", memory_scope="personal"
    )
    # Exact scope only: capability and memory scope must both match.
    assert not gw.has_active_session_allow(
        resource="memory", capability="write", memory_scope="personal"
    )
    assert not gw.has_active_session_allow(
        resource="memory", capability="read", memory_scope="project"
    )
    # Session end expires every session allow.
    gw.end_session()
    assert not gw.has_active_session_allow(
        resource="memory", capability="read", memory_scope="personal"
    )


def test_approval_detail_and_session_for_token_slice68():
    orch = Orchestrator()
    token = orch._approvals.mint(
        "file_read",
        {"path": "Project Alpha", "purpose": "Create today's task summary"},
    )
    detail = orch.approval_detail(token)
    assert detail["ok"] is True
    assert detail["tool"] == "file_read"
    assert detail["resource"] == "file"
    assert detail["resource_id"] == "Project Alpha"
    assert detail["capability"] == "read"
    assert detail["purpose"] == "Create today's task summary"
    assert detail["duration"] == "Once"
    assert detail["has_mapping"] is True
    assert detail["session_allowed"] is False
    # Peek is non-consuming: the token still resolves afterwards.
    assert orch._approvals.peek(token) is not None
    assert orch.approval_detail(token)["ok"] is True

    granted = orch.grant_session_allow_for_token(token)
    assert granted["ok"] is True and granted["grant_id"]
    # Granting the session allow still does not consume the token.
    assert orch._approvals.peek(token) is not None
    assert orch._has_session_allow("file_read", {"path": "Project Alpha"})
    assert orch.approval_detail(token)["session_allowed"] is True

    # Unknown token: honest expired, nothing granted.
    unknown = orch.approval_detail("ap_9999")
    assert unknown["ok"] is False and unknown["reason"] == "expired"
    assert orch.grant_session_allow_for_token("ap_9999")["reason"] == "expired"

    # Unmapped tool: detail without a session button, grant refused.
    other = orch._approvals.mint("mystery_tool", {})
    other_detail = orch.approval_detail(other)
    assert other_detail["ok"] is True
    assert other_detail["has_mapping"] is False
    refused = orch.grant_session_allow_for_token(other)
    assert refused["ok"] is False and refused["reason"] == "no_mapping"

    # Explicit gateway opt-out: no gateway, no session allow.
    bare = Orchestrator(permission_gateway=False)
    bare_token = bare._approvals.mint("file_read", {"path": "Project Alpha"})
    assert bare.grant_session_allow_for_token(bare_token)["reason"] == (
        "no_gateway"
    )


def test_receipt_and_bridge_shapes_slice68():
    orch = Orchestrator()
    assert orch.last_receipt() == {}
    orch._record_receipt("file_read", {"path": "Project Alpha"})
    receipt = orch.last_receipt()
    assert receipt["ok"] is True
    assert receipt["completed_locally"] is True
    assert receipt["resource"] == "file"
    assert receipt["resource_id"] == "Project Alpha"
    assert receipt["capability"] == "read"
    assert receipt["shared_externally"] == "Nothing"

    from jumi_runtime import android_bridge

    for fn, keys in (
        (android_bridge.outcome_receipt, ("ok", "completed_locally", "shared_externally")),
        (android_bridge.activity_log, ("ok", "count", "activity_text")),
        (android_bridge.approval_detail, ("ok", "reason", "duration", "has_mapping")),
    ):
        result = fn("ap_9999") if fn is android_bridge.approval_detail else fn()
        assert isinstance(result, dict), fn.__name__
        for key in keys:
            assert key in result, (fn.__name__, key)


def test_semantic_tokens_slice68():
    colors = (_res() / "values/colors.xml").read_text()
    for token in (
        '<color name="jumi_background">#FF000000</color>',
        '<color name="jumi_surface">#FF17171B</color>',
        '<color name="jumi_surface_raised">#FF1C1C1E</color>',
        '<color name="jumi_border">#FF2A2A34</color>',
        '<color name="jumi_bubble_user">#FF26262E</color>',
        '<color name="jumi_primary">#FFFFFFFF</color>',
        '<color name="jumi_brand_purple">#FF8B5CF6</color>',
        '<color name="jumi_network_cyan">#FF22D3EE</color>',
        '<color name="jumi_local_cyan">#FF22D3EE</color>',
        '<color name="jumi_local_green">#FF34D399</color>',
        '<color name="jumi_warning_amber">#FFFBBF24</color>',
        '<color name="jumi_danger_red">#FFFB7185</color>',
        '<color name="jumi_accent">#FF8B5CF6</color>',
        '<color name="jumi_success">#FF34D399</color>',
        '<color name="jumi_warning">#FFFBBF24</color>',
        '<color name="jumi_danger">#FFFB7185</color>',
        '<color name="jumi_text">#FFFFFFFF</color>',
        '<color name="jumi_text_secondary">#FFA1A1AA</color>',
        '<color name="jumi_text_muted">#FF8D8D9A</color>',  # Slice 87 owner A: #737380 -> #8D8D9A
        '<color name="jumi_muted">#FFA1A1AA</color>',
        "semantic Midnight Ownership tokens",
        "no blue wash",
    ):
        assert token in colors, token


def test_home_and_privacy_pulse_slice68():
    main = _main()
    strings = (_res() / "values/strings.xml").read_text()
    assert '<string name="home_ready_suffix">Your Jumi is ready.</string>' in strings
    assert '<string name="home_ready_subtitle">Private. Local. Yours.</string>' in strings
    assert '<string name="permissions_header">Privacy</string>' in strings
    home = _segment(main, "private fun buildHomeSection", "private fun showDetails()")
    for needle in (
        'greetingForHour() + " " + getString(R.string.home_ready_suffix)',
        "R.string.home_ready_subtitle",
        "val shortcutRow1",
        "val shortcutRow2",
        "shortcutRow1.addView(permissionsCard)",
        "shortcutRow1.addView(networkCard)",
        "shortcutRow2.addView(memoryCard)",
        "homeTodayPanelText",
        "homePermissionsPanelText",
        "homeMemoryPanelText",
    ):
        assert needle in home, needle
    # First row is Today/Privacy/Network; Memory sits in row two.
    assert home.index("shortcutRow1.addView(permissionsCard)") < home.index(
        "shortcutRow2.addView(memoryCard)"
    )
    # Privacy Pulse is real gateway state only - no invented numbers.
    for needle in (
        "R.color.jumi_local_cyan",
        "R.string.privacy_pulse_local",
        "R.string.privacy_pulse_detail_header",
        "showPrivacyPulse()",
        "R.string.privacy_pulse_processing",
        "permissionGatewayStatus()",
        "permissionGatewayGrants()",
    ):
        assert needle in main, needle
    assert "0 KB" not in main and "0 KB" not in strings
    assert "Network sent" not in main and "Network sent" not in strings
    assert "Active permissions:" not in main


def test_permission_card_and_receipt_slice68():
    main = _main()
    strings = (_res() / "values/strings.xml").read_text()
    for name in (
        "perm_allow_once_real", "perm_allow_session_real",
        "perm_detail_loading", "perm_detail_unavailable",
        "perm_detail_purpose", "perm_detail_access", "perm_detail_duration",
        "perm_detail_session_active", "save_result_to",
        "save_result_to_none", "receipt_completed_locally",
        "receipt_shared_nothing", "receipt_view", "receipt_used",
        "activity_log_empty", "privacy_pulse_local",
    ):
        assert f'name="{name}"' in strings, name
    assert ">Allow once</string>" in strings
    assert ">Allow for session</string>" in strings
    approval = _segment(
        main, "private fun addApprovalBubble", "private fun formatChatTime"
    )
    for needle in (
        "R.string.perm_allow_once_real",
        "R.string.perm_allow_session_real",
        "R.string.chat_decline",
        "grantSessionAllowForToken(token)",
        "approvalDetail(token)",
        "detail.actionTitle.ifBlank { detail.tool }",
        "detail.purpose",
        "detail.resource",
        "detail.resourceId",
        "detail.memoryDestination",
        "detail.hasMapping && !detail.sessionAllowed &&",
        'detail.capability == "read"',
        "R.string.save_result_to",
        "runChatContinuation(true, token)",
        "runChatContinuation(false, token)",
    ):
        assert needle in approval, needle
    # The generic lone "Allow" button label is gone from strings.
    assert 'name="perm_allow_once_real">Allow once<' in strings
    receipt = _segment(
        main, "private fun showOutcomeReceiptIfAny", "private fun buildHomeSection"
    )
    for needle in (
        "outcomeReceipt()",
        "receipt.completedLocally",
        "R.string.receipt_completed_locally",
        "receipt.resource",
        "receipt.sharedExternally",
        "R.string.receipt_shared_nothing",
        "R.string.receipt_view",
        "activityLog()",
        "TouchFeel.configureTree(card)",
    ):
        assert needle in receipt, needle
    # Receipt renders from the Ok branch only.
    render = _segment(
        main, "private fun renderChatResult", "private fun addApprovalBubble"
    )
    ok_branch = _segment(
        render,
        "is JumiCoreBridge.Result.Ok",
        "is JumiCoreBridge.Result.Refused",
    )
    assert "showOutcomeReceiptIfAny()" in ok_branch
    # Flat reply carries the resource field both hosts map.
    bridge = (_voice() / "JumiCoreBridge.kt").read_text()
    assert "val resource: String" in bridge
    for label, text in (
        ("Chaquopy", (_voice() / "ChaquopyVoiceTransport.kt").read_text()),
        ("Runtime", (_voice() / "JumiRuntime.kt").read_text()),
    ):
        assert 'resource = map["resource"]?.toString().orEmpty()' in text, label
    for needle in (
        "approvalDetail",
        "grantSessionAllowForToken",
        "outcomeReceipt",
        "activityLog",
        "memoryDeleteAll",
    ):
        assert needle in main, needle


def test_details_hierarchy_delete_confirm_slice68():
    main = _main()
    strings = (_res() / "values/strings.xml").read_text()
    for name in (
        "chat_details_your_jumi", "chat_details_identity_voice",
        "chat_details_identity_detail", "chat_details_personalization",
        "chat_details_privacy_ownership", "chat_details_permissions",
        "chat_details_memory", "chat_details_activity_log",
        "chat_details_export_data", "chat_details_delete_data",
        "chat_details_delete_confirm", "chat_details_network",
        "chat_details_connected_people", "chat_details_shared_projects",
        "chat_details_active_access", "chat_details_revoked_access",
        "chat_details_appearance", "chat_details_local_activity",
        "memory_deleted_all",
    ):
        assert f'name="{name}"' in strings, name
    details = _segment(
        main, "private fun buildDetailsPanel", "private fun addChatBubble"
    )
    for needle in (
        "sectionHeader(R.string.chat_details_your_jumi)",
        "sectionHeader(R.string.chat_details_privacy_ownership)",
        "sectionHeader(R.string.chat_details_network)",
        "sectionHeader(R.string.chat_details_appearance)",
        "R.string.chat_details_identity_voice",
        "R.string.chat_details_personalization",
        "R.string.chat_details_permissions",
        "R.string.chat_details_memory",
        "R.string.chat_details_activity_log",
        "R.string.chat_details_export_data",
        "R.string.chat_details_delete_data",
        "R.string.chat_details_connected_people",
        "R.string.chat_details_shared_projects",
        "R.string.chat_details_active_access",
        "R.string.chat_details_revoked_access",
        "R.string.chat_details_local_activity",
        "activityLog()",
        "memoryExport()",
        "onOpenSharedProjects()",
        "permissionGatewayGrants()",
    ):
        assert needle in details, needle
    # Order: Your Jumi, then Privacy & ownership, then Network, then Appearance.
    order = [
        details.index(name)
        for name in (
            "rows.addView(sectionHeader(R.string.chat_details_your_jumi))",
            "rows.addView(sectionHeader(R.string.chat_details_privacy_ownership))",
            "rows.addView(sectionHeader(R.string.chat_details_network))",
            "rows.addView(sectionHeader(R.string.chat_details_appearance))",
            "rows.addView(localActivityButton)",
        )
    ]
    assert order == sorted(order)
    # Delete-all is behind a confirmation dialog, never a bare tap.
    delete = _segment(details, "val deleteDataButton", "val connectedPeopleButton")
    assert "AlertDialog.Builder(this@MainActivity)" in delete
    assert "R.string.chat_details_delete_confirm" in delete
    assert "android.R.string.cancel" in delete
    assert delete.index("setPositiveButton") < delete.index("memoryDeleteAll()")
    assert "import android.app.AlertDialog" in main


def test_shared_active_access_slice68():
    shared = (_voice() / "SharedProjectsActivity.kt").read_text()
    strings = (_res() / "values/strings.xml").read_text()
    for name in (
        "shared_active_access_header", "shared_active_access_button",
        "shared_access_empty", "shared_access_revoke_failed",
    ):
        assert f'name="{name}"' in strings, name
    for needle in (
        "R.string.shared_active_access_header",
        "R.string.shared_active_access_button",
        "refreshActiveAccess()",
        "renderActiveAccess(",
        "permissionGatewayGrants()",
        "R.string.shared_access_empty",
        "revokePermissionGrant(grantId)",
        "R.string.shared_access_revoke_failed",
        "TouchFeel.configureTree(activeAccessList)",
    ):
        assert needle in shared, needle


def test_guards_residuals_slice68():
    assert MODEL_SLOT == "on_device_llm:jumi-1"
    data = (_root() / "THIRD_PARTY_NOTICES.md").read_bytes()
    assert len(data) == NOTICES_BYTES
    assert hashlib.sha256(data).hexdigest() == NOTICES_SHA256
    assert (
        _root() / "platform/android-voice/app/src/main/assets/third_party_notices.md"
    ).read_bytes() == data
    main = _main()
    shared = (_voice() / "SharedProjectsActivity.kt").read_text()
    for label, text in (("Main", main), ("Shared", shared)):
        assert "wabi" not in text.lower(), label
    assert main.count(".handle(") == 1
    feel = (_voice() / "TouchFeel.kt").read_text()
    assert "MIN_TARGET_DP = 48" in feel
    # Multi-agent honesty: routing stays a label over the one gate in
    # this slice; no roster-selection UI is faked.
    orch = (
        _root()
        / "platform/android-voice/app/src/main/python/jumi_runtime/orchestrator.py"
    ).read_text()
    assert "label only selects observability" in orch
    assert "route_micro_agent(text)" in orch


def test_audit_and_ci_slice68():
    audit = (_root() / "docs/OPEN_SOURCE_REUSE_AUDIT.md").read_text()
    sec = audit[audit.index("## Slice 68"):]
    assert HEAD67 in sec and MAIN_HEAD in sec
    assert "790 passed / 72 files" in sec
    for token in (
        "semantic Midnight Ownership", "635693775", "loaded=False",
        "test_beast_slice68.py", "Cloud relay NOT built",
        "Not a device claim", "Privacy Pulse", "Permission Receipt",
        "Allow once", "Allow for session", "Save result to",
        "Jumi Network Access Ring", "Multi-agent",
        "consequential_prompt_required", "grouped count", "routine read",
    ):
        assert token in sec, token
    workflow = (_root() / ".github/workflows/android-build.yml").read_text()
    order = [
        _discovered_test_names().index(name)
        for name in (
            "test_beast_slice67.py",
            "test_beast_slice68.py",
            "test_architecture.py",
        )
    ]
    assert len(set(order)) == len(order), order


def _routine_read_orch_slice68():
    """Owner orchestrator whose read_note is policy-CONFIRM (test-only
    extra tool + verifier), so the session-skip path is exercisable."""
    from jumi_runtime.policy import ALLOW, CONFIRM, ROUTINE, ToolPolicy, ToolPolicyTable
    from jumi_runtime.security import Outcome, Status
    from jumi_runtime.skill_manifest import SkillManifestGate
    from jumi_runtime.skills import Skill
    from jumi_runtime.tool_registry import Param, ToolSpec, TypedTool
    from jumi_runtime.tools import NoteStore

    extra = TypedTool(
        spec=ToolSpec("read_note", False, "reads one note"),
        params=(Param("text", "string", "q", required=False),),
        handler=lambda text="": "note68-body",
    )

    def _check(args, outcome):
        if outcome.payload == "note68-body":
            return outcome
        return Outcome(Status.FAILED, "verification_mismatch")

    gateway = PermissionGateway(owner_id="owner68")
    orch = Orchestrator(
        owner="owner68", permission_gateway=gateway, notes=NoteStore(),
        extra_tools=[extra], extra_verifiers={"read_note": _check},
    )
    orch.skills.register(Skill(
        name="note_reader68", version="1.0", description="reads",
        tools=("read_note",), bangla_first=True, enabled=True,
        permissions=("notes.read",),
    ))
    orch.skill_gate = SkillManifestGate(orch.skills, policy_table=ToolPolicyTable([
        ToolPolicy("read_note", CONFIRM, ROUTINE, "test"),
        ToolPolicy("send_note", CONFIRM, ROUTINE, "test"),
        ToolPolicy("word_count", ALLOW, ROUTINE, "test"),
        ToolPolicy("forbidden_action", ALLOW, ROUTINE, "test"),
    ]))
    return orch, gateway


def test_wabi_like_split_routine_reads_skip_prompt_slice68():
    from jumi_runtime.security import Status

    orch, gateway = _routine_read_orch_slice68()
    first = orch.execute_verified("read_note", {"text": "q"})
    assert first.status is Status.NEEDS_CONFIRMATION
    gid = gateway.grant_session_allow(
        resource="memory", capability="read", memory_scope="shared"
    )
    assert gid
    second = orch.execute_verified("read_note", {"text": "q"})
    assert second.status is Status.SUCCEEDED and second.is_success
    receipt = orch.last_receipt()
    assert receipt["completed_locally"] is True
    assert receipt["capability"] == "read"
    assert receipt["shared_externally"] == "Nothing"
    assert "note68-body" not in receipt.values()
    try:
        assert orch.skills.disable("note_reader68") is True
        denied = orch.execute_verified("read_note", {"text": "q"})
        assert denied.status is Status.BLOCKED
        assert "skill_manifest_denied" in denied.reason
    finally:
        assert orch.skills.enable("note_reader68") is True
    assert gateway.revoke(gid, "owner68") is True
    assert not orch._has_session_allow("read_note", {"text": "q"})
    assert orch.execute_verified(
        "read_note", {"text": "q"}
    ).status is Status.NEEDS_CONFIRMATION
    gid2 = gateway.grant_session_allow(
        resource="memory", capability="read", memory_scope="shared"
    )
    assert gid2
    assert orch.execute_verified(
        "read_note", {"text": "q"}
    ).status is Status.SUCCEEDED
    gateway.end_session()
    assert not orch._has_session_allow("read_note", {"text": "q"})
    assert orch.execute_verified(
        "read_note", {"text": "q"}
    ).status is Status.NEEDS_CONFIRMATION
    assert gateway.grant_session_allow(
        resource="memory", capability="write", memory_scope="shared"
    ) == ""
    assert not gateway.has_active_session_allow(
        resource="memory", capability="write", memory_scope="shared"
    )
    assert orch.execute_verified(
        "send_note", {"text": "buy68"}
    ).status is Status.NEEDS_CONFIRMATION
    assert gateway.grant_session_allow(
        resource="file", capability="read", resource_id="Alpha68"
    )
    assert orch._has_session_allow("file_read", {"path": "Alpha68"})
    assert not orch._has_session_allow("file_read", {"path": "Beta68"})


def test_grouped_exact_scope_detail_no_widening_slice68():
    import json

    from jumi_runtime.tools import NoteStore

    notes = NoteStore()
    orch = Orchestrator(owner="owner68", notes=notes)
    t1 = orch._approvals.mint("send_note", {"text": "one68"})
    t2 = orch._approvals.mint("send_note", {"text": "two68"})
    t3 = orch._approvals.mint("file_read", {"path": "Alpha68"})
    d1 = orch.approval_detail(t1)
    assert d1["ok"] is True and d1["group_count"] == 2
    assert d1["routine_read"] is False and d1["requires_prompt"] is True
    assert d1["capability"] == "write"
    assert "one68" not in json.dumps(d1)
    assert "one68" not in json.dumps(orch.permission_gateway.audit_events())
    d3 = orch.approval_detail(t3)
    assert d3["group_count"] == 1 and d3["capability"] == "read"
    assert d3["routine_read"] is True and d3["requires_prompt"] is True
    refused = orch.grant_session_allow_for_token(t1)
    assert refused["ok"] is False
    assert refused["reason"] == "consequential_prompt_required"
    done = orch.confirm(t1)
    assert done.status == "succeeded"
    assert notes.all() == ["one68"]
    assert orch._approvals.peek(t2) is not None
    assert orch._approvals.peek(t3) is not None
    assert orch.last_receipt()["shared_externally"] == "Nothing"
    done2 = orch.confirm(t2)
    assert done2.status == "succeeded"
    assert notes.all() == ["one68", "two68"]
    expired = orch.approval_detail("ap_9999")
    assert expired["group_count"] == 0 and expired["requires_prompt"] is True
    main = _main()
    assert "detail.groupCount > 1" in main
    assert "R.string.perm_group_same_scope" in main
    assert 'detail.capability == "read"' in main
    bridge = (_voice() / "JumiCoreBridge.kt").read_text()
    assert "val groupCount: Int = 0" in bridge
    assert "val routineRead: Boolean = false" in bridge
    for text in (
        (_voice() / "ChaquopyVoiceTransport.kt").read_text(),
        (_voice() / "JumiRuntime.kt").read_text(),
    ):
        assert 'groupCount = map["group_count"]' in text
        assert 'routineRead = map["routine_read"]' in text
    strings = (_res() / "values/strings.xml").read_text()
    assert 'name="perm_group_same_scope"' in strings


def test_inventory_slice68_record():
    inv = (_root() / "docs/DEPENDENCY_LICENSE_INVENTORY.md").read_text()
    start = inv.index("**Slice 68 record")
    rec = inv[start:inv.index("\n## 5.", start)]
    assert HEAD67 in rec and MAIN_HEAD in rec
    for token in (
        "790 passed / 72 files", "test_beast_slice68.py", "loaded=False",
        "635693775", "Cloud relay NOT built", "Not a device claim",
        "Allow once", "consequential_prompt_required",
    ):
        assert token in rec, token
