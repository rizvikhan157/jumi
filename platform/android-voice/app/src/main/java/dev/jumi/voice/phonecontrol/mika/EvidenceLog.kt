// Adapted from Mika (https://github.com/wangzan101/Mika @ 5c54a5af75bea779fc9cbf75e576f0e2c7fb088e), Apache-2.0.
// Copyright 2026 wangzan101. See THIRD_PARTY_NOTICES.md (Mika section) when seated.
// Jumi change vs upstream core/src/main/kotlin/com/wangzan101/mika/core/tool/EvidenceLog.kt: package renamed; upstream EvidenceLedger (not seated) replaced by bounded local entry list, noteTyped tracked locally; Observation/ObsKind/ObsForm are seated types; this header added.

package dev.jumi.voice.phonecontrol.mika


internal const val RECENT_READS = 3
/** Local cap for retained observations (upstream EvidenceLedger is not seated in Jumi). */
internal const val MAX_EVIDENCE_ENTRIES = 200
private const val MAX_ACTION_LOG = 30
private const val USER_FACTS = 6
private const val USER_FACT_CHARS = 500

/** Head+tail trim for user facts stored in this log. */
private fun trimWhole(text: String, maxChars: Int): String {
    if (text.length <= maxChars) return text
    val head = maxChars / 2
    val tail = maxChars - head
    return text.take(head) + "…" + text.takeLast(tail)
}

/**
 * Evidence kept for pre-completion verification, Jumi-local form: observations
 * (user-said facts kept apart, interface reads deduped in [recentReads]),
 * plus action log, app labels, takeover outcomes and written paths.
 * Upstream routed observations through EvidenceLedger (redaction/truncation/
 * echo-stripping); that class is not seated, so here entries are only
 * bounded and stamped - redaction stays the caller's responsibility.
 */
internal class EvidenceLog(private val clock: () -> Long = System::currentTimeMillis) {
    /** Observations accepted into the ledger, stamped with id/step/time. */
    val entries = ArrayDeque<Observation>()
    /** Current step, set by the dispatcher before each tool execution. */
    var step: Int = 0
    /** Most recent interface-read texts (read dedupe). */
    val recentReads = ArrayDeque<String>()
    val actionLog = ArrayDeque<String>()
    /** Facts the user gave: memory hits, ask_user answers in this task. */
    val userFacts = ArrayDeque<String>()
    /** App names seen from list_apps, carried into launch facts. */
    val appLabels = mutableMapOf<String, String>()
    /** Outcome of every takeover; never rolled off like the action log. */
    val takeovers = mutableListOf<String>()
    /** Files the assistant wrote itself: later reads are not evidence for an answer. */
    val writtenPaths = mutableSetOf<String>()
    /** Text the assistant typed into fields (echo must not count as evidence). */
    val typedTexts = mutableSetOf<String>()
    private var nextId = 1

    /**
     * Record one observation. User-said goes to [userFacts] (both-end trimmed)
     * and returns null; everything else is stamped and retained (bounded).
     */
    fun observe(o: Observation): Observation? {
        if (o.kind == ObsKind.UserSaid) {
            noteUserFact(o.text)
            return null
        }
        if (o.form == ObsForm.Interface) {
            recentReads.addLast(o.text)
            while (recentReads.size > RECENT_READS) recentReads.removeFirst()
        }
        val stamped = o.copy(id = nextId++, step = step, atMs = clock())
        entries.addLast(stamped)
        while (entries.size > MAX_EVIDENCE_ENTRIES) entries.removeFirst()
        return stamped
    }

    /** Text typed by the assistant into a non-password field. */
    fun noteTyped(text: String) {
        if (text.isNotBlank()) typedTexts += text
    }

    private fun noteUserFact(text: String) {
        val trimmed = trimWhole(text.trim(), USER_FACT_CHARS)
        if (trimmed.isEmpty()) return
        userFacts.addLast(trimmed)
        while (userFacts.size > USER_FACTS) userFacts.removeFirst()
    }

    fun noteAction(line: String) {
        actionLog.addLast(line)
        while (actionLog.size > MAX_ACTION_LOG) actionLog.removeFirst()
    }
}
