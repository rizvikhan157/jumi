package dev.jumi.voice

import android.content.Context
import android.util.Log

/**
 * Single entry point for the Jumi Core runtime.
 *
 * The Android voice pipeline must never talk to a model, a plan validator or a
 * tool executor directly. It calls [install] once, then [JumiCoreBridge] for
 * every utterance. Everything that decides whether an action is allowed lives
 * behind that boundary, in jumi_core's AgentRuntime.
 *
 * [install] returns null when no runtime is available. That is a supported
 * state, not an error: the voice session then reports Result.Unavailable and
 * the caller must not pretend a task ran. Returning null is how this class
 * refuses to fabricate capability.
 */
object JumiRuntime {

    private const val TAG = "JumiRuntime"

    @Volatile private var bridge: JumiCoreBridge? = null

    /**
     * Installs the runtime, or returns null if none is available.
     *
     * Safe to call more than once; the first successful install wins.
     */
    fun install(context: Context): JumiCoreBridge? {
        bridge?.let { return it }
        synchronized(this) {
            bridge?.let { return it }
            val transport = EmbeddedPythonTransport(context)
            if (!transport.isReady()) {
                Log.w(TAG, "no Jumi Core runtime available; voice session will report Unavailable")
                return null
            }
            val created = JumiCoreBridge(transport)
            bridge = created
            Log.i(TAG, "Jumi Core runtime installed")
            return created
        }
    }

    /** Test seam: forget the installed runtime. */
    fun reset() {
        synchronized(this) { bridge = null }
    }

    /**
     * Talks to jumi_core over Chaquopy.
     *
     * Every Chaquopy type is reached reflectively. That is deliberate: this file
     * must still compile on a build where the Chaquopy plugin is not applied, so
     * the voice app keeps building if the embedded runtime is ever removed.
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
                // the plugin applied would still report Unavailable. This is the
                // one behavioural change the spike needs in Kotlin.
                startPythonIfNeeded(pythonClass)
                val getInstance = pythonClass.getMethod("getInstance")
                val python = getInstance.invoke(null)
                val getModule = python!!.javaClass.getMethod("getModule", String::class.java)
                val mod = getModule.invoke(python, "jumi_runtime.android_bridge")
                module = mod
                callAttr = mod!!.javaClass.getMethod("call", String::class.java, Array<Any>::class.java)
                asMap = mod.javaClass.getMethod("asMap")
                ready = true
            } catch (t: Throwable) {
                Log.w(TAG, "embedded Python unavailable: ${t.javaClass.simpleName}: ${t.message}")
                ready = false
            }
        }

        /**
         * Starts the embedded interpreter exactly once.
         *
         * Reflective for the same reason as everything else here: this file must
         * still compile on a build where Chaquopy is not applied. `isStarted()`
         * is checked first because Python.start() throws if called twice, and
         * the voice session can be created more than once per process.
         */
        private fun startPythonIfNeeded(pythonClass: Class<*>) {
            val isStarted = pythonClass.getMethod("isStarted")
            if (isStarted.invoke(null) as? Boolean == true) return
            val platformClass = Class.forName("com.chaquo.python.Platform")
            val androidPlatformClass = Class.forName("com.chaquo.python.android.AndroidPlatform")
            val platform = androidPlatformClass
                .getConstructor(Context::class.java)
                .newInstance(context)
            pythonClass.getMethod("start", platformClass).invoke(null, platform)
            Log.i(TAG, "embedded CPython started")
        }

        fun isReady(): Boolean = ready

        override fun handle(transcript: String, sessionId: String): Map<String, Any?> {
            val mod = module ?: return unavailable("no module")
            return try {
                val raw = callAttr!!.invoke(mod, "handle", arrayOf<Any>(transcript, sessionId))
                @Suppress("UNCHECKED_CAST")
                (asMap!!.invoke(raw) as Map<String, Any?>)
            } catch (t: Throwable) {
                Log.w(TAG, "bridge call failed: ${t.javaClass.simpleName}: ${t.message}")
                unavailable("bridge error")
            }
        }

        private fun unavailable(reason: String): Map<String, Any?> = mapOf(
            "status" to "unavailable",
            "reason" to reason,
        )
    }
}
