// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream app/src/main/java/com/wangzan101/mika/cap/phone/a11y/ShareChoice.kt: package renamed; upstream AppAccessStore replaced by local ShareAccessStore interface (store impl not seated); this header added.

package dev.jumi.voice.phonecontrol.mika


/** Minimal blocked-app store seam used by [applyShareChoice]. */
internal interface ShareAccessStore {
    fun setShareAllowed(pkg: String, allowed: Boolean)
    fun setBlocked(pkg: String, blocked: Boolean)
}

/**
 * What the three choices on the share overlay mean for a blocked app:
 * 1 = allow screen-share only (still no automatic reads/ops), 2 = allow this
 * app (restore normal access), 0/other = cancel. Returns whether to continue
 * this share; cancelling leaves permissions untouched.
 */
internal fun applyShareChoice(choice: Int, pkg: String, store: ShareAccessStore): Boolean = when (choice) {
    1 -> { store.setShareAllowed(pkg, true); true }
    2 -> { store.setBlocked(pkg, false); true }
    else -> false
}
