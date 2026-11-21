package dev.jumi.voice

import kotlin.math.sqrt

/**
 * Pure, dependency-free end-of-speech detector.
 *
 * ## Why this exists
 *
 * The previous session captured for a fixed 6 seconds and then transcribed
 * whatever happened to be in the buffer. That is why Jumi "partially hears"
 * a command: the window closes mid-sentence, or it spends the whole window on
 * silence and transcribes noise. There was no notion of "the user stopped
 * talking".
 *
 * This class is a small, deterministic energy-based endpoint detector. It is
 * deliberately NOT a neural VAD: it must be cheap enough to run on every 20 ms
 * frame on a Pixel 6 while the ASR model is resident, and it must be testable
 * without a device.
 *
 * ## Contract
 *
 * Feed consecutive 16 kHz mono float frames to [accept]. It returns
 * [Decision.CONTINUE] until the utterance is over, then [Decision.END] exactly
 * once. [reason] says why it ended, so the caller can log it and can tell the
 * difference between "the user finished speaking" and "the user said nothing".
 *
 * The detector never invents speech: [hasSpeech] is only true once a frame has
 * exceeded [speechRms]. A session that ends with `hasSpeech == false` must
 * report "I did not catch that" rather than transcribing silence.
 *
 * No audio is retained by this class; it only keeps running counters.
 */
class JumiEndpoint(
    private val sampleRate: Int = 16_000,
    /** RMS above which a frame counts as speech. Tuned for VOICE_RECOGNITION. */
    private val speechRms: Float = 0.010f,
    /** Speech must last at least this long before silence can end the utterance. */
    private val minSpeechMs: Int = 200,
    /** Trailing silence that ends the utterance once speech has been heard. */
    private val silenceToEndMs: Int = 700,
    /** Hard cap so a stuck microphone cannot record forever. */
    private val maxUtteranceMs: Int = 8_000,
    /** If nothing is said at all, give up after this long. */
    private val noSpeechTimeoutMs: Int = 4_000,
) {

    enum class Decision { CONTINUE, END }

    enum class Reason {
        /** Still listening. */
        NONE,
        /** Speech was heard and then the user stopped talking. */
        SILENCE,
        /** The hard cap was reached while the user was still talking. */
        MAX_DURATION,
        /** The window elapsed without any speech at all. */
        NO_SPEECH,
    }

    @Volatile
    var reason: Reason = Reason.NONE
        private set

    private var elapsedMs = 0
    private var speechMs = 0
    private var trailingSilenceMs = 0
    private var sawSpeech = false
    private var ended = false

    /** Feeds one frame. Returns END exactly once, then CONTINUE forever. */
    fun accept(frame: FloatArray): Decision {
        if (ended) return Decision.CONTINUE
        if (frame.isEmpty()) return Decision.CONTINUE

        val frameMs = (frame.size * 1000) / sampleRate
        elapsedMs += frameMs

        if (rms(frame) >= speechRms) {
            sawSpeech = true
            speechMs += frameMs
            trailingSilenceMs = 0
        } else {
            trailingSilenceMs += frameMs
        }

        if (sawSpeech && speechMs >= minSpeechMs && trailingSilenceMs >= silenceToEndMs) {
            return end(Reason.SILENCE)
        }
        if (elapsedMs >= maxUtteranceMs) {
            return end(Reason.MAX_DURATION)
        }
        if (!sawSpeech && elapsedMs >= noSpeechTimeoutMs) {
            return end(Reason.NO_SPEECH)
        }
        return Decision.CONTINUE
    }

    private fun end(r: Reason): Decision {
        reason = r
        ended = true
        return Decision.END
    }

    fun hasSpeech(): Boolean = sawSpeech
    fun speechDurationMs(): Int = speechMs
    fun elapsedDurationMs(): Int = elapsedMs

    companion object {
        /** Root-mean-square amplitude of a frame of samples in [-1, 1]. */
        fun rms(frame: FloatArray): Float {
            if (frame.isEmpty()) return 0f
            var sum = 0.0
            for (v in frame) sum += v.toDouble() * v
            return sqrt(sum / frame.size).toFloat()
        }
    }
}
