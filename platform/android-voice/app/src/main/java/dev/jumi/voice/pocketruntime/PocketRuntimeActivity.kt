package dev.jumi.voice.pocketruntime

import android.app.Activity
import android.os.Bundle
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.TextView
import dev.jumi.voice.JumiCoreBridge
import dev.jumi.voice.JumiRuntime
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.Executors

/**
 * Classic Android Views Activity binding PocketRuntimeUiController.
 *
 * Flow: paste https:// repo link -> Inspect -> Compatibility & Security Risk report ->
 * explicit approval (+ separate dependency-download opt-in) -> Run / Stop -> Run receipt.
 * No Compose rewrite; no personal memory/credentials/phone file access.
 */
class PocketRuntimeActivity : Activity() {

    private val controller = PocketRuntimeUiController()
    private val executor = Executors.newSingleThreadExecutor()

    private fun pocketTransport(): JumiCoreBridge.PocketTransport? =
        JumiRuntime.install(applicationContext) as? JumiCoreBridge.PocketTransport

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
            if (hook != null) {
                hook(result) { state ->
                    controller.onInspectionLoaded(state)
                    reportText.text = buildReportText(state)
                    approveBox.isChecked = false
                    depsBox.isChecked = false
                    runBtn.isEnabled = false
                }
                return@setOnClickListener
            }
            // Real host dispatch: Python PocketRuntimeService + HttpsRepoTransport
            // (off the main thread; network fetch happens in Python).
            val transport = pocketTransport()
            if (transport == null) {
                reportText.text = "Runtime not available on this build (HTTPS link validated: $result)."
                return@setOnClickListener
            }
            reportText.text = "Inspecting on-device in isolated workspace..."
            executor.execute {
                val reply = transport.pocketInspect(result)
                runOnUiThread {
                    if (!reply.ok) {
                        reportText.text = "Blocked: ${reply.reason.ifBlank { "inspect_failed" }}"
                        runBtn.isEnabled = false
                        return@runOnUiThread
                    }
                    val state = PocketInspectionUiState(
                        workspaceId = reply.workspaceId,
                        sourceLabel = reply.sourceLabel,
                        category = reply.category,
                        supportLevel = reply.supportLevel,
                        detectedLanguages = parseStringArray(reply.detectedLanguagesJson),
                        detectedDependencies = parseStringArray(reply.detectedDependenciesJson),
                        compatibilityReason = reply.compatibilityReason,
                        securityOverallSeverity = reply.securityOverallSeverity,
                        securityFindings = parseFindings(reply.securityFindingsJson),
                        networkPolicy = reply.networkPolicy.ifBlank { "denied_by_default" },
                        personalMemoryAccess = reply.personalMemoryAccess,
                        credentialsAccess = reply.credentialsAccess,
                    )
                    controller.onInspectionLoaded(state)
                    reportText.text = buildReportText(state)
                    approveBox.isChecked = false
                    depsBox.isChecked = false
                    runBtn.isEnabled = false
                }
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
            if (hook != null) {
                hook(inspection.workspaceId, inspection.dependencyDownloadApproved) { runState ->
                    controller.onRunResult(runState)
                    receiptText.text =
                        "Status: ${runState.status} | exit=${runState.exitCode} | ${runState.durationSeconds}s\n${runState.stdoutLog}\n${runState.stderrLog}"
                }
                return@setOnClickListener
            }
            val transport = pocketTransport()
            if (transport == null) {
                receiptText.text = "Runtime not available on this build."
                return@setOnClickListener
            }
            receiptText.text = "Running isolated on-device..."
            executor.execute {
                val approved = transport.pocketApproveRun(
                    inspection.workspaceId,
                    true,
                    inspection.dependencyDownloadApproved,
                )
                if (!approved.ok) {
                    runOnUiThread {
                        receiptText.text = "Blocked: ${approved.reason.ifBlank { approved.blockReason }}"
                    }
                    return@execute
                }
                val reply = transport.pocketRun(
                    inspection.workspaceId,
                    "[\"python3\", \"--version\"]",
                )
                val runState = PocketRunUiState(
                    workspaceId = reply.workspaceId.ifBlank { inspection.workspaceId },
                    status = reply.status.ifBlank { reply.reason },
                    exitCode = reply.exitCode,
                    stdoutLog = reply.stdoutLog,
                    stderrLog = reply.stderrLog,
                    durationSeconds = reply.durationSeconds,
                    killedBySwitch = reply.killedBySwitch,
                    timedOut = reply.timedOut,
                )
                runOnUiThread {
                    controller.onRunResult(runState)
                    receiptText.text =
                        "Status: ${runState.status} | exit=${runState.exitCode} | ${runState.durationSeconds}s\n${runState.stdoutLog}\n${runState.stderrLog}"
                }
            }
        }

        stopBtn.setOnClickListener {
            val wid = controller.activeInspection?.workspaceId ?: return@setOnClickListener
            val hook = onStopRequested
            if (hook != null) {
                hook(wid)
            } else {
                executor.execute { pocketTransport()?.pocketStop() }
            }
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

    override fun onDestroy() {
        executor.shutdownNow()
        super.onDestroy()
    }

    private fun parseStringArray(json: String): List<String> {
        if (json.isBlank()) return emptyList()
        return try {
            val arr = JSONArray(json)
            List(arr.length()) { arr.optString(it) }
        } catch (t: Throwable) {
            emptyList()
        }
    }

    private fun parseFindings(json: String): List<SecurityFindingUi> {
        if (json.isBlank()) return emptyList()
        return try {
            val arr = JSONArray(json)
            val out = mutableListOf<SecurityFindingUi>()
            for (i in 0 until arr.length()) {
                val o: JSONObject = arr.optJSONObject(i) ?: continue
                out.add(
                    SecurityFindingUi(
                        code = o.optString("code"),
                        severity = o.optString("severity"),
                        file = o.optString("file"),
                        detail = o.optString("detail"),
                    )
                )
            }
            out
        } catch (t: Throwable) {
            emptyList()
        }
    }

    private fun id(name: String): Int = resources.getIdentifier(name, "id", packageName)
}
