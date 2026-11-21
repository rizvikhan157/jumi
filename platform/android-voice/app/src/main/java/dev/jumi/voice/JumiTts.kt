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
 * ## Defect A (dev33) — TTS was killed before speaking
 *
 * The original implementation only had a fire-and-forget `speak()`. The session
 * called it and then immediately called `finish()`, and `onHide()` called `stop()`.
 * The utterance was flushed before the engine produced any audio.
 *
 * [speakBlocking] waits for the engine's own `onDone`/`onError` callback, so the
 * session can keep itself alive until the audio has actually been spoken.
 *
 * ## Defect H (dev34) — speakBlocking returned false while the engine was still
 * ## initialising, so the session finished and the queued text was thrown away
 *
 * `TextToSpeech` initialises asynchronously and can take 1-3 s on a cold start.
 * The dev33 `speakBlocking` did this:
 *
 * ```
 * if (!ready) { pending.addLast(text to locale); return false }
 * ```
 *
 * The session then saw `false`, logged a TTS failure, and called `finish()`.
 * `onDestroy()` called `shutdown()`, which cleared `pending`. The text was never
 * spoken. On a cold start that is *every* session, which is exactly the reported
 * "processing finishes but Jumi produces no response".
 *
 * Now [speakBlocking] **waits** for readiness (bounded by [readyTimeoutMs]) and
 * only then speaks. A not-ready engine is a delay, not a failure.
 *
 * ## Defect I (dev34) — a new engine per session
 *
 * The session constructed `JumiTts(...)` in `onCreate()` and called `shutdown()`
 * in `onDestroy()`. Every session therefore paid the full cold-start cost and
 * raced the engine. [get] returns a process-wide singleton that is initialised
 * once, so the engine is warm by the time a session needs it.
 */
class JumiTts private constructor(private val context: Context) {

    private var tts: TextToSpeech? = null

    @Volatile private var ready = false
    @Volatile private var initFailed = false
    @Volatile private var offlineReady = false
    @Volatile private var lastError: String? = null

    /** Counted down when the engine reports ready (or fails). */
    private val readyLatch = CountDownLatch(1)

    private val latches = ConcurrentHashMap<String, CountDownLatch>()
    private val pending = ArrayDeque<Pair<String, Locale>>()
    private val lock = Any()
    private var seq = 0

    /**
     * Initialises the engine exactly once. Safe to call from every session.
     *
     * @param onReady invoked once when the engine reports its status.
     */
    fun initOnce(onReady: (Boolean) -> Unit = {}) {
        synchronized(lock) {
            if (tts != null) {
                // Already initialising or initialised: report the current state.
                onReady(ready)
                return
            }
            tts = TextToSpeech(context.applicationContext) { status ->
                ready = status == TextToSpeech.SUCCESS
                initFailed = !ready
                if (ready) {
                    tts?.setOnUtteranceProgressListener(progress)
                    selectOfflineVoice(Locale.US)
                } else {
                    lastError = "tts_init_status_$status"
                }
                Log.i(TAG, "TTS init status=$status ready=$ready")
                readyLatch.countDown()
                if (ready) drainPending()
                onReady(ready)
            }
        }
    }

    /** Kept for callers that pass a callback; delegates to [initOnce]. */
    fun init(onReady: (Boolean) -> Unit) = initOnce(onReady)

    /**
     * Waits until the engine is ready.
     *
     * @return true if the engine became ready within [timeoutMs].
     */
    fun awaitReady(timeoutMs: Long = READY_TIMEOUT_MS): Boolean {
        if (ready) return true
        if (initFailed) return false
        val ok = try {
            readyLatch.await(timeoutMs, TimeUnit.MILLISECONDS)
        } catch (ie: InterruptedException) {
            Thread.currentThread().interrupt()
            false
        }
        if (!ok) {
            lastError = "tts_init_timeout"
            Log.e(TAG, "TTS engine did not become ready within ${timeoutMs}ms")
        }
        return ready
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
     * Waits for engine readiness first (Defect H), so a cold start delays the
     * reply instead of discarding it.
     *
     * @return true only if the engine reported `onDone`. false means the text was
     *   not spoken (engine never became ready, speak() rejected, error, or
     *   timeout) and [lastError] says why.
     */
    fun speakBlocking(
        text: String,
        locale: Locale = Locale.US,
        timeoutMs: Long = DEFAULT_TIMEOUT_MS,
        readyTimeoutMs: Long = READY_TIMEOUT_MS,
    ): Boolean {
        if (text.isBlank()) {
            lastError = "tts_empty_text"
            return false
        }
        // Defect H: wait for the engine instead of returning false immediately.
        if (!awaitReady(readyTimeoutMs)) {
            lastError = lastError ?: "tts_not_ready"
            Log.e(TAG, "speakBlocking: engine not ready, cannot speak")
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

    /**
     * Releases the engine. Only for process teardown — a voice session must NOT
     * call this (Defect I: that is what made every session cold-start).
     */
    fun shutdown() {
        synchronized(lock) { pending.clear() }
        latches.values.forEach { it.countDown() }
        latches.clear()
        tts?.shutdown()
        tts = null
        ready = false
        offlineReady = false
    }

    companion object {
        private const val TAG = "JumiTts"
        private const val DEFAULT_TIMEOUT_MS = 20_000L
        private const val READY_TIMEOUT_MS = 8_000L

        @Volatile private var shared: JumiTts? = null

        /**
         * Process-wide engine. Initialised once, reused by every session, so the
         * engine is warm when a session needs it (Defect I).
         */
        fun get(context: Context): JumiTts =
            shared ?: synchronized(this) {
                shared ?: JumiTts(context.applicationContext).also { shared = it }
            }
    }
}
