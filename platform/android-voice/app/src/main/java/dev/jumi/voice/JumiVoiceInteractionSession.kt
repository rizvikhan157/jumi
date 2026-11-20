package dev.jumi.voice

import android.content.Context
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Bundle
import android.service.voice.VoiceInteractionSession
import android.util.Log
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
 */
class JumiVoiceInteractionSession(context: Context) : VoiceInteractionSession(context) {

    private lateinit var asr: JumiAsr
    private lateinit var tts: JumiTts
    private lateinit var prefs: JumiPrefs
    private lateinit var coreBridge: JumiCoreBridge
    private val context: Context = context.applicationContext
    @Volatile private var pendingToken: String? = null
    private var record: AudioRecord? = null
    @Volatile private var capturing = false

    /**
     * The most recent transcript, raw and normalised.
     *
     * Held only for the lifetime of the session so the UI can show what was heard
     * and what the normaliser made of it. Cleared in [onHide] — no transcript is
     * persisted to disk.
     */
    @Volatile var lastTranscript: BanglishNormalizer.Transcript? = null
        private set

    override fun onCreate() {
        super.onCreate()
        asr = JumiAsr(context)
        tts = JumiTts(context)
        prefs = JumiPrefs(context)
        coreBridge = JumiCoreBridge(context)
        coreBridge.attach(JumiRuntime.install(context))
        tts.init { ready -> Log.i(TAG, "TTS ready=$ready") }
    }

    override fun onShow(args: Bundle?, showFlags: Int) {
        super.onShow(args, showFlags)
        JumiStateHolder.set(JumiState.LISTENING)
        captureCommand()
    }

    private fun captureCommand() {
        if (capturing) return
        capturing = true
        thread(name = "jumi-session-capture") {
            val minBuf = AudioRecord.getMinBufferSize(
                SR, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT
            )
            val rec = AudioRecord(
                MediaRecorder.AudioSource.VOICE_RECOGNITION, SR,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT,
                maxOf(minBuf, SR),
            )
            record = rec
            rec.startRecording()
            val collected = ArrayList<Float>(SR * 6)
            val shortBuf = ShortArray(1600)
            val deadline = System.currentTimeMillis() + MAX_COMMAND_MS
            while (capturing && System.currentTimeMillis() < deadline) {
                val n = rec.read(shortBuf, 0, shortBuf.size)
                if (n <= 0) continue
                for (i in 0 until n) collected.add(shortBuf[i] / 32768.0f)
            }
            try {
                rec.stop()
            } catch (_: Throwable) {
            }
            rec.release()
            record = null
            capturing = false

            JumiStateHolder.set(JumiState.PROCESSING)
            val samples = FloatArray(collected.size) { collected[it] }
            // Clear the buffer reference as soon as we have a transcript.
            val transcript = transcribe(samples)
            java.util.Arrays.fill(samples, 0f)

            if (transcript.isNullOrBlank()) {
                respond("Sorry, I did not catch that.")
            } else {
                handleTranscript(transcript)
            }
            // VoiceInteractionSession.finish() is the public way to end the session.
            finish()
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
        val fallback = JumiAsr.SUPPORTED.firstOrNull { it != preferred && asr.load(it) }
        if (fallback == null) {
            Log.w(TAG, "No ASR model available at all")
            return null
        }
        Log.i(TAG, "Using fallback ASR model: $fallback")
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
     * anything. It also never invents a result: if the runtime is absent, or, the
     * runtime reports a refusal, that is what the user hears.
     *
     * ## Banglish handling
     *
     * The ASR output is passed to the runtime **exactly as recognised**. A
     * normalised view (Bangla-script English loanwords mapped back to Latin) is
     * computed alongside it and kept as a separate derived field — it is never
     * substituted for the raw transcript, never logged in its place, and never
     * used to claim a language was understood. See [BanglishNormalizer].
     */
    private fun handleTranscript(transcript: String) {
        val t = BanglishNormalizer.of(transcript)
        Log.i(
            TAG,
            "Transcript length=${t.raw.length} banglishChanged=${t.changed} " +
                "coverage=${BanglishNormalizer.coverage(t.raw).let { "${it.mapped}/${it.total}" }}",
        )
        lastTranscript = t

        val locked = !isDeviceUnlocked()
        // The RAW transcript is what the security contract sees.
        val result = coreBridge.handle(t.raw, locked)
        when (result) {
            is JumiCoreBridge.Result.Ok -> {
                JumiStateHolder.set(JumiState.READY)
                respond(result.spoken)
            }
            is JumiCoreBridge.Result.NeedsApproval -> {
                pendingToken = result.token
                JumiStateHolder.set(JumiState.NEEDS_APPROVAL)
                respond(result.spoken)
            }
            is JumiCoreBridge.Result.Refused -> {
                JumiStateHolder.set(JumiState.READY)
                respond(result.spoken)
            }
            is JumiCoreBridge.Result.Unavailable -> {
                JumiStateHolder.set(JumiState.UNAVAILABLE)
                respond(result.spoken)
            }
        }
    }

    /**
     * Approves the deferred action. Called from the UI after a fresh, explicit tap.
     * The wake phrase can never reach this path — only a real user interaction can.
     */
    fun approvePending() {
        val token = pendingToken ?: return
        pendingToken = null
        val result = coreBridge.confirm(token, locked = !isDeviceUnlocked())
        JumiStateHolder.set(if (result is JumiCoreBridge.Result.NeedsApproval) {
            pendingToken = result.token
            JumiState.NEEDS_APPROVAL
        } else {
            JumiState.READY
        })
        respond(result.spoken)
    }

    /** Discards the deferred action. Nothing is executed. */
    fun declinePending() {
        val token = pendingToken ?: return
        pendingToken = null
        coreBridge.decline(token)
        JumiStateHolder.set(JumiState.READY)
        respond("Okay, cancelled.")
    }

    private fun isDeviceUnlocked(): Boolean {
        val km = context.getSystemService(Context.KEYGUARD_SERVICE) as android.app.KeyguardManager
        return km?.isKeyguardLocked?.not() ?: true
    }

    private fun respond(text: String) {
        JumiStateHolder.set(JumiState.PROCESSING)
        tts.speak(text)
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
        tts.stop()
        JumiStateHolder.set(JumiState.READY)
        super.onHide()
    }

    override fun onDestroy() {
        tts.shutdown()
        super.onDestroy()
    }

    companion object {
        private const val TAG = "JumiVISession"
        private const val SR = 16000
        private const val MAX_COMMAND_MS = 6000L
    }
}
