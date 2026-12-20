// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream app/src/main/java/com/wangzan101/mika/cap/phone/a11y/ScreenReader.kt: package renamed; upstream raw AccessibilityWindowInfo tree walk replaced by seated ScreenSnapshot/UiElement reads (JumiScreenPort already converts windows to elements); locator context = preceding named element; this header added.

package dev.jumi.voice.phonecontrol.mika


/** Snapshot-derived reading helpers over the seated ScreenSnapshot model. */
internal object ScreenReader {

    /** Meaningful elements only (named, clickable, editable or scrollable). */
    fun visible(snapshot: ScreenSnapshot): List<UiElement> =
        snapshot.elements.filter { it.meaningful }

    /** Numbered one-line-per-element view for logs/debug, e.g. "@e3 Button OK (540,1200)". */
    fun readLines(snapshot: ScreenSnapshot): List<String> =
        visible(snapshot).mapIndexed { i, el ->
            val states = if (el.states.isEmpty()) "" else " [${el.states.joinToString(",")}]"
            "@e${i + 1} ${el.role} ${el.name} (${el.centerX},${el.centerY})$states"
        }

    /** Relocation locator for the element at [index]; context is the previous named element. */
    fun locatorOf(elements: List<UiElement>, index: Int): ElementLocator? {
        val el = elements.getOrNull(index) ?: return null
        val context = elements.subList(0, index).lastOrNull { it.name.isNotBlank() }?.name
        return ElementLocator(
            role = el.role,
            name = el.name,
            resourceId = el.resourceId,
            centerX = el.centerX,
            centerY = el.centerY,
            context = context,
            hint = el.hint,
        )
    }

    /** Count of visible clickable-or-named elements, stopping at [cap]. */
    fun contentCount(snapshot: ScreenSnapshot, cap: Int): Int {
        var n = 0
        for (el in snapshot.elements) {
            if (n >= cap) break
            if (el.clickable || el.name.isNotBlank()) n++
        }
        return n
    }

    /** Stable-ish content hash over element role/name/spot (change detection). */
    fun hash(snapshot: ScreenSnapshot): Long {
        var h = java.lang.Long.parseUnsignedLong("cbf29ce484222325", 16)
        fun mix(v: Long) { h = (h xor v) * 0x100000001b3L }
        for (el in snapshot.elements) {
            for (c in el.role) mix(c.code.toLong())
            for (c in el.name) mix(c.code.toLong())
            mix(el.centerX.toLong()); mix(el.centerY.toLong())
        }
        return h
    }
}
