// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream app/src/main/java/com/wangzan101/mika/cap/phone/a11y/FieldResolver.kt: package renamed; AndroidScreen raw-node extensions rewired to seated ScreenSnapshot/UiElement (JumiScreenPort encapsulates AccessibilityNodeInfo, refs are its @e indices); FieldShape/relocate node-identity checks replaced by element-feature comparison; this header added.

package dev.jumi.voice.phonecontrol.mika


/** No input field holds focus. */
const val FIELD_NO_FOCUS = "no_focus"
/** The focused editor is not visible / not resolvable on this snapshot. */
const val FIELD_EDITOR_NOT_VISIBLE = "editor_not_visible"

/** Result of resolving an editable field on one snapshot. */
internal sealed class FieldResult {
    class Found(val element: UiElement) : FieldResult()
    class Missing(val reason: String) : FieldResult()
}

/** Resolve a snapshot ref ("@e12") to its element on THIS snapshot, or null. */
internal fun resolveRef(snapshot: ScreenSnapshot, ref: String): UiElement? {
    val index = ref.removePrefix("@e").toIntOrNull()?.minus(1) ?: return null
    return snapshot.elements.getOrNull(index)
}

/** True when [b] still looks like the same element as [a] (role/name/id and near spot). */
internal fun sameElement(a: UiElement, b: UiElement): Boolean {
    if (a.role != b.role) return false
    if (a.name.isNotBlank() && b.name.isNotBlank() && a.name != b.name) return false
    if (a.resourceId != null && b.resourceId != null && a.resourceId != b.resourceId) return false
    val dx = kotlin.math.abs(a.centerX - b.centerX)
    val dy = kotlin.math.abs(a.centerY - b.centerY)
    return dx <= 48 && dy <= 48
}

/** Editable element addressed by [ref], else the focused editable, else any editable. */
internal fun findEditable(snapshot: ScreenSnapshot, ref: String? = null): FieldResult {
    if (ref != null) {
        val el = resolveRef(snapshot, ref) ?: return FieldResult.Missing(FIELD_EDITOR_NOT_VISIBLE)
        if (el.editable) return FieldResult.Found(el)
        focusedEditable(snapshot)?.let { return FieldResult.Found(it) }
        return FieldResult.Missing(FIELD_NO_FOCUS)
    }
    focusedEditable(snapshot)?.let { return FieldResult.Found(it) }
    snapshot.elements.firstOrNull { it.editable }?.let { return FieldResult.Found(it) }
    return FieldResult.Missing(FIELD_NO_FOCUS)
}

/** The focused editable element, if any. */
internal fun focusedEditable(snapshot: ScreenSnapshot): UiElement? =
    snapshot.elements.firstOrNull { it.editable && it.focused }

/** Whether an element looks like a text-input entry (editable or a search field). */
internal fun looksLikeInputEntry(element: UiElement): Boolean =
    element.editable || element.searchField

internal fun somethingHoldsInputFocus(snapshot: ScreenSnapshot): Boolean =
    focusedEditable(snapshot) != null
