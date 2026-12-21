package dev.jumi.voice.phonecontrol

import android.content.Intent
import android.provider.Settings

/**
 * Founder-directed first-launch access gate for Jumi hidden-screen mode.
 *
 * When a user opens Jumi and wants Mika-like hidden-screen phone control
 * (backed by the opt-in, no-root, no-Shizuku Wireless Debugging shell-uid
 * helper), Jumi must request all required accesses up front and fail closed
 * until the user explicitly grants them.
 *
 * Safety invariants preserved:
 * - Default-deny: every flag defaults to false.
 * - Revoke-all immediately blocks all phone control & hidden-screen ops.
 * - Password blocking and stop-before-pay remain mandatory inside every mode.
 */
data class JumiRequiredAccessState(
    val accessibilityEnabled: Boolean = false,
    val overlayPermissionGranted: Boolean = false,
    val mediaProjectionSessionConsent: Boolean = false,
    val wirelessDebuggingPaired: Boolean = false,
    val revoked: Boolean = false,
) {
    fun revokeAll(): JumiRequiredAccessState = JumiRequiredAccessState(revoked = true)
}

enum class JumiRequiredAccess(val key: String) {
    ACCESSIBILITY("accessibility_service"),
    OVERLAY("overlay_preview"),
    CAPTURE_CONSENT("media_projection_consent"),
    WIRELESS_DEBUGGING_PAIRING("wireless_debugging_pairing"),
}

data class JumiAccessCheckResult(
    val ready: Boolean,
    val missing: List<JumiRequiredAccess>,
    val reason: String,
)

object JumiAccessOnboardingGate {

    fun checkHiddenScreenReady(state: JumiRequiredAccessState): JumiAccessCheckResult {
        if (state.revoked) {
            return JumiAccessCheckResult(
                ready = false,
                missing = JumiRequiredAccess.entries,
                reason = "permissions_revoked",
            )
        }
        val missing = mutableListOf<JumiRequiredAccess>()
        if (!state.accessibilityEnabled) missing += JumiRequiredAccess.ACCESSIBILITY
        if (!state.overlayPermissionGranted) missing += JumiRequiredAccess.OVERLAY
        if (!state.mediaProjectionSessionConsent) missing += JumiRequiredAccess.CAPTURE_CONSENT
        if (!state.wirelessDebuggingPaired) missing += JumiRequiredAccess.WIRELESS_DEBUGGING_PAIRING

        return if (missing.isEmpty()) {
            JumiAccessCheckResult(ready = true, missing = emptyList(), reason = "allowed")
        } else {
            JumiAccessCheckResult(
                ready = false,
                missing = missing,
                reason = "missing_required_access:${missing.joinToString(",") { it.key }}",
            )
        }
    }

    fun settingsIntentFor(access: JumiRequiredAccess): Intent? = when (access) {
        JumiRequiredAccess.ACCESSIBILITY ->
            Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        JumiRequiredAccess.OVERLAY ->
            Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        JumiRequiredAccess.WIRELESS_DEBUGGING_PAIRING ->
            Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        // MediaProjection consent is requested via the system dialog at runtime, not Settings.
        JumiRequiredAccess.CAPTURE_CONSENT -> null
    }
}
