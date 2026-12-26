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
 *
 * Parallel hidden screens (2026-12-26): binder round trips are no longer
 * serialized behind one bridge-wide monitor. Only the ownership bookkeeping
 * (which display ids this bridge owns, and create slots) is locked, and each
 * display id carries its own turnstile. Two agents' tap/key/launch calls on
 * different displays therefore reach the helper at the same time; calls for
 * the same display stay ordered.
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

    private val ownershipLock = Any()
    private val activeDisplayIds = linkedSetOf<Int>()
    private val displayLocks = HashMap<Int, Any>()
    private var pendingCreates = 0
    private var epoch = 0

    private fun displayLock(displayId: Int): Any = synchronized(ownershipLock) {
        displayLocks.getOrPut(displayId) { Any() }
    }

    private fun applyCheckFailure(reason: String, missing: List<JumiRequiredAccess>): Pair<Boolean, String> {
        _state.value = if (reason == "permissions_revoked") {
            HelperBridgeState.Revoked
        } else {
            HelperBridgeState.NeedsAccess(missing, reason)
        }
        return false to reason
    }

    fun attach(
        helper: JumiShellHelperTransport,
        pairedConfirmed: Boolean = false,
    ): Pair<Boolean, String> {
        val base = accessStateProvider()
        val effective = if (pairedConfirmed) base.copy(wirelessDebuggingPaired = true) else base
        val check = JumiAccessOnboardingGate.checkHiddenScreenReady(effective)
        if (!check.ready) return applyCheckFailure(check.reason, check.missing)
        if (!helper.isConnected()) {
            _state.value = HelperBridgeState.Disconnected
            return false to "shell_helper_not_connected"
        }
        synchronized(ownershipLock) { transport = helper }
        _state.value = HelperBridgeState.Ready
        return true to "shell_helper_connected"
    }

    private fun requireReady(
        actionLabel: String? = null,
        isPasswordField: Boolean = false,
    ): Pair<JumiShellHelperTransport?, String> {
        val check = JumiAccessOnboardingGate.checkHiddenScreenReady(accessStateProvider())
        if (!check.ready) {
            val failure = applyCheckFailure(check.reason, check.missing)
            return null to failure.second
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

    override fun createDisplay(surface: Surface, width: Int, height: Int, dpi: Int): Pair<Int, String> {
        val (t, reason) = requireReady()
        if (t == null) return -1 to reason
        val reservedEpoch = synchronized(ownershipLock) {
            if (activeDisplayIds.size + pendingCreates >= MAX_ACTIVE_DISPLAYS) {
                return -1 to "shell_display_limit_reached"
            }
            pendingCreates += 1
            epoch
        }
        val id = try {
            t.createDisplay(surface, width, height, dpi)
        } catch (e: Throwable) {
            synchronized(ownershipLock) { pendingCreates -= 1 }
            return -1 to "shell_display_create_failed"
        }
        val accepted = synchronized(ownershipLock) {
            pendingCreates -= 1
            if (reservedEpoch != epoch) {
                false
            } else if (id >= 0 && id !in activeDisplayIds && activeDisplayIds.size < MAX_ACTIVE_DISPLAYS) {
                activeDisplayIds.add(id)
                true
            } else {
                false
            }
        }
        if (id < 0) return -1 to "shell_display_create_failed"
        if (!accepted) {
            runCatching { t.releaseDisplay(id) }
            return -1 to "shell_display_limit_reached"
        }
        return id to "shell_display_created"
    }

    override fun resizeDisplay(
        displayId: Int,
        surface: Surface,
        width: Int,
        height: Int,
        dpi: Int,
    ): Pair<Boolean, String> {
        val (t, reason) = requireReady()
        if (t == null) return false to reason
        if (!ownsDisplay(displayId)) return false to "shell_display_not_owned"
        if (width !in 1..4096 || height !in 1..4096 || dpi !in 72..1000 || !surface.isValid) {
            return false to "invalid_display_dimensions_or_surface"
        }
        val resized = synchronized(displayLock(displayId)) {
            t.resizeDisplay(displayId, surface, width, height, dpi)
        }
        return if (resized) true to "ok" else false to "shell_display_resize_failed"
    }

    fun ownsDisplay(displayId: Int): Boolean =
        synchronized(ownershipLock) { displayId in activeDisplayIds }

    fun injectTap(
        displayId: Int,
        x: Int,
        y: Int,
        actionLabel: String? = null,
        isPasswordField: Boolean = false,
    ): Pair<Boolean, String> {
        val (t, reason) = requireReady(actionLabel = actionLabel, isPasswordField = isPasswordField)
        if (t == null) return false to reason
        if (!ownsDisplay(displayId)) return false to "shell_display_not_owned"
        val ok = synchronized(displayLock(displayId)) { t.injectTap(displayId, x, y) }
        return if (ok) true to "ok" else false to "shell_inject_tap_failed"
    }

    fun injectKey(
        displayId: Int,
        keyCode: Int,
        actionLabel: String? = null,
        isPasswordField: Boolean = false,
    ): Pair<Boolean, String> {
        val (t, reason) = requireReady(actionLabel = actionLabel, isPasswordField = isPasswordField)
        if (t == null) return false to reason
        if (!ownsDisplay(displayId)) return false to "shell_display_not_owned"
        val ok = synchronized(displayLock(displayId)) { t.injectKey(displayId, keyCode) }
        return if (ok) true to "ok" else false to "shell_inject_key_failed"
    }

    override fun launchOnDisplay(packageName: String, displayId: Int): Pair<Boolean, String> {
        if (packageName.isBlank()) return false to "missing_package"
        val (t, reason) = requireReady()
        if (t == null) return false to reason
        if (!ownsDisplay(displayId)) return false to "shell_display_not_owned"
        val ok = synchronized(displayLock(displayId)) { t.launchOnDisplay(packageName, displayId) }
        return if (ok) true to "launch_dispatched" else false to "shell_launch_failed"
    }

    override fun releaseDisplay(displayId: Int) {
        val t = synchronized(ownershipLock) {
            activeDisplayIds.remove(displayId)
            transport
        }
        synchronized(displayLock(displayId)) { runCatching { t?.releaseDisplay(displayId) } }
    }

    fun revokeAll() {
        val (t, owned) = synchronized(ownershipLock) {
            val active = activeDisplayIds.toList()
            activeDisplayIds.clear()
            epoch += 1
            val current = transport
            transport = null
            current to active
        }
        _state.value = HelperBridgeState.Revoked
        owned.forEach { id ->
            synchronized(displayLock(id)) { runCatching { t?.releaseDisplay(id) } }
        }
        runCatching { t?.disconnect() }
    }

    companion object {
        const val MAX_ACTIVE_DISPLAYS = 4
    }
}
