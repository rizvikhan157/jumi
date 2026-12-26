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
import kotlinx.coroutines.sync.Semaphore

/**
 * Jumi-original multi-agent phone session dispatcher.
 *
 * Combined architecture: existing Jumi pieces (permission policy, Python
 * bridge contract, voice-entry transports) meet the seated Mika pieces
 * (AgentDisplay frame pipeline, ScreenPort interface, PhoneAutomationEngine
 * queries + pacing, ConfirmationGate) here, on-device only.
 *
 * Parallel hidden screens (2026-12-26): there is NO device-wide dispatcher
 * lock. Every agentId owns its own session: its own FIFO [JumiAgentQueue],
 * its own ScreenPort bound to its own hidden display id, its own
 * AgentDisplay, its own ConfirmationGate and its own metadata-only tape.
 * Distinct agents execute concurrently; the same agent executes its own ops
 * FIFO one at a time, so one agent's screen and tape can never mix with
 * another's. Concurrency is bounded by [MAX_PARALLEL_AGENTS] (4) and by
 * [MAX_HIDDEN_DISPLAYS] (4) shell-helper displays.
 *
 * No user-created agent is needed: [dispatchCommand] accepts the agent tasks
 * a command asks for (1..4), and each agent starts its own session and,
 * when requested, its own hidden display behind the same fail-closed gate
 * (revoked -> missing typed plan -> missing capture consent).
 * Hidden-display support still requires the opt-in Wireless Debugging
 * shell-uid handoff; no root or Shizuku is used.
 */
object JumiPhoneSessions {

    enum class SessionLifecycleState { IDLE, RUNNING, PAUSED, STOPPED, CANCELLED }

    const val MAX_PARALLEL_AGENTS: Int = JumiPhoneCommandLimits.MAX_AGENTS_PER_COMMAND
    const val MAX_HIDDEN_DISPLAYS: Int = JumiPhoneCommandLimits.MAX_HIDDEN_DISPLAYS
    const val EXECUTION_MODE: String = JumiPhoneCommandLimits.EXECUTION_MODE

    private val mutatingOps = setOf(
        "open_app", "tap_xy", "tap_ref", "type_text", "scroll", "swipe", "back",
        "agent_display_create", "agent_display_launch",
        "shell_tap", "shell_key", "shell_launch",
    )

    private class Session(val agentId: String, parallelSlots: Semaphore) {
        @Volatile var planApproved: Boolean = false
        @Volatile var lifecycleState: SessionLifecycleState = SessionLifecycleState.IDLE
        @Volatile var port: JumiScreenPort? = null
        @Volatile var portDisplayId: Int? = null
        @Volatile var agentDisplay: AgentDisplay? = null
        @Volatile var displayHost: ShellVirtualDisplayHost? = null
        val gate = ConfirmationGate()
        val queue = JumiAgentQueue(agentId, parallelSlots)
    }

    private val parallelSlots = Semaphore(MAX_PARALLEL_AGENTS)
    private val sessions = ConcurrentHashMap<String, Session>()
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

    private val commandRunner = JumiAgentCommandRunner(
        maxAgents = MAX_PARALLEL_AGENTS,
        runAgentTask = { task -> runAgentTask(task) },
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
        sessions[agentId.trim()]?.agentDisplay?.frames

    fun currentDisplayFrameTimestampNanos(agentId: String): Long? =
        sessions[agentId.trim()]?.agentDisplay?.lastFrameAt()

    fun sessionIds(): Set<String> = sessions.keys.toSet()

    fun sessionState(agentId: String): SessionLifecycleState =
        sessions[agentId.trim()]?.lifecycleState ?: SessionLifecycleState.IDLE

    /** This agent's own tape copy (metadata only); never another agent's entries. */
    fun sessionTape(agentId: String): List<JumiTapeEntry> =
        sessions[agentId.trim()]?.queue?.tapeSnapshot() ?: emptyList()

    fun sessionQueueDepth(agentId: String): Int =
        sessions[agentId.trim()]?.queue?.queued ?: 0

    /**
     * Run one command as up to [MAX_PARALLEL_AGENTS] self-driving agents.
     * Blocks until every agent's chain finished or the bounded budget hit.
     */
    fun dispatchCommand(
        commandId: String,
        tasks: List<JumiAgentTask>,
        timeoutMs: Long = JumiPhoneCommandLimits.DEFAULT_COMMAND_TIMEOUT_MS,
    ): JumiCommandOutcome = commandRunner.run(commandId, tasks, timeoutMs)

    /** Parse a flat `phone_parallel_command` payload and run it, fail-closed. */
    fun dispatchCommandParams(params: Map<String, String>): JumiCommandOutcome =
        when (val parsed = JumiPhoneCommandCodec.parse(params)) {
            is JumiPhoneCommandParse.Rejected -> JumiCommandOutcome(
                commandId = params["command_id"]?.trim().orEmpty(),
                ok = false,
                reason = parsed.reason,
                agents = emptyList(),
            )
            is JumiPhoneCommandParse.Accepted ->
                commandRunner.run(parsed.commandId, parsed.tasks)
        }

    fun revokeAllSessions() {
        wirelessDebuggingPaired = false
        JumiShellHandoffProvider.clearPendingToken()
        shellHelperBridge.revokeAll()
        sessions.values.forEach { s ->
            s.lifecycleState = SessionLifecycleState.STOPPED
            s.planApproved = false
            s.gate.reset()
            // Release through the agent's own queue so an in-flight op is never
            // torn down mid-turn; if the queue is saturated, release directly.
            val deferred = runBlocking {
                s.queue.enqueue(onFull = { false }) {
                    releaseAgentDisplay(s)
                    true
                }
            }
            if (!deferred) releaseAgentDisplay(s)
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
        sessions.getOrPut(agentId) { Session(agentId, parallelSlots) }

    private fun portFor(s: Session, service: JumiAccessibilityMonitorService): JumiScreenPort {
        val displayId = s.agentDisplay?.displayId
        val current = s.port
        if (current != null && s.portDisplayId == displayId) return current
        return JumiScreenPort(
            service = service,
            permissionsProvider = { service.currentGatePermissions() },
            planApprovedProvider = { s.planApproved },
            targetDisplayId = displayId,
            sessionTag = s.agentId,
        ).also {
            s.port = it
            s.portDisplayId = displayId
        }
    }

    /**
     * Execute one phone op for [agentId]. [planReason] is the typed-plan
     * reason from the bridge contract; blank means no typed plan and every
     * mutating op fails closed in JumiPhoneControlPolicy.
     *
     * The op runs inside this agent's own FIFO queue turn: ops for the same
     * agent are ordered behind each other, ops for other agents run in
     * parallel. Returns (ok, reason-or-payload) in the bridge contract shape.
     */
    fun execute(
        agentId: String,
        op: String,
        params: Map<String, String>,
        planReason: String,
    ): Pair<Boolean, String> {
        val id = agentId.trim()
        if (id.isEmpty()) return false to "missing_agent_id"
        val s = session(id)
        return runBlocking {
            s.queue.enqueue(
                onFull = {
                    false to "agent_queue_full;agent_id=${s.agentId};execution_mode=$EXECUTION_MODE"
                },
            ) {
                val result = executeInTurn(s, op, params, planReason)
                s.queue.record(op, result.first, result.second, s.agentDisplay?.displayId ?: -1)
                result
            }
        }
    }

    private fun runAgentTask(task: JumiAgentTask): JumiAgentOutcome {
        val id = task.agentId.trim()
        if (id.isEmpty()) {
            return JumiAgentOutcome(task.agentId, false, "missing_agent_id", -1)
        }
        val s = session(id)
        return runBlocking {
            s.queue.enqueue(
                onFull = { JumiAgentOutcome(id, false, "agent_queue_full", -1) },
            ) {
                runTaskInTurn(s, task)
            }
        }
    }

    /**
     * One agent's whole chain inside its own queue turn: it starts its own
     * session (no user-created agent), optionally creates its own hidden
     * display behind the standard gate, then runs its own steps in order.
     * The first failing step stops this agent fail-closed; other agents are
     * untouched because they hold different queues, ports and displays.
     */
    private suspend fun runTaskInTurn(s: Session, task: JumiAgentTask): JumiAgentOutcome {
        val steps = ArrayList<Pair<Boolean, String>>()
        suspend fun step(op: String, params: Map<String, String>): Pair<Boolean, String> {
            val result = executeInTurn(s, op, params, task.planReason)
            s.queue.record(op, result.first, result.second, s.agentDisplay?.displayId ?: -1)
            steps += result
            return result
        }
        fun outcome(ok: Boolean, reason: String): JumiAgentOutcome =
            JumiAgentOutcome(s.agentId, ok, reason, s.agentDisplay?.displayId ?: -1, steps)

        val started = step("session_start", emptyMap())
        if (!started.first) return outcome(false, started.second)
        if (task.needsHiddenDisplay) {
            val created = step(
                "agent_display_create",
                mapOf(
                    "width" to task.displayWidth.toString(),
                    "height" to task.displayHeight.toString(),
                    "dpi" to task.displayDpi.toString(),
                ),
            )
            if (!created.first) return outcome(false, created.second)
        }
        for (agentStep in task.steps) {
            val result = step(agentStep.op, agentStep.params)
            if (!result.first) return outcome(false, result.second)
        }
        return outcome(true, "ok")
    }

    private suspend fun executeInTurn(
        s: Session,
        op: String,
        params: Map<String, String>,
        planReason: String,
    ): Pair<Boolean, String> {
        val previewSecretMarkers = listOf("password", "passcode", "otp", "pin_code", "pin code")
        when (op) {
            "session_stop" -> {
                s.lifecycleState = SessionLifecycleState.STOPPED
                s.planApproved = false
                releaseAgentDisplay(s)
                return true to "state=stopped;agent_id=${s.agentId};execution_mode=$EXECUTION_MODE;device_proven=false"
            }
            "session_cancel" -> {
                s.lifecycleState = SessionLifecycleState.CANCELLED
                s.planApproved = false
                releaseAgentDisplay(s)
                return true to "state=cancelled;agent_id=${s.agentId};execution_mode=$EXECUTION_MODE;device_proven=false"
            }
            "session_status" -> {
                val d = s.agentDisplay
                return true to "state=${s.lifecycleState.name.lowercase()};agent_id=${s.agentId};" +
                    "has_display=${d != null};display_id=${d?.displayId ?: -1};" +
                    "sessions=${sessions.size};execution_mode=$EXECUTION_MODE;" +
                    "queue_waiting=${s.queue.queued};queue_active=${s.queue.active};queue_done=${s.queue.done};" +
                    "tape_entries=${s.queue.tapeSnapshot().size};tape_owner=${s.agentId};" +
                    "max_parallel_agents=$MAX_PARALLEL_AGENTS;max_hidden_displays=$MAX_HIDDEN_DISPLAYS;" +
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
                    "edits_data=$editsData;target=${label.take(80)};execution_mode=$EXECUTION_MODE"
            }
        }
        val service = JumiAccessibilityMonitorService.instance
            ?: return false to "accessibility_service_not_running_enable_in_settings"
        // Scope typed-plan approval strictly to this agent's own serialized
        // turn so concurrent calls for the same agentId cannot race and no
        // approved flag leaks after the op returns (fail-closed default).
        s.planApproved = planReason.isNotBlank()
        return try {
            val port = portFor(s, service)
            val hidden = s.agentDisplay
            if (op in mutatingOps) {
                when (s.lifecycleState) {
                    SessionLifecycleState.PAUSED -> return false to "session_paused"
                    SessionLifecycleState.STOPPED -> return false to "session_stopped"
                    SessionLifecycleState.CANCELLED -> return false to "session_cancelled"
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
                    return false to "payment_action_needs_user_takeover"
                }
            }
            when (op) {
                "session_start" -> {
                    if (service.currentGatePermissions().revoked) return false to "permissions_revoked"
                    s.lifecycleState = SessionLifecycleState.RUNNING
                    true to "state=running;agent_id=${s.agentId};execution_mode=$EXECUTION_MODE;device_proven=false"
                }
                "session_pause" -> {
                    s.lifecycleState = SessionLifecycleState.PAUSED
                    s.planApproved = false
                    true to "state=paused;agent_id=${s.agentId};execution_mode=$EXECUTION_MODE;device_proven=false"
                }
                "session_resume" -> {
                    if (service.currentGatePermissions().revoked) {
                        false to "permissions_revoked"
                    } else if (s.lifecycleState != SessionLifecycleState.PAUSED) {
                        false to "session_not_paused_cannot_resume"
                    } else {
                        s.lifecycleState = SessionLifecycleState.RUNNING
                        true to "state=running;agent_id=${s.agentId};execution_mode=$EXECUTION_MODE;device_proven=false"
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
                    if (snap.captureError != null) return false to snap.captureError
                    val json = PhoneAutomationEngine.find(
                        snap,
                        PhoneAutomationEngine.Query(text = params["query"]),
                        (params["limit"]?.toIntOrNull() ?: 20).coerceIn(1, 100),
                    )
                    true to json.toString()
                }
                "open_app" -> {
                    val pkg = params["package"] ?: return false to "missing_package"
                    if (hidden != null) {
                        val host = s.displayHost ?: return false to "virtual_display_host_missing"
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
                    val x = params["x"]?.toIntOrNull() ?: return false to "missing_x"
                    val y = params["y"]?.toIntOrNull() ?: return false to "missing_y"
                    if (hidden != null) {
                        if (x !in 0 until hidden.width || y !in 0 until hidden.height) {
                            return false to "hidden_display_coordinates_out_of_bounds"
                        }
                        resultOf(port.tapXY(x, y))
                    } else {
                        resultOf(port.tapXY(x, y))
                    }
                }
                "tap_ref" -> resultOf(
                    port.tapRef(
                        params["ref"] ?: return false to "missing_ref",
                        params["snapshot_id"] ?: "",
                    ),
                )
                "type_text" -> resultOf(
                    port.typeText(
                        params["ref"], params["snapshot_id"],
                        params["text"] ?: return false to "missing_text",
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
                        params["x1"]?.toIntOrNull() ?: return false to "missing_x1",
                        params["y1"]?.toIntOrNull() ?: return false to "missing_y1",
                        params["x2"]?.toIntOrNull() ?: return false to "missing_x2",
                        params["y2"]?.toIntOrNull() ?: return false to "missing_y2",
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
                            "helper=${shellHelperBridge.state.value.javaClass.simpleName};" +
                            "max_hidden_displays=$MAX_HIDDEN_DISPLAYS;execution_mode=$EXECUTION_MODE;device_proven=false"
                    }
                }
                "agent_display_create" -> {
                    displayGateFailure(s, service)?.let { return false to it }
                    if (s.agentDisplay != null) {
                        return false to "agent_display_already_created_release_first"
                    }
                    val dm = service.getSystemService(DisplayManager::class.java)
                        ?: return false to "virtual_display_create_failed"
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
                    displayGateFailure(s, service)?.let { return false to it }
                    val pkg = params["package"] ?: return false to "missing_package"
                    val display = s.agentDisplay
                        ?: return false to "agent_display_not_created"
                    val host = s.displayHost
                        ?: return false to "virtual_display_create_failed"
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
                        ?: return false to "agent_display_not_created"
                    val displayId = params["display_id"]?.toIntOrNull()
                        ?: ownDisplayId
                    if (displayId != ownDisplayId) return false to "session_display_mismatch"
                    val x = params["x"]?.toIntOrNull() ?: return false to "missing_x"
                    val y = params["y"]?.toIntOrNull() ?: return false to "missing_y"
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
                        ?: return false to "agent_display_not_created"
                    val displayId = params["display_id"]?.toIntOrNull()
                        ?: ownDisplayId
                    if (displayId != ownDisplayId) return false to "session_display_mismatch"
                    val keyCode = params["key_code"]?.toIntOrNull()
                        ?: return false to "missing_key_code"
                    val isPassword = params["is_password_field"]?.toBooleanStrictOrNull() ?: false
                    shellHelperBridge.injectKey(
                        displayId = displayId,
                        keyCode = keyCode,
                        actionLabel = params["action_label"],
                        isPasswordField = isPassword,
                    )
                }
                "shell_launch" -> {
                    val pkg = params["package"] ?: return false to "missing_package"
                    val ownDisplayId = s.agentDisplay?.displayId
                        ?: return false to "agent_display_not_created"
                    val displayId = params["display_id"]?.toIntOrNull()
                        ?: ownDisplayId
                    if (displayId != ownDisplayId) return false to "session_display_mismatch"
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

    private fun resultOf(result: ActionResult): Pair<Boolean, String> = when (result) {
        is ActionResult.Ok -> if (result.verification == Verification.MISMATCH) {
            false to "postcondition_mismatch"
        } else {
            true to "ok"
        }
        is ActionResult.Failed -> false to result.reason
    }
}
