package dev.jumi.voice

import android.content.Context
import android.content.res.AssetManager
import android.util.Log
import com.k2fsa.sherpa.onnx.FeatureConfig
import com.k2fsa.sherpa.onnx.KeywordSpotter
import com.k2fsa.sherpa.onnx.KeywordSpotterConfig
import com.k2fsa.sherpa.onnx.OnlineModelConfig
import com.k2fsa.sherpa.onnx.OnlineStream
import com.k2fsa.sherpa.onnx.OnlineTransducerModelConfig

/**
 * Offline wake-word detector for the phrase "HEY JUMI".
 *
 * Model: sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20 (int8 encoder/joiner for mobile).
 * Keyword file: assets/kws/keywords.txt  ->  "HH EY1 JH UW1 M IY0 @HEY_JUMI"
 *
 * This class performs NO network access and retains NO audio.
 */
class KwsEngine(private val context: Context) {

    private var spotter: KeywordSpotter? = null
    private var stream: OnlineStream? = null

    /** Loads the model from app assets. Returns true on success. */
    fun load(): Boolean {
        return try {
            val assets: AssetManager = context.assets
            val config = KeywordSpotterConfig(
                featConfig = FeatureConfig(sampleRate = SAMPLE_RATE, featureDim = 80),
                modelConfig = OnlineModelConfig(
                    transducer = OnlineTransducerModelConfig(
                        encoder = "$MODEL_DIR/encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx",
                        decoder = "$MODEL_DIR/decoder-epoch-13-avg-2-chunk-16-left-64.onnx",
                        joiner = "$MODEL_DIR/joiner-epoch-13-avg-2-chunk-16-left-64.int8.onnx",
                    ),
                    tokens = "$MODEL_DIR/tokens.txt",
                    numThreads = 1,
                    modelType = "zipformer2",
                ),
                keywordsFile = "$MODEL_DIR/keywords.txt",
                keywordsScore = 1.0f,
                keywordsThreshold = 0.25f,
                numTrailingBlanks = 1,
            )
            spotter = KeywordSpotter(assetManager = assets, config = config)
            stream = spotter!!.createStream()
            Log.i(TAG, "KWS model loaded")
            true
        } catch (t: Throwable) {
            Log.e(TAG, "KWS model load failed", t)
            spotter = null
            stream = null
            false
        }
    }

    /**
     * Feeds one block of 16 kHz mono float samples.
     * Returns the detected keyword (e.g. "HEY_JUMI") or null.
     */
    fun accept(samples: FloatArray): String? {
        val sp = spotter ?: return null
        val st = stream ?: return null
        st.acceptWaveform(samples, SAMPLE_RATE)
        var hit: String? = null
        while (sp.isReady(st)) {
            sp.decode(st)
            val result = sp.getResult(st)
            if (result.keyword.isNotEmpty()) {
                hit = result.keyword
                sp.reset(st)
            }
        }
        return hit
    }

    /** Clears the stream buffer at session end so no audio is retained. */
    fun reset() {
        val sp = spotter ?: return
        val st = stream ?: return
        sp.reset(st)
    }

    fun release() {
        try {
            stream?.release()
        } catch (_: Throwable) {
        }
        try {
            spotter?.release()
        } catch (_: Throwable) {
        }
        stream = null
        spotter = null
    }

    companion object {
        private const val TAG = "JumiKws"
        const val SAMPLE_RATE = 16000
        const val MODEL_DIR = "kws"
    }
}
