package dev.jumi.voice

/**
 * Dependency-free tests for [JumiLatencyTrace] and [JumiLatencyLog] (P1).
 *
 * Same style as JumiPipelineTest: a `main` that prints a pass/fail count and
 * exits non-zero on failure, so the identical file runs under both `kotlinc` in
 * CI and Gradle.
 *
 * The clock is injected, so every duration assertion is exact and deterministic
 * - no sleeps, no flakiness, and no dependence on machine speed.
 */
object JumiLatencyTraceTest {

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

    /** A clock the test advances by hand. */
    private class FakeClock {
        var now = 0L
        fun advance(nanos: Long) { now += nanos }
        fun read(): Long = now
    }

    @JvmStatic
    fun main(args: Array<String>) {
        measuredStageTests()
        unavailableStageTests()
        runtimeCallTests()
        summaryTests()
        ringTests()
        privacyTests()
        println("JumiLatencyTraceTest: $passed passed, $failed failed")
        if (failed > 0) kotlin.system.exitProcess(1)
    }

    // --- 1. A measured stage reports exactly the elapsed monotonic time ------

    private fun measuredStageTests() {
        val c = FakeClock()
        val t = JumiLatencyTrace(c::read)

        t.begin(JumiLatencyTrace.Stage.AUDIO_CAPTURE)
        c.advance(1_500_000) // 1.5 ms
        t.end(JumiLatencyTrace.Stage.AUDIO_CAPTURE)

        check(
            "capture duration exact",
            t.durationNanos(JumiLatencyTrace.Stage.AUDIO_CAPTURE) == 1_500_000L,
        )
        check(
            "capture is measured",
            t.unavailableReason(JumiLatencyTrace.Stage.AUDIO_CAPTURE) == null,
        )

        // A second begin() while open must NOT restart the clock.
        t.begin(JumiLatencyTrace.Stage.SPEECH_TO_TEXT)
        c.advance(100)
        t.begin(JumiLatencyTrace.Stage.SPEECH_TO_TEXT) // ignored
        c.advance(900)
        t.end(JumiLatencyTrace.Stage.SPEECH_TO_TEXT)
        check(
            "double begin does not restart",
            t.durationNanos(JumiLatencyTrace.Stage.SPEECH_TO_TEXT) == 1_000L,
        )

        // end() with no begin() is ignored, never recorded as zero.
        t.end(JumiLatencyTrace.Stage.TEXT_TO_SPEECH)
        check(
            "end without begin is not zero",
            t.durationNanos(JumiLatencyTrace.Stage.TEXT_TO_SPEECH) == null,
        )
        check(
            "end without begin stays NOT_MEASURED",
            t.unavailableReason(JumiLatencyTrace.Stage.TEXT_TO_SPEECH) ==
                JumiLatencyTrace.Unavailable.NOT_MEASURED,
        )

        // A clock that goes backwards must not produce a negative duration.
        val back = FakeClock()
        val t2 = JumiLatencyTrace(back::read)
        t2.begin(JumiLatencyTrace.Stage.PLANNING)
        back.advance(-5_000)
        t2.end(JumiLatencyTrace.Stage.PLANNING)
        check(
            "negative elapsed discarded",
            t2.durationNanos(JumiLatencyTrace.Stage.PLANNING) == null,
        )
    }

    // --- 2. Unavailable stages report a reason, never a fabricated number ----

    private fun unavailableStageTests() {
        val c = FakeClock()
        val t = JumiLatencyTrace(c::read)

        t.markUnavailable(
            JumiLatencyTrace.Stage.BRAIN_RESPONSE,
            JumiLatencyTrace.Unavailable.OPAQUE_RUNTIME_CALL,
        )
        check(
            "brain has no duration",
            t.durationNanos(JumiLatencyTrace.Stage.BRAIN_RESPONSE) == null,
        )
        check(
            "brain reason is opaque",
            t.unavailableReason(JumiLatencyTrace.Stage.BRAIN_RESPONSE) ==
                JumiLatencyTrace.Unavailable.OPAQUE_RUNTIME_CALL,
        )

        t.markUnavailable(
            JumiLatencyTrace.Stage.RUNTIME_STARTUP,
            JumiLatencyTrace.Unavailable.NO_RUNTIME,
        )
        check(
            "runtime startup reason is NO_RUNTIME",
            t.unavailableReason(JumiLatencyTrace.Stage.RUNTIME_STARTUP) ==
                JumiLatencyTrace.Unavailable.NO_RUNTIME,
        )

        // An untouched stage is NOT_MEASURED, not zero.
        check(
            "untouched stage is NOT_MEASURED",
            t.unavailableReason(JumiLatencyTrace.Stage.TOOL_EXECUTION) ==
                JumiLatencyTrace.Unavailable.NOT_MEASURED,
        )
        check(
            "untouched stage has no duration",
            t.durationNanos(JumiLatencyTrace.Stage.TOOL_EXECUTION) == null,
        )

        // Marking unavailable after a measurement clears the measurement.
        t.begin(JumiLatencyTrace.Stage.TEXT_TO_SPEECH)
        c.advance(500)
        t.end(JumiLatencyTrace.Stage.TEXT_TO_SPEECH)
        check("tts measured first", t.durationNanos(JumiLatencyTrace.Stage.TEXT_TO_SPEECH) == 500L)
        t.markUnavailable(
            JumiLatencyTrace.Stage.TEXT_TO_SPEECH,
            JumiLatencyTrace.Unavailable.FAILED_BEFORE_STAGE,
        )
        check(
            "markUnavailable clears duration",
            t.durationNanos(JumiLatencyTrace.Stage.TEXT_TO_SPEECH) == null,
        )
    }

    // --- 3. The combined runtime call is timed separately -------------------

    private fun runtimeCallTests() {
        val c = FakeClock()
        val t = JumiLatencyTrace(c::read)

        check("no runtime call initially", t.runtimeCallNanos() == null)

        t.beginRuntimeCall()
        c.advance(42_000_000) // 42 ms
        t.endRuntimeCall()
        check("runtime call exact", t.runtimeCallNanos() == 42_000_000L)

        // A nested begin must not restart the timer.
        t.beginRuntimeCall()
        c.advance(1_000)
        t.beginRuntimeCall() // ignored
        c.advance(1_000)
        t.endRuntimeCall()
        check("nested begin does not restart", t.runtimeCallNanos() == 2_000L)

        // end without begin is ignored.
        val t2 = JumiLatencyTrace(c::read)
        t2.endRuntimeCall()
        check("runtime end without begin ignored", t2.runtimeCallNanos() == null)
    }

    // --- 4. summary() is complete and ordered -------------------------------

    private fun summaryTests() {
        val c = FakeClock()
        val t = JumiLatencyTrace(c::read)

        t.begin(JumiLatencyTrace.Stage.AUDIO_CAPTURE)
        c.advance(1_000)
        t.end(JumiLatencyTrace.Stage.AUDIO_CAPTURE)
        t.markUnavailable(
            JumiLatencyTrace.Stage.BRAIN_RESPONSE,
            JumiLatencyTrace.Unavailable.OPAQUE_RUNTIME_CALL,
        )

        val s = t.summary()
        check("summary covers every stage", s.size == JumiLatencyTrace.Stage.entries.size)
        check(
            "summary is in pipeline order",
            s.map { it.stage } == JumiLatencyTrace.Stage.entries.toList(),
        )
        check(
            "summary marks measured stage",
            s.first { it.stage == JumiLatencyTrace.Stage.AUDIO_CAPTURE }.isMeasured,
        )
        check(
            "summary marks unavailable stage",
            !s.first { it.stage == JumiLatencyTrace.Stage.BRAIN_RESPONSE }.isMeasured,
        )
        check(
            "summary never has both duration and reason",
            s.all { (it.durationNanos == null) != (it.unavailable == null) },
        )

        // measuredTotalNanos counts only real measurements.
        check("measured total is 1000", t.measuredTotalNanos() == 1_000L)
        check("hasAnyMeasurement true", t.hasAnyMeasurement())

        val empty = JumiLatencyTrace(c::read)
        check("empty total is zero", empty.measuredTotalNanos() == 0L)
        check("empty has no measurement", !empty.hasAnyMeasurement())
    }

    // --- 5. The ring is bounded and ordered ---------------------------------

    private fun ringTests() {
        JumiLatencyLog.clear()
        check("ring starts empty", JumiLatencyLog.size() == 0)
        check("ring last is null", JumiLatencyLog.last() == null)

        val c = FakeClock()
        repeat(25) {
            val t = JumiLatencyTrace(c::read)
            t.begin(JumiLatencyTrace.Stage.AUDIO_CAPTURE)
            c.advance(it.toLong() + 1)
            t.end(JumiLatencyTrace.Stage.AUDIO_CAPTURE)
            JumiLatencyLog.record(t)
        }
        check("ring bounded to 20", JumiLatencyLog.size() == 20)
        check("ring keeps newest", JumiLatencyLog.last()?.durationNanos(
            JumiLatencyTrace.Stage.AUDIO_CAPTURE,
        ) == 25L)
        check("ring recent size", JumiLatencyLog.recent().size == 20)

        JumiLatencyLog.clear()
        check("ring clear empties", JumiLatencyLog.size() == 0)
    }

    // --- 6. Privacy: the API cannot carry text ------------------------------

    /**
     * Structural proof that no transcript, spoken reply, tool argument or secret
     * can reach the trace: no public method accepts or returns a String (or any
     * other text/byte carrier), and no field holds one.
     */
    private fun privacyTests() {
        val textTypes = listOf(
            String::class.java,
            CharSequence::class.java,
            CharArray::class.java,
            ByteArray::class.java,
        )

        val traceMethods = JumiLatencyTrace::class.java.declaredMethods
            .filter { java.lang.reflect.Modifier.isPublic(it.modifiers) }
        check("trace has public methods", traceMethods.isNotEmpty())

        val offendingParams = traceMethods.flatMap { m ->
            m.parameterTypes.filter { p -> textTypes.any { it.isAssignableFrom(p) } }
                .map { "${m.name}:${it.simpleName}" }
        }
        check("no text parameter on JumiLatencyTrace", offendingParams.isEmpty())

        val offendingReturns = traceMethods.filter { m ->
            textTypes.any { it.isAssignableFrom(m.returnType) }
        }.map { it.name }
        check("no text return on JumiLatencyTrace", offendingReturns.isEmpty())

        val traceFields = JumiLatencyTrace::class.java.declaredFields
            .filter { f -> textTypes.any { it.isAssignableFrom(f.type) } }
            .map { it.name }
        check("no text field on JumiLatencyTrace", traceFields.isEmpty())

        val logMethods = JumiLatencyLog::class.java.declaredMethods
            .filter { java.lang.reflect.Modifier.isPublic(it.modifiers) }
        val logOffending = logMethods.flatMap { m ->
            m.parameterTypes.filter { p -> textTypes.any { it.isAssignableFrom(p) } }
                .map { "${m.name}:${it.simpleName}" }
        }
        check("no text parameter on JumiLatencyLog", logOffending.isEmpty())

        // No file or network types anywhere in the public surface.
        val ioTypes = listOf(
            java.io.File::class.java,
            java.io.OutputStream::class.java,
            java.net.URL::class.java,
            java.net.Socket::class.java,
        )
        val ioOffending = (traceMethods + logMethods).flatMap { m ->
            m.parameterTypes.filter { p -> ioTypes.any { it.isAssignableFrom(p) } }
                .map { "${m.name}:${it.simpleName}" }
        }
        check("no file/network parameter", ioOffending.isEmpty())
    }
}
