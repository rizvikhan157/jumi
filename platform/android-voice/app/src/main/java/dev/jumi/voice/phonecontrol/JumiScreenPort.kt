package dev.jumi.voice.phonecontrol

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Bitmap
import android.graphics.Path
import android.graphics.Rect
import android.os.Build
import android.view.KeyEvent
import android.view.accessibility.AccessibilityNodeInfo
import dev.jumi.voice.phonecontrol.mika.ActionResult
import dev.jumi.voice.phonecontrol.mika.ScreenPort
import dev.jumi.voice.phonecontrol.mika.ScreenSnapshot
import dev.jumi.voice.phonecontrol.mika.UiTreeNode
import dev.jumi.voice.phonecontrol.mika.UiWindowTree
import dev.jumi.voice.phonecontrol.mika.ancestors
import dev.jumi.voice.phonecontrol.mika.selfAndAncestors
import java.io.ByteArrayOutputStream
import java.util.Collections
import java.util.concurrent.atomic.AtomicLong
import kotlin.coroutines.resume
import kotlinx.coroutines.delay
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Jumi-original ScreenPort implementation (2026-12-20 wiring): adapts the
 * seated Mika ScreenPort interface to Jumi's own AccessibilityService.
 *
 * Combined-architecture wiring point: the seated Mika engine/detector code
 * (PhoneAutomationEngine, IrreversibleDetector, pacing) consumes this port;
 * every mutating call first passes JumiPhoneControlPolicy (revoked ->
 * typed plan -> accessibility enabled -> password -> payment stop), using
 * the seated Mika ancestor helpers for the password guard. Default-deny:
 * when the service is not enabled by the user in Android Settings, or the
 * session has no typed plan, every action fails closed.
 *
 * A null targetDisplayId uses the user's default display. A session-bound
 * targetDisplayId reads only that display's accessibility windows and sends
 * gestures/screenshots to that display (Android 11+). Missing windows fail
 * closed. Arbitrary key injection still needs the confirmed shell helper.
 *
 * One port instance belongs to exactly one agent session. Its snapshot ids
 * carry the session tag and its node refs, last snapshot and counters are
 * instance-local, so parallel agents can never resolve each other's refs.
 */
class JumiScreenPort(
    private val service: JumiAccessibilityMonitorService,
    private val permissionsProvider: () -> PhoneControlPermissions,
    private val planApprovedProvider: () -> Boolean,
    private val targetDisplayId: Int? = null,
    sessionTag: String = "main",
) : ScreenPort {

    private val tag: String = sessionTag
        .filter { it.isLetterOrDigit() || it == '_' || it == '-' }
        .take(24)
        .ifEmpty { "main" }
    private val counter = AtomicLong(1)

    private fun nextSnapshotId(): String = "jumi-$tag-${counter.getAndIncrement()}"
    private val nodeByRef: MutableMap<String, AccessibilityNodeInfo> =
        Collections.synchronizedMap(LinkedHashMap())
    @Volatile private var lastSnapshot: ScreenSnapshot? = null

    private fun gate(label: String?, node: AccessibilityNodeInfo? = null): Pair<Boolean, String> {
        val passwordGuarded = node?.let { n ->
            n.isPassword || n.ancestors(8).any { it.isPassword }
        } ?: false
        return JumiPhoneControlPolicy.canPerformAccessibilityAction(
            permissions = permissionsProvider(),
            isPasswordNode = passwordGuarded,
            planApproved = planApprovedProvider(),
            actionLabel = label,
        )
    }

    private fun labelOf(node: AccessibilityNodeInfo): String? =
        node.text?.toString() ?: node.contentDescription?.toString()
            ?: node.hintText?.toString()

    override suspend fun checkAppAccess() {
        val (ok, reason) = gate(null)
        if (!ok && reason != "allowed") throw IllegalStateException(reason)
    }

    override suspend fun snapshot(): ScreenSnapshot {
        if (permissionsProvider().revoked) {
            nodeByRef.clear()
            lastSnapshot = null
            return ScreenSnapshot(
                snapshotId = nextSnapshotId(),
                packageName = null, elements = emptyList(), width = 0, height = 0,
                hasWindow = false, captureError = "permissions_revoked",
            )
        }
        val root = try {
            if (targetDisplayId == null) {
                service.rootInActiveWindow
            } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                val displayWindows = service.windowsOnAllDisplays.get(targetDisplayId)
                displayWindows?.firstOrNull { it.isActive }?.root
                    ?: displayWindows?.firstOrNull { it.isFocused }?.root
                    ?: displayWindows?.firstOrNull()?.root
            } else null
        } catch (t: Throwable) { null }
        if (root == null) {
            return ScreenSnapshot(
                snapshotId = nextSnapshotId(),
                packageName = null, elements = emptyList(), width = 0, height = 0,
                hasWindow = false, captureError = if (targetDisplayId == null) "no_active_window" else "no_accessibility_window_on_target_display",
            )
        }
        nodeByRef.clear()
        var budget = 800
        fun convert(node: AccessibilityNodeInfo, path: String, pwdAncestor: Boolean, depth: Int): UiTreeNode {
            val secret = pwdAncestor || node.isPassword
            val ref = "n$path"
            if (budget > 0) { budget--; nodeByRef[ref] = node }
            val bounds = Rect().also { node.getBoundsInScreen(it) }
            val children = mutableListOf<UiTreeNode>()
            if (depth < 40) {
                for (i in 0 until node.childCount) {
                    val child = node.getChild(i) ?: continue
                    children += convert(child, "$path.$i", secret, depth + 1)
                }
            }
            return UiTreeNode(
                role = node.className?.toString()?.substringAfterLast('.') ?: "node",
                bounds = listOf(bounds.left, bounds.top, bounds.right, bounds.bottom),
                ref = ref,
                text = if (secret) null else node.text?.toString(),
                description = if (secret) null else node.contentDescription?.toString(),
                hintText = if (secret) null else node.hintText?.toString(),
                resourceId = node.viewIdResourceName,
                clickable = node.isClickable, editable = node.isEditable,
                scrollable = node.isScrollable, checkable = node.isCheckable,
                checked = node.isChecked, selected = node.isSelected,
                enabled = node.isEnabled, focused = node.isFocused,
                secret = secret, longClickable = node.isLongClickable,
                children = children,
            )
        }
        val converted = convert(root, "0", false, 0)
        val bounds = Rect().also { root.getBoundsInScreen(it) }
        val displaySize = if (targetDisplayId != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            runCatching {
                val point = android.graphics.Point()
                targetDisplayId?.let { id ->
                    service.getSystemService(android.hardware.display.DisplayManager::class.java)
                        ?.getDisplay(id)?.getRealSize(point)
                }
                point
            }.getOrNull()
        } else null
        val snap = ScreenSnapshot(
            snapshotId = nextSnapshotId(),
            packageName = root.packageName?.toString(),
            elements = emptyList(),
            width = (displaySize?.x ?: (bounds.right - bounds.left)).coerceAtLeast(1),
            height = (displaySize?.y ?: (bounds.bottom - bounds.top)).coerceAtLeast(1),
            windows = listOf(
                UiWindowTree(
                    id = 0, type = "TYPE_ACCESSIBILITY", layer = 0, title = null,
                    packageName = root.packageName?.toString(), active = true,
                    focused = true, nodes = listOf(converted),
                ),
            ),
        )
        lastSnapshot = snap
        return snap
    }

    /**
     * Compact low-token snapshot (DroidPilot MIT pattern, reimplemented
     * Jumi-original): interactive/text nodes only, capped node count and
     * text length, secret/password nodes masked as [REDACTED]. No screenshot.
     */
    suspend fun compactSnapshot(maxNodes: Int = 80, maxTextLen: Int = 80): String {
        val nodeCap = maxNodes.coerceIn(1, 200)
        val textCap = maxTextLen.coerceIn(8, 200)
        val snap = snapshot()
        if (snap.captureError != null && snap.windows.isEmpty()) {
            return "ok=false;reason=${snap.captureError};nodes=0;pattern_source=jumi_original_droidpilot_pattern_only"
        }
        val lines = mutableListOf<String>()
        fun flagsOf(n: UiTreeNode): String = buildString {
            if (n.clickable) append('c')
            if (n.editable) append('e')
            if (n.scrollable) append('s')
            if (n.checkable) append('k')
            if (n.focused) append('f')
            if (n.secret) append('x')
        }
        fun walk(n: UiTreeNode, depth: Int) {
            if (lines.size >= nodeCap || depth > 40) return
            val rawText = when {
                n.secret -> "[REDACTED]"
                !n.text.isNullOrBlank() -> n.text.orEmpty()
                !n.description.isNullOrBlank() -> n.description.orEmpty()
                !n.hintText.isNullOrBlank() -> n.hintText.orEmpty()
                else -> ""
            }.trim()
            val interactive = n.clickable || n.editable || n.scrollable || n.checkable ||
                n.longClickable || n.focused || n.selected
            if (interactive || rawText.isNotBlank()) {
                val bounds = n.bounds.joinToString(",")
                lines += "${n.ref ?: "-"}|${n.role}|${flagsOf(n)}|$bounds|${rawText.take(textCap)}"
            }
            for (child in n.children) {
                walk(child, depth + 1)
                if (lines.size >= nodeCap) return
            }
        }
        for (window in snap.windows) {
            for (root in window.nodes) walk(root, 0)
        }
        return "ok=true;nodes=${lines.size};package=${snap.packageName ?: ""};" +
            "pattern_source=jumi_original_droidpilot_pattern_only\n" + lines.joinToString("\n")
    }

    override suspend fun screenshotPng(): ByteArray? {
        // API 30+ accessibility screenshot; on-device only, never uploaded.
        val (ok, _) = gate(null)
        if (!ok) return null
        if (Build.VERSION.SDK_INT < 30) return null
        return withTimeoutOrNull(3_000) {
            suspendCancellableCoroutine { cont ->
                val callback = object : AccessibilityService.TakeScreenshotCallback {
                    override fun onSuccess(result: AccessibilityService.ScreenshotResult) {
                        val bytes = try {
                            val bitmap = Bitmap.wrapHardwareBuffer(result.hardwareBuffer, result.colorSpace)
                                ?.copy(Bitmap.Config.ARGB_8888, true)
                            val out = ByteArrayOutputStream()
                            bitmap?.compress(Bitmap.CompressFormat.PNG, 100, out)
                            bitmap?.recycle()
                            out.toByteArray().takeIf { it.isNotEmpty() }
                        } catch (t: Throwable) { null }
                        result.hardwareBuffer.close()
                        if (cont.isActive) cont.resume(bytes)
                    }
                    override fun onFailure(errorCode: Int) {
                        if (cont.isActive) cont.resume(null)
                    }
                }
                try {
                    service.takeScreenshot(targetDisplayId ?: android.view.Display.DEFAULT_DISPLAY, service.mainExecutor, callback)
                } catch (t: Throwable) {
                    if (cont.isActive) cont.resume(null)
                }
            }
        }
    }

    private suspend fun dispatchStroke(path: Path, durationMs: Long): Boolean {
        val builder = GestureDescription.Builder()
        if (targetDisplayId != null) {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return false
            builder.setDisplayId(targetDisplayId)
        }
        val description = builder
            .addStroke(GestureDescription.StrokeDescription(path, 0L, durationMs.coerceIn(10L, 10_000L)))
            .build()
        return withTimeoutOrNull(3_000) {
            suspendCancellableCoroutine { cont ->
                val accepted = service.dispatchGesture(
                    description,
                    object : AccessibilityService.GestureResultCallback() {
                        override fun onCompleted(gestureDescription: GestureDescription?) {
                            if (cont.isActive) cont.resume(true)
                        }
                        override fun onCancelled(gestureDescription: GestureDescription?) {
                            if (cont.isActive) cont.resume(false)
                        }
                    },
                    null,
                )
                if (!accepted && cont.isActive) cont.resume(false)
            }
        } ?: false
    }

    private suspend fun tapAt(x: Float, y: Float): ActionResult {
        val path = Path().apply { moveTo(x, y); lineTo(x, y) }
        return if (dispatchStroke(path, 80L)) ActionResult.Ok(changed = null)
        else ActionResult.Failed("gesture_dispatch_failed_or_timeout")
    }

    private fun isStaleSnapshot(snapshotId: String?): Boolean {
        val last = lastSnapshot ?: return false
        return !snapshotId.isNullOrBlank() && snapshotId != last.snapshotId
    }

    override suspend fun tapRef(ref: String, snapshotId: String): ActionResult {
        if (isStaleSnapshot(snapshotId)) return ActionResult.Failed("stale_snapshot")
        val node = synchronized(nodeByRef) { nodeByRef[ref] }
            ?: return ActionResult.Failed("ref_not_found")
        val target = node.selfAndAncestors(8).firstOrNull { it.isClickable } ?: node
        val (ok, reason) = gate(labelOf(target), node)
        if (!ok) return ActionResult.Failed(reason)
        if (target.isClickable && target.isEnabled &&
            target.performAction(AccessibilityNodeInfo.ACTION_CLICK)
        ) return ActionResult.Ok()
        val bounds = Rect().also { target.getBoundsInScreen(it) }
        if (bounds.isEmpty) return ActionResult.Failed("action_click_failed")
        return tapAt(bounds.centerX().toFloat(), bounds.centerY().toFloat())
    }

    override suspend fun tapXY(x: Int, y: Int): ActionResult {
        val (ok, reason) = gate(null)
        if (!ok) return ActionResult.Failed(reason)
        return tapAt(x.toFloat(), y.toFloat())
    }

    override suspend fun typeText(ref: String?, snapshotId: String?, text: String): ActionResult {
        if (isStaleSnapshot(snapshotId)) return ActionResult.Failed("stale_snapshot")
        val node = (ref?.let { synchronized(nodeByRef) { nodeByRef[it] } })
            ?: synchronized(nodeByRef) { nodeByRef.values.firstOrNull { it.isEditable && it.isFocused } }
            ?: synchronized(nodeByRef) { nodeByRef.values.firstOrNull { it.isEditable } }
            ?: return ActionResult.Failed("no_editable_node")
        val (ok, reason) = gate(labelOf(node), node)
        if (!ok) return ActionResult.Failed(reason)
        val args = android.os.Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
        }
        if (!node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)) {
            return ActionResult.Failed("action_set_text_failed")
        }
        val back = node.text?.toString()
        val verification = when (back) {
            text -> dev.jumi.voice.phonecontrol.mika.Verification.MATCH
            null -> dev.jumi.voice.phonecontrol.mika.Verification.UNKNOWN
            else -> dev.jumi.voice.phonecontrol.mika.Verification.MISMATCH
        }
        return ActionResult.Ok(verification = verification)
    }

    override suspend fun clearText(ref: String?, snapshotId: String?): ActionResult =
        typeText(ref, snapshotId, "")

    override suspend fun scroll(ref: String?, snapshotId: String?, down: Boolean): ActionResult {
        if (isStaleSnapshot(snapshotId)) return ActionResult.Failed("stale_snapshot")
        val node = (ref?.let { synchronized(nodeByRef) { nodeByRef[it] } })
            ?: synchronized(nodeByRef) { nodeByRef.values.firstOrNull { it.isScrollable } }
            ?: return ActionResult.Failed("no_scrollable_node")
        val (ok, reason) = gate(labelOf(node), node)
        if (!ok) return ActionResult.Failed(reason)
        val action = if (down) AccessibilityNodeInfo.ACTION_SCROLL_FORWARD
        else AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD
        return if (node.performAction(action)) ActionResult.Ok()
        else ActionResult.Failed("scroll_action_failed")
    }

    override suspend fun swipe(x1: Int, y1: Int, x2: Int, y2: Int, durationMs: Long): ActionResult {
        val (ok, reason) = gate(null)
        if (!ok) return ActionResult.Failed(reason)
        val path = Path().apply { moveTo(x1.toFloat(), y1.toFloat()); lineTo(x2.toFloat(), y2.toFloat()) }
        return if (dispatchStroke(path, durationMs)) ActionResult.Ok()
        else ActionResult.Failed("gesture_dispatch_failed_or_timeout")
    }

    override suspend fun back(): ActionResult {
        val (ok, reason) = gate(null)
        if (!ok) return ActionResult.Failed(reason)
        return if (service.performGlobalAction(AccessibilityService.GLOBAL_ACTION_BACK)) {
            ActionResult.Ok()
        } else ActionResult.Failed("global_back_failed")
    }

    override suspend fun pressKey(keyCode: Int): ActionResult {
        return when (keyCode) {
        KeyEvent.KEYCODE_BACK -> back()
        KeyEvent.KEYCODE_ENTER -> {
            val focused = synchronized(nodeByRef) {
                nodeByRef.values.firstOrNull { it.isFocused && it.isClickable }
            } ?: return ActionResult.Failed("no_focused_clickable")
            tapRef(
                synchronized(nodeByRef) { nodeByRef.entries.firstOrNull { it.value === focused }?.key }
                    ?: return ActionResult.Failed("ref_not_found"),
                lastSnapshot?.snapshotId ?: "",
            )
        }
        // Arbitrary key injection into other apps needs Mika's shell-uid
        // helper (IMikaShell.injectKey); Jumi does not seat that helper.
            else -> ActionResult.Failed("press_key_requires_shell_helper")
        }
    }

    override suspend fun openApp(packageName: String, cold: Boolean): ActionResult {
        val (ok, reason) = gate(packageName)
        if (!ok) return ActionResult.Failed(reason)
        val intent = service.packageManager.getLaunchIntentForPackage(packageName)
            ?: return ActionResult.Failed("app_not_found_or_no_launcher")
        intent.addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK)
        return try {
            service.startActivity(intent)
            ActionResult.Ok()
        } catch (t: Throwable) {
            ActionResult.Failed("open_app_failed")
        }
    }

    override suspend fun waitStable(timeoutMs: Long): Boolean {
        val deadline = System.nanoTime() + timeoutMs.coerceIn(0L, 30_000L) * 1_000_000L
        var previous = snapshot().windows.toString()
        while (System.nanoTime() < deadline) {
            delay(150L)
            val current = snapshot().windows.toString()
            if (current == previous) return true
            previous = current
        }
        return false
    }

    override suspend fun listApps(): List<Pair<String, String>> {
        val pm = service.packageManager
        @Suppress("DEPRECATION")
        return pm.getInstalledApplications(android.content.pm.PackageManager.GET_META_DATA)
            .filter { pm.getLaunchIntentForPackage(it.packageName) != null }
            .map { it.packageName to pm.getApplicationLabel(it).toString() }
    }
}
