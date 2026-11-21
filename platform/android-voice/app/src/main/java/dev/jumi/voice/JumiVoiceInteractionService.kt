package dev.jumi.voice

import android.content.Intent
import android.os.Bundle
import android.service.voice.VoiceInteractionService
import android.service.voice.VoiceInteractionSession
import android.util.Log

/**
 * Always-Ready entry point.
 *
 * The system binds this service when the user selects Jumi as the digital assistant.
 * It must stay very lightweight: it only arms the wake-word detector and reports state.
 * It performs no reasoning, rendering or network work.
 *
 * ## M4 fix — the wake-word handoff
 *
 * Previously `JumiMicForegroundService.onWakeDetected()` did:
 *
 * ```
 * startService(Intent(this, JumiVoiceInteractionSessionService::class.java))
 * ```
 *
 * and `JumiVoiceInteractionSessionService.onStartCommand()` did nothing with it
 * (its body was an empty `if`). So a detected wake phrase stopped the microphone
 * and then nothing happened — Always-Ready Voice was "enabled but not working".
 *
 * The public, supported way for an assistant to start its own session is
 * [VoiceInteractionService.showSession]. This service now exposes that through
 * [requestVoiceSession], and the foreground service calls it on a wake event.
 *
 * `showSession` throws `IllegalStateException` before [onReady], so the call is
 * guarded and reports failure rather than crashing.
 */
class JumiVoiceInteractionService : VoiceInteractionService() {

    private lateinit var prefs: JumiPrefs

    @Volatile private var ready = false

    override fun onCreate() {
        super.onCreate()
        prefs = JumiPrefs(this)
        instance = this
        Log.i(TAG, "VoiceInteractionService created")
        JumiTranscriptLog.record("assistant", "service created")
    }

    override fun onReady() {
        super.onReady()
        ready = true
        Log.i(TAG, "VoiceInteractionService ready")
        JumiTranscriptLog.record("assistant", "service ready")
        if (prefs.alwaysReadyEnabled && !prefs.microphonePaused) {
            JumiMicForegroundService.start(this)
        } else {
            JumiStateHolder.set(JumiState.OFF)
        }
    }

    override fun onShutdown() {
        Log.i(TAG, "VoiceInteractionService shutdown")
        ready = false
        instance = null
        JumiMicForegroundService.stop(this)
        JumiStateHolder.set(JumiState.OFF)
        super.onShutdown()
    }

    override fun onLaunchVoiceAssistFromKeyguard() {
        // Lock-screen launch: only a small low-risk allowlist may run here.
        // The session enforces that; we simply ask the system to show it.
        Log.i(TAG, "launch from keyguard")
        JumiTranscriptLog.record("assistant", "keyguard launch")
        requestVoiceSession()
    }

    /**
     * Asks the system to show Jumi's voice session.
     *
     * @return true if the request was accepted. false means the service is not
     *   ready yet (before onReady) or the platform rejected the call; the caller
     *   must then fall back to something the user can see.
     */
    fun requestVoiceSession(): Boolean {
        if (!ready) {
            Log.w(TAG, "requestVoiceSession before onReady; refusing")
            JumiTranscriptLog.error("assistant_not_ready")
            return false
        }
        return try {
            showSession(Bundle(), VoiceInteractionSession.SHOW_SOURCE_APPLICATION)
            Log.i(TAG, "showSession requested")
            JumiTranscriptLog.record("assistant", "showSession requested")
            true
        } catch (t: Throwable) {
            Log.e(TAG, "showSession failed", t)
            JumiTranscriptLog.error("showSession_failed: ${t.javaClass.simpleName}")
            false
        }
    }

    companion object {
        private const val TAG = "JumiVIS"

        @Volatile private var instance: JumiVoiceInteractionService? = null

        /** True when the system has bound and readied the assistant service. */
        fun isAvailable(): Boolean = instance != null

        /**
         * Starts a voice session from anywhere in the app.
         * Returns false when Jumi is not the active assistant or is not ready.
         */
        fun requestSession(): Boolean = instance?.requestVoiceSession() ?: false
    }
}
