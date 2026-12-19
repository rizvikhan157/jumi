package dev.jumi.voice.pocketruntime

/**
 * UI state & caller contract for the Jumi Pocket Runtime repo-link entry screen.
 *
 * Flow:
 * 1. User pastes https:// repo link.
 * 2. Jumi inspects in isolated app-private workspace -> renders Compatibility + Security Risk card.
 * 3. Unsupported / unknown types fail closed with reason.
 * 4. Explicit user approval required before run; dependency download requires separate opt-in.
 * 5. Network denied by default; no access to Jumi personal memory, credentials, or phone files.
 */
data class SecurityFindingUi(
    val code: String,
    val severity: String,
    val file: String,
    val detail: String,
)

data class PocketInspectionUiState(
    val workspaceId: String,
    val sourceLabel: String,
    val category: String,
    val supportLevel: String,
    val detectedLanguages: List<String>,
    val detectedDependencies: List<String>,
    val compatibilityReason: String,
    val securityOverallSeverity: String,
    val securityFindings: List<SecurityFindingUi>,
    val runApproved: Boolean = false,
    val dependencyDownloadApproved: Boolean = false,
    val canRun: Boolean = false,
    val blockReason: String = "",
    val networkPolicy: String = "denied_by_default",
    val personalMemoryAccess: Boolean = false,
    val credentialsAccess: Boolean = false,
)

data class PocketRunUiState(
    val workspaceId: String,
    val status: String,
    val exitCode: Int?,
    val stdoutLog: String,
    val stderrLog: String,
    val durationSeconds: Double,
    val killedBySwitch: Boolean = false,
    val timedOut: Boolean = false,
)

class PocketRuntimeUiController {
    var activeInspection: PocketInspectionUiState? = null
        private set

    var lastRun: PocketRunUiState? = null
        private set

    fun validateHttpsRepoLink(raw: String): Pair<Boolean, String> {
        val trimmed = raw.trim()
        if (trimmed.isEmpty()) return false to "Repository link must not be empty."
        if (!trimmed.startsWith("https://")) return false to "Only https:// repository links are allowed."
        if (trimmed.contains("@") && trimmed.substringAfter("https://").substringBefore("/").contains(":")) {
            return false to "Embedded credentials in repository URLs are not allowed."
        }
        if (Regex("[\\s;&|`$<>]").containsMatchIn(trimmed)) {
            return false to "Repository link contains forbidden characters."
        }
        return true to trimmed
    }

    fun onInspectionLoaded(state: PocketInspectionUiState) {
        activeInspection = state
    }

    fun onUserApprovalChanged(approved: Boolean, allowDependencyDownload: Boolean) {
        val current = activeInspection ?: return
        val supported = current.supportLevel != "unsupported"
        activeInspection = current.copy(
            runApproved = approved && supported,
            dependencyDownloadApproved = allowDependencyDownload && approved && supported,
            canRun = approved && supported,
            blockReason = when {
                !supported -> current.compatibilityReason
                !approved -> "explicit_user_approval_required_before_run"
                else -> ""
            },
        )
    }

    fun onRunResult(result: PocketRunUiState) {
        lastRun = result
    }
}
