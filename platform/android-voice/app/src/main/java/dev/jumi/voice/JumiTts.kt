package dev.jumi.voice

import android.content.Context
import android.speech.tts.TextToSpeech
import android.speech.tts.Voice
import java.util.Locale

/**
 * Offline text-to-speech wrapper.
 *
 * Prefers an on-device (non-network) voice. If no offline voice is installed for the
 * requested language, [isOfflineReady] returns false and the caller must report the
 * language as unavailable rather than silently using a network voice.
 */
class JumiTts(private val context: Context) {

    private var tts: TextToSpeech? = null
    private var ready = false
    private var offlineReady = false

    fun init(onReady: (Boolean) -> Unit) {
        tts = TextToSpeech(context.applicationContext) { status ->
            ready = status == TextToSpeech.SUCCESS
            if (ready) selectOfflineVoice(Locale.US)
            onReady(ready)
        }
    }

    /** Selects an offline voice for the locale; returns true if one was found. */
    fun selectOfflineVoice(locale: Locale): Boolean {
        val engine = tts ?: return false
        val result = engine.setLanguage(locale)
        if (result == TextToSpeech.LANG_MISSING_DATA || result == TextToSpeech.LANG_NOT_SUPPORTED) {
            offlineReady = false
            return false
        }
        val offline = engine.voices?.firstOrNull { v: Voice ->
            !v.isNetworkConnectionRequired && v.locale.language == locale.language
        }
        if (offline != null) {
            engine.voice = offline
            offlineReady = true
        } else {
            offlineReady = false
        }
        return offlineReady
    }

    fun isOfflineReady(): Boolean = ready && offlineReady

    fun speak(text: String, locale: Locale = Locale.US) {
        if (!ready) return
        selectOfflineVoice(locale)
        tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "jumi-${System.currentTimeMillis()}")
    }

    fun stop() {
        tts?.stop()
    }

    fun shutdown() {
        tts?.shutdown()
        tts = null
        ready = false
        offlineReady = false
    }
}
