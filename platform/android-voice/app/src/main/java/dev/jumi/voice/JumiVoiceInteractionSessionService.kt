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
 */
class JumiVoiceInteractionSessionService : VoiceInteractionSessionService() {

    override fun onNewSession(args: Bundle?): VoiceInteractionSession {
        Log.i(TAG, "New voice session")
        return JumiVoiceInteractionSession(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == ACTION_START_SESSION) {
            // The platform calls onNewSession() itself when the session is shown;
            // showSession() is a hidden API and is not available in the public SDK.
        }
        return START_NOT_STICKY
    }

    companion object {
        private const val TAG = "JumiVISessionSvc"
        const val ACTION_START_SESSION = "dev.jumi.voice.START_SESSION"
    }
}
