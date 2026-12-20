// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section).
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/screen/map/ScreenMapGrower.kt: package renamed to dev.jumi.voice.phonecontrol.mika, internal Mika imports dropped (now same package), this header added. No logic change: compiles as-is under pinned kotlinc 1.9.24 (baseline-verified).

package dev.jumi.voice.phonecontrol.mika

/**
 * 收尾长图:把本次运行长出的屏/边片段([ScreenMapBuilder.apply] 的产物)按屏 id 并进已存图。
 * 每 App 读旧图 → [ScreenGraph.mergedWith] 合并 → 写回;读写失败往上抛,由调用方 guarded(design D4:失败不影响任务)。
 */
object ScreenMapGrower {
    fun grow(store: ScreenMapStore, fragments: Map<String, ScreenGraph>) {
        for ((app, fragment) in fragments) {
            if (fragment.nodes.isEmpty()) continue
            val existing = store.load(app) ?: ScreenGraph(app, emptyMap())
            store.save(app, existing.mergedWith(fragment))
        }
    }
}
