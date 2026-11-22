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
        val transport = EmbeddedPythonTransport(context)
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
    class EmbeddedPythonTransport(private val context: Context) : JumiCoreBridge.VoiceTransport {

        @Volatile private var ready = false
        private var module: Any? = null
        private var callAttr: java.lang.reflect.Method? = null
        private var asMap: java.lang.reflect.Method? = null

        init {
            try {
                val pythonClass = Class.forName("com.chaquo.python.Python")
                // Python.start() MUST run before getInstance(). Chaquopy throws
                // "Python is not started" otherwise, so a build that merely has
                // the plugin applied would still report Unavailable and look
                // like a Chaquopy failure when it is a call-order bug.
                startPythonIfNeeded(pythonClass)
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

        /**
         * Starts the embedded interpreter exactly once.
         *
         * Reflective for the same reason as everything else here: this file must
         * still compile on a build where Chaquopy is not applied. isStarted() is
         * checked first because Python.start() throws if called twice, and the
         * voice session can be created more than once per process.
         */
        private fun startPythonIfNeeded(pythonClass: Class<*>) {
            if (pythonClass.getMethod("isStarted").invoke(null) as? Boolean == true) return
            val platformClass = Class.forName("com.chaquo.python.Platform")
            val platform = Class.forName("com.chaquo.python.android.AndroidPlatform")
                .getConstructor(Context::class.java)
                .newInstance(context)
            pythonClass.getMethod("start", platformClass).invoke(null, platform)
            Log.i(TAG, "embedded CPython started")
        }

        fun isReady(): Boolean = ready

        override fun handle(command: String, locked: Boolean): JumiCoreBridge.TransportReply =
            call("handle", command, locked)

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

        private fun failure() = JumiCoreBridge.TransportReply(
            spoken = "Sorry, something went wrong. Nothing was changed.",
            status = "failed",
        )
    }
}
