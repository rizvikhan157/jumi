package dev.jumi.voice.phonecontrol

import dev.jumi.voice.phonecontrol.mika.ActionResult
import dev.jumi.voice.phonecontrol.mika.ConfirmationGate
import dev.jumi.voice.phonecontrol.mika.ConfirmationRequest
import dev.jumi.voice.phonecontrol.mika.DeclareResult
import dev.jumi.voice.phonecontrol.mika.IrrevAction
import dev.jumi.voice.phonecontrol.mika.PhoneAutomationEngine
import java.util.concurrent.ConcurrentHashMap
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
 * Multi-agent honesty: each agentId gets its own session state (typed-plan
 * flag, ConfirmationGate, snapshot/ref tables inside its own JumiScreenPort),
 * so 2-3 agents keep isolated sessions. Device mutations are serialized
 * through one mutex because there is one main display driven through one
 * accessibility service; true separate hidden screens per agent would need
 * Mika's AgentDisplay + IMikaShell shell-uid helper, which is not seated.
 * No cloud/server is involved at any point.
 */
object JumiPhoneSessions {

    private class Session(val agentId: String) {
        @Volatile var planApproved: Boolean = false
        @Volatile var port: JumiScreenPort? = null
        val gate = ConfirmationGate()
    }

    private val sessions = ConcurrentHashMap<String, Session>()
    private val deviceMutex = Mutex()

    fun sessionIds(): Set<String> = sessions.keys.toSet()

    fun revokeAllSessions() {
        sessions.values.forEach {
            it.planApproved = false
            it.gate.reset()
        }
    }

    private fun session(agentId: String): Session =
        sessions.getOrPut(agentId) { Session(agentId) }

    private fun portFor(s: Session, service: JumiAccessibilityMonitorService): JumiScreenPort =
        s.port ?: JumiScreenPort(
            service = service,
            permissionsProvider = { service.currentGatePermissions() },
            planApprovedProvider = { s.planApproved },
        ).also { s.port = it }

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
        val service = JumiAccessibilityMonitorService.instance
            ?: return false to "accessibility_service_not_running_enable_in_settings"
        val s = session(agentId)
        s.planApproved = planReason.isNotBlank()
        val port = portFor(s, service)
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
                return false to "payment_action_needs_user_takeover"
            }
        }
        return runBlocking {
            deviceMutex.withLock {
                when (op) {
                    "snapshot" -> {
                        val snap = port.snapshot()
                        true to (snap.packageName ?: snap.captureError ?: "ok")
                    }
                    "find" -> {
                        val snap = port.snapshot()
                        val json = PhoneAutomationEngine.find(
                            snap,
                            PhoneAutomationEngine.Query(text = params["query"]),
                            (params["limit"]?.toIntOrNull() ?: 20).coerceIn(1, 100),
                        )
                        true to json.toString()
                    }
                    "open_app" -> {
                        val pkg = params["package"] ?: return@withLock false to "missing_package"
                        resultOf(port.openApp(pkg, params["cold"]?.toBooleanStrictOrNull() ?: false))
                    }
                    "tap_xy" -> resultOf(
                        port.tapXY(
                            params["x"]?.toIntOrNull() ?: return@withLock false to "missing_x",
                            params["y"]?.toIntOrNull() ?: return@withLock false to "missing_y",
                        ),
                    )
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
                    "back" -> resultOf(port.back())
                    "list_apps" -> {
                        val apps = port.listApps()
                        true to apps.joinToString(",") { it.first }.take(4000)
                    }
                    else -> false to "unknown_phone_op"
                }
            }
        }
    }

    private fun resultOf(result: ActionResult): Pair<Boolean, String> = when (result) {
        is ActionResult.Ok -> true to "ok"
        is ActionResult.Failed -> false to result.reason
    }
}
