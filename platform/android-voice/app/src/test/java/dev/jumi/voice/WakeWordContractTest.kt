package dev.jumi.voice

/**
 * Guards the wake-word contract.
 *
 * ## Why this test exists
 *
 * "Hey Jumi" did not wake the assistant on the Pixel 6. The detector itself was
 * proven correct off-device: the pinned sherpa-onnx 1.12.14 binary, run against
 * the exact model/tokens/keywords shipped in the APK, detected HEY_JUMI on real
 * speech. So the failure was in the wiring, and these checks pin the wiring.
 *
 * Each check corresponds to a defect that was found and fixed:
 *
 *  - the keyword file must name the phrase and use tokens the model has;
 *  - the model files the code references must be the ones the build ships;
 *  - the mic service must not self-join its capture thread;
 *  - the model must not be loaded on the main thread;
 *  - the wake detector must use MIC, not VOICE_RECOGNITION;
 *  - the live self-test must exist and use the microphone.
 *
 * Plain Kotlin main() (no JUnit), matching the other tests in this project.
 */
object WakeWordContractTest {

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
        val keywords = read("assets-src/kws/keywords.txt")
        val engine = read("app/src/main/java/dev/jumi/voice/KwsEngine.kt")
        val service = read("app/src/main/java/dev/jumi/voice/JumiMicForegroundService.kt")
        val sums = read("ASSET_SHA256SUMS.txt")
        val fetch = read("scripts/fetch_deps.sh")

        // Checks run against CODE ONLY. The files document the defects they fix,
        // so a naive substring search would match the explanatory comments and
        // report a false failure. Strip comments and blank lines first.
        val engineCode = engine?.let { stripComments(it) }
        val serviceCode = service?.let { stripComments(it) }

        println("Wake-word contract")

        // --- keyword file ---------------------------------------------------
        check("keywords.txt exists", keywords != null)
        if (keywords != null) {
            val line = keywords.trim()
            check("declares the HEY_JUMI tag", line.contains("@HEY_JUMI"), line)
            // The model's vocabulary is ARPAbet. Every token must be one of the
            // phones the model actually has, or the keyword can never match.
            val phones = line.substringBefore("@").trim().split(Regex("\\s+"))
            check("keyword has 6 phones", phones.size == 6, phones.toString())
            check(
                "phones are the expected ARPAbet sequence",
                phones == listOf("HH", "EY1", "JH", "UW1", "M", "IY0"),
                phones.toString(),
            )
        }

        // --- engine wiring --------------------------------------------------
        check("KwsEngine exists", engine != null)
        if (engineCode != null) {
            check(
                "references the int8 encoder the build ships",
                engineCode.contains("encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx"),
            )
            check(
                "references the int8 joiner the build ships",
                engineCode.contains("joiner-epoch-13-avg-2-chunk-16-left-64.int8.onnx"),
            )
            check(
                "does NOT hard-code a modelType",
                !engineCode.contains("modelType = \"zipformer2\""),
                "the model declares zipformer2r; a mismatch is a hard error",
            )
            check(
                "uses the library keyword score default 1.5f",
                engineCode.contains("keywordsScore = 1.5f"),
                "1.0f made the match stricter and quieter",
            )
            check(
                "uses the library trailing-blank default 2",
                engineCode.contains("numTrailingBlanks = 2"),
            )
            check(
                "exposes a live microphone self-test",
                engineCode.contains("fun detectFromMicrophone"),
                "a file test would only prove the model, not the broken path",
            )
            check(
                "self-test uses AudioSource.MIC",
                engineCode.contains("MediaRecorder.AudioSource.MIC"),
            )
        }

        // --- service wiring -------------------------------------------------
        check("JumiMicForegroundService exists", service != null)
        if (serviceCode != null) {
            check(
                "does not join the capture thread unconditionally",
                !serviceCode.contains("captureThread?.join(500)"),
                "that was a self-join deadlock on the wake path",
            )
            check(
                "guards the join against the calling thread",
                serviceCode.contains("t !== Thread.currentThread()"),
            )
            check(
                "wake detector uses AudioSource.MIC",
                serviceCode.contains("MediaRecorder.AudioSource.MIC"),
                "VOICE_RECOGNITION attenuates a distant wake phrase",
            )
            check(
                "loads the model off the main thread",
                serviceCode.contains("thread(name = \"jumi-kws-capture\")"),
            )
            check(
                "does not capture unless foreground promotion succeeds",
                serviceCode.contains("if (!promoteToForeground())") &&
                    serviceCode.contains("private fun promoteToForeground(): Boolean"),
                "background microphone capture stays fail-closed if Android rejects the foreground service",
            )
            check(
                "publishes a human-readable status",
                serviceCode.contains("var lastStatus"),
            )
            check(
                "exposes battery-optimisation state",
                serviceCode.contains("fun isIgnoringBatteryOptimizations"),
            )
        }

        // --- build inputs ---------------------------------------------------
        check("ASSET_SHA256SUMS.txt exists", sums != null)
        if (sums != null) {
            check("kws encoder is checksummed", sums.contains("kws/encoder-"))
            check("kws keywords are checksummed", sums.contains("kws/keywords.txt"))
            check("kws tokens are checksummed", sums.contains("kws/tokens.txt"))
        }
        check("fetch_deps.sh exists", fetch != null)
        if (fetch != null) {
            check(
                "fetch_deps.sh verifies assets against the manifest",
                fetch.contains("ASSET_SHA256SUMS.txt"),
            )
        }

        println()
        println("passed=$passed failed=$failed")
        if (failed > 0) {
            throw AssertionError("$failed wake-word contract check(s) failed")
        }
    }

    private fun read(path: String): String? = try {
        java.io.File(path).readText()
    } catch (t: Throwable) {
        println("  could not read $path: ${t.message}")
        null
    }

    /**
     * Removes `//` line comments and `/* */` block comments.
     *
     * These source files document the defects they fix, so a raw substring
     * search would match the prose and report a false failure.
     */
    private fun stripComments(src: String): String {
        val noBlock = src.replace(Regex("/\\*[\\s\\S]*?\\*/"), "")
        return noBlock.lineSequence()
            .map { line ->
                val i = line.indexOf("//")
                if (i >= 0) line.substring(0, i) else line
            }
            .joinToString("\n")
    }
}
