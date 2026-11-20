package dev.jumi.voice

import android.content.Context
import android.util.Log
import com.k2fsa.sherpa.onnx.FeatureConfig
import com.k2fsa.sherpa.onnx.OfflineModelConfig
import com.k2fsa.sherpa.onnx.OfflineRecognizer
import com.k2fsa.sherpa.onnx.OfflineRecognizerConfig
import com.k2fsa.sherpa.onnx.OfflineTransducerModelConfig
import com.k2fsa.sherpa.onnx.OfflineWhisperModelConfig

/**
 * Offline speech recognition wrapper (sherpa-onnx OfflineRecognizer).
 *
 * Two model families are supported, because the two verified languages need
 * different architectures:
 *
 *   Bangla  -> zipformer transducer  (encoder + decoder + joiner)
 *   English -> whisper               (encoder + decoder, no joiner)
 *
 * Both are loaded from assets/asr/<lang>/ with a fixed file naming convention:
 *
 *   transducer: encoder.onnx, decoder.onnx, joiner.onnx, tokens.txt
 *   whisper:    encoder.onnx, decoder.onnx, tokens.txt
 *
 * The family is chosen by [ModelSpec], not guessed at runtime. If a required
 * file is missing the load fails and returns false — the caller then reports
 * "no model" truthfully instead of pretending to listen.
 *
 * Measured on the desktop harness (int8, 2 threads) on a 20-sentence HELD-OUT
 * English set written after the model choice was made:
 *
 *   bn  zipformer   70.2 MB  RTF 0.019  WER 0.000
 *   en  whisper    358.1 MB  RTF 0.679  WER 0.132 raw / 0.011 normalised
 *                                       strict 19/20 (dev30), 20/20 (dev31)
 *
 * English model choice is evidence-based, not preference:
 *   tiny.en  98.8 MB  strict 16/20  — heard "Dhaka" as "Docker" on 3 of 4 voices
 *   base.en 153.2 MB  strict 15/20  — int8 quantisation causes repetition loops
 *                                     ("Mult Mult Mult..."); fp32 fixes it but is
 *                                     279 MB and still mishears "Dhaka"
 *   small.en 358.1 MB strict 19/20  — correct on all 4 voices, no repetition
 *
 * small.en is the only model that reliably gets proper nouns right, which is
 * what a voice assistant needs. The cost is size and RAM (see the checklist).
 *
 * These are desktop numbers. On-device latency and memory are NOT claimed until
 * measured on a real phone (see docs/DEVICE_ACCEPTANCE_CHECKLIST.md).
 */
class JumiAsr(private val context: Context) {

    private var recognizer: OfflineRecognizer? = null
    private var loadedLang: String? = null

    fun load(lang: String): Boolean {
        if (loadedLang == lang && recognizer != null) return true
        release()

        val spec = specFor(lang)
        if (spec == null) {
            Log.w(TAG, "No ASR model configured for '$lang'")
            return false
        }
        if (!assetsPresent(spec)) {
            Log.w(TAG, "ASR assets missing for '$lang' (${spec.dir})")
            return false
        }

        return try {
            val config = OfflineRecognizerConfig(
                featConfig = FeatureConfig(sampleRate = SAMPLE_RATE, featureDim = 80),
                // Beam search, not greedy. Measured on the held-out Banglish set:
                // greedy WER 0.2183 / 6-of-20 exact, beam-4 WER 0.1708 / 10-of-20
                // exact, for +0.002 RTF. Wider beams (8, 16) were measured and
                // were no better, so 4 is the shipped width. Whisper ignores
                // these fields, so setting them is harmless for English.
                decodingMethod = if (spec.useBeam) "modified_beam_search" else "greedy_search",
                maxActivePaths = if (spec.useBeam) BEAM_PATHS else 4,
                modelConfig = when (spec.family) {
                    Family.TRANSDUCER -> OfflineModelConfig(
                        transducer = OfflineTransducerModelConfig(
                            encoder = "${spec.dir}/encoder.onnx",
                            decoder = "${spec.dir}/decoder.onnx",
                            joiner = "${spec.dir}/joiner.onnx",
                        ),
                        tokens = "${spec.dir}/tokens.txt",
                        numThreads = THREADS,
                        modelType = "zipformer",
                    )
                    Family.WHISPER -> OfflineModelConfig(
                        whisper = OfflineWhisperModelConfig(
                            encoder = "${spec.dir}/encoder.onnx",
                            decoder = "${spec.dir}/decoder.onnx",
                            language = spec.whisperLanguage,
                            task = "transcribe",
                        ),
                        tokens = "${spec.dir}/tokens.txt",
                        numThreads = THREADS,
                        modelType = "whisper",
                    )
                },
            )
            recognizer = OfflineRecognizer(assetManager = context.assets, config = config)
            loadedLang = lang
            Log.i(TAG, "ASR model loaded for $lang (${spec.family})")
            true
        } catch (t: Throwable) {
            Log.e(TAG, "ASR model load failed for $lang", t)
            recognizer = null
            loadedLang = null
            false
        }
    }

    /** Transcribes 16 kHz mono float samples. Returns null if no model is loaded. */
    fun transcribe(samples: FloatArray): String? {
        val rec = recognizer ?: return null
        val stream = rec.createStream()
        stream.acceptWaveform(samples, SAMPLE_RATE)
        rec.decode(stream)
        val text = rec.getResult(stream).text
        stream.release()
        return text
    }

    fun release() {
        try {
            recognizer?.release()
        } catch (_: Throwable) {
        }
        recognizer = null
        loadedLang = null
    }

    // --- model registry ---------------------------------------------------

    private enum class Family { TRANSDUCER, WHISPER }

    private data class ModelSpec(
        val dir: String,
        val family: Family,
        val files: List<String>,
        val whisperLanguage: String = "",
        val useBeam: Boolean = false,
    )

    private fun specFor(lang: String): ModelSpec? = when (lang) {
        "bn" -> ModelSpec(
            dir = "asr/bn",
            family = Family.TRANSDUCER,
            files = listOf("encoder.onnx", "decoder.onnx", "joiner.onnx", "tokens.txt"),
            useBeam = true,
        )
        "en" -> ModelSpec(
            dir = "asr/en",
            family = Family.WHISPER,
            files = listOf("encoder.onnx", "decoder.onnx", "tokens.txt"),
            whisperLanguage = "en",
        )
        else -> null
    }

    /** True only if every file the chosen family needs is actually in the APK. */
    private fun assetsPresent(spec: ModelSpec): Boolean = try {
        val listing = context.assets.list(spec.dir)?.toSet() ?: emptySet()
        spec.files.all { it in listing }
    } catch (t: Throwable) {
        Log.e(TAG, "Could not list assets for ${spec.dir}", t)
        false
    }

    companion object {
        private const val TAG = "JumiAsr"
        private const val THREADS = 2
        private const val BEAM_PATHS = 4
        const val SAMPLE_RATE = 16000

        /** Languages with a model wired into this build. */
        val SUPPORTED = listOf("bn", "en")
    }
}
