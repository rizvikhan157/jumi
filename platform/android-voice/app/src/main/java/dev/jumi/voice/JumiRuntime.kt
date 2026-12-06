package dev.jumi.voice

import android.content.Context
import android.util.Log

/**
 * Single place that decides whether this build carries the `jumi_core` runtime.
 *
 * Returns a [JumiCoreBridge.VoiceTransport] when an embedded CPython runtime with
 * `jumi_core` installed is present, otherwise `null`.
 *
 * Returning `null` is not a failure — it is the honest answer for a build that has
 * no runtime bundled yet. The session then reports
 * [JumiCoreBridge.Result.Unavailable] and says so out loud, rather than pretending
 * to execute a command.
 *
 * ## Deliberate use of reflection
 *
 * Every call into the embedding library goes through [Class.forName]. That keeps
 * this file compiling on a build where the embedding plugin is not applied, so the
 * voice layer can ship and be device-tested before the runtime is bundled. When the
 * plugin IS present the reflective call resolves normally.
 *
 * ## Adding the runtime
 *
 * 1. Add the embedding dependency (e.g. Chaquopy) to `app/build.gradle.kts`.
 * 2. Copy `src/jumi_core` from the recovered repository to
 *    `app/src/main/python/jumi_core/` — do not rewrite it.
 * 3. Add `app/src/main/python/jumi_runtime/android_bridge.py`, which must call
 *    `jumi_core.voice_bridge.VoiceBridge` (never `AgentRuntime` directly) so that
 *    transcript normalization and confirmation gating stay in one tested place.
 *
 * Toolchain note: a CPython embedding for androidx requires the `androidx.python`
 * (Chaquopy) Gradle plugin and a matching NDK. That is a build-environment change,
 * documented in docs/APK_BUILD.md rather than assumed here.
 */
object JumiRuntime {

    private const val TAG = "JumiRuntime"

    /** Python module implementing handle/confirm/decline. */
    private const val PY_ENTRY = "jumi_runtime.android_bridge"

    fun install(context: Context): JumiCoreBridge.VoiceTransport? {
        if (!hasEmbeddedPython()) {
            Log.i(TAG, "no embedded python in this build; voice execution stays unavailable")
            return null
        }
        val transport = EmbeddedPythonTransport()
        return if (transport.isReady()) {
            Log.i(TAG, "embedded jumi_core runtime available")
            transport
        } else {
            Log.w(TAG, "embedded python present but jumi_core runtime did not initialise")
            null
        }
    }

    /** True when an embedded CPython bridge class is on the classpath. */
    private fun hasEmbeddedPython(): Boolean = try {
        Class.forName("com.chaquo.python.Python")
        true
    } catch (t: Throwable) {
        false
    }

    /**
     * Transport backed by an embedded CPython interpreter, reached reflectively.
     *
     * Wire format — Python returns a dict keyed `spoken`, `status`,
     * `pending_token`, mapping 1:1 onto [JumiCoreBridge.TransportReply].
     */
    class EmbeddedPythonTransport : JumiCoreBridge.VoiceTransport {

        @Volatile private var ready = false
        private var module: Any? = null
        private var callAttr: java.lang.reflect.Method? = null
        private var asMap: java.lang.reflect.Method? = null

        init {
            try {
                val pythonClass = Class.forName("com.chaquo.python.Python")
                val getInstance = pythonClass.getMethod("getInstance")
                val python = getInstance.invoke(null)
                val getModule = pythonClass.getMethod("getModule", String::class.java)
                val mod = getModule.invoke(python, PY_ENTRY) ?: throw IllegalStateException("no module")
                module = mod
                callAttr = mod.javaClass.getMethod("callAttr", String::class.java, Array<Any>::class.java)
                asMap = Class.forName("com.chaquo.python.PyObject")
                    .getMethod("asMap")
                ready = true
            } catch (t: Throwable) {
                Log.e(TAG, "reflective runtime init failed", t)
                ready = false
            }
        }

        fun isReady(): Boolean = ready

        override fun handle(command: String, locked: Boolean): JumiCoreBridge.TransportReply =
            call("handle", command, locked)

        /**
         * Session-aware handle.
         *
         * Sends the JSON payload the Python `android_bridge` expects:
         * `{"session_id": ..., "transcript": ..., "locked": ...}`.
         *
         * `locked` is a parameter of THIS call, never read from history — the
         * single most important invariant of the design.
         */
        override fun handle(
            command: String,
            sessionId: String,
            locked: Boolean,
        ): JumiCoreBridge.TransportReply {
            val payload = buildJson(
                "session_id" to sessionId,
                "transcript" to command,
                "locked" to locked,
            )
            return callJson("handle", payload)
        }

        /** Destroys the conversation state for [sessionId]. Idempotent. */
        override fun clearSession(sessionId: String) {
            try {
                val payload = buildJson("session_id" to sessionId)
                callJson("clear_session", payload)
            } catch (t: Throwable) {
                // Clearing must never break session teardown.
                Log.w(TAG, "clearSession failed", t)
            }
        }

        override fun confirm(token: String, locked: Boolean): JumiCoreBridge.TransportReply =
            call("confirm", token, locked)

        override fun decline(token: String): JumiCoreBridge.TransportReply =
            call("decline", token, false)

        private fun call(fn: String, arg: String, locked: Boolean): JumiCoreBridge.TransportReply {
            val m = callAttr ?: throw IllegalStateException("runtime not ready")
            val mod = module ?: throw IllegalStateException("runtime not ready")
            val result = m.invoke(mod, fn, arrayOf<Any>(arg, locked)) ?: return failure()
            @Suppress("UNCHECKED_CAST")
            val map = (asMap?.invoke(result) as? Map<String, Any?>) ?: return failure()
            return JumiCoreBridge.TransportReply(
                spoken = map["spoken"]?.toString().orEmpty(),
                status = map["status"]?.toString() ?: "failed",
                pendingToken = map["pending_token"]?.toString(),
            )
        }

        /**
         * Calls a Python entry point that takes ONE JSON string and returns a
         * dict. Used by the session-aware path, where the payload is a JSON
         * object rather than a bare string.
         */
        private fun callJson(fn: String, payload: String): JumiCoreBridge.TransportReply {
            val m = callAttr ?: throw IllegalStateException("runtime not ready")
            val mod = module ?: throw IllegalStateException("runtime not ready")
            val result = m.invoke(mod, fn, arrayOf<Any>(payload)) ?: return failure()
            @Suppress("UNCHECKED_CAST")
            val map = (asMap?.invoke(result) as? Map<String, Any?>) ?: return failure()
            return JumiCoreBridge.TransportReply(
                spoken = map["reply"]?.toString().orEmpty(),
                status = map["status"]?.toString() ?: "failed",
                pendingToken = map["pending_token"]?.toString(),
            )
        }

        /**
         * Minimal JSON object builder. Deliberately hand-rolled: the app has no
         * JSON dependency on this path, and the payload is three known keys.
         * Every value is escaped, so a transcript containing quotes or
         * backslashes cannot break the object.
         */
        private fun buildJson(vararg pairs: Pair<String, Any?>): String {
            val sb = StringBuilder("{")
            pairs.forEachIndexed { i, (k, v) ->
                if (i > 0) sb.append(',')
                sb.append('"').append(escape(k)).append("\":")
                when (v) {
                    null -> sb.append("null")
                    is Boolean -> sb.append(if (v) "true" else "false")
                    is Number -> sb.append(v.toString())
                    else -> sb.append('"').append(escape(v.toString())).append('"')
                }
            }
            return sb.append('}').toString()
        }

        private fun escape(s: String): String {
            val sb = StringBuilder(s.length + 8)
            for (c in s) {
                when (c) {
                    '"' -> sb.append("\\\"")
                    '\\' -> sb.append("\\\\")
                    '\n' -> sb.append("\\n")
                    '\r' -> sb.append("\\r")
                    '\t' -> sb.append("\\t")
                    else -> if (c < ' ') sb.append("\\u%04x".format(c.code)) else sb.append(c)
                }
            }
            return sb.toString()
        }

        private fun failure() = JumiCoreBridge.TransportReply(
            spoken = "Sorry, something went wrong. Nothing was changed.",
            status = "failed",
        )
    }
}
