// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream app/src/main/java/com/wangzan101/mika/cap/phone/a11y/ClipboardInput.kt: package renamed; upstream ShellService shell-uid clipboard set/restore + raw-node ACTION_PASTE dropped (no shell helper in Jumi by design) - paste path fails closed, seated JumiScreenPort ACTION_SET_TEXT typing is the supported input path; this header added.

package dev.jumi.voice.phonecontrol.mika


/**
 * Clipboard-paste input seam. Upstream ClipboardInput selected-all + pasted
 * through a shell-uid helper (ShellService clip set/save/restore) for
 * contenteditable fields that ignore SET_TEXT. Jumi has no shell helper by
 * design, so this path fails closed: callers must use the seated
 * JumiScreenPort.typeText (ACTION_SET_TEXT) path instead and report
 * [PASTE_UNAVAILABLE] rather than silently changing text.
 */
internal object ClipboardInput {
    const val PASTE_UNAVAILABLE = "paste_unavailable_no_shell_clipboard"

    /** Returns [PASTE_UNAVAILABLE]; never modifies any field's text. */
    fun pasteText(text: String): String = PASTE_UNAVAILABLE
}
