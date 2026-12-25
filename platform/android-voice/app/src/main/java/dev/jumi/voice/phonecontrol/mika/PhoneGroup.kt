// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/cap/phone/PhoneGroup.kt: package renamed; AgentTool/PhoneTool/ScreenTool.of grouping dropped (Mika ToolDispatcher not seated) and replaced by JumiPhoneSessions dispatcher op ids; PHONE_FAMILY kept on seated ScreenFamily; this header added.

package dev.jumi.voice.phonecontrol.mika


/** Phone capability id; also the prefix of the phone tool names. */
const val PHONE = "phone"

/** Phone snapshot ids start with this prefix. */
const val PHONE_SNAPSHOT_PREFIX = "p"

/** Phone screen family: experience routes record phone actions only. */
internal val PHONE_FAMILY = ScreenFamily(
    PHONE,
    snapshotPrefix = PHONE_SNAPSHOT_PREFIX,
    routable = true,
    sandboxCallable = true,
    ownPrompts = setOf("observe", "back", "scroll", "type_text", "clear_text"),
)

/**
 * Op ids the seated JumiPhoneSessions dispatcher accepts. Upstream PhoneGroup
 * assembled ScreenTool + Phone* AgentTools for Mika's ToolDispatcher; Jumi's
 * dispatcher is JumiPhoneSessions.execute(agentId, op, params, planReason),
 * so the group is represented here as its op vocabulary instead.
 */
internal object JumiPhoneToolIds {
    val dispatcherOps: List<String> = listOf(
        "snapshot", "find", "open_app", "tap_xy", "tap_ref",
        "type_text", "scroll", "swipe", "back", "list_apps",
        "agent_display_status", "agent_display_create", "agent_display_launch",
        "agent_display_release", "shell_tap", "shell_key", "shell_launch",
    )
    /** Track-2 staged helpers layered on ScreenPort (same permission gate). */
    val stagedHelperOps: List<String> = listOf(
        "scroll_until", "press_key", "phone_run", "do_each", "splash_skip",
    )
}
