package dev.jumi.voice

import android.util.Log
import com.chaquo.python.PyObject
import com.chaquo.python.Python

/**
 * The real on-device transport: Kotlin -> embedded CPython -> jumi_runtime.
 *
 * This is the concrete implementation of [JumiCoreBridge.VoiceTransport] that
 * the S2 build ships. It calls the Python module `jumi_runtime.android_bridge`
 * directly (compile-time Chaquopy API, no reflection), because the Chaquopy
 * plugin is applied in this build.
 *
 * ## What crosses the boundary
 *
 * In:  a transcript string and a `locked` flag.
 * Out: a dict with `spoken`, `status`, `pending_token`.
 *
 * Nothing else. No tool name, no arguments, no permission decision is ever
 * supplied by Kotlin - the Python runtime owns all of that, and the model
 * inside it is untrusted.
 *
 * ## Session policy (founder decision, binding)
 *
 * Every `handle()` call creates a FRESH runtime on the Python side. There is no
 * cross-invocation memory and nothing is persisted. A deferred approval
 * therefore cannot outlive the invocation that produced it.
 *
 * ## Failure behaviour
 *
 * Any Python exception, missing module, or malformed return is converted into a
 * `failed` reply. This class never throws into the voice session and never
 * reports success it did not observe.
 */
class ChaquopyVoiceTransport : JumiCoreBridge.VoiceTransport {

    private val module: PyObject? = try {
        Python.getInstance().getModule(PY_ENTRY)
    } catch (t: Throwable) {
        Log.e(TAG, "could not load $PY_ENTRY", t)
        null
    }

    /** True when the Python module loaded. The UI must not claim READY otherwise. */
    fun isReady(): Boolean = module != null

    override fun handle(command: String, locked: Boolean): JumiCoreBridge.TransportReply =
        call("handle", command, locked)

    override fun confirm(token: String, locked: Boolean): JumiCoreBridge.TransportReply =
        call("confirm", token, locked)

    override fun decline(token: String): JumiCoreBridge.TransportReply =
        call("decline", token, false)

    private fun call(fn: String, arg: String, locked: Boolean): JumiCoreBridge.TransportReply {
        val mod = module ?: return failure("runtime_not_loaded")
        return try {
            val result = mod.callAttr(fn, arg, locked) ?: return failure("null_result")
            val map = result.asMap() ?: return failure("not_a_dict")
            JumiCoreBridge.TransportReply(
                spoken = map["spoken"]?.toString().orEmpty(),
                status = map["status"]?.toString() ?: "failed",
                pendingToken = map["pending_token"]?.toString(),
            )
        } catch (t: Throwable) {
            // A Python exception must never escape into the voice session.
            Log.e(TAG, "python call '$fn' failed", t)
            failure("python_error")
        }
    }

    private fun failure(reason: String) = JumiCoreBridge.TransportReply(
        spoken = "Sorry, something went wrong. Nothing was changed.",
        status = "failed",
    ).also { Log.w(TAG, "transport failure: $reason") }

    private companion object {
        const val TAG = "ChaquopyVoiceTransport"
        const val PY_ENTRY = "jumi_runtime.android_bridge"
    }
}
