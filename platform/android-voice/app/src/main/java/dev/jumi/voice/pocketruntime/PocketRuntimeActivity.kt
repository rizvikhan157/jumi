package dev.jumi.voice.pocketruntime

import android.app.Activity
import android.os.Bundle
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.TextView

/**
 * Classic Android Views Activity binding PocketRuntimeUiController.
 *
 * Flow: paste https:// repo link -> Inspect -> Compatibility & Security Risk report ->
 * explicit approval (+ separate dependency-download opt-in) -> Run / Stop -> Run receipt.
 * No Compose rewrite; no personal memory/credentials/phone file access.
 */
class PocketRuntimeActivity : Activity() {

    private val controller = PocketRuntimeUiController()

    // Hook injected by host app runtime bridge (Python PocketRuntimeService).
    var onInspectRequested: ((String, (PocketInspectionUiState) -> Unit) -> Unit)? = null
    var onRunRequested: ((String, Boolean, (PocketRunUiState) -> Unit) -> Unit)? = null
    var onStopRequested: ((String) -> Unit)? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(resources.getIdentifier("activity_pocket_runtime", "layout", packageName))

        val repoInput = findViewById<EditText>(id("pocket_repo_url_input"))
        val inspectBtn = findViewById<Button>(id("pocket_inspect_button"))
        val reportText = findViewById<TextView>(id("pocket_report_text"))
        val approveBox = findViewById<CheckBox>(id("pocket_approve_run_checkbox"))
        val depsBox = findViewById<CheckBox>(id("pocket_approve_deps_checkbox"))
        val runBtn = findViewById<Button>(id("pocket_run_button"))
        val stopBtn = findViewById<Button>(id("pocket_stop_button"))
        val receiptText = findViewById<TextView>(id("pocket_receipt_text"))

        runBtn.isEnabled = false

        inspectBtn.setOnClickListener {
            val (ok, result) = controller.validateHttpsRepoLink(repoInput.text.toString())
            if (!ok) {
                reportText.text = "Blocked: $result"
                runBtn.isEnabled = false
                return@setOnClickListener
            }
            val hook = onInspectRequested
            if (hook == null) {
                reportText.text = "Transport hook not wired yet (HTTPS link validated: $result)."
                return@setOnClickListener
            }
            hook(result) { state ->
                controller.onInspectionLoaded(state)
                reportText.text = buildReportText(state)
                approveBox.isChecked = false
                depsBox.isChecked = false
                runBtn.isEnabled = false
            }
        }

        val syncApproval = {
            controller.onUserApprovalChanged(
                approved = approveBox.isChecked,
                allowDependencyDownload = depsBox.isChecked,
            )
            runBtn.isEnabled = controller.activeInspection?.canRun == true
        }
        approveBox.setOnCheckedChangeListener { _, _ -> syncApproval() }
        depsBox.setOnCheckedChangeListener { _, _ -> syncApproval() }

        runBtn.setOnClickListener {
            val inspection = controller.activeInspection ?: return@setOnClickListener
            if (!inspection.canRun) {
                receiptText.text = "Blocked: ${inspection.blockReason}"
                return@setOnClickListener
            }
            val hook = onRunRequested
            if (hook == null) {
                receiptText.text = "Runtime execution hook not wired yet."
                return@setOnClickListener
            }
            hook(inspection.workspaceId, inspection.dependencyDownloadApproved) { runState ->
                controller.onRunResult(runState)
                receiptText.text =
                    "Status: ${runState.status} | exit=${runState.exitCode} | ${runState.durationSeconds}s\n${runState.stdoutLog}\n${runState.stderrLog}"
            }
        }

        stopBtn.setOnClickListener {
            val wid = controller.activeInspection?.workspaceId ?: return@setOnClickListener
            onStopRequested?.invoke(wid)
            receiptText.text = "Kill switch sent for workspace $wid."
        }
    }

    private fun buildReportText(s: PocketInspectionUiState): String = buildString {
        appendLine("Workspace: ${s.workspaceId} (${s.category} / ${s.supportLevel})")
        appendLine("Compatibility: ${s.compatibilityReason}")
        appendLine("Security Risk: ${s.securityOverallSeverity} (${s.securityFindings.size} findings)")
        appendLine("Network: ${s.networkPolicy} | Personal memory: ${s.personalMemoryAccess}")
        if (s.blockReason.isNotBlank()) appendLine("Status: ${s.blockReason}")
    }

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)
}
