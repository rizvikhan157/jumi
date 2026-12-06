package dev.jumi.voice

import android.content.Context
import android.util.Log
import java.io.File

/**
 * Bridge from the voice session to the local jumi_core plan pipeline.
 *
 * ## What this class is NOT allowed to do
 *
 * It never builds a plan, never chooses a tool, never checks a permission and never
 * performs a side effect. Planning, permission binding, execution, postcondition
 * verification and the JSONL audit log all live in `jumi_core` (M1/M2/M3). This
 * class only carries a transcript in and a rendered reply out.
 *
 * ## Why there is a process boundary
 *
 * The Python `jumi_core` runtime is the authoritative implementation of the security
 * contract. Re-implementing that contract in Kotlin would create a second, weaker
 * copy — exactly the outcome the M4 requirements forbid. So the Android app talks to
 * the runtime over a strictly-typed local call that returns the same
 * `VoiceReply` fields the Python `VoiceBridge` produces.
 *
 * ## Transport status (honest)
 *
 * The runtime is bundled for on-device execution (Chaquopy or an equivalent embedded
 * CPython). [VoiceTransport] is the seam. If no runtime is available the bridge
 * reports [Result.Unavailable] and the session says so out loud — it never pretends
 * to have executed anything.
 */
class JumiCoreBridge(private val context: Context) {

    /** Sealed result mirroring `jumi_core.voice_bridge.VoiceReply`. */
    sealed class Result {
        abstract val spoken: String
        abstract val state: JumiState

        /** The runtime executed (or verified) the request. */
        data class Ok(override val spoken: String) : Result() {
            override val state: JumiState = JumiState.READY
        }

        /** A sensitive action is deferred pending fresh local confirmation. */
        data class NeedsApproval(override val spoken: String, val token: String) : Result() {
            override val state: JumiState = JumiState.NEEDS_APPROVAL
        }

        /** The runtime refused or blocked the request. Nothing happened. */
        data class Refused(override val spoken: String, val reason: String) : Result() {
            override val state: JumiState = JumiState.READY
        }

        /** No runtime is wired up; task execution genuinely is not available. */
        data class Unavailable(override val spoken: String) : Result() {
            override val state: JumiState = JumiState.UNAVAILABLE
        }
    }

    /** Implemented by whatever embeds the `jumi_core` runtime on this device. */
    interface VoiceTransport {
        /**
         * Plan and possibly execute [command] (wake phrase already stripped).
         *
         * @param locked true when the device is locked. The runtime refuses write
         *   operations on a locked device; this flag only ever narrows, never widens.
         */
        fun handle(command: String, locked: Boolean): TransportReply

        /**
         * Session-aware variant. [sessionId] identifies ONE wake-word invocation.
         *
         * The default implementation ignores the id and delegates to the
         * stateless [handle], so an existing transport keeps working unchanged
         * and simply degrades to dev37b behaviour (no conversation memory).
         * A transport that supports conversation state overrides this.
         */
        fun handle(command: String, sessionId: String, locked: Boolean): TransportReply =
            handle(command, locked)

        /** Execute a previously deferred action after explicit confirmation. */
        fun confirm(token: String, locked: Boolean): TransportReply

        /** Discard a deferred action. */
        fun decline(token: String): TransportReply

        /**
         * Destroy the conversation state for [sessionId]. Idempotent.
         *
         * Default is a no-op so a stateless transport needs no change.
         */
        fun clearSession(sessionId: String) {}
    }

    /** Wire format of one runtime reply. Field names match the Python dataclass. */
    data class TransportReply(
        val spoken: String,
        val status: String,
        val pendingToken: String? = null,
    )

    private var transport: VoiceTransport? = null

    /** Installs the runtime transport. Called once during app start-up. */
    fun attach(t: VoiceTransport?) {
        transport = t
        Log.i(TAG, "voice transport attached=${t != null}")
    }

    fun handle(transcript: String, locked: Boolean): Result =
        dispatch { it.handle(stripWakePhrase(transcript), locked) }

    /**
     * Session-aware handle. [sessionId] is a fresh UUIDv4 per wake-word
     * invocation, minted by the session. It is never reused across
     * invocations, never persisted and never logged.
     */
    fun handle(transcript: String, sessionId: String, locked: Boolean): Result =
        dispatch { it.handle(stripWakePhrase(transcript), sessionId, locked) }

    /**
     * Destroys the conversation state for [sessionId]. Safe to call from a
     * `finally` block: an unknown or already-cleared id is a no-op.
     */
    fun clearSession(sessionId: String) {
        try {
            transport?.clearSession(sessionId)
        } catch (t: Throwable) {
            // Clearing must never break session teardown.
            Log.w(TAG, "clearSession failed", t)
        }
    }

    fun confirm(token: String, locked: Boolean): Result =
        dispatch { it.confirm(token, locked) }

    fun decline(token: String): Result =
        dispatch { it.decline(token) }

    private inline fun dispatch(call: (VoiceTransport) -> TransportReply): Result {
        val t = transport ?: return Result.Unavailable(
            "Task execution is not connected on this build."
        )
        return try {
            val reply = call(t)
            when (reply.status) {
                "succeeded", "cancelled" -> Result.Ok(reply.spoken)
                "needs_confirmation" -> {
                    val token = reply.pendingToken
                    if (token.isNullOrBlank()) {
                        // A deferral without a token cannot be approved; say so.
                        Result.Refused("I can't ask for approval right now.", "missing_token")
                    } else {
                        Result.NeedsApproval(reply.spoken, token)
                    }
                }
                "blocked", "refused", "locked", "expired", "empty" ->
                    Result.Refused(reply.spoken, reply.status)
                else -> Result.Refused(reply.spoken, reply.status)
            }
        } catch (t2: Throwable) {
            Log.e(TAG, "runtime call failed", t2)
            // Never fabricate success on a runtime failure.
            Result.Refused("Sorry, something went wrong. Nothing was changed.", "runtime_error")
        }
    }

    /**
     * Removes a leading wake phrase before the transcript reaches the runtime.
     *
     * Mirrors `VoiceBridge.normalize` in Python. Duplicated here only so the runtime
     * is not handed a phrase it would have to strip itself; the runtime strips again
     * anyway, so a miss here is harmless.
     */
    private fun stripWakePhrase(text: String): String {
        var s = text.trim().replace(Regex("\\s+"), " ")
        for (p in WAKE_PHRASES) {
            if (s.lowercase().startsWith(p)) {
                s = s.substring(p.length).trimStart(' ', ',', '.', '!', '?', '।', '—', '-')
                break
            }
        }
        return s.trim(' ', ',', '.', '।')
    }

    /** True when an on-device runtime is present. The UI must not claim READY otherwise. */
    fun isRuntimeAvailable(): Boolean = transport != null

    private companion object {
        const val TAG = "JumiCoreBridge"
        val WAKE_PHRASES = listOf(
            "hey jumi", "hi jumi", "ok jumi", "okay jumi", "hello jumi",
            "হেই জুমি", "হে জুমি", "আরে জুমি", "জুমি",
        )
    }
}
