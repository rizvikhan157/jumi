package dev.jumi.voice.phonecontrol

import android.view.Surface
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Founder-approved opt-in Wireless Debugging shell-uid (2000) helper bridge.
 *
 * Unlike root/Shizuku solutions, this targets Android's built-in on-device
 * Wireless Debugging pairing flow (modeled after Mika's HelperProcess/HelperHub
 * seam). No root and no Shizuku are used.
 *
 * Mandatory invariants:
 * - Gated by [JumiAccessOnboardingGate.checkHiddenScreenReady]: refuses every
 *   operation until the user grants Accessibility, Overlay, Capture Consent,
 *   and Wireless Debugging pairing.
 * - Enforces [JumiPhoneControlPolicy.isPaymentActionLabel] stop-before-pay and
 *   blocks password fields even when a shell helper is attached.
 * - [revokeAll] immediately disconnects the helper and releases all displays.
 */
interface JumiShellHelperTransport {
    fun isConnected(): Boolean
    fun createDisplay(surface: Surface, width: Int, height: Int, dpi: Int): Int
    fun resizeDisplay(displayId: Int, surface: Surface, width: Int, height: Int, dpi: Int): Boolean
    fun releaseDisplay(displayId: Int)
    fun launchOnDisplay(packageName: String, displayId: Int): Boolean
    fun injectTap(displayId: Int, x: Int, y: Int): Boolean
    fun injectKey(displayId: Int, keyCode: Int): Boolean
    fun disconnect()
}

sealed interface HelperBridgeState {
    data object Disconnected : HelperBridgeState
    data class NeedsAccess(val missing: List<JumiRequiredAccess>, val reason: String) : HelperBridgeState
    data object Ready : HelperBridgeState
    data object Revoked : HelperBridgeState
}

class JumiShellHelperBridge(
    private val accessStateProvider: () -> JumiRequiredAccessState,
) : JumiShellDisplayTransport {
    @Volatile
    private var transport: JumiShellHelperTransport? = null

    private val _state = MutableStateFlow<HelperBridgeState>(HelperBridgeState.Disconnected)
    val state: StateFlow<HelperBridgeState> = _state.asStateFlow()

    private val activeDisplayIds = mutableSetOf<Int>()

    @Synchronized
    fun attach(
        helper: JumiShellHelperTransport,
        pairedConfirmed: Boolean = false,
    ): Pair<Boolean, String> {
        val base = accessStateProvider()
        val effective = if (pairedConfirmed) base.copy(wirelessDebuggingPaired = true) else base
        val check = JumiAccessOnboardingGate.checkHiddenScreenReady(effective)
        if (!check.ready) {
            _state.value = if (check.reason == "permissions_revoked") {
                HelperBridgeState.Revoked
            } else {
                HelperBridgeState.NeedsAccess(check.missing, check.reason)
            }
            return false to check.reason
        }
        if (!helper.isConnected()) {
            _state.value = HelperBridgeState.Disconnected
            return false to "shell_helper_not_connected"
        }
        transport = helper
        _state.value = HelperBridgeState.Ready
        return true to "shell_helper_connected"
    }

    private fun requireReady(
        actionLabel: String? = null,
        isPasswordField: Boolean = false,
    ): Pair<JumiShellHelperTransport?, String> {
        val check = JumiAccessOnboardingGate.checkHiddenScreenReady(accessStateProvider())
        if (!check.ready) {
            _state.value = if (check.reason == "permissions_revoked") {
                HelperBridgeState.Revoked
            } else {
                HelperBridgeState.NeedsAccess(check.missing, check.reason)
            }
            return null to check.reason
        }
        if (isPasswordField) return null to "password_field_blocked"
        if (JumiPhoneControlPolicy.isPaymentActionLabel(actionLabel)) {
            return null to "payment_action_needs_user_takeover"
        }
        val t = transport ?: return null to "shell_helper_not_attached"
        if (!t.isConnected()) {
            _state.value = HelperBridgeState.Disconnected
            return null to "shell_helper_disconnected"
        }
        _state.value = HelperBridgeState.Ready
        return t to "allowed"
    }

    @Synchronized
    override fun createDisplay(surface: Surface, width: Int, height: Int, dpi: Int): Pair<Int, String> {
        val (t, reason) = requireReady()
        if (t == null) return -1 to reason
        if (activeDisplayIds.size >= MAX_ACTIVE_DISPLAYS) return -1 to "shell_display_limit_reached"
        val id = t.createDisplay(surface, width, height, dpi)
        if (id >= 0) {
            activeDisplayIds.add(id)
            return id to "shell_display_created"
        }
        return -1 to "shell_display_create_failed"
    }

    @Synchronized
    override fun resizeDisplay(displayId: Int, surface: Surface, width: Int, height: Int, dpi: Int): Pair<Boolean, String> {
        val (t, reason) = requireReady()
        if (t == null) return false to reason
        if (displayId !in activeDisplayIds) return false to "shell_display_not_owned"
        if (width !in 1..4096 || height !in 1..4096 || dpi !in 72..1000 || !surface.isValid) {
            return false to "invalid_display_dimensions_or_surface"
        }
        return if (t.resizeDisplay(displayId, surface, width, height, dpi)) true to "ok"
        else false to "shell_display_resize_failed"
    }

    @Synchronized
    fun ownsDisplay(displayId: Int): Boolean = displayId in activeDisplayIds

    @Synchronized
    fun injectTap(
        displayId: Int,
        x: Int,
        y: Int,
        actionLabel: String? = null,
        isPasswordField: Boolean = false,
    ): Pair<Boolean, String> {
        val (t, reason) = requireReady(actionLabel = actionLabel, isPasswordField = isPasswordField)
        if (t == null) return false to reason
        if (displayId !in activeDisplayIds) return false to "shell_display_not_owned"
        return if (t.injectTap(displayId, x, y)) true to "ok"
        else false to "shell_inject_tap_failed"
    }

    @Synchronized
    fun injectKey(
        displayId: Int,
        keyCode: Int,
        actionLabel: String? = null,
        isPasswordField: Boolean = false,
    ): Pair<Boolean, String> {
        val (t, reason) = requireReady(actionLabel = actionLabel, isPasswordField = isPasswordField)
        if (t == null) return false to reason
        if (displayId !in activeDisplayIds) return false to "shell_display_not_owned"
        return if (t.injectKey(displayId, keyCode)) true to "ok"
        else false to "shell_inject_key_failed"
    }

    @Synchronized
    override fun launchOnDisplay(packageName: String, displayId: Int): Pair<Boolean, String> {
        if (packageName.isBlank()) return false to "missing_package"
        val (t, reason) = requireReady()
        if (t == null) return false to reason
        if (displayId !in activeDisplayIds) return false to "shell_display_not_owned"
        return if (t.launchOnDisplay(packageName, displayId)) true to "launch_dispatched"
        else false to "shell_launch_failed"
    }

    @Synchronized
    override fun releaseDisplay(displayId: Int) {
        activeDisplayIds.remove(displayId)
        runCatching { transport?.releaseDisplay(displayId) }
    }

    @Synchronized
    fun revokeAll() {
        val t = transport
        transport = null
        activeDisplayIds.toList().forEach { id ->
            runCatching { t?.releaseDisplay(id) }
        }
        activeDisplayIds.clear()
        runCatching { t?.disconnect() }
        _state.value = HelperBridgeState.Revoked
    }

    private companion object {
        const val MAX_ACTIVE_DISPLAYS = 3
    }
}
