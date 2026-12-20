// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section).
// Jumi change vs upstream app/src/main/java/com/wangzan101/mika/cap/phone/a11y/ContextEditMenu.kt: package renamed to dev.jumi.voice.phonecontrol.mika, internal Mika imports dropped (now same package), this header added. Logic untouched.

package dev.jumi.voice.phonecontrol.mika

/** Recognize the platform's Paste command without relying on any app's text. */
internal class ContextEditMenu(private val pasteLabel: String) {
    fun isPaste(resourceId: String?, role: String?, label: String?): Boolean =
        resourceId == "android:id/paste" || role == "Button" && label == pasteLabel

    /** Other new controls can indicate a selection or an unrelated menu. */
    fun <T> freshPaste(before: Set<T>, nearby: List<T>, isPaste: (T) -> Boolean, containers: Set<T> = emptySet()): T? {
        val commands = nearby.filterNot { it in containers }
        val candidate = commands.filterNot { it in before }.singleOrNull() ?: return null
        return candidate.takeIf(isPaste)?.takeIf { commands.count(isPaste) == 1 }
    }
}
