package dev.jumi.voice

import android.os.Bundle
import android.service.voice.VoiceInteractionService
import android.util.Log

/**
 * Always-Ready entry point.
 *
 * The system binds this service when the user selects Jumi as the digital assistant.
 * It must stay very lightweight: it only arms the wake-word detector and reports state.
 * It performs no reasoning, rendering or network work.
 */
class JumiVoiceInteractionService : VoiceInteractionService() {

    private lateinit var prefs: JumiPrefs

    override fun onCreate() {
        super.onCreate()
        prefs = JumiPrefs(this)
        Log.i(TAG, "VoiceInteractionService created")
    }

    override fun onReady() {
        super.onReady()
        Log.i(TAG, "VoiceInteractionService ready")
        if (prefs.alwaysReadyEnabled && !prefs.microphonePaused) {
            JumiMicForegroundService.start(this)
        } else {
            JumiStateHolder.set(JumiState.OFF)
        }
    }

    override fun onShutdown() {
        Log.i(TAG, "VoiceInteractionService shutdown")
        JumiMicForegroundService.stop(this)
        JumiStateHolder.set(JumiState.OFF)
        super.onShutdown()
    }

    override fun onLaunchVoiceAssistFromKeyguard() {
        // Lock-screen launch: only a small low-risk allowlist may run here.
        // The session enforces that; we simply start it.
        val i = android.content.Intent(this, JumiVoiceInteractionSessionService::class.java)
        i.action = JumiVoiceInteractionSessionService.ACTION_START_SESSION
        startService(i)
    }

    companion object {
        private const val TAG = "JumiVIS"
    }
}
