package dev.jumi.voice

import android.content.Context

/**
 * Local, app-private preferences for Always-Ready Voice.
 *
 * Only app-local setup and voice preferences are stored. No audio,
 * transcript or wake-word data is persisted here.
 */
class JumiPrefs(context: Context) {

    private val prefs = context.applicationContext
        .getSharedPreferences("jumi_voice_prefs", Context.MODE_PRIVATE)

    /** Master toggle. Default OFF — the feature is opt-in. */
    var alwaysReadyEnabled: Boolean
        get() = prefs.getBoolean(KEY_ENABLED, false)
        set(value) = prefs.edit().putBoolean(KEY_ENABLED, value).apply()

    /** One-tap microphone pause. Independent of the master toggle. */
    var microphonePaused: Boolean
        get() = prefs.getBoolean(KEY_PAUSED, false)
        set(value) = prefs.edit().putBoolean(KEY_PAUSED, value).apply()

    /** Whether first-launch setup has been shown or skipped. */
    var setupCompleted: Boolean
        get() = prefs.getBoolean(KEY_SETUP_DONE, false)
        set(value) = prefs.edit().putBoolean(KEY_SETUP_DONE, value).apply()

    /** Whether the user has already been shown the assistant-role request. */
    var assistantRoleRequested: Boolean
        get() = prefs.getBoolean(KEY_ASSISTANT_REQUESTED, false)
        set(value) = prefs.edit().putBoolean(KEY_ASSISTANT_REQUESTED, value).apply()

    /** Preferred response language: "bn" (Bangla) or "en" (English). */
    var responseLanguage: String
        get() = prefs.getString(KEY_LANG, "bn") ?: "bn"
        set(value) = prefs.edit().putString(KEY_LANG, value).apply()

    private companion object {
        const val KEY_ENABLED = "always_ready_enabled"
        const val KEY_PAUSED = "microphone_paused"
        const val KEY_ASSISTANT_REQUESTED = "assistant_role_requested"
        const val KEY_LANG = "response_language"
        const val KEY_SETUP_DONE = "setup_completed"
    }
}
