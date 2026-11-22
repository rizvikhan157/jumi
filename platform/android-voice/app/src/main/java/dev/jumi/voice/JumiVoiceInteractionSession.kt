package dev.jumi.voice

import android.content.Context
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Bundle
import android.service.voice.VoiceInteractionSession
import android.util.Log
import android.view.Gravity
import android.widget.TextView
import java.util.Locale
import kotlin.concurrent.thread

/**
 * One voice session: capture a single spoken command, transcribe it offline, hand the
 * transcript to the local plan pipeline, speak the response, then close.
 *
 * Security notes:
 *  - Spoken text is UNTRUSTED input, exactly like typed text.
 *  - A wake phrase is never proof of identity or consent.
 *  - Raw audio lives only in a short-lived in-memory buffer and is cleared at session end.
 *  - On the lock screen only a small low-risk allowlist may run (enforced downstream).
 *
 * ## M4 dev37 - the microphone handoff (the dev36 regression)
 *
 * dev36's wake-word service held the microphone while it asked the platform to show
 * this session. A second `AudioRecord` on the same input does not reliably throw on
 * Android: it initialises, `startRecording()` succeeds, `recordingState` reports
 * `RECORDING`, and every `read()` returns **zeros**. So this session captured pure
 * silence, [JumiEndpoint] never saw a frame above `speechRms`, and the user got
 * "Sorry, I did not catch that" with "Heard: -".
 *
 * Two changes fix it:
 *
 *  1. [captureCommand] now waits for [MicGate] to be free and claims it before
 *     opening the `AudioRecord`, and releases it in `finally`. If the microphone
 *     never becomes free the session says so specifically instead of blaming the
 *     user's speech.
 *  2. [onHide] re-arms the Always-Ready service, so a wake-word invocation does not
 *     permanently kill the detector after a single use.
 *
 * ## Earlier defects (retained)
 *
 *  1. TTS was killed before it spoke: `respond()` used fire-and-forget `tts.speak()`,
 *     then `captureCommand()` immediately called `finish()`, and `onHide()` called
 *     `tts.stop()`. Now the session awaits [JumiTts.speakBlocking] and only then
 *     finishes, and `onHide()` no longer stops TTS.
 *  2. The capture window was a blind 6 s timer with no end-of-speech detection.
 *     Now [JumiEndpoint] ends the utterance when the user stops talking and reports
 *     NO_SPEECH when nothing was said.
 *  3. Failures were silent. Every failure path records to [JumiTranscriptLog] and is
 *     spoken.
 */
class JumiVoiceInteractionSession(context: Context) : VoiceInteractionSession(context) {

    private lateinit var asr: JumiAsr
    private lateinit var tts: JumiTts
    private lateinit var prefs: JumiPrefs
    private lateinit var coreBridge: JumiCoreBridge
    // Named appContext, not `context`: VoiceInteractionSession already exposes
    // getContext(), and a property called `context` would be an accidental override.
    private val appContext: Context = context.applicationContext
    @Volatile private var pendingToken: String? = null
    private var record: AudioRecord? = null
    @Volatile private var capturing = false
    private var sessionText: TextView? = null

    /**
     * P1 latency instrumentation for this turn.
     *
     * Local-only and text-free by construction: [JumiLatencyTrace] accepts no
     * String, so no transcript, reply, tool argument or secret can reach it.
     * Nothing here changes a pipeline decision.
     */
    private val latency = JumiLatencyTrace()

    /**
     * The most recent transcript, raw and normalised.
     *
     * Held only for the lifetime of the session so the UI can show what was heard
     * and what the normaliser made of it. Cleared in [onHide] - no transcript is
     * persisted to disk.
     */
    @Volatile var lastTranscript: BanglishNormalizer.Transcript? = null
        private set

    override fun onCreate() {
        super.onCreate()
        asr = JumiAsr(appContext)
        // Defect I: one process-wide engine, not a new one per session. A per-session
        // engine paid the full cold-start cost every time and raced the initialiser.
        tts = JumiTts.get(appContext)
        prefs = JumiPrefs(appContext)
        coreBridge = JumiCoreBridge(appContext)
        // P1: time the embedded-runtime bring-up. When no runtime is bundled this
        // is reported as NO_RUNTIME rather than as a fast startup.
        latency.begin(JumiLatencyTrace.Stage.RUNTIME_STARTUP)
        val transport = JumiRuntime.install(appContext)
        latency.end(JumiLatencyTrace.Stage.RUNTIME_STARTUP)
        if (transport == null) {
            latency.markUnavailable(
                JumiLatencyTrace.Stage.RUNTIME_STARTUP,
                JumiLatencyTrace.Unavailable.NO_RUNTIME,
            )
        }
        coreBridge.attach(transport)
        tts.initOnce { ready -> Log.i(TAG, "TTS ready=$ready") }
        JumiTranscriptLog.record("session", "created")
    }

    override fun onShow(args: Bundle?, showFlags: Int) {
        super.onShow(args, showFlags)
        Log.i(TAG, "onShow flags=$showFlags")
        JumiTranscriptLog.record("session", "onShow flags=$showFlags")
        JumiStateHolder.set(JumiState.LISTENING)
        showSessionUi("Listening...")
        captureCommand()
    }

    /** Small on-screen surface so the user can see the pipeline working. */
    private fun showSessionUi(text: String) {
        try {
            val tv = sessionText ?: TextView(appContext).apply {
                textSize = 18f
                gravity = Gravity.CENTER
                setPadding(48, 48, 48, 48)
                sessionText = this
            }
            tv.text = text
            setContentView(tv)
        } catch (t: Throwable) {
            // A missing session UI must never break the pipeline.
            Log.w(TAG, "session UI unavailable", t)
        }
    }

    private fun updateSessionUi(text: String) {
        try {
            sessionText?.text = text
        } catch (_: Throwable) {
        }
    }

    private fun captureCommand() {
        if (capturing) return
        capturing = true
        thread(name = "jumi-session-capture") {
            var rec: AudioRecord? = null
            var holdsGate = false
            try {
                // --- 0. wait for the microphone ------------------------------
                // The wake-word service may still be releasing it. Opening a
                // second AudioRecord here would silently read zeros.
                if (!MicGate.awaitFree(MIC_WAIT_MS)) {
                    val owner = MicGate.ownerName() ?: "another component"
                    Log.w(TAG, "microphone still held by $owner")
                    JumiTranscriptLog.error("mic_busy_at_session: owner=$owner")
                    fail("The microphone is still in use by $owner. Please try again.")
                    return@thread
                }
                MicGate.acquire(MicGate.OWNER_SESSION)
                holdsGate = true

                // P1: audio capture starts once the microphone is actually ours.
                latency.begin(JumiLatencyTrace.Stage.AUDIO_CAPTURE)

                val minBuf = AudioRecord.getMinBufferSize(SR, CHANNEL, ENCODING)
                if (minBuf <= 0) {
                    fail("Microphone is not available on this device.")
                    return@thread
                }
                rec = AudioRecord(
                    MediaRecorder.AudioSource.VOICE_RECOGNITION, SR, CHANNEL, ENCODING,
                    maxOf(minBuf, SR),
                )
                if (rec.state != AudioRecord.STATE_INITIALIZED) {
                    fail("Microphone could not be started.")
                    return@thread
                }
                record = rec
                rec.startRecording()
                if (rec.recordingState != AudioRecord.RECORDSTATE_RECORDING) {
                    fail("Microphone did not start recording.")
                    return@thread
                }

                val collected = ArrayList<Float>(SR * 8)
                val shortBuf = ShortArray(FRAME_SAMPLES)
                val floatBuf = FloatArray(FRAME_SAMPLES)
                val endpoint = JumiEndpoint(sampleRate = SR)
                var decision = JumiEndpoint.Decision.CONTINUE
                var nonZeroFrames = 0

                while (capturing && decision == JumiEndpoint.Decision.CONTINUE) {
                    val n = rec.read(shortBuf, 0, shortBuf.size)
                    if (n <= 0) continue
                    var framePeak = 0
                    for (i in 0 until n) {
                        val s = shortBuf[i].toInt()
                        if (s > framePeak) framePeak = s
                        if (-s > framePeak) framePeak = -s
                        floatBuf[i] = shortBuf[i] / 32768.0f
                    }
                    if (framePeak > 0) nonZeroFrames++
                    val frame = if (n == floatBuf.size) floatBuf else floatBuf.copyOf(n)
                    for (v in frame) collected.add(v)
                    decision = endpoint.accept(frame)
                }

                // P1: capture ends at the end-of-speech decision, before ASR.
                latency.end(JumiLatencyTrace.Stage.AUDIO_CAPTURE)

                Log.i(
                    TAG,
                    "capture ended reason=${endpoint.reason} speech=${endpoint.hasSpeech()} " +
                        "speechMs=${endpoint.speechDurationMs()} elapsedMs=${endpoint.elapsedDurationMs()} " +
                        "nonZeroFrames=$nonZeroFrames",
                )
                JumiTranscriptLog.record(
                    "capture",
                    "reason=${endpoint.reason} speechMs=${endpoint.speechDurationMs()} " +
                        "nonZeroFrames=$nonZeroFrames",
                )

                // A microphone that returns nothing but zeros is the signature of
                // a stolen input, not of a silent user. Say which it is.
                if (nonZeroFrames == 0 && endpoint.elapsedDurationMs() > 500) {
                    JumiTranscriptLog.error("mic_silent_all_zero_frames")
                    fail("The microphone returned no audio at all. Another app may be using it.")
                    return@thread
                }

                if (!endpoint.hasSpeech()) {
                    fail("Sorry, I did not catch that.")
                    return@thread
                }

                JumiStateHolder.set(JumiState.PROCESSING)
                updateSessionUi("Processing...")
                val samples = FloatArray(collected.size) { collected[it] }
                collected.clear()
                // P1: ASR covers model load + decode, exactly as transcribe() does it.
                latency.begin(JumiLatencyTrace.Stage.SPEECH_TO_TEXT)
                val transcript = transcribe(samples)
                latency.end(JumiLatencyTrace.Stage.SPEECH_TO_TEXT)
                // Clear the audio buffer as soon as we have a transcript.
                java.util.Arrays.fill(samples, 0f)

                if (transcript.isNullOrBlank()) {
                    fail("Sorry, I did not catch that.")
                } else {
                    handleTranscript(transcript)
                }
            } catch (t: Throwable) {
                Log.e(TAG, "capture failed", t)
                JumiTranscriptLog.error("capture_failed: ${t.javaClass.simpleName}")
                fail("Sorry, something went wrong while listening.")
            } finally {
                capturing = false
                try {
                    rec?.stop()
                } catch (_: Throwable) {
                }
                try {
                    rec?.release()
                } catch (_: Throwable) {
                }
                record = null
                if (holdsGate) MicGate.release(MicGate.OWNER_SESSION)
            }
        }
    }

    /**
     * Transcribes with the user's preferred language, falling back to the other
     * shipped model only if the preferred one is genuinely absent from the APK.
     *
     * The fallback is a *model availability* fallback, not a language guess: we
     * never silently re-label a transcript as a different language. If neither
     * model loads, this returns null and the user is told nothing was caught.
     */
    private fun transcribe(samples: FloatArray): String? {
        val preferred = prefs.responseLanguage
        if (asr.load(preferred)) {
            return asr.transcribe(samples)
        }
        Log.w(TAG, "No ASR model for $preferred; trying fallback")
        JumiTranscriptLog.record("asr", "model_missing:$preferred")
        val fallback = JumiAsr.SUPPORTED.firstOrNull { it != preferred && asr.load(it) }
        if (fallback == null) {
            Log.w(TAG, "No ASR model available at all")
            JumiTranscriptLog.error("asr_no_model")
            return null
        }
        Log.i(TAG, "Using fallback ASR model: $fallback")
        JumiTranscriptLog.record("asr", "fallback_model:$fallback")
        return asr.transcribe(samples)
    }

    /**
     * Hands the transcript to the local plan pipeline.
     *
     * The pipeline itself (typed plan -> permission check -> local execution ->
     * postcondition verification -> JSONL audit) lives in the shared jumi_core
     * runtime and is NOT reimplemented here. [JumiCoreBridge] is the only seam.
     *
     * This method never constructs a plan, never picks a tool and never executes
     * anything. It also never invents a result: if the runtime is absent, or the
     * runtime refuses, that is what the user hears.
     *
     * ## Banglish handling
     *
     * The ASR output is passed to the runtime **exactly as recognised**. A
     * normalised view (Bangla-script English loanwords mapped back to Latin) is
     * computed alongside it and kept as a separate derived field - it is never
     * substituted for the raw transcript, never logged in its place, and never
     * used to claim a language was understood. See [BanglishNormalizer].
     */
    private fun handleTranscript(transcript: String) {
        val t = BanglishNormalizer.of(transcript)
        val cov = BanglishNormalizer.coverage(t.raw)
        Log.i(
            TAG,
            "Transcript length=${t.raw.length} banglishChanged=${t.changed} " +
                "coverage=${cov.mapped}/${cov.total}",
        )
        lastTranscript = t
        JumiTranscriptLog.transcript(t.raw)

        val locked = !isDeviceUnlocked()
        // The RAW transcript is what the security contract sees.
        //
        // P1: brain response, planning and tool execution all happen inside this
        // one opaque runtime call. They are NOT separately measurable from Kotlin,
        // so they are marked unavailable rather than guessed at, and the combined
        // call is timed on its own.
        latency.markUnavailable(
            JumiLatencyTrace.Stage.BRAIN_RESPONSE,
            JumiLatencyTrace.Unavailable.OPAQUE_RUNTIME_CALL,
        )
        latency.markUnavailable(
            JumiLatencyTrace.Stage.PLANNING,
            JumiLatencyTrace.Unavailable.OPAQUE_RUNTIME_CALL,
        )
        latency.markUnavailable(
            JumiLatencyTrace.Stage.TOOL_EXECUTION,
            JumiLatencyTrace.Unavailable.OPAQUE_RUNTIME_CALL,
        )
        latency.beginRuntimeCall()
        val result = coreBridge.handle(t.raw, locked)
        latency.endRuntimeCall()
        when (result) {
            is JumiCoreBridge.Result.Ok -> {
                JumiStateHolder.set(JumiState.READY)
                finishWithSpeech(result.spoken)
            }
            is JumiCoreBridge.Result.NeedsApproval -> {
                pendingToken = result.token
                JumiStateHolder.set(JumiState.NEEDS_APPROVAL)
                finishWithSpeech(result.spoken)
            }
            is JumiCoreBridge.Result.Refused -> {
                JumiStateHolder.set(JumiState.READY)
                finishWithSpeech(result.spoken)
            }
            is JumiCoreBridge.Result.Unavailable -> {
                JumiStateHolder.set(JumiState.UNAVAILABLE)
                // Read the transcript back so the user can see the pipeline worked
                // end to end even when the brain is not bundled in this build.
                val heard = t.raw.trim()
                val msg = if (heard.isNotEmpty()) {
                    "I heard: $heard. ${result.spoken}"
                } else {
                    result.spoken
                }
                finishWithSpeech(msg)
            }
        }
    }

    /**
     * Approves the deferred action. Called from the UI after a fresh, explicit tap.
     * The wake phrase can never reach this path - only a real user interaction can.
     */
    fun approvePending() {
        val token = pendingToken ?: return
        pendingToken = null
        val result = coreBridge.confirm(token, locked = !isDeviceUnlocked())
        JumiStateHolder.set(
            if (result is JumiCoreBridge.Result.NeedsApproval) {
                pendingToken = result.token
                JumiState.NEEDS_APPROVAL
            } else {
                JumiState.READY
            }
        )
        finishWithSpeech(result.spoken)
    }

    /** Discards the deferred action. Nothing is executed. */
    fun declinePending() {
        val token = pendingToken ?: return
        pendingToken = null
        coreBridge.decline(token)
        JumiStateHolder.set(JumiState.READY)
        finishWithSpeech("Okay, cancelled.")
    }

    private fun isDeviceUnlocked(): Boolean {
        val km = appContext.getSystemService(Context.KEYGUARD_SERVICE) as android.app.KeyguardManager
        return km?.isKeyguardLocked?.not() ?: true
    }

    /**
     * Speaks [text] to completion, then ends the session.
     *
     * This is the fix for the "no response" bug: the session stays alive until the
     * engine reports the utterance finished. If TTS fails, the failure is recorded
     * and logged rather than silently dropped.
     */
    private fun finishWithSpeech(text: String) {
        JumiTranscriptLog.response(text)
        updateSessionUi(text)
        JumiStateHolder.set(JumiState.PROCESSING)
        // P1: TTS covers synthesis + playback to completion, including the
        // English fallback retry when the preferred locale has no voice.
        latency.begin(JumiLatencyTrace.Stage.TEXT_TO_SPEECH)
        var ok = tts.speakBlocking(text, localeFor(prefs.responseLanguage), TTS_TIMEOUT_MS)
        if (!ok && prefs.responseLanguage != "en") {
            // No usable offline voice for the preferred language (common for bn-BD).
            // Retry once in English rather than leaving the user in silence, and
            // record that the fallback happened so it is visible, not hidden.
            Log.w(TAG, "TTS failed for ${prefs.responseLanguage}; retrying with en-US")
            JumiTranscriptLog.record("tts", "fallback_locale_en")
            ok = tts.speakBlocking(text, Locale.US, TTS_TIMEOUT_MS)
        }
        latency.end(JumiLatencyTrace.Stage.TEXT_TO_SPEECH)
        if (!ok) {
            val err = tts.lastError() ?: "unknown"
            Log.e(TAG, "TTS did not speak the response: $err")
            JumiTranscriptLog.error("tts_failed: $err")
        }
        // P1: publish the completed trace to the in-memory ring. Local only.
        JumiLatencyLog.record(latency)
        JumiStateHolder.set(JumiState.READY)
        finish()
    }

    /** Reports a failure out loud and ends the session. Never silent. */
    private fun fail(message: String) {
        Log.w(TAG, "session failure: $message")
        JumiTranscriptLog.error(message)
        finishWithSpeech(message)
    }

    private fun localeFor(lang: String): Locale = when (lang) {
        "bn" -> Locale("bn", "BD")
        else -> Locale.US
    }

    override fun onHide() {
        capturing = false
        pendingToken = null
        lastTranscript = null
        record?.let {
            try {
                it.stop()
            } catch (_: Throwable) {
            }
            it.release()
        }
        record = null
        asr.release()
        // Deliberately NOT calling tts.stop() here: the utterance is awaited in
        // finishWithSpeech() before finish(), and stopping here was what silenced
        // every response on a real device.
        JumiStateHolder.set(JumiState.READY)

        // Re-arm Always-Ready. Without this a wake-word invocation killed the
        // detector after a single use, because the capture loop had already
        // exited and nothing restarted it.
        if (prefs.alwaysReadyEnabled && !prefs.microphonePaused) {
            JumiMicForegroundService.rearm(appContext)
        }
        super.onHide()
    }

    override fun onDestroy() {
        // Deliberately NOT shutting the TTS engine down here. It is a process-wide
        // singleton (Defect I); shutting it down per session made every session a
        // cold start and discarded any utterance still queued.
        super.onDestroy()
    }

    companion object {
        private const val TAG = "JumiVISession"
        private const val SR = 16_000
        private const val CHANNEL = AudioFormat.CHANNEL_IN_MONO
        private const val ENCODING = AudioFormat.ENCODING_PCM_16BIT
        private const val FRAME_SAMPLES = 320 // 20 ms at 16 kHz
        private const val TTS_TIMEOUT_MS = 20_000L

        /** How long to wait for the wake-word service to release the microphone. */
        private const val MIC_WAIT_MS = 2_500L
    }
}
