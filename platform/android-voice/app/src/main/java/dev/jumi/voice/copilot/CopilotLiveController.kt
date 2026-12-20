package dev.jumi.voice.copilot

/**
 * UI & Android background-API contract for Jumi Live View + Independent Workspace.
 *
 * Uses supported Android WorkManager / ForegroundService patterns only:
 * - No unrestricted Accessibility reliance
 * - No hidden screen recording
 * - No fake live preview (preview is UNAVAILABLE unless explicit consent && surface ready)
 * - Immediate stop on permission revoke
 */
enum class CopilotModeUi {
    BACKGROUND,
    INDEPENDENT_WORKSPACE,
    SHARED_SCREEN,
}

enum class PreviewStateUi {
    UNAVAILABLE,
    CONSENT_REQUIRED,
    VISIBLE_LIVE,
    STOPPED,
}

data class TimelineReceiptUi(
    val stepIndex: Int,
    val label: String,
    val status: String,
    val permissionDetail: String,
    val localExecution: Boolean,
    val receiptSummary: String,
    // Rendered only from real receipt payloads (Live Workspace renderer);
    // null/empty means no producer emitted that payload for this event.
    val agent: String? = null,
    val previewSummary: String = "",
    val previewText: String = "",
)

/**
 * Which Live Workspace controls are honestly available for a workspace.
 * Mirrors CopilotLiveManager guards exactly: a disabled control is
 * unavailable, never a dead button. Watch (refresh) is always available.
 */
data class LiveControlsUiState(
    val watch: Boolean = true,
    val pause: Boolean = false,
    val resume: Boolean = false,
    val stop: Boolean = false,
    val takeControl: Boolean = false,
    val continueInBackground: Boolean = false,
)

private val TERMINAL_WORKSPACE_STATUSES = setOf("completed", "cancelled", "stopped_revoked")

fun controlsFor(state: ActiveWorkspaceUiState): LiveControlsUiState {
    val terminal = state.status in TERMINAL_WORKSPACE_STATUSES
    val sharedBlocked =
        state.mode == CopilotModeUi.SHARED_SCREEN && !state.sharedScreenConsent
    return LiveControlsUiState(
        watch = true,
        pause = !terminal && state.status != "paused",
        resume = state.status in setOf("paused", "user_control", "failed") && !sharedBlocked,
        stop = !terminal,
        takeControl = !terminal && state.status != "user_control",
        continueInBackground = !terminal &&
            !(state.mode == CopilotModeUi.BACKGROUND && state.status == "running"),
    )
}

data class ActiveWorkspaceUiState(
    val workspaceId: String,
    val title: String,
    val mode: CopilotModeUi,
    val status: String,
    val controlOwner: String,
    val currentStep: String,
    val completedSteps: List<String>,
    val timeline: List<TimelineReceiptUi>,
    val previewState: PreviewStateUi,
    val allowPersonalMemory: Boolean,
    val sharedScreenConsent: Boolean = false,
    val dataLocation: String = "on_device_app_private",
    val fileAccessScope: String = "app_private",
    val networkAccess: String = "not_used_by_workspace_state",
) {
    val completedCount: Int get() = completedSteps.size
    val totalSteps: Int get() = timeline.size
}

class CopilotLiveController {
    private val workspaces = mutableListOf<ActiveWorkspaceUiState>()

    fun activeWorkspaces(): List<ActiveWorkspaceUiState> = workspaces.toList()

    fun resolvePreviewState(mode: CopilotModeUi, consentGranted: Boolean, surfaceReady: Boolean): PreviewStateUi =
        when {
            mode != CopilotModeUi.SHARED_SCREEN -> PreviewStateUi.UNAVAILABLE
            !consentGranted -> PreviewStateUi.CONSENT_REQUIRED
            surfaceReady -> PreviewStateUi.VISIBLE_LIVE
            else -> PreviewStateUi.UNAVAILABLE
        }

    fun replaceAll(states: List<ActiveWorkspaceUiState>) {
        workspaces.clear()
        workspaces.addAll(states)
    }

    fun upsert(state: ActiveWorkspaceUiState) {
        val idx = workspaces.indexOfFirst { it.workspaceId == state.workspaceId }
        if (idx >= 0) workspaces[idx] = state else workspaces.add(state)
    }

    fun pause(workspaceId: String) = update(workspaceId) {
        if (it.status in TERMINAL_WORKSPACE_STATUSES || it.status == "paused") it
        else it.copy(status = "paused")
    }

    fun resume(workspaceId: String) = update(workspaceId) {
        if (!controlsFor(it).resume) it else it.copy(status = "running", controlOwner = "jumi")
    }

    fun stop(workspaceId: String) = update(workspaceId) {
        // Idempotent mirror of Python: never rewrite a finished workspace.
        if (it.status in TERMINAL_WORKSPACE_STATUSES) it
        else it.copy(status = "cancelled", controlOwner = "user", previewState = PreviewStateUi.STOPPED)
    }

    fun takeControl(workspaceId: String) = update(workspaceId) {
        if (it.status in TERMINAL_WORKSPACE_STATUSES) it
        else it.copy(status = "user_control", controlOwner = "user")
    }

    fun continueInBackground(workspaceId: String) = update(workspaceId) {
        if (!controlsFor(it).continueInBackground) {
            it
        } else {
            it.copy(
                mode = CopilotModeUi.BACKGROUND,
                status = "running",
                controlOwner = "jumi",
                previewState = PreviewStateUi.UNAVAILABLE,
            )
        }
    }

    fun stopAllOnRevoke() {
        for (i in workspaces.indices) {
            workspaces[i] = workspaces[i].copy(
                status = "stopped_revoked",
                controlOwner = "user",
                previewState = PreviewStateUi.STOPPED,
            )
        }
    }

    private fun update(workspaceId: String, transform: (ActiveWorkspaceUiState) -> ActiveWorkspaceUiState) {
        val idx = workspaces.indexOfFirst { it.workspaceId == workspaceId }
        if (idx >= 0) workspaces[idx] = transform(workspaces[idx])
    }
}
