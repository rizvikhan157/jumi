package dev.jumi.voice

import java.util.EnumMap

/**
 * Per-session latency instrumentation for the voice pipeline (P1).
 *
 * ## What this measures
 *
 * Each stage of one voice turn is timed separately, using a **monotonic** clock
 * ([System.nanoTime]) so that wall-clock changes (NTP, timezone, user edits) can
 * never produce a negative or inflated duration:
 *
 *   AUDIO_CAPTURE     microphone open -> end-of-speech decision
 *   SPEECH_TO_TEXT    ASR model load + decode
 *   RUNTIME_STARTUP   `JumiRuntime.install()` (embedded CPython bring-up)
 *   BRAIN_RESPONSE    the brain's answer
 *   PLANNING          plan construction
 *   TOOL_EXECUTION    tool dispatch + postcondition verification
 *   TEXT_TO_SPEECH    TTS synthesis + playback to completion
 *
 * ## What this deliberately does NOT do
 *
 *  - **It never invents a number.** A stage that was not measured reports
 *    [Unavailable], never a zero and never an estimate. On this build
 *    BRAIN_RESPONSE, PLANNING and TOOL_EXECUTION are all inside a single opaque
 *    `JumiCoreBridge.handle()` call, so they are reported as
 *    [Unavailable.OPAQUE_RUNTIME_CALL] rather than being guessed at. The combined
 *    call is timed separately via [beginRuntimeCall]/[endRuntimeCall] and is
 *    labelled as combined, not attributed to any one stage.
 *  - **It cannot log private data.** Every public method takes only an enum. There
 *    is no `String` parameter anywhere in this API, so a transcript, a spoken
 *    reply, a tool argument or a secret is structurally unable to reach the trace.
 *    [JumiLatencyTraceTest] asserts this by reflection.
 *  - **It never touches disk or the network.** Traces live in memory only, in a
 *    bounded ring ([JumiLatencyLog]), and are dropped when the process dies.
 *  - **It never changes behaviour.** Every method is exception-safe and returns
 *    normally; no pipeline branch depends on a trace value.
 *
 * Pure Kotlin, no Android imports, so it is unit-testable off-device.
 */
class JumiLatencyTrace(
    /** Monotonic nanosecond source. Injectable so tests are deterministic. */
    private val clock: () -> Long = { System.nanoTime() },
) {

    /** The stages of one voice turn, in pipeline order. */
    enum class Stage {
        AUDIO_CAPTURE,
        SPEECH_TO_TEXT,
        RUNTIME_STARTUP,
        BRAIN_RESPONSE,
        PLANNING,
        TOOL_EXECUTION,
        TEXT_TO_SPEECH,
    }

    /**
     * Why a stage has no duration.
     *
     * These are the only permitted explanations. There is deliberately no
     * "estimated" or "assumed" member: an unmeasured stage stays unmeasured.
     */
    enum class Unavailable {
        /** Nothing has been recorded for this stage yet. */
        NOT_MEASURED,

        /** No embedded runtime is present, so there was nothing to time. */
        NO_RUNTIME,

        /**
         * The stage ran, but inside a single opaque runtime call that the Kotlin
         * side cannot subdivide. The combined call is timed separately.
         */
        OPAQUE_RUNTIME_CALL,

        /** The turn ended before this stage was reached (e.g. no speech). */
        STAGE_SKIPPED,

        /** The stage was entered but threw before it could be closed. */
        FAILED_BEFORE_STAGE,
    }

    /** One stage's outcome: either a duration, or a reason there is none. */
    data class StageTiming(
        val stage: Stage,
        val durationNanos: Long?,
        val unavailable: Unavailable?,
    ) {
        val isMeasured: Boolean get() = durationNanos != null
    }

    private val starts = EnumMap<Stage, Long>(Stage::class.java)
    private val durations = EnumMap<Stage, Long>(Stage::class.java)
    private val unavailable = EnumMap<Stage, Unavailable>(Stage::class.java)

    private var runtimeCallStart: Long? = null
    private var runtimeCallDuration: Long? = null

    /** Opens [stage]. A second [begin] without an [end] does not restart the clock. */
    fun begin(stage: Stage) {
        try {
            if (!starts.containsKey(stage)) {
                starts[stage] = clock()
            }
        } catch (_: Throwable) {
            // Instrumentation must never break the pipeline.
        }
    }

    /**
     * Closes [stage] and records its duration.
     *
     * An [end] with no matching [begin] is ignored rather than recorded as zero:
     * a zero would be a fabricated measurement.
     */
    fun end(stage: Stage) {
        try {
            val startedAt = starts.remove(stage) ?: return
            val elapsed = clock() - startedAt
            if (elapsed >= 0L) {
                durations[stage] = elapsed
                unavailable.remove(stage)
            }
        } catch (_: Throwable) {
        }
    }

    /** Records that [stage] has no duration, and why. */
    fun markUnavailable(stage: Stage, reason: Unavailable) {
        try {
            starts.remove(stage)
            durations.remove(stage)
            unavailable[stage] = reason
        } catch (_: Throwable) {
        }
    }

    /** Opens the combined runtime call (brain + planning + tool execution). */
    fun beginRuntimeCall() {
        try {
            if (runtimeCallStart == null) runtimeCallStart = clock()
        } catch (_: Throwable) {
        }
    }

    /** Closes the combined runtime call. */
    fun endRuntimeCall() {
        try {
            val startedAt = runtimeCallStart ?: return
            runtimeCallStart = null
            val elapsed = clock() - startedAt
            if (elapsed >= 0L) runtimeCallDuration = elapsed
        } catch (_: Throwable) {
        }
    }

    /** Duration of the combined runtime call, or null if it was not timed. */
    fun runtimeCallNanos(): Long? = runtimeCallDuration

    /** Duration of [stage], or null when it was not measured. */
    fun durationNanos(stage: Stage): Long? = durations[stage]

    /** Why [stage] has no duration, or null when it does. */
    fun unavailableReason(stage: Stage): Unavailable? =
        if (durations.containsKey(stage)) null else (unavailable[stage] ?: Unavailable.NOT_MEASURED)

    /**
     * Every stage in pipeline order, each either measured or explicitly
     * unavailable. Never omits a stage, so a reader cannot mistake "absent" for
     * "fast".
     */
    fun summary(): List<StageTiming> = Stage.entries.map { stage ->
        val d = durations[stage]
        StageTiming(
            stage = stage,
            durationNanos = d,
            unavailable = if (d != null) null else (unavailable[stage] ?: Unavailable.NOT_MEASURED),
        )
    }

    /**
     * Sum of the stages that were actually measured, plus the combined runtime
     * call when it was timed.
     *
     * This is NOT the end-to-end turn latency: unavailable stages contribute
     * nothing, so the figure is a floor, not a total. Callers must not present it
     * as a complete turn time.
     */
    fun measuredTotalNanos(): Long {
        var total = 0L
        for (d in durations.values) total += d
        runtimeCallDuration?.let { total += it }
        return total
    }

    /** True when at least one stage produced a real measurement. */
    fun hasAnyMeasurement(): Boolean =
        durations.isNotEmpty() || runtimeCallDuration != null
}

/**
 * Bounded, in-memory ring of the most recent [JumiLatencyTrace]s.
 *
 * Local-only by construction: nothing here writes to disk, a log file, or the
 * network, and no trace contains text. The ring exists so the UI can show the
 * last few turns without unbounded growth.
 */
object JumiLatencyLog {

    private const val MAX_TRACES = 20

    private val traces = ArrayDeque<JumiLatencyTrace>()

    /** Publishes a completed trace. */
    fun record(trace: JumiLatencyTrace) {
        synchronized(traces) {
            traces.addLast(trace)
            while (traces.size > MAX_TRACES) traces.removeFirst()
        }
    }

    /** The most recent trace, or null if none has been recorded. */
    fun last(): JumiLatencyTrace? = synchronized(traces) { traces.lastOrNull() }

    /** All retained traces, oldest first. */
    fun recent(): List<JumiLatencyTrace> = synchronized(traces) { traces.toList() }

    /** Number of retained traces. */
    fun size(): Int = synchronized(traces) { traces.size }

    /** Drops every retained trace. Used by tests and by "clear". */
    fun clear() {
        synchronized(traces) { traces.clear() }
    }
}
