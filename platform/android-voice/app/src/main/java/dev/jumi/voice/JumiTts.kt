package dev.jumi.voice

import android.content.Context
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.speech.tts.Voice
import android.util.Log
import java.util.Locale
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * Offline text-to-speech wrapper.
 *
 * Prefers an on-device (non-network) voice. If no offline voice is installed for the
 * requested language, [isOfflineReady] returns false and the caller must report the
 * language as unavailable rather than silently using a network voice.
 *
 * ## Why [speakBlocking] exists (M4 voice-pipeline fix)
 *
 * The previous implementation only had a fire-and-forget `speak()`. The voice
 * session called it and then immediately called `finish()`, and `onHide()` called
 * `stop()`. On a real device the session is torn down within milliseconds, so the
 * utterance was flushed before the engine had produced any audio. That is the
 * "processing finishes but Jumi produces no response" symptom.
 *
 * [speakBlocking] waits for the engine's own `onDone`/`onError` callback, so the
 * session can keep itself alive until the audio has actually been spoken. It
 * returns a boolean and records [lastError], so a TTS failure is reported instead
 * of being silently swallowed.
 *
 * ## Init race
 *
 * `TextToSpeech` initialises asynchronously. A session can be created before the
 * engine is ready. Previously `speak()` returned silently in that case. Now the
 * request is queued and flushed as soon as the engine reports ready, and if the
 * engine never becomes ready the caller is told via a `false` return.
 */
class JumiTts(private val context: Context) {

    private var tts: TextToSpeech? = null

    @Volatile private var ready = false
    @Volatile private var offlineReady = false
    @Volatile private var lastError: String? = null

    private val latches = ConcurrentHashMap<String, CountDownLatch>()
    private val pending = ArrayDeque<Pair<String, Locale>>()
    private val lock = Any()
    private var seq = 0

    fun init(onReady: (Boolean) -> Unit) {
        tts = TextToSpeech(context.applicationContext) { status ->
            ready = status == TextToSpeech.SUCCESS
            if (ready) {
                tts?.setOnUtteranceProgressListener(progress)
                selectOfflineVoice(Locale.US)
            } else {
                lastError = "tts_init_status_$status"
            }
            Log.i(TAG, "TTS init status=$status ready=$ready")
            if (ready) drainPending()
            onReady(ready)
        }
    }

    private val progress = object : UtteranceProgressListener() {
        override fun onStart(utteranceId: String?) {
            Log.d(TAG, "TTS start $utteranceId")
        }

        override fun onDone(utteranceId: String?) {
            Log.d(TAG, "TTS done $utteranceId")
            release(utteranceId, true)
        }

        @Deprecated("Deprecated in Java")
        override fun onError(utteranceId: String?) {
            lastError = "tts_error"
            release(utteranceId, false)
        }

        override fun onError(utteranceId: String?, errorCode: Int) {
            lastError = "tts_error_$errorCode"
            Log.e(TAG, "TTS error $errorCode for $utteranceId")
            release(utteranceId, false)
        }
    }

    private fun release(id: String?, ok: Boolean) {
        if (id == null) return
        if (!ok && lastError == null) lastError = "tts_failed"
        latches.remove(id)?.countDown()
    }

    /** Selects an offline voice for the locale; returns true if one was found. */
    fun selectOfflineVoice(locale: Locale): Boolean {
        val engine = tts ?: return false
        val result = engine.setLanguage(locale)
        if (result == TextToSpeech.LANG_MISSING_DATA || result == TextToSpeech.LANG_NOT_SUPPORTED) {
            offlineReady = false
            lastError = "tts_lang_unsupported_${locale.language}"
            Log.w(TAG, "TTS language unsupported: ${locale.language} (result=$result)")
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
            Log.w(TAG, "No offline voice for ${locale.language}; will use engine default")
        }
        return offlineReady
    }

    fun isOfflineReady(): Boolean = ready && offlineReady

    fun isReady(): Boolean = ready

    fun lastError(): String? = lastError

    /**
     * Speaks [text] and waits until the engine reports completion.
     *
     * @return true only if the engine reported `onDone`. false means the text was
     *   not spoken (engine not ready, speak() rejected, error, or timeout) and
     *   [lastError] says why.
     */
    fun speakBlocking(
        text: String,
        locale: Locale = Locale.US,
        timeoutMs: Long = DEFAULT_TIMEOUT_MS,
    ): Boolean {
        if (text.isBlank()) {
            lastError = "tts_empty_text"
            return false
        }
        if (!ready) {
            // Queue it: the engine may still be initialising. The session waits on
            // the latch, so this still produces audio once init completes.
            synchronized(lock) { pending.addLast(text to locale) }
            lastError = "tts_not_ready_queued"
            Log.w(TAG, "speakBlocking before ready; queued: $text")
            return false
        }
        selectOfflineVoice(locale)
        val id = "jumi-${System.currentTimeMillis()}-${seq++}"
        val latch = CountDownLatch(1)
        latches[id] = latch
        val result = tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, id)
        if (result != TextToSpeech.SUCCESS) {
            latches.remove(id)
            lastError = "tts_speak_returned_$result"
            Log.e(TAG, "speak() returned $result")
            return false
        }
        val done = try {
            latch.await(timeoutMs, TimeUnit.MILLISECONDS)
        } catch (ie: InterruptedException) {
            Thread.currentThread().interrupt()
            false
        }
        latches.remove(id)
        if (!done) lastError = "tts_timeout"
        Log.i(TAG, "speakBlocking done=$done err=$lastError")
        return done
    }

    /** Fire-and-forget speak, kept for callers that do not need completion. */
    fun speak(text: String, locale: Locale = Locale.US) {
        if (!ready) {
            synchronized(lock) { pending.addLast(text to locale) }
            return
        }
        selectOfflineVoice(locale)
        tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "jumi-${System.currentTimeMillis()}-${seq++}")
    }

    private fun drainPending() {
        val queued: List<Pair<String, Locale>>
        synchronized(lock) {
            queued = pending.toList()
            pending.clear()
        }
        for ((text, locale) in queued) {
            Log.i(TAG, "flushing queued utterance")
            speak(text, locale)
        }
    }

    fun stop() {
        tts?.stop()
    }

    fun shutdown() {
        synchronized(lock) { pending.clear() }
        latches.values.forEach { it.countDown() }
        latches.clear()
        tts?.shutdown()
        tts = null
        ready = false
        offlineReady = false
    }

    private companion object {
        const val TAG = "JumiTts"
        const val DEFAULT_TIMEOUT_MS = 20_000L
    }
}
