package dev.jumi.voice

import android.content.Context
import android.os.Build
import android.util.Log

/**
 * Kotlin owner of the vendored llama.cpp JNI bridge (beast slice 44,
 * Route A). Loads `libjumi_llama_jni.so` only on arm64-v8a; on any other
 * ABI (armeabi-v7a full flavor) it reports unsupported without touching
 * the native library, so the Python on-device slot stays loaded=False
 * honestly (slice-26 option 1).
 *
 * Recorded generation bounds (slice 44): requested context 2048 (the
 * native side clamps DOWN to the model's trained size), at most 256 new
 * tokens per answer, a 30s wall-clock deadline enforced by the native
 * abort callback, sampler seed 42. Thread count is clamped to 2..4 here
 * (availableProcessors - 2) and again natively to 1..8.
 *
 * [generate] is the Chaquopy-visible surface: android_bridge wraps this
 * object as a plain `prompt -> str` runner, so native text can only ever
 * become an answer-only Proposal. Nothing here proposes tool calls.
 */
object JumiLlamaNative {

    private const val TAG = "JumiLlamaNative"
    private const val LIB = "jumi_llama_jni"
    const val REQUESTED_CTX = 2048
    const val MAX_TOKENS = 256
    const val TIMEOUT_MS = 30000L
    const val SEED = 42

    @Volatile
    private var libraryReady = false

    @Volatile
    private var modelLoaded = false

    fun supportedAbi(): Boolean =
        Build.SUPPORTED_ABIS.any { it == "arm64-v8a" }

    fun init(context: Context): Boolean {
        if (!supportedAbi()) {
            Log.i(TAG, "llama bridge unsupported on this ABI; slot stays empty")
            return false
        }
        if (libraryReady) return true
        return try {
            System.loadLibrary(LIB)
            val ok = nativeInit(context.applicationInfo.nativeLibraryDir)
            libraryReady = ok
            ok
        } catch (t: Throwable) {
            Log.w(TAG, "llama bridge library not loaded; slot stays empty", t)
            false
        }
    }

    fun threadCount(): Int =
        (Runtime.getRuntime().availableProcessors() - 2).coerceIn(2, 4)

    fun loadModel(path: String): Boolean {
        if (!libraryReady || path.isEmpty()) return false
        return try {
            modelLoaded = nativeLoad(path, REQUESTED_CTX, threadCount())
            modelLoaded
        } catch (t: Throwable) {
            Log.w(TAG, "llama model load failed; slot stays empty", t)
            modelLoaded = false
            false
        }
    }

    fun isModelLoaded(): Boolean = modelLoaded

    fun generate(prompt: String): String {
        if (!modelLoaded) return ""
        return try {
            nativeGenerate(prompt, MAX_TOKENS, TIMEOUT_MS, SEED)
        } catch (t: Throwable) {
            Log.w(TAG, "llama generate failed", t)
            ""
        }
    }

    fun unload() {
        if (!modelLoaded) return
        try {
            nativeUnload()
        } catch (t: Throwable) {
            Log.w(TAG, "llama unload failed", t)
        } finally {
            modelLoaded = false
        }
    }

    private external fun nativeInit(nativeLibDir: String): Boolean

    private external fun nativeLoad(path: String, nCtx: Int, nThreads: Int): Boolean

    private external fun nativeGenerate(
        prompt: String,
        maxTokens: Int,
        timeoutMs: Long,
        seed: Int,
    ): String

    private external fun nativeUnload()
}
