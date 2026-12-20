// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section).
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/tool/ActionPass.kt: package renamed to dev.jumi.voice.phonecontrol.mika, internal Mika imports dropped (now same package), this header added. Logic untouched.

package dev.jumi.voice.phonecontrol.mika

/**
 * 执行一个会改变外部世界的工具的凭证:[ToolDispatcher.execute] 要它。构造函数是 internal,App 模块造不出来;
 * core 里只有执行入口(core.action.ActionExecutor)造它,由 SingleEntryTest 守着。只读调用走 [ToolDispatcher.executeRead]。
 */
class ActionPass internal constructor()
