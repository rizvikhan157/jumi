// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/screen/uistate/tools/ScrollTools.kt: package renamed; ScreenTool/ToolContext/Args shell dropped (ToolDispatcher not seated) - direction/amount math and normalized swipe kept over seated ScreenPort; port-scroll default path preserved; this header added.

package dev.jumi.voice.phonecontrol.mika


import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Scroll/swipe helpers over the seated [ScreenPort] (Jumi-local tool-run layer). */
internal object ScrollTools {

    private fun toPx(v: Int, size: Int): Int = (v.coerceIn(0, 1000) * size / 1000f).roundToInt()

    private fun bound(v: Double): Int = max(50, min(949, v.roundToInt()))

    sealed interface ScrollOutcome {
        data class Moved(val direction: String) : ScrollOutcome
        data class Failed(val reason: String) : ScrollOutcome
    }

    /**
     * Scroll by [direction] (content direction: down = further down).
     * Default vertical port scroll (no coords, amount 3) delegates to
     * port.scroll; coordinate/horizontal/custom-amount scrolls use a
     * normalized swipe, finger moving opposite the content direction.
     */
    suspend fun scroll(
        port: ScreenPort,
        direction: String,
        amount: Int = 3,
        x: Int? = null,
        y: Int? = null,
        snapshot: ScreenSnapshot? = null,
    ): ActionResult {
        if (direction !in listOf("up", "down", "left", "right")) {
            return ActionResult.Failed("invalid_direction")
        }
        val amt = amount.coerceIn(1, 20)
        if ((x == null) != (y == null)) return ActionResult.Failed("give_both_x_and_y_or_neither")
        if (direction in listOf("up", "down") && x == null && amt == 3) {
            return port.scroll(null, null, direction == "down")
        }
        val snap = snapshot ?: port.snapshot()
        val cx = x ?: 500
        val cy = y ?: 500
        val dist = min(650, amt * 100)
        val dx = when (direction) { "left" -> dist; "right" -> -dist; else -> 0 }
        val dy = when (direction) { "up" -> dist; "down" -> -dist; else -> 0 }
        return swipeNormalized(
            port, snap,
            bound(cx - dx / 2.0), bound(cy - dy / 2.0),
            bound(cx + dx / 2.0), bound(cy + dy / 2.0),
        )
    }

    suspend fun swipe(
        port: ScreenPort,
        startX: Int, startY: Int, endX: Int, endY: Int,
        durationMs: Long = DEFAULT_SWIPE_MS,
        snapshot: ScreenSnapshot? = null,
    ): ActionResult {
        val snap = snapshot ?: port.snapshot()
        return swipeNormalized(port, snap, startX, startY, endX, endY, durationMs)
    }

    private suspend fun swipeNormalized(
        port: ScreenPort, snap: ScreenSnapshot,
        x1: Int, y1: Int, x2: Int, y2: Int,
        durationMs: Long = DEFAULT_SWIPE_MS,
    ): ActionResult = port.swipe(
        toPx(x1, snap.width), toPx(y1, snap.height),
        toPx(x2, snap.width), toPx(y2, snap.height),
        durationMs,
    )

    /**
     * Scroll [direction] until [predicate] holds on a fresh snapshot or
     * [maxScrolls] scrolls were made. Returns true when predicate held.
     */
    suspend fun scrollUntil(
        port: ScreenPort,
        direction: String,
        maxScrolls: Int,
        predicate: (ScreenSnapshot) -> Boolean,
    ): Boolean {
        repeat(maxScrolls.coerceIn(1, 30)) {
            val r = scroll(port, direction)
            if (r is ActionResult.Failed) return false
            if (predicate(port.snapshot())) return true
        }
        return predicate(port.snapshot())
    }
}
