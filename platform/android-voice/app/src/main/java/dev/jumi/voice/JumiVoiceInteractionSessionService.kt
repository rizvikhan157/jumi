package dev.jumi.voice

import android.content.Intent
import android.os.Bundle
import android.service.voice.VoiceInteractionSession
import android.service.voice.VoiceInteractionSessionService
import android.util.Log

/**
 * Creates the voice session that runs after a wake event.
 *
 * The session is short-lived: it captures one command, transcribes it, hands the
 * transcript to the existing typed-plan pipeline, speaks the response, then closes.
 *
 * ## M4 fix
 *
 * `onStartCommand` used to accept an `ACTION_START_SESSION` intent and do nothing
 * with it, which is why a detected wake phrase produced no session. Sessions are
 * now started through `VoiceInteractionService.showSession` (see
 * [JumiVoiceInteractionService.requestVoiceSession]); the platform then calls
 * [onNewSession] itself. The dead action is removed so nothing can silently
 * "succeed" without starting a session.
 */
class JumiVoiceInteractionSessionService : VoiceInteractionSessionService() {

    override fun onNewSession(args: Bundle?): VoiceInteractionSession {
        Log.i(TAG, "New voice session")
        JumiTranscriptLog.record("session", "onNewSession")
        return JumiVoiceInteractionSession(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        // Sessions are created by the platform via onNewSession(). There is no
        // public API to force one from here, so this service does not pretend to.
        Log.d(TAG, "onStartCommand action=${intent?.action}")
        return START_NOT_STICKY
    }

    companion object {
        private const val TAG = "JumiVISessionSvc"
    }
}
