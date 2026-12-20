// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section).
// Jumi change vs upstream app/src/main/java/com/wangzan101/mika/cap/phone/display/TouchScale.kt: package renamed to dev.jumi.voice.phonecontrol.mika, this header added. Logic untouched.

package dev.jumi.voice.phonecontrol.mika

/* 小窗上的触点和虚拟屏坐标之间的换算:界面量出归一化坐标,运行时按虚拟屏尺寸还原。 */

/** 将视图内像素位置归一化为 [0f, 1f]。 */
fun normalizeTouchCoord(px: Float, extent: Int): Float {
    if (extent <= 0 || !px.isFinite()) return 0f
    return (px / extent.toFloat()).coerceIn(0f, 1f)
}

/** 将 [0f, 1f] 归一化坐标换算到虚拟屏逻辑像素区间 [0, displayExtent - 1]。 */
fun scaleTouchToDisplay(norm: Float, displayExtent: Int): Float {
    if (displayExtent <= 1 || !norm.isFinite()) return 0f
    return (norm.coerceIn(0f, 1f) * (displayExtent - 1).toFloat()).coerceIn(0f, (displayExtent - 1).toFloat())
}
