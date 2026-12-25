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
        val searchInput = findViewById<EditText>(id("pocket_search_input"))
        val filePathInput = findViewById<EditText>(id("pocket_file_path_input"))
        val fileEditor = findViewById<EditText>(id("pocket_file_editor"))
        val diffText = findViewById<TextView>(id("pocket_diff_text"))
        val listFilesBtn = findViewById<Button>(id("pocket_list_files_button"))
        val searchBtn = findViewById<Button>(id("pocket_search_button"))
        val readFileBtn = findViewById<Button>(id("pocket_read_file_button"))
        val previewEditBtn = findViewById<Button>(id("pocket_preview_edit_button"))
        val applyEditBtn = findViewById<Button>(id("pocket_apply_edit_button"))
        var pendingEditSha = ""
        var pendingEditPath = ""
        var pendingEditText = ""

        runBtn.isEnabled = false
        depsBox.isEnabled = false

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

        listFilesBtn.setOnClickListener {
            val wid = controller.activeInspection?.workspaceId ?: return@setOnClickListener
            val transport = pocketTransport() ?: run {
                diffText.text = "Pocket Runtime transport unavailable."
                return@setOnClickListener
            }
            diffText.text = "Listing imported workspace files..."
            executor.execute {
                val reply = transport.pocketListFiles(wid)
                runOnUiThread {
                    diffText.text = if (reply.ok) parseStringArray(reply.filesJson).joinToString("\n")
                    else "Blocked: ${reply.reason}"
                }
            }
        }

        searchBtn.setOnClickListener {
            val wid = controller.activeInspection?.workspaceId ?: return@setOnClickListener
            val transport = pocketTransport() ?: run {
                diffText.text = "Pocket Runtime transport unavailable."
                return@setOnClickListener
            }
            val query = searchInput.text.toString()
            diffText.text = "Searching imported workspace..."
            executor.execute {
                val reply = transport.pocketSearchFiles(wid, query)
                runOnUiThread {
                    diffText.text = if (reply.ok) parseStringArray(reply.filesJson).joinToString("\n")
                    else "Blocked: ${reply.reason}"
                }
            }
        }

        readFileBtn.setOnClickListener {
            val wid = controller.activeInspection?.workspaceId ?: return@setOnClickListener
            val path = filePathInput.text.toString()
            val transport = pocketTransport() ?: run {
                diffText.text = "Pocket Runtime transport unavailable."
                return@setOnClickListener
            }
            executor.execute {
                val reply = transport.pocketReadFile(wid, path)
                runOnUiThread {
                    if (!reply.ok) {
                        diffText.text = "Blocked: ${reply.reason}"
                    } else {
                        fileEditor.setText(reply.fileContent)
                        pendingEditSha = reply.fileSha256
                        pendingEditPath = path
                        pendingEditText = reply.fileContent
                        diffText.text = "Opened $path (${reply.fileSha256.take(12)})."
                    }
                }
            }
        }

        previewEditBtn.setOnClickListener {
            val wid = controller.activeInspection?.workspaceId ?: return@setOnClickListener
            val path = filePathInput.text.toString()
            val replacement = fileEditor.text.toString()
            val transport = pocketTransport() ?: run {
                diffText.text = "Pocket Runtime transport unavailable."
                return@setOnClickListener
            }
            diffText.text = "Preparing a read-only diff preview..."
            executor.execute {
                val reply = transport.pocketPreviewEdit(wid, path, replacement)
                runOnUiThread {
                    if (!reply.ok) {
                        pendingEditSha = ""
                        diffText.text = "Blocked: ${reply.reason}"
                    } else {
                        pendingEditSha = reply.fileSha256
                        pendingEditPath = path
                        pendingEditText = replacement
                        diffText.text = reply.diffText.ifBlank { "No file changes in this diff." }
                    }
                }
            }
        }

        applyEditBtn.setOnClickListener {
            val inspection = controller.activeInspection ?: return@setOnClickListener
            val path = filePathInput.text.toString()
            val replacement = fileEditor.text.toString()
            if (pendingEditSha.isBlank() || path != pendingEditPath || replacement != pendingEditText) {
                diffText.text = "Preview the current file contents before applying."
                return@setOnClickListener
            }
            val transport = pocketTransport() ?: run {
                diffText.text = "Pocket Runtime transport unavailable."
                return@setOnClickListener
            }
            diffText.text = "Applying the explicitly approved diff..."
            executor.execute {
                val reply = transport.pocketApplyEdit(
                    inspection.workspaceId, path, replacement, pendingEditSha, true,
                )
                runOnUiThread {
                    pendingEditSha = ""
                    if (!reply.ok) {
                        diffText.text = "Blocked: ${reply.reason}"
                    } else {
                        approveBox.isChecked = false
                        controller.onUserApprovalChanged(false, false)
                        runBtn.isEnabled = false
                        diffText.text = "Edit applied (${reply.newSha256.take(12)}). Re-inspect before running."
                    }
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
            receiptText.text = "Checking whether this phone has a real isolated runner..."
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
                    "[]",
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
        appendLine("Import: GitHub source archive snapshot; Git history and branches are not included.")
        appendLine("Phone execution: blocked until a real kernel-isolated runner is available.")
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
