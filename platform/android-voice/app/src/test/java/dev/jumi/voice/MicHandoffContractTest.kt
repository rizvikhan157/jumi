package dev.jumi.voice

/**
 * Contract tests for the M4 dev37 microphone-handoff fix.
 *
 * These are deliberately *source-contract* tests: they read the real shipped files
 * and assert the properties that were broken. That is the only way to pin a
 * threading/lifecycle bug without a device, and it is what caught the dev36
 * regression class in the first place.
 *
 * Every check here corresponds to a defect that produced a user-visible failure:
 *
 *  - D1  wake service held the mic while requesting the session  -> "Heard: -"
 *  - D2  session opened a second AudioRecord without waiting     -> silent capture
 *  - D3  session never re-armed the detector                     -> one wake only
 *  - D4  stopCapture() self-join                                 -> wake event lost
 *  - D5  KWS model loaded on the main thread                     -> ANR
 *  - D6  wake detector used VOICE_RECOGNITION                    -> attenuated
 *  - D7  TTS stopped in onHide()                                 -> no audio
 *  - D8  all-zero capture not distinguished from silence         -> wrong message
 *
 * Run: kotlinc -script is not used; this is compiled by the CI test job.
 */
object MicHandoffContractTest {

    private var passed = 0
    private var failed = 0
    private val failures = mutableListOf<String>()

    private fun check(name: String, condition: Boolean, detail: String = "") {
        if (condition) {
            passed++
            println("  PASS  $name")
        } else {
            failed++
            failures.add("$name ${if (detail.isNotEmpty()) "($detail)" else ""}")
            println("  FAIL  $name ${if (detail.isNotEmpty()) "($detail)" else ""}")
        }
    }

    /**
     * Reads a source file with comments removed.
     *
     * This matters: the first version of this test asserted against raw text and
     * produced four false failures because the KDoc *describes* the old broken
     * code (`captureThread?.join(500)`, `tts.stop()`, `onWakeDetected()`). A
     * contract test must inspect code, not prose.
     */
    private fun read(path: String): String {
        val raw = java.io.File(path).readText()
        val out = StringBuilder(raw.length)
        var i = 0
        var inBlock = false
        var inLine = false
        var inString = false
        while (i < raw.length) {
            val c = raw[i]
            val next = if (i + 1 < raw.length) raw[i + 1] else '\u0000'
            when {
                inBlock -> {
                    if (c == '*' && next == '/') { inBlock = false; i++ }
                }
                inLine -> {
                    if (c == '\n') { inLine = false; out.append(c) }
                }
                inString -> {
                    out.append(c)
                    if (c == '\\') { if (i + 1 < raw.length) { out.append(next); i++ } }
                    else if (c == '"') inString = false
                }
                c == '/' && next == '*' -> { inBlock = true; i++ }
                c == '/' && next == '/' -> inLine = true
                c == '"' -> { inString = true; out.append(c) }
                else -> out.append(c)
            }
            i++
        }
        return out.toString()
    }

    @JvmStatic
    fun main(args: Array<String>) {
        val root = args.firstOrNull() ?: "."
        val svc = read("$root/JumiMicForegroundService.kt")
        val ses = read("$root/JumiVoiceInteractionSession.kt")
        val gate = read("$root/MicGate.kt")

        println("M4 dev37 microphone-handoff contract")
        println("=".repeat(60))

        // ---- D1: the wake service must release the mic BEFORE handing off ----
        // The handoff call must appear after the finally block that releases the
        // AudioRecord, not inside the capture loop.
        val finallyIdx = svc.indexOf("MicGate.release(MicGate.OWNER_KWS)")
        val handoffIdx = svc.indexOf("onWakeDetected(wakeHit)")
        check(
            "D1 handoff happens after the mic is released",
            finallyIdx > 0 && handoffIdx > finallyIdx,
            "finally@$finallyIdx handoff@$handoffIdx",
        )
        check(
            "D1 wake hit is recorded, not acted on inside the loop",
            svc.contains("wakeHit = hit") && svc.contains("break"),
        )
        check(
            "D1 capture loop does not call onWakeDetected() inline",
            !svc.contains("onWakeDetected()"),
        )

        // ---- D2: the session must wait for and claim the mic ----
        check(
            "D2 session waits for the microphone to be free",
            ses.contains("MicGate.awaitFree(MIC_WAIT_MS)"),
        )
        check(
            "D2 session claims the microphone before opening AudioRecord",
            ses.indexOf("MicGate.acquire(MicGate.OWNER_SESSION)") in 1 until
                ses.indexOf("AudioRecord("),
        )
        check(
            "D2 session releases the microphone in finally",
            ses.contains("MicGate.release(MicGate.OWNER_SESSION)"),
        )
        check(
            "D2 a busy microphone is reported as such, not as silence",
            ses.contains("mic_busy_at_session"),
        )

        // ---- D3: the session must re-arm Always-Ready ----
        check(
            "D3 session re-arms the detector in onHide",
            ses.contains("JumiMicForegroundService.rearm(appContext)"),
        )
        check(
            "D3 rearm is guarded by the user's Always-Ready preference",
            ses.contains("prefs.alwaysReadyEnabled && !prefs.microphonePaused"),
        )
        check(
            "D3 service exposes a rearm() entry point",
            svc.contains("fun rearm(context: Context)"),
        )

        // ---- D4: no self-join ----
        check(
            "D4 stopCapture skips joining the calling thread",
            svc.contains("t !== Thread.currentThread()"),
        )
        check(
            "D4 stopCapture does not unconditionally join",
            !svc.contains("captureThread?.join(500)"),
        )

        // ---- D5: model load off the main thread ----
        check(
            "D5 KWS model is loaded on a worker thread",
            svc.contains("thread(name = \"jumi-kws-capture\")") &&
                svc.indexOf("kws.load()") > svc.indexOf("thread(name = \"jumi-kws-capture\")"),
        )
        check(
            "D5 foreground promotion happens before model load",
            svc.indexOf("promoteToForeground()") < svc.indexOf("kws.load()"),
        )

        // ---- D6: wake detector uses MIC ----
        check(
            "D6 wake detector uses AudioSource.MIC",
            svc.contains("MediaRecorder.AudioSource.MIC"),
        )
        check(
            "D6 wake detector does not use VOICE_RECOGNITION",
            !svc.contains("MediaRecorder.AudioSource.VOICE_RECOGNITION"),
        )
        check(
            "D6 command capture keeps VOICE_RECOGNITION",
            ses.contains("MediaRecorder.AudioSource.VOICE_RECOGNITION"),
        )

        // ---- D7: TTS must not be stopped in onHide ----
        check(
            "D7 onHide does not stop TTS",
            !ses.contains("tts.stop()"),
        )
        check(
            "D7 response is awaited before finishing",
            ses.contains("tts.speakBlocking(") &&
                ses.indexOf("speakBlocking") < ses.indexOf("finish()"),
        )

        // ---- D8: all-zero capture is distinguished from silence ----
        check(
            "D8 all-zero frames are detected",
            ses.contains("nonZeroFrames"),
        )
        check(
            "D8 all-zero capture reports a microphone problem",
            ses.contains("mic_silent_all_zero_frames"),
        )

        // ---- MicGate itself ----
        check("G1 gate exposes acquire/release/awaitFree",
            gate.contains("fun acquire(") && gate.contains("fun release(") &&
                gate.contains("fun awaitFree("))
        check("G2 gate is a process-wide singleton", gate.contains("object MicGate"))
        check("G3 gate has distinct owner names",
            gate.contains("OWNER_KWS") && gate.contains("OWNER_SESSION"))

        // ---- Behavioural test of the gate (no device needed) ----
        MicGate.reset()
        check("G4 gate starts free", MicGate.isFree())
        MicGate.acquire(MicGate.OWNER_KWS)
        check("G5 gate reports the owner", MicGate.ownerName() == MicGate.OWNER_KWS)
        check("G6 awaitFree times out while held", !MicGate.awaitFree(50))
        MicGate.release(MicGate.OWNER_KWS)
        check("G7 gate is free after release", MicGate.isFree())
        check("G8 awaitFree returns immediately when free", MicGate.awaitFree(50))

        // A waiter must be woken by a release from another thread.
        MicGate.reset()
        MicGate.acquire(MicGate.OWNER_KWS)
        var woke = false
        val waiter = Thread {
            woke = MicGate.awaitFree(2_000)
        }
        waiter.start()
        Thread.sleep(80)
        MicGate.release(MicGate.OWNER_KWS)
        waiter.join(2_000)
        check("G9 a release wakes a blocked waiter", woke)

        // Releasing a non-owner must not strand the gate.
        MicGate.reset()
        MicGate.acquire(MicGate.OWNER_SESSION)
        MicGate.release(MicGate.OWNER_KWS)
        check("G10 a foreign release does not free the gate", !MicGate.isFree())
        MicGate.release(MicGate.OWNER_SESSION)
        check("G11 the real owner can still release", MicGate.isFree())

        println("=".repeat(60))
        println("passed=$passed failed=$failed")
        if (failed > 0) {
            println("FAILURES:")
            failures.forEach { println("  - $it") }
            System.exit(1)
        }
    }
}
