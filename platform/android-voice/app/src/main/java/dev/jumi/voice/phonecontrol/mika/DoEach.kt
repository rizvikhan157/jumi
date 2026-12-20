// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/cap/phone/DoEach.kt: package renamed; EachRunner/EachCursor cross-call cursor dropped (run layer not seated) - one-call loop kept: match items on fresh snapshot, run body per item via PhoneRunner with @item binding, scroll-reveal, on_error stop/skip, max_items cap; this header added.

package dev.jumi.voice.phonecontrol.mika


/** How to recognise one list item on the current screen (all given fields must match). */
internal data class DoEachItemSpec(
    val role: String? = null,
    val text: String? = null,
    val resourceId: String? = null,
)

internal enum class DoEachOnError { STOP, SKIP }
internal enum class DoEachReveal { SCROLL, NONE }

/** Compact outcome: N item rounds compressed into one summary. */
internal data class DoEachResult(
    val processed: Int,
    val failed: Int,
    val stoppedReason: String? = null,
)

/**
 * do_each over the seated [ScreenPort]: run the same body steps for each
 * matching list item, one item per round with a fresh snapshot between
 * rounds (bodies usually end back at the list). "@item" as a body step's
 * targetText binds to the current item. Unlike upstream there is no
 * persistent EachCursor across calls; already-done signatures are tracked
 * only within this one call.
 */
internal class DoEachRunner(private val port: ScreenPort) {
    private val runner = PhoneRunner(port)

    suspend fun run(
        item: DoEachItemSpec,
        body: List<PhoneRunCommand>,
        onError: DoEachOnError = DoEachOnError.STOP,
        reveal: DoEachReveal = DoEachReveal.SCROLL,
        maxItems: Int = 20,
    ): DoEachResult {
        require(item.role != null || item.text != null || item.resourceId != null) { "item needs role, text or resourceId" }
        require(body.size in 1..30) { "body needs 1-30 steps" }
        val cap = maxItems.coerceIn(1, 50)
        val doneSignatures = mutableSetOf<String>()
        var processed = 0
        var failed = 0
        var scrollsWithoutNew = 0
        while (processed + failed < cap) {
            val snap = port.snapshot()
            val matches = snap.elements.filter { matches(it, item) }
            val fresh = matches.firstOrNull { signature(it) !in doneSignatures }
            if (fresh == null) {
                if (reveal == DoEachReveal.SCROLL && scrollsWithoutNew < 2) {
                    val r = ScrollTools.scroll(port, "down")
                    if (r is ActionResult.Failed) break
                    scrollsWithoutNew++
                    continue
                }
                break
            }
            scrollsWithoutNew = 0
            doneSignatures += signature(fresh)
            val steps = runner.run(body, itemRef = fresh.ref, itemSnapshotId = snap.snapshotId)
            val failedStep = steps.firstOrNull { !it.ok }
            if (failedStep == null) {
                processed++
            } else {
                failed++
                if (onError == DoEachOnError.STOP) {
                    return DoEachResult(processed, failed, stoppedReason = failedStep.reason)
                }
            }
        }
        return DoEachResult(processed, failed)
    }

    private fun matches(el: UiElement, spec: DoEachItemSpec): Boolean =
        (spec.role == null || spec.role.equals(el.role, ignoreCase = true)) &&
            (spec.text == null || spec.text in el.name) &&
            (spec.resourceId == null || spec.resourceId in (el.resourceId ?: ""))

    private fun signature(el: UiElement): String =
        "${el.role}|${el.name}|${el.resourceId}|${el.centerX}|${el.centerY}"
}
