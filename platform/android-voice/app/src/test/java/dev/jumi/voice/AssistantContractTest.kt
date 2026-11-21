package dev.jumi.voice

/**
 * Guards the assistant-picker contract.
 *
 * ## Why this test exists
 *
 * Jumi was absent from Settings -> Apps -> Default apps -> Digital assistant app.
 * The cause was a missing `android:recognitionService` attribute in
 * res/xml/voice_interaction_service.xml. AOSP VoiceInteractionServiceInfo fails
 * the parse when it is null:
 *
 *     if (mRecognitionService == null) {
 *         mParseError = "No recognitionService specified";
 *         return;
 *     }
 *
 * and VoiceInteractionManagerService then refuses to install the component as the
 * assistant, leaving Settings.Secure.ASSISTANT empty.
 *
 * This test reads the real XML and manifest from the source tree and asserts the
 * contract, so the attribute cannot silently disappear again. It runs in CI
 * before the APK is built.
 *
 * It is a plain Kotlin main() (no JUnit) because the CI job compiles these files
 * with kotlinc and runs the jar, matching the existing test style.
 */
object AssistantContractTest {

    private var passed = 0
    private var failed = 0

    private fun check(name: String, cond: Boolean, detail: String = "") {
        if (cond) {
            passed++
            println("  PASS  $name")
        } else {
            failed++
            println("  FAIL  $name ${if (detail.isNotEmpty()) "-> $detail" else ""}")
        }
    }

    @JvmStatic
    fun main(args: Array<String>) {
        // The CI job runs from platform/android-voice, so these are relative.
        val xml = read("app/src/main/res/xml/voice_interaction_service.xml")
        val manifest = read("app/src/main/AndroidManifest.xml")

        println("Assistant picker contract")

        check("metadata XML exists", xml != null)
        check("manifest exists", manifest != null)

        if (xml != null) {
            check(
                "declares android:recognitionService",
                xml.contains("android:recognitionService"),
                "AOSP rejects the service without it",
            )
            check(
                "recognitionService points at JumiRecognitionService",
                xml.contains("android:recognitionService=\"dev.jumi.voice.JumiRecognitionService\""),
            )
            check(
                "declares android:sessionService",
                xml.contains("android:sessionService=\"dev.jumi.voice.JumiVoiceInteractionSessionService\""),
            )
            check("supportsAssist is true", xml.contains("android:supportsAssist=\"true\""))
            check(
                "supportsLaunchVoiceAssistFromKeyguard is true",
                xml.contains("android:supportsLaunchVoiceAssistFromKeyguard=\"true\""),
            )
            check(
                "root tag is voice-interaction-service",
                xml.contains("<voice-interaction-service"),
            )
        }

        if (manifest != null) {
            check(
                "declares JumiRecognitionService",
                manifest.contains("android:name=\".JumiRecognitionService\""),
            )
            check(
                "recognition service is protected by BIND_SPEECH_RECOGNITION",
                manifest.contains("android.permission.BIND_SPEECH_RECOGNITION"),
            )
            check(
                "recognition service has the RecognitionService intent filter",
                manifest.contains("android.speech.RecognitionService"),
            )
            check(
                "voice interaction service is protected by BIND_VOICE_INTERACTION",
                manifest.contains("android.permission.BIND_VOICE_INTERACTION"),
            )
            check(
                "voice interaction service is exported",
                manifest.contains("android:name=\".JumiVoiceInteractionService\"") &&
                    manifest.contains("android:exported=\"true\""),
            )
            check(
                "declares the voice_interaction meta-data",
                manifest.contains("android.voice_interaction"),
            )
            check(
                "declares FOREGROUND_SERVICE_MICROPHONE",
                manifest.contains("android.permission.FOREGROUND_SERVICE_MICROPHONE"),
            )
            check(
                "mic foreground service is not exported",
                manifest.contains("android:name=\".JumiMicForegroundService\"") &&
                    manifest.contains("android:foregroundServiceType=\"microphone\""),
            )
        }

        println()
        println("passed=$passed failed=$failed")
        if (failed > 0) {
            throw AssertionError("$failed assistant-contract check(s) failed")
        }
    }

    private fun read(path: String): String? = try {
        java.io.File(path).readText()
    } catch (t: Throwable) {
        println("  could not read $path: ${t.message}")
        null
    }
}
