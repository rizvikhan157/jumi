// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/screen/uistate/DwellStop.kt: package renamed, Mika imports dropped; dwellStopped returns local DwellStopResult instead of upstream ToolExecution/fail (ToolDispatcher layer not seated); this header added.

package dev.jumi.voice.phonecontrol.mika


import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

/** Per-task page/screen budget for this site/app reached: stop paging/screen-switching. */
const val PAGE_LIMIT = "page_limit"

/** The pause before an action stopped the action; caller reports [code] via [dwellStopped]. */
internal sealed class DwellStop(message: String) : Exception(message) {
    abstract val code: String
    open val detail: String? get() = null
}

/** This task's per-site/per-app page or screen budget is exhausted; answer or ask the user first. */
internal class PageLimitReached(val site: String, val pages: Int, val cap: Int, val scope: Scope) :
    DwellStop("Mika reached its per-task ${scope.label} budget for $site ($pages/$cap).") {
    enum class Scope(val wireName: String, val label: String) {
        APP_SCREENS("app_screens", "app screen"),
        WEB_PAGES("web_pages", "web page"),
    }

    override val code get() = PAGE_LIMIT
    override val detail get() = message
}

/** The user spoke during the pause: skip this action and read the new message first. */
internal class DwellInterrupted : DwellStop("The pause before this action was cut short by a new message from the user.") {
    override val code get() = SKIPPED_FOR_NEW_MESSAGE
}

/** Tool-result-shaped outcome of a stopped dwell (Jumi-local replacement for ToolExecution). */
internal data class DwellStopResult(val code: String, val message: String, val budget: JsonObject? = null)

/** Why the action stopped and what to do next; page-limit hits carry the navigation budget. */
internal fun dwellStopped(e: DwellStop): DwellStopResult {
    val message = listOfNotNull(e.code, e.detail).joinToString(" ")
    if (e !is PageLimitReached) return DwellStopResult(e.code, message)
    val budget = buildJsonObject {
        put("scope", e.scope.wireName)
        put("target", e.site)
        put("used", e.pages)
        put("limit", e.cap)
    }
    return DwellStopResult(e.code, message, budget)
}
