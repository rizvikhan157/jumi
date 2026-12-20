// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section).
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/tool/AskPort.kt: package renamed to dev.jumi.voice.phonecontrol.mika, internal Mika imports dropped (now same package), this header added. Logic untouched.

package dev.jumi.voice.phonecontrol.mika

/**
 * 工具在自己的 execute 里等用户回答一句话(自身操作的同一次同意)。
 * 没有可问的人(无人值守、超时、渠道无法回答)时返回 null;调用方必须按拒绝处理,绝不自动同意。
 */
internal interface AskPort {
    suspend fun awaitAnswer(prompt: String, options: List<String>?): String?
}
