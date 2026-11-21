package dev.jumi.voice

/**
 * Process-wide microphone ownership arbitration.
 *
 * ## Why this exists (M4 dev37 root cause)
 *
 * On Android only one component in a process can usefully read the microphone at a
 * time. A second `AudioRecord` on the same input device does **not** reliably throw:
 * it commonly constructs, reports `STATE_INITIALIZED`, `startRecording()` succeeds,
 * `recordingState` reports `RECORDING`, and every `read()` returns **zeros**.
 *
 * That is exactly what happened in dev36. The Always-Ready foreground service held
 * the microphone in its KWS capture loop. On a wake hit it called
 * `VoiceInteractionService.showSession()` *while still holding the mic*, and only
 * afterwards did its `finally` block release the `AudioRecord`. The platform then
 * created the session, whose `captureCommand()` opened a second `AudioRecord` that
 * read pure silence. `JumiEndpoint` never saw a frame above `speechRms`, so it
 * returned `NO_SPEECH`, the session said "Sorry, I did not catch that", and
 * `lastTranscript` stayed null - the reported "Heard: -".
 *
 * dev35 did not have this bug because it had no wake-word service competing for the
 * microphone: invocation went straight from the Android assistant to the session.
 *
 * ## Contract
 *
 *  - [acquire] claims the microphone for a named owner.
 *  - [release] frees it and wakes every waiter.
 *  - [awaitFree] blocks (bounded) until no owner holds it.
 *
 * The gate is deliberately tiny, dependency-free and deterministic so the handoff
 * can be unit-tested without a device. It never touches audio itself.
 */
object MicGate {

    /** Owner name used by the Always-Ready wake-word capture loop. */
    const val OWNER_KWS = "kws"

    /** Owner name used by a voice-interaction session's command capture. */
    const val OWNER_SESSION = "session"

    private val lock = Object()

    private var owner: String? = null

    /** Last state change, for the on-device diagnostics panel. */
    @Volatile
    var lastTransition: String = "init"
        private set

    /** Claims the microphone. Overwrites a stale owner rather than deadlocking. */
    fun acquire(who: String) {
        synchronized(lock) {
            owner = who
            lastTransition = "acquired:$who"
        }
    }

    /**
     * Frees the microphone.
     *
     * Releasing when [who] is not the current owner is tolerated: a capture loop
     * that failed before acquiring must still be able to clean up without
     * stranding the gate.
     */
    fun release(who: String) {
        synchronized(lock) {
            if (owner == null || owner == who) {
                owner = null
                lastTransition = "released:$who"
                lock.notifyAll()
            } else {
                lastTransition = "release_ignored:$who(owner=$owner)"
            }
        }
    }

    /**
     * Waits until the microphone is free.
     *
     * @return true if it became free within [timeoutMs], false on timeout.
     */
    fun awaitFree(timeoutMs: Long): Boolean {
        val deadline = System.currentTimeMillis() + timeoutMs
        synchronized(lock) {
            while (owner != null) {
                val left = deadline - System.currentTimeMillis()
                if (left <= 0L) {
                    lastTransition = "await_timeout:owner=$owner"
                    return false
                }
                try {
                    lock.wait(left)
                } catch (e: InterruptedException) {
                    Thread.currentThread().interrupt()
                    lastTransition = "await_interrupted:owner=$owner"
                    return false
                }
            }
            return true
        }
    }

    fun isFree(): Boolean = synchronized(lock) { owner == null }

    fun ownerName(): String? = synchronized(lock) { owner }

    /** Test hook: returns the gate to a known state. */
    fun reset() {
        synchronized(lock) {
            owner = null
            lastTransition = "reset"
            lock.notifyAll()
        }
    }
}
