package dev.jumi.voice

import java.io.File

/**
 * Source-contract checks for the Work 1-5 host wiring takeover.
 *
 * Standalone (no Android runtime): asserts the wiring strings that must
 * never silently disappear again — real startForeground, WorkManager,
 * real Chaquopy dispatch defaults in the three Activities, manifest
 * FGS type/permission, and the Python bridge surface.
 */
object HostWiringContractTest {
    private var passed = 0
    private var failed = 0

    private fun check(label: String, condition: Boolean) {
        if (condition) {
            passed++
            println("  ok $label")
        } else {
            failed++
            println("  FAIL $label")
        }
    }

    @JvmStatic
    fun main(args: Array<String>) {
        val manifest = read("app/src/main/AndroidManifest.xml") ?: ""
        check("manifest declares dataSync FGS permission",
            manifest.contains("FOREGROUND_SERVICE_DATA_SYNC"))
        check("manifest CopilotForegroundHost is dataSync type",
            manifest.contains("android:foregroundServiceType=\"dataSync\""))
        check("manifest keeps microphone FGS type for voice service",
            manifest.contains("android:foregroundServiceType=\"microphone\""))

        val host = read("app/src/main/java/dev/jumi/voice/copilot/CopilotForegroundHost.kt") ?: ""
        check("foreground host calls startForeground",
            host.contains("startForeground("))
        check("foreground host uses FOREGROUND_SERVICE_TYPE_DATA_SYNC on API34+",
            host.contains("FOREGROUND_SERVICE_TYPE_DATA_SYNC"))
        check("foreground host runs hub master revoke in Python",
            host.contains("hubExecute(\"revoke all\""))
        check("foreground host stays START_NOT_STICKY",
            host.contains("START_NOT_STICKY"))

        val worker = read("app/src/main/java/dev/jumi/voice/copilot/CopilotSyncWorker.kt") ?: ""
        check("workmanager worker exists and reads python status",
            worker.contains("CoroutineWorker") && worker.contains("copilotStatus()"))
        check("workmanager scheduler uses battery-not-low constraints",
            worker.contains("setRequiresBatteryNotLow(true)"))

        val pocket = read("app/src/main/java/dev/jumi/voice/pocketruntime/PocketRuntimeActivity.kt") ?: ""
        check("pocket activity dispatches to real transport by default",
            pocket.contains("pocketTransport()") && pocket.contains("pocketInspect("))
        check("pocket activity still requires explicit run approval in python",
            pocket.contains("pocketApproveRun("))

        val copilot = read("app/src/main/java/dev/jumi/voice/copilot/CopilotLiveActivity.kt") ?: ""
        check("copilot activity refreshes from python status",
            copilot.contains("refreshFromPython()") && copilot.contains("copilotStatus()"))
        check("copilot continue-in-background starts foreground host",
            copilot.contains("ACTION_START_WORKSPACE") && copilot.contains("startForegroundService"))
        check("copilot continue-in-background schedules workmanager sync",
            copilot.contains("CopilotSyncScheduler.schedule"))

        val phone = read("app/src/main/java/dev/jumi/voice/phonecontrol/PhoneControlSettingsActivity.kt") ?: ""
        check("phone settings builds real bridge client by default",
            phone.contains("PhoneControlBridgeClient { payload -> dispatchPayload(payload) }"))
        check("phone settings syncs real android permissions to python",
            phone.contains("phoneControlUpdatePermissions"))

        val a11y = read("app/src/main/java/dev/jumi/voice/phonecontrol/JumiAccessibilityMonitorService.kt") ?: ""
        check("accessibility service dispatches package-only events to python",
            a11y.contains("phoneControlForeground(packageName, false)"))
        check("accessibility service still drops password screens first",
            a11y.contains("if (event.isPassword)"))

        val bridge = read("app/src/main/python/jumi_runtime/android_bridge.py") ?: ""
        for (fn in listOf(
            "def pocket_inspect(", "def pocket_approve_run(", "def pocket_run(",
            "def pocket_stop(", "def copilot_status(", "def copilot_control(",
            "def phone_control_status(", "def phone_control_revoke_all(",
            "def phone_control_set_rule(", "def hub_execute(", "def _hub_voice_reply(",
        )) {
            check("python bridge exposes $fn", bridge.contains(fn))
        }

        val gradle = read("app/build.gradle.kts") ?: ""
        check("gradle carries work-runtime-ktx dependency",
            gradle.contains("androidx.work:work-runtime-ktx"))

        val core = read("app/src/main/java/dev/jumi/voice/JumiCoreBridge.kt") ?: ""
        check("core bridge declares pocket/copilot/phone/hub transports",
            core.contains("interface PocketTransport") &&
                core.contains("interface CopilotTransport") &&
                core.contains("interface PhoneControlWireTransport") &&
                core.contains("interface HubTransport"))

        println()
        println("passed=$passed failed=$failed")
        if (failed > 0) {
            throw AssertionError("$failed host-wiring contract check(s) failed")
        }
    }

    private fun read(path: String): String? = try {
        File(path).readText()
    } catch (t: Throwable) {
        println("  could not read $path: ${t.message}")
        null
    }
}
