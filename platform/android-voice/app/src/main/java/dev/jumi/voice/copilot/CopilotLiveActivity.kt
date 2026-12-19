package dev.jumi.voice.copilot

import android.app.Activity
import android.os.Bundle
import android.widget.Button
import android.widget.TextView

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

    var onControlEvent: ((String, String) -> Unit)? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(resources.getIdentifier("activity_copilot_live", "layout", packageName))

        val workspacesText = findViewById<TextView>(id("copilot_workspaces_text"))
        val previewText = findViewById<TextView>(id("copilot_preview_status_text"))
        val timelineText = findViewById<TextView>(id("copilot_timeline_text"))

        fun render() {
            val active = controller.activeWorkspaces()
            if (active.isEmpty()) {
                workspacesText.text = "No active workspaces."
                previewText.text = "Preview: UNAVAILABLE"
                timelineText.text = "Live Action Timeline will show steps and receipts here."
                return
            }
            val current = active.firstOrNull { it.workspaceId == selectedWorkspaceId } ?: active.first()
            selectedWorkspaceId = current.workspaceId
            workspacesText.text = active.joinToString("\n") {
                "${it.title} [${it.mode.name} | ${it.status} | owner=${it.controlOwner}]"
            }
            previewText.text = "Preview: ${current.previewState.name}"
            timelineText.text = buildString {
                appendLine("Current step: ${current.currentStep}")
                appendLine("Completed: ${current.completedSteps.size}")
                current.timeline.forEach { ev ->
                    val exec = if (ev.localExecution) "LOCAL" else "REMOTE"
                    appendLine("#${ev.stepIndex} [${ev.status} | $exec] ${ev.label} (${ev.permissionDetail}) -> ${ev.receiptSummary}")
                }
            }
        }

        findViewById<Button>(id("copilot_pause_button")).setOnClickListener {
            selectedWorkspaceId?.let { wid ->
                controller.pause(wid)
                onControlEvent?.invoke(wid, "pause")
                render()
            }
        }
        findViewById<Button>(id("copilot_resume_button")).setOnClickListener {
            selectedWorkspaceId?.let { wid ->
                controller.resume(wid)
                onControlEvent?.invoke(wid, "resume")
                render()
            }
        }
        findViewById<Button>(id("copilot_stop_button")).setOnClickListener {
            selectedWorkspaceId?.let { wid ->
                controller.stop(wid)
                onControlEvent?.invoke(wid, "stop")
                render()
            }
        }
        findViewById<Button>(id("copilot_take_control_button")).setOnClickListener {
            selectedWorkspaceId?.let { wid ->
                controller.takeControl(wid)
                onControlEvent?.invoke(wid, "take_control")
                render()
            }
        }
        findViewById<Button>(id("copilot_continue_bg_button")).setOnClickListener {
            selectedWorkspaceId?.let { wid ->
                controller.continueInBackground(wid)
                onControlEvent?.invoke(wid, "continue_in_background")
                render()
            }
        }

        render()
    }

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)
}
