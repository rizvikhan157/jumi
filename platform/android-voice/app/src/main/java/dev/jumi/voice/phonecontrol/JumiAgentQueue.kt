package dev.jumi.voice.phonecontrol

import java.util.ArrayDeque
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.sync.withPermit

/**
 * Jumi-original per-agent work queue for hidden phone sessions (2026-12-26).
 *
 * One queue belongs to exactly one agent id. It guarantees:
 * - FIFO order inside the agent: a second op for the same agent waits behind
 *   the first one (fair kotlinx Mutex), so an agent never races itself;
 * - parallel across agents: there is NO device-wide lock; distinct agents
 *   hold their own turnstile and only share the bounded [parallelSlots]
 *   semaphore (4 permits = 2, 3 or 4 agents run together, as the command
 *   asks; extra agents wait instead of failing);
 * - bounded queue depth: when the agent already has [capacity] ops in
 *   flight/queued, [enqueue] returns [onFull] instead of growing without
 *   limit (fail-closed overflow handler chosen by the caller);
 * - its own metadata-only tape: every op this agent ran lands here and
 *   nowhere else, so two agents' tapes can never mix. The tape stores the
 *   op id, ok flag, a short code token and the display id - never params,
 *   typed text or screen payloads.
 *
 * The bounded-parallel shape (per-agent queue + small global concurrency
 * ceiling) was read as a pattern from the OpenBot architecture notes; no
 * OpenBot code is copied (PolyForm Noncommercial, pattern-only).
 */
class JumiAgentQueue(
    val agentId: String,
    parallelSlots: Semaphore,
    private val capacity: Int = DEFAULT_CAPACITY,
) {
    private val turnstile = Mutex()
    private val slots = parallelSlots
    private val inFlight = AtomicInteger(0)
    private val running = AtomicInteger(0)
    private val completed = AtomicInteger(0)
    private val rejected = AtomicInteger(0)

    private val tapeLock = Any()
    private val tape = ArrayDeque<JumiTapeEntry>()
    private var tapeSeq = 0L

    /** Ops accepted for this agent that are still waiting for their turn. */
    val queued: Int get() = (inFlight.get() - running.get()).coerceAtLeast(0)

    /** Ops of this agent currently executing (0 or 1 inside its turnstile). */
    val active: Int get() = running.get()

    val done: Int get() = completed.get()

    val rejectedCount: Int get() = rejected.get()

    /**
     * Run [block] as this agent's next queued turn. Returns [onFull] when the
     * queue is already at capacity. Never throws for overflow: the caller's
     * fail-closed value is returned unchanged.
     */
    suspend fun <T> enqueue(onFull: () -> T, block: suspend () -> T): T {
        if (inFlight.incrementAndGet() > capacity) {
            inFlight.decrementAndGet()
            rejected.incrementAndGet()
            return onFull()
        }
        try {
            return turnstile.withLock {
                slots.withPermit {
                    running.incrementAndGet()
                    try {
                        block()
                    } finally {
                        running.decrementAndGet()
                        completed.incrementAndGet()
                    }
                }
            }
        } finally {
            inFlight.decrementAndGet()
        }
    }

    /** Append one metadata-only entry to this agent's own tape. */
    fun record(op: String, ok: Boolean, reason: String, displayId: Int) {
        synchronized(tapeLock) {
            tapeSeq += 1
            if (tape.size >= TAPE_CAPACITY) tape.removeFirst()
            tape.addLast(
                JumiTapeEntry(
                    seq = tapeSeq,
                    agentId = agentId,
                    op = op.take(40),
                    ok = ok,
                    reasonCode = tapeCode(ok, reason),
                    displayId = displayId,
                ),
            )
        }
    }

    /** Copy of this agent's tape, oldest first. */
    fun tapeSnapshot(): List<JumiTapeEntry> = synchronized(tapeLock) { tape.toList() }

    companion object {
        const val DEFAULT_CAPACITY = 8
        const val TAPE_CAPACITY = 64
        private val CODE = Regex("[A-Za-z0-9_.:=+-]{1,64}")

        /** Reduce an op result to a short safe code token; payloads never reach the tape. */
        fun tapeCode(ok: Boolean, reason: String): String {
            val head = reason.substringBefore(';').substringBefore('\n').trim()
            return if (CODE.matches(head)) head else if (ok) "ok" else "failed"
        }
    }
}

/** One tape row; belongs to exactly one [agentId]. */
data class JumiTapeEntry(
    val seq: Long,
    val agentId: String,
    val op: String,
    val ok: Boolean,
    val reasonCode: String,
    val displayId: Int,
)
