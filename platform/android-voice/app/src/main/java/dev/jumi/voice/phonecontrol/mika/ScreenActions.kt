// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream app/src/main/java/com/wangzan101/mika/cap/phone/a11y/ScreenActions.kt: package renamed; AndroidScreen back-reference host replaced by seated ScreenPort (JumiScreenPort main display); NO_APP_OPEN guard becomes displayAvailable provider (no virtual display in Jumi yet); this header added.

package dev.jumi.voice.phonecontrol.mika


import kotlinx.coroutines.delay

/** No app/display is open on this screen. */
const val NO_APP_OPEN = "no_app_open"

/**
 * Screen actions over the seated [ScreenPort]. Upstream ScreenActions drove
 * Mika's AndroidScreen (virtual display); here every action goes through
 * JumiScreenPort on the main display, behind JumiPhoneControlPolicy via the
 * port itself. [displayAvailable] replaces AndroidScreen.hasDisplay.
 */
internal class ScreenActions(
    private val port: ScreenPort,
    private val displayAvailable: () -> Boolean = { true },
) {
    internal suspend fun tapRef(ref: String, snapshotId: String): ActionResult {
        if (!displayAvailable()) return ActionResult.Failed(NO_APP_OPEN)
        return port.tapRef(ref, snapshotId)
    }

    internal suspend fun tapXY(x: Int, y: Int): ActionResult {
        if (!displayAvailable()) return ActionResult.Failed(NO_APP_OPEN)
        return port.tapXY(x, y)
    }

    internal suspend fun scroll(ref: String?, snapshotId: String?, down: Boolean): ActionResult {
        if (!displayAvailable()) return ActionResult.Failed(NO_APP_OPEN)
        return port.scroll(ref, snapshotId, down)
    }

    internal suspend fun swipe(x1: Int, y1: Int, x2: Int, y2: Int, durationMs: Long = DEFAULT_SWIPE_MS): ActionResult {
        if (!displayAvailable()) return ActionResult.Failed(NO_APP_OPEN)
        return port.swipe(x1, y1, x2, y2, durationMs)
    }

    internal suspend fun back(): ActionResult {
        if (!displayAvailable()) return ActionResult.Failed(NO_APP_OPEN)
        return port.back()
    }

    internal suspend fun openApp(packageName: String, cold: Boolean = false): ActionResult {
        if (!displayAvailable()) return ActionResult.Failed(NO_APP_OPEN)
        return port.openApp(packageName, cold)
    }

    /** Small idle scroll in the middle band (keeps splash/video surfaces moving). */
    internal suspend fun idleScroll(): Boolean {
        if (!displayAvailable()) return false
        val snap = port.snapshot()
        if (snap.width <= 0 || snap.height <= 0) return false
        val cx = snap.width / 2
        val from = (snap.height * 0.62).toInt()
        val to = (snap.height * 0.38).toInt()
        val r = port.swipe(cx, from, cx, to, 350L)
        delay(120L)
        return r is ActionResult.Ok
    }
}
