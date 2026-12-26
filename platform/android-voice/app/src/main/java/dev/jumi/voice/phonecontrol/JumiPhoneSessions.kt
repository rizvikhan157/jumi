package dev.jumi.voice.phonecontrol

import android.graphics.Bitmap
import android.hardware.display.DisplayManager
import android.util.Log
import dev.jumi.voice.phonecontrol.mika.ActionResult
import dev.jumi.voice.phonecontrol.mika.AgentDisplay
import dev.jumi.voice.phonecontrol.mika.ConfirmationGate
import dev.jumi.voice.phonecontrol.mika.ConfirmationRequest
import dev.jumi.voice.phonecontrol.mika.DeclareResult
import dev.jumi.voice.phonecontrol.mika.IrrevAction
import dev.jumi.voice.phonecontrol.mika.Verification
import dev.jumi.voice.phonecontrol.mika.PhoneAutomationEngine
import dev.jumi.voice.phonecontrol.shell.JumiShellHandoffProvider
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CopyOnWriteArrayList
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/**
 * Jumi-original multi-agent phone session dispatcher (2026-12-20 wiring).
 *
 * Combined architecture: existing Jumi pieces (permission policy, Python
 * bridge contract, voice-entry transports) meet the seated Mika pieces
 * (ScreenPort interface + PhoneAutomationEngine queries + pacing +
 * ConfirmationGate) here, on-device only.
 *
 * Each agentId gets isolated session state and, when the confirmed shell
 * helper is attached, its own virtual display (up to three displays). The
 * dispatcher remains serialized because main-display accessibility control
 * uses one service. Hidden-display support requires the opt-in Wireless
 * Debugging shell-uid handoff; no root or Shizuku is used.
 */
object JumiPhoneSessions {

    enum class SessionLifecycleState { IDLE, RUNNING, PAUSED, STOPPED, CANCELLED }

    private val mutatingOps = setOf(
        "open_app", "tap_xy", "tap_ref", "type_text", "scroll", "swipe", "back",
        "agent_display_create", "agent_display_launch",
        "shell_tap", "shell_key", "shell_launch",
    )

    private class Session(val agentId: String) {
        @Volatile var planApproved: Boolean = false
        @Volatile var lifecycleState: SessionLifecycleState = SessionLifecycleState.IDLE
        @Volatile var port: JumiScreenPort? = null
        @Volatile var portDisplayId: Int? = null
        @Volatile var agentDisplay: AgentDisplay? = null
        @Volatile var displayHost: ShellVirtualDisplayHost? = null
        val gate = ConfirmationGate()
    }

    private val sessions = ConcurrentHashMap<String, Session>()
    private val deviceMutex = Mutex()
    private val knowledgeEntries = CopyOnWriteArrayList<JumiKnowledgeEntry>()

    @Volatile
    private var wirelessDebuggingPaired: Boolean = false

    val shellHelperBridge: JumiShellHelperBridge = JumiShellHelperBridge(
        accessStateProvider = {
            val perms = JumiAccessibilityMonitorService.instance?.currentGatePermissions()
                ?: PhoneControlPermissions()
            JumiRequiredAccessState(
                accessibilityEnabled = perms.accessibilityEnabled,
                overlayPermissionGranted = perms.overlayPermissionGranted,
                mediaProjectionSessionConsent = perms.mediaProjectionSessionConsent,
                wirelessDebuggingPaired = wirelessDebuggingPaired,
                revoked = perms.revoked,
            )
        },
    )

    fun setWirelessDebuggingPaired(paired: Boolean) {
        wirelessDebuggingPaired = paired
    }

    fun isWirelessDebuggingPaired(): Boolean = wirelessDebuggingPaired

    fun attachShellHelper(
        client: JumiShellHelperTransport,
        pairedConfirmed: Boolean = false,
    ): Pair<Boolean, String> =
        shellHelperBridge.attach(client, pairedConfirmed = pairedConfirmed)

    fun registerKnowledgeEntry(entry: JumiKnowledgeEntry) {
        knowledgeEntries.removeAll { it.id == entry.id && it.kind == entry.kind }
        knowledgeEntries.add(entry)
    }

    fun currentDisplayFrames(agentId: String): StateFlow<Bitmap?>? =
        sessions[agentId]?.agentDisplay?.frames

    fun currentDisplayFrameTimestampNanos(agentId: String): Long? =
        sessions[agentId]?.agentDisplay?.lastFrameAt()

    fun sessionIds(): Set<String> = sessions.keys.toSet()

    fun sessionState(agentId: String): SessionLifecycleState =
        sessions[agentId]?.lifecycleState ?: SessionLifecycleState.IDLE

    fun revokeAllSessions() {
        wirelessDebuggingPaired = false
        JumiShellHandoffProvider.clearPendingToken()
        shellHelperBridge.revokeAll()
        sessions.values.forEach {
            it.lifecycleState = SessionLifecycleState.STOPPED
            it.planApproved = false
            it.gate.reset()
            releaseAgentDisplay(it)
        }
    }

    private fun releaseAgentDisplay(s: Session) {
        runCatching { s.agentDisplay?.release() }
        s.agentDisplay = null
        s.port = null
        s.portDisplayId = null
        runCatching { s.displayHost?.releaseAll() }
        s.displayHost = null
    }

    /**
     * Gate for the track-1 virtual-display ops, in order: revoked ->
     * missing typed plan -> missing capture consent. Capture consent is
     * the existing per-session MediaProjection consent flag; creating a
     * capture surface without it would silently record the screen.
     * Returns the failure reason, or null when allowed.
     */
    private fun displayGateFailure(s: Session, service: JumiAccessibilityMonitorService): String? {
        val perms = service.currentGatePermissions()
        if (perms.revoked) return "permissions_revoked"
        if (!s.planApproved) return "missing_typed_plan"
        if (!perms.mediaProjectionSessionConsent) return "virtual_display_needs_capture_consent"
        return null
    }

    private fun session(agentId: String): Session =
        sessions.getOrPut(agentId) { Session(agentId) }

    private fun portFor(s: Session, service: JumiAccessibilityMonitorService): JumiScreenPort {
        val displayId = s.agentDisplay?.displayId
        val current = s.port
        if (current != null && s.portDisplayId == displayId) return current
        return JumiScreenPort(
            service = service,
            permissionsProvider = { service.currentGatePermissions() },
            planApprovedProvider = { s.planApproved },
            targetDisplayId = displayId,
        ).also {
            s.port = it
            s.portDisplayId = displayId
        }
    }

    /**
     * Execute one phone op for [agentId]. [planReason] is the typed-plan
     * reason from the bridge contract; blank means no typed plan and every
     * mutating op fails closed in JumiPhoneControlPolicy.
     * Returns (ok, reason-or-payload) in the bridge contract shape.
     */
    fun execute(
        agentId: String,
        op: String,
        params: Map<String, String>,
        planReason: String,
    ): Pair<Boolean, String> {
        val s = session(agentId)
        val previewSecretMarkers = listOf("password", "passcode", "otp", "pin_code", "pin code")
        when (op) {
            "session_stop" -> return runBlocking {
                deviceMutex.withLock {
                    s.lifecycleState = SessionLifecycleState.STOPPED
                    s.planApproved = false
                    releaseAgentDisplay(s)
                    true to "state=stopped;agent_id=${s.agentId};execution_mode=serial_device_mutex;device_proven=false"
                }
            }
            "session_cancel" -> return runBlocking {
                deviceMutex.withLock {
                    s.lifecycleState = SessionLifecycleState.CANCELLED
                    s.planApproved = false
                    releaseAgentDisplay(s)
                    true to "state=cancelled;agent_id=${s.agentId};execution_mode=serial_device_mutex;device_proven=false"
                }
            }
            "session_status" -> {
                val d = s.agentDisplay
                return true to "state=${s.lifecycleState.name.lowercase()};agent_id=${s.agentId};" +
                    "has_display=${d != null};display_id=${d?.displayId ?: -1};" +
                    "sessions=${sessions.size};execution_mode=serial_device_mutex;" +
                    "paired=$wirelessDebuggingPaired;device_proven=false"
            }
            "session_preview_action" -> {
                val previewOp = params["preview_op"] ?: params["op"] ?: op
                val label = params["action_label"] ?: params["label"] ?: params["target"] ?: ""
                val lowerLabel = label.lowercase()
                val isSecret = previewSecretMarkers.any { it in lowerLabel }
                val stopBeforePay = !isSecret && JumiPhoneControlPolicy.isPaymentActionLabel(label)
                val editsData = previewOp in setOf(
                    "type_text", "tap_ref", "shell_tap", "shell_key", "delete_note",
                )
                val risk = when {
                    isSecret -> "blocked"
                    stopBeforePay -> "stop_before_pay"
                    editsData -> "confirm_required"
                    else -> "safe"
                }
                return true to "executed=false;op=$previewOp;risk=$risk;stop_before_pay=$stopBeforePay;" +
                    "edits_data=$editsData;target=${label.take(80)};execution_mode=serial_device_mutex"
            }
        }
        val service = JumiAccessibilityMonitorService.instance
            ?: return false to "accessibility_service_not_running_enable_in_settings"
        return runBlocking {
            deviceMutex.withLock {
                // Scope typed-plan approval strictly to this serialized execution
                // so concurrent calls for the same agentId cannot race and no
                // approved flag leaks after the op returns (fail-closed default).
                s.planApproved = planReason.isNotBlank()
                try {
                    val port = portFor(s, service)
                    val hidden = s.agentDisplay
                    if (op in mutatingOps) {
                        when (s.lifecycleState) {
                            SessionLifecycleState.PAUSED -> return@withLock false to "session_paused"
                            SessionLifecycleState.STOPPED -> return@withLock false to "session_stopped"
                            SessionLifecycleState.CANCELLED -> return@withLock false to "session_cancelled"
                            SessionLifecycleState.IDLE, SessionLifecycleState.RUNNING -> Unit
                        }
                    }
                    // Stop-before-pay through the seated Mika ConfirmationGate: a pay
                    // declaration is never agent-approved (DeclareResult.Unsupported),
                    // matching independently the JumiPhoneControlPolicy label stop.
                    val label = params["action_label"]
                    if (label != null && JumiPhoneControlPolicy.isPaymentActionLabel(label)) {
                        val declared = s.gate.declare(
                            ConfirmationRequest(
                                action = IrrevAction.pay,
                                target = label.take(60),
                                content = label.take(60),
                                amount = null,
                                app = params["package"] ?: "",
                            ),
                            foregroundApp = params["package"],
                        )
                        if (declared == DeclareResult.Unsupported) {
                            return@withLock false to "payment_action_needs_user_takeover"
                        }
                    }
                    when (op) {
                        "session_start" -> {
                            s.lifecycleState = SessionLifecycleState.RUNNING
                            true to "state=running;agent_id=${s.agentId};execution_mode=serial_device_mutex;device_proven=false"
                        }
                        "session_pause" -> {
                            s.lifecycleState = SessionLifecycleState.PAUSED
                            s.planApproved = false
                            true to "state=paused;agent_id=${s.agentId};execution_mode=serial_device_mutex;device_proven=false"
                        }
                        "session_resume" -> {
                            if (s.lifecycleState != SessionLifecycleState.PAUSED) {
                                false to "session_not_paused_cannot_resume"
                            } else {
                                s.lifecycleState = SessionLifecycleState.RUNNING
                                true to "state=running;agent_id=${s.agentId};execution_mode=serial_device_mutex;device_proven=false"
                            }
                        }
                        "compact_snapshot" -> {
                            val maxNodes = (params["max_nodes"]?.toIntOrNull() ?: 80).coerceIn(1, 200)
                            val maxTextLen = (params["max_text_len"]?.toIntOrNull() ?: 80).coerceIn(8, 200)
                            val compact = port.compactSnapshot(maxNodes, maxTextLen)
                            val ok = !compact.startsWith("ok=false;")
                            ok to compact
                        }
                        "snapshot" -> {
                            val snap = port.snapshot()
                            if (snap.captureError != null) false to snap.captureError
                            else true to (snap.packageName ?: "ok")
                        }
                        "find" -> {
                            val snap = port.snapshot()
                            if (snap.captureError != null) return@withLock false to snap.captureError
                            val json = PhoneAutomationEngine.find(
                                snap,
                                PhoneAutomationEngine.Query(text = params["query"]),
                                (params["limit"]?.toIntOrNull() ?: 20).coerceIn(1, 100),
                            )
                            true to json.toString()
                        }
                        "open_app" -> {
                            val pkg = params["package"] ?: return@withLock false to "missing_package"
                            if (hidden != null) {
                                val host = s.displayHost ?: return@withLock false to "virtual_display_host_missing"
                                if (host.launchOnDisplay(pkg, hidden.displayId)) {
                                    true to "launch_dispatched_unverified_on_device;device_proven=false"
                                } else {
                                    false to "hidden_display_launch_failed"
                                }
                            } else {
                                resultOf(port.openApp(pkg, params["cold"]?.toBooleanStrictOrNull() ?: false))
                            }
                        }
                        "tap_xy" -> {
                            val x = params["x"]?.toIntOrNull() ?: return@withLock false to "missing_x"
                            val y = params["y"]?.toIntOrNull() ?: return@withLock false to "missing_y"
                            if (hidden != null) {
                                if (x !in 0 until hidden.width || y !in 0 until hidden.height) {
                                    return@withLock false to "hidden_display_coordinates_out_of_bounds"
                                }
                                resultOf(port.tapXY(x, y))
                            } else {
                                resultOf(port.tapXY(x, y))
                            }
                        }
                        "tap_ref" -> resultOf(
                            port.tapRef(
                                params["ref"] ?: return@withLock false to "missing_ref",
                                params["snapshot_id"] ?: "",
                            ),
                        )
                        "type_text" -> resultOf(
                            port.typeText(
                                params["ref"], params["snapshot_id"],
                                params["text"] ?: return@withLock false to "missing_text",
                            ),
                        )
                        "scroll" -> resultOf(
                            port.scroll(
                                params["ref"], params["snapshot_id"],
                                params["down"]?.toBooleanStrictOrNull() ?: true,
                            ),
                        )
                        "swipe" -> resultOf(
                            port.swipe(
                                params["x1"]?.toIntOrNull() ?: return@withLock false to "missing_x1",
                                params["y1"]?.toIntOrNull() ?: return@withLock false to "missing_y1",
                                params["x2"]?.toIntOrNull() ?: return@withLock false to "missing_x2",
                                params["y2"]?.toIntOrNull() ?: return@withLock false to "missing_y2",
                                params["duration_ms"]?.toLongOrNull() ?: 400L,
                            ),
                        )
                        "back" -> if (hidden != null) {
                            shellHelperBridge.injectKey(hidden.displayId, 4, actionLabel = params["action_label"])
                        } else resultOf(port.back())
                        "list_apps" -> {
                            val apps = port.listApps()
                            true to apps.joinToString(",") { it.first }.take(4000)
                        }
                        "agent_display_status" -> {
                            val d = s.agentDisplay
                            if (d == null) {
                                true to "agent_display_none;execution_mode=confirmed_wireless_debug_shell_helper;device_proven=false"
                            } else {
                                val orient = if (d.width > d.height) "horizontal" else "vertical"
                                true to "agent_display_id=${d.displayId};" +
                                    "has_frame=${d.lastFrameAt() != null};" +
                                    "orientation=$orient;w=${d.width};h=${d.height};" +
                                    "helper=${shellHelperBridge.state.value.javaClass.simpleName};max_hidden_displays=3;execution_mode=serial_dispatcher;device_proven=false"
                            }
                        }
                        "agent_display_create" -> {
                            displayGateFailure(s, service)?.let { return@withLock false to it }
                            if (s.agentDisplay != null) {
                                return@withLock false to "agent_display_already_created_release_first"
                            }
                            val dm = service.getSystemService(DisplayManager::class.java)
                                ?: return@withLock false to "virtual_display_create_failed"
                            val host = s.displayHost ?: ShellVirtualDisplayHost(
                                shellHelperBridge,
                            ).also { s.displayHost = it }
                            val display = try {
                                AgentDisplay(
                                    shell = host,
                                    bufferWidth = params["width"]?.toIntOrNull() ?: 1280,
                                    bufferHeight = params["height"]?.toIntOrNull() ?: 720,
                                    dpi = params["dpi"]?.toIntOrNull() ?: 320,
                                    displayManager = dm,
                                )
                            } catch (t: Throwable) {
                                Log.w(
                                    "JumiPhoneSessions",
                                    "agent_display_create failed: ${t.javaClass.simpleName}",
                                )
                                null
                            }
                            if (display == null) {
                                false to "virtual_display_create_failed"
                            } else {
                                s.agentDisplay = display
                                s.port = null
                                s.portDisplayId = null
                                true to "agent_display_created_id=${display.displayId};" +
                                    "execution_mode=confirmed_wireless_debug_shell_helper;device_proven=false"
                            }
                        }
                        "agent_display_launch" -> {
                            displayGateFailure(s, service)?.let { return@withLock false to it }
                            val pkg = params["package"] ?: return@withLock false to "missing_package"
                            val display = s.agentDisplay
                                ?: return@withLock false to "agent_display_not_created"
                            val host = s.displayHost
                                ?: return@withLock false to "virtual_display_create_failed"
                            if (host.launchOnDisplay(pkg, display.displayId)) {
                                true to "launch_dispatched_unverified_on_device;device_proven=false"
                            } else {
                                false to "virtual_display_launch_failed"
                            }
                        }
                        "agent_display_release" -> {
                            releaseAgentDisplay(s)
                            true to "agent_display_released"
                        }
                        "shell_status" -> {
                            val d = s.agentDisplay
                            val orient = when {
                                d == null -> "none"
                                d.width > d.height -> "horizontal"
                                else -> "vertical"
                            }
                            val state = shellHelperBridge.state.value.javaClass.simpleName
                            true to "bridge=$state;paired=$wirelessDebuggingPaired;orientation=$orient"
                        }
                        "shell_tap" -> {
                            val ownDisplayId = s.agentDisplay?.displayId
                                ?: return@withLock false to "agent_display_not_created"
                            val displayId = params["display_id"]?.toIntOrNull()
                                ?: ownDisplayId
                            if (displayId != ownDisplayId) return@withLock false to "session_display_mismatch"
                            val x = params["x"]?.toIntOrNull() ?: return@withLock false to "missing_x"
                            val y = params["y"]?.toIntOrNull() ?: return@withLock false to "missing_y"
                            val isPassword = params["is_password_field"]?.toBooleanStrictOrNull() ?: false
                            shellHelperBridge.injectTap(
                                displayId = displayId,
                                x = x,
                                y = y,
                                actionLabel = params["action_label"],
                                isPasswordField = isPassword,
                            )
                        }
                        "shell_key" -> {
                            val ownDisplayId = s.agentDisplay?.displayId
                                ?: return@withLock false to "agent_display_not_created"
                            val displayId = params["display_id"]?.toIntOrNull()
                                ?: ownDisplayId
                            if (displayId != ownDisplayId) return@withLock false to "session_display_mismatch"
                            val keyCode = params["key_code"]?.toIntOrNull()
                                ?: return@withLock false to "missing_key_code"
                            val isPassword = params["is_password_field"]?.toBooleanStrictOrNull() ?: false
                            shellHelperBridge.injectKey(
                                displayId = displayId,
                                keyCode = keyCode,
                                actionLabel = params["action_label"],
                                isPasswordField = isPassword,
                            )
                        }
                        "shell_launch" -> {
                            val pkg = params["package"] ?: return@withLock false to "missing_package"
                            val ownDisplayId = s.agentDisplay?.displayId
                                ?: return@withLock false to "agent_display_not_created"
                            val displayId = params["display_id"]?.toIntOrNull()
                                ?: ownDisplayId
                            if (displayId != ownDisplayId) return@withLock false to "session_display_mismatch"
                            shellHelperBridge.launchOnDisplay(pkg, displayId)
                        }
                        "knowledge_hint" -> {
                            val entry = JumiKnowledgeLoader.matchApp(knowledgeEntries, params["package"])
                                ?: JumiKnowledgeLoader.matchSite(knowledgeEntries, params["host"])
                            if (entry == null) {
                                false to "knowledge_not_found"
                            } else {
                                true to "${entry.id}:${entry.title}"
                            }
                        }
                        else -> false to "unknown_phone_op"
                    }
                } finally {
                    s.planApproved = false
                }
            }
        }
    }

    private fun resultOf(result: ActionResult): Pair<Boolean, String> = when (result) {
        is ActionResult.Ok -> if (result.verification == Verification.MISMATCH) {
            false to "postcondition_mismatch"
        } else {
            true to "ok"
        }
        is ActionResult.Failed -> false to result.reason
    }
}
