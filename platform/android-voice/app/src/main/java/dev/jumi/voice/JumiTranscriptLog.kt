package dev.jumi.voice

/**
 * Process-wide, in-memory record of what the voice pipeline actually did.
 *
 * ## Why this exists
 *
 * The reported bug included "there is no visible transcript area in the current
 * UI". The session already computed a transcript, but it stored it on the
 * session object, which the Activity never sees, and then cleared it in
 * `onHide()`. So the user had no way to tell whether Jumi heard them, whether
 * the brain answered, or whether TTS failed.
 *
 * This is the single place the pipeline publishes each stage. The Activity
 * observes it and renders it. It is deliberately:
 *
 *  - **in memory only** — nothing is written to disk, so no transcript is
 *    persisted (the privacy contract in the session is unchanged);
 *  - **bounded** — a fixed-size ring, so a long session cannot grow memory;
 *  - **pure Kotlin** — no Android imports, so it is unit-testable off-device.
 *
 * It is a diagnostic surface, not a source of truth: it never decides anything.
 */
object JumiTranscriptLog {

    /** One pipeline event. [stage] is a short tag, [detail] is human-readable. */
    data class Entry(val atMillis: Long, val stage: String, val detail: String)

    private const val MAX_ENTRIES = 50

    private val entries = ArrayDeque<Entry>()
    private val listeners = mutableSetOf<(List<Entry>) -> Unit>()

    @Volatile
    var lastTranscript: String? = null
        private set

    @Volatile
    var lastResponse: String? = null
        private set

    @Volatile
    var lastError: String? = null
        private set

    /** Records a generic stage event. */
    fun record(stage: String, detail: String) {
        val snapshot: List<Entry>
        synchronized(entries) {
            entries.addLast(Entry(System.currentTimeMillis(), stage, detail))
            while (entries.size > MAX_ENTRIES) entries.removeFirst()
            snapshot = entries.toList()
        }
        notify(snapshot)
    }

    /** Records the recognised transcript (raw, exactly as ASR produced it). */
    fun transcript(text: String) {
        lastTranscript = text
        record("asr", text)
    }

    /** Records the text Jumi is about to speak. */
    fun response(text: String) {
        lastResponse = text
        record("response", text)
    }

    /** Records a failure. Never swallowed: the UI shows it. */
    fun error(text: String) {
        lastError = text
        record("error", text)
    }

    fun snapshot(): List<Entry> = synchronized(entries) { entries.toList() }

    fun observe(listener: (List<Entry>) -> Unit) {
        synchronized(listeners) { listeners.add(listener) }
        listener(snapshot())
    }

    fun remove(listener: (List<Entry>) -> Unit) {
        synchronized(listeners) { listeners.remove(listener) }
    }

    /** Clears the ring and the last-value fields. Used by tests and by "clear". */
    fun clear() {
        val snapshot: List<Entry>
        synchronized(entries) {
            entries.clear()
            snapshot = emptyList()
        }
        lastTranscript = null
        lastResponse = null
        lastError = null
        notify(snapshot)
    }

    private fun notify(snapshot: List<Entry>) {
        val copy = synchronized(listeners) { listeners.toList() }
        for (l in copy) {
            try {
                l(snapshot)
            } catch (_: Throwable) {
                // A broken observer must never break the pipeline.
            }
        }
    }
}
