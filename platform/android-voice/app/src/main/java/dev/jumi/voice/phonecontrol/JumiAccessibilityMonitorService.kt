package dev.jumi.voice.phonecontrol

import android.accessibilityservice.AccessibilityService
import android.os.Bundle
import android.view.Display
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import dev.jumi.voice.JumiCoreBridge
import dev.jumi.voice.JumiRuntime
import dev.jumi.voice.phonecontrol.mika.FrameFreshness
import dev.jumi.voice.phonecontrol.mika.ancestors
import dev.jumi.voice.phonecontrol.mika.selfAndAncestors
import java.util.concurrent.Executors

/**
 * Disabled-by-default AccessibilityService skeleton for Jumi Deep Phone Control.
 *
 * Security invariants:
 * - User must explicitly enable once in Android Settings -> Accessibility.
 * - Never collects or logs password fields (isPassword == true).
 * - Foreground context stays on-device only (app-private storage; no upload).
 * - Tap / text input actions are gated by PhoneControlPermissions + typed plan + verify.
 */
class JumiAccessibilityMonitorService : AccessibilityService() {

    companion object {
        @Volatile
        var instance: JumiAccessibilityMonitorService? = null
            private set
    }

    fun currentGatePermissions(): PhoneControlPermissions = currentPermissions

    fun updateGatePermissions(next: PhoneControlPermissions) {
        currentPermissions = next
    }


    @Volatile
    private var currentPermissions: PhoneControlPermissions = PhoneControlPermissions()

    // Mika FrameFreshness bookkeeping: monotonic stamp of the newest accessibility
    // frame seen, and of the newest frame already dispatched to Python.
    @Volatile private var lastFrameAtNanos: Long = 0L
    @Volatile private var lastDispatchedFrameAtNanos: Long = 0L

    override fun onServiceConnected() {
        super.onServiceConnected()
        // Service becomes enabled only after explicit user action in Android Settings.
        instance = this
        currentPermissions = currentPermissions.copy(accessibilityEnabled = true, revoked = false)
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        if (event == null || currentPermissions.revoked || !currentPermissions.accessibilityEnabled) {
            return
        }
        // Hidden agent-display events must not overwrite the user's foreground context.
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.R &&
            event.displayId != Display.DEFAULT_DISPLAY
        ) return
        val pkg = event.packageName?.toString() ?: return
        if (event.isPassword) {
            // Hard rule: never capture text or context from password screens.
            return
        }
        lastFrameAtNanos = System.nanoTime()
        // Pattern hook: dispatch redacted package-only event to local app-private ScreenContextStore.
        onRedactedForegroundEvent(packageName = pkg, isPasswordScreen = false)
    }

    override fun onInterrupt() {
        // No-op; fail closed.
    }

    fun revokeImmediately() {
        currentPermissions = currentPermissions.revokeAll()
    }

    fun performGatedTextInput(
        node: AccessibilityNodeInfo,
        text: String,
        planApproved: Boolean,
        postconditionVerify: (AccessibilityNodeInfo) -> Boolean,
    ): Pair<Boolean, String> {
        // Mika A11yNodes: a password ancestor blocks the whole subtree, not just the leaf.
        val passwordGuarded = node.isPassword || node.ancestors(8).any { it.isPassword }
        val (ok, reason) = JumiPhoneControlPolicy.canPerformAccessibilityAction(
            permissions = currentPermissions,
            isPasswordNode = passwordGuarded,
            planApproved = planApproved,
            actionLabel = node.text?.toString() ?: node.contentDescription?.toString(),
        )
        if (!ok) return false to reason

        val args = Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
        }
        val executed = node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
        if (!executed) return false to "action_set_text_failed"

        val verified = postconditionVerify(node)
        return if (verified) true to "verified_ok" else false to "postcondition_failed"
    }

    fun performGatedClick(
        node: AccessibilityNodeInfo,
        planApproved: Boolean,
        postconditionVerify: () -> Boolean,
    ): Pair<Boolean, String> {
        // Mika A11yNodes: password-safe ancestor walk + clickable-ancestor resolution.
        val passwordGuarded = node.isPassword || node.ancestors(8).any { it.isPassword }
        val clickTarget = node.selfAndAncestors(8).firstOrNull { it.isClickable } ?: node
        val (ok, reason) = JumiPhoneControlPolicy.canPerformAccessibilityAction(
            permissions = currentPermissions,
            isPasswordNode = passwordGuarded,
            planApproved = planApproved,
            actionLabel = clickTarget.text?.toString() ?: clickTarget.contentDescription?.toString(),
        )
        if (!ok) return false to reason

        val executed = clickTarget.performAction(AccessibilityNodeInfo.ACTION_CLICK)
        if (!executed) return false to "action_click_failed"

        val verified = postconditionVerify()
        return if (verified) true to "verified_ok" else false to "postcondition_failed"
    }

    private val eventExecutor = Executors.newSingleThreadExecutor()

    override fun onUnbind(intent: android.content.Intent?): Boolean {
        if (instance === this) instance = null
        eventExecutor.shutdownNow()
        return super.onUnbind(intent)
    }

    private fun onRedactedForegroundEvent(packageName: String, isPasswordScreen: Boolean) {
        // Package name only (never window text, never password screens):
        // Python records the on-device context snapshot and evaluates
        // distraction rules behind the gate + hash-chain audit.
        if (isPasswordScreen) return
        // Mika FrameFreshness.serve: never dispatch the same frame twice.
        if (FrameFreshness.serve(frameAt = { lastFrameAtNanos }, since = lastDispatchedFrameAtNanos) != FrameFreshness.Serve.Fresh) return
        lastDispatchedFrameAtNanos = lastFrameAtNanos
        eventExecutor.execute {
            val transport = JumiRuntime.install(applicationContext)
            (transport as? JumiCoreBridge.PhoneControlWireTransport)
                ?.phoneControlForeground(packageName, false)
        }
    }
}
