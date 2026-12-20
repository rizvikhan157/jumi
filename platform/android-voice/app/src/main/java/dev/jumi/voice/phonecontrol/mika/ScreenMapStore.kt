// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section).
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/screen/map/ScreenMapStore.kt: package renamed to dev.jumi.voice.phonecontrol.mika, internal Mika imports dropped (now same package), this header added. No logic change: compiles as-is under pinned kotlinc 1.9.24 (baseline-verified).

package dev.jumi.voice.phonecontrol.mika

/** 屏图的存取口。读写失败等于「没有图」，调用方只计数、不影响任务（design D8）。 */
interface ScreenMapStore {
    fun load(app: String): ScreenGraph?
    fun save(app: String, graph: ScreenGraph)
    fun apps(): List<String>
}
