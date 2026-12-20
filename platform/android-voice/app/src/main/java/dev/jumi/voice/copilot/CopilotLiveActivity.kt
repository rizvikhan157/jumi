package dev.jumi.voice.copilot

import android.app.Activity
import android.os.Bundle
import android.widget.Button
import android.widget.TextView
import androidx.core.content.ContextCompat
import dev.jumi.voice.JumiCoreBridge
import dev.jumi.voice.JumiRuntime
import org.json.JSONArray
import java.util.concurrent.Executors

/**
 * Classic Android Views Activity binding CopilotLiveController.
 *
 * Displays:
 * - Active Workspaces list
 * - Live Action Timeline (actions & receipts only — never hidden reasoning)
 * - Current step, completed steps, permission details, local-execution indicator
 * - Controls: Pause / Resume / Stop, Take Control, "Let Jumi Continue in Background"
 * - SHARED_SCREEN preview state: UNAVAILABLE unless explicit consent && surface ready (no fake preview).
 */
class CopilotLiveActivity : Activity() {

    private val controller = CopilotLiveController()
    private var selectedWorkspaceId: String? = null
    private val executor = Executors.newSingleThreadExecutor()

    private fun copilotTransport(): JumiCoreBridge.CopilotTransport? =
        JumiRuntime.install(applicationContext) as? JumiCoreBridge.CopilotTransport

    /** Refresh the local controller from the real Python workspace state. */
    private fun refreshFromPython() {
        val transport = copilotTransport() ?: return
        executor.execute {
            val reply = transport.copilotStatus()
            if (!reply.ok || reply.workspacesJson.isBlank()) return@execute
            try {
                val arr = JSONArray(reply.workspacesJson)
                val states = mutableListOf<ActiveWorkspaceUiState>()
                for (i in 0 until arr.length()) {
                    val obj = arr.optJSONObject(i) ?: continue
                    val mode = runCatching {
                        CopilotModeUi.valueOf(obj.optString("mode").uppercase())
                    }.getOrDefault(CopilotModeUi.BACKGROUND)
                    val timeline = mutableListOf<TimelineReceiptUi>()
                    val tl = obj.optJSONArray("timeline")
                    if (tl != null) {
                        for (j in 0 until tl.length()) {
                            val ev = tl.optJSONObject(j) ?: continue
                            val previewLines = mutableListOf<String>()
                            val blocks = ev.optJSONArray("preview_blocks")
                            if (blocks != null) {
                                for (b in 0 until blocks.length()) {
                                    val block = blocks.optJSONObject(b) ?: continue
                                    val kind = block.optString("kind").ifBlank { "preview" }
                                    val text = block.optString("text")
                                    if (text.isNotBlank()) previewLines.add("[$kind] $text")
                                }
                            }
                            timeline.add(
                                TimelineReceiptUi(
                                    stepIndex = ev.optInt("step_index", j + 1),
                                    label = ev.optString("label"),
                                    status = ev.optString("status"),
                                    permissionDetail = ev.optString("permission_detail"),
                                    localExecution = ev.optBoolean("local_execution", true),
                                    receiptSummary = ev.optString("receipt_summary"),
                                    agent = ev.optString("agent").takeIf { it.isNotBlank() },
                                    previewSummary = previewLines.firstOrNull()?.take(160).orEmpty(),
                                    previewText = previewLines.joinToString("\n"),
                                )
                            )
                        }
                    }
                    val completed = mutableListOf<String>()
                    val done = obj.optJSONArray("completed_steps")
                    if (done != null) {
                        for (j in 0 until done.length()) completed.add(done.optString(j))
                    }
                    states.add(
                        ActiveWorkspaceUiState(
                            workspaceId = obj.optString("workspace_id"),
                            title = obj.optString("title"),
                            mode = mode,
                            status = obj.optString("status"),
                            controlOwner = obj.optString("control_owner"),
                            currentStep = obj.optString("current_step"),
                            completedSteps = completed,
                            timeline = timeline,
                            previewState = controller.resolvePreviewState(
                                mode,
                                consentGranted = obj.optBoolean("shared_screen_consent", false),
                                surfaceReady = obj.optBoolean("preview_active", false),
                            ),
                            allowPersonalMemory = obj.optBoolean("allow_personal_memory", false),
                            sharedScreenConsent = obj.optBoolean("shared_screen_consent", false),
                            dataLocation = obj.optString("data_location").ifBlank { "on_device_app_private" },
                            fileAccessScope = obj.optString("file_access_scope").ifBlank { "app_private" },
                            networkAccess = obj.optString("network_access").ifBlank { "not_used_by_workspace_state" },
                        )
                    )
                }
                runOnUiThread {
                    controller.replaceAll(states)
                    render()
                }
            } catch (t: Throwable) {
                return@execute
            }
        }
    }

    private fun dispatchControl(workspaceId: String, action: String) {
        executor.execute {
            copilotTransport()?.copilotControl(workspaceId, action)
            if (action == "continue_in_background") {
                val intent = android.content.Intent(
                    applicationContext,
                    CopilotForegroundHost::class.java,
                ).setAction(CopilotForegroundHost.ACTION_START_WORKSPACE)
                    .putExtra(CopilotForegroundHost.EXTRA_WORKSPACE_ID, workspaceId)
                ContextCompat.startForegroundService(applicationContext, intent)
                CopilotSyncScheduler.schedule(applicationContext, workspaceId)
            }
            if (action == "stop") {
                CopilotSyncScheduler.cancel(applicationContext, workspaceId)
            }
        }
    }

    var onControlEvent: ((String, String) -> Unit)? = null

    private var renderAction: () -> Unit = {}

    private fun render() = renderAction()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(resources.getIdentifier("activity_copilot_live", "layout", packageName))

        val workspacesText = findViewById<TextView>(id("copilot_workspaces_text"))
        val previewText = findViewById<TextView>(id("copilot_preview_status_text"))
        val previewDetailText = findViewById<TextView>(id("copilot_preview_detail_text"))
        val timelineText = findViewById<TextView>(id("copilot_timeline_text"))
        val privacyText = findViewById<TextView>(id("copilot_privacy_text"))
        val viewLiveButton = findViewById<Button>(id("copilot_view_live_button"))
        val pauseButton = findViewById<Button>(id("copilot_pause_button"))
        val resumeButton = findViewById<Button>(id("copilot_resume_button"))
        val stopButton = findViewById<Button>(id("copilot_stop_button"))
        val takeControlButton = findViewById<Button>(id("copilot_take_control_button"))
        val continueBgButton = findViewById<Button>(id("copilot_continue_bg_button"))

        renderAction = {
            val active = controller.activeWorkspaces()
            if (active.isEmpty()) {
                workspacesText.text = "No active workspaces."
                previewText.text = "Preview: UNAVAILABLE"
                previewDetailText.text = "No workspace selected. Structured timeline only."
                privacyText.text = "Privacy: Local execution | Network: not used by workspace state | Files: app-private"
                timelineText.text = "Live Action Timeline will show steps and receipts here."
                viewLiveButton.isEnabled = true
                pauseButton.isEnabled = false
                resumeButton.isEnabled = false
                stopButton.isEnabled = false
                takeControlButton.isEnabled = false
                continueBgButton.isEnabled = false
            } else {
                val current = active.firstOrNull { it.workspaceId == selectedWorkspaceId } ?: active.first()
                selectedWorkspaceId = current.workspaceId
                workspacesText.text = active.joinToString("\n") {
                    "${it.title} [${it.mode.name} | ${it.status} | owner=${it.controlOwner} | step=${it.currentStep} | completed ${it.completedCount}/${it.totalSteps} | data=${it.dataLocation}]"
                }
                privacyText.text = "Privacy: Local execution | Network: ${current.networkAccess} | Files: ${current.fileAccessScope} | Personal memory: ${if (current.allowPersonalMemory) "allowed" else "off by default"}" 
                previewText.text = "Preview: ${current.previewState.name}"
                // Preview detail comes only from real event payloads emitted
                // by a producer; otherwise the structured timeline is the view.
                val latestPreview = current.timeline.lastOrNull { it.previewText.isNotBlank() }
                previewDetailText.text = latestPreview?.previewText
                    ?: "No terminal/file/test preview payload in the latest real event. Structured timeline only."
                val controls = controlsFor(current)
                viewLiveButton.isEnabled = controls.watch
                pauseButton.isEnabled = controls.pause
                resumeButton.isEnabled = controls.resume
                stopButton.isEnabled = controls.stop
                takeControlButton.isEnabled = controls.takeControl
                continueBgButton.isEnabled = controls.continueInBackground
                timelineText.text = buildString {
                    appendLine("Current step: ${current.currentStep}")
                    appendLine("Completed: ${current.completedSteps.size}")
                    current.timeline.forEach { ev ->
                        val exec = if (ev.localExecution) "LOCAL" else "REMOTE"
                        val agentPrefix = ev.agent?.let { "[$it] " }.orEmpty()
                        appendLine("#${ev.stepIndex} [${ev.status} | $exec] $agentPrefix${ev.label} (${ev.permissionDetail}) -> ${ev.receiptSummary}")
                    }
                }
            }
        }

        findViewById<Button>(id("copilot_view_live_button")).setOnClickListener {
            // Honest View Live: re-read real Python state; preview resolves
            // to VISIBLE_LIVE only with consent + ready surface, else UNAVAILABLE.
            refreshFromPython()
            render()
        }
        findViewById<Button>(id("copilot_pause_button")).setOnClickListener {
            selectedWorkspaceId?.let { wid ->
                controller.pause(wid)
                onControlEvent?.invoke(wid, "pause")
                dispatchControl(wid, "pause")
                render()
            }
        }
        findViewById<Button>(id("copilot_resume_button")).setOnClickListener {
            selectedWorkspaceId?.let { wid ->
                controller.resume(wid)
                onControlEvent?.invoke(wid, "resume")
                dispatchControl(wid, "resume")
                render()
            }
        }
        findViewById<Button>(id("copilot_stop_button")).setOnClickListener {
            selectedWorkspaceId?.let { wid ->
                controller.stop(wid)
                onControlEvent?.invoke(wid, "stop")
                dispatchControl(wid, "stop")
                render()
            }
        }
        findViewById<Button>(id("copilot_take_control_button")).setOnClickListener {
            selectedWorkspaceId?.let { wid ->
                controller.takeControl(wid)
                onControlEvent?.invoke(wid, "take_control")
                dispatchControl(wid, "take_control")
                render()
            }
        }
        findViewById<Button>(id("copilot_continue_bg_button")).setOnClickListener {
            selectedWorkspaceId?.let { wid ->
                controller.continueInBackground(wid)
                onControlEvent?.invoke(wid, "continue_in_background")
                dispatchControl(wid, "continue_in_background")
                render()
            }
        }

        render()
        refreshFromPython()
    }

    override fun onDestroy() {
        executor.shutdownNow()
        super.onDestroy()
    }

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)
}
