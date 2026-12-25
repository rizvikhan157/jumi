// Adapted from Mika (https://github.com/wangzan101/Mika, main snapshot), Apache-2.0.
// Copyright 2026 wangzan101.
// Sources:
//   - app/src/main/java/com/wangzan101/mika/chat/ui/PipSizing.kt (scale, Size, fit)
//   - app/src/main/java/com/wangzan101/mika/chat/ui/AgentPip.kt lines 242-259
//     (horizontal/landscape frame detection and wider base widths for live view)
// Pure Kotlin math helper with zero Compose / external dependencies for Kotlin 1.9.24.
// Preview window sizing only; the source virtual display and captured frame are never
// resized or cropped.

package dev.jumi.voice.phonecontrol

import kotlin.math.min

object JumiHorizontalPreviewSizing {
    const val MIN_SCALE = 0.65f
    const val MAX_SCALE = 1.8f

    const val HORIZONTAL_COLLAPSED_WIDTH_DP = 340f
    const val HORIZONTAL_EXPANDED_WIDTH_DP = 380f
    const val VERTICAL_COLLAPSED_WIDTH_DP = 112f
    const val VERTICAL_EXPANDED_WIDTH_DP = 220f

    data class Size(val width: Float, val height: Float)

    fun isHorizontal(frameWidth: Int, frameHeight: Int): Boolean =
        frameWidth > 0 && frameHeight > 0 && frameWidth > frameHeight

    fun baseWidthDp(horizontal: Boolean, expanded: Boolean): Float = when {
        horizontal -> if (expanded) HORIZONTAL_EXPANDED_WIDTH_DP else HORIZONTAL_COLLAPSED_WIDTH_DP
        else -> if (expanded) VERTICAL_EXPANDED_WIDTH_DP else VERTICAL_COLLAPSED_WIDTH_DP
    }

    fun scale(value: Float): Float =
        if (value.isFinite()) value.coerceIn(MIN_SCALE, MAX_SCALE) else 1f

    fun fit(
        baseWidth: Float,
        aspect: Float,
        availableWidth: Float,
        availableHeight: Float,
        inset: Float,
    ): Size {
        val ratio = aspect.takeIf { it.isFinite() && it > 0f } ?: 2.2f
        val width = availableWidth.coerceAtLeast(1f)
        val height = availableHeight.coerceAtLeast(1f)
        val padding = min(inset.coerceAtLeast(0f), min(width / 2f, height / 2f))
        val content = min(
            (baseWidth - padding).coerceAtLeast(0.1f),
            min(width - padding, (height - padding) / ratio),
        )
        return Size(content + padding, content * ratio + padding)
    }
}
