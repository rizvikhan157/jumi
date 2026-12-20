// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/screen/uistate/tools/KeyTools.kt: package renamed; ScreenTool/ToolContext shell dropped - back/press_key kept over seated ScreenPort with seated PressKeys.resolve; unlisted keys fail through JumiScreenPort press_key_requires_shell_helper (no shell/SHIZUKU helper in Jumi); this header added.

package dev.jumi.voice.phonecontrol.mika


/** Back / key-press helpers over the seated [ScreenPort]. */
internal object KeyTools {

    suspend fun back(port: ScreenPort): ActionResult = port.back()

    /**
     * Resolve and press a key by KEYCODE_* name or numeric string.
     * JumiScreenPort only executes BACK/ENTER; every other resolved key
     * fails closed there with press_key_requires_shell_helper, so no
     * arbitrary key injection happens without a shell helper (not seated).
     */
    suspend fun pressKey(port: ScreenPort, keyName: String): ActionResult {
        val name = keyName.trim().uppercase()
        if (name.isEmpty()) return ActionResult.Failed("key_required")
        val code = PressKeys.resolve(name) ?: return ActionResult.Failed("key_not_allowed")
        return port.pressKey(code)
    }
}
