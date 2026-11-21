package dev.jumi.voice

/**
 * Dependency-free tests for [JumiEndpoint] and [JumiTranscriptLog].
 *
 * Same style as BanglishNormalizerTest: a `main` that prints a pass/fail count
 * and exits non-zero on failure, so the identical file runs under both
 * `kotlinc` in CI and Gradle.
 */
object JumiPipelineTest {

    private var passed = 0
    private var failed = 0

    private fun check(name: String, cond: Boolean) {
        if (cond) {
            passed++
        } else {
            failed++
            println("FAIL: $name")
        }
    }

    private fun frame(amplitude: Float, samples: Int = 320): FloatArray =
        FloatArray(samples) { amplitude }

    @JvmStatic
    fun main(args: Array<String>) {
        endpointTests()
        transcriptLogTests()
        println("JumiPipelineTest: $passed passed, $failed failed")
        if (failed > 0) kotlin.system.exitProcess(1)
    }

    private fun endpointTests() {
        // 1. Silence only -> NO_SPEECH, and it must not claim speech.
        run {
            val ep = JumiEndpoint()
            var decision = JumiEndpoint.Decision.CONTINUE
            var frames = 0
            while (decision == JumiEndpoint.Decision.CONTINUE && frames < 1000) {
                decision = ep.accept(frame(0f))
                frames++
            }
            check("silence ends", decision == JumiEndpoint.Decision.END)
            check("silence reason", ep.reason == JumiEndpoint.Reason.NO_SPEECH)
            check("silence hasSpeech=false", !ep.hasSpeech())
        }

        // 2. Speech then silence -> SILENCE, and speech is recorded.
        run {
            val ep = JumiEndpoint()
            var decision = JumiEndpoint.Decision.CONTINUE
            // 1 s of speech (50 x 20 ms)
            repeat(50) { if (decision == JumiEndpoint.Decision.CONTINUE) decision = ep.accept(frame(0.2f)) }
            check("speech does not end early", decision == JumiEndpoint.Decision.CONTINUE)
            check("speech detected", ep.hasSpeech())
            // then silence until it ends
            var guard = 0
            while (decision == JumiEndpoint.Decision.CONTINUE && guard < 500) {
                decision = ep.accept(frame(0f)); guard++
            }
            check("speech+silence ends", decision == JumiEndpoint.Decision.END)
            check("speech+silence reason", ep.reason == JumiEndpoint.Reason.SILENCE)
            check("speech duration ~1000ms", ep.speechDurationMs() in 900..1100)
        }

        // 3. Continuous speech hits the hard cap -> MAX_DURATION.
        run {
            val ep = JumiEndpoint()
            var decision = JumiEndpoint.Decision.CONTINUE
            var guard = 0
            while (decision == JumiEndpoint.Decision.CONTINUE && guard < 2000) {
                decision = ep.accept(frame(0.3f)); guard++
            }
            check("max duration ends", decision == JumiEndpoint.Decision.END)
            check("max duration reason", ep.reason == JumiEndpoint.Reason.MAX_DURATION)
            check("max duration elapsed >= 8000", ep.elapsedDurationMs() >= 8000)
        }

        // 4. A very short blip must NOT end the utterance (minSpeechMs guard).
        run {
            val ep = JumiEndpoint()
            var decision = JumiEndpoint.Decision.CONTINUE
            decision = ep.accept(frame(0.5f)) // 20 ms of speech only
            repeat(40) { if (decision == JumiEndpoint.Decision.CONTINUE) decision = ep.accept(frame(0f)) }
            check("blip does not end", decision == JumiEndpoint.Decision.CONTINUE)
        }

        // 5. END is returned exactly once.
        run {
            val ep = JumiEndpoint()
            var decision = JumiEndpoint.Decision.CONTINUE
            var guard = 0
            while (decision == JumiEndpoint.Decision.CONTINUE && guard < 1000) {
                decision = ep.accept(frame(0f)); guard++
            }
            check("first END", decision == JumiEndpoint.Decision.END)
            check("second call CONTINUE", ep.accept(frame(0f)) == JumiEndpoint.Decision.CONTINUE)
        }

        // 6. RMS maths.
        run {
            check("rms empty", JumiEndpoint.rms(FloatArray(0)) == 0f)
            check("rms constant 0.5", kotlin.math.abs(JumiEndpoint.rms(frame(0.5f)) - 0.5f) < 1e-4f)
            check("rms silence", JumiEndpoint.rms(frame(0f)) == 0f)
        }
    }

    private fun transcriptLogTests() {
        JumiTranscriptLog.clear()

        check("initial transcript null", JumiTranscriptLog.lastTranscript == null)

        JumiTranscriptLog.transcript("hey jumi what is the time")
        check("transcript stored", JumiTranscriptLog.lastTranscript == "hey jumi what is the time")

        JumiTranscriptLog.response("It is nine o'clock.")
        check("response stored", JumiTranscriptLog.lastResponse == "It is nine o'clock.")

        JumiTranscriptLog.error("tts_failed")
        check("error stored", JumiTranscriptLog.lastError == "tts_failed")

        val snap = JumiTranscriptLog.snapshot()
        check("three entries", snap.size == 3)
        check("stages in order", snap.map { it.stage } == listOf("asr", "response", "error"))

        // Observer receives the current snapshot immediately on subscribe.
        var seen = -1
        val listener: (List<JumiTranscriptLog.Entry>) -> Unit = { seen = it.size }
        JumiTranscriptLog.observe(listener)
        check("observer called on subscribe", seen == 3)
        JumiTranscriptLog.record("session", "onShow")
        check("observer called on record", seen == 4)
        JumiTranscriptLog.remove(listener)

        // Ring is bounded.
        JumiTranscriptLog.clear()
        repeat(200) { JumiTranscriptLog.record("t", "e$it") }
        check("ring bounded to 50", JumiTranscriptLog.snapshot().size == 50)
        check("ring keeps newest", JumiTranscriptLog.snapshot().last().detail == "e199")

        JumiTranscriptLog.clear()
        check("clear empties", JumiTranscriptLog.snapshot().isEmpty())
        check("clear resets transcript", JumiTranscriptLog.lastTranscript == null)
    }
}
