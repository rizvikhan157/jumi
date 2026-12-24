package dev.jumi.voice.phonecontrol.shell

import android.content.Context
import android.os.Bundle
import android.os.Looper
import android.os.Process
import kotlin.system.exitProcess

/**
 * Entry point for Jumi's opt-in Wireless Debugging shell-uid (2000) helper process.
 *
 * Launched on-device via Android Wireless Debugging (`adb` loopback session):
 *   CLASSPATH=<base.apk> app_process /system/bin \
 *     dev.jumi.voice.phonecontrol.shell.JumiShellHelperMain \
 *     --package dev.jumi.voice --token <session-nonce>
 *
 * Refuses to run as root (uid 0) or any non-shell uid so root is never used.
 */
object JumiShellHelperMain {

    const val HANDOFF_METHOD = "jumi_shell_handoff"
    const val KEY_BINDER = "binder"
    const val KEY_TOKEN = "token"
    const val KEY_UID = "uid"
    const val KEY_PID = "pid"

    @JvmStatic
    fun main(args: Array<String>) {
        val uid = Process.myUid()
        if (uid != JumiShellService.SHELL_UID) {
            // Hard refusal: never run as root (0) or arbitrary app uid.
            System.err.println("JumiShellHelperMain refused: expected shell uid 2000, got $uid")
            exitProcess(2)
        }
        val parsed = parseArgs(args)
        val token = parsed["token"]
        if (token.isNullOrBlank()) {
            System.err.println("JumiShellHelperMain refused: missing handoff token")
            exitProcess(3)
        }

        val targetPackage = parsed["package"] ?: "dev.jumi.voice"
        val context = createTargetPackageContext(targetPackage)
        if (context == null || context.packageName != targetPackage) {
            System.err.println("JumiShellHelperMain refused: target context unavailable")
            exitProcess(4)
        }

        @Suppress("DEPRECATION")
        Looper.prepareMainLooper()
        val service = JumiShellService(context)
        val bundle = Bundle().apply {
            putBinder(KEY_BINDER, service.asBinder())
            putString(KEY_TOKEN, token)
            putInt(KEY_UID, uid)
            putInt(KEY_PID, Process.myPid())
        }
        handoffToApp(targetPackage, bundle)
        Looper.loop()
    }

    /** Resolve a real package context from the shell process; never hand off a null-context service. */
    private fun createTargetPackageContext(targetPackage: String): Context? {
        return try {
            val activityThread = Class.forName("android.app.ActivityThread")
                .getMethod("currentActivityThread").invoke(null) ?: return null
            val systemContext = activityThread.javaClass.getMethod("getSystemContext")
                .invoke(activityThread) as? Context ?: return null
            systemContext.createPackageContext(
                targetPackage,
                Context.CONTEXT_INCLUDE_CODE or Context.CONTEXT_IGNORE_SECURITY,
            )
        } catch (_: Throwable) {
            null
        }
    }

    internal fun parseArgs(args: Array<String>): Map<String, String> {
        val map = mutableMapOf<String, String>()
        var i = 0
        while (i + 1 < args.size) {
            val k = args[i]
            val v = args[i + 1]
            if (k.startsWith("--")) {
                map[k.removePrefix("--").lowercase()] = v
                i += 2
            } else {
                i += 1
            }
        }
        return map
    }

    private fun handoffToApp(targetPackage: String, payload: Bundle) {
        // Best-effort ActivityManager/ContentProvider handoff to the app process.
        // Concrete provider authority matches "$targetPackage.shell.handoff".
        val authority = "$targetPackage.shell.handoff"
        runCatching {
            val amn = Class.forName("android.app.ActivityManagerNative")
            val am = amn.getMethod("getDefault").invoke(null) ?: return
            val holder = am.javaClass.getMethod(
                "getContentProviderExternal",
                String::class.java,
                Int::class.javaPrimitiveType,
                android.os.IBinder::class.java,
                String::class.java,
            ).invoke(am, authority, 0, null, "jumi-shell") ?: return
            val provider = holder.javaClass.getField("provider").get(holder) ?: return
            val callMethod = provider.javaClass.getMethod(
                "call",
                String::class.java,
                String::class.java,
                String::class.java,
                String::class.java,
                Bundle::class.java,
            )
            callMethod.invoke(provider, "com.android.shell", authority, HANDOFF_METHOD, null, payload)
        }
    }
}
