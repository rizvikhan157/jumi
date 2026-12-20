// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream app/src/main/java/com/wangzan101/mika/cap/phone/a11y/SplashScan.kt: package renamed; raw window findAccessibilityNodeInfos* search replaced by seated snapshot element scan with same trigger texts/ids and skip-node shape; normalization via seated normalize(); this header added.

package dev.jumi.voice.phonecontrol.mika


/**
 * Splash-ad skip lookup over the seated [ScreenPort] snapshot. Trigger texts
 * and button ids are upstream's; known ids for the foreground package (from
 * [SplashMemory]) are checked first. Clicks go through port.tapRef, so every
 * tap stays behind the Jumi permission gate.
 */
internal class SplashScan(
    private val port: ScreenPort,
    private val memory: SplashMemory = SplashMemory.None,
) {
    private var foundRefs: Map<Int, String> = emptyMap()
    private var lastSnapshotId: String = ""

    suspend fun scan(thorough: Boolean, ids: List<String> = emptyList()): SkipScan? {
        val snap = port.snapshot()
        if (!snap.hasWindow || snap.captureError != null) return null
        val w = snap.width
        val h = snap.height
        if (w <= 0 || h <= 0) return null
        val knownIds = ids.ifEmpty { memory.ids(snap.packageName ?: "") }
        fun isKnownId(el: UiElement): Boolean {
            val rid = el.resourceId ?: return false
            return knownIds.any { rid == it || rid.endsWith("/$it") }
        }
        fun isTextHit(el: UiElement): Boolean {
            val name = el.name.trim()
            if (TEXTS.any { name.equals(it, ignoreCase = true) }) return true
            return thorough && MORE_TEXTS.any { name.equals(it, ignoreCase = true) }
        }
        fun isIdHit(el: UiElement): Boolean {
            val rid = el.resourceId ?: return false
            return IDS.any { rid.contains(it) }
        }
        val known = snap.elements.filter { it.isVisibleHit() && isKnownId(it) }
        val hits = if (known.isNotEmpty()) known else snap.elements.filter {
            it.isVisibleHit() && (isTextHit(it) || isIdHit(it))
        }
        val nodes = hits.mapIndexed { i, el ->
            SkipNode(
                key = i,
                text = el.name,
                id = el.resourceId,
                bounds = listOf(
                    normalize(el.bounds.getOrElse(0) { el.centerX }, w),
                    normalize(el.bounds.getOrElse(1) { el.centerY }, h),
                    normalize(el.bounds.getOrElse(2) { el.centerX }, w),
                    normalize(el.bounds.getOrElse(3) { el.centerY }, h),
                ),
                centerX = el.centerX,
                centerY = el.centerY,
            )
        }
        foundRefs = hits.mapIndexed { i, el -> i to el.ref }.toMap()
        lastSnapshotId = snap.snapshotId
        return SkipScan(snap.packageName, nodes, w, h)
    }

    suspend fun click(key: Int): Boolean {
        val ref = foundRefs[key] ?: return false
        return port.tapRef(ref, lastSnapshotId) is ActionResult.Ok
    }

    /** Count of visible clickable-or-text elements, stopping at [cap]. */
    suspend fun content(cap: Int): Int? {
        val snap = port.snapshot()
        if (!snap.hasWindow) return null
        var n = 0
        for (el in snap.elements) {
            if (n >= cap) break
            if (el.isVisibleHit() && (el.clickable || el.name.isNotBlank())) n++
        }
        return n
    }

    private fun UiElement.isVisibleHit(): Boolean = meaningful || clickable

    companion object {
        /** Common skip labels first; extra labels only on thorough scans. */
        val TEXTS = listOf("\u8df3\u8fc7", "skip")
        val MORE_TEXTS = listOf("\u8df3\u9077", "\u5173\u95ed8\u5e7f\u544a")
        /** Common splash SDK / app skip-button resource suffixes. */
        val IDS = listOf("tt_splash_skip_btn", "skip", "skip_view", "skip_btn", "btn_skip", "tv_skip", "splash_skip", "ksad_splash_skip_view")
        const val MAX_VISIT = 300
    }
}
